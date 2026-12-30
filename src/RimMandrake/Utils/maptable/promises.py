"""promises.py - the user's rulings on the planet that a program can read, one function for each.

A NEW RULING IS ONE NEW ENTRY: write a function that yields (tile, what is wrong) and put `@ruling(...)` over it with the
ruling in one sentence and the place where it is written. Then plant its fault in selftest_maptable.py, which refuses an entry
with no planted fault. `maptable check` runs them all on the whole planet, and every edit shows the faults it made and mended.

Each entry yields for a tile that BREAKS the ruling. The low height of the Scald is never a fault: the game draws an ocean only
at 0 m or less, so its height is what the game needs and not a fact of the world (his words of 2026-09-07).
"""
import math
import os
import sys

import planet as P

sys.path.insert(0, os.path.join(P.UTILS, "remake"))
RULINGS = []

DEFINITION = "design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md"
BIOMES = "design/RimMandrake/biome_rulings.md"
WORDS = "design/truestore/his_words/the_world.md"
TERMINATOR = 90.0
START_TILES = (17011,)                # "17011, firm camp ground", his card of 2026-12-20
START_NAME = "Zeddo's Salvage Yard"
COLD_ROAD = -10.0                     # C: "no modern road past -10 C"
SCALD_CENTRE = (0.81419179, -0.01324158, -0.58044499)      # the middle of its 312 tiles on the unit globe (0.8 S, 35.5 W)
SCALD_INNER, SCALD_OUTER = 12.0, 18.6                      # degrees: all water inside, none outside, as he left it
HEAT_SLACK = 13.0                     # degrees: the widest gap on the planet whose heat he accepted is 12.6
RADIATION = "RM_AmbientRadiation"
RAIN_JUNGLES = ("RM_Greentide", "RM_Webwork", "RM_Contagion", "RM_FeverWood", "RM_Miasma")      # the wet land over rivers
OUR_BIOMES = ("RM_", "RUT_")


def ruling(says, where):
    def add(fn):
        RULINGS.append(dict(name=fn.__name__.replace("_", "-"), says=says, where=where, run=fn))
        return fn
    return add


@ruling("A river of the Scald flows OUT of the Scald: its distance number is highest at the Scald and falls outward.",
        DEFINITION + " §4.2 (R31, R37); his words of 2026-09-12")
def scald_rivers_flow_out(p):
    for t, s in p.tiles.items():
        if s.biome == P.SCALD:
            for n in s.rivers:
                if p.tiles[n].biome != P.SCALD and p.tiles[n].dist >= s.dist:
                    yield t, "the water comes IN from tile %d (%d there, %d here)" % (n, p.tiles[n].dist, s.dist)
        elif len(s.rivers) == 1 and s.biome not in P.SEAS and any(p.tiles[n].biome == P.SCALD for n in p.near(t)):
            n = list(s.rivers)[0]
            if p.tiles[n].dist > s.dist:
                yield t, "the river ends here, beside the Scald (%d on tile %d, %d here)" % (p.tiles[n].dist, n, s.dist)


@ruling("No river passes through the water of the Scald.", DEFINITION + " §4.2; the Scald draws no river")
def no_river_through_the_scald(p):
    for t, s in p.tiles.items():
        if s.biome == P.SCALD and len(s.rivers) > 1:
            yield t, "the river goes in and out of the Scald here (from %s)" % " and ".join(map(str, sorted(s.rivers)))


@ruling("A boiling river pours straight out of the Scald through a low gap in the mountains: its first land tile is flat or hilly, "
        "and no Contagion.", "his words of 2026-12-29 (world/map_table/his_answers_2026-12-29.md:14); " + DEFINITION + " §4.2 (R37)")
def boiling_river_leaves_by_a_low_gap(p):
    for t, s in p.tiles.items():
        if s.biome == P.SCALD and len(s.rivers) == 1:
            n = list(s.rivers)[0]
            if p.tiles[n].hills > 2 or p.tiles[n].biome == "RM_Contagion":
                yield n, "the river of the Scald goes over %s of %s here" % (P.HILLS[p.tiles[n].hills], p.tiles[n].biome)


