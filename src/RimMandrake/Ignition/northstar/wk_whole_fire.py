"""Ignition 0.2.0 walk member wk_whole_fire: the Whole fire station (bar whole_fire), in the place of sc_whole_fire on
the walk (same STATION size and member slot so every walk station keeps its allocator origin).

Improvements over sc_whole_fire's Stage 6 test site for the live walk (walk_look_arrival_1.json, 2026-12-14):
- omits the two lone 1x1 granite corner anchor walls at (0, 29) and (39, 29);
- extends the firebreak to the full north-south length of BANK (z 4..23, h=20) and lays TileGranite (cut stone tile,
  no Road tag so Soil never bleeds inward over its edges) so the 2-cell firebreak reads cleanly as full-width stone;
- relies on wk_incoming_fire's single map-wide RM_IgnitionFixture_WindScript_TurnNorth (no duplicate wind script), and
  ends cleanly at SAVE_AT (+600) with zero acts at or after the save tick.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_whole_fire as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "whole_fire", "wk_whole_fire", None
STATION = SRC.STATION
BREAK_RECT = (19, 4, 2, 20)   # x 19..20, z 4..23: covers the full north-south extent of BANK
FAR_FULL = [(x, z) for z in range(4, 24) for x in range(21, 24)]   # x 21..23, z 4..23: full-length control strip matching BANK and BREAK_RECT


def contract():
    return K.standard_contract("walk station: a turning grass fire, stone firebreak, refuges and ash fall",
                               ["door_a", "door_b"])


def collect(s, rd):
    things = {
        "grass": dict(thing="Plant_Grass", at=SRC.BANK + FAR_FULL),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=SRC.HOME_CLEAR),
        "walls_a": dict(thing="Wall", at=SRC.WALLS_A, stuff="BlocksGranite"),
        "walls_b": dict(thing="Wall", at=SRC.WALLS_B, stuff="BlocksGranite"),
        "door_a": dict(thing="Door", at=SRC.DOOR_A, stuff="BlocksGranite"),
        "door_b": dict(thing="Door", at=SRC.DOOR_B, stuff="BlocksGranite"),
        "roof_a": dict(thing="RM_IgnitionFixture_RoofRoomWhole", at=(29, 21)),
        "roof_b": dict(thing="RM_IgnitionFixture_RoofRoomWhole", at=(29, 7)),
        "plume": dict(thing="RM_IgnitionFixture_AshPlumeWhole", at=SRC.PLUME),
        "pay": dict(thing="Steel", at=SRC.PAY),
    }
    K.stage(s, rd, station=STATION, things=things,
            cast={"lighter": dict(kind="Colonist", at=SRC.LIGHTER),
                  "crewA": dict(kind="Colonist", at=SRC.CREW["A"]),
                  "crewB": dict(kind="Colonist", at=SRC.CREW["B"])},
            terrain={"soil": dict(rect=(0, 0, 40, 30), terrain="Soil"),
                     "break": dict(rect=BREAK_RECT, terrain="TileGranite")})
    rd.put("station.origin", K.ok(list(rd.origin)))
    s.act.job("lighter", "RM_IgnitionLightFire", cell=rd.at(SRC.IGNITE))
    for name, cell in (("crewA", SRC.CREW["A"]), ("crewB", SRC.CREW["B"])):
        s.act.job(name, "Wait", cell=rd.at(cell))
    rest_face = (SRC.LIGHTER_REST[0], SRC.LIGHTER_REST[1] - 1)

    def _on_rest(tag):
        got = rd.pos("hold.lighter." + tag, "lighter")
        return got.get("state") == K.OK and tuple(got.get("v") or ()) == tuple(SRC.LIGHTER_REST)

    def hold_lighter(tag):
        if _on_rest(tag):
            s.act.job("lighter", "Wait", cell=rd.at(rest_face))
        else:
            s.act.job("lighter", "Goto", cell=rd.at(SRC.LIGHTER_REST))

    c = V.Clock(K, s)
    # LightFire finishes around +116..+125; send lighter west to LIGHTER_REST right away and only switch to Wait once
    # rd.pos confirms arrival on LIGHTER_REST (unconditional Wait at +260 froze Wonder on (116, 12) in Run 11).
    c.to(140)
    s.act.job("lighter", "Goto", cell=rd.at(SRC.LIGHTER_REST))
    c.to(260)
    hold_lighter("t260")
    c.to(300)
    for name, cell in (("crewA", SRC.CREW["A"]), ("crewB", SRC.CREW["B"])):
        s.act.job(name, "Wait", cell=rd.at(cell))
    c.to(360)
    hold_lighter("t360")
    c.to(460)
    hold_lighter("t460")
    c.to(540)
    hold_lighter("t540")
    c.to(V.SAVE_AT)
    rd.map_field("diag.save.front", "frontCellCount")


def decide(readings):
    return []
