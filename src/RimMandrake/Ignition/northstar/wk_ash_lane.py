"""Ignition 0.2.0 walk member wk_ash_lane: the Ash station (bar ash), in the place of sc_ash on the walk (same STATION size
and member slot so every walk station keeps its allocator origin; named wk_ash_lane so its tag never prefixes wk_ash_storm).

Improvements over sc_ash's Stage 6 test site for the live walk (walk_look_arrival_1.json, Run 7, 2026-12-16):
- stages two adjacent RM_IgnitionFixture_AshPlumeWhole emitters at (6, 12) and (6, 13) (world (71, 13) and (71, 14)):
  at +600 this dusts two full rows (x 72..76, z 13..14) north of the dark roofed lane so the exposed lane's pale
  speckled grey ash is clearly visible in both day and night light (a single emitter at (6, 12) left z=14 below
  AshVisibleDepth 0.03 and hid x=72 under the Component stack, while roof shadow darkened z=13); no stack is buried
  before +600 (depths at +600: A=0.011, B=0.000, C=0.214 < BuryDepth 0.35, R=0.000);
- relies on wk_incoming_fire's single map-wide RM_IgnitionFixture_WindScript_TurnNorth (no duplicate wind script);
- holds the sweeper waiting and facing south before the save, and ends cleanly at SAVE_AT (+600) with zero acts at or
  after the save tick.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_ash as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "ash", "wk_ash_lane", None
STATION = SRC.STATION
NEEDS_MODS = list(SRC.NEEDS_MODS)
PLUME_CELLS = [SRC.SRC, (SRC.SRC[0], SRC.SRC[1] + 1)]   # (6, 12) and (6, 13) -> world (71, 13) and (71, 14)


def contract():
    return K.standard_contract("walk station: active ash fall along an exposed lane beside a clean roofed lane",
                               ["w%d" % i for i in range(len(SRC.WALLS))])


def collect(s, rd):
    things = {"w%d" % i: dict(thing="Wall", at=c, stuff="BlocksGranite") for i, c in enumerate(SRC.WALLS)}
    things.update({
        "plumes": dict(thing="RM_IgnitionFixture_AshPlumeWhole", at=PLUME_CELLS),
        "roof": dict(thing="RM_IgnitionFixture_RoofLaneWhole", at=SRC.ROOF),
        "grass": dict(thing="Plant_Grass", at=SRC.GRASS),
        "seedling": dict(thing="Plant_Potato", at=SRC.SEED),
        "bush": dict(thing="Plant_Bush", at=SRC.BUSH),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=SRC.HOME_CLEAR),
    })
    for k, (d, c) in SRC.PAY.items():
        things["p" + k] = dict(thing=d, at=c)
    for k, (c, fx) in SRC.SAND.items():
        things["p" + k] = dict(thing="MealSurvivalPack", at=c)
        things["sand" + k] = dict(thing="RM_IgnitionFixture_SandCacheWhole", at=fx)
    things["shovel"] = dict(thing="RM_Shovel", at=SRC.SWEEPER, stuff="WoodLog")
    things["pack"] = dict(thing="RM_IgnitionFixture_PackItemsHere", at=SRC.SWEEPER)
    K.stage(s, rd, station=STATION, things=things,
            cast={"sweeper": dict(kind="Colonist", at=SRC.SWEEPER)},
            terrain={"soil": dict(rect=(0, 0, 24, 26), terrain="Soil")})
    rd.put("station.origin", K.ok(list(rd.origin)))
    s.act.job("sweeper", "Wait", cell=rd.at((SRC.SWEEPER[0], SRC.SWEEPER[1] - 1)))
    c = V.Clock(K, s)
    c.to(V.SAVE_AT)
    rd.cells("diag.save.lane_open", "ashDepth", [(x, z) for z in (12, 13) for x in range(7, 12)])
    rd.cells("diag.save.lane_roof", "ashDepth", list(SRC.LANE_ROOF))


def decide(readings):
    return []
