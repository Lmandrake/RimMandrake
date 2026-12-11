"""Ignition scene sc_blast, bar blast: "A player can see a hot blast leave downwind smoke, soot where it reaches and new fire
on exposed fuel."

Staged: steady wind toward +x (RM_IgnitionFixture_WindScript_Steady); the hot blast point B; hay in open reach downwind
(east, 3 cells) and a granite-block stack (inert, the non-fuel soot foil) 3.6 cells off; WEST (upwind) a granite shed shut
by a granite door with hay inside 5 cells from B; SOUTH a granite room with an open doorway (a one-cell gap, no door)
facing B; NORTH open ground (the same-distance reference for the doorway); the push consumer fixture 2 cells north of B.
Away from B: a harmless blast point H with hay beside it, a flammable liquid flash, a combustible gas flash and an
undeclared gas with a spark beside hay. Acts, in order (each a placed fixture, surface.py): hot blast at B (one notice
sent twice with one identity) -> first (+30) and linger (+630) samples; harmless blast at H (+300); the replay of B's
notice (+120); a fresh hot blast far from B (+120); the two flashes and the inert gas spark (+300).
Rows (each a clause of the scene's expect or control):
  staged_*           the shed door is shut, the map is clean before the blast (no notice, no soot at the read cells)
  notice_once        the twice-sent hot notice is handled once
  open_fuel_lit      hot air lit the exposed hay;  shielded_unlit  not the hay behind the shut door;  inert_unlit  not
                     the granite stack
  soot_reached       soot at the reached open cells east and north and on the non-fuel foil, at the first sample
  shelter_clean      no soot and no head-height smoke inside the shut shed at the first sample
  doorway_attenuated soot just inside the open doorway is less than in open ground at the same distance (five cells)
  smoke_is_blast     the smoke at B's downwind side is blast smoke (SmokeMaterialKind Blast) at the first sample
  smoke_downwind     at the linger sample the smoke 6 cells downwind of B is denser than 9 cells upwind
  smoke_drifts       the smoke 12 cells downwind is denser at the linger sample than at the first
  harmless_no_wake   the harmless blast leaves no soot, no smoke, no fire and no notice
  replay_no_extra    the replayed notice adds nothing;  fresh_serviced  a fresh hot notice is handled
  push_owned         the push consumer receives B's push once (after the replay too);  no_throw  the loose granite
                     stack did not move (Ignition throws nothing itself)
  flash_once         two valid flashes make exactly two flash events;  inert_gas_inert  the undeclared gas with a spark
                     lights nothing and lays no soot
Ignition 0.2.0 (bars blast_show_soot_on_things, blast_show_soot_on_pawns, blast_show_smoke): a concrete floor patch at
FLOOR beside B, a colonist SOOTED held (forced Wait) two cells from B, a muffalo ANIMAL loose near B, and a colonist FAR held
out of every blast's reach (the control). Rows read the surface fields sootLevel and pawnSoot at the first sample:
  soot_wall_facing   the shed wall cell that faces B wears soot;  soot_wall_far_clean  the shed's far wall, behind it, none
  soot_floor         the built floor beside B wears soot
  soot_on_pawns      the colonist and the muffalo in reach are sooted;  soot_far_clean  the far colonist is not
The soot's wear-off, the paint it gives back, rain washing and zero harm are decided offline (T_SOOT_ON_THINGS_OFFLINE,
T_SOOT_ON_PAWNS_OFFLINE: days of game time); the blast smoke's look (dark root, upward roll, no spin, downwind lean) is
decided offline (T_BLAST_SHOW_SMOKE_OFFLINE) and shown in shot.smoke_show for the judge.
Not a row: the real reload (the act verbs have no reload; the replay fixture is its stand-in). Left to the fresh judge's look (shots):
the plume's shape and the soot pattern.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_blast.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_blast.py --plant blastAftermathEnabled_off
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "blast", "sc_blast", "blastAftermathEnabled"
STATION = dict(size=(36, 26), margin=4)
# vanilla defs this scene stages, each read in the game's own Data/*/Defs XML on 2026-12-02 (RimSage was not available):
# Hay (item), Wall, Door (stuffCategories include Stony), BlocksGranite (stuff and item)
VANILLA_VERIFIED = {"Hay", "Wall", "Door", "BlocksGranite",
                    "Concrete", "Muffalo", "Colonist", "Wait"}   # TerrainDef, PawnKindDef, PawnKindDef, JobDef: RimSage 1.7, 2026-12-06
B = (12, 13)
OPEN_FUEL, INERT, PUSH = (15, 13), (15, 11), (12, 15)
SHED = [(x, z) for x in range(5, 10) for z in range(11, 16) if (x in (5, 9) or z in (11, 15)) and (x, z) != (9, 13)]
DOOR, SHED_FUEL = (9, 13), (7, 13)
ROOM = [(x, z) for x in range(10, 15) for z in range(5, 10) if (x in (10, 14) or z in (5, 9)) and (x, z) != (12, 9)]
DOORWAY_IN, OPEN_NORTH, OPEN_EAST = (12, 8), (12, 18), (14, 13)
DOWN, UP, FAR_DOWN = (18, 13), (3, 13), (24, 13)
H, H_FUEL = (28, 4), (30, 4)
FRESH = (30, 12)
LIQUID, GAS, INERT_GAS, GAS_FUEL = (28, 20), (32, 20), (4, 22), (5, 22)
# soot (Ignition 0.2.0): the shed's east wall cell facing B, a wall shielded inside the shed within the blast radius, a concrete
# floor patch beside B, a held colonist two cells from B, a loose muffalo beside B, and a held colonist far from every blast
WALL_FACING, WALL_FAR = (9, 12), (7, 12)
FLOOR, FLOOR_RECT = (11, 15), (10, 15, 2, 2)
SOOTED, ANIMAL, FAR = (13, 14), (13, 11), (34, 8)


def contract():
    return K.standard_contract("a hot blast leaves downwind smoke, soot where it reaches and fire on exposed fuel",
                               ["door", "shed[0]", "room[0]"])


SOOT_HEDIFF, HEDIFF_SLOTS = "RM_IgnitionSoot", 10


def pawn_soot(rd, key, alias):
    """1 when the pawn carries Ignition's soot hediff, 0 when its hediffs were read and none is soot, else unread.
    The surface field pawnSoot is indexed by each pawn's cell at its last refresh (the blast, a weathering pass), so a pawn
    that walks after the blast reads 0 at its new cell (Ignition visit 1, 2026-12-11: the muffalo moved (13,11) -> (14,12)
    and read 0; alone it stood and read 83453 with RM_IgnitionSoot on it). The hediff is the pawn's own state."""
    found = []
    for i in range(HEDIFF_SLOTS):
        got = rd.read("diag.%s.hediff%d" % (key, i), alias, "health.hediffSet.hediffs[%d].def.defName" % i)
        if re.fullmatch(r"error: step '\[%d\]': index %d of \d+" % (i, i), got.get("detail") or ""):
            return rd.put(key, K.ok(1 if SOOT_HEDIFF in found else 0))
        if got.get("state") != K.OK:
            return rd.put(key, got)
        found.append(got["v"])
    if SOOT_HEDIFF in found:
        return rd.put(key, K.ok(1))
    return rd.put(key, K.unread("more than %d hediffs and none of them is %s" % (HEDIFF_SLOTS, SOOT_HEDIFF)))


