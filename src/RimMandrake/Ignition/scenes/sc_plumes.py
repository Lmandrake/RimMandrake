"""Ignition scene sc_plumes, bar plumes: an ordinary campfire makes a small, thinning, downwind plume; grass smoke reads
thinner than tar smoke; a declared weather bank travels along the measured heading to a doorway; smoke above a grate and its
breathing-height hazard agree while a solid deck blocks the vertical path; an outside plume entering an open doorway raises
the interior and breathing-height smoke while the shut twin stays clean.

Staged: RM_IgnitionFixture_WindScript_TurnNorth (ordinary wind toward +x, turning toward +z at +1500). A vanilla Campfire
at (5,5) with a ring of eight cells at radius 3 and downwind samples at 2, 6 and 12 cells. Matched sources at matched
distance, all before the turn: RM_IgnitionFixture_TarSmoke at (20,5) and a 3 x 3 Plant_Grass patch at (20,12) lit by a
colonist with the RM_IgnitionLightFire order (then held at (2,2), upwind of every source, by a player-ordered Goto at +450
and Wait at +1200, so it never seeks clean air in the shut room), each sampled 4 cells downwind. Two RM_IgnitionFixture_WeatherBank fixtures at (20,27)
and (20,19) in front of two matched granite rooms (5 x 5 inside, roofed by RM_IgnitionFixture_RoofFiveSquare, the scene library has
no roof verb): the north room has an open doorway at (28,27), the south room a shut Door at (28,19). Matched decks over a
common under-deck source (RM_IgnitionFixture_UnderDeckSmoke): RM_IgnitionFixture_Deck_Solid centred (8,19) and
RM_IgnitionFixture_Deck_Grated centred (15,19) (stand-ins for the FlowWorks decks, which the Ignition list does not load).
Samples at +150, +450, +1200 (before the turn) and +2700 (after). Rows:
  staged_*               campfire fuelled; tar and grass smoke of their own material at their sources; both banks stand;
                         both decks hold under-deck smoke; both roofs laid; the doorway is an open port and the door shut;
                         the shut room's door faces the same bank exposure; no pawn approached or passed the shut door
                         (its lastFriendlyTouchTick is still -9999 at +2700)
  campfire_downwind_*    the ring's smoke-weighted heading lies within a quarter of the measured lane flow, before and after
                         the turn (a quarter, as sc_turning_wind)
  plume_turns            the ring heading moves by more than two eighths with the turn (as sc_turning_wind)
  campfire_thins         downwind 2 cells > 6 cells > 0
  campfire_small         12 cells downwind holds under a tenth of the 2-cell read (this scene's choice of "small": a plume
                         a player sees end within a dozen cells)
  grass_thinner_than_tar grass smoke 4 cells downwind < tar smoke 4 cells downwind (matched distance, matched time)
  bank_travels           the bank's smoke-weighted centroid moves within a quarter of the measured lane flow (+150 -> +1200)
  bank_reaches_doorway   the open doorway cell reads smoke at +1200
  open_room_rises / open_room_breath   the open room's middle rises from +150 to +1200 and its breathing read is positive
  shut_room_clean        the shut room's middle reads no smoke and no hazard at +1200 and +2700 (a sealed room: when a pawn
                         opened the door, staged_door_unopened is INVALID and a smoky read is INVALID, not FAIL)
  grate_passes / grate_agrees   smoke above the grate is positive and so is its breathing-height hazard
  solid_blocks           smoke and hazard above the solid deck's centre are 0
  draw_hazard_agree      around the turned (moving) plume, every ring cell with drawn smoke charges a hazard and none without
Left out: extinguishing a source (no act extinguishes; the turn is the control); the visible thinning and drift in the
pictures (the judge's look).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_plumes.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_plumes.py --plant smokeAndVentilationEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "plumes", "sc_plumes", "smokeAndVentilationEnabled"
STATION = dict(size=(40, 32), margin=4)
VANILLA_VERIFIED = {"Wall", "BlocksGranite", "Door", "Steel", "Colonist", "Goto", "Wait"}   # Goto, Wait: Data/Core XML (Jobs_Misc.xml)
FIRE, TAR, GRASS = (5, 5), (20, 5), (20, 12)
RING = [(FIRE[0] + dx, FIRE[1] + dz) for dx, dz in ((3, 0), (2, 2), (0, 3), (-2, 2), (-3, 0), (-2, -2), (0, -3), (2, -2))]
D2, D6, D12 = (FIRE[0] + 2, FIRE[1]), (FIRE[0] + 6, FIRE[1]), (FIRE[0] + 12, FIRE[1])
TAR_S, GRASS_S = (TAR[0] + 4, TAR[1]), (GRASS[0] + 4, GRASS[1])
LANE = (2, 15)
BANK_GRID = [(x, z) for z in range(25, 30) for x in range(16, 28)]
DOORWAY, SHUT_DOOR, SHUT_FRONT = (28, 27), (28, 19), (27, 19)
OPEN_MID, SHUT_MID = (31, 27), (31, 19)
SOLID, GRATE = (8, 19), (15, 19)
QUARTER, EIGHTH = 45.0, 22.5
TIMES = (("tE", 150), ("tg", 450), ("t1", 1200), ("t2", 2700))
# where the lighter is held once the grass is lit: upwind of every source before the turn (+x) and after it (+z), 26+ cells
# from the rooms. An uncommanded colonist leaves harmful air for the nearest clean reachable cell (Breathing.cs MaybeAvoid)
# and the clean shut room is one: live pass 1 (2026-12-03) shot the shut door open at +2700 with colonists beside the room
HOLD = (2, 2)
FORBID = "comp<CompForbiddable>.forbiddenInt"   # vanilla 1.6 CompForbiddable's private field (Door's DoorBase has the comp)
UNTOUCHED = -9999   # Building_Door.lastFriendlyTouchTick before any friendly pawn approaches or stands in it (vanilla 1.6)


def _room(th, z0, door):
    for x in range(28, 35):
        for z in range(z0, z0 + 7):
            if (x in (28, 34) or z in (z0, z0 + 6)) and (x, z) != door:
                th["w_%d_%d" % (x, z)] = dict(thing="Wall", at=(x, z), stuff="BlocksGranite")


def _stage():
    th = {"script": dict(thing="RM_IgnitionFixture_WindScript_TurnNorth", at=(39, 0)),
          "camp": dict(thing="Campfire", at=FIRE),
          "tar": dict(thing="RM_IgnitionFixture_TarSmoke", at=TAR),
          "bank_open": dict(thing="RM_IgnitionFixture_WeatherBank", at=(20, 27)),
          "bank_shut": dict(thing="RM_IgnitionFixture_WeatherBank", at=(20, 19)),
          "roof_open": dict(thing="RM_IgnitionFixture_RoofFiveSquare", at=(29, 25)),
          "roof_shut": dict(thing="RM_IgnitionFixture_RoofFiveSquare", at=(29, 17)),
          "door": dict(thing="Door", at=SHUT_DOOR, stuff="Steel"),
          # the player's forbid on the shut door: no colonist of any scene on the map opens it (live pass 2, 2026-12-03:
          # sc_ash's idle sweeper cleaned ash in this station and stood in the door at +2035..+2055)
          "door_lock": dict(thing="RM_IgnitionFixture_ForbidDoorWestTwo", at=(SHUT_DOOR[0] + 2, SHUT_DOOR[1])),
          "deck_solid": dict(thing="RM_IgnitionFixture_Deck_Solid", at=SOLID),
          "deck_grated": dict(thing="RM_IgnitionFixture_Deck_Grated", at=GRATE),
          "under_solid": dict(thing="RM_IgnitionFixture_UnderDeckSmoke", at=SOLID),
          "under_grated": dict(thing="RM_IgnitionFixture_UnderDeckSmoke", at=GRATE)}
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            th["grass_%d_%d" % (dx + 1, dz + 1)] = dict(thing="Plant_Grass", at=(GRASS[0] + dx, GRASS[1] + dz))
    _room(th, 24, DOORWAY)
    _room(th, 16, SHUT_DOOR)
    return th, {"lighter": dict(kind="Colonist", at=(GRASS[0] - 3, GRASS[1]), faction="player")}


ANCHORS = ["w_28_24", "w_34_30", "w_28_16", "w_34_22"]


def contract():
    return K.standard_contract("plumes drift, thin, travel and pass decks and doorways with their real hazard", ANCHORS, ticks=60)


def stage_trial(s, rd):
    th, cast = _stage()
    K.stage(s, rd, station=STATION, things=th, cast=cast)


def read_trial(s, rd):
    s.act.job("lighter", "RM_IgnitionLightFire", cell=rd.at(GRASS))
    rd.read("camp.fuel", "camp", "comp<CompRefuelable>.fuel")
    for k in ("roof_open", "roof_shut"):
        rd.read(k, k, S.comp("RM_CompAirFixture", "applied"))
    done = 0
    for t, at in TIMES:
        K.play(s, at - done)
        done = at
        if t == "tE":
            rd.read("door.forbidden", "door", FORBID)
            rd.cells("bank.tE", "smokeHead", BANK_GRID)
            rd.map_field("bank_open.tE", "smokeHead", (20, 27))
            rd.map_field("bank_shut.tE", "smokeHead", (20, 19))
            rd.map_field("open.tE", "smokeHead", OPEN_MID)
        if t == "tg":
            s.act.job("lighter", "Goto", cell=rd.at(HOLD))     # the grass is lit (staged_materials reads it now)
            rd.map_field("tar.material", "smokeMaterial", TAR)
            rd.map_field("grass.material", "smokeMaterial", GRASS)
            rd.map_field("tar.sample", "smokeHead", TAR_S)
            rd.map_field("grass.sample", "smokeHead", GRASS_S)
        if t == "t1":
            # a player-ordered Wait holds the lighter for the rest of the scene (no clean-air retreat under a player order)
            at = rd.pos("hold.lighter.at", "lighter")
            on = at.get("state") == K.OK and tuple(at.get("v") or ()) == HOLD
            s.act.job("lighter", "Wait" if on else "Goto", cell=rd.at(HOLD))
            rd.cells("ord.ring", "smokeHead", RING)
            rd.map_field("ord.lane_x", "cellWindX", LANE)
            rd.map_field("ord.lane_z", "cellWindZ", LANE)
            for k, c in (("d2", D2), ("d6", D6), ("d12", D12)):
                rd.map_field("camp." + k, "smokeHead", c)
            rd.cells("bank.t1", "smokeHead", BANK_GRID)
            rd.map_field("doorway.head", "smokeHead", DOORWAY)
            rd.map_field("doorway.port", "portShare", DOORWAY)
            rd.map_field("door.port", "portShare", SHUT_DOOR)
            rd.map_field("shut.front", "smokeHead", SHUT_FRONT)
            rd.map_field("open.t1", "smokeHead", OPEN_MID)
            rd.map_field("open.t1.hazard", "hazardHead", OPEN_MID)
            for k, c in (("solid", SOLID), ("grated", GRATE)):
                rd.map_field(k + ".under", "smokeUnderDeck", c)
                rd.map_field(k + ".head", "smokeHead", c)
                rd.map_field(k + ".hazard", "hazardHead", c)
        if t in ("t1", "t2"):
            rd.map_field("shut.%s.head" % t, "smokeHead", SHUT_MID)
            rd.map_field("shut.%s.hazard" % t, "hazardHead", SHUT_MID)
        if t == "t2":
            # whether any pawn opened the shut door before +2700 (staged_door_unopened; live pass 1 shot it open)
            rd.read("door.touch", "door", "lastFriendlyTouchTick")
            rd.read("door.forbidden_t2", "door", FORBID)
            # diagnostic, no row: the shut room's roof layer and the door's port at +2700
            rd.map_field("diag.shut.t2.roof", "smokeRoofLayer", SHUT_MID)
            rd.map_field("diag.door.t2.port", "portShare", SHUT_DOOR)
            rd.cells("turned.ring", "smokeHead", RING)
            rd.cells("turned.ring_hazard", "hazardHead", RING)
            rd.map_field("turned.lane_x", "cellWindX", LANE)
            rd.map_field("turned.lane_z", "cellWindZ", LANE)
        rd.shot("shot." + t, (0, 0, 40, 32), "plumes_" + t)
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _heading(dens, cells, origin):
    x = sum(d * (c[0] - origin[0]) for d, c in zip(dens, cells))
    z = sum(d * (c[1] - origin[1]) for d, c in zip(dens, cells))
    return K.bearing(x, z)


def _centroid(dens):
    tot = sum(dens)
    if tot <= 0:
        return None
    return (sum(d * c[0] for d, c in zip(dens, BANK_GRID)) / tot, sum(d * c[1] for d, c in zip(dens, BANK_GRID)) / tot)


def _bank_heading(a, b):
    ca, cb = _centroid(a), _centroid(b)
    return None if ca is None or cb is None else K.bearing(cb[0] - ca[0], cb[1] - ca[1])


def _within(h, x, z, lim):
    return h is not None and K.bearing(x, z) is not None and K.ang(h, K.bearing(x, z)) <= lim


# Rows no locked bar needs (live_plan.md, 2026-12-03; recorded on version/polish.md, "record:"): decided but not reported.
DROPPED = frozenset(['campfire_small'])


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_fuel", "the campfire has fuel", lambda f: f > 0, "camp.fuel")
    R.staged("staged_materials", "tar smoke reads material Tar at the tar source and grass smoke reads Grass at the lit patch",
             lambda t, g: t == S.SMOKE_MATERIAL["Tar"] and g == S.SMOKE_MATERIAL["Grass"], "tar.material", "grass.material")
    R.staged("staged_banks", "both weather banks stand at +150", lambda a, b: a > 0 and b > 0, "bank_open.tE", "bank_shut.tE")
    R.staged("staged_under_deck", "both decks hold under-deck smoke over the common source", lambda a, b: a > 0 and b > 0,
             "solid.under", "grated.under")
    R.staged("staged_roofs", "both rooms' roofs were laid", lambda a, b: a is True and b is True, "roof_open", "roof_shut")
    R.staged("staged_ports", "the doorway is an open port and the shut door a shut port", lambda o, d: o > 0 and d == 0,
             "doorway.port", "door.port")
    R.staged("staged_shut_exposed", "the shut room's door faces the bank (smoke in front of it at +1200)", lambda f: f > 0,
             "shut.front")
    R.staged("staged_door_forbidden", "the shut door carries the player's forbid at +150 and +2700 (no colonist paths "
             "through it)", lambda a, b: a is True and b is True, "door.forbidden", "door.forbidden_t2")
    door = R.staged("staged_door_unopened", "no pawn approached or passed the shut door before +2700 (its last friendly "
                    "touch is still %d)" % UNTOUCHED, lambda t: t == UNTOUCHED, "door.touch")
    for ph in ("ord", "turned"):
        R.check("campfire_downwind_" + ph, "the campfire ring's heading lies within a quarter of the lane flow (%s)" % ph,
                lambda d, x, z: _within(_heading(d, RING, FIRE), x, z, QUARTER), ph + ".ring", ph + ".lane_x", ph + ".lane_z")
    R.check("plume_turns", "the ring heading moves by more than two eighths with the wind turn",
            lambda a, b: _heading(a, RING, FIRE) is not None and _heading(b, RING, FIRE) is not None
            and K.ang(_heading(a, RING, FIRE), _heading(b, RING, FIRE)) > 2 * EIGHTH, "ord.ring", "turned.ring")
    R.check("campfire_thins", "the campfire plume thins downwind: 2 cells > 6 cells > 0", lambda a, b: a > b > 0,
            "camp.d2", "camp.d6")
    R.check("campfire_small", "12 cells downwind holds under a tenth of the 2-cell read", lambda a, c: c < a / 10.0,
            "camp.d2", "camp.d12")
    R.check("grass_thinner_than_tar", "grass smoke reads thinner than tar smoke at matched distance and time",
            lambda g, t: g < t, "grass.sample", "tar.sample")
    R.check("bank_travels", "the weather bank's centroid moves within a quarter of the measured lane flow",
            lambda a, b, x, z: _within(_bank_heading(a, b), x, z, QUARTER), "bank.tE", "bank.t1", "ord.lane_x", "ord.lane_z")
    R.check("bank_reaches_doorway", "the bank reaches the open doorway", lambda h: h > 0, "doorway.head")
    R.check("open_room_rises", "the open room's middle rises from +150 to +1200", lambda a, b: b > a, "open.tE", "open.t1")
    R.check("open_room_breath", "the open room's breathing-height read is positive at +1200", lambda h: h > 0, "open.t1.hazard")
    R.check("shut_room_clean", "the shut room's middle reads no smoke and no hazard at +1200 and +2700",
            lambda a, b, c, d: a == 0 and b == 0 and c == 0 and d == 0,
            "shut.t1.head", "shut.t1.hazard", "shut.t2.head", "shut.t2.hazard")
    shut = R.rows[-1]
    if shut["verdict"] == "FAIL" and door["verdict"] == "INVALID":
        # the row asks whether a SEALED room stays clear: a pawn opened this one, so its smoke says nothing of the seal
        shut["verdict"], shut["text"] = "INVALID", shut["text"] + " -- not a sealed room: a pawn opened its door"
    R.check("grate_passes", "smoke passes the grate: positive above it", lambda h: h > 0, "grated.head")
    R.check("grate_agrees", "above the grate the breathing-height hazard is positive with the drawn smoke",
            lambda h, z: h > 0 and z > 0, "grated.head", "grated.hazard")
    R.check("solid_blocks", "nothing above the solid deck's centre: smoke 0 and hazard 0", lambda h, z: h == 0 and z == 0,
            "solid.head", "solid.hazard")
    R.check("draw_hazard_agree", "around the turned plume, a ring cell has drawn smoke exactly where it charges a hazard",
            lambda d, h: len(d) == len(h) and any(x > 0 for x in d) and all((a > 0) == (b > 0) for a, b in zip(d, h)),
            "turned.ring", "turned.ring_hazard")
    return [r for r in R.rows if r["id"] not in DROPPED]


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    bank0 = [0.8 if 18 <= c[0] <= 22 else 0.0 for c in BANK_GRID]
    bank1 = [0.6 if 22 <= c[0] <= 26 else 0.0 for c in BANK_GRID]
    return {"camp.fuel": 30.0, "roof_open": True, "roof_shut": True, "tar.material": 1, "grass.material": 0,
            "bank_open.tE": 0.8, "bank_shut.tE": 0.8, "solid.under": 0.5, "grated.under": 0.5, "doorway.port": 0.6,
            "door.port": 0.0, "shut.front": 0.4, "door.touch": UNTOUCHED,
            "door.forbidden": True, "door.forbidden_t2": True,
            "ord.ring": [0.6, 0.3, 0.05, 0.0, 0.0, 0.0, 0.05, 0.3], "ord.lane_x": 1.0, "ord.lane_z": 0.0,
            "turned.ring": [0.05, 0.3, 0.6, 0.3, 0.05, 0.0, 0.0, 0.0],
            "turned.ring_hazard": [0.04, 0.2, 0.4, 0.2, 0.04, 0.0, 0.0, 0.0], "turned.lane_x": 0.0, "turned.lane_z": 1.0,
            "camp.d2": 0.5, "camp.d6": 0.15, "camp.d12": 0.01, "grass.sample": 0.1, "tar.sample": 0.5,
            "bank.tE": bank0, "bank.t1": bank1, "doorway.head": 0.4, "open.tE": 0.0, "open.t1": 0.3, "open.t1.hazard": 0.2,
            "shut.t1.head": 0.0, "shut.t1.hazard": 0.0, "shut.t2.head": 0.0, "shut.t2.hazard": 0.0,
            "grated.head": 0.3, "grated.hazard": 0.2, "solid.head": 0.0, "solid.hazard": 0.0}


GOOD = _good()
PLANTS = {
    # a disconnected decorative plume: it never follows the turn
    "decorative_plume": {"turned.ring": [0.6, 0.3, 0.05, 0.0, 0.0, 0.0, 0.05, 0.3]},
    # reversed source density contrast: grass as thick as tar
    "no_density_contrast": {"grass.sample": 0.5},
    # under-deck smoke crossing an intact solid deck
    "solid_leaks": {"solid.head": 0.2, "solid.hazard": 0.15},
    # a weather bank that sits still (no wind carriage)
    "bank_static": {"bank.t1": [0.8 if 18 <= c[0] <= 22 else 0.0 for c in BANK_GRID], "doorway.head": 0.0},
    # the shut door leaks the outside bank in
    "shut_room_leaks": {"shut.t2.head": 0.2, "shut.t2.hazard": 0.1},
    # drawn smoke with no hazard behind it (draw and hazard disagree)
    "draw_without_hazard": {"turned.ring_hazard": [0.0] * 8, "grated.hazard": 0.0},
    # a plume that never thins (a constant column)
    "no_thinning": {"camp.d6": 0.5, "camp.d12": 0.5},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
