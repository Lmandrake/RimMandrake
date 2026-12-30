"""build.py - apply the plan of ideas.py to the planet dump of 2026-12-30 and write the tables, the tile lists and the maps.

    python3 design/specs/2026-12-30-marks-and-landforms/build.py [--maps <folder>]

Reads:  planet_walk_2026-12-30/ (the dump of the loaded planet, taken at the walk), ideas.py, the repo's planet reader.
Writes: table.csv, called_out_tiles.csv, landform_tiles.csv, counts.json, and with --maps the drawn maps into <folder>.
Changes no planet and no save. Every choice is a function of the tile number: the same input gives the same output.
"""
import collections
import csv
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "maptable"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
sys.path.insert(0, HERE)
import planet as P          # noqa: E402
import ideas as I           # noqa: E402

TILE_DEG = 1.4752           # the mean arc between two neighbour tiles of this planet (worldgeom.mean_tile_arc)
SPACING_ANY = 3.0           # two called-out marks stand at least this many tiles apart
NEAR = 12.0                 # "near": a short hop of the ship, in tiles
MOUNTAIN, IMPASSABLE = 4, 5
POOL = 10                   # a body of water of fewer tiles than this is a pool, not a sea


def h(t):
    """The order of tiles when nothing else decides: a fixed scramble of the tile number (the Scald pass used the same)."""
    return (t * 2654435761) % 4294967296


class World(object):
    def __init__(self, folder):
        self.p = p = P.read_dump(folder)
        self.T = T = p.tiles
        self.ids = sorted(T)
        self.sea = {t for t in T if T[t].biome in P.SEAS}
        self.land = [t for t in self.ids if t not in self.sea]
        self.vec = np.array([p.geom.vec[t] for t in range(len(T))], dtype=float)
        self.towns = {o["tile"] for o in p.places if o.get("isSettlement")}
        self.sea_nb = {t: [n for n in p.near(t) if n in self.sea] for t in self.land}
        self.coastal = [t for t in self.land if self.sea_nb[t]]
        self.sea_size = {}                                     # {sea tile: how many tiles its body of water has}
        for t in sorted(self.sea):
            if t not in self.sea_size:
                body, todo = {t}, [t]
                while todo:
                    for n in p.near(todo.pop()):
                        if n in self.sea and n not in body:
                            body.add(n)
                            todo.append(n)
                for b in body:
                    self.sea_size[b] = len(body)
        self.water_dist = self.hops({t for t in self.ids if t in self.sea or p.shows_river(t)})
        self.shore_dist = self.hops(set(self.land))            # for a sea tile: tiles to the nearest land
        self.town_dist = self.hops(set(self.towns))            # steps to the nearest town

    def hops(self, sources):
        """{tile: steps to the nearest source tile}."""
        dist, edge = {t: 0 for t in sources}, list(sources)
        while edge:
            nxt = []
            for t in edge:
                for n in self.p.near(t):
                    if n not in dist:
                        dist[n] = dist[t] + 1
                        nxt.append(n)
            edge = nxt
        return dist

    def runs(self, t, test):
        """How many unbroken runs of neighbours pass the test, going round the tile."""
        ring = [bool(test(n)) for n in self.p.near(t)]
        if all(ring):
            return 1
        return sum(1 for k in range(len(ring)) if ring[k] and not ring[k - 1])

    def tiles_apart(self, a, others):
        """Tiles between tile a and each tile of the list (great circle)."""
        if not len(others):
            return np.array([])
        d = np.clip(self.vec[np.array(others)] @ self.vec[a], -1.0, 1.0)
        return np.degrees(np.arccos(d)) / TILE_DEG


