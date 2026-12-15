"""Ignition scene sc_foam_path_through_fire, bar foam_path_through_fire: "A colonist who carries the firefoam sprayer
into a live fire on an ordered job foams a way through, does the job and comes back unburned. The player can switch the
automatic foam off and still aim the sprayer by hand."

Staged on ordinary Soil with no Pyrelands item: a colonist `carrier` starts at START, equips RM_IgnitionFirefoamSprayer,
and is ordered to walk through a burning grass line across (10, 8) to GOAL (15, 8) and back to START (3, 8). A granite enclosure prevents walking around the fire line.
Rows:
  staged_equipped        carrier equipped RM_IgnitionFirefoamSprayer before entering the fire
  foamed_path            automatic foam fired (foamCastsStarted increased) and Filth_FireFoam landed on the fire line
  reached_and_returned   carrier reached GOAL across the fire line and returned to START
  unburned               carrier came back with full health (no burn injury)

    Staged in the bay of its scenario (dn_fire_rules) on Ignition's quiet range by scenes/range_scenes.py; run it with
    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene <its scenario>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import whole_reads as W  # noqa: E402

BAR, SCENE, FEATURE = "foam_path_through_fire", "sc_foam_path_through_fire", "foamPathEnabled"
STATION = dict(size=(20, 16), margin=4)
VANILLA_VERIFIED = {"Colonist", "Soil", "Plant_Grass", "Fire", "Filth_FireFoam", "Steel", "Equip", "Goto", "Wait", "Wall", "BlocksGranite"}
START = (3, 8)
SPRAYER = (4, 8)
FIRE_LINE = [(10, 7), (10, 8), (10, 9)]
GRASS = [(x, z) for x in range(8, 13) for z in range(7, 10)]
GOAL = (15, 8)
WALLS = [(x, z) for x in range(19) for z in range(6, 11)
         if x in (0, 18) or z in (6, 10)]
ARRIVAL_POLL, LEG_LIMIT = 30, 900


def contract():
    return K.standard_contract("sprayer carrier foams a way through live fire to do an ordered job and returns unburned",
                               ["carrier"])


def stage_trial(s, rd):
    things = {
        "sprayer": dict(thing="RM_IgnitionFirefoamSprayer", at=SPRAYER),
        "goal_steel": dict(thing="Steel", at=GOAL),
        "walls": dict(thing="Wall", stuff="BlocksGranite", at=WALLS),
        "grass": dict(thing="Plant_Grass", at=GRASS),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=(10, 8)),
    }
    K.stage(s, rd, station=STATION, things=things,
            cast={"carrier": dict(kind="Colonist", at=START)},
            terrain={"soil": dict(rect=(0, 0, 20, 16), terrain="Soil")})


def read_trial(s, rd):
    s.act.job("carrier", "Equip", target="sprayer")
    K.play(s, 300)
    rd.read("t0.gun", "carrier", "equipment.Primary.def.defName")
    rd.map_field("t0.casts", "foamCastsStarted")
    with s.act.batch() as b:
        for cell in FIRE_LINE:
            b.place("Fire", rd.at(cell))
    K.play(s, 30)
    _walk_to(s, rd, "S1.pos", GOAL)
    rd.map_field("S1.casts", "foamCastsStarted")
    W.things(s, rd, "S1.foam", (10, 8), "Filth_FireFoam", 2)
    rd.shot("shot.S1", (0, 0, 20, 16), "foam_path_S1_crossed")
    _walk_to(s, rd, "S2.pos", START)
    rd.read("S2.health", "carrier", "health.summaryHealth.SummaryHealthPercent")
    rd.shot("shot.S2", (0, 0, 20, 16), "foam_path_S2_returned")
    K.final_run(s, contract())


def _walk_to(s, rd, key, destination):
    s.act.job("carrier", "Goto", cell=rd.at(destination))
    for _ in range(LEG_LIMIT // ARRIVAL_POLL):
        K.play(s, ARRIVAL_POLL)
        position = rd.pos(key, "carrier")
        if position["state"] == K.OK and tuple(position["v"]) == destination:
            return
    # Short of the destination after LEG_LIMIT (rehearse of 2026-12-15: S2 read (6,8), not START): what the carrier was
    # doing instead, a diagnostic beside the row, never a row.
    rd.read(key + "_job", "carrier", "jobs.curJob.def.defName")


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_equipped", "carrier equipped RM_IgnitionFirefoamSprayer",
             lambda g: g == "RM_IgnitionFirefoamSprayer", "t0.gun")
    R.check("foamed_path", "automatic foam fired and Filth_FireFoam landed along the fire line (S1)",
            lambda c0, c1, foam: c1 > c0 and len(foam) >= 1, "t0.casts", "S1.casts", "S1.foam")
    R.check("reached_and_returned", "carrier crossed past the fire line to GOAL (S1) and returned to START (S2)",
            lambda p1, p2: tuple(p1) == GOAL and tuple(p2) == START, "S1.pos", "S2.pos")
    R.check("unburned", "carrier returned unburned with full summary health (S2)",
            lambda h: h >= 0.99, "S2.health")
    return R.rows


GOOD = {
    "t0.gun": "RM_IgnitionFirefoamSprayer",
    "t0.casts": 0,
    "S1.casts": 2,
    "S1.foam": ["thing:Filth_FireFoam101", "thing:Filth_FireFoam102"],
    "S1.pos": (15, 8),
    "S2.pos": (3, 8),
    "S2.health": 1.0,
}
PLANTS = {
    "no_auto_foam": {"S1.casts": 0, "S1.foam": []},
    "never_crossed": {"S1.pos": (6, 8)},
    "got_burned": {"S2.health": 0.72},
}
