"""Ignition 0.2.0 walk member wk_incoming_fire: the Incoming fire station (bar incoming_fire_from_upwind), in the place of
sc_incoming_fire_upwind on the walk (same STATION size, same member order: the allocator puts every station where it was).
sc_incoming_fire_upwind's ground and wind script (TurnNorth, the walk's own schedule): patch A (9 x 9 dry grass) and patch
B (bare gravel on its west half, grass on its east half), each asked for an incoming fire (RM_IgnitionFixture_BurnQuery,
which asks again every 250 ticks until a fire takes) at +560 instead of +60, so he loads A's fire 40 ticks after it took
on its west (upwind) edge and B still waiting. Patch C stays dry grass with no query: after the turn north he may place one.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_incoming_fire_upwind as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "incoming_fire_from_upwind", "wk_incoming_fire", None
STATION = SRC.STATION
QUERY_AT = 560


def contract():
    return K.standard_contract("walk station: incoming fires asked for on two patches", ["wind"])


def collect(s, rd):
    SRC.stage_trial(s, rd)
    rd.put("station.origin", K.ok(list(rd.origin)))
    c = V.Clock(K, s)
    c.to(QUERY_AT)
    with s.act.batch() as b:
        b.place("RM_IgnitionFixture_BurnQuery", rd.at(SRC.A_CENTRE))
        b.place("RM_IgnitionFixture_BurnQuery", rd.at(SRC.B_CENTRE))
    c.to(V.SAVE_AT)
    rd.map_field("diag.save.litX", "incomingLitX")
    rd.map_field("diag.save.litZ", "incomingLitZ")
    rd.map_field("diag.save.waited", "incomingWaited")
    rd.cells("diag.save.A.west", "litTick", SRC.A_WEST)
    c.to(2400)
    rd.cells("diag.after.B.east", "litTick", SRC.B_EAST)


def decide(readings):
    return []
