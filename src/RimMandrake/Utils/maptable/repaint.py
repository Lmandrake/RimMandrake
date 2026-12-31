#!/usr/bin/env python3
"""repaint.py - the repaint of the whole planet by the rules, as a list of edits that `maptable replay` runs. No game is needed.

    python3 repaint.py make <dump folder> <list.jsonl>      work out the repaint of the planet in the dump and write the list
    python3 repaint.py check <dump folder> <list.jsonl>     hold the planet that the list gives against the rules and the rulings
    python3 repaint.py draw <dump folder> <list.jsonl> <folder>      the drawn maps, now and after

A dump folder is what `maptable check` leaves (states.txt, places.json, regions.json). Each stage below takes a planet and gives a
planet; the stages run in the order of STAGES, and each becomes one edit of the list. The same dump gives the same list.
The numbers in capitals are the choices of the agent inside the user's words; the words stand in the rules file.
"""
import argparse
import collections
import datetime
import heapq
import math
import os
import random
import sys

import numpy as np

import edits as E
import planet as P
import promises as Q
import record as R
import worldrules as W

TILE = 1.465                         # degrees from the middle of a tile to the middle of the next
DRY = ("RM_Stillsand", "RM_LongShade", "RM_LeaningScrub")        # "the desert round it"
CANYON, WASTES, ABYSS, ICE, BLUE = "RM_FloodedCanyon", "RM_Wastes", "RM_Abyss", "RM_SleepingIce", "RM_BlueDesert"
SLIME, SUMP, ROT, WARSCAR, CATHEDRAL = "RM_GelatinousSlime", "RM_TheSump", "RM_TheRot", "RM_Warscar", "RM_RustCathedral"

# --- the crater ---
RIM_WIDTH, RIM_WANDER = 5.3, 1.2     # tiles from the shore to the outer foot of the mountains, and how much that wanders
CREST, CREST_HALF = 2.4, 0.75        # the crest that nobody crosses: its distance from the shore, and half its width
FOOT = 3.2                           # tiles of foothills outside
THIN = (3, 3)                        # links of a rain river that are a creek, and then a small river, below its spring
SIZES = ("Creek", "River", "LargeRiver", "HugeRiver")
PAN = 4                              # tiles of salt where a river dies
CREST_M, SHORE_M, FOOT_M = 2350.0, 1350.0, 1150.0                 # heights: on the crest, on the shore, on the outer foot
WOOD_FOOT_M = 500.0                  # and at most so high beside the Fever Wood
GAP_M = 380.0                        # the height of a gap at the shore; it falls outward
WARTHORN = 16641
WEB_FROM = -0.35                      # the share of the jungle behind the rivers that is Webwork: about two thirds
SPECK = 3                            # a patch of so few tiles is no place
REACH = 15                           # steps that a tile looks for ground to take
KEEP = frozenset((WARTHORN, 3638, 6645))       # Warthorn in its jungle, the oasis of Gorga's palace, Bitterleaf on its island
KILN = frozenset((650, 6323, 11181, 11182, 11183))               # the crater of the Kiln: Wastes, as he ruled
FEVER = "Fever Wood"
DRY_PEAKS = ("Ashfall Range",)       # the wet wind never comes there: its red peaks become Cracked Lands, which keep their rain and flood
SEEP_M, SEEP_SLACK = 500.0, 60.0     # a seep begins at most so high; a tile a little above that is lowered to it and keeps its river
LOW_SUN = 60.0                       # degrees: past it the sun is too weak for the high jungle
PEAK, PEAK_M, SHOULDER_M = 16640, 5000.0, 2300.0                   # the mountain over Warthorn, its top and its shoulders
PEAK_NAME, PEAK_LABEL = "Cloudthief", 16616   # its name on the globe, and the tile at its foot where the name stands
NEW_REGION = -7                      # stands in the list for the number that the game gives a region at the moment it is made (cli.py)
PEAK_RIVER = (PEAK, WARTHORN)        # from there the river of Warthorn runs as it did

# --- the night ---
DUSK, DUSK_WANDER = 88.0, 3.8          # degrees: past it the dry lands of the day end
DARK_LINE, DARK_WANDER = 104.5, 5.4  # degrees: outside it the Abyss, inside it the ice
RAGGED = 3.0                         # steps that the border of the Rot wanders into the ice and back
TONGUE = 12.0                        # steps that a tongue of ice or blue desert reaches into the other
SLIME_TILES, SUMP_TILES, CAULDRON_TILES = 250, 150, 560
BEND, BEND_SIZE = 4.2, 13.0          # degrees that a border of the dusk is pushed to the side, and the size of a bend
SMALL_BEND, SMALL_BEND_SIZE = 2.6, 5.0                            # the same for the small bends on the big ones
DUSK_BELT = (72.0, 80.0, 104.0, 112.0)                            # the bends begin, are whole, are whole, and end here
EDGE = (90.3, 4.5)                   # degrees: the Abyss begins at the first, and up to twice the second farther in
SCRAP = 9                            # a scrap of so few tiles in the belt is no place either
# --- pollution ---
DOOM, DOOM_NAME = 1.0, "RUT_GapingDoom"
JUNKERS = (0.35, 0.25, 0.15, 0.08)   # on a Junker town, and one, two and three steps from it
NEAR_WASTES = (6, 0.12)              # Wastes at most so many steps from a Junker town or the Warscar get so much
RIVER_FADE, RIVER_RUN = 0.8, 8       # what each tile downriver keeps of the tile above, and how far it goes


