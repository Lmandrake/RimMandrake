#!/usr/bin/env python3
"""Rerun offline tests of FlowWorks' test_table.json with their recorded commands and compare with runs_today.
    python3 rerun_offline.py --out <reruns.jsonl> [--append] TEST_ID...
One row per test: test, result, recorded_result, last, recorded_last, match, rc, seconds, command. A test with no command
(specified, not built) is written UNRUN with the table's why. Verdicts compare first; a recorded last line matches when
it is a prefix of the rerun's last line or the reverse (the recorded one may be cut short)."""
import argparse, json, os, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
TABLE = os.path.join(REPO, "design/concepts/FlowWorks/version/test_table.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--append", action="store_true")
    ap.add_argument("--timeout", type=int, default=3000, help="hang guard: 10x the slowest recorded run (305 s)")
    ap.add_argument("tests", nargs="+")
    a = ap.parse_args()
    tt = json.load(open(TABLE))["tests"]
    mode = "a" if a.append else "w"
    with open(a.out, mode) as f:
        for tid in a.tests:
            t = tt.get(tid, {})
            rt = t.get("runs_today") or {}
            cmd = t.get("command")
            row = dict(test=tid, recorded_result=rt.get("result"), recorded_last=rt.get("last"), command=cmd)
            if not cmd:
                row.update(result="UNRUN", last="no command: %s" % (rt.get("why") or "none recorded"), match=rt.get("result") in (None, "UNRUN"), rc=None)
            else:
                t0 = time.time()
                try:
                    p = subprocess.run(cmd, shell=True, cwd=REPO, capture_output=True, text=True, timeout=a.timeout)
                    out = [l for l in (p.stdout + "\n" + p.stderr).splitlines() if l.strip()]
                    last = out[-1].strip() if out else ""
                    # the recorded last line is the selftest's summary line: prefer the stdout line that carries it
                    for l in reversed(p.stdout.splitlines()):
                        if l.strip():
                            last = l.strip()
                            break
                    res = "PASS" if p.returncode == 0 else "FAIL"
                    row.update(rc=p.returncode, result=res, last=last[:400], seconds=round(time.time() - t0, 1))
                except subprocess.TimeoutExpired:
                    row.update(rc=None, result="UNMEASURED", last="hang guard %d s reached" % a.timeout, seconds=a.timeout)
                rl = (rt.get("last") or "").strip()
                same_last = bool(rl) and (row["last"].startswith(rl[:60]) or rl.startswith(row["last"][:60]))
                row["match"] = row["result"] == rt.get("result")
                row["last_match"] = same_last
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(tid, row["result"], "recorded", row["recorded_result"], "match", row["match"], "|", row["last"][:160], flush=True)


main()