# ---------------------------------------------------------------------------------------------- PHYSICS: shapes from the neighbours
def coast_shape(w, t):
    """The shape of the coast at a land tile, from its real neighbours. None for a tile that touches no sea."""
    sea = w.sea_nb[t]
    if not sea:
        return None
    if len(sea) == len(w.p.near(t)):
        return "island"                                   # sea all round
    if w.runs(t, lambda n: n in w.sea) >= 2:
        return "broken coast"                             # sea on two separate sides: a neck of land between two waters
    if len(sea) >= 4:
        return "peninsula"                                # sea on four or five sides in one run: land on one narrow side
    if max(w.sea_size[s] for s in sea) < POOL:
        return "pool shore"                               # the water is a small pool beside the sea, not the sea
    if len(sea) <= 2 and any(w.sea_size[s] >= POOL and 1 <= sum(1 for m in w.p.near(s) if m in w.sea) <= 2 for s in sea):
        return "bay"                                      # it stands at the end of an inlet: it touches a sea tile that has only one or two sea neighbours
    return "straight coast"


def relief_shape(w, t):
    """The shape of the high ground at a land tile, from the height of its neighbours. None for ground that is no mountain."""
    s = w.T[t]
    near = w.p.near(t)
    if s.hills == 1 and t not in w.sea and not w.sea_nb.get(t) and all(n not in w.sea for n in near):
        if s.elev - max(w.T[n].elev for n in near) >= 150 and all(w.T[n].hills <= 2 for n in near):
            return "plateau"                              # flat ground that stands 150 m over every neighbour
        return None
    if s.hills != MOUNTAIN:
        return None
    low = [n for n in near if n in w.sea or w.T[n].hills < MOUNTAIN]
    if not low:
        higher = sum(1 for n in near if w.T[n].elev > s.elev)
        return "basin" if higher == len(near) else "hollow" if higher >= 4 else "mountain"   # a low place inside a range
    if w.sea_nb.get(t):
        return "mountain"                                 # a mountain on the coast: the coast shape speaks for it
    gaps = w.runs(t, lambda n: n in w.sea or w.T[n].hills < MOUNTAIN)
    if gaps >= 2 or w.p.shows_river(t):
        return "valley"                                   # low ground on two sides, or a river: a way through the range
    if len(low) <= 2 and s.elev - min(w.T[n].elev for n in low if n not in w.sea) >= 200:
        return "cliffs"                                   # low ground on one side only, one or two tiles wide and 200 m below: rock on three sides
    return "mountain"


RELIEF_DEF = {"cliffs": "Cliffs", "valley": "Valley", "hollow": "Hollow", "basin": "Basin", "plateau": "Plateau"}
COAST_DEF = {"bay": "Bay", "peninsula": "Peninsula", "island": "CoastalIsland", "broken coast": "Archipelago"}


def river_mark(w, t):
    """The river mark of a tile from its river links: River, Headwater, RiverDelta or RiverConfluence. None with no river."""
    if not w.p.shows_river(t):
        return None
    s = w.T[t]
    up, down = w.p.downstream(t)
    if len(s.rivers) >= 3:
        return "RiverConfluence"
    if w.sea_nb.get(t) and not [n for n in down if n not in w.sea]:
        return "RiverDelta"                               # it touches a sea and the water goes on to no land tile
    if len(s.rivers) == 1 and not up:
        return "Headwater"
    return "River"


# ---------------------------------------------------------------------------------------------- CALLED OUT: gates and counts
def gate(w, t, biomes=None, hills=(1, 3), heat=None, dry_from_water=0, coast=None, from_town=0):
    s = w.T[t]
    if t in w.sea or t in w.towns:
        return False
    if biomes is not None and s.biome not in biomes:
        return False
    if not hills[0] <= s.hills <= hills[1]:
        return False
    if heat is not None and not heat[0] <= s.heat <= heat[1]:
        return False
    if dry_from_water and w.water_dist.get(t, 99) < dry_from_water:
        return False
    if coast is not None and bool(w.sea_nb[t]) != coast:
        return False
    if from_town and w.town_dist.get(t, 99) < from_town:
        return False
    return True


