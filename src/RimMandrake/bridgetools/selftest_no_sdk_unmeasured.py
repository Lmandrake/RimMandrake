"""selftest_no_sdk_unmeasured.py - a selftest that cannot build its C# core (no .NET SDK, a build error) is booked
UNMEASURED by run_selftests, never FAIL.

Bridge code review 2026-12-13, exit-one-deviation-record-selftest-no-sdk and exit-one-patch-switch-selftest-no-sdk:
both printed "COULD NOT LOOK" and exited 1 without run_selftests' UNMEASURED_PHRASE, so the sweep counted a FAIL.
Each selftest's main() is run with its build replaced by one that raises, and its output is read by
run_selftests.classify. Offline: nothing is built.
"""
import io
import os
import sys
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import run_selftests  # noqa: E402

FAILS = []


def no_sdk():
    raise RuntimeError("no .NET SDK found (test)")


for name in ("selftest_deviation_record", "selftest_patch_switch"):
    mod = __import__(name)
    mod.units = no_sdk
    out = io.StringIO()
    with redirect_stdout(out):
        rc = mod.main()
    got = run_selftests.classify(rc, out.getvalue())[0]
    ok = got == "UNMEASURED"
    print("%s %s with no SDK reads %s (rc %s): %s" % ("ok  " if ok else "FAIL", name, got, rc, out.getvalue().strip()[:200]))
    if not ok:
        FAILS.append(name)
print("selftest_no_sdk_unmeasured: %s" % ("PASS" if not FAILS else "FAIL " + ", ".join(FAILS)))
sys.exit(1 if FAILS else 0)
