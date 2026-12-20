#!/usr/bin/env python3
"""selftest_control_show_tick_why.py -- `./pipe show <Mod>` prints the tick's reason and live list whole.

    python3 src/RimMandrake/rimflow/selftest_control_show_tick_why.py

Danger guarded: the show cut the tick's reason at 200 characters; the printed release command and the true cause sat past
the cut, and on 2026-11-20 the cut hid that FlowWorks was stuck at an offline stage, not waiting for a free game
(tool_traps.md, gone). Offline: control.tick_detail_lines is the one place show() formats those lines.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import control as C  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


why = "waiting at Stage 3 offline build; " + "detail " * 60 + "release: maturation_dispatch.py void FlowWorks --why x"
live = ["rm-run-%03d" % i for i in range(40)]
got = "\n".join(C.tick_detail_lines({"why": why, "live": live}))
ok(why in got, "the whole tick reason is printed, its release command included")
ok(", ".join(live) in got, "the whole live list is printed")
ok(C.tick_detail_lines({}) == [], "a tick row with no reason and no live list prints nothing")
print("\n%s" % ("ALL PASS" if not FAILS else "%d failed" % len(FAILS)))
sys.exit(1 if FAILS else 0)