def noise(seed, size):
    """A smooth field over the globe, about -1 to 1, that is the same on every machine: hills of `size` degrees."""
    rnd = random.Random(seed)
    waves = []
    for _ in range(24):
        d = [rnd.gauss(0, 1) for _ in range(3)]
        m = math.sqrt(sum(x * x for x in d))
        k = 180.0 / size * rnd.uniform(0.7, 1.3)
        waves.append((d[0] / m * k, d[1] / m * k, d[2] / m * k, rnd.uniform(0, 2 * math.pi)))
    amp = 1.0 / math.sqrt(len(waves) / 2.0) / 1.6
    return lambda v: max(-1.0, min(1.0, amp * sum(math.sin(a * float(v[0]) + b * float(v[1]) + c * float(v[2]) + f) for a, b, c, f in waves)))


def towns(p):
    return {o["tile"]: o for o in p.places if o.get("isSettlement")}


def raised(s, metres):
    """A copy of the tile at another height; the heat goes with it by the ruled loss."""
    s = s.copy()
    s.heat = round(s.heat - E.LAPSE * (max(0.0, metres) - max(0.0, s.elev)), 1)
    s.elev = float(round(metres))
    return s


def lowered(s, back):
    """A single peak that stands alone: large hills, and the ground that it had."""
    s = s.copy()
    s.hills, s.biome = 3, back
    return s


def shore_distance(p, reach=12):
    """{tile: distance from the water of the Scald in widths of a tile}, for the land at most `reach` steps from it."""
    water = [t for t, s in p.tiles.items() if s.biome == P.SCALD]
    edge = [p.geom.vec[t] for t in water if any(p.tiles[n].biome != P.SCALD for n in p.near(t))]
    near = W.steps(p, water)
    dot = lambda a, b: sum(float(x) * float(y) for x, y in zip(a, b))
    return {t: math.degrees(math.acos(min(1.0, max(dot(p.geom.vec[t], e) for e in edge)))) / TILE
            for t, k in near.items() if 0 < k <= reach and p.tiles[t].biome not in P.SEAS}


def boiling(p):
    """The boiling rivers: {first land tile: the tiles of the river from there down}, but not the one that would climb over a mountain."""
    out = {}
    for t, s in p.tiles.items():
        if s.biome == P.SCALD and len(s.rivers) == 1:
            first = list(s.rivers)[0]
            if p.tiles[first].hills < 5:
                way = [first]
                while len(way) < 400:
                    down = [n for n in p.downstream(way[-1])[1] if n not in way]
                    if not down:
                        break
                    way.append(min(down, key=lambda n: p.tiles[n].dist))
                out[first] = way
    return out


# ---- the stages -----------------------------------------------------------------------------------------------------
def star(p):
    """Two loops of a river in the south are cut and the river runs one way again (the pick of the tour)."""
    for cut in ([14319], [7653]):
        p = p.with_tiles(E.river_remove(p, cut))
    return p.with_tiles(E.river_turn(p, 14323, 3154))


def crater(p):
    """A real rim round the Scald: shore, crest, outer slope and foothills, whole but for the gaps of the boiling rivers."""
    far, wander, rough = shore_distance(p), noise("rim", 14), noise("crest", 6)
    gaps = {t for way in boiling(p).values() for t in way}
    lived = towns(p)
    wood = {t for t, s in p.tiles.items() if p.region_name(t) == FEVER or s.biome == "RM_FeverWood"}
    beside = {n for t in wood for n in p.near(t)} - wood
    new = {}
    for t, d in far.items():
        s, v = p.tiles[t].copy(), p.geom.vec[t]
        if t in wood or t in KEEP or t in KILN:
            continue
        if t in beside and t not in gaps:                      # the wall stops one tile short of the Fever Wood: green foothills there
            if s.hills >= 4 or s.biome not in W.JUNGLE and d <= RIM_WIDTH + FOOT and s.biome in DRY + (W.CONTAGION, "RM_WeepingStones"):
                s = raised(s, min(s.elev, WOOD_FOOT_M))
                s.hills, s.biome = min(s.hills, 3), s.biome if s.biome in W.JUNGLE else "RM_Greentide"
                new[t] = s
            continue
        foot = RIM_WIDTH + RIM_WANDER * wander(v)
        if t in gaps:
            if d <= foot + 1.0:
                s = raised(s, max(s.elev, GAP_M - 45.0 * (d - 1.0)))
                s.hills = 1 if d <= foot else 2
                new[t] = s
            continue
        if d <= foot:
            crest = CREST + 0.45 * rough(v)
            top = CREST_M + 260.0 * rough(v)
            high = (SHORE_M + (top - SHORE_M) * (d - 1.0) / max(0.4, crest - 1.0) if d <= crest
                    else top + (FOOT_M - top) * (d - crest) / max(1.0, foot - crest))
            level = 5 if abs(d - crest) <= CREST_HALF and s.biome != W.FORGE and not s.roads and not s.rivers and t not in lived else 4
            if t in lived:
                level, high = min(s.hills, 4), max(s.elev, 120.0)
                if s.elev < 100:                         # a harbour in a cove of the wall
                    level, s.biome = 3, CANYON
            s = raised(s, max(high, min(s.elev, high + 150.0)))
        elif d <= foot + FOOT:
            out = (d - foot) / FOOT
            level = max(3 if out < 0.5 else 2, min(s.hills, 4))
            if out < 0.6 and d < 7 and rough(v) > 0.45 and t not in lived and not s.rivers:         # a spur that runs out of the wall
                level = 4
            s = raised(s, max(s.elev, FOOT_M * (1.0 - out) + s.elev * out + 60.0 * rough(v)))
        else:
            continue
        s.hills = level
        new[t] = s
    return p.with_tiles(new)


