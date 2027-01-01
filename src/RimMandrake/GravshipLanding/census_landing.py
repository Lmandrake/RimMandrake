#!/usr/bin/env python3
"""census_landing.py - where can the Utinni land? One real map of the campaign's planet for each biome and each kind of ground it comes in, at
the campaign's own map size, and the mod's own judge asked about every place and every turn of the real ship.

    take     on a running game (headless is enough) with the mod Gravship Landing and the planet's mods, at the menu:
             python3 census_landing.py take --out census.jsonl [--save <planet save>] [--per 1] [--shard 0/2] [--only RM_Greentide,...]
             Each map is one line of the file, with the map as the judge reads it. A second start goes on where the first stopped.
             The scene: no ship arrives, so no step of any mod clears a place first. It is the ground as it grows.
    table    python3 census_landing.py table census.jsonl [more.jsonl]     no game: one row for each biome and ground, the causes, the faults
    what-if  python3 census_landing.py table census.jsonl --trunk 8 --boulder 40 --spur 4 --water 0.15    the same maps under another rule
    --selftest   no game: the program's own solver against the cell-by-cell answer, and the ship's hull against the known 3,275 cells

Exit 0 every biome has a place to land, 1 one has none, 2 could not look (take: also when one map was not made).
"""
import argparse
import base64
import collections
import contextlib
import gzip
import io
import json
import os
import random
import re
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SHIP = os.path.join(REPO, "design", "Jawa", "worldbuilding", "ship_build", "exported", "Gravship_v2_ring_2026-09-12.xml")
CENSUS = "RimMandrake.GravshipLanding.RM_LandingCensus"
HILLS = {1: "flat", 2: "small hills", 3: "large hills", 4: "mountainous", 5: "impassable"}
CODES = ["free", "deep water", "space", "edge", "zone", "mountain rock", "mountain roof", "great trunk", "great heart", "lava", "ground that cannot change",
         "unbreakable thing", "someone inside", "forbidden thing"]
ROCK, ROOF, TRUNK = 5, 6, 7
LOAD_S = 900        # danger: a save that never loads holds the game. The longest measured load is 40 s.
CALL_S = 900        # danger: a bridge that never answers holds the game. The longest measured map took 150 s.


def ship_cells(path=SHIP):
    """The deck of the ship, as (x, z). Row 0 of the export is the south row."""
    rows = ET.parse(path).getroot().find("rows")
    return [(x, z) for z, row in enumerate(rows) for x, c in enumerate(row) if c.get("IsNull") != "True" and c.findtext("foundationDef")]


def runs_of(cells):
    """[(z, x0, x1)] of the hull, moved so that its middle is 0,0: the game's root stands inside the ship."""
    mx = (min(x for x, _ in cells) + max(x for x, _ in cells)) // 2
    mz = (min(z for _, z in cells) + max(z for _, z in cells)) // 2
    rows = collections.defaultdict(list)
    for x, z in cells:
        rows[z - mz].append(x - mx)
    out = []
    for z in sorted(rows):
        xs = sorted(rows[z])
        start = prev = xs[0]
        for x in xs[1:]:
            if x != prev + 1:
                out.append((z, start, prev + 1))
                start = x
            prev = x
        out.append((z, start, prev + 1))
    return out


def turned(cells):
    return [(z, -x) for x, z in cells]


# ------------------------------------------------------------------------------------------------------------- the solver, a second hand
def solve(np, bad_by_cause, water, edge, runs, allowed):
    """{places, asked, cover, causes}. The same question as RM_FieldKernel.Solve, answered by other code."""
    h, w = edge.shape
    zs, x0s, x1s = [r[0] for r in runs], [r[1] for r in runs], [r[2] for r in runs]
    az0, az1, ax0, ax1 = max(0, -min(zs)), h - max(0, max(zs)), max(0, -min(x0s)), w - max(0, max(x1s) - 1)

    def over(mask):
        p = np.zeros((h, w + 1), np.int32)
        np.cumsum(mask, axis=1, out=p[:, 1:])
        s = np.zeros((az1 - az0, ax1 - ax0), np.int32)
        for z, a, b in runs:
            s += p[az0 + z:az1 + z, ax0 + b:ax1 + b] - p[az0 + z:az1 + z, ax0 + a:ax1 + a]
        return s
    on_map = over(edge) == 0
    by = {k: over(m) > 0 for k, m in bad_by_cause.items() if m.any()}
    if water.any():
        by["deep water"] = over(water) > allowed
    refused = np.zeros_like(on_map)
    for m in by.values():
        refused |= m
    good = on_map & ~refused
    alone = {}
    for k, m in by.items():
        others = np.zeros_like(on_map)
        for j, o in by.items():
            if j != k:
                others |= o
        alone[k] = int((on_map & m & ~others).sum())
    return {"asked": int(on_map.sum()), "places": int(good.sum()), "causes": {k: int((m & on_map).sum()) for k, m in by.items()}, "alone": alone}


