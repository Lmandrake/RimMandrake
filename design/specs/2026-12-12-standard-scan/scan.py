#!/usr/bin/env python3
"""scan.py: one Gemini review of each file in files.txt against CODE_REVIEW_STANDARD.md (static, read-only).

The user's order of 2026-12-11: "launch Gemini scans of our Pipeline (both of them) code using this new standard.
Gather the results, and make a plan to fix what needs fixing."

For each path: skip it when findings/<name>.json holds an answer; ask the Gemini door (`./acct can-use agy`); send one
consult through Dispatch's guarded tool (consult_gemini.py) with the prompt, the standard, the method, the file, and
its boundary page and test when they are found; keep the raw answer and the parsed findings. A file that could not be
scanned is written as UNMEASURED with its cause, never as an empty findings list.

    python3 scan.py [--only PATH] [--limit N]
"""
import glob, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(HERE, "findings")
CONSULT = os.path.expanduser("~/dev/Dispatch/providers/antigravity/bin/consult_gemini.py")
# Not a speed bar. Danger: a hung agy holds the scan for ever. Evidence: consult_gemini's own note (slowest measured
# turn 45 s, on small packets); these packets are up to 700 KB, so the bound stands far above ten times that turn.
DEADLINE_S = 3600
ATTACH_MAX = 400_000    # a page or a test over this size is left out and named in the record (the file itself always goes)


def name_of(path):
    return path.replace("/", "__")


def page_of(path):
    base = os.path.basename(path)
    hits = []
    for p in glob.glob(os.path.join(ROOT, "design", "specs", "*", "boundary.md")):
        try:
            head = open(p, encoding="utf-8").read(3000)
        except OSError:
            continue
        if re.search(r"^Code:.*%s" % re.escape(base), head, re.M | re.S) and base in head.split("Tests:")[0]:
            hits.append(p)
    return sorted(hits)[0] if hits else None


def test_of(path):
    d, base = os.path.split(path)
    for cand in (os.path.join(d, "selftest_" + base), os.path.join(os.path.dirname(d), "rimflow", "selftest_" + base),
                 os.path.join(os.path.dirname(d), "Utils", "selftest_" + base)):
        if os.path.isfile(os.path.join(ROOT, cand)):
            return os.path.join(ROOT, cand)
    return None


def door():
    r = subprocess.run(["./acct", "can-use", "agy"], cwd=ROOT, capture_output=True, text=True, timeout=300)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]


def parse(text):
    m = re.search(r"\{\s*\"file\".*\}", text, re.S)
    if not m:
        return None
    raw = m.group(0)
    for end in range(len(raw), 0, -1):
        if raw[end - 1] != "}":
            continue
        try:
            return json.loads(raw[:end])
        except ValueError:
            continue
    return None


def scan(path):
    out = os.path.join(OUT, name_of(path) + ".json")
    if os.path.isfile(out):
        try:
            if json.load(open(out)).get("state") == "SCANNED":
                return "kept"
        except ValueError:
            pass
    full = os.path.join(ROOT, path)
    rec = {"file": path, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "bytes": os.path.getsize(full)}
    rc, why = door()
    gemini_no = None if rc == 0 else "the Gemini door said no (rc %d): %s" % (rc, why[0])
    if "--codex" in sys.argv:
        gemini_no = "Gemini not asked: the run was started with --codex"
    attach = [os.path.join(ROOT, "CODE_REVIEW_STANDARD.md"),
              os.path.join(ROOT, "src/RimMandrake/rimflow/roles/code_review.md"), full]
    left_out = []
    for extra, what in ((page_of(path), "page"), (test_of(path), "test")):
        if extra and os.path.getsize(extra) <= ATTACH_MAX:
            attach.append(extra)
            rec[what] = os.path.relpath(extra, ROOT)
        elif extra:
            left_out.append("%s %s (%d bytes)" % (what, os.path.relpath(extra, ROOT), os.path.getsize(extra)))
        else:
            rec[what] = None
    rec["left_out"] = left_out
    cmd = [sys.executable, CONSULT, "--prompt-file", os.path.join(HERE, "prompt.md"), "--kind", "code_review",
           "--trigger", "user_asked", "--deadline", str(DEADLINE_S),
           "--believe", "Unknown before the read: this is a first scan of %s by the new standard." % path]
    for a in attach:
        cmd += ["--attach", a]
    t0 = time.time()
    got, causes = None, []
    # The owner's order of 2026-12-11 11:45 PM PST: "If you run out of Gemini to finish the pipeline(s) reviews, finish
    # the rest on Codex". So a file that Gemini could not scan (its door said no, or its answer held no findings
    # object) goes to Codex once, through the one Codex door (gpt_consult.py), with the same prompt and files.
    codex = [sys.executable, os.path.join(ROOT, "src/RimMandrake/Utils/gpt_consult.py"),
             "--prompt-file", os.path.join(HERE, "prompt.md"), "--timeout", str(DEADLINE_S)]
    for a in attach:
        codex += ["-f", a]
    for reader, call in (("gemini", None if gemini_no else cmd), ("codex", codex)):
        if call is None:
            causes.append(gemini_no)
            continue
        try:
            r = subprocess.run(call, cwd=ROOT, capture_output=True, text=True, timeout=DEADLINE_S + 300)
            text, err, code = r.stdout, r.stderr, r.returncode
        except subprocess.TimeoutExpired:
            text, err, code = "", "the consult passed %d s" % (DEADLINE_S + 300), -1
        open(os.path.join(OUT, name_of(path) + (".raw.txt" if reader == "gemini" else ".codex.raw.txt")), "w",
             encoding="utf-8").write(text + "\n--- stderr ---\n" + err)
        got = parse(text) if code == 0 else None
        if got is not None:
            rec["reader"] = reader
            break
        causes.append("%s consult rc %d; no findings object in its answer (raw kept beside this file); stderr tail: %s"
                      % (reader, code, err.strip()[-300:]))
    rec["seconds"] = round(time.time() - t0, 1)
    if causes:
        rec["not_scanned_by"] = causes
    if got is None:
        rec.update(state="UNMEASURED", cause=" | ".join(causes))
    else:
        rec.update(state="SCANNED", lines_read=got.get("lines_read"), findings=got.get("findings") or [])
    json.dump(rec, open(out, "w"), indent=1)
    return rec["state"]


def main():
    args = sys.argv[1:]
    only = args[args.index("--only") + 1] if "--only" in args else None
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None
    os.makedirs(OUT, exist_ok=True)
    paths = [ln.strip() for ln in open(os.path.join(HERE, "files.txt")) if ln.strip() and not ln.startswith("#")]
    if only:
        paths = [only]
    done = 0
    for p in paths:
        if not os.path.isfile(os.path.join(ROOT, p)):
            print("MISSING %s" % p, flush=True)
            continue
        st = scan(p)
        print("%s %s" % (st, p), flush=True)
        if st != "kept":
            done += 1
            if limit and done >= limit:
                break
    return 0


if __name__ == "__main__":
    sys.exit(main())
