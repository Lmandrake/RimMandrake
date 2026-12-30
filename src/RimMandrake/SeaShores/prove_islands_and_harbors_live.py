#!/usr/bin/env python3
"""prove_islands_and_harbors_live.py -- does the map of a lone island have the sea's own water on every side, room for the ship on
its land and its marked place on that land too? Does an old harbor beside the Grey Sea or the Twilight Sea stand at that sea's
water? Read in a game, by cell counts, with no picture.

    eval "$(python3 src/RimMandrake/Utils/game_instance.py env <Game>)"     the game that you hold (game_lock.py)
    python3 src/RimMandrake/SeaShores/prove_islands_and_harbors_live.py     the rows below; exit 0 PASS, 1 FAIL, 2 UNMEASURED
        --size 325     the width of the map in cells (the campaign has 325; 250, the tighter one, is the default)
        --rows Oasis,Bay   only the rows whose name holds one of these words          --repeat 3   each row on that many tiles
        --terrains     print the cell count of each terrain

The mod list holds Baroque Biomes (the seas, the land biomes, Sea Shores) and Tile Features (RM_LoneIsland). The game must stand
in a throwaway test game (a quicktest; the script starts one when no game is loaded). A row takes one land tile, paints its
neighbours as the sea, gives the tile its biome, hills and marks, makes the map, reads it, removes the map and puts every tile
back. It writes no save.

THE ROWS
  island   the eight lone islands of design/specs/2026-12-30-marks-and-landforms/islands.csv, each with its own biome, hills, sea and
           marked place, one bare island in each of the two seas,
           and an island with a harbor in the Grey Sea (the file has its harbor in the Twilight Sea)
  harbor   a harbor on a bay beside each of the two seas on two opposite sides, the same beside the vanilla Ocean (the control: a
           harbor that finds no water there means that the instrument is wrong, and the run is UNMEASURED), and the six harbors
           of called_out_tiles.csv with their biome, their hills and the side of their sea

AN ISLAND PASSES when the outer EDGE cells of the map are the sea's own water on all four sides, no cell holds another sea's water,
the game would let the ship come down on a dry rect of 92 by 86 cells (or 86 by 92) with ROOM free cells round it, and the marked place
stands with no cell in the sea and outside of that rect and its free cells. A HARBOR PASSES when its docks lie on the sea's own water and
join its houses.
"""
import argparse
import collections
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prove_coast_shapes_live as shapes  # noqa: E402  (it puts bridgetools and Utils on the path)
import proof_exit  # noqa: E402

PLAN = os.path.join(HERE, "..", "..", "..", "design", "specs", "2026-12-30-marks-and-landforms")
SEAS = dict(shapes.SEAS)
SEA_OF = {"Twilight Sea": "RM_TwilightSea", "Grey Sea": "RM_GreySea"}
HILLS = {"flat": "Flat", "small hills": "SmallHills", "large hills": "LargeHills", "mountains": "Mountainous"}
SHIP = (92, 86)          # cells; design/truestore/the_ship.md
ROOM = 3                 # free cells on each side of the ship (the game clears 2 round a landing ship)
EDGE = 6                 # the outer ring of the map that is water on every side
MIN_DOCK = 9             # cells of dock at the water: one step of a dock, three by three. How long it grows is the game's own draw: 11 to 325 cells read
OUTPOST = 16             # cells; TileMutatorWorker_Harbor builds its houses in a square of this side and lays the dock's ground up to it
NO_HARBOR = "Failed to find location for harbor"
GAME_FINDS_NO_PLACE = ("good central spot", NO_HARBOR)     # errors of map generation that name no step
FRESH = ("WaterDeep", "WaterShallow")
REF = re.compile(r"\[Ref [0-9A-F]+\]")
PLACES = {               # the mark of islands.csv -> (what is read, the smallest count)
    "Old harbor": ("dock", MIN_DOCK), "Old vault": ("AncientHatch", 1), "Uplink": ("AncientUplink", 1),
    "Old garrison": ("structure", 1), "Fuel works": ("structure", 1), "Oasis": ("pool", 400), "Rich lode": ("Ore", 60)}


# ------------------------------------------------------------------------------------------------------ pure: the judge
def grid(size, cells=()):
    g = [bytearray(size) for _ in range(size)]
    for x, z in cells:
        g[z][x] = 1
    return g