def contagion(p):
    """The red valleys on every tall mountain that the wet wind of the Scald reaches, and on no other ground."""
    rules = {r["id"]: r for r in W.load()["rules"]}
    m = W.measures(p)
    new = {}
    for t, s in p.tiles.items():
        if t in KEEP:
            continue
        for k in ("contagion-on-every-mountain-round-the-scald", "contagion-on-the-tall-mountains-in-the-wet-wind"):
            if W.breaks(rules[k], m[t]):
                new[t] = s.copy()
                new[t].biome = W.CONTAGION
    p = p.with_tiles(new)
    alone = [t for t in new if sum(p.tiles[n].hills >= 4 for n in p.near(t)) < 2]
    p = p.with_tiles({t: lowered(p.tiles[t], back=m[t]["biome"]) for t in alone})
    lost = [t for t in p.tiles if W.breaks(rules["contagion-only-in-the-wet-wind"], m[t]) and p.region_name(t) in DRY_PEAKS]
    return p.with_tiles(E.biome(p, lost, CANYON))           # these keep their rain, so they flood


def is_spring(p, t):
    s = p.tiles[t]
    return s.hills == 4 and s.biome == W.CONTAGION


def mountain(p):
    """The river of Warthorn begins on one tremendously tall mountain with the Contagion on its top, which a person can climb."""
    new = {PEAK: raised(p.tiles[PEAK], PEAK_M)}
    new[PEAK].biome = W.CONTAGION
    for t in p.near(PEAK):
        if t != WARTHORN:
            new[t] = raised(p.tiles[t], SHOULDER_M)
    for s in new.values():
        s.hills, s.region = 4, NEW_REGION
    p = p.with_tiles(new)
    p.regions[NEW_REGION] = {"uniqueID": NEW_REGION, "def": "Desert", "name": PEAK_NAME, "drawAngle": 0.0, "maxDrawSizeInTiles": 4.0, "center_tile": PEAK_LABEL,
                             "drawCenter": dict(zip("xyz", (float(x) for x in p.geom.vec[PEAK_LABEL])))}
    return p.with_tiles(E.river_add(p, list(PEAK_RIVER), "Creek"))


def seeps_begin_low(p):
    """The rivers of the Grey Sea are old water that oozes out of the foothills: what lies higher than that is no river."""
    for r in W.seeps(p):
        while True:
            head = max(r, key=lambda t: p.tiles[t].dist)
            if p.tiles[head].hills < 4 and p.tiles[head].elev <= SEEP_M + SEEP_SLACK:
                break
            p = cut_down(p, head)
            r.discard(head)
        s = raised(p.tiles[head], min(SEEP_M, p.tiles[head].elev))
        s.mutators = ["Headwater" if m == "RiverDelta" else m for m in s.mutators]             # a spring is no delta
        p = p.with_tiles({head: s})
    return p


def up_to_a_spring(p, head, far, reach=4):
    """The shortest way from the head of a river up to a mountain that can feed it, outside the crest: [spring ... the tile above the head]."""
    came, edge = {head: None}, [head]
    for _ in range(reach):
        nxt = []
        for t in edge:
            for n in sorted(p.near(t), key=lambda n: (not is_spring(p, n), -p.tiles[n].elev, n)):
                s = p.tiles[n]
                if n in came or far.get(n, 99) <= CREST or s.rivers or s.biome in P.SEAS or s.biome == W.FORGE or s.hills == 5:
                    continue
                came[n] = t
                if is_spring(p, n):
                    way = [n]
                    while came[way[-1]] is not None:
                        way.append(came[way[-1]])
                    return way
                nxt.append(n)
        edge = nxt
    return None


def cut_down(p, head):
    """Take the links of one head away. -> the planet, with a river that begins one tile lower."""
    return p.with_tiles(E.river_remove(p, [head]))


def rivers(p):
    """Each river begins on a mountain that can feed it. The boiling ones begin at the Scald, in a gap."""
    fifth = [t for t, s in p.tiles.items() if s.biome == P.SCALD and s.rivers and p.tiles[list(s.rivers)[0]].hills > 2]
    for t in fifth:                                           # it climbed over the wall: from now on it begins on the outer slope
        p = cut_down(p, t)
    p = seeps_begin_low(p)
    far, oozing = shore_distance(p), set().union(*W.seeps(p))
    for _ in range(400):
        heads = [t for t, s in sorted(p.tiles.items()) if len(s.rivers) == 1 and not p.downstream(t)[0] and s.biome != P.SCALD and t not in oozing]
        done = True
        for h in heads:
            if is_spring(p, h) and far.get(h, 99) > CREST:
                continue
            done = False
            way = None if p.tiles[h].biome == W.FORGE or p.tiles[h].hills == 5 or far.get(h, 99) <= CREST else up_to_a_spring(p, h, far)
            if way:
                p = p.with_tiles(E.river_add(p, way, p.tiles[h].rivers[list(p.tiles[h].rivers)[0]]))
            else:
                p = cut_down(p, h)
            break
        if done:
            break
    p = comb(p)
    return red_only_at_the_top(p)


def comb(p):
    """Creeks that begin two tiles or less from each other and run side by side: the shorter one goes."""
    for _ in range(60):
        heads = [t for t, s in sorted(p.tiles.items()) if len(s.rivers) == 1 and not p.downstream(t)[0] and s.biome != P.SCALD]
        runs = {}
        for h in heads:
            way = [h]
            while True:
                down = p.downstream(way[-1])[1]
                if len(down) != 1 or len(p.tiles[down[0]].rivers) > 2:
                    break
                way.append(down[0])
            runs[h] = way
        pair = [(len(runs[a]), a) for a in heads for b in heads if a != b and b in p.ring(a, 2) and (len(runs[a]), a) < (len(runs[b]), b)]
        pair = [x for x in pair if x[0] <= 8 and p.downstream(runs[x[1]][-1])[1]]
        if not pair:
            break
        for t in runs[min(pair)[1]]:
            p = p.with_tiles(E.river_remove(p, [t]))
    return p