def solid(np, rock, side):
    """Each cell that lies in some all-rock square of this side."""
    h, w = rock.shape
    p = np.zeros((h + 1, w + 1), np.int32)
    p[1:, 1:] = rock.cumsum(0).cumsum(1)
    full = (p[side:, side:] - p[:-side, side:] - p[side:, :-side] + p[:-side, :-side]) == side * side
    d = np.zeros((h + 1, w + 1), np.int32)
    fh, fw = full.shape
    d[:fh, :fw] += full
    d[side:side + fh, :fw] -= full
    d[:fh, side:side + fw] -= full
    d[side:side + fh, side:side + fw] += full
    return (d.cumsum(0).cumsum(1) > 0)[:h, :w]


def crushable(np, rock, roof, boulder, spur):
    """The rock rule (RM_RockKernel.Crushable), by other code."""
    h, w = rock.shape
    out = (rock & ~roof & ~solid(np, rock, spur + 1)) if spur > 0 else np.zeros_like(rock)
    seen = np.zeros_like(rock)
    for z, x in zip(*np.nonzero(rock)):
        if seen[z, x]:
            continue
        body, under = [(z, x)], False
        seen[z, x] = True
        for cz, cx in body:
            under |= bool(roof[cz, cx])
            for dz in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    a, b = cz + dz, cx + dx
                    if 0 <= a < h and 0 <= b < w and rock[a, b] and not seen[a, b]:
                        seen[a, b] = True
                        body.append((a, b))
        if not under and len(body) <= boulder:
            for c in body:
                out[c] = True
    return out


def layers(np, grid):
    w, h, packed = grid.split("|")[:3]
    a = np.frombuffer(gzip.decompress(base64.b64decode(packed)), np.uint8).reshape(3, int(h), int(w))
    return a[0], a[1], a[2] / 4.0


def rule(np, row, rules=None):
    """The four turns of the ship on one measured map. rules: another trunk size, boulder, spur or water share than the judge had."""
    codes, bits, trunk = layers(np, row["grid"])
    rules = {k: v for k, v in (rules or {}).items() if v is not None}
    codes = codes.copy()
    if "trunk" in rules:
        codes[codes == TRUNK] = 0
        codes[(trunk >= rules["trunk"]) & (codes == 0)] = TRUNK
    if "boulder" in rules or "spur" in rules:
        rock, roof = (bits & 1) > 0, (bits & 2) > 0
        soft = crushable(np, rock, roof, int(rules.get("boulder", 9)), int(rules.get("spur", 5)))
        codes[(codes == ROCK) & soft] = 0
        codes[(codes == 0) & rock & ~soft] = ROCK
    cells = ship_cells()
    allowed = int(len(cells) * rules.get("water", 0.1) + 1e-4)
    bad = {CODES[k]: codes == k for k in range(4, len(CODES))}
    out = []
    for _ in range(4):
        out.append(solve(np, bad, codes == 1, codes == 3, runs_of(cells), allowed))
        cells = turned(cells)
    return out


# ------------------------------------------------------------------------------------------------------------------------------- the game
def bridge():
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import rimbridge_client as rb
    host, port, token = rb.resolve_endpoint()
    s = rb.RimBridge(host=host, port=port, token=token, timeout=float(CALL_S))
    s.connect()

    def call(tool, **p):
        r = s.call(tool, p) or {}
        if isinstance(r, dict) and r.get("content"):
            try:
                r = json.loads(r["content"][0]["text"])
            except ValueError:
                pass
        return r if isinstance(r, dict) else {"success": False, "raw": str(r)[:300]}
    return call


def need(ok, what):
    if not ok:
        print("COULD NOT LOOK: " + what, flush=True)
        raise SystemExit(2)


