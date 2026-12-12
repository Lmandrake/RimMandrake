#!/usr/bin/env python3
"""selftest_ash_mound_visible.py -- T_ASH_MOUND_VISIBLE: a player SEES a mound where ash buried supplies.

Bar ash: "A player sees ash drift onto exposed paths, sees a mound where supplies are buried and can recover those
supplies by clearing the ash."

The danger (judge look LOOK-Ignition-live_game-1-e8a693, sealed refusal ash f082395126168b79): at commit 2f31684b the ash
buried the stacks of sc_ash in Moving Dunes caches (RM_Dunes_BuriedCache at (71,14), (71,16), (72,13)), but that cache
has drawerType None and selectable false ("The bump sprite is owed art"), and nothing in Ignition drew a mound. The
station capture showed only the same ash clumps on the buried cells as on their neighbours. The scene's mound_marks rows
read only that the cache thing exists, so they passed a mound nobody could see.

Each check below names what it guards:
  def        Ignition defines its own mound, RM_AshMound: a thing that draws (drawerType not None), can be selected to
             read what lies under it, is Ethereal (so ash never buries it and no pawn hauls it), and draws above the
             ash clumps (altitude index > Filth's) and below standing plants (< LowPlant's).
  own art    the mound has its own texture in the mod (not the dev fixtures' texture).
  generator  the placeholder generator meets the mound pixel checks even when the installed art is still good.
  ash heap   the mound is a slumped heap of the same ash as the grey cover around it. Of its opaque pixels (after the def
             tint): at least 90% are neutral (HSV saturation <= 0.20); the median value lies within 0.07 of the cover's
             grey (RM_AshCoverLook.Grey); at most 3% are near-white (value >= 0.85); the shading is soft (the 90th minus
             the 10th percentile of value between 0.05 and 0.24) with the lit top (90th percentile) at most 0.15 over the
             cover's grey; its edge fades over a wide foot (at least 25% of its drawn pixels are partly clear, alpha
             0.05 .. 0.9); it is low and wide (its opaque part at least 1.25 times as wide as deep) and drawn wider
             than its cell (drawSize at least 1.8), with a shader that blends partial alpha (Transparent): the
             default Cutout shader alpha-tests at one half, and the live look on Steve2 (2026-12-12) showed the soft
             foot cut away to a hard-edged white puff 1.3 cells wide that read as a cloud. The dangers: the first mound was a pale glossy dome that a fresh
             judge (2026-12-12) read as "eggs or snowballs"; the next, with a lit crown, a dark shaded side, a hard
             outline and a ground shadow (span 0.25 or more, then required here), the user read at the walk as "conical
             boulders need to look more like slumped ash" (ArchBig, 2026-12-12). A flat disc fails the span floor; a
             lit, hard-edged boulder fails the span ceiling and the foot.
  wiring     Ignition's game code spawns RM_AshMound where it buries a stack under ash, and takes it away when that
             cell's ash cache is gone (RM_DunesAdapter.AshCacheAt). The compiled burial check exercises the real
             placement method: a no-op can leave the source wiring intact while showing the player no mound.
  scene      sc_ash reads the spawned RM_AshMound on each buried stack's cell. decide() passes GOOD, fails a game where
             the cache buries the stack but no mound shows (the judged fault), and fails a mound left standing after the
             sweep or the rain gave the stack back.
Exit 0 green, 1 red.

    python3 src/RimMandrake/Ignition/selftest_ash_mound_visible.py [--root <tree>]
"""
from __future__ import annotations

import argparse
import colorsys
import copy
import glob
import importlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_fire_start_mark_visible as M  # noqa: E402  (ALT, thing_def, parse_color, read_png_rgba)

from selftest_ignition import check_ash_depth_provider, find_dotnet  # noqa: E402

MOUND = "RM_AshMound"
MIN_OPAQUE_SHARE = 0.15
ASH_LAYER, PLANT_LAYER = "Filth", "LowPlant"
NEUTRAL_SHARE, NEUTRAL_SAT, ASH_MEDIAN, WHITE_VAL, WHITE_MAX, SHADE_SPAN, CROWN_MAX, OPAQUE = (
    0.90, 0.20, 0.07, 0.85, 0.03, (0.05, 0.24), 0.15, 0.5)
