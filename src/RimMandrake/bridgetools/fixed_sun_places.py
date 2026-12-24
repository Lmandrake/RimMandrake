#!/usr/bin/env python3
"""fixed_sun_places.py : the place on Ash'karr that stands for each biome, from the frozen world map.

    python3 src/RimMandrake/bridgetools/fixed_sun_places.py            print the table
    python3 src/RimMandrake/bridgetools/fixed_sun_places.py --write    write JawaBench.BridgeTools/JawaBenchFixedSunPlaces.cs

Ash'karr is locked to its star, so the light of a map is a fact of where its tile is (sun height = 90 - the arc to the point
under the sun, latitude 0 longitude 0). A test map stands on any tile of an ordinary planet; the companion's fixed sun
(JawaBenchFixedSun.cs) gives it the light of a real tile of its biome. The tile is the one with the median sun height of that
biome's tiles in world/ASHKARR_WORLDMAP_tiles.csv (the lowest tile number on a tie), so that a test sees the usual light of
the biome and not its brightest corner. AT_HEIGHT holds the biomes whose canon page states the light.
The map's old biome names become the shipping names through paint_inputs_remap.json; the retired names get no row, because no
mod ships them. selftest_fixed_sun.py keeps the written
file equal to this table."""
import argparse
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
WORLD = os.path.join(REPO, "world", "ASHKARR_WORLDMAP_tiles.csv")
REMAP = os.path.join(REPO, "design", "RimMandrake", "world_remake_2026-10-19", "paint_inputs_remap.json")
OUT = os.path.join(HERE, "JawaBench.BridgeTools", "JawaBenchFixedSunPlaces.cs")

# The map's names that paint_inputs_remap.json holds only under their newer spelling.
ALSO = {"RUT_NightsideIce": "RM_SleepingIce", "RUT_PoisonForest": "RM_Cauldron", "RUT_Wasteland": "RM_Wastes"}
# A biome whose page states its light: the tile nearest that sun height. The Long Shade is "permanent golden hour" and its rocks
# throw shadows four times their own height (design/canon_pages/biome_long_shade.md): atan(1/4) = 14 degrees. The median of its
# 2,390 tiles is the horizon itself, where there is no shadow at all.
AT_HEIGHT = {"RM_LongShade": 14.0}
# Biomes that have no tile of their own on the map: the biome whose place they share.
#   the Lantern Deeps are a cave under a cold night-side biome (design/canon_pages/biomes_overview.md);
#   the crater and the sea floors are parts of their sea.
SHARES = {"RM_LanternDeeps": "RM_SleepingIce", "RM_ChillCrater": "RM_TheChill", "RM_SeabedFloor_TheChill": "RM_TheChill",
          "RM_SeabedFloor_GreySea": "RM_GreySea", "RM_SeabedFloor_TheScald": "RM_TheScald",
          "RM_SeabedFloor_TwilightSea": "RM_TwilightSea"}
# A map of no Ash'karr biome (a vanilla test colony) stands at the yard where the game starts (the_world.md, "The start").
YARD_TILE = 17007


def elevation(lat, lon):
    c = math.cos(math.radians(lat)) * math.cos(math.radians(lon))
    return 90.0 - math.degrees(math.acos(max(-1.0, min(1.0, c))))


def places(world=WORLD, remap=REMAP):
    """-> {biome defName: (tile, lat, lon, sun height)}, with "" for the yard."""
    names = dict(json.load(open(remap, encoding="utf-8"))["biome"], **ALSO)
    by, yard = {}, None
    with open(world, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            lat, lon, tile = float(r["lat"]), float(r["lon"]), int(r["tile"])
            row = (tile, lat, lon, elevation(lat, lon))
            by.setdefault(names.get(r["biome"], r["biome"]), []).append(row)
            if tile == YARD_TILE:
                yard = row
    out = {"": yard}
    for b, rows in by.items():
        rows.sort(key=lambda t: (round(t[3], 4), t[0]))
        want = AT_HEIGHT.get(b, rows[(len(rows) - 1) // 2][3])
        out[b] = min(rows, key=lambda t: (round(abs(t[3] - want), 4), t[0]))
    for b, of in SHARES.items():
        out[b] = out[of]
    return out


def source(table):
    rows = "".join('            { "%s", new FixedSunPlace(%d, %.4ff, %.4ff) },   // sun %+.1f\n' % (b, t, lat, lon, e)
                   for b, (t, lat, lon, e) in sorted(table.items()))
    return ("// JawaBenchFixedSunPlaces.cs - WRITTEN BY fixed_sun_places.py --write; do not edit by hand.\n"
            "// The tile of Ash'karr whose light a test map of each biome gets: tile, latitude, longitude. \"\" is the start yard.\n"
            "using System.Collections.Generic;\n\nnamespace JawaBench.BridgeTools\n{\n"
            "    internal static class JawaBenchFixedSunPlaces\n    {\n"
            "        internal static readonly Dictionary<string, FixedSunPlace> Table = new Dictionary<string, FixedSunPlace>\n"
            "        {\n" + rows + "        };\n    }\n}\n")


def main(argv):
    ap = argparse.ArgumentParser(description="The place on Ash'karr that stands for each biome, from the frozen world map.")
    ap.add_argument("--write", action="store_true", help="write JawaBenchFixedSunPlaces.cs (without it: print the table)")
    a = ap.parse_args(argv)
    table = places()
    if a.write:
        with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(source(table))
        print("wrote %s: %d names" % (os.path.relpath(OUT, REPO), len(table)))
        return 0
    for b, (t, lat, lon, e) in sorted(table.items(), key=lambda kv: -kv[1][3]):
        print("%-30s tile %5d  sun %+6.1f" % (b or "(the yard)", t, e))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
