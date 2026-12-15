"""Ignition scene sc_shelter, bar shelter: a roofed clean closed room stays clear, a closed source room fills roof-first, a
clean exterior door clears an ordinary hearth, denser outside air at the door does not, a dirtier hearth vents through a
working chimney and through a working smoke hole, and an open door admits an outside plume while the shut twin stays clear.

Staged: eight matched granite rooms (5 x 5 inside, roofed by RM_IgnitionFixture_RoofFiveSquare because the scene library has no
roof verb), true calm (RM_IgnitionFixture_WindScript_Calm). South row, doors onto clean air: C a campfire with its door
open; F a dirtier hearth (RM_IgnitionFixture_TarSmoke) with its door open; G as F plus an RM_Chimney; H as F plus an
RM_SmokeHole. North row, doors onto the outside held banks (RM_IgnitionFixture_SmokeBank, 3 x 3 in front of the door): E a
campfire with its door open into four banks (E_DENSE); I clean, no emitter, door open into the bank; J clean, no emitter, door shut
before the same bank; D a campfire with its door shut and nothing outside. A door is held open by a colonist ordered to
Goto the door cell and then to Wait there, re-ordered every 300 ticks (no act opens a door); the kernel's portShare at the door cell is the staging
read. Samples at +150, +1200 and +3000. Rows:
  staged_*              roofs laid; campfires fuelled; tar burning in F, G, H; held doors open and shut doors shut;
                        chimney and smoke hole are ports; the outside banks stand and C's outside is clean; F (tar, door
                        only) is smokier than C at +3000 (the dirtier hearth really cannot clear with the door alone)
  clean_room_clear      J stays clear at head height (+1200, +3000) and its breathing read at the door is 0
  source_fills_roof_first  D's roof layer holds more smoke than its head height at +150
  roof_lets_fill        D's head height rises from +150 to +3000 (a roof never blocks an internal source)
  door_clears_ordinary  C's head height at +3000 is under half of D's (the open door clears; half is this scene's choice
                        of a difference a player sees)
  shut_trapped          D (the only port shut) holds more head-height smoke than C
  dense_door_no_clear   E (same hearth, same door, four banks outside) holds at least twice C: a dense doorway is not a
                        clean outlet
  chimney_vents         G's head height at +3000 is under half of F's
  hole_vents            H's head height at +3000 is under half of F's
  admit_front           I's cell at the door reads smoke at +1200 and at least as much as its far cell (a front from the
                        door)
  admit_breath          I's breathing read at the door cell is positive at +1200
  admit_rises           I's head height at the room's middle rises from +150 to +3000
Left to the judge's look: the indoor visible front in the pictures.

    Staged in the bay of its scenario (dn_calm_air) on Ignition's quiet range by scenes/range_scenes.py; run it with
    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene <its scenario>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "shelter", "sc_shelter", "smokeAndVentilationEnabled"
STATION = dict(size=(40, 26), margin=4)
VANILLA_VERIFIED = {"Wall", "BlocksGranite", "Door", "Steel", "Colonist"}
# room: (west wall x, row) ; row "S" walls z 4..10 door on z 4 ; row "N" walls z 14..20 door on z 20
ROOMS = {"C": (1, "S"), "F": (11, "S"), "G": (21, "S"), "H": (31, "S"),
         "E": (1, "N"), "I": (11, "N"), "J": (21, "N"), "D": (31, "N")}
HEARTH = {"C": "Campfire", "E": "Campfire", "D": "Campfire",
          "F": "RM_IgnitionFixture_TarSmoke", "G": "RM_IgnitionFixture_TarSmoke", "H": "RM_IgnitionFixture_TarSmoke"}
OPEN = ("C", "E", "F", "G", "H", "I")
SHUT = ("D", "J")
BANKED = ("E", "I", "J")
VENT = {"G": "RM_Chimney", "H": "RM_SmokeHole"}
# The dirtier hearth burns TAR_SOURCES tar fixtures, so F, G and H emit at least twice a campfire, the ratio the scene was
# designed on (tar 0.6 against a campfire's 0.30 per air step). e18047bb2f raised the campfire to 0.95 (Game/Air.cs
# CampfireSmokePerStep, fireSize 1), and one tar fixture (0.6) then read cleaner than the campfire room: staged_dirtier
# INVALID [0.137, 0.217] in the sitting of 2026-12-14. selftest_shelter_dirtier_hearth.py re-derives the count from both
# sources and goes red when either changes past it.
TAR_SOURCES = 4
# E's doorway is the "denser bank" of the bar: one SmokeBank (0.6 per step) laid less smoke at E's door front than C's own
# campfire vents (outside C 0.477 against I's lone bank 0.376), and E cleared like C (0.276 against 0.218; judge of
# 2026-12-15). Four banks over E's door front emit 2.4, past twice the campfire (0.95); I and J keep the one shared bank.
# selftest_shelter_dirtier_hearth.py re-derives the count from both sources.
E_DENSE = ((-1, 0), (1, 0), (0, -1))     # beside and before E's bank cell, each 3 x 3 bank covering the door front
TIMES = (("tE", 150), ("t1", 1200), ("t2", 3000))
HOLD_EVERY, HOLD_WALK = 300, 90          # the keepers are walked back onto their doors every 300 ticks


def _geo(r):
    bx, row = ROOMS[r]
    wz = 4 if row == "S" else 14                       # south wall z
    door = (bx + 3, wz if row == "S" else wz + 6)
    inside = (door[0], door[1] + 1) if row == "S" else (door[0], door[1] - 1)
    far = (door[0], wz + 5) if row == "S" else (door[0], wz + 1)
    outside = (door[0], 2) if row == "S" else (door[0], 22)
    return dict(bx=bx, wz=wz, door=door, inside=inside, far=far, outside=outside, centre=(bx + 2, wz + 3),
                hearth=(bx + 3, wz + 3), vent=(bx + 4, wz + 3), corner=(bx + 1, wz + 1),
                tar_more=[(bx + 2, wz + 5) if row == "S" else (bx + 2, wz + 1), (bx + 3, wz + 5) if row == "S" else (bx + 3, wz + 1),
                          (bx + 4, wz + 5) if row == "S" else (bx + 4, wz + 1)])


def _stage():
    th, cast = {}, {}
    for r in ROOMS:
        g = _geo(r)
        for x in range(g["bx"], g["bx"] + 7):
            for z in range(g["wz"], g["wz"] + 7):
                if (x in (g["bx"], g["bx"] + 6) or z in (g["wz"], g["wz"] + 6)) and (x, z) != g["door"]:
                    th["w_%d_%d" % (x, z)] = dict(thing="Wall", at=(x, z), stuff="BlocksGranite")
        th[r + "_door"] = dict(thing="Door", at=g["door"], stuff="Steel")
        th[r + "_roof"] = dict(thing="RM_IgnitionFixture_RoofFiveSquare", at=g["corner"])
        if r in HEARTH:
            th[r + "_hearth"] = dict(thing=HEARTH[r], at=g["hearth"])
            if HEARTH[r] == "RM_IgnitionFixture_TarSmoke":   # the back row of the room, away from the door and its keeper
                th[r + "_tar_more"] = dict(thing=HEARTH[r], at=g["tar_more"][:TAR_SOURCES - 1])
        if r in VENT:
            th[r + "_vent"] = dict(thing=VENT[r], at=g["vent"])
        if r in BANKED:
            th[r + "_bank"] = dict(thing="RM_IgnitionFixture_SmokeBank", at=g["outside"])
            if r == "E":
                th[r + "_bank_more"] = dict(thing="RM_IgnitionFixture_SmokeBank",
                                            at=[(g["outside"][0] + dx, g["outside"][1] + dz) for dx, dz in E_DENSE])
        if r in OPEN:
            cast[r + "_keeper"] = dict(kind="Colonist", at=g["inside"], faction="player")
    th["calm"] = dict(thing="RM_IgnitionFixture_WindScript_Calm", at=(0, 12))
    return th, cast


ANCHORS = ["w_1_4", "w_37_4", "w_1_20", "w_37_20"]


def contract():
    return K.standard_contract("roofed rooms keep, fill, clear and vent smoke by their real ports", ANCHORS, ticks=60)


def _at_door(rd, r):
    got = rd.pos("%s.hold_at" % r, r + "_keeper")
    return got.get("state") == K.OK and tuple(got.get("v") or ()) == tuple(_geo(r)["door"])


def _hold(s, rd, done, until):
    """Play to `until`, walking every door keeper that stands off its door back onto it and holding it there with Wait,
    every HOLD_EVERY ticks. -> the tick reached.
    (repair 2026-12-03: keepers ordered once stood off their doors at +1200 -- C, E, G, I -- and those doors read shut;
    repair 2026-12-03, b8: a Wait given 30 ticks after the Goto caught F, G and H one cell off their doors, still
    waiting for the door to open, and held them there: now only a keeper ON its door is given the Wait.)"""
    while done < until:
        for r in OPEN:
            if not _at_door(rd, r):
                s.act.job(r + "_keeper", "Goto", cell=rd.at(_geo(r)["door"]))
        step = min(HOLD_WALK, until - done)
        K.play(s, step)
        done += step
        for r in OPEN:
            if _at_door(rd, r):
                s.act.job(r + "_keeper", "Wait", cell=rd.at(_geo(r)["door"]))
        step = min(HOLD_EVERY - HOLD_WALK, until - done)
        if step > 0:
            K.play(s, step)
            done += step
    return done


def stage_trial(s, rd):
    th, cast = _stage()
    K.stage(s, rd, station=STATION, things=th, cast=cast)


def read_trial(s, rd):
    done = _hold(s, rd, 0, 120)
    for r in ROOMS:
        rd.read("%s.roof" % r, r + "_roof", S.comp("RM_CompAirFixture", "applied"))
    for r in ("C", "E", "D"):
        rd.read("%s.fuel" % r, r + "_hearth", "comp<CompRefuelable>.fuel")
    for t, at in TIMES:
        done = _hold(s, rd, done, at)
        for r in ROOMS:
            g = _geo(r)
            rd.map_field("%s.%s.head" % (r, t), "smokeHead", g["centre"])
            rd.map_field("%s.%s.roofl" % (r, t), "smokeRoofLayer", g["centre"])
            if t != "tE":
                rd.map_field("%s.%s.port" % (r, t), "portShare", g["door"])
        if t == "t1":
            for r in OPEN:   # diagnostic, no row: where each door keeper is and what it does (a keeper that left)
                rd.read("%s.keeper_job" % r, r + "_keeper", "jobs.curJob.def.defName")
                rd.read("%s.keeper_forced" % r, r + "_keeper", "jobs.curJob.playerForced")
                rd.read("%s.keeper_avoid" % r, r + "_keeper", S.comp(S.BREATH, "lastAvoidTick"))
                rd.pos("%s.keeper_at" % r, r + "_keeper")
            for r in ("F", "G", "H"):
                rd.map_field("%s.material" % r, "smokeMaterial", _geo(r)["hearth"])
            for r in VENT:
                rd.map_field("%s.vent_port" % r, "portShare", _geo(r)["vent"])
            rd.read("E.bank_applied", "E_bank", S.comp("RM_CompAirFixture", "applied"))
            for r in BANKED + ("C",):
                rd.map_field("%s.outside" % r, "smokeHead", _geo(r)["outside"])
            rd.map_field("I.t1.near", "smokeHead", _geo("I")["inside"])
            rd.map_field("I.t1.far", "smokeHead", _geo("I")["far"])
            rd.map_field("I.t1.near_hazard", "hazardHead", _geo("I")["inside"])
        if t == "t2":
            rd.map_field("J.t2.near", "smokeHead", _geo("J")["inside"])
            rd.map_field("J.t2.near_hazard", "hazardHead", _geo("J")["inside"])
        rd.shot("shot." + t, (0, 0, 40, 26), "shelter_" + t)
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_roofs", "every room's roof was laid", lambda *a: all(x is True for x in a), *["%s.roof" % r for r in ROOMS])
    R.staged("staged_fuel", "the three campfires have fuel", lambda *f: all(x > 0 for x in f), "C.fuel", "E.fuel", "D.fuel")
    R.staged("staged_tar", "the dirtier hearths burn tar (smoke material Tar at the hearth)",
             lambda *m: all(x == S.SMOKE_MATERIAL["Tar"] for x in m), "F.material", "G.material", "H.material")
    R.staged("staged_doors_open", "every held door is an open port at +1200 and +3000",
             lambda *p: all(x > 0 for x in p), *["%s.%s.port" % (r, t) for r in OPEN for t in ("t1", "t2")])
    R.staged("staged_doors_shut", "the shut doors are shut ports at +1200 and +3000",
             lambda *p: all(x == 0 for x in p), *["%s.%s.port" % (r, t) for r in SHUT for t in ("t1", "t2")])
    R.staged("staged_vents_are_ports", "the chimney and the smoke hole are room ports",
             lambda a, b: a > 0 and b > 0, "G.vent_port", "H.vent_port")
    # C's outside carries C's own vented smoke (an open door is an outlet; repair 2026-12-03: a strict 0 read C's own vent
    # as a staging fault). The rows read C's outside only against E's (dense_door_no_clear: the same hearth and door onto
    # denser air); I and J need their bank to stand. Repair 2026-12-15: "cleaner than each bank" was stronger than any row
    # needs, and a campfire at 0.95 per step vents 0.477 against a lone bank's 0.380 (sitting of 2026-12-14).
    R.staged("staged_outside", "the outside banks stand before E, I and J, and C's outside is cleaner than E's",
             lambda applied, e, i, j, c: applied is True and e > 0 and i > 0 and j > 0 and c < e,
             "E.bank_applied", "E.outside", "I.outside", "J.outside", "C.outside")
    R.staged("staged_dirtier", "the tar room with its door alone is smokier than the campfire room with its door (dirtier)",
             lambda f, c: f > c, "F.t2.head", "C.t2.head")
    R.check("clean_room_clear", "the clean shut room J stays clear at head height and reads no breathing hazard at its door",
            lambda a, b, n, h: a == 0 and b == 0 and n == 0 and h == 0, "J.t1.head", "J.t2.head", "J.t2.near", "J.t2.near_hazard")
    R.check("source_fills_roof_first", "the closed source room D holds more smoke under its roof than at head height at +150",
            lambda roof, head: roof > head, "D.tE.roofl", "D.tE.head")
    R.check("roof_lets_fill", "D's head-height smoke rises from +150 to +3000 (the roof never blocks an internal source)",
            lambda a, b: b > a, "D.tE.head", "D.t2.head")
    R.check("door_clears_ordinary", "the open clean door clears the campfire room C to under half of the shut room D",
            lambda c, d: c < d / 2.0, "C.t2.head", "D.t2.head")
    R.check("shut_trapped", "with its only port shut, D holds more head-height smoke than the open room C",
            lambda d, c: d > c, "D.t2.head", "C.t2.head")
    R.check("dense_door_no_clear", "the same hearth and door onto a dense bank (E) hold at least twice the smoke of C's door "
            "onto clean air (the scene's half, turned around: a difference a player sees)",
            lambda e, c: e >= 2.0 * c, "E.t2.head", "C.t2.head")
    R.check("chimney_vents", "the working chimney clears the tar room G to under half of the door-only tar room F",
            lambda g, f: g < f / 2.0, "G.t2.head", "F.t2.head")
    R.check("hole_vents", "the working smoke hole clears the tar room H to under half of the door-only tar room F",
            lambda h, f: h < f / 2.0, "H.t2.head", "F.t2.head")
    R.check("admit_front", "the open door admits the outside plume into I: smoke at the door cell, at least as much as far in",
            lambda n, f: n > 0 and n >= f, "I.t1.near", "I.t1.far")
    R.check("admit_breath", "I's breathing-height read at the door cell is positive", lambda h: h > 0, "I.t1.near_hazard")
    R.check("admit_rises", "I's head-height smoke in the middle rises from +150 to +3000", lambda a, b: b > a,
            "I.tE.head", "I.t2.head")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    g = {}
    head = {"C": (0.05, 0.1, 0.1), "F": (0.2, 0.8, 0.9), "G": (0.1, 0.2, 0.2), "H": (0.1, 0.25, 0.3),
            "E": (0.1, 0.5, 0.6), "I": (0.0, 0.3, 0.4), "J": (0.0, 0.0, 0.0), "D": (0.05, 0.6, 0.9)}
    for r, (a, b, c) in head.items():
        for t, v in zip(("tE", "t1", "t2"), (a, b, c)):
            g["%s.%s.head" % (r, t)] = v
            g["%s.%s.roofl" % (r, t)] = v * 2 if r != "J" else 0.0
            if t != "tE":
                g["%s.%s.port" % (r, t)] = 1.0 if r in OPEN else 0.0
        g["%s.roof" % r] = True
    g.update({"C.fuel": 30.0, "E.fuel": 30.0, "D.fuel": 30.0, "F.material": 1, "G.material": 1, "H.material": 1,
              "G.vent_port": 0.5, "H.vent_port": 0.4, "E.outside": 0.8, "I.outside": 0.8, "J.outside": 0.8,
              "E.bank_applied": True, "C.outside": 0.0, "I.t1.near": 0.5, "I.t1.far": 0.2, "I.t1.near_hazard": 0.3, "J.t2.near": 0.0,
              "J.t2.near_hazard": 0.0})
    return g


GOOD = _good()
PLANTS = {
    # a roof that prevents smoke from internal sources: the closed source room never fills
    "roof_blocks_source": {"D.tE.roofl": 0.0, "D.tE.head": 0.0, "D.t2.head": 0.0},
    # a door that clears irrespective of outside air: the dense doorway clears like the clean one
    "door_ignores_outside": {"E.t2.head": 0.1},
    # a decorative chimney that never vents
    "chimney_decorative": {"G.t2.head": 0.9},
    # a decorative smoke hole that never vents
    "hole_decorative": {"H.t2.head": 0.85},
    # a leaky shut room: the clean sealed room fills from the bank outside
    "shut_room_leaks": {"J.t2.head": 0.2, "J.t2.near": 0.3, "J.t2.near_hazard": 0.2},
    # smoke fills floor-first (no stratification under the roof)
    "fills_floor_first": {"D.tE.roofl": 0.01},
    # the open door admits nothing (the outside plume never enters)
    "door_admits_nothing": {"I.t1.near": 0.0, "I.t1.near_hazard": 0.0, "I.t2.head": 0.0},
}