@ruling("Water runs down: no step of a river climbs. The Scald is left out, for its height is what the game needs.",
        "his words of 2026-12-29: sliding down the outside of the mountains (world/map_table/his_answers_2026-12-29.md:14)")
def no_river_climbs(p):
    for t, s in p.tiles.items():
        if s.rivers and s.biome not in P.SEAS:
            for n in p.downstream(t)[1]:
                if p.tiles[n].elev > s.elev:
                    yield t, "the water climbs from %d m to %d m on tile %d" % (s.elev, p.tiles[n].elev, n)


@ruling("No river at the terminator: none past 74 degrees from the point under the sun.", DEFINITION + " §4.7; his words of 2026-08-22")
def no_river_past_74(p):
    for t, s in p.tiles.items():
        if s.rivers and p.arc(t) > 74.0:
            yield t, "a river at %.1f degrees" % p.arc(t)


@ruling("A river on the globe is a river on the map of the tile, and a tile with no river has no mark of one.",
        "the game's map maker: only the mark (River, Headwater ...) lays the water, and a mark where no river shows makes it fail")
def river_is_on_the_map_too(p):
    for t, s in p.tiles.items():
        marks = [m for m in s.mutators if m in P.RIVER_MARKS]
        if p.shows_river(t) and not marks:
            yield t, "a river on the globe, and none on the map of this tile"
        elif marks and not p.shows_river(t):
            yield t, "marked %s, and %s: a click on it shows an empty panel, and its map fails" % (
                marks[0], "%s lets no river show" % s.biome if s.rivers else "no river is there")


@ruling("A river falls one step at each tile, so the game can tell which way it flows.", DEFINITION + " §4.2 (R18a); the game's river maker")
def river_has_a_direction(p):
    for t, s in p.tiles.items():
        for n in s.rivers:
            if n > t and s.dist == p.tiles[n].dist:
                yield t, "tiles %d and %d both hold %d: no direction between them" % (t, n, s.dist)


@ruling("Water never flows out of the Grey Sea, the Twilight Sea or the Chill.", DEFINITION + " §4.6; his card of 2026-12-01")
def rivers_end_in_the_other_seas(p):
    for t, s in p.tiles.items():
        if s.biome in P.SEAS and s.biome != P.SCALD and s.rivers and p.downstream(t)[1]:
            yield t, "the river leaves %s here" % s.biome


@ruling("A river or road link joins two tiles that touch, and both tiles hold it.", "the game's own map of links")
def links_have_two_ends(p):
    for t, s in p.tiles.items():
        for kind in ("rivers", "roads"):
            for n, d in getattr(s, kind).items():
                if n not in p.near(t):
                    yield t, "a link of the %s to tile %d, which does not touch" % (kind, n)
                elif getattr(p.tiles[n], kind).get(t) != d:
                    yield t, "tile %d does not hold the other end of the %s" % (n, kind)


@ruling("No modern road where it is colder than -10 C: only the dead ancient highway lies there.", "the user's rule of 2026-09-07, in commit f9f27832a91")
def no_modern_road_in_the_cold(p):
    for t, s in p.tiles.items():
        for n, d in s.roads.items():
            if n > t and not d.startswith("Ancient") and n in p.tiles:
                cold, other = (t, n) if s.heat <= p.tiles[n].heat else (n, t)
                if p.tiles[cold].heat < COLD_ROAD:
                    yield cold, "a %s to tile %d at %.0f C" % (d, other, p.tiles[cold].heat)


@ruling("The player's start is called Zeddo's Salvage Yard.", "WORLD_NAME_FIXES_1; his card of 2026-09-12")
def the_start_has_its_name(p):
    for o in p.places:
        if o.get("isSettlement") and o["tile"] in START_TILES and o.get("name") != START_NAME:
            yield o["tile"], "it is called %s" % o.get("name")


@ruling("A sea biome is water (0 m or less) and every other biome is land. The Scald's -350 m is right.", DEFINITION + " §4.2")
def sea_is_water_and_land_is_not(p):
    for t, s in p.tiles.items():
        if (s.biome in P.SEAS) != (s.elev <= 0):
            yield t, "%s at %d m" % (s.biome, s.elev)


