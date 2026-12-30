#!/usr/bin/env python3
"""prove_coast_shapes_live.py -- does a bay, a peninsula or a river delta beside one of our seas lay its water on the side of
the map where the globe has the sea, and is the water that sea's own? Read in a game, by cell counts, with no picture.

    eval "$(python3 src/RimMandrake/Utils/game_instance.py env <Game>)"     the game that you hold (game_lock.py)
    python3 src/RimMandrake/SeaShores/prove_coast_shapes_live.py            the rows below; exit 0 PASS, 1 FAIL, 2 UNMEASURED
        --off          the switch `landformsFaceSeas` off: the game's own behaviour, the red arm (exit 1 is the right answer)
        --shapes Bay,Peninsula   --seas RM_TheScald    fewer rows

The game must stand in a throwaway test game (a quicktest; the script starts one when no game is loaded). The script takes one
land tile with land on every side, paints one or two of its neighbours as the sea, gives the tile the shape, makes the map,
counts the cells, removes the map and puts every tile back as it was. It writes no save.

The control. The first row of each shape paints the vanilla Ocean on the same neighbours. The engine answers for the Ocean by itself, so
that row must pass with the switch on or off: when it does not, the instrument is wrong and the run is UNMEASURED.
Each shape is read with the sea on two opposite sides: water that always lies on one fixed side passes at most one of the two.

A row passes when the centroid of the sea water lies within MAX_ERROR degrees of the heading from the tile to the painted sea,
no cell holds the vanilla ocean's water beside a sea with water of its own, a delta has river cells whose far end lies away
from the sea, and the game logged no exception of a tile mutator while it made the map.
"""
import argparse
import json
import math
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bridgetools"))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import proof_exit  # noqa: E402

PROOF = "RimMandrake.SeaShores.RM_SeaShoresProof"
OCEAN = ("WaterOceanDeep", "WaterOceanShallow")
SEAS = {   # biome -> the deep and the shallow water that its RM_SeaShoreExtension lays (Defs/BiomeDefs of TerminalBiomes)
    "RM_TheScald": ("RM_ScaldWaterOceanDeep", "RM_ScaldWaterOceanShallow"),
    "RM_GreySea": ("RM_WaterBrineDeep", "RM_WaterBrineShallow"),
    "RM_TheChill": ("RM_PropaneDeep", "RM_PropaneShallow"),
    "RM_TwilightSea": OCEAN,
    "Ocean": OCEAN,
}
SHAPES = {   # name -> the mutators of the tile; None stands for the shore of that water: Coast beside the Ocean, RM_SeaCoast beside our sea
    "Bay": ("Bay",),
    "Peninsula": ("Peninsula",),
    "RiverDelta": (None, "RiverDelta"),
}
LAND = "TemperateForest"
SIZE = 200
MIN_CELLS = int(SIZE * SIZE * 0.01)     # under this share of the map no shore was laid (the thinnest shore of a control row: 1,520 cells)
MAX_ERROR = 40.0                        # degrees; the noise of the shapes moved the 18 control rows of two tiles by 1 to 28 (2026-12-30)


def turn(a, b):
    """The angle between two headings, 0 to 180."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def mean_heading(hs):
    x = sum(math.sin(math.radians(h)) for h in hs)
    y = sum(math.cos(math.radians(h)) for h in hs)
    return math.degrees(math.atan2(x, y)) % 360.0


def bearing(cells, size=SIZE):
    """Heading (0 north, 90 east) from the map's centre to the centroid of [(x, z)]."""
    cx = sum(c[0] for c in cells) / len(cells) - (size - 1) / 2.0
    cz = sum(c[1] for c in cells) / len(cells) - (size - 1) / 2.0
    return math.degrees(math.atan2(cx, cz)) % 360.0


def judge(shape, sea, heading, cells, errors, size=SIZE):
    """Pure. ({terrain: [(x, z)]}, the exceptions logged) -> (faults, the reading as one line)."""
    own = [c for t in SEAS[sea] for c in cells.get(t, [])]
    foreign = [c for t in OCEAN if t not in SEAS[sea] for c in cells.get(t, [])]
    river = [c for t, cs in cells.items() if "Moving" in t for c in cs]
    water = own + foreign
    faults, line = [], "own water %d, ocean water %d" % (len(own), len(foreign))
    if len(water) < MIN_CELLS:
        faults.append("only %d sea cells: no shore was laid" % len(water))
    else:
        b = bearing(water, size)
        line += ", water at %d deg, sea at %d deg, error %d" % (b, heading, turn(b, heading))
        if turn(b, heading) > MAX_ERROR:
            faults.append("the water lies at %d deg and the sea at %d deg" % (b, heading))
    if foreign:
        faults.append("%d cells hold the vanilla ocean's water, not the water of %s" % (len(foreign), sea))
    if shape == "RiverDelta":
        line += ", river %d" % len(river)
        if len(river) < size:
            faults.append("only %d river cells: no delta was laid" % len(river))
        else:
            edge = [c for c in river if min(c[0], c[1], size - 1 - c[0], size - 1 - c[1]) < 3]
            if edge:
                e = bearing(edge, size)
                line += ", river enters at %d deg" % e
                if turn(e, heading) < 90.0:
                    faults.append("the river enters at %d deg, on the side of the sea (%d deg)" % (e, heading))
    if errors:
        faults.append("the game logged: %s" % errors[0][:200])
    return faults, line