def census(call, method, *args):
    r = call("jawa/static_call", type=CENSUS, method=method, args="|".join(args))
    said = str(r.get("result"))
    need(r.get("success") and not said.startswith(("REFUSED", "ERROR")), "%s: %s" % (method, str(r)[:300]))
    return said


def planet(call):
    """Every tile of the loaded planet: {id: (biome, hills, mutators, landmark)}."""
    import urllib.parse
    n = call("jawa/world_info_get")["tilesCount"]
    out = {}
    for a in range(0, n, 2000):
        r = call("jawa/world_state_get", range="%d-%d" % (a, min(n, a + 2000) - 1))
        for line in r["lines"]:
            f = line.split("|")
            out[int(f[0])] = (urllib.parse.unquote(f[1]), int(f[3]), [urllib.parse.unquote(m) for m in f[11].split(";") if m], bool(f[12]))
    need(len(out) == n, "the planet has %d tiles and %d were read" % (n, len(out)))
    return out


def load(call, save):
    if call("rimworld/get_game_info").get("status") != "game_loaded":
        call("rimworld/load_game", saveName=save)
    end = time.time() + LOAD_S
    while time.time() < end:
        if call("rimworld/get_game_info").get("status") == "game_loaded" and call("jawa/map_info").get("sizeX"):
            time.sleep(3)
            return
        time.sleep(1)
    need(False, "the save %s did not load in %d s" % (save, LOAD_S))