@ruling("The Scald is a crater ocean and stays a circle.", "his words of 2026-08-25")
def scald_stays_a_circle(p):
    for t, s in p.tiles.items():
        off = math.degrees(math.acos(max(-1.0, min(1.0, sum(float(a) * b for a, b in zip(p.geom.vec[t], SCALD_CENTRE))))))
        if s.biome == P.SCALD and off > SCALD_OUTER:
            yield t, "Scald water %.1f degrees from the middle of the Scald" % off
        elif s.biome != P.SCALD and off < SCALD_INNER:
            yield t, "%s only %.1f degrees from the middle of the Scald" % (s.biome, off)


@ruling("No tile touches two different seas.", "his words of 2026-09-25")
def no_tile_between_two_seas(p):
    for t, s in p.tiles.items():
        if s.biome not in P.SEAS:
            seas = {p.tiles[n].biome for n in p.near(t)} & P.SEAS
            if len(seas) > 1:
                yield t, "it touches %s" % " and ".join(sorted(seas))


@ruling("The Wastes are made by drying, so none lies past the terminator: colder, icier land stands there.",
        BIOMES + " §What poisons each place; his card of 2026-12-28")
def no_wastes_in_the_dark(p):
    for t, s in p.tiles.items():
        if s.biome == "RM_Wastes" and p.arc(t) > TERMINATOR:
            yield t, "Wastes at %.1f degrees, %.0f C" % (p.arc(t), s.heat)


@ruling("Radiation belongs to the Wastes: the mark of it lies on Wastes and on no other ground.",
        BIOMES + " §What poisons each place; his words of 2026-12-28")
def radiation_is_of_the_wastes(p):
    marked = [t for t, s in p.tiles.items() if RADIATION in s.mutators]
    for t in marked:
        if p.tiles[t].biome != "RM_Wastes":
            yield t, "the radiation mark lies on %s" % p.tiles[t].biome
    wastes = [t for t, s in p.tiles.items() if s.biome == "RM_Wastes"]
    if wastes and not any(p.tiles[t].biome == "RM_Wastes" for t in marked):
        yield min(wastes), "not one tile of the Wastes has the radiation mark"


@ruling("Jungle stands only by a steaming river: the Greentide is within two tiles of one.", "his words of 2026-08-22")
def greentide_is_by_a_river(p):
    for t, s in p.tiles.items():
        if s.biome == "RM_Greentide" and not any(p.tiles[n].rivers for n in p.ring(t, 2)):
            yield t, "no river within two tiles"


@ruling("It never rains on the night side.", DEFINITION + " §4.1 (R8) and §6b")
def no_rain_in_the_dark(p):
    for t, s in p.tiles.items():
        if s.rain > 0 and p.arc(t) > TERMINATOR:
            yield t, "%d mm of rain" % s.rain


@ruling("Rain falls only on mountains, on the jungles over rivers and in the Pyrelands.", "his card of 2026-09-18: it only rains where there is an excuse (RAIN_BAN_SCOPE_DRIFTED_1)")
def rain_has_an_excuse(p):
    for t, s in p.tiles.items():
        if s.rain > 0 and s.hills < 4 and s.biome not in RAIN_JUNGLES + ("RM_Pyrelands",):
            yield t, "%d mm of rain on %s in %s" % (s.rain, P.HILLS[s.hills], s.biome)


@ruling("The heat of a tile is the ruled curve by its distance from the sun point, less 5.5 degrees for each kilometre of height.",
        DEFINITION + " §3; canon.yml temperatures")
def heat_follows_the_sun(p):
    from world_physics_audit import t_intent
    for t, s in p.tiles.items():
        want = t_intent(p.arc(t), s.elev)
        if abs(s.heat - want) > HEAT_SLACK:
            yield t, "%.0f C where the curve gives %.0f C" % (s.heat, want)


@ruling("Every biome on the planet is one of ours.", "his words of 2026-10-21: no more donor debt")
def only_our_biomes(p):
    for t, s in p.tiles.items():
        if not s.biome.startswith(OUR_BIOMES):
            yield t, "%s" % s.biome


