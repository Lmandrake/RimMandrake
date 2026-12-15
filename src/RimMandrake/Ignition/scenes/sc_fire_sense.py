"""Ignition scene sc_fire_sense, bar fire_sense: "A person steps off ground that the fire has reached or is about to
reach instead of standing in it, and a starving colonist eats before taking fire duty."

Staged on ordinary Soil + Plant_Grass (physical conditions, no biome):
  - `stepper` stands undrafted at (6, 12) beside a live Fire at (5, 12) -> steps clear via RM_IgnitionStepAwayFromFire.
  - `walled` stands undrafted at (16, 12) behind a granite wall at x=15 with a Fire at (14, 12) -> control stays put.
  - `hungry` stands at (8, 4) with RM_IgnitionFixture_HungryColonist (sets food to urgently hungry and marks home area),
    a MealSurvivalPack beside them at (9, 4), and a Fire at (10, 4) -> eats before taking fire duty.

    Staged in the bay of its scenario (dn_fire_rules) on Ignition's quiet range by scenes/range_scenes.py; run it with
    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene <its scenario>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402

BAR, SCENE, FEATURE = "fire_sense", "sc_fire_sense", "fireSenseEnabled"
STATION = dict(size=(22, 18), margin=4)
VANILLA_VERIFIED = {"Colonist", "Soil", "Plant_Grass", "Fire", "Wall", "BlocksGranite", "MealSurvivalPack", "Wait"}
STEPPER = (6, 12)
STEPPER_FIRE = (5, 12)
WALLED = (17, 12)
# Closed 3x3 granite room around (17, 12) so idle wander stays inside and the west wall shields WALLED from WALLED_FIRE.
WALL = [(x, z) for x in range(15, 20) for z in range(10, 15) if x in (15, 19) or z in (10, 14)]
WALLED_FIRE = (14, 12)
HUNGRY = (8, 4)
MEAL = (9, 4)
HOME_FIRE = (10, 4)
# The control rows (stepper, walled) read at S1_AT. The hungry watch runs on to DUTY_WINDOW: a meal's nutrition lands only
# when its 500 ticks of eating end (vanilla IngestibleProperties.baseIngestTicks), and at +600 the colonist was still on
# Ingest beside the burning home fire (food 0.080 -> 0.076, ArchSmall 2026-12-15). The watch ends at the meal's end, so a
# passing run plays no tick past the later of the meal and S1_AT; DUTY_WINDOW is three meals: only a colonist that never
# eats waits it out.
DUTY_POLL, S1_AT, DUTY_WINDOW = 15, 600, 1500
FOOD = "needs.food.CurLevelPercentage"
JOB = "CurJobDef"  # A pawn with no current job returns a measured null.


def contract():
    return K.standard_contract("person steps clear of nearby fire on their side of a wall and hungry colonist eats before fire duty",
                               ["stepper", "walled", "hungry"])


def stage_trial(s, rd):
    things = {
        "wall": dict(thing="Wall", stuff="BlocksGranite", at=WALL),
        "meal": dict(thing="MealSurvivalPack", at=MEAL),
        "grass": dict(thing="Plant_Grass", at=[STEPPER_FIRE, WALLED_FIRE, HOME_FIRE]),
    }
    K.stage(s, rd, station=STATION, things=things,
            cast={"stepper": dict(kind="Colonist", at=STEPPER),
                  "walled": dict(kind="Colonist", at=WALLED),
                  "hungry": dict(kind="Colonist", at=HUNGRY)},
            terrain={"soil": dict(rect=(0, 0, 22, 18), terrain="Soil")})


def read_trial(s, rd):
    # Place all three fires and HungryColonist in the same batch so hungry never gets fire-free ticks before home fire exists.
    with s.act.batch() as b:
        b.place("Fire", rd.at(STEPPER_FIRE))
        b.place("Fire", rd.at(WALLED_FIRE))
        b.place("Fire", rd.at(HOME_FIRE))
        b.place("RM_IgnitionFixture_HungryColonist", rd.at(HUNGRY))
    K.play(s, 1)
    rd.map_field("t0.steps", "fireSenseSteps")
    initial_food = rd.read("t0.food", "hungry", FOOD)
    _watch_fire_duty(s, rd, initial_food)
    rd.map_field("S1.steps", "fireSenseSteps")
    rd.pos("S1.stepper.pos", "stepper")
    rd.read("S1.stepper.health", "stepper", "health.summaryHealth.SummaryHealthPercent")
    rd.pos("S1.walled.pos", "walled")
    rd.shot("shot.S1", (0, 0, 22, 18), "fire_sense_S1")
    K.final_run(s, contract())


def _watch_fire_duty(s, rd, initial_food):
    order = None
    saw_meal_at_fire = False
    for elapsed in range(0, DUTY_WINDOW + 1, DUTY_POLL):
        if elapsed:
            K.play(s, DUTY_POLL)
        job = rd.read("diag.hungry.job", "hungry", JOB)
        food = rd.read("S1.food", "hungry", FOOD)
        if job["state"] != K.OK or food["state"] != K.OK or initial_food["state"] != K.OK:
            order = next(reading for reading in (job, food, initial_food) if reading["state"] != K.OK)
        elif job["v"] == "BeatFire":
            order = K.ok(False)
        elif food["v"] > initial_food["v"] + 0.15:
            order = K.ok(saw_meal_at_fire)
        elif job["v"] == "Ingest" and not saw_meal_at_fire:
            fire = rd.map_field("diag.hungry.home_fire", "fireNow", HOME_FIRE)
            if fire["state"] == K.OK:
                saw_meal_at_fire = fire["v"] is True
            else:
                order = fire
        if order is not None:
            if elapsed < S1_AT:
                K.play(s, S1_AT - elapsed)
                rd.read("S1.food", "hungry", FOOD)
            break
    rd.put("hungry.ate_before_duty", order if order is not None else K.ok(False))


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_hungry", "hungry colonist started urgently hungry (food < 0.2)",
             lambda f0: f0 < 0.2, "t0.food")
    R.check("stepped_off_fire", "stepper moved clear of the fire beside them without burn injury (S1)",
            lambda s0, s1, p, h: s1 > s0 and _dist(p, STEPPER_FIRE) >= 3.0 and h >= 0.99,
            "t0.steps", "S1.steps", "S1.stepper.pos", "S1.stepper.health")
    R.check("wall_shields", "walled colonist behind a stone wall stayed put (control, S1)",
            lambda p: _dist(p, WALLED) <= 2.5, "S1.walled.pos")
    R.check("ate_before_fire_duty", "urgently hungry colonist ate before fighting the home-area fire (S1)",
            lambda first, f0, f1: first is True and f1 > f0 + 0.15,
            "hungry.ate_before_duty", "t0.food", "S1.food")
    return R.rows


GOOD = {
    "t0.steps": 0,
    "t0.food": 0.08,
    "hungry.ate_before_duty": True,
    "S1.steps": 1,
    "S1.stepper.pos": (11, 12),
    "S1.stepper.health": 1.0,
    "S1.walled.pos": (17, 12),
    "S1.food": 0.85,
}
PLANTS = {
    "no_step_away": {"S1.steps": 0, "S1.stepper.pos": (6, 12), "S1.stepper.health": 0.80},
    "fled_through_wall": {"S1.walled.pos": (21, 12)},
    "starved_on_fire_duty": {"S1.food": 0.04},
}
