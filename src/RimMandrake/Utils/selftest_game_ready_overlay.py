#!/usr/bin/env python3
"""Selftest for game_ready.py and capture_overlay.py (page: design/specs/2026-12-17-game-ready-overlay/boundary.md).
Plain script: each t_<promise> prints PASS/FAIL; exit 0 when all pass. No socket is opened. Overlay tests need Pillow
and print SKIP (and pass) without it."""
import atexit
import io
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_ready
import capture_overlay

try:
    from PIL import Image
except ImportError:
    Image = None

TMP = tempfile.mkdtemp(prefix="gro_")
atexit.register(shutil.rmtree, TMP, True)


class Fake:
    """Fake bridge: states is the sequence get_ui_state answers (last repeats); start_to is the state after start/load."""
    def __init__(self, states, after_menu="Entry", after_start="Playing", refuse=None):
        self.state, self.after_menu, self.after_start, self.refuse = states, after_menu, after_start, refuse
        self.calls = []

    def __call__(self, tool, params):
        self.calls.append((tool, params))
        if tool == "rimworld/get_ui_state":
            return {"content": [{"text": json.dumps({"programState": self.state})}]}
        if tool == "rimworld/go_to_main_menu":
            self.state = self.after_menu
            return {"success": True}
        if tool in ("rimworld/start_debug_game_ready", "rimworld/load_game_ready"):
            if self.refuse:
                return {"success": False, "message": self.refuse}
            self.state = self.after_start
            return {"success": True}
        raise AssertionError(tool)

    def tools(self):
        return [c[0] for c in self.calls]


def drive(fake, argv):
    t = [0.0]

    def sleep(s):
        t[0] += s
    out = io.StringIO()
    rc = game_ready.run(fake, argv, sleep=sleep, clock=lambda: t[0], out=out)
    return rc, out.getvalue().strip()


def t_debug_leaves_a_playing_game():
    seen = 0
    for st in ("Playing", "Entry", "Weird"):
        f = Fake(st)
        rc, o = drive(f, ["debug"])
        d = json.loads(o)
        assert rc == 0 and d["ok"] and d["from_state"] == st and d["steps"] and "seconds" in d, (st, rc, o)
        assert ("rimworld/go_to_main_menu" in f.tools()) == (st == "Playing"), (st, f.tools())
        assert f.tools()[-2] == "rimworld/start_debug_game_ready" or "rimworld/start_debug_game_ready" in f.tools()
        seen += 1
    print("  cases=%d" % seen)


def t_debug_fails_fast_with_the_last_state():
    rc, o = drive(Fake("Playing", after_menu="Playing"), ["debug"])
    assert rc == 1 and o.startswith("FAIL:") and "\n" not in o and "Entry" in o and "Playing" in o, o
    rc, o = drive(Fake("Entry", after_start="Entry"), ["debug", "--timeout", "10"])
    assert rc == 1 and o.startswith("FAIL:") and "wait Playing" in o and "Entry" in o, o
    rc, o = drive(Fake("Entry", refuse="nope"), ["debug"])
    assert rc == 1 and "refused: nope" in o, o


def t_load_passes_ignore_flag():
    f = Fake("Entry")
    assert drive(f, ["load", "S1"])[0] == 0
    p = [c[1] for c in f.calls if c[0] == "rimworld/load_game_ready"][0]
    assert p["saveName"] == "S1" and "ignoreModCompatibility" not in p, p
    f = Fake("Entry")
    assert drive(f, ["load", "S1", "--ignore-mod-compat"])[0] == 0
    p = [c[1] for c in f.calls if c[0] == "rimworld/load_game_ready"][0]
    assert p["ignoreModCompatibility"] is True, p


def t_load_hints_on_mod_refusal():
    yes = ["Save has missing mods: Foo", "mod list mismatch", "Mod version differs", "mods not loaded", "Mod compatibility check failed"]
    no = ["save file not found", "game is busy", "Model failed"]
    for r in yes:
        rc, o = drive(Fake("Entry", refuse=r), ["load", "S"])
        assert rc == 1 and "--ignore-mod-compat" in o, (r, o)
    for r in no:
        rc, o = drive(Fake("Entry", refuse=r), ["load", "S"])
        assert rc == 1 and "--ignore-mod-compat" not in o, (r, o)
    print("  cases=%d" % (len(yes) + len(no)))


# ---- overlay ----
BG = (10, 20, 30)


def _reading(**kw):
    d = {"success": True, "screen": {"w": 200, "h": 100}, "cellPx": 10.0,
         "origin": {"x": 0, "z": 0, "sx": 20.0, "sy": 90.0},
         "view": {"minX": 0, "minZ": 0, "maxX": 14, "maxZ": 7},
         "things": [{"id": "T1", "def": "Wall", "x": 3, "z": 2, "sx": 55.0, "sy": 65.0}]}
    d.update(kw)
    return d


def _img(path, size=(200, 100)):
    Image.new("RGB", size, BG).save(path)