def red_only_at_the_top(p):
    """Below the first clear tile a river passes no Contagion again: a mountain in its way becomes a valley."""
    clear, new = set(), {}
    for t in sorted((t for t, s in p.tiles.items() if s.rivers and s.biome not in P.SEAS), key=lambda t: -p.tiles[t].dist):
        up = p.downstream(t)[0]
        s = p.tiles[t]
        if s.biome != W.CONTAGION:
            clear.add(t)
        elif any(n in clear or p.tiles[n].biome == P.SCALD for n in up):
            clear.add(t)
            new[t] = s.copy()
            new[t].hills, new[t].biome = 3, "RM_Greentide" if p.arc(t) <= LOW_SUN else "RM_LeaningScrub"
    return p.with_tiles(new)


def downhill(p):
    """Water runs down: from the mouth up no river tile is lower than the next, and from the source down none is higher."""
    land = [t for t, s in p.tiles.items() if s.rivers and s.biome not in P.SEAS]
    low, new = {}, {}
    for t in sorted(land, key=lambda t: p.tiles[t].dist):
        low[t] = max([low[n] + 2.0 for n in p.downstream(t)[1] if n in low] + [2.0])
    at = {}
    for t in sorted(land, key=lambda t: -p.tiles[t].dist):
        above = [at[n] - 2.0 for n in p.downstream(t)[0] if n in at]
        at[t] = max(low[t], min([p.tiles[t].elev] + above))
        if round(at[t]) != p.tiles[t].elev:
            new[t] = raised(p.tiles[t], round(at[t]))
    return p.with_tiles(new)


def fill(p, todo, rules, choice, m):
    """Give each tile the biome that most of its neighbours have, out of `choice`, when no rule forbids it there; from the edge in.
    A tile with no such neighbour looks farther out, at most REACH steps; one that finds nothing there stays as it is."""
    todo, now, held = set(todo), {t: s.biome for t, s in p.tiles.items()}, {}

    def best(t, tiles):
        c = collections.Counter(now[n] for n in tiles if n not in todo and now[n] in choice)
        ok = [b for b in c if not any(W.breaks(r, m[t], b) for r in rules)]
        return min(ok, key=lambda b: (-c[b], b)) if ok else None
    while todo:
        new = {t: b for t in sorted(todo) for b in [best(t, p.near(t))] if b}
        if not new:
            for t in sorted(todo):
                b = next((b for k in range(2, REACH + 1) for b in [best(t, p.ring(t, k))] if b), None)
                if b:
                    new[t] = b
            held.update(new)
            break
        now.update(new)
        held.update(new)
        todo -= set(new)
    return p.with_tiles(E.paint(p, held))


def ground(p):
    """Every rule of a biome, in the order of the file: a tile that breaks one takes what the rule says, or what lies round it."""
    doc = W.load()
    for _ in range(6):
        m = W.measures(p)
        todo, paint, flat, dry, green = set(), {}, {}, set(), set()
        for t in sorted(p.tiles):
            if t in KEEP or t in KILN:
                continue
            here = m[t]
            for r in doc["rules"]:
                if not W.breaks(r, here) or "ask" in r["becomes"] or "stage" in r["becomes"]:
                    continue
                k = r["becomes"]
                if "hills" in k:
                    flat[t] = p.tiles[t].copy()
                    flat[t].hills = k["hills"]
                elif "biome" in k:
                    paint[t] = k["biome"]
                    here = dict(here, biome=k["biome"])
                    todo.discard(t), dry.discard(t), green.discard(t)
                else:
                    (dry if k["fill"] == "desert" else green if k["fill"] == "jungle" else todo).add(t)
        if not (todo or paint or flat or dry or green):
            break
        todo, dry = todo - dry - green, dry - green
        p = p.with_tiles(flat)
        p = p.with_tiles(E.paint(p, {t: b for t, b in paint.items() if t not in todo | dry | green}))
        hard = [r for r in doc["rules"] if "hills" not in r["becomes"] and not r.get("last")]
        held = p.with_tiles({})
        for t in todo | dry | green:                          # a tile that waits for its ground lends it to nobody
            held.tiles[t] = held.tiles[t].copy()
            held.tiles[t].biome = "?"
        for some, choice in ((green, W.JUNGLE - {"RM_Miasma"}), (dry, DRY), (todo | dry, doc["fill_from"])):
            held = fill(held, {t for t in some if held.tiles[t].biome == "?"}, hard, choice, m)
        left = [t for t, s in held.tiles.items() if s.biome == "?"]
        for t in left:
            held.tiles[t].biome = p.tiles[t].biome
        same, p = all(held.tiles[t] == p.tiles[t] for t in todo | dry | green), held
        if same and not paint and not flat:
            break
    return p


