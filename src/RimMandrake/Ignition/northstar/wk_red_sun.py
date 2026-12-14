"""Ignition 0.2.0 walk member wk_red_sun: the Red sky station (bar red_sun), in the place of sc_red_sun on the walk
(same STATION size and member slot so every walk station keeps its allocator origin).

Omits sc_red_sun's lone 1x1 granite anchor stub wall at (1, 18), which read as a stray unexplained box in an open
ground + two-pool station (walk_look_arrival_1.json, 2026-12-14).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_red_sun as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "red_sun", "wk_red_sun", None
STATION = SRC.STATION


def contract():
    return K.standard_contract("walk station: broad smoke pall aloft and sunlit vs shaded water pools", ["canopy"])


def collect(s, rd):
    K.stage(s, rd, station=STATION, terrain={
        "lit_water": dict(rect=(18, 3, 7, 7), terrain="WaterShallow"),
        "shaded_water": dict(rect=(3, 3, 7, 7), terrain="WaterShallow"),
    }, things={
        "canopy": dict(thing="RM_IgnitionFixture_ShadeCanopy", at=SRC.SHADED),
        "pall": dict(thing="RM_IgnitionFixture_PallScript", at=SRC.PALL),
        "trigger": dict(thing="RM_IgnitionFixture_SmokyWeatherHeld", at=(1, 1)),
    })
    rd.put("station.origin", K.ok(list(rd.origin)))
    c = V.Clock(K, s)
    c.to(V.SAVE_AT)
    rd.map_field("diag.save.redness", "skyRedness")


def decide(readings):
    return []