NOT_CITY = [b for b in I.ALL_LAND if b not in (I.RC, I.WAR)]
# rule key -> (how many, [(mutators set on the tile, landmark def or None, gate)])
# the last mutator of a list is the kind of the mark itself: only a tile that carries it "holds it today" (place_called)
CALLED = {
    "old_quarry": (8, [(["Cavern", "MineralRich", "AncientQuarry"], "AncientQuarry", dict(biomes=I.DRY + [I.CON], hills=(4, 4), coast=False))]),
    "great_cavern": (30, [(["Cavern"], "Cavern", dict(biomes=NOT_CITY, hills=(4, 4), coast=False))]),
    "oasis": (30, [(["Oasis"], "Oasis", dict(biomes=I.DRY, hills=(1, 3), heat=(20, 60), dry_from_water=4))]),
    "old_harbor": (6, [(["Bay", "Harbor"], "Harbor", dict(hills=(1, 3), coast=True))]),
    "rich_lode": (24, [(["MineralRich", "VEE_DeepOreRich"], None, dict(hills=(3, 4)))]),
    "fuel_works": (12, [(["AncientChemfuelRefinery"], "AncientChemfuelRefinery", dict(hills=(1, 2)))]),
    "old_garrison": (16, [(["AncientGarrison"], "AncientGarrison", dict(hills=(1, 3)))]),
    "uplink": (12, [(["AncientUplink"], None, dict(hills=(1, 3)))]),
    "old_vault": (24, [(["AncientWarehouse"], "AncientWarehouse", dict(hills=(1, 2))), (["Stockpile"], "AncientWarehouse", dict(hills=(3, 3)))]),
    "junk_field": (24, [(["Junkyard"], None, dict(biomes=NOT_CITY, hills=(1, 2), from_town=4))]),
    # an ancient vent is a machine of a ruin (design/truestore/geysers_and_vents.md): the tile gets the ruin too; the vent stays last
    "old_vent": (24, [(["AncientRuins", "AncientSmokeVent"], "AncientSmokeVent", dict(biomes=I.DRY, hills=(1, 2))),
                      (["AncientRuins", "RM_AncientFreezingVent"], "AncientHeatVent", dict(biomes=I.DRY, hills=(1, 2), heat=(35, 99))),
                      (["AncientRuins_Frozen", "AncientHeatVent"], "AncientHeatVent", dict(biomes=[I.ROT, I.AB, I.SUMP], hills=(1, 2), heat=(-99, -10))),
                      (["AncientRuins", "AncientToxVent"], "AncientToxVent", dict(biomes=[I.W, I.WAR, I.CAU], hills=(1, 2))),
                      (["AncientRuins", "RM_AncientBloodRainVent"], "AncientToxVent", dict(biomes=[I.CAU, I.AB], hills=(1, 2))),
                      (["AncientRuins", "RM_AncientGrayPallVent"], "AncientSmokeVent", dict(biomes=[I.LS, I.CAU, I.ROT], hills=(1, 2)))]),
    "ruins": (40, [(["AncientRuins"], "Ruins", dict(hills=(1, 3), heat=(-5, 99))), (["AncientRuins_Frozen"], "FrozenRuins", dict(hills=(1, 3), heat=(-99, -5)))]),
}
ORDER = ["old_quarry", "great_cavern", "oasis", "old_harbor", "rich_lode", "fuel_works", "old_garrison", "uplink", "old_vault", "junk_field", "old_vent", "ruins"]
RULE_TEXT = {
    "keep_today": "Hand-placed: it stays on the tiles that hold it today.",
    "old_quarry": "8 marks. A mountain tile (hills = mountains) of a dry biome or of the Contagion, that touches no sea and holds no town.",
    "great_cavern": "30 marks. A mountain tile of any land biome but the Rust Cathedral and the Warscar, that touches no sea and holds no town.",
    "oasis": "30 marks. A tile of a dry biome (Stillsand, Long Shade, Leaning Scrub, Wastes, Cracked Lands, Pyrelands), flat to high hills, 20 to 60 degrees, at least 4 tiles from every river and sea.",
    "old_harbor": "6 marks. A coast tile whose coast shape is a bay (see sea_coast), flat to high hills, on the Twilight Sea or the Grey Sea.",
    "rich_lode": "24 marks. A tile of high hills or mountains, any land biome.",
    "fuel_works": "12 marks. A tile of flat ground or low hills, any land biome.",
    "old_garrison": "16 marks. A tile of flat ground to high hills, any land biome.",
    "uplink": "12 marks. A tile of flat ground to high hills, any land biome.",
    "old_vault": "24 marks. Flat ground or low hills: a warehouse. High hills: a buried stockpile.",
    "junk_field": "24 marks. Flat ground or low hills, any land biome but the Rust Cathedral and the Warscar, at least 4 tiles from every town.",
    "old_vent": "24 marks, 4 of each breath, each on a tile that also gets an ancient ruin. Smoke: a dry biome. Freezing: a dry biome at 35 degrees or more. Heat: the Rot, the Abyss or the Sump at -10 degrees or less. Toxic: the Wastes, the Warscar, the Cauldron. Red rain: the Cauldron, the Abyss. Grey pall: the Long Shade, the Cauldron, the Rot. All on flat ground or low hills.",
    "ruins": "40 marks. Flat ground to high hills, any land biome; at -5 degrees or less the frozen kind.",
    "sun": "No mark. Solar power is a function of the sun's height over the tile (90 degrees minus the arc from the point under the sun). Counted here: tiles with the arc under 60 (more) and over 90 (less).",
    "river": "A tile with a river link that shows gets one mark: three links or more, a confluence; it touches a sea and the water goes on to no land tile, a delta; one link and nothing above it, a headwater; else a river.",
    "sea_coast": "Every land tile that touches a sea tile gets the sea coast, with one shape from its neighbours: sea all round, island; sea on two separate sides, broken coast; sea on four or five sides in one run, peninsula; the water is a pool of fewer than 10 tiles, pool shore; sea on one or two sides and it touches a sea tile that has only one or two sea neighbours (the end of an inlet), bay; else straight coast.",
    "relief": "Every mountain tile gets Mountain, with one shape from its neighbours: every neighbour a mountain and at least four of them higher, hollow (all of them higher, basin); ground that is no mountain on two separate sides, or a river, valley; ground that is no mountain on one side only, one or two tiles wide and 200 m or more below, cliffs; else plain mountain. A mountain on a coast keeps the coast shape. Flat ground 150 m over every neighbour: plateau.",
    "fish": "A sea tile one or two tiles from land has more fish, five or more tiles from land fewer; a river tile of the Greentide, the Miasma, the Webwork or the Fever Wood has more.",
    "pollution": "No mark. The tile's pollution number follows his ruling of 2026-12-29; the Map Table holds that rule (world/map_table/rules_2026-12-29.json).",
    "weather": "No mark. The biome's weather and the planet's wind and rain rules carry it.",
    "bad_river": "A river tile in or below the Rust Cathedral or the Warscar, down to the river's end.",
}