def stage_trial(s, rd):
    K.stage(s, rd, station=STATION, things={
        "wind": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(1, 1)),
        "open_fuel": dict(thing="Hay", at=OPEN_FUEL),
        "inert": dict(thing="BlocksGranite", at=INERT),
        "shed": dict(thing="Wall", stuff="BlocksGranite", at=SHED),
        "door": dict(thing="Door", stuff="BlocksGranite", at=DOOR),
        "shielded_wall": dict(thing="Wall", stuff="BlocksGranite", at=WALL_FAR),
        "shed_fuel": dict(thing="Hay", at=SHED_FUEL),
        "room": dict(thing="Wall", stuff="BlocksGranite", at=ROOM),
        "push": dict(thing="RM_IgnitionFixture_PushConsumer", at=PUSH),
        "h_fuel": dict(thing="Hay", at=H_FUEL),
        "gas_fuel": dict(thing="Hay", at=GAS_FUEL),
    }, cast={"sooted": dict(kind="Colonist", at=SOOTED), "far": dict(kind="Colonist", at=FAR),
             "animal": dict(kind="Muffalo", at=ANIMAL)},
       terrain={"floor": dict(rect=FLOOR_RECT, terrain="Concrete")})


def read_trial(s, rd):
    s.act.job("sooted", "Wait", cell=rd.at(SOOTED))
    s.act.job("far", "Wait", cell=rd.at(FAR))
    K.play(s, 60)
    rd.map_field("pre.notices", "blastNotices")
    rd.map_field("pre.flashes", "flashEvents")
    rd.cells("pre.soot", "sootDepth", [OPEN_EAST, OPEN_NORTH, INERT, SHED_FUEL, DOORWAY_IN])
    rd.pos("pre.inert.pos", "inert")
    rd.cells("pre.sootlevel", "sootLevel", [WALL_FACING, WALL_FAR, FLOOR])
    rd.cells("pre.pawnsoot", "pawnSoot", [SOOTED, FAR])
    animal = rd.pos("pre.animal.pos", "animal")
    if animal["state"] == K.OK:
        rd.map_field("pre.animal.soot", "pawnSoot", animal["v"])
    else:
        rd.put("pre.animal.soot", animal)
    s.act.place("RM_IgnitionFixture_HotBlastRadiusSix", rd.at(B))
    K.play(s, 30)
    rd.read("first.door_open", "door", "openInt")
    rd.map_field("first.notices", "blastNotices")
    for name, cell in (("east", OPEN_EAST), ("north", OPEN_NORTH), ("foil", INERT), ("shed", SHED_FUEL),
                       ("doorway", DOORWAY_IN)):
        rd.map_field("first.soot." + name, "sootDepth", cell)
    rd.map_field("first.smoke.shed", "smokeHead", SHED_FUEL)
    rd.map_field("first.smoke.far_down", "smokeHead", FAR_DOWN)
    rd.map_field("first.material", "smokeMaterial", (B[0] + 2, B[1]))
    rd.read("first.push", "push", S.comp("RM_CompPushConsumer", "received"))
    for name, cell in (("wall_facing", WALL_FACING), ("wall_far", WALL_FAR), ("floor", FLOOR)):
        rd.map_field("first.sootlevel." + name, "sootLevel", cell)
    rd.pos("first.sooted.pos", "sooted")
    rd.pos("first.far.pos", "far")
    rd.pos("first.animal.pos", "animal")
    for name in ("sooted", "far", "animal"):
        got = rd.r.get("first.%s.pos" % name)
        if got and got.get("state") == K.OK:   # the surface field, kept beside as a diagnostic only
            rd.map_field("diag.first.pawnsoot_field." + name, "pawnSoot", tuple(got["v"]))
        pawn_soot(rd, "first.pawnsoot." + name, name)
    rd.shot("shot.first", (0, 2, 26, 20), "blast_first")
    rd.shot("shot.smoke_show", (6, 7, 14, 12), "blast_smoke_show")
    K.play(s, 600)
    for name, cell in (("open", OPEN_FUEL), ("shed", SHED_FUEL), ("inert", INERT)):
        rd.map_field("linger.lit." + name, "blastLitTick", cell)
    for name, cell in (("down", DOWN), ("up", UP), ("far_down", FAR_DOWN)):
        rd.map_field("linger.smoke." + name, "smokeHead", cell)
    rd.pos("linger.inert.pos", "inert")
    rd.shot("shot.linger", (0, 2, 30, 20), "blast_linger")
    s.act.place("RM_IgnitionFixture_HarmlessBlast", rd.at(H))
    K.play(s, 300)
    rd.map_field("harmless.notices", "blastNotices")
    rd.map_field("harmless.soot", "sootDepth", (H[0] + 1, H[1]))
    rd.map_field("harmless.smoke", "smokeHead", (H[0] + 1, H[1]))
    rd.map_field("harmless.lit", "blastLitTick", H_FUEL)
    s.act.place("RM_IgnitionFixture_BlastReplay", rd.at((1, 24)))
    K.play(s, 120)
    rd.map_field("replay.notices", "blastNotices")
    rd.read("replay.push", "push", S.comp("RM_CompPushConsumer", "received"))
    s.act.place("RM_IgnitionFixture_HotBlastRadiusSix", rd.at(FRESH))
    K.play(s, 120)
    rd.map_field("fresh.notices", "blastNotices")
    s.act.place("RM_IgnitionFixture_LiquidFlash", rd.at(LIQUID))
    s.act.place("RM_IgnitionFixture_GasFlash", rd.at(GAS))
    s.act.place("RM_IgnitionFixture_InertGasSpark", rd.at(INERT_GAS))
    K.play(s, 300)
    rd.map_field("end.flashes", "flashEvents")
    rd.map_field("end.gas_fuel.lit", "blastLitTick", GAS_FUEL)
    rd.map_field("end.gas_fuel.soot", "sootDepth", GAS_FUEL)
    rd.shot("shot.end", (20, 0, 16, 26), "blast_end")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