def sums(g):
    """Summed-area table of a grid of 0 and 1."""
    n = len(g)
    s = [[0] * (n + 1) for _ in range(n + 1)]
    for z in range(n):
        row, acc = s[z + 1], 0
        up = s[z]
        for x in range(n):
            acc += g[z][x]
            row[x + 1] = up[x + 1] + acc
    return s


def count(s, x, z, w, h):
    n = len(s) - 1
    x0, z0, x1, z1 = max(0, x), max(0, z), min(n, x + w), min(n, z + h)
    return s[z1][x1] - s[z0][x1] - s[z1][x0] + s[z0][x0] if x1 > x0 and z1 > z0 else 0


def ship_spot(ok, room=ROOM, ship=SHIP, avoid=()):
    """The rect (x, z, w, h) nearest to the middle where the ship and its room lie on good cells and on none of the rects of avoid, or None.
    ok: sums() of the good cells."""
    n, best = len(ok) - 1, None
    for w, h in (ship, ship[::-1]):
        W, H = w + 2 * room, h + 2 * room
        for z in range(n - H + 1):
            for x in range(n - W + 1):
                if count(ok, x, z, W, H) == W * H:
                    d = (2 * x + W - n) ** 2 + (2 * z + H - n) ** 2
                    if (best is None or d < best[0]) and not any(rects_overlap((x, z, W, H), r) for r in avoid):
                        best = (d, (x + room, z + room, w, h))
    return best and best[1]


def near_miss(ok, room=ROOM, ship=SHIP):
    """The rect of the ship and its room that holds the most good cells, for the line of a map where the ship fits nowhere."""
    n, best = len(ok) - 1, None
    for w, h in (ship, ship[::-1]):
        W, H = w + 2 * room, h + 2 * room
        for z in range(n - H + 1):
            for x in range(n - W + 1):
                good = count(ok, x, z, W, H)
                if best is None or good > best[0]:
                    best = (good, (x, z, W, H))
    return best[1]


def widest_room(ok, avoid=()):
    lo = -1
    while lo < 40 and ship_spot(ok, lo + 1, avoid=avoid):
        lo += 1
    return lo


def edge_faults(water, size, edge=EDGE, ground=None):
    """The sides of the map whose outer cells are not all water. water: a grid."""
    out = []
    for name, cells in (("south", [(x, z) for z in range(edge) for x in range(size)]), ("north", [(x, size - 1 - z) for z in range(edge) for x in range(size)]),
                        ("west", [(x, z) for x in range(edge) for z in range(size)]), ("east", [(size - 1 - x, z) for x in range(edge) for z in range(size)])):
        dry = [c for c in cells if not water[c[1]][c[0]]]
        if dry:
            what = collections.Counter((ground or {}).get(c, "?") for c in dry).most_common(3)
            out.append("the %s side has %d cells of land in its outer %d rows: %s from %s" % (name, len(dry), edge, what, dry[0]))
    return out


