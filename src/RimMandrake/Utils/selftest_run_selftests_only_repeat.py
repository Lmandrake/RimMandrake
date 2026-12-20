#!/usr/bin/env python3
"""selftest_run_selftests_only_repeat.py -- `run_selftests.py --only a --only b` runs both, not just b.

    python3 src/RimMandrake/Utils/selftest_run_selftests_only_repeat.py

Danger guarded: a repeated --only silently kept only the last flag's paths and reported PASS 1/1, so a change was called
green on a test set it never ran (skills/live-debugging-proof-harness traps; 6 lessons). Offline: the parser only.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_selftests as RS  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


got = RS._parser().parse_args(["--only", "a.py", "--only", "b.py", "c.py"]).only
ok(got == ["a.py", "b.py", "c.py"], "every --only flag's paths are kept (got %r)" % got)
got = RS._parser().parse_args(["--only", "a.py", "b.py"]).only
ok(got == ["a.py", "b.py"], "one --only with several paths is unchanged (got %r)" % got)
ok(RS._parser().parse_args([]).only is None, "no --only reads as no --only")
print("\n%s" % ("ALL PASS" if not FAILS else "%d failed" % len(FAILS)))
sys.exit(1 if FAILS else 0)