# Rows no locked bar needs (live_plan.md, 2026-12-03; recorded on version/polish.md, "record:"): decided but not reported.
DROPPED = frozenset(['smoke_drifts'])


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_door_shut", "the shed's door is shut", lambda o: o is False, "first.door_open")
    R.staged("staged_clean", "before the blast no notice was handled and no soot lies at the read cells",
             lambda n, soot: n == 0 and all(x == 0 for x in soot), "pre.notices", "pre.soot")
    R.check("notice_once", "the hot notice sent twice with one identity is handled once", lambda a, b: b == a + 1,
            "pre.notices", "first.notices")
    R.check("open_fuel_lit", "hot air lit the exposed hay", lambda t: t >= 0, "linger.lit.open")
    R.check("shielded_unlit", "the hay behind the shut door is not lit", lambda t: t == -1, "linger.lit.shed")
    R.check("inert_unlit", "the inert granite stack is not lit", lambda t: t == -1, "linger.lit.inert")
    R.check("soot_reached", "soot lies at the reached open cells east and north and on the non-fuel foil",
            lambda e, n, f: e > 0 and n > 0 and f > 0, "first.soot.east", "first.soot.north", "first.soot.foil")
    R.check("shelter_clean", "no soot and no head-height smoke inside the shut shed", lambda s, m: s == 0 and m == 0,
            "first.soot.shed", "first.smoke.shed")
    R.check("doorway_attenuated", "soot inside the open doorway is less than in open ground at the same distance",
            lambda d, n: d < n, "first.soot.doorway", "first.soot.north")
    R.check("smoke_is_blast", "the smoke beside the blast is blast smoke",
            lambda m: m == S.SMOKE_MATERIAL["Blast"], "first.material")
    R.check("smoke_downwind", "the lingering smoke is denser downwind than upwind", lambda d, u: d > u,
            "linger.smoke.down", "linger.smoke.up")
    R.check("smoke_drifts", "the smoke far downwind is denser at the linger sample than at the first", lambda l, f: l > f,
            "linger.smoke.far_down", "first.smoke.far_down")
    R.check("harmless_no_wake", "the harmless blast leaves no soot, smoke, fire or hot notice",
            lambda n0, n1, s, m, t: n1 == n0 and s == 0 and m == 0 and t == -1,
            "first.notices", "harmless.notices", "harmless.soot", "harmless.smoke", "harmless.lit")
    R.check("replay_no_extra", "the replayed notice adds no handled notice", lambda a, b: b == a,
            "harmless.notices", "replay.notices")
    R.check("fresh_serviced", "a fresh hot notice is handled", lambda a, b: b == a + 1, "replay.notices", "fresh.notices")
    R.check("push_owned", "the push consumer receives the blast's push once, and the replay adds none",
            lambda a, b: a == 1 and b == 1, "first.push", "replay.push")
    R.check("no_throw", "the loose granite stack did not move", lambda a, b: a == b, "pre.inert.pos", "linger.inert.pos")
    R.staged("staged_soot_clean", "before the blast no wall, floor or pawn wears soot",
             lambda lv, ps, a: all(x == 0 for x in lv) and all(x == 0 for x in ps) and a == 0,
             "pre.sootlevel", "pre.pawnsoot", "pre.animal.soot")
    R.check("soot_wall_facing", "the shed wall that faces the blast wears soot", lambda v: v >= 1, "first.sootlevel.wall_facing")
    R.check("soot_wall_far_clean", "the wall shielded inside the shed wears no soot",
            lambda v: v == 0, "first.sootlevel.wall_far")
    R.check("soot_floor", "the built floor beside the blast wears soot", lambda v: v >= 1, "first.sootlevel.floor")
    R.check("soot_on_pawns", "the colonist and the muffalo caught near the blast are sooted",
            lambda a, b: a > 0 and b > 0, "first.pawnsoot.sooted", "first.pawnsoot.animal")
    R.check("soot_far_clean", "the colonist far from every blast is not sooted", lambda v: v == 0, "first.pawnsoot.far")
    R.check("flash_once", "two valid flashes make exactly two flash events", lambda a, b: b == a + 2,
            "pre.flashes", "end.flashes")
    R.check("inert_gas_inert", "the undeclared gas with a spark lights nothing and lays no soot",
            lambda t, s: t == -1 and s == 0, "end.gas_fuel.lit", "end.gas_fuel.soot")
    return [r for r in R.rows if r["id"] not in DROPPED]


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
GOOD = {
    "pre.notices": 0, "pre.flashes": 0, "pre.soot": [0.0] * 5, "pre.inert.pos": (15, 11),
    "first.door_open": False, "first.notices": 1, "first.soot.east": 0.6, "first.soot.north": 0.4, "first.soot.foil": 0.5,
    "first.soot.shed": 0.0, "first.soot.doorway": 0.1, "first.smoke.shed": 0.0, "first.smoke.far_down": 0.0,
    "first.material": 3, "first.push": 1,
    "linger.lit.open": 4100, "linger.lit.shed": -1, "linger.lit.inert": -1, "linger.smoke.down": 0.5,
    "linger.smoke.up": 0.0, "linger.smoke.far_down": 0.2, "linger.inert.pos": (15, 11),
    "harmless.notices": 1, "harmless.soot": 0.0, "harmless.smoke": 0.0, "harmless.lit": -1,
    "replay.notices": 1, "replay.push": 1, "fresh.notices": 2,
    "end.flashes": 2, "end.gas_fuel.lit": -1, "end.gas_fuel.soot": 0.0,
    "pre.sootlevel": [0, 0, 0], "pre.pawnsoot": [0, 0], "pre.animal.soot": 0,
    "first.sootlevel.wall_facing": 2, "first.sootlevel.wall_far": 0, "first.sootlevel.floor": 2,
    "first.sooted.pos": (13, 14), "first.far.pos": (34, 8), "first.animal.pos": (13, 11),
    "first.pawnsoot.sooted": 1, "first.pawnsoot.far": 0, "first.pawnsoot.animal": 1,
}
PLANTS = {
    # no deduplication: the twice-sent notice and the replay are each handled again
    "no_dedup": {"first.notices": 2, "harmless.notices": 2, "replay.notices": 3, "fresh.notices": 4},
    # the blast reaches through the shut door
    "door_leaks": {"linger.lit.shed": 4100, "first.soot.shed": 0.3},
    # an open doorway does not attenuate: soot inside is as heavy as in the open
    "doorway_open_field": {"first.soot.doorway": 0.4},
    # a harmless blast leaves a hot wake
    "harmless_wakes": {"harmless.soot": 0.3, "harmless.smoke": 0.2},
    # the smoke stays put: no downwind drift
    "smoke_static": {"linger.smoke.down": 0.0, "linger.smoke.far_down": 0.0},
    # Ignition throws loose things itself
    "ignition_throws": {"linger.inert.pos": (17, 11)},
    # undeclared gas treated as flammable: the spark flashes it and lights the hay
    "inert_gas_flashes": {"end.flashes": 3, "end.gas_fuel.lit": 5100},
    # inert matter catches: the granite stack lit
    "inert_lit": {"linger.lit.inert": 4100},
    # no soot on things: the facing wall and the floor stay clean (Explosive Knockback 0.2.0's COULD NOT LOOK case)
    "no_thing_soot": {"first.sootlevel.wall_facing": 0, "first.sootlevel.floor": 0},
    # soot passes a wall: the wall shielded inside the shed is sooted
    "soot_through_wall": {"first.sootlevel.wall_far": 1},
    # no pawn soot store: nobody is sooted
    "no_pawn_soot": {"first.pawnsoot.sooted": 0, "first.pawnsoot.animal": 0},
    # soot laid map-wide: the far colonist is sooted too
    "soot_everywhere": {"first.pawnsoot.far": 1},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
