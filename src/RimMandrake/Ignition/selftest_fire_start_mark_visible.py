#!/usr/bin/env python3
"""selftest_fire_start_mark_visible.py -- T_FIRE_START_MARK_VISIBLE: after a large fire the player can SEE the mark.

Bar fire_start_mark: "After a large fire the player finds a mark on the map where the fire started and reads what lit it."

The danger (judge look LOOK-Ignition-live_game-1-704908, sealed refusal fire_start_mark e0ae7e62191fe4ed): at commit
faf9fe90 the mark existed and read right, but nobody could find it. It drew at FloorEmplacement (7), under the ash
(Filth_Ash: altitudeLayer Filth (8), drawSize 3) that every burned start cell gets. It used the vanilla PartySpot
texture tinted dark brown (0.32, 0.16, 0.08), which is also the texture of every Ignition dev fixture. In the walk capture
the mark-only cell (145,105) showed nothing that could be told apart. And sc_fire_start_mark took its picture while 72
fires still burned, with no row that reads what draws at the start cell.

Each check below names what it guards:
  layer     the mark draws above the ash (altitude index > Filth's) and below standing plants (< LowPlant's), so the
            ash of its own fire never covers it and it never z-fights a plant.
  own art   the mark has its own texture in the mod (not the fixtures' PartySpot) that the next checks can read.
  stands out  at least 15% of its picture's pixels, after the def tint, are opaque ember colour (HSV saturation >= 0.5,
            value >= 0.6). Grey ash (saturation ~0) and soil (value ~0.4) are neither, so a 48-px cell shows about 345
            bright pixels against either.
  scene     sc_fire_start_mark plays on until no fire burns in the station, then reads every thing at each start cell
            with its def.altitudeLayer and takes the burned-out picture last. decide() passes GOOD, and fails both a
            game whose mark draws under the ash and a game whose fires still burn at the reading.
Exit 0 green, 1 red.

    python3 src/RimMandrake/Ignition/selftest_fire_start_mark_visible.py [--root <tree>]
"""
from __future__ import annotations

import argparse
import colorsys
import copy
import importlib
import os
import sys
import xml.etree.ElementTree as ET

# Verse.AltitudeLayer in declaration order, read from decompiled 1.6 (Verse/AltitudeLayer.cs), the same list as
# src/RimMandrake/Utils/plant_draw_layers.py ALT.
ALT = {n: i for i, n in enumerate([
    "BelowTerrain", "TerrainEdges", "Terrain", "TerrainScatter", "Floor", "Conduits",
    "FloorCoverings", "FloorEmplacement", "Filth", "Zone", "SmallWire", "LowPlant", "MoteLow",
    "Shadows", "DoorMoveable", "Building", "BuildingBelowTop", "BuildingOnTop", "Item",
    "ItemImportant", "LayingPawn", "PawnRope", "Projectile", "Pawn", "PawnUnused", "PawnState",
    "Blueprint", "MoteOverheadLow", "MoteOverhead", "Gas", "Skyfaller", "Weather",
    "LightingOverlay", "VisEffects", "FogOfWar", "Darkness", "WorldClipper", "Silhouettes",
    "MapDataOverlay", "MetaOverlays"])}
ASH_LAYER = "Filth"          # vanilla Core ThingDefs_Misc/Filth_Various.xml BaseFilth: Filth_Ash draws here
PLANT_LAYER = "LowPlant"     # vanilla Plant_Grass (and the plants that regrow on the scar)
EMBER_SHARE = 0.15
EMBER_SAT, EMBER_VAL, OPAQUE = 0.5, 0.6, 0.5
MARK = "RM_FireStartMark"
TAGS = ("L", "B", "D")

FAILS: list[str] = []


def check(ok: bool, what: str) -> None:
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def thing_def(defs_dir: str, name: str, abstract: bool = False):
    for dirpath, _d, files in os.walk(defs_dir):
        for fn in files:
            if not fn.endswith(".xml"):
                continue
            root = ET.parse(os.path.join(dirpath, fn)).getroot()
            for td in root.iter("ThingDef"):
                if (abstract and td.get("Name") == name) or (not abstract and td.findtext("defName") == name):
                    return td
    return None


def parse_color(text: str | None):
    if not text:
        return (1.0, 1.0, 1.0)
    parts = [float(p) for p in text.strip().strip("()").split(",")][:3]
    if any(p > 1.0 for p in parts):
        parts = [p / 255.0 for p in parts]
    return tuple(parts)