def rects_overlap(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def at_sea(dock, sea):
    """The dock cells within 2 cells of the sea's water."""
    s = set(sea)
    return [(x, z) for x, z in set(dock) if any((x + i, z + j) in s for i in (-2, -1, 0, 1, 2) for j in (-2, -1, 0, 1, 2))]


def joined_houses(dock, sea, paved, houses):
    """The house rects within OUTPOST cells of the ground that runs unbroken from the dock at the sea: its planks and the packed dirt."""
    reached = set(at_sea(dock, sea))
    left, todo = (set(dock) | set(paved)) - reached, list(reached)
    while todo:
        x, z = todo.pop()
        for c in [(x + i, z + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
            if c in left:
                left.remove(c)
                reached.add(c)
                todo.append(c)
    return [h for h in houses if any(h[0] - OUTPOST <= x < h[0] + h[2] + OUTPOST and h[1] - OUTPOST <= z < h[1] + h[3] + OUTPOST for x, z in reached)]


def judge_dock(dock, sea, houses, paved=()):
    """dock, sea, paved (packed dirt): lists of cells; houses: rects. -> (faults, line)."""
    faults, docks = [], set(dock)
    wet = len(at_sea(dock, sea))
    line = "dock %d cells, %d at the sea, houses %d" % (len(docks), wet, len(houses))
    if wet < MIN_DOCK:
        faults.append("only %d dock cells stand at the sea's water" % wet)
    if not houses:
        faults.append("the harbor has no house")
    elif wet and not joined_houses(dock, sea, paved, houses):
        faults.append("no house is joined to the dock")
    return faults, line


def judge(row, sea, cells, landable, things, structures, errors, size, animals=(0, 0)):
    """Pure. row: dict(shape, kind); cells: {terrain: [(x, z)]}; landable: sums() of the cells where the game lets the ship down;
    things: {name: [rect]}; structures: [rect]; animals: (all, those on a cell nothing can walk on). -> (faults, the reading as one line)."""
    faults, line = [], []
    own = [c for t in SEAS[sea] for c in cells.get(t, [])]
    foreign = [c for s, pair in SEAS.items() for t in pair if t not in SEAS[sea] for c in cells.get(t, []) if s != sea]
    line.append("own water %d" % len(own))
    if foreign:
        faults.append("%d cells hold the water of another sea" % len(foreign))
    dock = cells.get("Bridge", [])
    sea_grid = grid(size, own + dock)
    kind = row["kind"]
    if row["shape"] == "island":
        faults += edge_faults(sea_grid, size, ground=dict((c, t) for t, cs in cells.items() for c in cs))
        place = []          # the rects of the marked place: the ship comes down beside them
        what = PLACES[kind][0] if kind else None
        if what == "dock":
            paved = cells.get("PackedDirt", [])
            place = [(x, z, 1, 1) for x, z in dock] + joined_houses(dock, own, paved, things.get("Building", []))
        elif what and what != "pool" and what != "Ore":      # water and ore rock are no ground for a ship by themselves
            place = structures if what == "structure" else things.get(what, [])
        spot = ship_spot(landable, avoid=place)
        line.append("land %d" % (size * size - len(own)))
        if spot:
            line.append("the ship fits at %s with %d free cells round it" % (spot, widest_room(landable, place)))
        elif place and ship_spot(landable):
            faults.append("the ship and %d free cells round it fit only over the marked place" % ROOM)
        else:
            faults.append("the ship and %d free cells round it fit nowhere" % ROOM)
        line.append("animals %d" % animals[0])
        if animals[1]:
            faults.append("%d of %d animals stand in the deep water" % (animals[1], animals[0]))
    if kind:
        what, least = PLACES[kind]
        wet = sums(grid(size, own))
        if what == "dock":
            f, text = judge_dock(dock, own, things.get("Building", []), cells.get("PackedDirt", []))
            faults += f
            line.append(text)
            rects = []
        elif what == "pool":
            pool = [c for t in FRESH for c in cells.get(t, [])]
            rects, n = [], len(pool)
            line.append("pool %d cells" % n)
            if n < least:
                faults.append("the pool has %d cells" % n)
        else:
            rects = structures if what == "structure" else things.get(what, [])
            line.append("%s %d at %s" % (what, len(rects), rects[:1]))
            if len(rects) < least:
                faults.append("%s: %d on the map, %d wanted" % (what, len(rects), least))
        for r in rects if what != "Ore" else []:
            sunk = count(wet, *r)
            if sunk:
                faults.append("%s at %s has %d cells in the sea" % (what, r, sunk))
            if r[0] < 0 or r[1] < 0 or r[0] + r[2] > size or r[1] + r[3] > size:
                faults.append("%s at %s leaves the map" % (what, r))
    if errors:
        faults.append("the game logged: %s" % " ".join(sorted(errors)[0].split())[:200])
    return faults, ", ".join(line)


# ------------------------------------------------------------------------------------------------------ the rows
def read_csv(name):
    with open(os.path.join(PLAN, name), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def all_rows():
    """The rows: dict(name, shape, kind, sea, biome, hills, heat, marks, sides). sides: headings to paint as the sea, or None for all."""
    out = []
    for r in read_csv("islands.csv"):
        marks = [m for m in r["mutators"].split(";") if not m.startswith("VEE_")]     # the deep ore is another mod's
        out.append(dict(name="island %s: %s, %s" % (r["tile"], r["name"], r["kind"]), shape="island", kind=r["kind"], sea=SEA_OF[r["sea"]],
                        biome=r["biome"], hills=HILLS[r["hills"]], heat=float(r["heat_c"]), marks=marks, sides=None))
    for sea in ("RM_GreySea", "RM_TwilightSea"):
        out.append(dict(name="bare island", shape="island", kind=None, sea=sea, biome="RM_Wastes", hills="Flat", heat=24.0, marks=["RM_LoneIsland"], sides=None))
    out.append(dict(name="island harbor", shape="island", kind="Old harbor", sea="RM_GreySea", biome="RM_Wastes", hills="SmallHills", heat=24.0,
                    marks=["RM_LoneIsland", "Harbor"], sides=None))
    for sea in ("Ocean", "RM_GreySea", "RM_TwilightSea"):
        for side in (0, 3):
            out.append(dict(name="Bay harbor", shape="harbor", kind="Old harbor", sea=sea, biome="RM_Wastes", hills="Flat", heat=24.0,
                            marks=["Bay", "Harbor"], sides=[side]))
    at = harbor_sides()
    for r in read_csv("called_out_tiles.csv"):
        if r["idea"] == "Old harbor":
            sea, sides = at[int(r["tile"])]
            out.append(dict(name="Bay harbor %s: %s" % (r["tile"], r["name"]), shape="harbor", kind="Old harbor", sea=sea, biome=r["biome"],
                            hills=HILLS[r["hills"]], heat=15.0, marks=r["mutators"].split(";"), sides=sides))
    return out


def harbor_sides():
    """{tile: (sea, the places in the ring of neighbours, by heading, that are sea)} of the harbors of the plan, from the planet of the walk."""
    sys.path.insert(0, PLAN)
    import build as B
    w = B.World(os.path.join(PLAN, "planet_walk_2026-12-30"))
    out = {}
    for r in read_csv("called_out_tiles.csv"):
        if r["idea"] == "Old harbor":
            t = int(r["tile"])
            ring = list(w.p.near(t))
            wet = [i for i, n in enumerate(ring) if n in w.sea]
            out[t] = (max((w.T[ring[i]].biome for i in wet), key=[w.T[ring[i]].biome for i in wet].count), wet)
    return out


def shown(rects):
    return [tuple(int(v) for v in r.split(",")) for r in rects.split(";") if r]


class Live(shapes.Live):
    def errors(self):
        """Counter of the errors that map generation logged so far (the call keeps every message, and a repeat is a count)."""
        out = collections.Counter()
        for m in self.must("jawa/drain_log", limit=1000, errorsOnly=True).get("messages") or []:
            text = REF.sub("", m.get("text", ""))
            if m.get("type") == "Error" and ("TileMutator" in text or "GenStep" in text or any(own in text for own in GAME_FINDS_NO_PLACE)):
                out[text] += int(m.get("repeats") or 1)
        return out

    def text(self, method, args):
        r = self.must("jawa/static_call", type=shapes.PROOF, method=method, args=args)
        t = str(r.get("result") or "")
        if t.startswith("no "):
            proof_exit.could_not_look("%s(%s) answered: %s" % (method, args, t))
        return "" if t == "null" else t

    def landable(self, tile, size):
        head, runs = self.text("LandableCells", str(tile)).split("|")
        if head != "%d,%d" % (size, size):
            proof_exit.could_not_look("the map of tile %d is %s, not %d" % (tile, head, size))
        flat, now = bytearray(), 0
        for n in runs.split(","):
            flat += bytes([now]) * int(n)
            now = 1 - now
        return [flat[z * size:(z + 1) * size] for z in range(size)]

    def things(self, tile, names):
        out = {}
        for part in self.text("ThingsOn", "%d|%s" % (tile, names)).split(";"):
            if part:
                name, rect = part.split(":")
                out.setdefault(name, []).append(tuple(int(v) for v in rect.split(",")))
        return out


def run_row(live, row, tile, nb, size):
    ring = nb if row["sides"] is None else [nb[i % len(nb)] for i in row["sides"]]
    live.must("jawa/world_tile_set", tiles=str(tile), biome=row["biome"], hilliness=row["hills"], elevation=100.0, temperature=row["heat"], rainfall=600.0)
    live.must("jawa/world_tile_set", tiles=",".join(str(n[0]) for n in ring), biome=row["sea"], elevation=-50.0)
    live.must("jawa/world_mutators_set", action="clear", tiles=str(tile))
    live.must("jawa/world_mutators_set", action="add", mutators=",".join(row["marks"]), tiles=str(tile))
    got = live.mutators([tile])[tile]
    if sorted(got) != sorted(row["marks"]):
        proof_exit.could_not_look("tile %d carries %s, not %s" % (tile, got, row["marks"]))
    old = live.errors()
    gen = live.must("jawa/world_tile_map_generate", tile=tile, suggestedMapParent="Settlement", sizeX=size, sizeZ=size)
    if gen.get("wasAlreadyGenerated"):
        proof_exit.could_not_look("tile %d already had a map" % tile)
    try:
        errors = live.errors() - old
        cells = live.census(gen["mapId"])
        good = live.landable(tile, size)
        for t, cs in cells.items():             # dry ground: the game would also let a ship down in the shallows
            for x, z in cs if "Water" in t or "Marsh" in t else ():
                good[z][x] = 0
        landable = sums(good)
        things = {}
        what = PLACES[row["kind"]][0] if row["kind"] else None
        if what == "dock":
            things = {"Building": [r for rs in live.things(tile, "Building").values() for r in rs]}
        elif what == "Ore":
            things = {"Ore": [r for rs in live.things(tile, "Ore").values() for r in rs]}
        elif what and what.startswith("Ancient"):
            things = live.things(tile, what)
        structures = shown(live.text("StructuresOn", str(tile))) if what == "structure" else []
        if live.show:
            print("     " + ", ".join("%s %d" % (t, len(c)) for t, c in sorted(cells.items(), key=lambda kv: -len(kv[1]))))
            print(picture(cells, landable, row["sea"], size))
        animals = tuple(int(v) for v in live.text("AnimalsOn", str(tile)).split(","))
        faults, line = judge(row, row["sea"], cells, landable, things, structures, errors, size, animals)
        if any("fit nowhere" in f for f in faults):
            r = near_miss(landable)
            line += ", best place %s: %s" % (r, live.text("WhyNoShip", "%d|%d,%d,%d,%d" % ((tile,) + r)) or "water")
        return faults, line
    finally:
        live.drop_map(tile)


def picture(cells, landable, sea, size, step=5):
    """The map in letters, north up: ~ the sea, o other water, = dock, . ground for the ship, # other ground."""
    mark = {}
    for t, cs in cells.items():
        c = "~" if t in SEAS[sea] else "=" if t == "Bridge" else "o" if "Water" in t else None
        if c:
            for p in cs:
                mark[p] = c
    return "\n".join("     " + "".join(mark.get((x, z)) or ("." if count(landable, x, z, 1, 1) else "#") for x in range(0, size, step))
                     for z in range(size - 1, -1, -step))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--size", type=int, default=250)
    ap.add_argument("--rows", default="")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--terrains", action="store_true")
    a = ap.parse_args()
    shapes.SIZE = a.size
    live = Live()
    live.show = a.terrains
    if live.call("rimworld/get_ui_state").get("programState") != "Playing":
        live.call("jawa/window_list_close", action="close", typeName="Dialog_MessageBox", closeAll=True)   # a box at the menu stops the start
        live.must("rimworld/start_debug_game_ready", timeoutMs=280000, readiness="playable", pauseIfNeeded=True)
    words = [w for w in a.rows.split(",") if w]
    rows = [r for r in all_rows() if not words or any(w in r["name"] for w in words)]
    if not rows:
        proof_exit.could_not_look("no row has a name with one of %s" % words)
    bad, blind = 0, 0
    for turn in range(a.repeat):
        centre, nb, before = shapes.pick_tile(live, skip=turn)
        tile, nb = centre["tile"], sorted(nb, key=lambda n: n[1])
        was = live.mutators([tile])[tile]
        print("tile %d, map %d by %d" % (tile, a.size, a.size), flush=True)
        for row in rows:
            try:
                faults, line = run_row(live, row, tile, nb, a.size)
            finally:
                for r in before + [centre]:
                    live.must("jawa/world_tile_set", tiles=str(r["tile"]), biome=r["biome"], hilliness=r["hilliness"], elevation=r["elevation"],
                              temperature=r["temperature"], rainfall=r["rainfall"])
                live.call("jawa/world_mutators_set", action="clear", tiles=str(tile))
                if was:
                    live.call("jawa/world_mutators_set", action="add", mutators=",".join(was), tiles=str(tile))
            control = row["sea"] == "Ocean"
            if control and any(NO_HARBOR in f for f in faults):
                print("--   %s, Ocean (control): the game itself finds no place for a harbor on this map" % row["name"])
                continue
            print("%-4s %s, %s: %s%s" % ("ok" if not faults else "FAIL", row["name"], "Ocean (control)" if control else row["sea"], line,
                                         "".join(" | " + f for f in faults)), flush=True)
            if faults:
                bad, blind = bad + (not control), blind + control
    if blind:
        proof_exit.could_not_look("%d control row(s) beside the vanilla Ocean failed: the instrument is wrong, not the mod" % blind)
    print("%s: %d row(s) failed" % ("FAIL" if bad else "PASS", bad))
    return 1 if bad else 0


if __name__ == "__main__":
    proof_exit.run(main)
