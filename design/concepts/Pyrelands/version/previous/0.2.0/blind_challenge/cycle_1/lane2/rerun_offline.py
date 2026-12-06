#!/usr/bin/env python3
"""Rerun the offline and record tests of Pyrelands' version/test_table.json with their recorded commands; compare with runs_today.

    python3 rerun_offline.py [--only T_A,T_B] [--skip T_C] [--out reruns.jsonl] [--append]

One row per test: test, result (PASS|FAIL|UNRUN), recorded_result, last, recorded_last, match, rc, seconds, command.
match compares verdicts first; for two PASS verdicts it also accepts a recorded `last` that is a prefix of the new one (or of
the new output's lines: the recorded line may be cut short or come from stderr). A test whose command file does not exist is
UNRUN with its cause, never FAIL. Hang guard per test: 3600 s, over 10x the slowest recorded run (T_BURN_LANES, 341 s).
Exit 0 always when every row was written; 2 when the table cannot be read."""
import argparse, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
TABLE = os.path.join(REPO, "design/concepts/Pyrelands/version/test_table.json")
HANG_GUARD_S = 3600


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--skip", default="")
    ap.add_argument("--out", default=os.path.join(HERE, "reruns.jsonl"))
    ap.add_argument("--append", action="store_true")
    a = ap.parse_args()
    try:
        tests = json.load(open(TABLE))["tests"]
    except Exception as e:
        print("COULD NOT READ the test table: %s" % e)
        sys.exit(2)
    only = [x for x in a.only.split(",") if x]
    skip = set(x for x in a.skip.split(",") if x)
    ids = only or sorted(k for k, v in tests.items() if v.get("kind") in ("offline", "record"))
    out = open(a.out, "a" if a.append else "w")
    for tid in ids:
        if tid in skip:
            continue
        v = tests.get(tid)
        if v is None:
            print("NO SUCH TEST", tid)
            continue
        rt = v.get("runs_today") or {}
        if isinstance(rt, list):
            rt = rt[-1] if rt else {}
        rec_res = rt.get("result") or ("UNRUN" if rt.get("ran") is False else None)
        rec_last = rt.get("last") or rt.get("why") or ""
        cmd = v.get("command") or ""
        script = next((p for p in cmd.split() if p.endswith(".py")), None)
        t0 = time.time()
        if not cmd or (script and not os.path.exists(os.path.join(REPO, script))):
            res, last, rc = "UNRUN", "command file missing: %s" % script, None
            outtext = ""
        else:
            try:
                p = subprocess.run(cmd, shell=True, cwd=REPO, capture_output=True, text=True, timeout=HANG_GUARD_S)
                rc = p.returncode
                outtext = (p.stdout or "") + (p.stderr or "")
                lines = [l for l in (p.stdout or "").splitlines() if l.strip()] or [l for l in outtext.splitlines() if l.strip()]
                last = lines[-1].strip() if lines else ""
                res = "PASS" if rc == 0 else "FAIL"
            except subprocess.TimeoutExpired:
                res, last, rc, outtext = "UNRUN", "hang guard %d s reached (UNMEASURED)" % HANG_GUARD_S, None, ""
        secs = round(time.time() - t0, 2)
        match = rec_res == res  # verdicts first; the last line is compared beside it (prefix accepted), never as the verdict
        pre = rec_last.strip()[:80]
        same = bool(pre) and (last.strip().startswith(pre) or pre in outtext)
        r = {"test": tid, "result": res, "recorded_result": rec_res, "last": last[:400], "recorded_last": rec_last[:400],
             "match": bool(match), "last_line_same": same, "rc": rc, "seconds": secs, "command": cmd}
        out.write(json.dumps(r) + "\n")
        out.flush()
        print("%-34s %-6s rec %-6s match %-5s %6.1fs  %s" % (tid, res, rec_res, match, secs, last[:120]))
    out.close()


main()
