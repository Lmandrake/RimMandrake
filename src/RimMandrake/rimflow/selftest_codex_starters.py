#!/usr/bin/env python3
"""selftest_codex_starters.py: promise "every codex start asks the line" of design/specs/2026-11-27-codex-lane/boundary.md
(## Running Codex jobs stop at the line, and every starter of Codex work asks the line). Item
RIMMANDRAKE_FREEZE_RUNNING_CODEX_JOBS_AT_LINE_EVERY_STARTER_ASKS.

The census reads the real tree, then the same tree with one planted file (work_starters.Graph's overlay): each start that
no path into it asks is named, each start that asks (itself, or through every caller) is not, and a stale excuse is red.
No test starts Codex: the census only parses source.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")

import codex_starters as CS  # noqa: E402
import work_starters as WS  # noqa: E402

PLANTED = "rimflow/zz_planted_codex_starts.py"
SOURCE = '''
import subprocess
import codex_advice


def zz_bare():
    subprocess.run(["codex", "exec", "-"])


def zz_asks():
    if codex_advice.gate("zz") != 0:
        return
    subprocess.run(["codex", "exec", "-"])


def zz_helper_one():
    subprocess.run(["codex", "exec", "-"])


def zz_caller_that_asks():
    codex_advice.advice()
    zz_helper_one()


def zz_helper_two():
    subprocess.run(["codex", "exec", "-"])


def zz_two_asks():
    codex_advice.advice()
    zz_helper_two()


def zz_two_blind():
    zz_helper_two()


def zz_door():
    import dispatch_door
    d = dispatch_door.load()
    return d.ask("q")


def zz_inline_door():
    import dispatch_door
    return dispatch_door.load().ask("q")


def zz_agent():
    import dispatch_door
    d = dispatch_door.load()
    return d.agent("q")


def zz_thaw(unit):
    subprocess.run(["systemctl", "--user", "thaw", unit])
'''
FAILS = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else " | %s" % (detail,)))
    if not ok:
        FAILS.append(name)


def main():
    base = WS.Graph(CS.SRC)
    bad = CS.census(graph=base)
    check("every_codex_start_asks_the_line: the tree of now has no start that a path into it does not ask", bad == [], bad)
    g = WS.Graph(CS.SRC, overlay={PLANTED: SOURCE}, share=base)
    got = sorted(line.split()[1] for line in CS.census(graph=g))
    want = ["zz_agent()", "zz_bare()", "zz_door()", "zz_helper_two()", "zz_inline_door()", "zz_thaw()"]
    check("every_codex_start_asks_the_line: a planted codex exec, door ask and thaw that no path asks are named; a "
          "start that asks itself, or whose every caller asks, is not", got == want, got)
    stale = dict(CS.EXCUSED, **{PLANTED + "::zz_asks_nothing": "a planted stale excuse"})
    got = CS.census(graph=g, excused=stale)
    check("every_codex_start_asks_the_line: an excuse that names no start now is red",
          any("EXCUSED names %s::zz_asks_nothing" % PLANTED in line for line in got), got)
    print("\nselftest_codex_starters: %d FAIL" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