def _run(reading, size=(200, 100), every=5, name="a"):
    src = os.path.join(TMP, name + ".png")
    _img(src, size)
    before = open(src, "rb").read()
    out = os.path.join(TMP, name + "_o.png")
    res = capture_overlay.overlay(src, reading, out, every)
    return src, before, out, res, Image.open(out).convert("RGB")


def _skip():
    if Image is None:
        print("  SKIP: Pillow not importable")
        return True
    return False


def t_overlay_grid_on_predicted_pixels():
    if _skip():
        return
    _, _, _, res, im = _run(_reading(things=[]))
    # vertical edges at x=0..15 -> sx = 20 + 10x; row sampled between horizontal lines (y=45 is z=4.5 mid-cell)
    y = 45
    bad = 0
    for x in range(0, 16):
        X = 20 + 10 * x
        if im.getpixel((X, y)) == BG:
            bad += 1
        if x < 15 and im.getpixel((X + 5, y)) != BG:
            bad += 1   # cell interior stays clean
    assert bad == 0, bad
    # horizontal edges z=0..8 -> sy = 90 - 10z; sample a column mid-cell (sx=25 is x=0.5)
    for z in range(0, 9):
        Y = 90 - 10 * z
        assert im.getpixel((25, Y)) != BG, z
    heavy, thin = im.getpixel((20 + 50, 12)), im.getpixel((20 + 40, 12))   # x=5 heavy, x=4 thin
    assert heavy != thin and sum(heavy) > sum(thin) - 1, (heavy, thin)
    h_row, t_row = im.getpixel((105, 90 - 50)), im.getpixel((105, 90 - 40))   # z=5 heavy, z=4 thin
    assert h_row == heavy and t_row == thin, (h_row, t_row, heavy, thin)
    _, _, _, _, im3 = _run(_reading(things=[]), every=3, name="every3")
    assert im3.getpixel((20 + 30, 15)) == heavy and im3.getpixel((20 + 50, 15)) == thin, "column --every=3"
    assert im3.getpixel((105, 90 - 30)) == heavy and im3.getpixel((105, 90 - 50)) == thin, "row --every=3"
    assert res["grid_cells"] == 15 * 8, res
    print("  worst mismatch=%d limit=0 lines=%d" % (bad, 16 + 9))


def t_overlay_draws_things():
    if _skip():
        return
    _, _, _, res, im = _run(_reading())
    n = sum(1 for dx in range(-4, 30) for dy in range(-8, 8) if im.getpixel((55 + dx, 65 + dy)) != BG)
    assert res["things_drawn"] == 1 and n > 20, (res, n)
    print("  non-background px near thing=%d limit>20" % n)


def t_overlay_counts_offscreen():
    if _skip():
        return
    th = _reading()["things"] + [
        {"id": "L", "def": "x", "x": -9, "z": 0, "sx": -5.0, "sy": 50.0},
        {"id": "B", "def": "x", "x": 0, "z": -9, "sx": 50.0, "sy": 150.0}]
    _, _, _, res, _ = _run(_reading(things=th))
    assert res["things_drawn"] == 1 and res["things_offscreen"] == 2, res


def t_overlay_scales():
    if _skip():
        return
    _, _, _, res, im = _run(_reading(), size=(400, 200), name="big")
    assert res["scale"] == [2.0, 2.0] and im.size == (400, 200), res
    # vertical edge x=1 at sx=30 -> 60 in the 2x image; interior x=45 is clean
    assert im.getpixel((60, 90)) != BG and im.getpixel((50, 90)) == BG
    n = sum(1 for dx in range(-4, 40) for dy in range(-12, 12) if im.getpixel((110 + dx, 130 + dy)) != BG)
    assert n > 20 and res["things_drawn"] == 1, n


def t_overlay_keeps_input():
    if _skip():
        return
    src, before, out, res, _ = _run(_reading(), name="keep")
    assert open(src, "rb").read() == before and out != src and os.path.exists(out)
    try:
        capture_overlay.overlay(src, _reading(), src)
    except ValueError:
        pass
    else:
        raise AssertionError("overwrote input")
    assert open(src, "rb").read() == before
    # CLI: one JSON line
    rj = os.path.join(TMP, "r.json")
    json.dump(_reading(), open(rj, "w"))
    old = sys.stdout
    sys.stdout = io.StringIO()
    try:
        rc = capture_overlay.main([src, rj, "--out", os.path.join(TMP, "cli.png")])
        line = sys.stdout.getvalue().strip()
    finally:
        sys.stdout = old
    assert rc == 0 and json.loads(line)["ok"], line


def main():
    tests = [(fn.__name__, fn) for fn in (
        t_debug_leaves_a_playing_game,
        t_debug_fails_fast_with_the_last_state,
        t_load_passes_ignore_flag,
        t_load_hints_on_mod_refusal,
        t_overlay_grid_on_predicted_pixels,
        t_overlay_draws_things,
        t_overlay_counts_offscreen,
        t_overlay_scales,
        t_overlay_keeps_input,
    )]
    bad = 0
    for k, fn in tests:
        try:
            fn()
            print("PASS", k)
        except Exception as ex:  # noqa: BLE001 - report every failure
            bad += 1
            print("FAIL", k, repr(ex))
    print("%d tests, %d failed" % (len(tests), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
