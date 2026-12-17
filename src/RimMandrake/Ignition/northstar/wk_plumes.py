"""Ignition 0.2.0 walk member wk_plumes: the Plumes station (bars plumes, shelter), in the place of sc_plumes on the
walk (same STATION size and member slot so every walk station keeps its allocator origin).

Improvements over sc_plumes's Stage 6 test site for the live walk (walk_look_arrival_1.json Run 13, 2026-12-16):
- holds the lighter (Stomp) at LIGHTER_HOLD = (14, 12) (6 cells west of the lit grass patch and > 11 cells clear of the
  campfire at (5, 5)), instead of walking from (20, 12) to (2, 2) straight over the campfire cell at the +600 save;
- switches Stomp to Wait facing south once rd.pos confirms arrival on LIGHTER_HOLD before SAVE_AT;
- relies on wk_incoming_fire's single map-wide RM_IgnitionFixture_WindScript_TurnNorth (no duplicate wind script), and
  ends cleanly at SAVE_AT (+600) with zero acts at or after the save tick.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_plumes as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "plumes", "wk_plumes", None
STATION = SRC.STATION
# Upwind west of GRASS (20, 12) before the turn (+x) and east/north clear of FIRE (5, 5) both before and after the
# north turn (+z): only 5 cells from the grass lighting cell, so Stomp arrives well before +600 and never crosses (5, 5).
LIGHTER_HOLD = (14, 12)


def contract():
    return K.standard_contract("walk station: campfire plume, tar vs grass smoke, weather banks and rooms",
                               SRC.ANCHORS)


def collect(s, rd):
    th, cast = SRC._stage()
    th.pop("script", None)
    K.stage(s, rd, station=STATION, things=th, cast=cast)
    rd.put("station.origin", K.ok(list(rd.origin)))
    s.act.job("lighter", "RM_IgnitionLightFire", cell=rd.at(SRC.GRASS))
    hold_face = (LIGHTER_HOLD[0], LIGHTER_HOLD[1] - 1)

    def _on_hold(tag):
        got = rd.pos("hold.lighter." + tag, "lighter")
        return got.get("state") == K.OK and tuple(got.get("v") or ()) == tuple(LIGHTER_HOLD)

    def hold_lighter(tag):
        if _on_hold(tag):
            s.act.job("lighter", "Wait", cell=rd.at(hold_face))
        else:
            s.act.job("lighter", "Goto", cell=rd.at(LIGHTER_HOLD))

    c = V.Clock(K, s)
    # Grass is lit by ~+150..+220; send Stomp straight west along z=12 at +340 (5 cells -> ~80 ticks) and confirm Wait
    # facing south once arrived on LIGHTER_HOLD well before the +600 save.
    c.to(340)
    s.act.job("lighter", "Goto", cell=rd.at(LIGHTER_HOLD))
    c.to(440)
    hold_lighter("t440")
    c.to(520)
    hold_lighter("t520")
    c.to(560)
    hold_lighter("t560")
    c.to(V.SAVE_AT)


def decide(readings):
    return []
