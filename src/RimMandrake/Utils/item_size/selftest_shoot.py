#!/usr/bin/env python3
"""Tests of shoot.py, the program that takes the pictures of the item size test. The game is stood in for: no bridge, no game.

    python3 src/RimMandrake/Utils/item_size/selftest_shoot.py
"""
import json
import sys
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shoot as S  # noqa: E402


class Game:
    """Takes each call and writes each picture that is asked for. `bad` is the answer to the first spawn of items."""

    def __init__(self, bad=None):
        self.bad, self.asked, self.spawns = bad, [], []

    def call(self, tool, **a):
        self.asked.append((tool, a))
        if tool == "jawa/time_clock":
            return {"ticksGame": 1000}
        if tool == "jawa/spawn_batch" and a["ops"].startswith("RMTest_"):
            self.spawns.append(a["ops"].split(";"))
            if len(self.spawns) == 1 and self.bad:
                return self.bad
            return {"success": True, "spawned": len(self.spawns[-1])}
        if tool == "jawa/artboard_capture":
            folder, name = a["path"].rsplit("\\", 1)
            (Path(folder) / name).write_bytes(b"png")
        return {"success": True}


def page_run(game):
    """main() --page on this game -> (exit code, manifest rows, picture names)."""
    stubs = {"repaint_live": SimpleNamespace(brief=lambda r: "", new_map=lambda *_: True, win=str),
             "stage_draw_order_live": SimpleNamespace(Game=lambda _name: game)}
    was, argv = {k: sys.modules.get(k) for k in stubs}, sys.argv
    sys.modules.update(stubs)
    try:
        with tempfile.TemporaryDirectory() as t, redirect_stdout(StringIO()):
            sys.argv = ["shoot.py", "--game", "none", "--out", t, "--page"]
            code = S.main()
            return code, json.loads((Path(t) / "manifest.json").read_text()), sorted(p.name for p in Path(t).glob("*.png"))
    finally:
        sys.argv = argv
        for k, v in was.items():
            sys.modules.pop(k) if v is None else sys.modules.update({k: v})


def t_every_scene_that_landed_is_pictured():
    code, rows, pics = page_run(Game())
    assert code == 0 and len(rows) == 5 and pics == sorted(r["file"] for r in rows), (code, len(rows), pics)


def t_a_scene_whose_items_did_not_all_land_is_not_in_the_truth():
    for bad in ({"success": True, "spawned": 8}, {"success": False, "error": "no such def"}):
        game = Game(bad)
        code, rows, pics = page_run(game)
        lost = "roughstone_day_0_38.png"        # the first scene that is spawned
        assert code == 1, ("a spawn fault must not end as a good run", bad, code)
        assert len(rows) == 4 and lost not in pics and lost not in [r["file"] for r in rows], (bad, pics)
        cells = {"%s,1,1" % op.split(":")[1] for op in game.spawns[0]}
        gone = [set(a["rects"].split(";")) for t, a in game.asked if t == "jawa/destroy_batch"]
        assert cells in gone, ("what did land stays on the map", bad)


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
