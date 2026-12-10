"""Ignition scene sc_incoming_fire_upwind, bar incoming_fire_from_upwind: "When a mod announces an incoming fire, the
player sees it come in from the upwind edge, and the warning points at the fire that took. With no safe upwind edge the
fire waits."

Staged with RM_IgnitionFixture_WindScript_TurnNorth (ordinary wind toward +x until +1500, then toward +z from +1500):
  - Patch A (centre (10, 10), 9x9 dry grass): BurnQuery placed at t=0 -> wind blows +x, so fire takes on west edge (x < 10)
    and incomingWarnX/Z equals incomingLitX/Z.
  - Patch B (centre (24, 10), west half bare Gravel, east half dry grass): BurnQuery placed at t=0 -> no safe upwind
    (west) fuel, so B waits (incomingWaited >= 1, east grass stays unlit).
  - Patch C (centre (10, 24), 9x9 dry grass): BurnQuery placed at t=+1800 after wind turns +z -> fire takes on south edge
    (z < 24) and warning points at that exact fire.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_incoming_fire_upwind.py --game <free game>
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_incoming_fire_upwind.py --plant incomingFiresEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402

BAR, SCENE, FEATURE = "incoming_fire_from_upwind", "sc_incoming_fire_upwind", "incomingFiresEnabled"
STATION = dict(size=(32, 32), margin=4)
VANILLA_VERIFIED = {"Soil", "Gravel", "Plant_Grass"}
A_CENTRE = (10, 10)
B_CENTRE = (24, 10)
C_CENTRE = (10, 24)
A_WEST = [(6, z) for z in range(6, 15)]
B_EAST = [(x, z) for x in range(25, 29) for z in range(6, 15)]
C_SOUTH = [(x, 20) for x in range(6, 15)]


def contract():
    return K.standard_contract("incoming fire takes on the upwind fuelled edge, warning points at it, blocked upwind waits",
                               ["wind"])


def stage_trial(s, rd):
    grass_a = [(x, z) for x in range(6, 15) for z in range(6, 15)]
    grass_c = [(x, z) for x in range(6, 15) for z in range(20, 29)]
    things = {
        "wind": dict(thing="RM_IgnitionFixture_WindScript_TurnNorth", at=(1, 1)),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=(16, 16)),
        "grass": dict(thing="Plant_Grass", at=grass_a + B_EAST + grass_c),
    }
    K.stage(s, rd, station=STATION, things=things,
            terrain={"soil": dict(rect=(0, 0, 32, 32), terrain="Soil"),
                     "bare_b": dict(rect=(20, 6, 5, 9), terrain="Gravel")})


def read_trial(s, rd):
    rd.put("station.origin_x", K.ok(rd.origin[0]))
    rd.put("station.origin_z", K.ok(rd.origin[1]))
    K.play(s, 60)
    with s.act.batch() as b:
        b.place("RM_IgnitionFixture_BurnQuery", rd.at(A_CENTRE))
        b.place("RM_IgnitionFixture_BurnQuery", rd.at(B_CENTRE))
    K.play(s, 600)
    rd.map_field("S1.litX", "incomingLitX")
    rd.map_field("S1.litZ", "incomingLitZ")
    rd.map_field("S1.warnX", "incomingWarnX")
    rd.map_field("S1.warnZ", "incomingWarnZ")
    rd.map_field("S1.waited", "incomingWaited")
    rd.cells("S1.A.west", "litTick", A_WEST)
    rd.cells("S1.B.east", "litTick", B_EAST)
    rd.shot("shot.S1", (0, 0, 32, 18), "incoming_fire_S1_east_wind")
    K.play(s, 1140)  # now past +1800, wind has turned toward +z (north)
    s.act.place("RM_IgnitionFixture_BurnQuery", rd.at(C_CENTRE))
    K.play(s, 600)
    rd.map_field("S2.litX", "incomingLitX")
    rd.map_field("S2.litZ", "incomingLitZ")
    rd.map_field("S2.warnX", "incomingWarnX")
    rd.map_field("S2.warnZ", "incomingWarnZ")
    rd.cells("S2.C.south", "litTick", C_SOUTH)
    rd.shot("shot.S2", (0, 16, 20, 16), "incoming_fire_S2_north_wind")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _warned_edge(edge, lx, lz, wx, wz, ox, oz, ticks):
    cell = (lx - ox, lz - oz)
    return (lx, lz) == (wx, wz) and any(c == cell and t >= 0 for c, t in zip(edge, ticks))


def decide(readings):
    R = K.Rows(readings)
    R.check("upwind_east_wind", "in east wind, Patch A took on its west upwind edge and the warning points at it (S1)",
            lambda *v: _warned_edge(A_WEST, *v),
            "S1.litX", "S1.litZ", "S1.warnX", "S1.warnZ", "station.origin_x", "station.origin_z", "S1.A.west")
    R.check("blocked_upwind_waits", "Patch B with a bare upwind edge waited and never lit downwind fuel (S1)",
            lambda w, be: w >= 1 and all(t < 0 for t in be), "S1.waited", "S1.B.east")
    R.check("turned_wind_north_upwind", "after wind turned north, Patch C took on its south upwind edge and warning points at it (S2)",
            lambda *v: _warned_edge(C_SOUTH, *v),
            "S2.litX", "S2.litZ", "S2.warnX", "S2.warnZ", "station.origin_x", "station.origin_z", "S2.C.south")
    return R.rows


GOOD = {
    "station.origin_x": 100,
    "station.origin_z": 60,
    "S1.litX": 106,
    "S1.litZ": 70,
    "S1.warnX": 106,
    "S1.warnZ": 70,
    "S1.waited": 2,
    "S1.A.west": [-1, -1, -1, -1, 310, -1, -1, -1, -1],
    "S1.B.east": [-1] * len(B_EAST),
    "S2.litX": 110,
    "S2.litZ": 80,
    "S2.warnX": 110,
    "S2.warnZ": 80,
    "S2.C.south": [-1, -1, -1, -1, 2050, -1, -1, -1, -1],
}
PLANTS = {
    "lit_downwind_when_blocked": {"S1.waited": 0, "S1.B.east": [310] + [-1] * (len(B_EAST) - 1)},
    "warning_mismatches_lit": {"S1.warnX": 110, "S1.warnZ": 70},
    "ignored_wind_turn": {"S2.litX": 106, "S2.litZ": 84, "S2.warnX": 106, "S2.warnZ": 84, "S2.C.south": [-1] * 9},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