FOOT_SHARE, WIDE, DRAW_MIN = 0.25, 1.25, 1.8
SOFT_SHADERS = ("Transparent", "TransparentPostLight")


def cover_grey(ign: str) -> float:
    src = open(os.path.join(ign, "Source", "Kernel", "RM_AshCoverLook.cs"), encoding="utf-8").read()
    return float(re.search(r"const double Grey = ([0-9.]+);", src).group(1))

FAILS: list[str] = []


def check(ok: bool, what: str) -> None:
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def check_def(ign: str) -> None:
    defs = os.path.join(ign, "Defs")
    td = M.thing_def(defs, MOUND)
    check(td is not None, "def: %s is defined under %s" % (MOUND, defs))
    if td is None:
        return
    check((td.findtext("drawerType") or "RealtimeOnly") != "None", "def: the mound draws (drawerType %r)"
          % td.findtext("drawerType"))
    check((td.findtext("selectable") or "").strip().lower() == "true", "def: the mound can be selected")
    check((td.findtext("category") or "") == "Ethereal", "def: the mound is Ethereal (never buried, never hauled)")
    layer = td.findtext("altitudeLayer") or "Item"
    check(M.ALT.get(layer, -1) > M.ALT[ASH_LAYER], "def: the mound's layer %s draws above the ash clumps (%s)"
          % (layer, ASH_LAYER))
    check(M.ALT.get(layer, 99) < M.ALT[PLANT_LAYER], "def: the mound's layer %s draws below standing plants (%s)"
          % (layer, PLANT_LAYER))
    tex = td.findtext("graphicData/texPath") or ""
    fixture = M.thing_def(defs, "RM_IgnitionFixtureBase", abstract=True)
    fixture_tex = fixture.findtext("graphicData/texPath") if fixture is not None else None
    check(bool(tex) and tex != fixture_tex, "own art: the mound's texture %r is not the fixtures' %r" % (tex, fixture_tex))
    png = os.path.join(ign, "Textures", tex + ".png")
    check(os.path.isfile(png), "own art: the mound's texture is in the mod (%s)" % os.path.relpath(png, ign))
    if not os.path.isfile(png):
        return
    tint = M.parse_color(td.findtext("graphicData/color"))
    try:
        px, width = read_heap_png(png)
    except (OSError, ValueError) as e:
        check(False, "stands out: the texture could not be read: %s" % e)
        return
    check_heap_pixels(px, width, tint, cover_grey(ign), "installed texture")
    ds = re.findall(r"[0-9.]+", td.findtext("graphicData/drawSize") or "1")
    check(bool(ds) and min(float(x) for x in ds) >= DRAW_MIN,
          "ash heap: the mound is drawn wider than its cell (drawSize %s, at least %.1f)" % (ds, DRAW_MIN))
    shader = (td.findtext("graphicData/shaderType") or "Cutout").strip()
    check(shader in SOFT_SHADERS,
          "ash heap: the mound draws with a shader that blends its soft foot (%s, one of %s; Cutout cuts it at half alpha)"
          % (shader, "/".join(SOFT_SHADERS)))


def read_heap_png(path: str) -> tuple[list, int]:
    with Image.open(path) as image:
        return M.read_png_rgba(path), image.width