def night(p):
    """The dark side: the Abyss near the terminator, the ice behind it, and tongues of ice and blue desert that break the rings. No
    border follows a line of equal distance from the sun, so none runs like a ruler."""
    dusk, line, share, tongue, first_blue = (noise(*x) for x in (("dusk", 8), ("dark line", 13), ("dark ground", 9), ("tongues", 17), ("blue", 12)))
    ragged = noise("ragged", 9)
    at = lambda *biomes: W.steps(p, [t for t, s in p.tiles.items() if s.biome in biomes])
    blue, ice, rot, cold, sea = at(BLUE), at(ICE), at(ROT), at(ICE, BLUE), at(P.TWILIGHT, P.GREY)
    lived, new = towns(p), {}
    for t, s in p.tiles.items():
        arc, v = p.arc(t), p.geom.vec[t]
        day = s.biome in ("RM_LongShade", WASTES) or (s.biome == "RM_LeaningScrub" and sea[t] > 2)
        if arc <= 80 or s.biome not in (WASTES, ABYSS, ICE, BLUE, ROT) and not day:
            continue
        inside = arc > DARK_LINE + DARK_WANDER * line(v)
        if day and arc <= DUSK + DUSK_WANDER * dusk(v) and not (s.biome == WASTES and arc > 90):
            continue
        if s.biome == ROT:
            if arc < 100 or (-cold[t] + 0.5) + RAGGED * ragged(v) < 0:
                continue
            b = ICE if ice[t] <= blue[t] else BLUE
        elif s.biome in (ICE, BLUE) and (rot[t] - 0.5) + RAGGED * ragged(v) < 0:
            b = ROT
        elif day or (s.biome == ABYSS and not inside):
            b = (ABYSS if (s.biome == ABYSS or share(v) > -0.3) and arc > DUSK + 2.5 + 2.0 * line(v) else ROT) if not inside else ICE
        else:
            deep = (ice[t] if s.biome == BLUE else -blue[t]) + TONGUE * tongue(v)
            b = BLUE if deep > 0 and arc >= 110 + 4 * first_blue(v) else ICE
        if b != s.biome and not (t in lived and s.biome not in (WASTES, ABYSS)):
            new[t] = b
    return p.with_tiles(E.paint(p, new))


def grow(p, seed, size, cost, free):
    """A patch round a seed: always the cheapest tile that touches it."""
    got, heap, seen = [], [(0.0, seed)], {seed}
    while heap and len(got) < size:
        c, t = heapq.heappop(heap)
        got.append(t)
        for n in p.near(t):
            if n not in seen and n in free:
                seen.add(n)
                heapq.heappush(heap, (c + cost(n), n))
    return got


def patches_of(p, biome, total, each, free, cost, apart):
    """More of one biome: its patches of today grow, and new ones begin on the best free ground, far from each other."""
    have = [t for t, s in p.tiles.items() if s.biome == biome]
    left, groups = set(have), []
    while left:
        g, todo = set(), [min(left)]
        while todo:
            t = todo.pop()
            if t in left:
                left.discard(t)
                g.add(t)
                todo += p.near(t)
        groups.append(g)
    new = set()
    for g in groups:
        if len(g) < each:
            ring = sorted({n for t in g for n in p.near(t) if n in free and n not in g}, key=lambda n: (cost(n), n))
            if ring:
                new |= set(grow(p, ring[0], each - len(g), cost, free - new - g))
    held = [min(g) for g in groups if len(g) >= 4]
    far = lambda a, b: float(sum(float(x) * float(y) for x, y in zip(p.geom.vec[a], p.geom.vec[b]))) < math.cos(math.radians(apart))
    for t in sorted(free, key=lambda t: (sum(cost(n) if n in free else 9.0 for n in p.ring(t, 2)), t)):
        if len(new) + len(have) >= total:
            break
        if t not in new and all(far(t, h) for h in held):
            held.append(t)
            new |= set(grow(p, t, min(each, total - len(new) - len(have)), cost, free - new))
    return p.with_tiles(E.biome(p, sorted(new), biome))


def cauldron(p):
    """The night took ground from the Cauldron: its patches grow again."""
    lived = {n for t in towns(p) for n in p.ring(t, 1)}
    free = {t for t, s in p.tiles.items() if 78 <= p.arc(t) <= 96 and s.hills <= 3 and s.biome in (WASTES, ROT) + DRY and t not in lived and not s.rivers and not s.landmark}
    n = noise("cauldron", 6)
    return patches_of(p, "RM_Cauldron", CAULDRON_TILES, 38, free, lambda t: 1.3 + 1.1 * n(p.geom.vec[t]) + abs(p.arc(t) - 88) / 7, 25)


def slime_and_sump(p):
    """More of the two rare ones: flat patches on the edge of night, never a band, and low black basins near it."""
    lived = {n for t in towns(p) for n in p.ring(t, 1)}
    ground_of = (WASTES, ABYSS, ROT, "RM_LongShade", "RM_LeaningScrub", "RM_Cauldron", CANYON)
    free = lambda a, b, h: {t for t, s in p.tiles.items() if a <= p.arc(t) <= b and s.hills <= h and s.biome in ground_of
                            and t not in lived and not s.rivers and not (s.landmark and s.landmark[0] == DOOM_NAME)}
    n1, n2 = noise("slime", 5), noise("sump", 5)
    p = patches_of(p, SLIME, SLIME_TILES, 42, free(82, 101, 2), lambda t: 1.4 + 1.2 * n1(p.geom.vec[t]) + 0.5 * (p.tiles[t].hills - 1) + abs(p.arc(t) - 91) / 12, 22)
    return patches_of(p, SUMP, SUMP_TILES, 17, free(84, 106, 2), lambda t: 1.3 + 0.7 * n2(p.geom.vec[t]) + max(0.0, p.tiles[t].elev) / 250.0, 16)


