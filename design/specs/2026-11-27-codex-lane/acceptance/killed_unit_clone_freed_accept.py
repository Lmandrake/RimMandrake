#!/usr/bin/env python3
"""The outcome check of OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL: a Codex unit killed before its result leaves no scratch
clone for the pool alarm. Runs the promise test `t_a_killed_units_clone_is_freed` of selftest_codex_lane.py (page
design/specs/2026-11-27-codex-lane/boundary.md). Exit 0 holds, 1 fails."""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "src", "RimMandrake", "rimflow")))

import selftest_codex_lane as S  # noqa: E402

try:
    S.t_a_killed_units_clone_is_freed()
    print("HOLDS t_a_killed_units_clone_is_freed")
    rc = 0
except Exception as e:  # noqa: BLE001 - the check's verdict
    print("FAILS t_a_killed_units_clone_is_freed: %s: %s" % (type(e).__name__, e))
    rc = 1
finally:
    shutil.rmtree(S._TMP, ignore_errors=True)
sys.exit(rc)