class Live:
    def __init__(self):
        self.s = proof_exit.connect(timeout=900.0)

    def call(self, tool, **p):
        r = self.s.call(tool, p) or {}
        if isinstance(r, dict) and r.get("content"):
            try:
                r = json.loads(r["content"][0]["text"])
            except (ValueError, KeyError, IndexError):
                pass
        return r if isinstance(r, dict) else {"raw": r}

    def must(self, tool, **p):
        r = self.call(tool, **p)
        if r.get("success") is not True:
            proof_exit.could_not_look("%s answered %s" % (tool, json.dumps(r)[:400]))
        return r

    def exceptions(self):
        """The exceptions of a tile mutator that the game has logged so far: {text: how often}. drain_log empties nothing, so a row takes
        the difference; without it one exception made every later row fail."""
        return Counter(dict((m["text"], m.get("repeats") or 1) for m in self.must("jawa/drain_log", limit=2000).get("messages") or []
                            if "TileMutator" in (m.get("text") or "") and "xception" in m["text"]))

    def neighbours(self, tile):
        """[(tile, heading, biome)], from the game's own grid."""
        r = self.must("jawa/static_call", type=PROOF, method="Neighbours", args=str(tile))
        rows = re.findall(r"(\d+):([\d.]+):(\w+)", str(r.get("result")))
        return [(int(t), float(h), b) for t, h, b in rows]

    def census(self, map_id):
        cells, read = {}, 0
        for z0 in range(0, SIZE, 25):
            r = self.must("jawa/get_terrain_batch", rects="0,%d,%d,25" % (z0, SIZE), mapId=map_id)
            read += r.get("cellsRead", 0)
            for run in (r.get("ops") or "").split(";"):
                if ":" in run:
                    name, spec = run.rsplit(":", 1)
                    x, z, w, h = [int(v) for v in spec.split(",")]
                    cells.setdefault(name, []).extend((i, j) for i in range(x, x + w) for j in range(z, z + h))
        if read != SIZE * SIZE:
            proof_exit.could_not_look("read %d of %d cells" % (read, SIZE * SIZE))
        return cells

    def switch(self, on):
        r = self.must("jawa/static_call", type=PROOF, method="SetLandformsFaceSeas", args=str(on))
        if str(r.get("result")) != str(on):
            proof_exit.could_not_look("the switch did not take: %s" % json.dumps(r)[:200])

    def drop_map(self, tile):
        for o in self.call("jawa/world_objects_get", tiles=str(tile)).get("objects", []):
            if o.get("isSettlement"):
                self.call("jawa/settlement_remove", mode="settlement", settlementId=o["id"], force=True)
        ids = [str(o["id"]) for o in self.call("jawa/world_objects_get", tiles=str(tile)).get("objects", [])]
        if ids:
            self.call("jawa/world_objects_remove", ids=",".join(ids))

    def mutators(self, tiles):
        rows = self.must("jawa/world_mutators_get", tiles=",".join(map(str, tiles))).get("tiles") or []
        return dict((r["tile"], [m["def"] for m in r.get("mutators") or []]) for r in rows)


def pick_tile(live, skip=0):
    """A land tile with six land neighbours, no river, no world object: the one that the rows paint. skip: pass over that many."""
    for start in range(20000, 60000, 1000):
        rows = live.must("jawa/world_tile_get", range="%d-%d" % (start, start + 60), limit=61)["tiles"]
        for r in rows:
            if r["waterCovered"] or r["riverCount"] or r["roadCount"]:
                continue
            nb = live.neighbours(r["tile"])
            if len(nb) != 6:
                continue
            ns = live.must("jawa/world_tile_get", tiles=",".join(str(n[0]) for n in nb))["tiles"]
            if any(n["waterCovered"] or n["riverCount"] for n in ns):
                continue
            if live.call("jawa/world_objects_get", tiles=str(r["tile"])).get("objects"):
                continue
            if skip:
                skip -= 1
                break
            return r, nb, ns
    proof_exit.could_not_look("no land tile with six land neighbours was found")


