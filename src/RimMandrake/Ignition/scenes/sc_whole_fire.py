"""Ignition scene sc_whole_fire, bar whole_fire: "A player can read a turning fire, pull a crew into clean air and reclaim
supplies after the ash settles."

Staged on soil: a 15 x 15 grass bank (x 4..18, z 4..18) with a two-cell gravel break (x 19..20) and a far grass bank
beyond it (x 21..23); RM_IgnitionFixture_WindScript_TurnNorth (toward +x, toward +z from +1500); a lighter who lights the
bank's west side (RM_LightFire at (5, 11)); a crew of two in the plume east of the break; two matched granite refuges with
a roof each (RM_IgnitionFixture_RoofRoomWhole): refuge A's clean entry is open (door west), refuge B's same entry is shut
(a wall) so its only door is on the far side (the shut-entry control); two matched 5 x 3 grass banks that each take ONE
ember landing at +600 (RM_IgnitionFixture_EmberLandWhole), one soaked (RM_IgnitionFixture_WetFuelWhole, the wet-bank
control); a marked steel stack under a declared ash fall (RM_IgnitionFixture_AshPlumeWhole) north of it; a tar source
(RM_IgnitionFixture_TarSmoke) declared only at +2600, its probe read before and after (the absent-declaration control).
Samples: P1 +1400 (before the turn), O +1800 (the retreat order: vanilla Goto to a cell inside each refuge), the walk
+1860..+2700 every 60 ticks, P2 +2600, T +3000, END +6600 (the ash fall ended at +6000), SW after a sweep (RM_SweepAsh).
Rows (each a clause of the expect or the control):
  ran_east / turned_north      cells burned by P1 lie east of the ignition more than north or south of it; cells first
                               burned between P1 and P2 lie north of the P1 burn more than east of it
  front_continues              the front still has cells at P1 and at P2 (one front, not a restaged one)
  footprint_spent              each cell burned by P1 keeps its burn tick at P2 and at END (no reburn)
  break_holds                  no cell of the far bank burns
  smoke_follows_plume          at P1 the east probes read more smoke than the north probes; at P2 the reverse
  crew_no_collapse_A/B         lastStage < 4 at every sample
  crew_sheltered_A/B           each crew pawn ends inside its refuge and Mobile
  shut_entry_detour            B is seen east of its refuge (the far door) before it is first inside, later than A
  refuge_clear_P1/P2/END       each refuge's interior reads under an eighth of the plume probes' smoke
  ember_dry_lights / ember_wet_holds / wet_bank_unburned   the matched ember lights the dry bank, not the wet one
  no_invented_tar / tar_declared   before its declaration the tar cell has no tar smoke, no burn and no ember; after, tar
  native_loop                  the lighter is still Mobile at END
  mound_marks_payload / sweep_recovers_payload   one mound holds the stack's ThingID; the sweep gives the same stack once
Left out: the reload clauses (the same ember, warning and queued order continuing once across a save and load, and the
reload-versus-no-reload comparison): the scene library's reload verb is not built
(RIMMANDRAKE_BUILD_LOAD_CROSSING_ACT_REBINDS_ALIASES). The alternate order walk (shelter first, then a controlled fire and a
sweep) is a second keeper walk of the same mechanics; its parts are the rows above. Looks are for the fresh judge (shots).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_whole_fire.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_whole_fire.py --plant movingFireEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import whole_reads as W  # noqa: E402

BAR, SCENE, FEATURE = "whole_fire", "sc_whole_fire", "movingFireEnabled"
STATION = dict(size=(40, 30), margin=4)
VANILLA_VERIFIED = {"Wall", "Door", "BlocksGranite", "Steel", "Colonist", "Soil", "Gravel", "Goto"}   # Data/Core XML, 2026-12-02
EIGHTH = 1.0 / 8.0                                  # a player-readable share: an eighth of the plume is clear air


def _rect(x0, x1, z0, z1):
    return [(x, z) for z in range(z0, z1 + 1) for x in range(x0, x1 + 1)]


def _ring(x0, x1, z0, z1):
    return [c for c in _rect(x0, x1, z0, z1) if c[0] in (x0, x1) or c[1] in (z0, z1)]


IGNITE = (5, 11)
BANK, FAR = _rect(4, 18, 4, 18), _rect(21, 23, 4, 18)
EDGE = [(18, z) for z in range(4, 19)]               # the bank's last column before the break
PROBE_E, PROBE_N = [(24, 13), (24, 14), (24, 16)], [(8, 21), (11, 21), (14, 21)]
DOOR_A, SHUT_B, DOOR_B = (26, 21), (26, 7), (32, 7)
WALLS_A = [c for c in _ring(26, 32, 18, 24) if c != DOOR_A]
WALLS_B = [c for c in _ring(26, 32, 4, 10) if c != DOOR_B]   # SHUT_B is one of these: the shut clean entry
IN_A, IN_B = (27, 19, 5, 5), (27, 5, 5, 5)           # the interiors (x, z, w, h)
GO_A, GO_B = (28, 22), (28, 8)
INSIDE = {"A": [(28, 20), (30, 22)], "B": [(28, 6), (30, 8)]}
CREW = {"A": (24, 15), "B": (24, 12)}
WET, DRY = _rect(24, 28, 0, 2), _rect(34, 38, 0, 2)
EMBER_WET, EMBER_DRY = (25, 1), (36, 1)
TAR, TAR_PROBE = (2, 26), (2, 27)
PLUME, PAY = (35, 14), (35, 17)
ANCHORS = {"anchor_a": (0, 29), "anchor_b": (39, 29)}
ORDER_AT, WALK_STEP, WALK_N = 1800, 60, 15


def contract():
    return K.standard_contract("a player reads a turning fire, pulls a crew into clean air and reclaims supplies",
                               sorted(ANCHORS))


def collect(s, rd):
    things = {k: dict(thing="Wall", at=c, stuff="BlocksGranite") for k, c in ANCHORS.items()}
    things.update({
        "grass": dict(thing="Plant_Grass", at=BANK + FAR + WET + DRY),
        "wind": dict(thing="RM_IgnitionFixture_WindScript_TurnNorth", at=(1, 1)),
        "walls_a": dict(thing="Wall", at=WALLS_A, stuff="BlocksGranite"),
        "walls_b": dict(thing="Wall", at=WALLS_B, stuff="BlocksGranite"),
        "door_a": dict(thing="Door", at=DOOR_A, stuff="BlocksGranite"),
        "door_b": dict(thing="Door", at=DOOR_B, stuff="BlocksGranite"),
        "roof_a": dict(thing="RM_IgnitionFixture_RoofRoomWhole", at=(29, 21)),
        "roof_b": dict(thing="RM_IgnitionFixture_RoofRoomWhole", at=(29, 7)),
        "wet": dict(thing="RM_IgnitionFixture_WetFuelWhole", at=(26, 1)),
        "ember_wet": dict(thing="RM_IgnitionFixture_EmberLandWhole", at=EMBER_WET),
        "ember_dry": dict(thing="RM_IgnitionFixture_EmberLandWhole", at=EMBER_DRY),
        "plume": dict(thing="RM_IgnitionFixture_AshPlumeWhole", at=PLUME),
        "pay": dict(thing="Steel", at=PAY),
    })
    cast = s.stage(station=STATION, things=things,
                   cast={"lighter": dict(kind="Colonist", at=(2, 11)), "crewA": dict(kind="Colonist", at=CREW["A"]),
                         "crewB": dict(kind="Colonist", at=CREW["B"])},
                   terrain={"soil": dict(rect=(0, 0, 40, 30), terrain="Soil"),
                            "break": dict(rect=(19, 4, 2, 15), terrain="Gravel")})
    f = W.Frame(cast, "anchor_a", ANCHORS["anchor_a"])
    rd.read("t0.pay.id", "pay", "thingIDNumber")
    rd.read("t0.pay.count", "pay", "stackCount")
    s.act.job("lighter", "RM_LightFire", cell=f.at(IGNITE))

    def air(ph):
        W.cells_at(rd, ph + ".probeE", "smokeHead", f, PROBE_E)
        W.cells_at(rd, ph + ".probeN", "smokeHead", f, PROBE_N)
        for k in ("A", "B"):
            W.cells_at(rd, "%s.in%s" % (ph, k), "smokeHead", f, INSIDE[k])

    def crew(ph):
        for k in ("A", "B"):
            rd.read("%s.%s.stage" % (ph, k), "crew" + k, "comp<RM_CompBreathingWatch>.lastStage")

    K.play(s, 1400)
    W.cells_at(rd, "P1.bank", "burnedTick", f, BANK)
    rd.map_field("P1.front", "frontCellCount")
    air("P1")
    crew("P1")
    W.field_at(rd, "P1.emberDry", "emberLitTick", f, EMBER_DRY)
    W.field_at(rd, "P1.emberWet", "emberLitTick", f, EMBER_WET)
    rd.shot("shot.P1", f.rect((0, 0), w=40, h=30), "whole_fire_P1_east")
    K.play(s, ORDER_AT - 1400)
    crew("O")
    for k in ("A", "B"):
        rd.read("O.%s.dose" % k, "crew" + k, "comp<RM_CompBreathingWatch>.dose")
    s.act.job("crewA", "Goto", cell=f.at(GO_A))
    s.act.job("crewB", "Goto", cell=f.at(GO_B))
    t = ORDER_AT
    for i in range(WALK_N):
        K.play(s, WALK_STEP)
        t += WALK_STEP
        for k in ("A", "B"):
            W.pos(rd, "W%02d.%s.pos" % (i, k), f, "crew" + k)
        crew("W%02d" % i)
        if t == 2400:
            rd.shot("shot.walk", f.rect((20, 0), w=20, h=30), "whole_fire_retreat")
    K.play(s, 2600 - t)
    W.cells_at(rd, "P2.bank", "burnedTick", f, BANK)
    rd.map_field("P2.front", "frontCellCount")
    air("P2")
    W.field_at(rd, "pre.tar.mat", "smokeMaterial", f, TAR_PROBE)
    W.field_at(rd, "pre.tar.burn", "burnedTick", f, TAR)
    W.field_at(rd, "pre.tar.ember", "emberLitTick", f, TAR)
    rd.shot("shot.P2", f.rect((0, 0), w=40, h=30), "whole_fire_P2_turned")
    s.act.place("RM_IgnitionFixture_TarSmoke", f.at(TAR))
    K.play(s, 400)
    W.field_at(rd, "T.tar.mat", "smokeMaterial", f, TAR_PROBE)
    air("T")
    crew("T")
    K.play(s, 3600)
    W.cells_at(rd, "END.bank", "burnedTick", f, BANK)
    W.cells_at(rd, "END.far", "burnedTick", f, FAR)
    W.cells_at(rd, "END.edge", "burnedTick", f, EDGE)
    W.cells_at(rd, "END.wet", "burnedTick", f, WET)
    W.cells_at(rd, "END.dry", "burnedTick", f, DRY)
    W.cells_at(rd, "END.inA", "smokeHead", f, INSIDE["A"])
    W.cells_at(rd, "END.inB", "smokeHead", f, INSIDE["B"])
    crew("END")
    for k in ("A", "B"):
        W.pos(rd, "END.%s.pos" % k, f, "crew" + k)
        rd.read("END.%s.health" % k, "crew" + k, "health.healthState")
    rd.read("END.lighter.health", "lighter", "health.healthState")
    W.things(s, rd, "END.pay.loose", f, PAY, "Steel", 1)
    W.mound(s, rd, "END.pay", f, PAY)
    rd.shot("shot.END", f.rect((0, 0), w=40, h=30), "whole_fire_END_settled")
    s.act.job("lighter", "RM_SweepAsh", cell=f.at(PAY))
    K.play(s, 1200)
    W.things(s, rd, "SW.pay.loose", f, PAY, "Steel", 1)
    W.mound(s, rd, "SW.pay", f, PAY)
    rd.read("SW.pay.count", "pay", "stackCount")
    rd.shot("shot.SW", f.rect((30, 12), w=10, h=10), "whole_fire_reclaimed")
    K.final_run(s, contract())


# ---------------------------------------------------------------- the pure half
def _burned(v):
    return [c for c, t in zip(BANK, v) if t is not None and t >= 0]


def _centre(cells):
    return (K.mean([c[0] for c in cells]), K.mean([c[1] for c in cells])) if cells else None


def _ran_east(p1):
    b = _burned(p1)
    c = _centre(b)
    return bool(b) and c[0] - IGNITE[0] > abs(c[1] - IGNITE[1])


def _turned_north(p1, p2):
    old = set(_burned(p1))
    new = [c for c in _burned(p2) if c not in old]
    if not old or not new:
        return False
    c0, c1 = _centre(list(old)), _centre(new)
    return c1[1] - c0[1] > abs(c1[0] - c0[0])


def _kept(p1, later):
    return all(later[i] == t for i, t in enumerate(p1) if t is not None and t >= 0)


def _first_in(rd_pos, box):
    for i, p in enumerate(rd_pos):
        if W.inside(_cell(p), box):
            return i
    return None


def _cell(p):
    return tuple(p) if isinstance(p, (list, tuple)) and len(p) == 2 else None


def _walk(k):
    return ["W%02d.%s.pos" % (i, k) for i in range(WALK_N)]


def _stages(k):
    return ["%s.%s.stage" % (ph, k) for ph in ["P1", "O"] + ["W%02d" % i for i in range(WALK_N)] + ["T", "END"]]


def _detour(*v):
    a, b = v[:WALK_N], v[WALK_N:]
    ia, ib = _first_in(a, IN_A), _first_in(b, IN_B)
    if ia is None or ib is None or ib <= ia:
        return False
    return any(_cell(p) is not None and _cell(p)[0] >= DOOR_B[0] for p in b[:ib])


def _clear(n, a, b):
    return all(x < EIGHTH * K.mean(n) for x in list(a) + list(b))


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_payload", "the marked stack is there with its count", lambda c: c > 0, "t0.pay.count")
    R.staged("staged_exposed", "the crew is really exposed when the order is given (lung dose above 0 for both, O)",
             lambda a, b: a > 0 and b > 0, "O.A.dose", "O.B.dose")
    R.staged("staged_front_at_break", "the fire reached the break (a cell of the bank's last column burned by END)",
             lambda e: any(t >= 0 for t in e), "END.edge")
    R.check("ran_east", "before the turn the burn lies east of the ignition more than north or south of it (P1)",
            _ran_east, "P1.bank")
    R.check("turned_north", "after the turn the newly burned cells lie north of the earlier burn more than east of it (P2)",
            _turned_north, "P1.bank", "P2.bank")
    R.check("front_continues", "the same front still has cells at P1 and P2", lambda a, b: a > 0 and b > 0,
            "P1.front", "P2.front")
    R.check("footprint_spent", "every cell burned by P1 keeps its burn tick at P2 and END (the spent footprint does not "
            "reburn)", lambda p1, p2, e: _kept(p1, p2) and _kept(p1, e), "P1.bank", "P2.bank", "END.bank")
    R.check("break_holds", "the break holds: no cell of the far bank burns (END)", lambda v: all(t < 0 for t in v), "END.far")
    R.check("smoke_follows_P1", "before the turn the east probes read more smoke than the north probes (P1)",
            lambda e, n: K.mean(e) > K.mean(n), "P1.probeE", "P1.probeN")
    R.check("smoke_follows_P2", "after the turn the north probes read more smoke than the east probes (P2)",
            lambda e, n: K.mean(n) > K.mean(e), "P2.probeE", "P2.probeN")
    for k in ("A", "B"):
        R.check("crew_no_collapse_" + k, "crew %s never collapses (lastStage below 4 at every sample)" % k,
                lambda *v: all(x < 4 for x in v), *_stages(k))
        R.check("crew_sheltered_" + k, "crew %s ends inside its refuge and Mobile (END)" % k,
                lambda p, h, box=(IN_A if k == "A" else IN_B): W.inside(_cell(p), box) and h == "Mobile",
                "END.%s.pos" % k, "END.%s.health" % k)
    R.check("shut_entry_detour", "with its clean entry shut, B reaches the refuge through its far door: seen east of the "
            "refuge before it is first inside, and later than A", _detour, *(_walk("A") + _walk("B")))
    for ph in ("P1", "P2", "T"):
        R.check("refuge_clear_" + ph, "both refuges read under an eighth of the plume probes' mean smoke inside (%s)" % ph,
                _clear, ph + (".probeE" if ph == "P1" else ".probeN"), ph + ".inA", ph + ".inB")
    R.check("refuge_clear_END", "both refuges still read under an eighth of the plume's smoke at P2 (END)",
            _clear, "P2.probeN", "END.inA", "END.inB")
    R.check("ember_dry_lights", "the ember landing lights the dry bank (P1) and the dry bank burns (END)",
            lambda e, d: e >= 0 and any(t >= 0 for t in d), "P1.emberDry", "END.dry")
    R.check("ember_wet_holds", "the matched ember landing does not light the wet bank (P1)", lambda e: e < 0, "P1.emberWet")
    R.check("wet_bank_unburned", "no cell of the wet bank burns (END)", lambda v: all(t < 0 for t in v), "END.wet")
    R.check("no_invented_tar", "before its declaration the tar cell has no tar smoke, no burn and no ember",
            lambda m, b, e: m != 1 and b < 0 and e < 0, "pre.tar.mat", "pre.tar.burn", "pre.tar.ember")
    R.check("tar_declared", "once declared, the tar source's smoke reads as tar (T)", lambda m: m == 1, "T.tar.mat")
    R.check("native_loop", "the lighter is still Mobile after the fire (END)", lambda h: h == "Mobile", "END.lighter.health")
    R.check("mound_marks_payload", "one mound marks the marked stack: its payloadIds hold the ThingID, the stack is off the "
            "map (END)", lambda n, ids, loose, t: len(n) == 1 and t in W.nums(ids) and W.nums(loose) == [],
            "END.pay.mounds", "END.pay.payload", "END.pay.loose", "t0.pay.id")
    R.check("sweep_recovers_payload", "the sweep recovers the same stack once with the same count, and no mound (SW)",
            lambda n, loose, c, t, c0: len(n) == 0 and W.nums(loose) == [t] and c == c0,
            "SW.pay.mounds", "SW.pay.loose", "SW.pay.count", "t0.pay.id", "t0.pay.count")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _bank(burn):
    return [burn.get(c, -1) for c in BANK]


def _good():
    p1 = {c: 600 + 20 * (c[0] - 5) for c in _rect(5, 14, 9, 13)}
    p2 = dict(p1)
    p2.update({c: 1700 + 20 * (c[1] - 14) for c in _rect(5, 14, 14, 18)})
    end = dict(p2)
    end.update({c: 3000 for c in _rect(15, 18, 9, 18)})
    g = {"t0.pay.id": 4242, "t0.pay.count": 75, "P1.bank": _bank(p1), "P2.bank": _bank(p2), "END.bank": _bank(end),
         "P1.front": 30, "P2.front": 24, "O.A.dose": 0.3, "O.B.dose": 0.25,
         "P1.probeE": [0.6, 0.5, 0.4], "P1.probeN": [0.05, 0.04, 0.03], "P2.probeE": [0.1, 0.1, 0.05],
         "P2.probeN": [0.7, 0.6, 0.5], "T.probeE": [0.1, 0.1, 0.05], "T.probeN": [0.6, 0.6, 0.5],
         "P1.emberDry": 650, "P1.emberWet": -1, "END.far": [-1] * len(FAR), "END.edge": [3000] * len(EDGE),
         "END.wet": [-1] * len(WET), "END.dry": [700] * len(DRY), "pre.tar.mat": 0, "pre.tar.burn": -1,
         "pre.tar.ember": -1, "T.tar.mat": 1, "END.lighter.health": "Mobile",
         "END.pay.mounds": ["thing:RM_AshMound9000"], "END.pay.payload": ["Steel4242"], "END.pay.loose": [],
         "SW.pay.mounds": [], "SW.pay.payload": [], "SW.pay.loose": ["thing:Steel4242"], "SW.pay.count": 75}
    for ph in ("P1", "P2", "T"):
        g[ph + ".inA"], g[ph + ".inB"] = [0.0, 0.0], [0.0, 0.01]
    g["END.inA"], g["END.inB"] = [0.0, 0.0], [0.0, 0.0]
    walk_a = [(25, 17), (25, 20), (27, 21), (28, 22)] + [(28, 22)] * (WALK_N - 4)
    walk_b = [(25, 11), (29, 11), (33, 11), (33, 8), (31, 7), (28, 8)] + [(28, 8)] * (WALK_N - 6)
    for i in range(WALK_N):
        g["W%02d.A.pos" % i], g["W%02d.B.pos" % i] = list(walk_a[i]), list(walk_b[i])
    for k in ("A", "B"):
        for key in _stages(k):
            g[key] = 1
        g["END.%s.pos" % k] = list(GO_A if k == "A" else GO_B)
        g["END.%s.health" % k] = "Mobile"
    for k in ("shot.P1", "shot.walk", "shot.P2", "shot.END", "shot.SW"):
        g[k] = "fake.png"
    return g


GOOD = _good()
_g = GOOD
PLANTS = {
    # a prescripted front: it keeps running east after the wind turned north
    "prescripted_front": {"P2.bank": [t if t >= 0 or c not in _rect(15, 18, 9, 13) else 1700
                                      for c, t in zip(BANK, _g["P1.bank"])]},
    # the fire jumps the prepared break into the far bank
    "break_jumped": {"END.far": [3200] + [-1] * (len(FAR) - 1)},
    # the clean-looking refuge fills with the plume's smoke
    "smoke_in_refuge": {"T.inA": [0.4, 0.5]},
    # the retreat is too slow: B collapses on the detour
    "crew_collapsed": {"W03.B.stage": 4},
    # the shut entry is walked through: B is inside as soon as A, never seen at the far door
    "shut_door_ignored": {"W%02d.B.pos" % i: [28, 8] for i in range(WALK_N)},
    # the matched ember lights the soaked bank anyway
    "wet_bank_lit": {"P1.emberWet": 640, "END.wet": [700] * len(WET)},
    # the spent footprint reburns (a restaged front)
    "footprint_reburns": {"END.bank": [t if t < 0 else t + 4000 for t in _g["END.bank"]]},
    # tar smoke appears before anything declared it
    "invented_tar": {"pre.tar.mat": 1},
    # the sweep spawns a replacement stack instead of the buried one
    "replacement_payload": {"SW.pay.loose": ["thing:Steel5555"]},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
