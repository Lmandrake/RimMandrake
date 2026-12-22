#!/usr/bin/env python3
"""selftest_steve_results.py - offline regression checks for steve_results.py."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import steve_results as SR  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else " | %s" % (detail,)))
    if not cond:
        FAILS.append(name)


tmp = tempfile.mkdtemp(prefix="st_steve_results_")
old_cwd = os.getcwd()
old_root = SR.ROOT
old_argv = sys.argv[:]
try:
    # verdict(): zero-count dict must not read PASS; real PASS/FAIL/UNMEASURED/INVALID stay intact
    zero = {"outcome": "DONE", "rows": [], "counts": {"PASS": 0, "FAIL": 0, "UNMEASURED": 0}}
    v_zero = SR.verdict(zero)
    check("verdict: DONE with all-zero counts is UNMEASURED, never PASS",
          v_zero.startswith("UNMEASURED") and v_zero != "PASS", v_zero)
    check("verdict: DONE with PASS count > 0 is PASS",
          SR.verdict({"outcome": "DONE", "rows": [], "counts": {"PASS": 2, "FAIL": 0}}) == "PASS")
    check("verdict: FAIL beats PASS",
          SR.verdict({"outcome": "DONE", "rows": [{"verdict": "PASS"}, {"verdict": "FAIL"}], "counts": {}}) == "FAIL")
    check("verdict: non-DONE is UNMEASURED with outcome and cause",
          SR.verdict({"outcome": "INVALID", "cause": "CANARY", "rows": [{"verdict": "PASS"}], "counts": {"PASS": 1}})
          == "UNMEASURED (INVALID CANARY)")

    # main(): bare relative --out filename and FAIL/UNMEASURED evidence formatting
    qroot = os.path.join(tmp, "testq")
    os.makedirs(os.path.join(qroot, "done"))
    job_doc = {
        "job": {
            "id": "J20261120T000000Z-abc123",
            "mod": "Mock",
            "submitted": "2026-11-20T00:00:00Z",
            "selector": {"chains": ["c1"]},
        },
        "result": {
            "outcome": "DONE",
            "attempt": "J20261120T000000Z-abc123.a1",
            "artifacts": [{"path": "/tmp/a.html"}],
            "rows": [{"chain": "c1", "row": "r1", "verdict": "FAIL", "detail": "bad | pipe\nsecond line"}],
            "counts": {"FAIL": 1},
        },
    }
    with open(os.path.join(qroot, "done", "j1.json"), "w", encoding="utf-8") as f:
        json.dump(job_doc, f)

    SR.ROOT = qroot
    os.chdir(tmp)
    sys.argv = ["steve_results.py", "--since", "2026-11-12T14:00:00Z", "--out", "results.md"]
    buf = io.StringIO()
    err = None
    try:
        with contextlib.redirect_stdout(buf):
            SR.main()
    except Exception as e:  # noqa: BLE001
        err = e
    out_path = os.path.join(tmp, "results.md")
    check("main: bare relative --out results.md writes without crashing",
          err is None and os.path.isfile(out_path), repr(err))
    if os.path.isfile(out_path):
        lines = [ln for ln in open(out_path, encoding="utf-8").read().splitlines() if ln.startswith("|")]
        data_rows = lines[2:]
        check("main: FAIL row stays one 7-column markdown row (no extra '|' or newline)",
              len(data_rows) == 1 and data_rows[0].count("|") == 8 and "c1/r1:" in data_rows[0],
              data_rows)
    else:
        check("main: FAIL row stays one 7-column markdown row (no extra '|' or newline)", False, "no output file")
finally:
    os.chdir(old_cwd)
    SR.ROOT = old_root
    sys.argv = old_argv
    shutil.rmtree(tmp, ignore_errors=True)

print("ALL PASS" if not FAILS else "FAILED: %s" % FAILS)
sys.exit(1 if FAILS else 0)