def row(live, shape, sea, tile, near, far):
    """Paint, make the map, read, put back. near = [(tile, heading, biome)] painted as the sea, far = the tile of the river's spring."""
    heading = mean_heading([n[1] for n in near])
    live.must("jawa/world_tile_set", tiles=",".join(str(n[0]) for n in near), biome=sea, elevation=-50.0)
    try:
        live.must("jawa/world_mutators_set", action="clear", tiles=str(tile))
        shore = "Coast" if sea == "Ocean" else "RM_SeaCoast"
        names = [m or shore for m in SHAPES[shape]]
        live.must("jawa/world_mutators_set", action="add", mutators=",".join(names), tiles=str(tile))
        if shape == "RiverDelta":
            live.must("jawa/world_links_set", kind="river", path="%d,%d,%d" % (near[0][0], tile, far), **{"def": "LargeRiver"})
        got = live.mutators([tile])[tile]
        if sorted(got) != sorted(names):
            proof_exit.could_not_look("tile %d carries %s, not %s" % (tile, got, names))
        before = live.exceptions()
        gen = live.must("jawa/world_tile_map_generate", tile=tile, suggestedMapParent="Settlement", sizeX=SIZE, sizeZ=SIZE)
        if gen.get("wasAlreadyGenerated"):
            proof_exit.could_not_look("tile %d already had a map" % tile)
        try:
            errors = list(live.exceptions() - before)
            cells = live.census(gen["mapId"])
            if live.show:
                print("     " + ", ".join("%s %d" % (t, len(c)) for t, c in sorted(cells.items(), key=lambda kv: -len(kv[1]))))
            return (heading,) + judge(shape, sea, heading, cells, errors)
        finally:
            live.drop_map(tile)
    finally:
        if shape == "RiverDelta":
            live.call("jawa/world_links_clear", kind="river", tiles="%d" % tile)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--off", action="store_true")
    ap.add_argument("--shapes", default=",".join(SHAPES))
    ap.add_argument("--terrains", action="store_true", help="print the cell count of each terrain of each row")
    ap.add_argument("--seas", default="RM_TheScald,RM_GreySea,RM_TheChill,RM_TwilightSea")
    a = ap.parse_args()
    live = Live()
    live.show = a.terrains
    if live.call("rimworld/get_ui_state").get("programState") != "Playing":
        live.must("rimworld/start_debug_game_ready", timeoutMs=280000, readiness="playable", pauseIfNeeded=True)
    centre, nb, before = pick_tile(live)
    tile = centre["tile"]
    was = live.mutators([tile])[tile]
    print("tile %d, neighbours %s, switch %s" % (tile, [(n[0], round(n[1])) for n in nb], "OFF" if a.off else "ON"), flush=True)
    nb = sorted(nb, key=lambda n: n[1])
    sides = [([nb[0]], nb[3][0]), ([nb[3]], nb[0][0]), ([nb[1], nb[2]], nb[4][0])]
    bad, blind = 0, 0
    live.switch(not a.off)
    try:
        live.must("jawa/world_tile_set", tiles=str(tile), biome=LAND, hilliness="Flat", elevation=300.0, temperature=20.0)   # warm: a frozen river is no river cell
        for shape in a.shapes.split(","):
            for sea in ["Ocean"] + a.seas.split(","):
                for near, far in sides:
                    try:
                        heading, faults, line = row(live, shape, sea, tile, near, far)
                    finally:
                        for r in before:
                            live.must("jawa/world_tile_set", tiles=str(r["tile"]), biome=r["biome"], elevation=r["elevation"])
                    control = sea == "Ocean"
                    print("%-4s %-10s %-14s sea at %3d deg: %s%s" % ("ok" if not faults else "FAIL", shape, "Ocean (control)" if control
                          else sea, heading, line, "".join(" | " + f for f in faults)), flush=True)
                    if faults:
                        bad, blind = bad + (not control), blind + control
    finally:
        live.switch(True)
        live.must("jawa/world_tile_set", tiles=str(tile), biome=centre["biome"], hilliness=centre["hilliness"], elevation=centre["elevation"],
                  temperature=centre["temperature"])
        live.call("jawa/world_mutators_set", action="clear", tiles=str(tile))
        if was:
            live.call("jawa/world_mutators_set", action="add", mutators=",".join(was), tiles=str(tile))
    if blind:
        proof_exit.could_not_look("%d control row(s) beside the vanilla Ocean failed: the instrument is wrong, not the mod" % blind)
    print("%s: %d row(s) failed" % ("FAIL" if bad else "PASS", bad))
    return 1 if bad else 0


if __name__ == "__main__":
    proof_exit.run(main)
