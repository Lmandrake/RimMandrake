#!/usr/bin/env python3
"""selftest_host_no_room_is_a_wait.py - the outcome check of RIMMANDRAKE_TRIM_STEVEDESKTOP_WORK_DISK_NINE_RUNS_FILL_IT.

A host with no room for a clone reads "no room" before a launch (a fresh pool_admit on the host), and a launch that
the clone pool refused for room is a wait: no NEVER STARTED attempt, no NEEDS CONDUCTOR line. The two promises live on
design/specs/2026-11-23-list-dispatch/boundary.md; their tests are in selftest_list_dispatch.py, run here alone.

    python3 src/RimMandrake/rimflow/selftest_host_no_room_is_a_wait.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selftest_list_dispatch as T      # noqa: E402

for t in (T.t_a_launch_refused_for_disk_room_is_a_wait, T.t_a_host_reads_its_clone_room_fresh_at_the_tick):
    try:
        t()
    except Exception as e:  # noqa: BLE001 - a test that cannot run is a FAIL
        T.chk(lambda: False, "%s could not run (%s: %s)" % (t.__name__, type(e).__name__, str(e)[:300]))
print("selftest_host_no_room_is_a_wait: %s (%d fail)" % ("PASS" if not T.FAILS else "FAIL", len(T.FAILS)))
sys.exit(1 if T.FAILS else 0)
