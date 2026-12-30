#!/usr/bin/env python3
"""Live proof: a river of the Miasma that is a seep shows no fresh water on its map; a river of the mountains still begins fresh.

The rule: RM_AxisKernel.RiverIsSeep (EnvironmentalHazards), its numbers: seepWaterMin and seepSourceMaxElevation in RM_Miasma.xml. Offline:
selftest_envhazards_fuzz.py, family "seep". The planet of the repaint (world/map_table/rules_repaint_2.jsonl) must be loaded; the caller holds
the game. It makes one player settlement with its map (the step runs on Base_Player alone) for each tile and removes none, so load the save again after it.

    python3 src/RimMandrake/Miasma/tests/prove_seep_rivers_live.py --game <game> [--seep 698,16883] [--other 8834]

Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no river water on a map, or no game)."""
import argparse
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "..", "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]
SALT = ("RM_WaterBrackish", "RM_WaterBrine")


def waters(g, tile, size):
    """{terrain defName: cells} of the water on the map of a tile."""
    m = g.call("jawa/world_tile_map_generate", tile=tile, suggestedMapParent="Settlement", sizeX=size, sizeZ=size, _rimBridgeTimeoutMs=600000)
    at = m.get("mapId")
    count = collections.Counter()
    for z in range(0, size, 50):
        got = g.call("jawa/get_terrain_batch", rects="0,%d,%d,%d" % (z, size, min(50, size - z)), mapId=at)
        for op in got["ops"].split(";"):
            name, _, where = op.strip().partition(":")            # Def:x,z[,wide[,high]]
            if where:
                x, z, wide, high = ([int(n) for n in where.split(",")] + [1, 1])[:4]
                count[name] += wide * high
    return {k: v for k, v in count.items() if "Water" in k}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--seep", default="698,16883")
    a.add_argument("--other", default="8834")
    a.add_argument("--size", type=int, default=200)
    o = a.parse_args()
    import game as G
    G.use_game(o.game)
    bad, blind = [], []
    try:
        with G.Game() as g:
            for kind, tiles in (("seep", o.seep), ("other", o.other)):
                for t in (int(x) for x in tiles.split(",") if x):
                    w = waters(g, t, o.size)
                    fresh = sum(v for k, v in w.items() if not k.startswith(SALT))
                    print("%s river, tile %d: %s" % (kind, t, dict(w)))
                    if not w:
                        blind.append(t)
                    elif kind == "seep" and fresh:
                        bad.append("tile %d is a seep and shows %d cells of fresh water" % (t, fresh))
                    elif kind == "other" and not fresh:
                        bad.append("tile %d is fed by a mountain and shows no fresh water" % t)
    except G.GameSays as e:
        print("UNMEASURED: %s" % e)
        return 2
    for b in bad:
        print("FAIL: " + b)
    if blind and not bad:
        print("UNMEASURED: no water on the map of %s" % blind)
        return 2
    print("RESULT: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
