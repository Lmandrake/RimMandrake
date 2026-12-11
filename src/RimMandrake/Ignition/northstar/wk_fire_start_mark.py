"""Ignition 0.2.0 walk member wk_fire_start_mark: the Fire-start marks station (bar fire_start_mark). sc_fire_start_mark's
three dry grass patches on soil, lit at +30 by three causes (lightning, a hot blast, a declared device that acts at +330),
with no wind fixture of its own (walk_v020.py). He loads the three fires burning; marks are placed once a fire is large.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_fire_start_mark as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "fire_start_mark", "wk_fire_start_mark", None
STATION = SRC.STATION


def contract():
    return K.standard_contract("walk station: three fires with three causes", ["home_clear"])


def collect(s, rd):
    grass = [(x, z) for cx, cz in SRC.PATCHES.values() for x in range(cx, cx + 6) for z in range(cz - 1, cz + 3)]
    K.stage(s, rd, station=STATION, things={
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=(17, 8)),
        "grass": dict(thing="Plant_Grass", at=grass),
    }, terrain={"soil": dict(rect=(0, 0, 34, 16), terrain="Soil")})
    rd.put("station.origin", K.ok(list(rd.origin)))
    c = V.Clock(K, s)
    c.to(30)
    with s.act.batch() as b:
        b.place("RM_IgnitionFixture_LightningFire", rd.at(SRC.PATCHES["L"]))
        b.place("RM_IgnitionFixture_HotBlast", rd.at(SRC.PATCHES["B"]))
        b.place("RM_IgnitionFixture_DeclaredIgniter", rd.at((SRC.PATCHES["D"][0] - 1, SRC.PATCHES["D"][1])))
    c.to(V.SAVE_AT)
    rd.map_field("diag.save.marks", "fireStartMarksPlaced")
    c.to(1830)
    rd.map_field("diag.after.marks", "fireStartMarksPlaced")


def decide(readings):
    return []