def place_called(w):
    """[(rule key, tile, mutators, landmark def, kept name or '')] by the rules; the same every run."""
    T = w.T
    placed = []                                            # tiles of all called-out marks so far
    out = []
    idea_of = {i["rule"]: i for i in I.IDEAS if i["cls"] == "CALLED OUT"}
    carriers = lambda muts: {t for t in w.ids if any(m in T[t].mutators for m in muts)}
    for i in I.IDEAS:                                      # the hand-placed ones first: they do not move
        if i["cls"] == "CALLED OUT" and i["rule"] == "keep_today":
            for t in sorted(carriers(i["mutators"])):
                lm = T[t].landmark
                out.append((i["key"], t, [m for m in T[t].mutators if m in i["mutators"]], lm[0] if lm and lm[0] in i["landmarks"] else None, lm[1] if lm else ""))
                placed.append(t)
    for key in ORDER:
        n, variants = CALLED[key]
        idea = idea_of[key]
        per = [n // len(variants) + (1 if k < n % len(variants) else 0) for k in range(len(variants))]
        if key == "old_vault":
            per = [18, 6]
        if key == "ruins":
            per = [28, 12]
        for (muts, lmdef, g), want in zip(variants, per):
            cand = [t for t in w.land if gate(w, t, **g)]
            if key == "old_harbor":
                cand = [t for t in cand if coast_shape(w, t) == "bay" and any(T[s].biome in (P.TWILIGHT, P.GREY) for s in w.sea_nb[t])]
            today = carriers(muts[-1:] if key != "old_harbor" else []) | {t for t in w.ids if T[t].landmark and T[t].landmark[0] in idea["landmarks"]}
            cand = sorted(cand, key=h)
            if not cand:
                continue
            arr = np.array(cand)
            ok = np.ones(len(cand), dtype=bool)
            for q in placed:
                ok &= w.tiles_apart(q, arr) >= SPACING_ANY
            mind = np.full(len(cand), 1e9)
            is_today = np.array([t in today for t in cand])
            got = 0
            while got < want and ok.any():
                score = np.where(ok, mind, -1.0)
                best = score.max()
                near_best = ok & (score >= 0.7 * best)
                pool = np.flatnonzero(near_best & is_today)
                k = int(pool[0]) if len(pool) else int(np.flatnonzero(ok & (score == best))[0])
                t = cand[k]
                lm = T[t].landmark
                out.append((key, t, muts, lmdef, lm[1] if lm and t in today else ""))
                placed.append(t)
                d = w.tiles_apart(t, arr)
                mind = np.minimum(mind, d)
                ok &= d >= SPACING_ANY
                got += 1
    return out


def check_called(w, called):
    """Stop when a placement promise of PLAN.md does not hold. Returns nothing."""
    tiles = [t for _, t, _, _, _ in called]
    faults = []
    for key, t, muts, _, _ in called:
        if key not in CALLED:
            continue                                       # hand-placed: it keeps its tile, whatever stands near
        others = [o for o in tiles if o != t]
        if float(w.tiles_apart(t, others).min()) < SPACING_ANY:
            faults.append("%s on tile %d stands closer than %g tiles to another mark" % (key, t, SPACING_ANY))
        if t in w.sea or t in w.towns:
            faults.append("%s on tile %d stands on a sea tile or a town" % (key, t))
        if key == "junk_field" and w.town_dist.get(t, 99) < 4:
            faults.append("junk field on tile %d stands closer than 4 tiles to a town" % t)
        if key == "old_vent" and not any(m.startswith("AncientRuins") for m in muts):
            faults.append("old vent on tile %d has no ruin" % t)
    if faults:
        raise SystemExit("the placement breaks its own rules:\n  " + "\n  ".join(faults))


def fits_today(w, kind, is_landmark, idea, shapes):
    """How many of today's tiles of this kind fit the plan's rule or home."""
    T = w.T
    has = [t for t in w.ids if (T[t].landmark and T[t].landmark[0] == kind) if is_landmark] if is_landmark else [t for t in w.ids if kind in T[t].mutators]
    cls, rule = idea["cls"], idea["rule"]
    if cls == "DROP":
        return 0
    if cls == "FOLD":
        return sum(1 for t in has if T[t].biome in idea["homes"])
    if rule == "keep_today":
        return len(has)
    if rule in CALLED:
        gates = [g for _, _, g in CALLED[rule][1]]
        if rule == "old_harbor":
            return sum(1 for t in has if t in w.sea_nb and shapes["coast"].get(t) == "bay")
        return sum(1 for t in has if any(gate(w, t, **g) for g in gates))
    if rule == "sea_coast":
        want = {"RM_SeaCoast": None, "Bay": "bay", "Peninsula": "peninsula", "CoastalIsland": "island", "VEE_LoneIsland": "island", "Archipelago": "broken coast"}[kind]
        return sum(1 for t in has if t in shapes["coast"] and (want is None or shapes["coast"][t] == want))
    if rule == "relief":
        if kind == "Mountain":
            return sum(1 for t in has if T[t].hills >= MOUNTAIN)
        want = {v: k for k, v in RELIEF_DEF.items()}.get(kind, "hollow" if kind == "RUT_LightlessSink" else None)
        return sum(1 for t in has if shapes["relief"].get(t) == want)
    if rule == "river":
        return sum(1 for t in has if shapes["river"].get(t) == kind)
    if rule == "sun":
        return sum(1 for t in has if (w.p.arc(t) < 60 if kind == "VEE_MoreSolarPower" else w.p.arc(t) > 90))
    if rule == "fish":
        return sum(1 for t in has if shapes["fish"].get(t) == kind)
    if rule == "bad_river":
        return sum(1 for t in has if t in shapes["bad_river"])
    return 0


def main():
    w = World(os.path.join(HERE, "planet_walk_2026-12-30"))
    T = w.T
    mu = collections.Counter(m for t in T.values() for m in t.mutators)
    lm = collections.Counter(t.landmark[0] for t in T.values() if t.landmark)
    seen_m, seen_l = collections.Counter(), collections.Counter()
    for i in I.IDEAS:
        seen_m.update(i["mutators"])
        seen_l.update(i["landmarks"])
    faults = [k for k in mu if seen_m[k] != 1] + [k for k in lm if seen_l[k] != 1] + [k for k, c in list(seen_m.items()) + list(seen_l.items()) if c > 1]
    if faults:
        raise SystemExit("ideas.py must name each kind of the planet once; wrong: %s" % sorted(set(faults)))

    shapes = {"coast": {t: coast_shape(w, t) for t in w.coastal},
              "relief": {t: r for t in w.land for r in [relief_shape(w, t)] if r},
              "river": {t: r for t in w.ids for r in [river_mark(w, t)] if r}}
    fish = {}
    for t in w.sea:
        d = w.shore_dist[t]
        if d <= 2:
            fish[t] = "Fish_Increased"
        elif d >= 5:
            fish[t] = "Fish_Decreased"
    for t in w.ids:
        if w.p.shows_river(t) and T[t].biome in I.GREEN:
            fish[t] = "Fish_Increased"
    shapes["fish"] = fish
    bad, todo = set(), [t for t in w.ids if w.p.shows_river(t) and T[t].biome in (I.RC, I.WAR)]
    while todo:
        t = todo.pop()
        if t in bad or t in w.sea:
            continue
        bad.add(t)
        todo.extend(w.p.downstream(t)[1])
    shapes["bad_river"] = bad

    called = place_called(w)
    check_called(w, called)
    after_m, after_l = collections.Counter(), collections.Counter()
    for key, t, muts, lmdef, name in called:
        after_m.update(m for m in muts if m not in ("Harbor", "Bay"))
        if lmdef:
            after_l[lmdef] += 1
    for t, s in shapes["coast"].items():
        after_m["RM_SeaCoast"] += 1
        if s in COAST_DEF:
            after_m[COAST_DEF[s]] += 1
    for t, s in shapes["relief"].items():
        if T[t].hills >= MOUNTAIN:
            after_m["Mountain"] += 1
        if s in RELIEF_DEF:
            after_m[RELIEF_DEF[s]] += 1
    after_m["Mountain"] = sum(1 for t in w.land if T[t].hills >= MOUNTAIN)
    for t, s in shapes["river"].items():
        after_m[s] += 1
    after_m.update(fish.values())
    after_m["VEE_ContaminatedRiver"] = len(bad)
    after_m["VEE_MoreSolarPower"] = sum(1 for t in w.ids if w.p.arc(t) < 60)
    after_m["VEE_LessSolarPower"] = sum(1 for t in w.ids if w.p.arc(t) > 90)
    # a quarry's cavern and ore are counted on the quarry, not as marks of their own ideas: keep each kind's count to its own idea
    own = {m: i["key"] for i in I.IDEAS for m in i["mutators"]}

    rows = []
    for i in I.IDEAS:
        for typ, kinds, now, after in (("mutator", i["mutators"], mu, after_m), ("landmark", i["landmarks"], lm, after_l)):
            for k in kinds:
                biomes = collections.Counter(T[t].biome for t in w.ids if ((T[t].landmark and T[t].landmark[0] == k) if typ == "landmark" else k in T[t].mutators))
                a = after[k] if i["cls"] in ("CALLED OUT", "PHYSICS") and i["rule"] not in ("pollution", "weather") else 0
                rows.append(dict(kind=k, type=typ, **{"class": i["cls"]}, idea=i["title"], rule=RULE_TEXT.get(i["rule"], "") if i["rule"] else (
                                 "The generator of each home biome makes it on some maps (see the biome pages)." if i["cls"] == "FOLD" else "Removed."),
                                 biomes="; ".join(I.NAMES[b] for b in i.get("homes", [])) if i["cls"] == "FOLD" and len(i.get("homes", [])) < 12 else (
                                     "every land biome" if i["cls"] == "FOLD" else "; ".join("%s %d" % (I.NAMES.get(b, b), c) for b, c in biomes.most_common(4))),
                                 count_now=now[k], fits_now=fits_today(w, k, typ == "landmark", i, shapes), count_after=a, why=i["why"]))
    with open(os.path.join(HERE, "table.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=["kind", "type", "class", "idea", "rule", "biomes", "count_now", "fits_now", "count_after", "why"])
        wr.writeheader()
        wr.writerows(rows)

    with open(os.path.join(HERE, "called_out_tiles.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["idea", "tile", "biome", "hills", "arc_from_sun", "mutators", "landmark", "name_kept", "holds_it_today"])
        idea_by = {i["key"]: i for i in I.IDEAS}
        idea_by.update({i["rule"]: i for i in I.IDEAS if i["cls"] == "CALLED OUT" and i["rule"] != "keep_today"})
        for key, t, muts, lmdef, name in called:
            holds = all(m in T[t].mutators for m in muts if m != "Harbor")
            wr.writerow([idea_by[key]["title"], t, T[t].biome, P.HILLS[T[t].hills], "%.1f" % w.p.arc(t), ";".join(muts), lmdef or "", name, "yes" if holds else "no"])
    with open(os.path.join(HERE, "landform_tiles.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["tile", "biome", "rule", "shape", "marks_today"])
        fam = set(COAST_DEF.values()) | set(RELIEF_DEF.values()) | {"RM_SeaCoast", "VEE_LoneIsland", "Mountain"} | set(P.RIVER_MARKS)
        for name in ("coast", "relief", "river"):
            for t in sorted(shapes[name]):
                wr.writerow([t, T[t].biome, name, shapes[name][t], ";".join(m for m in T[t].mutators if m in fam)])

    # how near a choice is: the called-out marks within a short hop of every land tile
    marks = np.array([t for _, t, _, _, _ in called])
    kinds = np.array([k for k, _, _, _, _ in called])
    land = np.array(w.land)
    close = (np.degrees(np.arccos(np.clip(w.vec[land] @ w.vec[marks].T, -1, 1))) / TILE_DEG) <= NEAR
    n_near = close.sum(axis=1)
    k_near = np.array([len(set(kinds[row])) for row in close])
    today_lm = np.array([t for t in w.ids if T[t].landmark])
    close0 = (np.degrees(np.arccos(np.clip(w.vec[land] @ w.vec[today_lm].T, -1, 1))) / TILE_DEG) <= NEAR
    by_class = collections.Counter()
    for r in rows:
        by_class[(r["type"], r["class"])] += 1
    per_biome = {}
    for b in sorted(set(s.biome for s in T.values())):
        tiles = [t for t in w.ids if T[t].biome == b]
        per_biome[b] = dict(tiles=len(tiles),
                            kinds={k: c for k, c in collections.Counter(m for t in tiles for m in T[t].mutators).items()},
                            landmarks={k: c for k, c in collections.Counter(T[t].landmark[0] for t in tiles if T[t].landmark).items()},
                            called=dict(collections.Counter(idea_by[k]["title"] for k, t, _, _, _ in called if T[t].biome == b)),
                            called_kinds=dict(collections.Counter(m for m, _ in {(m, t) for _, t, muts, _, _ in called if T[t].biome == b for m in muts})),
                            # a tile that carries two kinds of one folded idea counts once
                            fold_tiles={i["key"]: sum(1 for t in tiles if set(i["mutators"]) & set(T[t].mutators)) for i in I.IDEAS if i["cls"] == "FOLD"},
                            coast=dict(collections.Counter(shapes["coast"][t] for t in tiles if t in shapes["coast"])),
                            relief=dict(collections.Counter(shapes["relief"][t] for t in tiles if t in shapes["relief"])),
                            river=dict(collections.Counter(shapes["river"][t] for t in tiles if t in shapes["river"])))
    counts = dict(
        tiles=len(T), land=len(w.land), sea=len(w.sea), with_mutator=sum(1 for s in T.values() if s.mutators), mutator_kinds=len(mu),
        with_landmark=sum(lm.values()), landmark_kinds=len(lm), mutator_marks_now=sum(mu.values()),
        rows_by_class={"%s %s" % k: v for k, v in sorted(by_class.items())},
        marks_now_by_class={c: sum(r["count_now"] for r in rows if r["class"] == c and r["type"] == "mutator") for c in ("FOLD", "CALLED OUT", "PHYSICS", "DROP")},
        landmarks_now_by_class={c: sum(r["count_now"] for r in rows if r["class"] == c and r["type"] == "landmark") for c in ("FOLD", "CALLED OUT", "PHYSICS", "DROP")},
        called_out_after=len(called), called_by_idea=dict(collections.Counter(idea_by[k]["title"] for k, _, _, _, _ in called)),
        called_kept_on_todays_tile=sum(1 for k, t, muts, _, _ in called if all(m in T[t].mutators for m in muts if m != "Harbor")),
        near_tiles=NEAR,
        after_marks_near=dict(least=int(n_near.min()), median=float(np.median(n_near)), share_with_2_kinds=float((k_near >= 2).mean()), share_with_none=float((n_near == 0).mean())),
        today_landmarks_near=dict(least=int(close0.sum(axis=1).min()), median=float(np.median(close0.sum(axis=1)))),
        coast=dict(land_tiles_touching_a_sea=len(w.coastal), shapes=dict(collections.Counter(shapes["coast"].values())),
                   sea_coast_today=mu["RM_SeaCoast"]),
        relief=dict(mountain_tiles=sum(1 for t in w.land if T[t].hills >= MOUNTAIN), shapes=dict(collections.Counter(shapes["relief"].values()))),
        river=dict(collections.Counter(shapes["river"].values())),
        landmark_without_its_mutator={k: dict(marks=lm[k], hold_it=fits) for k, fits in (
            (k, sum(1 for t in w.ids if T[t].landmark and T[t].landmark[0] == k and k2 in T[t].mutators)) for k, k2 in (
                ("Cavern", "Cavern"), ("Valley", "Valley"), ("Cliffs", "Cliffs"), ("Chasm", "Chasm"), ("VEE_DryRiver", "VEE_DryRiver"),
                ("VEE_JaggedRocks", "VEE_JaggedRocks"), ("Harbor", "Harbor"), ("Crevasse", "Crevasse"), ("IceDunes", "IceDunes"),
                ("VEE_GravelBeach", "VEE_GravelBeach"), ("VEE_StagnantRivulet", "VEE_StagnantRivulet")))},
        per_biome=per_biome)
    with open(os.path.join(HERE, "counts.json"), "w", encoding="utf-8") as fh:
        json.dump(counts, fh, indent=1, sort_keys=True)
    print(json.dumps({k: v for k, v in counts.items() if k != "per_biome"}, indent=1))

    if "--maps" in sys.argv:
        import maps
        maps.draw(w, shapes, called, sys.argv[sys.argv.index("--maps") + 1])


if __name__ == "__main__":
    main()
