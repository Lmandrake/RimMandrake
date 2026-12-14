"""Ignition 0.2.0 walk member wk_ash_storm: the Ash storm station (bar ash_storm), the walk's last. sc_ash_storm's ground
on soil: an open path with a loose steel stack (A) and a wood stack (B) on it, a roofed lane on granite wall stubs with a
steel stack (R) under it, the station kept out of the home area (Moving Dunes buries nothing in it), and a colonist
`sweeper`. The storm is NOT staged: its fall is map-wide and would bury every other station for the whole walk. He starts
it at the end (Dev mode, Spawn thing: RM_IgnitionFixture_AshFall and RM_IgnitionFixture_WindScript_Gale) and stops it by
destroying the two fixtures.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_ash_storm as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "ash_storm", "wk_ash_storm", None
STATION = SRC.STATION
NEEDS_MODS = list(SRC.NEEDS_MODS)


def contract():
    return K.standard_contract("walk station: an open path, loose stacks and a roofed lane", ["w0"])


def collect(s, rd):
    things = {"w%d" % i: dict(thing="Wall", at=c, stuff="BlocksGranite") for i, c in enumerate(SRC.WALLS)}
    things.update({
        "roof": dict(thing="RM_IgnitionFixture_RoofLaneWhole", at=SRC.ROOF),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=SRC.HOME_CLEAR),
    })
    for k, (d, c) in SRC.PAY.items():
        things["p" + k] = dict(thing=d, at=c)
    K.stage(s, rd, station=STATION, things=things, cast={"sweeper": dict(kind="Colonist", at=SRC.SWEEPER)},
            terrain={"soil": dict(rect=(0, 0, 26, 22), terrain="Soil")})
    rd.put("station.origin", K.ok(list(rd.origin)))
    # hold the sweeper waiting and facing south before the +600 save: unheld, vanilla BuildRoof/GotoWander pulled the
    # colonist out of Ash storm into Station 6 Blast (walk_look_arrival_1.json, 2026-12-13)
    s.act.job("sweeper", "Wait", cell=rd.at((SRC.SWEEPER[0], SRC.SWEEPER[1] - 1)))
    c = V.Clock(K, s)
    c.to(V.SAVE_AT)
    rd.map_field("diag.save.storm", "ashStormNow")


def decide(readings):
    return []