def bend(p):
    """Along the edge of night no border runs like a ruler: each tile takes the ground that lies a little to its side, and the side turns
    slowly from place to place. Towns, rivers, marked places and the seas stay; the Cauldron, which is narrow, gives away only its edge."""
    move = [(noise("bend %s" % x, BEND_SIZE), noise("small bend %s" % x, SMALL_BEND_SIZE)) for x in "abc"]
    home = towns(p)
    lived = {n for t in home for n in p.ring(t, 1)}
    soft = (WASTES, ABYSS, ICE, BLUE, ROT, SLIME, SUMP, "RM_Cauldron") + DRY
    a, b, c, d = DUSK_BELT
    ids, new, edge = sorted(p.tiles), {}, noise("edge of the Abyss", 5)
    free = {t for t in ids if a < p.arc(t) < d and p.tiles[t].biome in soft and t not in lived | KEEP and not p.tiles[t].rivers and not p.tiles[t].landmark}
    vec = np.array([p.geom.vec[t] for t in ids], dtype=float)
    out = W.steps(p, [t for t in ids if p.tiles[t].biome != "RM_Cauldron"])
    for t in sorted(free):
        arc = p.arc(t)
        whole = min(1.0, (arc - a) / (b - a), (d - arc) / (d - c))
        v = np.array(p.geom.vec[t], dtype=float)
        v = v + 1.6 * whole * np.array([math.radians(BEND) * big(p.geom.vec[t]) + math.radians(SMALL_BEND) * small(p.geom.vec[t]) for big, small in move])
        there = p.tiles[ids[int(np.argmax(vec @ (v / np.linalg.norm(v))))]].biome
        if there == ABYSS and arc < EDGE[0] + EDGE[1] * (1 + edge(p.geom.vec[t])):
            there = ROT
        if there in soft and there != p.tiles[t].biome and out[t] <= 2 and not (there == WASTES and arc > 90):
            new[t] = there
    p = p.with_tiles(E.paint(p, new))
    near = {t for t in ids if p.arc(t) > a and p.tiles[t].biome in soft and t not in home and t not in KEEP and not p.tiles[t].rivers and not p.tiles[t].landmark}
    for _ in range(4):                                        # a thread or a spike of one tile takes the ground beside it, deep in the night too
        new = {}
        for t in sorted(near):
            c = collections.Counter(p.tiles[n].biome for n in p.near(t))
            b = min((b for b in c if b in soft and b != p.tiles[t].biome and not (b == WASTES and p.arc(t) > 90)), key=lambda b: (-c[b], b), default=None)
            if b and c[p.tiles[t].biome] <= 2 and c[b] >= (3 if p.arc(t) < d else 2):
                new[t] = b
        p = p.with_tiles(E.paint(p, new))
    return p


def thin_at_the_top(p, first):
    """A river from the rain is a creek at its spring and grows as it runs; a boiling river is wide from the first."""
    new = {}
    for head in [t for t, s in p.tiles.items() if s.rivers and not p.downstream(t)[0] and s.biome != P.SCALD]:
        t, k = head, 0
        while k < sum(THIN):
            down = p.downstream(t)[1]
            if not down or t != head and len(p.downstream(t)[0]) > 1:
                break
            n, most = down[0], "Creek" if k < THIN[0] else "River"
            if SIZES.index(p.tiles[t].rivers[n]) > SIZES.index(most):
                for a, b in ((t, n), (n, t)):
                    s = new.setdefault(a, p.tiles[a].copy())
                    s.rivers[b] = most
            t, k = n, k + 1
    return p.with_tiles(new)


def pans(p, first):
    """A river that dies in salt dies in a pan of a few tiles, not in one white tile."""
    hard, lived, spread = [r for r in W.load()["rules"] if "hills" not in r["becomes"]], towns(p), noise("pan", 3)
    m, new = W.measures(p), {}
    for t, s in p.tiles.items():
        if s.biome == WASTES and s.rivers and m[t]["patch"] < PAN and not p.downstream(t)[1] and t not in KEEP | KILN:
            for n in sorted(p.near(t), key=lambda n: (p.tiles[n].hills, spread(p.geom.vec[n]), n)):
                q = p.tiles[n]
                if (sum(new.get(x) == WASTES for x in p.near(t)) < PAN - 1 and q.biome in DRY + (CANYON, "RM_Pyrelands") and q.hills <= 3 and not q.rivers
                        and n not in lived and n not in KEEP | KILN and not any(W.breaks(r, m[n], WASTES) for r in hard)):
                    new[n] = WASTES
    return p.with_tiles(E.paint(p, new))


def web(p, first):
    """The Greentide stands at the water and the Webwork behind it: most jungle that does not touch a river is Webwork."""
    wet, mix = W.steps(p, [t for t, s in p.tiles.items() if s.rivers]), noise("webwork", 7)
    return p.with_tiles(E.biome(p, [t for t, s in p.tiles.items() if s.biome == "RM_Greentide" and 2 <= wet[t] <= 3 and t not in KEEP
                                    and mix(p.geom.vec[t]) > WEB_FROM and t not in towns(p)], "RM_Webwork"))


def specks(p, first):
    """A patch of one to three tiles that the repaint left, or a scrap in the dusk: it takes the ground round it. A patch from before
    stays, and so does the ground of a town, but not when it is one lone tile that was no lone tile before."""
    doc, lived = W.load(), {n for t in towns(p) for n in p.ring(t, 1)}
    hard = [r for r in doc["rules"] if "hills" not in r["becomes"] and not r.get("last")]
    size, was = W.patches(first), first.tiles
    may = set(doc["fill_from"] + [SLIME, SUMP]) - W.JUNGLE
    old = {t for t in p.tiles if size[t][0] <= SPECK and was[t].biome == p.tiles[t].biome}
    stay = old | KEEP | KILN
    for _ in range(4):
        m, small = W.measures(p), set()
        for t, s in p.tiles.items():
            least = SCRAP if DUSK_BELT[0] < p.arc(t) < DUSK_BELT[3] else SPECK
            if (s.biome in may and m[t]["patch"] <= least and not s.rivers and t not in stay and (t not in lived or m[t]["patch"] == 1)
                    and any(was[n].biome != p.tiles[n].biome for n in p.ring(t, 1))):
                small.add(t)
        q = fill(p, small, hard, doc["fill_from"] + [SLIME, SUMP], m)
        if all(q.tiles[t] == p.tiles[t] for t in small):
            break
        p = q
    return p


