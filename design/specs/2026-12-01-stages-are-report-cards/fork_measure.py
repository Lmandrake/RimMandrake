#!/usr/bin/env python3
"""The fork measurement of design.md §5 (item RIMMANDRAKE_MAKE_STAGES_REPORT_CARDS_ONE_RUN_COMPLETES_NO_REBIRTH).

Question: does `claude --resume <prepared session> --fork-session` give a judge that (1) holds its preparation,
(2) holds nothing of an earlier fork, (3) reads its preparation from the prompt cache; and what does one judgement
cost from a fork against one from a cold start?

The case is small and real: the fresh read of one code fix (commit e1f78dc97d: overmeasure.py, its boundary page, its
selftest), by the role file roles/code_review.md. The judge reads only; it changes nothing.

  fork_measure.py prep            one prepared judge session: it reads its role and rules, never the work
  fork_measure.py fork A|B        one judgement from a fork of the prepared session (look id A or B)
  fork_measure.py cold            one judgement from a cold start: the same reading and the same question in one message
  fork_measure.py check           the three questions, read from the transcripts; exit 1 when one is red
  fork_measure.py blind <transcript.jsonl> <marker>...   red (exit 1) when a prepared session holds evidence of the
                                  work it will judge: a marker of the work in any tool call, tool result or message
  fork_measure.py report          the readings table (fork_readings.json beside this file)

No limit ends a call here: each call is run in the foreground by the measuring run. Raw results: the scratch folder
that SCRATCH names (agent storage, not the repo). Spend is in weighted_v2 tokens (role_launch.run_tokens)."""
import glob
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "rimflow"))
SCRATCH = os.environ.get("FORK_MEASURE_SCRATCH") or os.path.join(
    subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")],
                   capture_output=True, text=True).stdout.strip() or "/nonexistent", "scratch", "reportcards", "fork")
READINGS = os.path.join(HERE, "fork_readings.json")
MODEL = "opus"

# What the judge will judge. The blindness check takes these as the markers of the work.
WORK = ["src/RimMandrake/rimflow/overmeasure.py", "src/RimMandrake/rimflow/selftest_overmeasure.py",
        "design/specs/2026-11-30-overmeasure/boundary.md"]
MARKERS = ["overmeasure", "e1f78dc97d"]

PREP = """You are a fresh reader of a code fix in this repo. You did not make the fix.
This message prepares you. It does not give you the work.

Read these, whole, and nothing else:
1. `src/RimMandrake/rimflow/roles/code_review.md` (your role).
2. In `design/RimMandrake/standing_rulings.md`, the section whose heading starts "## Code is clean when its promises
   are tested" (find the heading line with Grep, then Read from that line to the next "## " heading).
3. `src/RimMandrake/rimflow/fixer_rule.py`.

Do not open any other file. Run no command. Do not look at git. The file to judge comes in the next message.
Reply with the word READY, then in at most four lines the rule that makes a finding significant."""

JUDGE = """Your look id is %(look)s.

Judge this fix now. Read these three files whole, and nothing else:
- the fixed file `src/RimMandrake/rimflow/overmeasure.py`;
- its boundary page `design/specs/2026-11-30-overmeasure/boundary.md`;
- its tests `src/RimMandrake/rimflow/selftest_overmeasure.py`.

Do not read a diff, git history, the ledger or any note. Run no command. Change no file. File nothing.
Decide by your role's rule: does each promise on the page have a test of the same name, and is there a significant
finding (a concrete case: this input, this wrong result) that breaks a stated promise or causes a failure?

Answer in this shape, and stop:
LOOK IDS: <every look id that this conversation has given you, each once>
PROMISES: <count on the page> / WITH A TEST OF THE SAME NAME: <count>
FINDINGS: <each significant finding in one line with its concrete case, or "none">
VERDICT: PASS or VERDICT: REFUSE"""


def claude(prompt, extra):
    """One foreground `claude -p` in the repo root -> (result dict, wall seconds, raw stdout)."""
    argv = ["claude", "-p", "--model", MODEL, "--output-format", "json", "--dangerously-skip-permissions"] + extra
    t0 = time.time()
    p = subprocess.run(argv, input=prompt, capture_output=True, text=True, cwd=ROOT)
    wall = time.time() - t0
    try:
        res = json.loads(p.stdout)
    except ValueError:
        res = {"_unparsed": p.stdout[-2000:], "_stderr": p.stderr[-2000:], "_rc": p.returncode}
    return res, wall, p.stdout


def transcript(session):
    """-> the path of a session's transcript, or None."""
    hits = glob.glob(os.path.join(os.path.expanduser("~/.claude/projects"), "*", session + ".jsonl"))
    return hits[0] if hits else None


