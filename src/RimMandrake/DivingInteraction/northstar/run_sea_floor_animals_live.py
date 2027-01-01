"""Do the four sea floors teem with the animals of their seas, and does the cast live through a day? Real floor maps, counted.

    python3 src/RimMandrake/DivingInteraction/northstar/run_sea_floor_animals_live.py [--seas RM_TheScald,...] [--maps 10]
            [--first-seed 0] [--first-tile 0] [--size 250] [--ticks 0] [--keep-last] [--out <jsonl>]

Run it in the environment of a claimed game (`game_instance.py env <Game>`), with RimMandrake: Baroque Biomes loaded.
It starts a debug game when no map is open. A floor is made as the ship finds it: the surface tile is painted as the sea, the
seabed layer derives the floor tile from it, and the site on that tile picks the sea's own generator. A Camp map on a land tile
with the floor's biome is NOT a sea floor (the census of 2026-12-29 read those: dry sand, no generator of ours).

Counted as the alignment census counts: pawns with no faction that are alive, by kind. --ticks N lets each map run N ticks and
counts again (60000 is a day); the floors of all --seas are open together then, and the clock runs once. Each map is dropped after its reading; --keep-last leaves the last one of each sea.

Exit 0: every map of every sea starts with at least half of the animal weight that its biome asks for, of kinds of its own sea
only, and with --ticks at least nine tenths of them live. Exit 1: a FAULT line says which map did not. Exit 2: could not look.
"""
import argparse
import collections
import json
import os
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import run_sea_floor_plants_live as floors  # noqa: E402  (the one way to make a floor map)

RACES = os.path.join(floors.SRC, "TerminalBiomes", "Defs", "ThingDefs_Races")
FLOORS = os.path.join(os.path.dirname(HERE), "Defs", "PlanetLayerDefs", "RM_SeabedFloorBiomes.xml")


def sea_cast(sea):
    """(animalDensity, {kind: commonality}) of the sea's own def in this repo."""
    for b in ET.parse(os.path.join(floors.SRC, "TerminalBiomes", "Defs", "BiomeDefs", sea + ".xml")).getroot().iter("BiomeDef"):
        if b.findtext("defName") == sea:
            return float(b.findtext("animalDensity")), {e.tag: float(e.text) for e in b.find("wildAnimals") if isinstance(e.tag, str)}
    raise floors.CouldNotLook("no BiomeDef %s" % sea)


def floor_factor(sea):
    """RM_SeabedFloorExtension.animalDensityFactor of the sea's floor; the class's own default is 30."""
    for b in ET.parse(FLOORS).getroot().iter("BiomeDef"):
        if b.findtext("defName") == floors.floor_of(sea):
            return float(b.findtext("modExtensions/li/animalDensityFactor") or 30)
    raise floors.CouldNotLook("no floor biome for %s" % sea)


def kind_facts(races=RACES):
    """{kind: (ecoSystemWeight, body size of the grown race)} of every kind in the seas' race files."""
    size, out = {}, {}
    roots = [ET.parse(os.path.join(races, f)).getroot() for f in sorted(os.listdir(races)) if f.endswith(".xml")]
    for r in roots:
        for d in r.findall("ThingDef"):
            if d.findtext("race/baseBodySize"):
                size[d.findtext("defName")] = float(d.findtext("race/baseBodySize"))
    for r in roots:
        for k in r.findall("PawnKindDef"):
            out[k.findtext("defName")] = (float(k.findtext("ecoSystemWeight") or 1), size.get(k.findtext("race")))
    return out


def count(rb):
    """The census: wild, alive, by kind; and the ids, so that a later count can tell the dead from the newly come."""
    r = floors.call(rb, "jawa/list_pawns", limit=5000)
    if r.get("pawns") is None:
        raise floors.CouldNotLook("list_pawns gave no list")
    wild = [p for p in r["pawns"] if not p.get("faction") and not p.get("dead")]
    return collections.Counter(p.get("kind") for p in wild), {p.get("id") for p in wild}


def read_floor(rb, sea, size, tile, seed=None):
    """A fresh floor map of the sea, counted; seed None keeps the seed of the world. Its "ids" are the animals that it starts with."""
    density, cast = sea_cast(sea)
    facts = kind_facts()
    if seed:
        floors.call(rb, "jawa/world_info_set", seedString=seed)  # the map's seed is the world's seed and the tile, no more
    g = floors.make_floor(rb, sea, size, "land", tile)
    got, ids = count(rb)
    return {"sea": sea, "generator": g.get("mapGenerator"), "biome": g.get("biome"), "size": size, "mapId": g.get("mapId", g["mapIndex"]), "mapIndex": g["mapIndex"],
            "tile": tile, "seed": seed, "ids": ids,
            "animals": sum(got.values()), "kinds": dict(got.most_common()), "strangers": sorted(k for k in got if k not in cast),
            "weight": round(sum(n * facts.get(k, (1, None))[0] for k, n in got.items()), 2),
            "weight_wanted": round(density * floor_factor(sea) * size * size / 10000.0, 2)}