@ruling("No landmark and no mutator of a donor mod stays: all are ported to our own.", "his card of 2026-10-22: port all to our own mod")
def no_donor_landmark_or_mutator(p):
    for t, s in p.tiles.items():
        for n in ([s.landmark[0]] if s.landmark else []) + s.mutators:
            if n.startswith("VEE_"):
                yield t, n


@ruling("Every settlement stands on land, alone on its tile, and has a faction (one without a faction is destroyed at the next load).",
        "the game's own load; design/Jawa/worldbuilding/WORLDMAP_BRIDGE_SURFACE.md")
def settlement_can_live(p):
    seen = {}
    for o in p.places:
        if not o.get("isSettlement") or o["tile"] not in p.tiles or o.get("layer") not in (None, "Surface"):
            continue
        t = o["tile"]
        if p.tiles[t].biome in P.SEAS:
            yield t, "%s stands in %s" % (o.get("name"), p.tiles[t].biome)
        if not o.get("faction"):
            yield t, "%s has no faction" % o.get("name")
        if t in seen:
            yield t, "%s and %s share the tile" % (seen[t], o.get("name"))
        seen[t] = o.get("name")


@ruling("No two settlements, no two landmarks and no two regions have the same name.", "LANDMARK_NAMING_PASS_1; his words of 2026-09-12 on names")
def names_are_not_repeated(p):
    first = {}
    rows = [("settlement", o.get("name"), o["tile"]) for o in p.places if o.get("isSettlement")]
    rows += [("landmark", s.landmark[1], t) for t, s in sorted(p.tiles.items()) if s.landmark]
    rows += [("region", r["name"], min([t for t, s in p.tiles.items() if s.region == i] or [0])) for i, r in sorted(p.regions.items())]
    for kind, name, t in rows:
        if name and first.setdefault((kind, name.lower()), t) != t:
            yield t, "the %s name '%s' is also on tile %d" % (kind, name, first[(kind, name.lower())])


@ruling("No harbour, beach, port or ruin stands in the open sea.", "his words of 2026-09-12 on the Twilight Sea")
def no_port_in_the_open_sea(p):
    for t, s in p.tiles.items():
        if s.biome in P.SEAS and s.landmark and all(p.tiles[n].biome in P.SEAS for n in p.near(t)):
            if any(w in s.landmark[0].lower() for w in ("harbor", "beach", "bay", "ruin", "garrison", "warehouse", "refinery", "smokevent", "cove")):
                yield t, "%s '%s' with no shore beside it" % (s.landmark[0], s.landmark[1])


@ruling("The steam geysers die away from the mountains and are gone at the terminator.", "his words of 2026-09-06 and 2026-09-07")
def no_geysers_at_the_terminator(p):
    for t, s in p.tiles.items():
        if "SteamGeysers_Increased" in s.mutators and p.arc(t) > 82.0:
            yield t, "more geysers at %.1f degrees" % p.arc(t)


@ruling("No dunes on the start tile and the tiles that touch it.", DEFINITION + " §13.1")
def no_dunes_at_the_start(p):
    for t in sorted({n for s in START_TILES if s in p.tiles for n in p.ring(s, 1)}):
        s = p.tiles[t]
        if "Dunes" in s.mutators or (s.landmark and s.landmark[0] == "Dunes"):
            yield t, "dunes"


def check(p, only=None):
    """{ruling name: [(tile, what is wrong)]} for each ruling that the planet breaks. A ruling that throws is not a pass:
    it answers with one fault on tile -1 that says so."""
    out = {}
    for r in RULINGS:
        if only and r["name"] not in only:
            continue
        try:
            bad = sorted(set(r["run"](p)))
        except Exception as e:                                      # noqa: BLE001 - reported as a fault, never swallowed
            bad = [(-1, "NOT READ: the check itself failed: %s: %s" % (type(e).__name__, e))]
        if bad:
            out[r["name"]] = bad
    return out


def difference(before, after):
    """(made, mended): the faults of two answers of check, as [(ruling, tile, text)]."""
    flat = lambda d: {(k, t, w) for k, v in d.items() for t, w in v}
    a, b = flat(before), flat(after)
    return sorted(b - a), sorted(a - b)
