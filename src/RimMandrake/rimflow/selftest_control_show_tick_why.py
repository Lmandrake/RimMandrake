#!/usr/bin/env python3
"""selftest_control_show_tick_why.py -- `./pipe show <Mod>` prints the tick's reason and live list whole.

    python3 src/RimMandrake/rimflow/selftest_control_show_tick_why.py

Danger guarded: the show cut the tick's reason at 200 characters; the printed release command and the true cause sat past
the cut, and on 2026-11-20 the cut hid that FlowWorks was stuck at an offline stage, not waiting for a free game
(tool_traps.md, gone). Offline: show() reads a temporary control store and a fixture tick.
"""
import os
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import control as C  # noqa: E402
import mod_next as MN  # noqa: E402
import pipeline_control as PC  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


why = "waiting at Stage 3 offline build; " + "detail " * 60 + "release: maturation_dispatch.py void FlowWorks --why x"
live = ["rm-run-%03d" % i for i in range(40)]
reading = {"mods": {"FlowWorks": {"why": why, "live": live}}}
with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, RM_CONTROL_UNSEEDED="1", RM_CONTROL_MODS="FlowWorks"):
    db = os.path.join(td, "control.db")
    C.init(db)
    with patch.object(MN, "tick_reading", return_value=(reading, None, None)), patch.object(C, "game_lines", return_value=[]), \
            patch.object(PC, "do_show", return_value=[]), patch.object(C, "_mod_stage", return_value="offline"):
        got = "\n".join(C.show("FlowWorks", p=db))
ok(why in got, "the whole tick reason is printed, its release command included")
ok(", ".join(live) in got, "the whole live list is printed")
ok(C.tick_detail_lines({}) == [], "a tick row with no reason and no live list prints nothing")
print("\n%s" % ("ALL PASS" if not FAILS else "%d failed" % len(FAILS)))
sys.exit(1 if FAILS else 0)
