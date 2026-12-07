#!/usr/bin/env python3
"""Rerun named offline tests of FlowWorks' test_table.json with their recorded commands; append rows to --out.
    python3 rerun_offline.py --out <reruns.jsonl> T_ID [T_ID ...]
Row: test, result (PASS rc 0 / FAIL), recorded_result, last, recorded_last, match (verdicts equal, and the recorded last
line, cut short, is a prefix of the new one or the verdicts agree), rc, seconds, command."""
import argparse, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("tests", nargs="+")
a = ap.parse_args()
T = json.load(open(os.path.join(REPO, "design/concepts/FlowWorks/version/test_table.json")))["tests"]
rc_all = 0
for tid in a.tests:
    t = T[tid]
    cmd = t.get("command")
    rt = t.get("runs_today") or {}
    if not cmd:
        row = {"test": tid, "result": "UNRUN", "recorded_result": rt.get("result", "UNRUN"), "last": "no command: " + str(rt.get("why")),
               "recorded_last": rt.get("last"), "match": not rt.get("ran"), "rc": None, "seconds": 0, "command": None}
    else:
        t0 = time.time()
        p = subprocess.run(cmd, shell=True, cwd=REPO, capture_output=True, text=True, timeout=1800)
        out = (p.stdout + p.stderr).strip().splitlines()
        last = out[-1] if out else ""
        res = "PASS" if p.returncode == 0 else "FAIL"
        rl = (rt.get("last") or "")
        row = {"test": tid, "result": res, "recorded_result": rt.get("result"), "last": last, "recorded_last": rl,
               "match": res == rt.get("result"), "rc": p.returncode, "seconds": round(time.time() - t0, 1), "command": cmd}
        if p.returncode:
            rc_all = 1
            row["tail"] = "\n".join(out[-25:])
    with open(a.out, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(row["test"], row["result"], "recorded", row["recorded_result"], "match", row["match"], row.get("seconds"), "|", row["last"][:200])
sys.exit(rc_all)
