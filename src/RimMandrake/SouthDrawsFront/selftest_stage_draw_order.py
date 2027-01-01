#!/usr/bin/env python3
"""Tests of the exit code of stage_draw_order_live.py: 0 every scene holds, 2 UNMEASURED. The game is stood in for: no bridge, no game.

    python3 src/RimMandrake/SouthDrawsFront/selftest_stage_draw_order.py
"""
import os
import sys
import tempfile
from contextlib import redirect_stdout
from io import StringIO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage_draw_order_live as S  # noqa: E402


class Game:
    """A game with a map and without Long Shade or the Watchers: it knows no shadespire."""

    def __init__(self, _name):
        pass

    def call(self, tool, **_):
        return {"success": True, "defs": []} if tool == "jawa/get_defs" else {"success": True}

    def static(self, _method):
        return ""


def run(scenes):
    """main() with these scenes, every judged scene holding -> its exit code."""
    was = S.Game, S.P.read, S.P.judge, S.time.sleep, sys.argv
    S.Game, S.P.read, S.P.judge, S.time.sleep = Game, lambda _s: {}, lambda *_: (0, ["ok"]), lambda _s: None
    try:
        with tempfile.TemporaryDirectory() as out, redirect_stdout(StringIO()):
            sys.argv = ["stage", "--game", "none", "--out", out, "--no-map", "--no-pictures", "--scenes", scenes]
            return S.main()
    finally:
        S.Game, S.P.read, S.P.judge, S.time.sleep, sys.argv = was


def t_a_run_that_judged_no_scene_is_unmeasured():
    code = run("watchers")
    assert code == 2, "no scene was judged, and the exit code is %s" % code


def t_a_scene_left_out_beside_a_judged_one_keeps_the_result():
    code = run("walk,watchers")
    assert code == 0, code


if __name__ == "__main__":
    bad = 0
    for name, test in [(k, v) for k, v in globals().items() if k.startswith("t_")]:
        try:
            test()
            print("ok   " + name)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (name, type(e).__name__, e))
    print("%d check(s) failed" % bad if bad else "all green")
    sys.exit(bool(bad))