def rain(p, first):
    """Rain falls on the new mountains and on no new ground that has no excuse for it."""
    fall, new = noise("rain", 8), {}
    for t, s in p.tiles.items():
        was = first.tiles[t]
        if s.biome in P.SEAS or (s.biome == was.biome and s.hills == was.hills):
            continue
        mm = s.rain
        if s.biome == W.CONTAGION:
            mm = max(s.rain, 1200.0 + 200.0 * fall(p.geom.vec[t]))
        elif p.arc(t) > 90 or (s.hills < 4 and s.biome not in Q.RAIN_JUNGLES + ("RM_Pyrelands",)):
            mm = 0.0
        if round(mm) != s.rain:
            new[t] = s.copy()
            new[t].rain = float(round(mm))
    return p.with_tiles(new)


def pollution_of(p):
    """{tile: share} for the whole planet."""
    out = {t: 0.0 for t in p.tiles}
    junk = W.steps(p, [o["tile"] for o in p.places if o.get("isSettlement") and "Junker" in (o.get("faction") or "")])
    war = W.steps(p, [t for t, s in p.tiles.items() if s.biome == WARSCAR])
    cat = W.steps(p, [t for t, s in p.tiles.items() if s.biome == CATHEDRAL])
    clean = W.JUNGLE | {W.CONTAGION, W.FORGE}
    for t, s in p.tiles.items():
        if s.biome in P.SEAS:
            continue
        share = 0.0
        if s.landmark and s.landmark[0] == DOOM_NAME:
            share = DOOM
        elif s.biome == WARSCAR:
            share = 0.8
        elif s.biome == CATHEDRAL:
            share = 0.3
        elif s.biome not in clean:
            share = {1: 0.2, 2: 0.1}.get(cat.get(t), 0.0)
            if s.biome == WASTES and min(junk.get(t, W.FAR), war.get(t, W.FAR)) <= NEAR_WASTES[0]:
                share = max(share, NEAR_WASTES[1])
        if junk.get(t, W.FAR) < len(JUNKERS):
            share = max(share, JUNKERS[junk[t]])
        out[t] = share
    run = {}
    for t in sorted((t for t, s in p.tiles.items() if s.rivers), key=lambda t: -p.tiles[t].dist):
        for n in p.downstream(t)[1]:
            if p.tiles[n].biome in P.SEAS:
                continue
            share, k = (out[t], 0) if out[t] > run.get(t, (0.0, 0))[0] else run.get(t, (0.0, 0))
            if share * RIVER_FADE >= 0.03 and k < RIVER_RUN:
                run[n] = max(run.get(n, (0.0, 0)), (round(share * RIVER_FADE, 3), k + 1))
    for t, (share, _) in run.items():
        out[t] = max(out[t], share)
    return out


def pollution(p):
    new = {}
    for t, share in pollution_of(p).items():
        if abs(p.tiles[t].pollution - share) > 0.0005:
            new[t] = p.tiles[t].copy()
            new[t].pollution = share
    return p.with_tiles(new)


SAND = ("Dunes", "VEE_PebbleDunes", "VEE_QuicksandDunes", "VEE_DustBowl", "VEE_SaltPlains", "DryLake", "VEE_CactusFields", "VEE_RedDesert",
        "VEE_RedDesertPlants", "VEE_Cactus_OrganPipe", "VEE_Cactus_Beavertail", "VEE_Cactus_Barrel", "VEE_Cactus_Hedgehog", "RSW_WildTattooinePlants")
BEACH = ("VEE_GravelBeach", "Bay", "Harbor", "CoastalIsland", "Peninsula", "VEE_RelictDelta")
HIGH = ("Mountain", "Cliffs")


def wrong_marks(p, t):
    """The marks and landmarks that this ground cannot have."""
    s = p.tiles[t]
    wet, tall = s.biome in W.JUNGLE or s.biome == W.CONTAGION, s.hills >= 4
    icy = s.biome in (ICE, BLUE, ABYSS)
    out = set()
    if wet or icy:
        out |= {"Oasis"} | set(SAND)
    if tall:
        out |= set(BEACH) | {"VEE_FloodPlains", "DryLake", "VEE_SaltPlains"}
    if s.hills <= 2:
        out |= set(HIGH)
    if s.biome != WASTES:
        out.add(Q.RADIATION)
    if s.rivers and p.shows_river(t):
        out.add("VEE_DryRiver")
    if not any(p.tiles[n].biome in P.SEAS for n in p.near(t)):
        out.add("RM_SeaCoast")
    return out


def marks(p, first):
    """Off comes a mark that the new ground makes false, and an oasis in a jungle; a mark that was as wrong before stays for him."""
    new = {}
    for t, s in p.tiles.items():
        was = first.tiles[t]
        if t in KEEP:
            continue
        bad = wrong_marks(p, t) - wrong_marks(first, t)
        if s.biome in W.JUNGLE or s.biome == W.CONTAGION:
            bad.add("Oasis")                                # he found these in the jungle and wants them off
        c = s.copy()
        c.mutators = [m for m in c.mutators if m not in bad]
        if c.landmark and c.landmark[0] in bad:
            c.landmark = None
        if c != s:
            new[t] = c
    p = p.with_tiles(new)
    lost = [t for t in p.tiles if p.shows_river(t) != bool(set(p.tiles[t].mutators) & set(P.RIVER_MARKS))]
    return p.with_tiles(E.river_mend(p, lost)) if lost else p