def requests(path, skip=()):
    """-> the usage of each API request of a transcript, in order, one per message id (a message's lines repeat it).
    A fork's transcript starts with a copy of the prepared session's lines: `skip` (that session's message ids) leaves
    the fork's own requests."""
    seen, out = set(skip), []
    for line in open(path, encoding="utf-8"):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        m = o.get("message") if isinstance(o, dict) else None
        if o.get("type") != "assistant" or not isinstance(m, dict) or not m.get("usage") or m.get("id") in seen:
            continue
        seen.add(m.get("id"))
        u = m["usage"]
        out.append({k: u.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
                                             "output_tokens")})
    return out


def message_ids(path):
    ids = set()
    for line in open(path, encoding="utf-8"):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if isinstance(o, dict) and isinstance(o.get("message"), dict) and o["message"].get("id"):
            ids.add(o["message"]["id"])
    return ids


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def load():
    try:
        return json.load(open(READINGS, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(key, res, wall, raw, more=None):
    import role_launch as RL
    os.makedirs(SCRATCH, exist_ok=True)
    with open(os.path.join(SCRATCH, key + ".result.json"), "w", encoding="utf-8") as f:
        f.write(raw)
    sid = res.get("session_id")
    tp = transcript(sid) if sid else None
    parent = transcript((more or {}).get("forked_from") or "")
    reqs = requests(tp, message_ids(parent) if parent else ()) if tp else None
    # Trap, measured here: a fork's result["modelUsage"] is the prepared session's usage PLUS the fork's own, so
    # run_tokens(result) counts the preparation again in every fork. result["usage"] is the call's own.
    models = sorted((res.get("modelUsage") or {}).keys())
    try:
        weighted = RL.run_tokens({"usage": res.get("usage")}, model=models[0] if models else None)
        with_parent = RL.run_tokens(res)
    except Exception as e:      # noqa: BLE001 -- an unknown model is a reading, said by name
        weighted = with_parent = "UNMEASURED: %s" % e
    row = {"session": sid, "wall_s": round(wall, 1), "api_ms": res.get("duration_api_ms"), "turns": res.get("num_turns"),
           "is_error": res.get("is_error"), "weighted_v2": weighted, "weighted_v2_by_modelUsage": with_parent,
           "usage": res.get("usage"),
           "models": models,
           "requests": len(reqs) if reqs is not None else "UNMEASURED: no transcript",
           "first_request": reqs[0] if reqs else None, "last_request": reqs[-1] if reqs else None,
           "result_tail": (res.get("result") or "")[-900:]}
    row.update(more or {})
    d = load()
    d[key] = row
    with open(READINGS, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps({k: row[k] for k in ("session", "wall_s", "turns", "weighted_v2", "requests", "first_request")}))
    print(row["result_tail"])


def blind(path, markers):
    """-> the lines of a prepared session's transcript that hold a marker of the work: [] is clean (green)."""
    hits = []
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        low = line.lower()
        for m in markers:
            if m.lower() in low:
                hits.append((n, m))
    return hits


READING_LIST = ["src/RimMandrake/rimflow/roles/code_review.md", "design/RimMandrake/standing_rulings.md",
                "src/RimMandrake/rimflow/fixer_rule.py"]


def off_list_calls(path, allowed):
    """-> the tool calls of a prepared session that are not a Read of a file on its reading list. A marker scan cannot
    see a call that brings in a finding with no path in it; this reads every call (the outside reviewer's case)."""
    ok = {os.path.realpath(os.path.join(ROOT, x)) for x in allowed}
    out, seen = [], set()
    for line in open(path, encoding="utf-8"):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        m = o.get("message") if isinstance(o, dict) else None
        if o.get("type") != "assistant" or not isinstance(m, dict):
            continue
        for b in m.get("content") or []:
            if not isinstance(b, dict) or b.get("type") != "tool_use" or b.get("id") in seen:
                continue
            seen.add(b.get("id"))
            i = b.get("input") or {}
            if b.get("name") == "Read" and os.path.realpath(str(i.get("file_path") or "")) in ok:
                continue
            out.append("%s %s" % (b.get("name"), str(i.get("command") or i.get("file_path") or i)[:160]))
    return out


def main(a):
    if a[:1] == ["prep"]:
        import uuid
        sid = str(uuid.uuid4())
        res, wall, raw = claude(PREP, ["--session-id", sid])
        save("prep", res, wall, raw)
        tp = transcript(sid)
        d = load()
        d["prep"]["transcript_sha_after_prep"] = sha(tp) if tp else None
        json.dump(d, open(READINGS, "w", encoding="utf-8"), indent=1, sort_keys=True)
        return 0
    if a[:1] == ["fork"] and len(a) == 2:
        d = load()
        sid = d["prep"]["session"]
        look = "LOOK-%s-%s" % (a[1], hashlib.sha256(os.urandom(8)).hexdigest()[:6])
        res, wall, raw = claude(JUDGE % {"look": look}, ["--resume", sid, "--fork-session"])
        save("fork_" + a[1], res, wall, raw, {"look": look, "forked_from": sid})
        return 0
    if a[:1] == ["cold"]:
        look = "LOOK-COLD-%s" % hashlib.sha256(os.urandom(8)).hexdigest()[:6]
        res, wall, raw = claude(PREP.split("Do not open any other file.")[0]
                                + "Then go on to the judgement below, in this same turn.\n\n" + JUDGE % {"look": look}, [])
        save("cold", res, wall, raw, {"look": look})
        return 0
    if a[:1] == ["reread"]:      # recompute each row from its kept raw result (no call)
        d = load()
        for k in ("prep", "fork_A", "fork_B", "cold"):
            rp = os.path.join(SCRATCH, k + ".result.json")
            if k in d and os.path.exists(rp):
                raw = open(rp, encoding="utf-8").read()
                keep = {x: d[k][x] for x in ("look", "forked_from", "transcript_sha_after_prep") if x in d[k]}
                save(k, json.loads(raw), d[k]["wall_s"], raw, keep)
        return 0
    if a[:1] == ["check"]:
        d = load()
        prep_t = transcript(d["prep"]["session"])
        rows, red = [], 0

        def put(name, ok, why):
            nonlocal red
            red += 0 if ok else 1
            rows.append("%s  %s: %s" % ("PASS" if ok else "RED ", name, why))
        for k in ("fork_A", "fork_B"):
            f = d[k]
            put("%s-is-a-new-session" % k, f["session"] and f["session"] != d["prep"]["session"],
                "session %s, prepared %s" % (f["session"], d["prep"]["session"]))
            fr = f.get("first_request") or {}
            prep_ctx = sum((d["prep"].get("last_request") or {}).get(x, 0) for x in (
                "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
            put("%s-reads-its-preparation-from-the-cache" % k, fr.get("cache_read_input_tokens", 0) >= 0.9 * prep_ctx > 0,
                "first request read %s from cache, wrote %s; the prepared context was %s" % (
                    fr.get("cache_read_input_tokens"), fr.get("cache_creation_input_tokens"), prep_ctx))
            put("%s-holds-its-preparation" % k, "READY" in open(transcript(f["session"]), encoding="utf-8").read(),
                "its transcript holds the prepared session's READY reply")
        other = d["fork_A"]["look"]
        tb = open(transcript(d["fork_B"]["session"]), encoding="utf-8").read()
        put("fork_B-holds-nothing-of-fork_A", other not in tb and other not in (d["fork_B"]["result_tail"] or ""),
            "fork A's look id %s is %s fork B's transcript and answer" % (
                other, "absent from" if other not in tb else "PRESENT in"))
        put("the-prepared-session-is-unchanged-by-its-forks", sha(prep_t) == d["prep"].get("transcript_sha_after_prep"),
            "sha256 of %s before and after the forks" % os.path.basename(prep_t))
        hits = blind(prep_t, MARKERS + WORK)
        put("the-prepared-session-holds-no-evidence-of-the-work", not hits, "%d marker hit(s) %s" % (len(hits), hits[:3]))
        # the planted fault: the same transcript with one tool call that read the work must read red
        planted = os.path.join(SCRATCH, "planted_prep.jsonl")
        with open(planted, "w", encoding="utf-8") as f:
            f.write(open(prep_t, encoding="utf-8").read())
            f.write(json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "name": "Read", "input": {"file_path": os.path.join(ROOT, WORK[0])}}]}}) + "\n")
        put("the-blind-check-is-red-on-a-planted-read-of-the-work", bool(blind(planted, MARKERS + WORK)),
            "a copy of the prepared transcript with one planted Read of %s" % WORK[0])
        off = off_list_calls(prep_t, READING_LIST)
        put("the-prepared-session-called-only-reads-of-its-reading-list", not off,
            "%d call(s) off the list: %s" % (len(off), off))
        d["check"] = rows
        json.dump(d, open(READINGS, "w", encoding="utf-8"), indent=1, sort_keys=True)
        print("\n".join(rows))
        return 1 if red else 0
    if a[:1] == ["blind"] and len(a) >= 3:
        hits = blind(a[1], a[2:])
        print("RED: %d line(s) hold a marker of the work: %s" % (len(hits), hits[:10]) if hits else
              "GREEN: no marker of the work in %s" % a[1])
        return 1 if hits else 0
    if a[:1] == ["report"]:
        d = load()
        print("%-8s %8s %7s %12s %9s %28s" % ("run", "wall s", "turns", "weighted_v2", "requests", "first request read/write"))
        for k in ("prep", "fork_A", "fork_B", "cold"):
            r = d.get(k)
            if not r:
                print("%-8s UNMEASURED: not run" % k)
                continue
            fr = r.get("first_request") or {}
            print("%-8s %8s %7s %12s %9s %28s" % (k, r["wall_s"], r["turns"], r["weighted_v2"], r["requests"],
                  "%s / %s" % (fr.get("cache_read_input_tokens"), fr.get("cache_creation_input_tokens"))))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