def take(a):
    call = bridge()
    if a.save:
        load(call, a.save)
    done = set()
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as fh:
            done = {json.loads(line)["tile"] for line in fh if line.strip()}
    hull = ";".join("%d:%d,%d" % r for r in runs_of(ship_cells()))
    world = planet(call)
    taken = {o.get("tile") for o in call("jawa/world_objects_get", limit=100000).get("objects") or []}
    sea = {t for t, v in world.items() if a.sea and re.search(a.sea, v[0])}
    groups = collections.defaultdict(list)
    for t, (biome, hills, _mut, _lm) in world.items():
        if t not in taken and t not in sea and (not a.only or biome in a.only.split(",")):
            groups[biome, hills].append(t)
    jobs = []
    for key in sorted(groups):
        tiles = sorted(groups[key])
        random.Random("%s/%s/%s" % (key + (a.seed,))).shuffle(tiles)
        jobs += [(key, t) for t in tiles[:a.per]]
    if a.layer:     # the tile tools read the surface alone: the biomes come from --only, on tiles far apart
        jobs = [((b, 1), 500 + 97 * i) for i, b in enumerate(b for b in a.only.split(",") for _ in range(a.per))]
    elif a.tiles:
        jobs = [(world[t][:2], t) for t in map(int, a.tiles.split(","))]
    k, n = map(int, a.shard.split("/"))
    jobs = [j for i, j in enumerate(jobs) if i % n == k and j[1] not in done]
    written = 0
    print("%d kinds of ground, %d maps to make here" % (len(groups), len(jobs)), flush=True)
    home = call("jawa/map_info").get("mapId")
    for (biome, hills), tile in jobs:
        t0 = time.time()
        where = {"layer": a.layer, "suggestedMapParent": "RM_SeabedSite", "biome": biome} if a.layer else {"suggestedMapParent": "Camp"}
        if a.size:
            where.update(sizeX=a.size, sizeZ=a.size)
        g = call("jawa/world_tile_map_generate", tile=tile, _rimBridgeTimeoutMs=CALL_S * 1000, **where)
        if g.get("mapId") is None:
            print("COULD NOT LOOK %s %s tile %d: %s" % (biome, HILLS.get(hills), tile, str(g.get("message") or g)[:200]), flush=True)
            continue
        call("jawa/set_current_map", mapId=g["mapId"])
        made = time.time() - t0
        fit = census(call, "Fit", hull)
        w, h, packed, names = census(call, "Grid", "all").split("|")
        row = {"biome": biome, "hills": hills, "tile": tile, "mutators": world[tile][2], "landmark": world[tile][3], "made_s": round(made, 1), "fit": fit,
               "arrive": census(call, "Arrive", hull) if a.arrive else None, "names": names, "grid": "%s|%s|%s" % (w, h, packed), "mapBiome": call("jawa/map_info").get("mapBiome")}
        with open(a.out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        written += 1
        print("%-20s %-12s tile %5d %5.0f s  places by turn %s  %s" % (biome, HILLS.get(hills), tile, time.time() - t0, re.findall(r"places=(\d+)", fit), names[:110]), flush=True)
        if home is not None:
            call("jawa/set_current_map", mapId=home)
        call("jawa/map_drop", mapIndex=g.get("mapIndex"), notifyPlayer=False)
        for o in call("jawa/world_objects_get", tiles=str(tile)).get("objects") or []:
            if o.get("def") in ("Camp", "RM_SeabedSite"):
                call("jawa/world_objects_remove", ids=str(o["id"]))
    return 0 if written == len(jobs) else 2


# ------------------------------------------------------------------------------------------------------------------------------ the table
def measured(np, path_list, rules):
    from concurrent.futures import ProcessPoolExecutor
    rows = []
    for p in path_list:
        with open(p, encoding="utf-8") as fh:
            rows += [json.loads(line) for line in fh if line.strip()]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        answers = list(pool.map(_one, [(r, rules) for r in rows], chunksize=2))
    return list(zip(rows, answers))


def _one(job):
    import numpy as np
    return rule(np, *job)


def table(a):
    import numpy as np
    rules = {"trunk": a.trunk, "boulder": a.boulder, "spur": a.spur, "water": a.water}
    got = measured(np, a.files, rules)
    need(got, "no map in %s" % a.files)
    asked_otherwise = any(v is not None for v in rules.values())
    groups = collections.defaultdict(list)
    wrong = 0
    for row, turns in got:
        said = [int(x) for x in re.findall(r"places=(\d+)", row["fit"])]
        broken = sum(int(x) for x in re.findall(r"(?:broken|missed)=(\d+)", row["fit"]))
        if broken or (not asked_otherwise and said != [t["places"] for t in turns]):
            wrong += 1
            print("INSTRUMENT FAULT tile %s: the game says %s, this program %s; %d answers against the judge" % (row["tile"], said, [t["places"] for t in turns], broken))
        groups[row["biome"], row["hills"]].append((row, turns))
    print("| biome | ground | maps | share that lands | worst map | turns with a place | what refuses (share of places) | what refuses alone |")
    print("|---|---|---|---|---|---|---|---|")
    none = []
    for (biome, hills), l in sorted(groups.items()):
        asked = sum(t["asked"] for _, ts in l for t in ts)
        shares = [sum(t["places"] for t in ts) / max(1, sum(t["asked"] for t in ts)) for _, ts in l]
        why, alone = collections.Counter(), collections.Counter()
        for _, ts in l:
            for t in ts:
                why.update(t["causes"])
                alone.update(t["alone"])
        pct = lambda c: ", ".join("%s %.0f%%" % (k, 100.0 * v / asked) for k, v in c.most_common(4) if v / asked >= 0.005) or "nothing"
        turns = ["%d" % sum(1 for t in ts if t["places"]) for _, ts in l]
        print("| %s | %s | %d | %.1f%% | %.1f%% | %s of 4 | %s | %s |" % (biome, HILLS.get(hills, hills), len(l), 100 * sum(t["places"] for _, ts in l for t in ts) / max(1, asked),
                                                                        100 * min(shares), "/".join(turns), pct(why), pct(alone)))
        none += [(biome, HILLS.get(hills, hills), r["tile"]) for r, ts in l if not any(t["places"] for t in ts)]
    print("\nmaps %d, kinds of ground %d, maps with no place at any turn %d: %s" % (len(got), len(groups), len(none), ", ".join("%s %s (tile %d)" % n for n in none) or "none"))
    if wrong:
        print("%d maps where two answers differ" % wrong)
        return 2
    return 1 if none else 0


def selftest():
    import numpy as np
    cells = ship_cells()
    fails = []
    xs, zs = [x for x, _ in cells], [z for _, z in cells]
    if (len(cells), max(xs) - min(xs) + 1, max(zs) - min(zs) + 1) not in ((3275, 92, 86), (3275, 86, 92)):
        fails.append("the ship has %d cells, %d by %d" % (len(cells), max(xs) - min(xs) + 1, max(zs) - min(zs) + 1))
    rnd = random.Random(3)
    ring = [(x, z) for x in range(-3, 4) for z in range(-2, 4) if abs(x) == 3 or z in (-2, 3) or (z == 0 and x < 0)]
    yes = 0
    for _ in range(25):
        h, w = rnd.randint(10, 22), rnd.randint(10, 22)
        code = np.array([[rnd.choices([0, 1, 3, 5, 7], [70, 20, .4, 1, 1])[0] for _ in range(w)] for _ in range(h)])
        shape = ring
        for turn in range(4):
            got = solve(np, {"mountain rock": code == 5, "great trunk": code == 7}, code == 1, code == 3, runs_of(shape), 4)
            mx, mz = (min(x for x, _ in shape) + max(x for x, _ in shape)) // 2, (min(z for _, z in shape) + max(z for _, z in shape)) // 2
            asked = places = 0
            for az in range(h):
                for ax in range(w):
                    under = [(ax + x - mx, az + z - mz) for x, z in shape]
                    if any(x < 0 or z < 0 or x >= w or z >= h or code[z, x] == 3 for x, z in under):
                        continue
                    asked += 1
                    kinds = [code[z, x] for x, z in under]
                    places += not any(k > 3 for k in kinds) and kinds.count(1) <= 4
            yes += places
            if (got["asked"], got["places"]) != (asked, places):
                fails.append("turn %d: %s, want %s" % (turn, (got["asked"], got["places"]), (asked, places)))
            shape = turned(shape)
    if not yes:
        fails.append("no scene of the self-test lets the ship down: it proves nothing")
    rock = np.zeros((12, 30), bool)
    rock[:, :12] = True
    rock[5:7, 12:28] = True
    soft = crushable(np, rock, np.zeros_like(rock), 9, 4)
    if not soft[5, 20] or soft[5, 5] or crushable(np, rock, np.zeros_like(rock), 9, 0).any():
        fails.append("the rock rule: a spur 2 wide is crushed, a mountain 12 wide is not")
    # a what-if that names one rule keeps the shipped value of every other: a ridge 2 wide, crushable as the game coded it
    codes, bits = np.zeros((130, 130), np.uint8), np.zeros((130, 130), np.uint8)
    bits[64:66, :] = 1
    row = {"grid": "130|130|" + base64.b64encode(gzip.compress(np.stack([codes, bits, codes]).tobytes())).decode()}
    as_made, asked = (sum(t["places"] for t in rule(np, row, r)) for r in (None, {"boulder": 9.0}))
    if not as_made or asked != as_made:
        fails.append("--boulder 9, the shipped value, changes the places from %d to %d" % (as_made, asked))
    # a map that the game would not make is "could not look", never a finished census
    global bridge, planet
    real = bridge, planet
    bridge = lambda: lambda tool, **p: {"objects": []} if tool == "jawa/world_objects_get" else {}
    planet = lambda call: {7: ("RM_Greentide", 1, [], False)}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            rc = main(["take", "--out", os.path.join(HERE, "no_such_census.jsonl")])
    finally:
        bridge, planet = real
    if rc != 2:
        fails.append("take exits %s after a map that the game did not make" % rc)
    for f in fails[:10]:
        print("FAIL " + f)
    print("RESULT %s" % ("PASS" if not fails else "FAIL"))
    return 1 if fails else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="do", required=True)
    t = s.add_parser("take")
    t.add_argument("--out", required=True)
    t.add_argument("--save", help="the planet's save, by its name in the game's Saves folder; none: the game that is loaded")
    t.add_argument("--per", type=int, default=1, help="maps for each biome and kind of ground")
    t.add_argument("--arrive", action="store_true", help="also ask for the place that an arriving ship gets, which opens a hollow where there is none")
    t.add_argument("--only", help="biomes, by comma")
    t.add_argument("--layer", help="RM_SeabedLayer: maps of the sea floor, of the floor biomes that --only names")
    t.add_argument("--size", type=int, help="cells of a side; none: as the planet has it (the campaign's planet: 325)")
    t.add_argument("--tiles", help="these tiles and no others, by comma: to make one map again")
    t.add_argument("--shard", default="0/1", help="k/n: this game makes every n-th map from the k-th")
    t.add_argument("--seed", default="1")
    t.add_argument("--sea", default="TwilightSea|GreySea|TheScald|PropaneLake|TheChill", help="biomes of open sea: no ship lands on the surface there")
    v = s.add_parser("table")
    v.add_argument("files", nargs="+")
    for name in ("trunk", "boulder", "spur", "water"):
        v.add_argument("--" + name, type=float)
    a = p.parse_args(argv)
    return take(a) if a.do == "take" else table(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