HIS = {
    "rim": "there need to be LOTS of mountains around the scald, more than there are now, it's a crater after all",
    "red": "They can survive on any tall mountain that taps into the moisture stream that rises from the scald and blows out through the high altitude winds towards the terminator",
    "river": "All rivers flowing out of that region either form by the rain itself sliding down the outside of the mountains surrounding the Scald or through low gaps between the mountains where the boiling scald itself pours out directly.",
    "flood": "Cracked Lands really should have active flooding, though some more than others. As you say, otherwise they become the desert again.",
    "peak": "Can we make its source a tremendously tall mountain with contagion on top to help explain it?",
    "night": "it must be near the terminator to draw from the falling matter in the storms there to form its darkness",
    "rare": "let's bring its numbers significantly up",
    "dirt": "Some pollution near Junker territories due to their hydrocarbon-based technology. Some light amount in Wastes that are near either source, but not natively. It may flow downriver from polluted areas as well."}
STAGES = (("the river tied in a star", star, ""), ("the rim of the crater", crater, HIS["rim"]), ("the Contagion", contagion, HIS["red"]),
          ("the mountain over Warthorn", mountain, HIS["peak"]),
          ("where the rivers begin", rivers, HIS["river"]), ("the dark side", night, HIS["night"]),
          ("the ground by the rules, first pass", ground, HIS["flood"]), ("the Cauldron grows again", cauldron, ""), ("no straight border along the edge of night", bend, HIS["night"]),
          ("more Slime and Sump", slime_and_sump, HIS["rare"]),
          ("the ground by the rules, second pass", ground, HIS["flood"]), ("the jungle behind the rivers", web, ""), ("creeks at the springs", thin_at_the_top, ""),
          ("salt pans where rivers die", pans, ""), ("lone tiles", specks, ""),
          ("water runs down", downhill, ""), ("rain", rain, ""),
          ("pollution", pollution, HIS["dirt"]), ("marks that the new ground makes false", marks, ""))


def make(p, say=lambda *a: None):
    """-> [(what, his words, planet after)] for each stage."""
    first, out = p, []
    for what, stage, words in STAGES:
        q = stage(p, first) if stage in (web, thin_at_the_top, pans, specks, rain, marks) else stage(p)
        say("%-42s %5d tiles" % (what, sum(q.tiles[t] != p.tiles[t] for t in p.tiles)))
        out.append((what, words, q))
        p = q
    return out


def write(p, stages, path, head):
    """The list of the stages; `head` names the save and the list that must be on it before."""
    if os.path.exists(path):
        os.remove(path)
    rec = R.Record(path)
    rec.begin(**head)
    for what, words, q in stages:
        change = {t: (p.tiles[t], q.tiles[t]) for t in p.tiles if p.tiles[t] != q.tiles[t]}
        named = [(None, q.regions[i]) for i in q.regions if i not in p.regions]
        if change:
            rec.add("repaint: " + what, words, head["at"], change, regions=named)
        p = q
    return rec


def after(p, path):
    """The planet that a list gives, by the same way that a replay takes."""
    tiles, _, regions = R.Record(path).fold()
    wrong = R.wrong_ground(p, tiles)
    if wrong:
        raise E.Refused("%d tiles are not as the list found them (first: %d)" % (len(wrong), wrong[0][0]))
    q = p.with_tiles({t: s for t, (_, s) in tiles.items()})
    for was, row in regions:
        if row is None:
            q.regions.pop(was["uniqueID"], None)
        else:
            q.regions[row["uniqueID"]] = row
    return q


def uphill(p):
    """How many steps of the rivers climb."""
    return sum(p.tiles[n].elev > s.elev for t, s in p.tiles.items() if s.biome not in P.SEAS for n in p.downstream(t)[1])


def report(p, q):
    """What a person must know of a repaint: the rules and rulings that still break, and how the ground changed."""
    rules = W.load()["rules"]
    a, b = W.broken(p, rules), W.broken(q, rules)
    lines = ["%-52s %5d -> %5d %s" % (k, len(a[k]), len(b[k]), b[k][:6] if b[k] else "") for k in b if a[k] or b[k]]
    x, y = Q.check(p), Q.check(q)
    lines += ["ruling %-45s %5d -> %5d %s" % (k, len(x.get(k, ())), len(y.get(k, ())), [t for t, _ in y.get(k, ())][:6]) for k in sorted(set(x) | set(y))]
    c, d = (collections.Counter(s.biome for s in w.tiles.values()) for w in (p, q))
    lines += ["%-20s %5d -> %5d" % (k, c[k], d[k]) for k in sorted(set(c) | set(d), key=lambda k: -d[k])]
    lines.append("river steps that climb: %d" % uphill(q))
    lines.append("tiles that change: %d" % sum(p.tiles[t] != q.tiles[t] for t in p.tiles))
    return lines, b, y


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("act", choices=("make", "check", "draw"))
    a.add_argument("dump", help="the dump folder of the planet that the list starts from")
    a.add_argument("list", help="the list of edits (make writes it)")
    a.add_argument("folder", nargs="?", help="draw: where the pictures go")
    o = a.parse_args(argv)
    if o.act == "draw" and not o.folder:
        a.error("draw needs the folder for the pictures")
    p = P.read_dump(o.dump)
    if o.act == "make":
        before = R.Record(os.path.join(W.REPO, "world", "map_table", "dec29b.jsonl"))
        write(p, make(p, print), o.list, dict(sitting=os.path.splitext(os.path.basename(o.list))[0], base=before.head["base"], base_sha256=before.head["base_sha256"],
                                              after="dec29b", tiles=len(p.tiles),
                                              at=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
    q = after(p, o.list)
    if o.act == "draw":
        import flatmap
        os.makedirs(o.folder, exist_ok=True)
        for name, w in (("now", p), ("after", q)):
            flatmap.discs(w, os.path.join(o.folder, name + ".png"))
        return 0
    lines, rules, _ = report(p, q)
    print("\n".join(lines))
    return 1 if any(rules.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