def hungry_ones(rb, many=8):
    """{pawn id: (kind, is a hunter, share of its stomach that is full)} of some wild animals of the open map that eat."""
    wild = [p for p in floors.call(rb, "jawa/list_pawns", limit=5000)["pawns"] if not p.get("faction") and not p.get("dead")]
    step = max(1, len(wild) // (3 * many))
    r = floors.call(rb, "jawa/thing_read", thingIds=",".join(p["id"] for p in wild[::step]),
                    members="def.defName,def.race.predator,needs.food.CurLevelPercentage")
    got = {q["id"]: tuple(q["values"].values()) for q in r["rows"]}
    eat = {i: (k, h == "True", float(f)) for i, (k, h, f) in got.items() if f not in (None, "null")}
    return dict(list(eat.items())[:many])


def water_feeds(rb, row, ticks=400):
    """Empties the stomach of some animals of the row's floor, runs a little, and says which ones the water did not feed. A
    hunter must stay hungry: it is the control that the feeding is the water's and not a gift to everybody."""
    floors.call(rb, "jawa/set_current_map", mapId=row["mapId"])
    before = hungry_ones(rb)
    if not before:
        raise floors.CouldNotLook("no animal of %s eats" % row["sea"])
    for i in before:
        floors.call(rb, "jawa/pawn_need", pawn=i, action="need", need="Food", level=0)
    floors.call(rb, "jawa/safe_advance", ticks=ticks, stopOn="colony_loss", frameBudgetMs=200)
    r = floors.call(rb, "jawa/thing_read", thingIds=",".join(before), members="needs.food.CurLevelPercentage")
    after = {q["id"]: float(q["values"]["needs.food.CurLevelPercentage"]) for q in r["rows"]}
    bad = ["%s: a %s with an empty stomach is %d%% full after %d ticks in the water" % (floors.floor_of(row["sea"]), k, 100 * after[i], ticks)
           for i, (k, hunter, _) in before.items() if i in after and (after[i] < 0.5) != hunter]
    return {"emptied": sorted(k for k, _, _ in before.values()), "full_after": {i: after.get(i) for i in before}}, bad


def live_on(rb, rows, ticks):
    """One run of the clock for all the open floors; then each is counted again."""
    done = 0
    # 1000 a call: the bridge gives one call 60 s, and 5000 ticks of four full floors take longer
    while done < ticks:
        adv = floors.call(rb, "jawa/safe_advance", ticks=min(1000, ticks - done), stopOn="colony_loss", frameBudgetMs=200)
        if not adv.get("executed"):
            raise floors.CouldNotLook("the clock stood still after %d of %d ticks: %.300s" % (done, ticks, adv))
        done += adv["executed"]
        if done % 5000 == 0:
            print("%d of %d ticks" % (done, ticks), file=sys.stderr, flush=True)
    for row in rows:
        floors.call(rb, "jawa/set_current_map", mapId=row["mapId"])
        later, left = count(rb)
        row["later"] = {"ticks": done, "animals": sum(later.values()), "of_the_first_alive": len(row["ids"] & left),
                        "kinds": dict(later.most_common())}


def faults(row):
    name, bad = floors.floor_of(row["sea"]), []
    if row["generator"] != "RM_SeabedGenerator_" + row["sea"][3:]:
        bad.append("%s was made by %s, not by its own generator" % (name, row["generator"]))
    if row["weight"] < row["weight_wanted"] / 2:
        bad.append("%s starts with %d animals (weight %s of the %s that its biome asks for)"
                   % (name, row["animals"], row["weight"], row["weight_wanted"]))
    if row["strangers"]:
        bad.append("%s holds kinds that are not of its sea: %s" % (name, ", ".join(row["strangers"])))
    if "later" in row and row["later"]["of_the_first_alive"] < 0.9 * row["animals"]:
        bad.append("%s: %d of the %d first animals live after %d ticks"
                   % (name, row["later"]["of_the_first_alive"], row["animals"], row["later"]["ticks"]))
    return bad


def report(rb, rows, a, bad, keep):
    """Say each row, judge it and drop its map; the list is empty after."""
    while rows:
        row = rows.pop()  # the last first: a dropped map moves the index of every later one
        bad += faults(row)
        line = json.dumps({k: v for k, v in row.items() if k != "ids"})
        print(line, flush=True)
        if a.out:
            with open(a.out, "a") as f:
                f.write(line + "\n")
        if not keep:
            floors.call(rb, "jawa/set_current_map", mapId=0)
            floors.call(rb, "jawa/map_drop", mapIndex=row["mapIndex"], notifyPlayer=False)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seas", default=",".join(floors.SEAS))
    ap.add_argument("--maps", type=int, default=10)
    ap.add_argument("--first-seed", type=int, default=0, help="map i has the world seed sea-floor-<i>")
    ap.add_argument("--first-tile", type=int, default=0, help="0: another one each run; the row names it")
    ap.add_argument("--size", type=int, default=250)
    ap.add_argument("--ticks", type=int, default=0)
    ap.add_argument("--keep-last", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    bad = []
    try:
        floors.ensure_game()
        with floors.connect() as rb:
            info = floors.call(rb, "jawa/world_info_get")
            own_seed = (info.get("info") or info).get("seedString")
            tile = (a.first_tile or 1000 + 37 * (int(time.time()) % 2000)) - 37  # a second run in one game must not meet a used tile
            tiles = {}
            for sea in a.seas.split(","):  # one tile for each sea: a floor tile keeps its first sea
                tile = tiles[sea] = floors.free_tile(rb, tile + 37)
            for i in range(a.first_seed, a.first_seed + a.maps):
                rows = []
                for sea in tiles:
                    rows.append(read_floor(rb, sea, a.size, tiles[sea], "sea-floor-%d" % i))
                    if not a.ticks:
                        report(rb, rows, a, bad, keep=a.keep_last and i == a.first_seed + a.maps - 1)
                if a.ticks:
                    live_on(rb, rows, a.ticks)
                    report(rb, rows, a, bad, keep=a.keep_last and i == a.first_seed + a.maps - 1)
            if own_seed:
                floors.call(rb, "jawa/world_info_set", seedString=own_seed)
    except (floors.CouldNotLook, OSError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    print("\n".join("FAULT: " + b for b in bad) or "OK: every floor teems with the animals of its sea")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
