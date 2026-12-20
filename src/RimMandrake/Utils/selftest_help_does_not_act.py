#!/usr/bin/env python3
"""selftest_help_does_not_act.py -- `--help` on a tool prints its usage and changes nothing.

    python3 src/RimMandrake/Utils/selftest_help_does_not_act.py

Danger guarded: three tools read `--help` as "go": modcheck/required_checks.py rebuilt and rewrote required_checks.json
for every mod from the working tree (about 90 s, baking peers' uncommitted scripts into the manifest), testq/steward.py
ran a real steward pass, and art/flyer_census.py ran the whole census (skills traps; lessons
testq-steward-py-has-no-help). Agents were taught to read each tool's source before asking it for help. Offline: the acts
are patched to record, and the census runs against a temp --out.
"""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "modcheck"))
sys.path.insert(0, os.path.join(HERE, "testq"))
FAILS = []


def ok(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def quiet(fn, *a):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            rc = fn(*a)
        except SystemExit as e:
            rc = e.code
    return rc, out.getvalue()


import required_checks as RC  # noqa: E402
acted = []
with patch.object(RC, "build", side_effect=lambda: acted.append("build") or {"mods": {}, "manifest_hash": "x"}), \
        patch.object(RC, "_write", side_effect=lambda m: acted.append("write")):
    for flag in ("--help", "-h"):
        rc, out = quiet(RC.main, [flag])
        ok(rc == 0 and "required_checks" in out, "required_checks.py %s exits 0 and prints its usage" % flag)
ok(acted == [], "required_checks.py --help neither builds nor writes the manifest (did %s)" % acted)

import steward as ST  # noqa: E402
acted = []
with patch.object(ST, "steward_pass", side_effect=lambda: acted.append("pass")), \
        patch.object(ST, "cmd_watch", side_effect=lambda a: acted.append("watch")):
    rc, out = quiet(getattr(ST, "main", lambda argv: ST.cmd_steward(None)), ["--help"])
ok(rc == 0 and "steward" in out, "steward.py --help exits 0 and prints its usage")
ok(acted == [], "steward.py --help runs no steward pass (did %s)" % acted)

with tempfile.TemporaryDirectory() as td:
    csv = os.path.join(td, "census.csv")
    r = subprocess.run([sys.executable, os.path.join(HERE, "art", "flyer_census.py"), "--help", "--out", csv],
                       capture_output=True, text=True, timeout=600)   # budget: class=call (the old census ran ~1 min)
    ok(r.returncode == 0 and "flyer_census" in r.stdout, "flyer_census.py --help exits 0 and prints its usage")
    ok(not os.path.exists(csv), "flyer_census.py --help writes no census")
print("\n%s" % ("ALL PASS" if not FAILS else "%d failed" % len(FAILS)))
sys.exit(1 if FAILS else 0)