def check_heap_pixels(px, width: int, tint, grey: float, source: str) -> None:
    print("ash heap: checking %s" % source)
    drawn = [a / 255.0 for _r, _g, _b, a in px if a / 255.0 > 0.05]
    soft = sum(1 for a in drawn if a < 0.9) / float(max(1, len(drawn)))
    check(soft >= FOOT_SHARE, "ash heap: %.0f%% of the drawn pixels are partly clear, a soft foot into the cover (need >= %.0f%%)"
          % (100 * soft, 100 * FOOT_SHARE))
    xs = [k % width for k, p in enumerate(px) if p[3] / 255.0 >= OPAQUE]
    ys = [k // width for k, p in enumerate(px) if p[3] / 255.0 >= OPAQUE]
    if xs:
        wide = (max(xs) - min(xs) + 1) / float(max(ys) - min(ys) + 1)
        check(wide >= WIDE, "ash heap: the heap is low and wide (%.2f times as wide as deep, need >= %.2f)" % (wide, WIDE))
    sats, vals = [], []
    for r, g, b, a in px:
        if a / 255.0 < OPAQUE:
            continue
        _h, sat, val = colorsys.rgb_to_hsv(r / 255.0 * tint[0], g / 255.0 * tint[1], b / 255.0 * tint[2])
        sats.append(sat)
        vals.append(val)
    check(len(vals) >= len(px) * MIN_OPAQUE_SHARE, "ash heap: the mound covers at least 15%% of its picture (%d of %d pixels opaque)"
          % (len(vals), len(px)))
    if not vals:
        return
    vals.sort()
    n = len(vals)
    neutral = sum(1 for x in sats if x <= NEUTRAL_SAT) / float(n)
    median, white = vals[n // 2], sum(1 for x in vals if x >= WHITE_VAL) / float(n)
    span = vals[int(n * 0.9)] - vals[int(n * 0.1)]
    check(neutral >= NEUTRAL_SHARE, "ash heap: %.0f%% of the mound's pixels are neutral grey (need >= %.0f%%)"
          % (100 * neutral, 100 * NEUTRAL_SHARE))
    check(abs(median - grey) <= ASH_MEDIAN, "ash heap: the mound's median value %.2f is the cover's grey %.2f (within %.2f)"
          % (median, grey, ASH_MEDIAN))
    check(white <= WHITE_MAX, "ash heap: %.1f%% of the mound's pixels are near-white (at most %.0f%%: a white dome reads as"
          " eggs)" % (100 * white, 100 * WHITE_MAX))
    crown = vals[int(n * 0.9)]
    check(crown <= grey + CROWN_MAX, "ash heap: the lit top (90th percentile of value) is %.2f, at most %.2f over the "
          "cover's grey: a lit crown drew as a pale stone (Steve1, 2026-12-12)" % (crown, CROWN_MAX))
    check(SHADE_SPAN[0] <= span <= SHADE_SPAN[1], "ash heap: the shading spans %.2f in value, soft (%.2f .. %.2f): a hard lit "
          "crown over a dark side read as a boulder" % ((span,) + SHADE_SPAN))


def check_generator(ign: str) -> None:
    generator = os.path.join(ign, "make_ash_mound_texture.py")
    with tempfile.TemporaryDirectory() as temp:
        png = os.path.join(temp, "mound.png")
        try:
            subprocess.run([sys.executable, generator, png], check=True)
            pixels, width = read_heap_png(png)
        except (OSError, subprocess.CalledProcessError, ValueError) as exc:
            check(False, "generator: could not generate and read the mound PNG: %s" % exc)
            return
    check_heap_pixels(pixels, width, M.parse_color(None), cover_grey(ign), "generator output")


def _strip_comments(src: str) -> str:
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", src, flags=re.S)


def check_wiring(ign: str) -> None:
    game = os.path.join(ign, "Source", "Game")
    srcs = {os.path.basename(p): _strip_comments(open(p, encoding="utf-8").read())
            for p in glob.glob(os.path.join(game, "*.cs"))}
    sky = srcs.get("HeatAshSky.cs", "")
    m = re.search(r"void BuryAt\(IntVec3 c\)\s*\{(.*?)\n        \}", sky, flags=re.S)
    body = m.group(1) if m else ""
    check(bool(m), "wiring: HeatAshSky.cs has BuryAt, the ash burial path")
    b, p = body.find("BuryAsh("), body.find("PlaceAshMound(")
    check(b >= 0 and p > b,
          "wiring: BuryAt places the mound (PlaceAshMound) where BuryAsh buries the stack")
    place = [n for n, s in srcs.items() if re.search(r"void PlaceAshMound\(IntVec3", s)]
    check(bool(place) and any(MOUND in s or "AshMoundDefName" in s for s in srcs.values()),
          "wiring: PlaceAshMound is defined and spawns %s (in %s)" % (MOUND, place))
    clear = [n for n, s in srcs.items() if re.search(r"void ClearGoneAshMounds\(", s) and "AshCacheAt(" in s]
    check(bool(clear), "wiring: ClearGoneAshMounds takes a mound away when its cell's ash cache is gone (reads "
          "RM_DunesAdapter.AshCacheAt)")
    calls = re.findall(r"ClearGoneAshMounds\(\)\s*;", sky)
    check(len(calls) >= 1, "wiring: the ash step calls ClearGoneAshMounds (%d calls in HeatAshSky.cs)" % len(calls))


def check_scene(ign: str) -> None:
    for p in (ign, os.path.join(ign, "scenes"), os.path.join(ign, "..", "Utils")):
        sys.path.insert(0, p)
    for mod in ("sc_ash", "common", "whole_reads", "selftest_ignition_scenes"):
        sys.modules.pop(mod, None)
    sc = importlib.import_module("sc_ash")
    import common as K
    rows = sc.decide(copy.deepcopy(sc.GOOD))
    bad = [r["id"] for r in rows if r["verdict"] != "PASS"]
    check(not bad, "scene: decide(GOOD) passes every row (not passing: %s)" % bad)

    def verdict_of(row_id, readings):
        for r in sc.decide(readings):
            if r["id"].split(":")[-1] == row_id:
                return r["verdict"]
        return "NO ROW"

    for k in ("A", "B", "C"):
        key = "P3.%s.shown" % k
        unseen = copy.deepcopy(sc.GOOD)
        unseen[key] = []
        check(key in sc.GOOD and verdict_of("mound_marks_" + k, unseen) == "FAIL",
              "scene: the cache buries %s but no mound shows -> mound_marks_%s FAIL (got %s)"
              % (k, k, verdict_of("mound_marks_" + k, unseen)))
    for row, key in (("sweep_recovers_A", "K1.A.shown"), ("rain_recovers_B", "K5.B.shown")):
        left = copy.deepcopy(sc.GOOD)
        left[key] = ["thing:%s900" % MOUND]
        check(key in sc.GOOD and verdict_of(row, left) == "FAIL",
              "scene: a mound left standing after the stack came back -> %s FAIL (got %s)" % (row, verdict_of(row, left)))
    gone = copy.deepcopy(sc.GOOD)
    gone["K1.C.shown"] = []
    check(verdict_of("dry_control_C", gone) == "FAIL",
          "scene: the untouched C loses its mound -> dry_control_C FAIL (got %s)" % verdict_of("dry_control_C", gone))

    import selftest_ignition_scenes as T
    s = T.FakeSession()
    rd = K.Reader(s)
    real_things = sc.W.things
    asked = []

    def spy(s_, rd_, key, cell, defname, r=0):
        asked.append((key, defname))
        return real_things(s_, rd_, key, cell, defname, r)

    sc.W.things = spy
    try:
        sc.collect(s, rd)
    finally:
        sc.W.things = real_things
    for k in ("A", "B", "C"):
        check(("P3.%s.shown" % k, MOUND) in asked, "scene: collect() reads %s on %s's cell at P3" % (MOUND, k))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", help="a repo tree to test (default: this file's repo)")
    a = ap.parse_args(argv)
    ign = os.path.join(a.root, "src", "RimMandrake", "Ignition") if a.root else HERE
    check_def(ign)
    check_generator(ign)
    check_wiring(ign)
    dotnet = find_dotnet()
    if dotnet is None:
        check(False, "burial: dotnet SDK is required to check mound placement")
    else:
        ok, _ = check_ash_depth_provider(dotnet, Path(ign) / "Source" / "Game" / "DunesAdapter.cs")
        check(ok, "burial: a successfully buried stack has a mound on its cell")
    try:
        check_scene(ign)
    except Exception as e:  # a scene that cannot be read is red, never skipped
        check(False, "scene: sc_ash could not be checked: %s: %s" % (type(e).__name__, e))
    print("%s: %d failing" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
