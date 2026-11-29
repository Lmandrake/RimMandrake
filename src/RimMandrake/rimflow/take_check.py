#!/usr/bin/env python3
"""take_check.py: the outcome check of RIMMANDRAKE_TAKE_CONDUCTOR_WAITS_BY_RUN_NOT_PARK_ON_ONE_WINDOW.

    python3 src/RimMandrake/rimflow/take_check.py

0: no dated wait that names the Conductor sits past its date untaken (a lane run launched since the date, or a
   `WINDOW ACT:` note since the wait). 1: one or more do, one line each. 2: could not look (the ledger or the Workshop
   lane's state.json could not be read). The logic is owed.take_late; page
design/specs/2026-11-29-conductor-waits-taken-by-run/boundary.md.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rimflow import owed  # noqa: E402

if __name__ == "__main__":
    sys.exit(owed.take_check_main())
