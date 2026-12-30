"""worldrules.py - the rules that say where each biome lies, read from their JSON file, and the measures that they speak of.

The rules are data (world/map_table/rules_2026-12-29.json): each has a biome (or * for all) and `breaks_if`, a Python expression
over the measures below. `measures` reads a planet once; `broken` answers which tiles break which rule. Nothing here paints.
"""
import collections
import json
import math
import os

import planet as P

REPO = os.path.abspath(os.path.join(P.UTILS, "..", "..", ".."))
RULES = os.path.join(REPO, "world", "map_table", "rules_2026-12-29.json")
JUNGLE = frozenset(("RM_Greentide", "RM_Webwork", "RM_FeverWood", "RM_Miasma"))
CONTAGION, FORGE = "RM_Contagion", "RM_TheForge"
NOT_RIM = frozenset((CONTAGION, FORGE, P.SCALD))
FAR = 999                       # steps to a thing that is not on the planet, and the share of the way where no wind from the Scald comes
WIND_SPREAD = 8.0               # degrees to each side that the stream of the Scald widens on its way
NEAR_RING = 7                   # steps from the Scald: the mountains of the crater; the next range begins at 8
FLOOD_STEPS = 9                 # steps that a flood runs from the rain mountain that feeds it
FLOOD_OFTEN = 4                 # nearer than this many steps the ground floods often
FLOOD_CLIMB = 60.0              # metres that a flood may rise on one step: the maps hold no river beds


def steps(p, tiles):
    """{tile: steps to the nearest of these tiles}."""
    d = {t: 0 for t in tiles}
    edge = list(tiles)
    while edge:
        nxt = []
        for t in edge:
            for n in p.near(t):
                if n not in d:
                    d[n] = d[t] + 1
                    nxt.append(n)
        edge = nxt
    return d


def bearing(v):
    """Degrees round the line from the sun point to the point farthest from the sun. A high wind keeps its bearing."""
    return math.degrees(math.atan2(float(v[1]), float(v[2])))


def wind(p):
    """{tile: share of the way} for each tile that the high wind from the Scald reaches: it rises over the Scald, blows away from the
    sun point, and comes down at the terminator. 0 is the shore of the Scald, 1 the terminator."""
    shore = {}
    for t, s in p.tiles.items():
        if s.biome == P.SCALD:
            b = int(math.floor(bearing(p.geom.vec[t]) / 2.0))
            shore[b] = max(shore.get(b, 0.0), p.arc(t))
    out = {}
    if not shore:
        return out
    for t in p.tiles:
        arc, b = p.arc(t), bearing(p.geom.vec[t]) / 2.0 - 0.5
        off, k = min((abs((b - k + 90) % 180 - 90) * 2.0, k) for k in shore)
        if arc > shore[k] and off <= 1.0 + WIND_SPREAD:
            out[t] = (arc - shore[k]) / (90.0 - shore[k])
    return out


def seeps(p):
    """The brackish rivers that ooze from the foothills back to the shrinking Grey Sea: [the land tiles of each]. Every river that ends
    in the Grey Sea is one, and none comes out of the Scald."""
    out = []
    for r in p.rivers():
        sea = {p.tiles[t].biome for t in r} & P.SEAS
        if P.GREY in sea and P.SCALD not in sea:
            out.append({t for t in r if p.tiles[t].biome not in P.SEAS})
    return out


def rain_mountains(p):
    return [t for t, s in p.tiles.items() if s.hills >= 4 and s.rain > 0 and s.biome not in P.SEAS and p.arc(t) < 90]


def floods(p):
    """{tile: steps} from the nearest mountain that gets rain, on a way that runs downhill. No other tile can flood."""
    d = {t: 0 for t in rain_mountains(p)}
    edge = sorted(d)
    for k in range(1, FLOOD_STEPS + 1):
        nxt = []
        for t in edge:
            for n in p.near(t):
                if n not in d and p.tiles[n].biome not in P.SEAS and p.tiles[n].elev <= p.tiles[t].elev + FLOOD_CLIMB:
                    d[n] = k
                    nxt.append(n)
        edge = nxt
    return d


def patches(p):
    """{tile: (size of its patch of one biome, tiles round the patch, how many of those are jungle)}."""
    out, left = {}, set(p.tiles)
    while left:
        first = left.pop()
        same, todo, rim = {first}, [first], set()
        while todo:
            for n in p.near(todo.pop()):
                if p.tiles[n].biome != p.tiles[first].biome:
                    rim.add(n)
                elif n not in same:
                    same.add(n)
                    left.discard(n)
                    todo.append(n)
        row = (len(same), sum(p.tiles[n].biome not in NOT_RIM for n in rim), sum(p.tiles[n].biome in JUNGLE for n in rim))
        out.update((t, row) for t in same)
    return out


def measures(p):
    """{tile: {measure: value}}: the words that a rule may use."""
    of = collections.defaultdict(list)
    for t, s in p.tiles.items():
        of[s.biome].append(t)
    oozing = set().union(*seeps(p))
    d = {"scald": steps(p, of[P.SCALD]), "sea": steps(p, of[P.TWILIGHT] + of[P.GREY]),
         "river": steps(p, [t for t, s in p.tiles.items() if s.rivers]), "jungle": steps(p, [t for b in JUNGLE for t in of[b]]),
         "cathedral": steps(p, of["RM_RustCathedral"]),
         "palace": steps(p, [o["tile"] for o in p.places if "Palace" in (o.get("name") or "")]),
         "wind": wind(p), "flood": floods(p), "seep": steps(p, sorted(oozing))}
    towns, size = {o["tile"] for o in p.places if o.get("isSettlement")}, patches(p)
    out = {}
    for t, s in p.tiles.items():
        m = {k: v.get(t, FAR) for k, v in d.items()}
        m.update(tile=t, biome=s.biome, hills=s.hills, elev=s.elev, heat=s.heat, rain=s.rain, pollution=s.pollution, region=p.region_name(t),
                 sun=p.arc(t), town=t in towns, patch=size[t][0], patch_rim=size[t][1], patch_green=size[t][2],
                 river_end=len(s.rivers) == 1 and not p.downstream(t)[1], seep_head=t in oozing and not p.downstream(t)[0])
        out[t] = m
    return out


def load(path=RULES):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def breaks(rule, m, biome=None):
    """Does a tile with these measures break the rule? biome: ask it for another biome than the one it has."""
    b = biome or m["biome"]
    if rule["biome"] not in ("*", b):
        return False
    code = rule.get("_code") or rule.setdefault("_code", compile(rule["breaks_if"], rule["id"], "eval"))
    return bool(eval(code, {"__builtins__": {}}, dict(m, biome=b)))


def broken(p, rules, m=None):
    """{rule id: [tiles that break it]}, every rule named, also one that nothing breaks."""
    m = m or measures(p)
    return {r["id"]: [t for t in sorted(p.tiles) if breaks(r, m[t])] for r in rules}