def read_png_rgba(path: str) -> list:
    """The pixels of an 8-bit RGB or RGBA, non-interlaced PNG as (r, g, b, a) tuples (stdlib only: zlib and the five
    PNG row filters). Any other kind raises ValueError."""
    import struct
    import zlib
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, w = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            w, h, depth, ctype, _c, _f, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or ctype not in (2, 6) or interlace:
                raise ValueError("PNG kind depth %d colour type %d interlace %d is not read here" % (depth, ctype, interlace))
            bpp = 4 if ctype == 6 else 3
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
    if w is None:
        raise ValueError("no IHDR")
    raw, stride, out, prev = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for y in range(h):
        ft = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            left = line[i - bpp] if i >= bpp else 0
            up, ul = prev[i], (prev[i - bpp] if i >= bpp else 0)
            if ft == 1:
                line[i] = (line[i] + left) & 255
            elif ft == 2:
                line[i] = (line[i] + up) & 255
            elif ft == 3:
                line[i] = (line[i] + (left + up) // 2) & 255
            elif ft == 4:
                pa, pb, pc = abs(up - ul), abs(left - ul), abs(left + up - 2 * ul)
                line[i] = (line[i] + (left if pa <= pb and pa <= pc else up if pb <= pc else ul)) & 255
        for x in range(w):
            q = line[x * bpp:(x + 1) * bpp]
            out.append((q[0], q[1], q[2], q[3] if bpp == 4 else 255))
        prev = line
    return out


def check_def(mod: str) -> None:
    defs = os.path.join(mod, "Defs")
    mark = thing_def(defs, MARK)
    check(mark is not None, "%s is defined under %s" % (MARK, defs))
    if mark is None:
        return
    layer = mark.findtext("altitudeLayer") or "Item"
    check(ALT.get(layer, -1) > ALT[ASH_LAYER],
          "layer: the mark's altitudeLayer %s (%s) is above the ash's %s (%s)" % (layer, ALT.get(layer), ASH_LAYER,
                                                                                 ALT[ASH_LAYER]))
    check(ALT.get(layer, 99) < ALT[PLANT_LAYER],
          "layer: the mark's altitudeLayer %s (%s) is below standing plants' %s (%s)" % (layer, ALT.get(layer),
                                                                                      PLANT_LAYER, ALT[PLANT_LAYER]))
    tex = mark.findtext("graphicData/texPath") or ""
    fixture = thing_def(defs, "RM_IgnitionFixtureBase", abstract=True)
    fixture_tex = fixture.findtext("graphicData/texPath") if fixture is not None else None
    check(bool(tex) and tex != fixture_tex,
          "own art: the mark's texture %r is not the dev fixtures' texture %r" % (tex, fixture_tex))
    png = os.path.join(mod, "Textures", tex + ".png")
    check(os.path.isfile(png), "own art: the mark's texture is in the mod (%s)" % os.path.relpath(png, mod))
    if not os.path.isfile(png):
        return
    tint = parse_color(mark.findtext("graphicData/color"))
    try:
        px = read_png_rgba(png)
    except ValueError as e:
        check(False, "stands out: the mark's texture could not be read: %s" % e)
        return
    ember = 0
    for r, g, b, a in px:
        if a / 255.0 < OPAQUE:
            continue
        h, s, v = colorsys.rgb_to_hsv(r / 255.0 * tint[0], g / 255.0 * tint[1], b / 255.0 * tint[2])
        if s >= EMBER_SAT and v >= EMBER_VAL:
            ember += 1
    share = ember / float(len(px))
    check(share >= EMBER_SHARE, "stands out: %.1f%% of the mark's pixels are opaque ember colour after the tint %s "
          "(need >= %.0f%%)" % (100 * share, tint, 100 * EMBER_SHARE))


def check_scene(ign: str) -> None:
    sys.path.insert(0, ign)
    sys.path.insert(0, os.path.join(ign, "scenes"))
    sys.path.insert(0, os.path.join(ign, "..", "Utils"))
    sc = importlib.import_module("sc_fire_start_mark")
    rows = sc.decide(copy.deepcopy(sc.GOOD))
    ids = {r["id"] for r in rows}
    need = {"fires_out"} | {"mark_on_top_" + t for t in TAGS}
    check(need <= ids, "scene: decide() has the rows %s (has %s)" % (sorted(need), sorted(ids)))
    if not need <= ids:
        return
    check(all(r["verdict"] == "PASS" for r in rows), "scene: decide(GOOD) passes every row")

    def verdict(readings):
        import common as K
        return K.verdict_of(sc.decide(readings))

    under = copy.deepcopy(sc.GOOD)
    under["S2.top_D"] = [[MARK, "FloorEmplacement"], ["Filth_Ash", ASH_LAYER]]
    check(verdict(under) == "FAIL", "scene: a mark that draws under its own ash fails (got %s)" % verdict(under))
    burning = copy.deepcopy(sc.GOOD)
    burning["S2.fires"] = 72
    check(verdict(burning) == "FAIL", "scene: a reading taken while fires still burn fails (got %s)" % verdict(burning))
    missing = copy.deepcopy(sc.GOOD)
    missing["S2.top_B"] = [["Filth_Ash", ASH_LAYER]]
    check(verdict(missing) == "FAIL", "scene: a start cell with no mark fails (got %s)" % verdict(missing))

    # the order of collect(): the burned-out reads come after the last fire count, and its picture after both
    import selftest_ignition_scenes as T
    events = []

    class Rec(T.FakeSession):
        def read_many(self, reads=None, rect=None, path=None):
            events.append(("read_many", path))
            return T.FakeSession.read_many(self, reads=reads, rect=rect, path=path)

        def shot(self, rect=None, name=None, zoom=None):
            events.append(("shot", name))
            return T.FakeSession.shot(self, rect=rect, name=name, zoom=zoom)

    import common as K
    s = Rec()
    sc.collect(s, K.Reader(s))
    shots = [i for i, e in enumerate(events) if e[0] == "shot"]
    alt_reads = [i for i, e in enumerate(events) if e == ("read_many", "def.altitudeLayer")]
    check(len(alt_reads) >= len(TAGS), "scene: collect() reads def.altitudeLayer at each start cell (%d reads)"
          % len(alt_reads))
    check(bool(shots) and bool(alt_reads) and shots[-1] > max(alt_reads),
          "scene: collect() takes its last picture after the burned-out reads")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--root", help="a repo tree to test (default: this file's repo)")
    a = ap.parse_args(argv)
    ign = os.path.join(a.root, "src", "RimMandrake", "Ignition") if a.root else here
    check_def(ign)
    try:
        check_scene(ign)
    except Exception as e:  # a scene that cannot be read is red, never skipped
        check(False, "scene: sc_fire_start_mark could not be checked: %s: %s" % (type(e).__name__, e))
    print("%s: %d failing" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
