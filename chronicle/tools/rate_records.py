#!/usr/bin/env python3
"""Send each drawn conversation record to one reader with the frozen rating form, and store every answer whole.

  python3 chronicle/tools/rate_records.py prompts --draw D --out P     write one prompt file per record
  python3 chronicle/tools/rate_records.py run --reader sonnet|gemini|gpt --draw D --prompts P --out O [--jobs N]

Every reader gets the same prompt text (sha256 kept in each rating): the form between FORM BEGIN and FORM END of
chronicle/record/FORM.md, then the record with a line number before every line. No reader sees another reader's
rating. The doors:
  sonnet  `claude -p --model sonnet --tools ""` (no tools), prompt on stdin, a one-line system prompt
  gpt     src/RimMandrake/Utils/gpt_consult.py --lockdown (Dispatch's GPT door; it asks ./acct can-use codex itself)
  gemini  Dispatch's consult_gemini.py on Archmagi (agy lives there), the prompt file attached, no tools
Each rating file: reader, model, record, prompt_sha256, seconds, exit, raw (the whole answer) and rating (the
parsed JSON) or parse_error.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import subprocess
import sys
import time

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "RimMandrake", "rimflow"))  # rimflow/effort.py, appended: shadows nothing
import effort as EF  # noqa: E402  the one effort table (RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM)
import job_title as JT  # noqa: E402  the one door for a Claude job title (design/specs/2026-12-04-job-titles/boundary.md)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FORM = os.path.join(REPO, "chronicle", "record", "FORM.md")
ARCHMAGI = "mandrake@archmagi-wsl"
REMOTE_DIR = "/mnt/d/ClaudeWork/scratch/chronicle/prompts"
SYSTEM = "You are a careful rater. Answer with one JSON object only."
# Each limit names its danger. CALL_DEADLINE_S guards a hung reader process (a door that never returns would hold
# the run for ever); the slowest measured turn of these doors is about 5 minutes on a large packet, so 10x is 3000 s.
CALL_DEADLINE_S = 3000


def form_text():
    t = open(FORM, encoding="utf-8").read()
    m = re.search(r"<!-- FORM BEGIN -->\n(.*?)<!-- FORM END -->", t, re.S)
    if not m:
        raise SystemExit("FORM.md has no FORM BEGIN/END block")
    return m.group(1)


def build_prompt(record_path):
    lines = open(os.path.join(REPO, record_path), encoding="utf-8", errors="replace").read().split("\n")
    numbered = "\n".join("%d|%s" % (i + 1, ln) for i, ln in enumerate(lines))
    return (form_text() + "\n=== THE RECORD (file %s) ===\n" % os.path.basename(record_path) + numbered +
            "\n=== END OF THE RECORD ===\n\nNow answer with the one JSON object of the form.\n")


def cmd_prompts(a):
    draw = json.load(open(a.draw))
    os.makedirs(a.out, exist_ok=True)
    for r in draw["records"]:
        p = build_prompt(r["path"])
        with open(os.path.join(a.out, r["id"] + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(p)
    print("%d prompts in %s" % (len(draw["records"]), a.out))


def extract_json(text):
    """the first balanced {...} object in text that parses, or raise ValueError."""
    if not text:
        raise ValueError("empty answer")
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = esc = False
        for i in range(start, len(text)):
            c = text[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
                continue
            if c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(text[start:i + 1])
                        if isinstance(obj, dict) and "moods" in obj:
                            return obj
                    except ValueError:
                        pass
                    break
        start = text.find("{", start + 1)
    raise ValueError("no JSON object with a 'moods' key in the answer")


def call_sonnet(prompt, rid, tmpdir):
    cmd = ["claude", "-p", "--model", "sonnet", "--tools", "", "--output-format", "json",
           "--no-session-persistence", "--strict-mcp-config", "--system-prompt", SYSTEM] + EF.effort_args("sonnet") \
        + JT.title_args("Chronicle record rating", "Sonnet reader of record %s" % rid)
    p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=CALL_DEADLINE_S, cwd=tmpdir)
    model = None
    raw = p.stdout
    try:
        j = json.loads(p.stdout)
        raw = j.get("result", "")
        mu = j.get("modelUsage") or {}
        model = ",".join(sorted(mu)) or None
    except ValueError:
        pass
    return p.returncode, raw, model, p.stderr[-2000:]


def call_gpt(prompt, rid, tmpdir):
    pf = os.path.join(tmpdir, rid + ".prompt.txt")
    out = os.path.join(tmpdir, rid + ".gpt.out.md")
    with open(pf, "w", encoding="utf-8") as fh:
        fh.write(prompt)
    cmd = [sys.executable, os.path.join(REPO, "src/RimMandrake/Utils/gpt_consult.py"), "--prompt-file", pf,
           "--lockdown", "--out", out, "--round", "chronicle_calibration_v1", "--timeout", str(CALL_DEADLINE_S)]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=CALL_DEADLINE_S + 120, cwd=REPO)
    raw = open(out, encoding="utf-8").read() if os.path.exists(out) else p.stdout
    m = re.findall(r"model[=: ]+([A-Za-z0-9_.\-]+)", p.stderr)
    return p.returncode, raw, (m[-1] if m else None), p.stderr[-2000:]


def call_gemini(prompt, rid, tmpdir):
    remote = "%s/%s.txt" % (REMOTE_DIR, rid)
    sh = ("export PATH=$HOME/.local/bin:$PATH; cd ~/rm/bench && python3 ~/dev/Dispatch/providers/antigravity/bin/"
          "consult_gemini.py 'Rate the conversation record in the attached file %s.txt exactly as its own "
          "instructions say. Answer with the one JSON object only.' --attach %s --kind other --trigger user_asked "
          "--deadline %d" % (rid, remote, CALL_DEADLINE_S))
    p = subprocess.run(["ssh", ARCHMAGI, sh], capture_output=True, text=True, timeout=CALL_DEADLINE_S + 300)
    m = re.findall(r"(gemini-[a-z0-9.\-]+)", p.stdout + p.stderr)
    return p.returncode, p.stdout, (m[-1] if m else "gemini-4-neon-high (the door's default)"), p.stderr[-2000:]


CALLS = {"sonnet": call_sonnet, "gpt": call_gpt, "gemini": call_gemini}


def rate_one(reader, rec, prompts, out, tmpdir):
    rid = rec["id"]
    dest = os.path.join(out, rid + ".json")
    with open(os.path.join(prompts, rid + ".txt"), encoding="utf-8") as fh:
        prompt = fh.read()
    prompt_sha256 = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    if os.path.exists(dest):
        with open(dest, encoding="utf-8") as fh:
            old = json.load(fh)
        if ("rating" in old and old.get("reader") == reader
                and old.get("record_path") == rec["path"]
                and old.get("prompt_sha256") == prompt_sha256):
            return rid, "kept"
    t0 = time.time()
    try:
        rc, raw, model, err = CALLS[reader](prompt, rid, tmpdir)
    except subprocess.TimeoutExpired:
        rc, raw, model, err = None, "", None, "UNMEASURED: the call passed CALL_DEADLINE_S (%d s)" % CALL_DEADLINE_S
    doc = {"reader": reader, "model": model, "record": rid, "record_path": rec["path"], "form_version": 1,
           "prompt_sha256": prompt_sha256, "seconds": round(time.time() - t0, 1),
           "exit": rc, "raw": raw}
    try:
        doc["rating"] = extract_json(raw)
    except ValueError as e:
        doc["parse_error"] = str(e)
        doc["stderr_tail"] = err
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    return rid, "rated" if "rating" in doc else "no rating (%s)" % doc.get("parse_error")


def cmd_run(a):
    draw = json.load(open(a.draw))
    os.makedirs(a.out, exist_ok=True)
    tmpdir = os.path.abspath(a.tmp)
    os.makedirs(tmpdir, exist_ok=True)
    if a.reader == "gemini":
        subprocess.run(["ssh", ARCHMAGI, "mkdir -p %s" % REMOTE_DIR], check=True)
        subprocess.run(["rsync", "-a", os.path.join(a.prompts, ""), "%s:%s/" % (ARCHMAGI, REMOTE_DIR)], check=True)
    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        futs = [ex.submit(rate_one, a.reader, r, a.prompts, a.out, tmpdir) for r in draw["records"][:a.limit or None]]
        for f in cf.as_completed(futs):
            rid, what = f.result()
            print(a.reader, rid, what, flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prompts")
    p.add_argument("--draw", required=True)
    p.add_argument("--out", required=True)
    r = sub.add_parser("run")
    r.add_argument("--reader", choices=sorted(CALLS), required=True)
    r.add_argument("--draw", required=True)
    r.add_argument("--prompts", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--tmp", required=True, help="scratch folder for prompt copies and the neutral cwd")
    r.add_argument("--jobs", type=int, default=4)
    r.add_argument("--limit", type=int, default=0, help="rate only the first N records (a trial)")
    a = ap.parse_args(argv)
    (cmd_prompts if a.cmd == "prompts" else cmd_run)(a)


if __name__ == "__main__":
    main()
