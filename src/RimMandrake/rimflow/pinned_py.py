"""pinned_py.py - the ONE name of the Python interpreter RimMandrake's Archmagi units and child processes run.

Owner, 2026-12-19: "I would like all of our Python to be upgraded to the latest version please across all Lodestar
(and all our repo's actually)." Archmagi's pinned interpreter is uv CPython 3.14.7, reached through the `py` shim
below; the system `/usr/bin/python3` is older. Systemd units under Utils/systemd/ spell the same path literally
(a unit file cannot import this); selftest_timer_cost and selftest_units_one_folder check the two agree.
Not for provision_checkbox_venv.py, which builds a --system-site-packages venv over the SYSTEM Python on purpose.
"""
import os
import sys

PINNED_PY = "/home/mandrake/ClaudeWork/python/py"


def interpreter():
    """-> PINNED_PY when it exists on this machine, else the running interpreter (a Mac or a test box has no pin)."""
    return PINNED_PY if os.path.exists(PINNED_PY) else sys.executable
