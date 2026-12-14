#!/usr/bin/env python3
"""selftest_companion_failed_log_kept.py - exit 0 when selftest_companion_stage.py runs and its one case "a failed
build's output outlives the next build" reads ok; else 1.

STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_DBKZZP: the steward's alarm cited companion_stage.log for a build that failed
at 2026-12-14T08:43Z; the next build (a success, 15 min later) overwrote that file, so the failure's cause could not be
read. This file is the item's narrow outcome check; the case itself lives in selftest_companion_stage.py.
"""
import os
import subprocess
import sys

CASE = "ok    a failed build's output outlives the next build"


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    r = subprocess.run([sys.executable, os.path.join(here, "selftest_companion_stage.py")], capture_output=True,
                       text=True)
    seen = any(line.startswith(CASE) for line in r.stdout.splitlines())
    print("selftest_companion_stage.py rc=%d; case %s" % (r.returncode, "ok" if seen else "not ok or absent"))
    return 0 if seen and r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
