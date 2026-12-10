"""Ignition scene sc_turning_wind, bar turning_wind: "A player can read a gust, a lull and a wind turn from a small plume,
windsock, vane or the way a wind turbine faces."

Staged: a lit campfire (the small plume), a windsock, a wind vane, a wind turbine and the declared spray fixture on one
open lane, the registered prevailing bearing (60) and the scripted weather RM_IgnitionFixture_WindScript_Turn (surface.py:
ordinary toward 30, gust, lull to calm, the settled turn toward 130, then 130 held through a gust and a calm). Six samples,
one in each state. Rows (each a clause of the scene's expect or control):
  gust_lifts           every reader leans more in the gust than in ordinary wind, and ordinary more than calm
  calm_slack           in true calm the map vector is zero, the lane vector is zero and every reader is slack (one tenth of
                       its ordinary lean or less: the ratio is this scene's choice, never a tuning number of the mod)
  faces_flow           in ordinary wind and after the turn each reader faces the measured lane vector within 22.5 degrees
                       (one compass eighth, the finest heading a player reads off a vane)
  readers_agree        the readers' headings agree with each other within the same eighth (no independent headings)
  turn_is_seen         the readers' heading after the turn differs from before by more than two eighths (130 vs 30)
  plume_trails         the plume's density-weighted heading around the fire follows the lane vector within 45 degrees in
                       ordinary wind and after the turn (a plume is coarser than a vane: one quarter of the circle)
  prevailing_no_lock   the registered prevailing bearing reads 60 while the settled turn still reached its own bearing
  foil_no_turn         with the bearing held, the gust and the calm do not rotate a reader that is not slack by more than
                       one eighth, and the gust still lifts the lean (strength changes vigour, not heading)
Left to the offline kernel suites (T_KERNEL_AND_CENSUS): the statistical bias of the prevailing bearing on wandering
weather (a live run cannot afford the days of weather it needs). Left to the fresh judge's look: the pictures.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_turning_wind.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_turning_wind.py --plant windEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "turning_wind", "sc_turning_wind", "windEnabled"
STATION = dict(size=(34, 22), margin=4)
FIRE, SOCK, VANE, SPRAY = (8, 10), (14, 10), (17, 10), (20, 10)
TURBINE = (24, 7)                                   # 5 x 2, south of the lane, rot 0 (its open space runs north-south):
                                                    # vanilla's wind path reaches 6 cells south and 11 north
                                                    # (WindTurbineUtility.CalculateWindCells), so it stays inside the station;
                                                    # at z 3 it ran off the map edge and vanilla's spawn threw (SITE)
LANE = (14, 12)                                     # the lane cell every reader shares
READERS = ("sock", "vane", "turbine", "spray")
PHASES = (("ordinary", 900), ("gust", 1800), ("calm", 3000), ("turned", 4800), ("hold_gust", 6000), ("hold_calm", 7200))
RING = [(FIRE[0] + dx, FIRE[1] + dz) for dx, dz in ((3, 0), (2, 2), (0, 3), (-2, 2), (-3, 0), (-2, -2), (0, -3), (2, -2))]
EIGHTH, QUARTER = 22.5, 45.0
PREVAILING = 60.0


def contract():
    return K.standard_contract("a player reads a gust, a lull and a wind turn from a plume, sock, vane and turbine",
                               ["sock", "vane", "turbine", "spray", "fire"])


def stage_trial(s, rd):
    K.stage(s, rd, station=STATION, things={
        "fire": dict(thing="Campfire", at=FIRE),
        "sock": dict(thing="RM_Windsock", at=SOCK),
        "vane": dict(thing="RM_WindVane", at=VANE),
        "spray": dict(thing="RM_IgnitionFixture_SprayReader", at=SPRAY),
        "turbine": dict(thing="WindTurbine", at=TURBINE, rot=0, stuff=None),
        "prevailing": dict(thing="RM_IgnitionFixture_PrevailingBearing", at=(2, 2)),
        "script": dict(thing="RM_IgnitionFixture_WindScript_Turn", at=(2, 4)),
    })


def read_trial(s, rd):
    rd.read("staged.fire_fuel", "fire", "comp<CompRefuelable>.fuel")
    done = 0
    for phase, at in PHASES:
        K.play(s, at - done)
        done = at
        rd.map_field(phase + ".strength", "windStrength")
        rd.map_field(phase + ".calm", "windCalm")
        rd.map_field(phase + ".bearing", "windBearingDeg")
        rd.map_field(phase + ".lane_x", "cellWindX", LANE)
        rd.map_field(phase + ".lane_z", "cellWindZ", LANE)
        rd.map_field(phase + ".prevailing", "prevailingBearingDeg")
        for who in READERS:
            rd.read("%s.%s.facing" % (phase, who), who, S.comp(S.WIND_READER, "facingDeg"))
            rd.read("%s.%s.lean" % (phase, who), who, S.comp(S.WIND_READER, "lean"))
        rd.cells(phase + ".plume", "smokeHead", RING)
        rd.shot("shot." + phase, (0, 6, 30, 10), "turning_wind_" + phase)
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def _plume_heading(dens):
    x = sum(d * (c[0] - FIRE[0]) for d, c in zip(dens, RING))
    z = sum(d * (c[1] - FIRE[1]) for d, c in zip(dens, RING))
    return K.bearing(x, z)


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_fire_lit", "the campfire has fuel (the plume's source burns)", lambda f: f > 0, "staged.fire_fuel")
    for who in READERS:
        R.check("gust_lifts_" + who, "%s leans more in the gust than in ordinary wind, and more in ordinary than in calm" % who,
                lambda g, o, c: g > o > c, "gust.%s.lean" % who, "ordinary.%s.lean" % who, "calm.%s.lean" % who)
        R.check("calm_slack_" + who, "%s is slack in true calm (calm lean <= ordinary lean / 10)" % who,
                lambda c, o: c <= o / 10.0, "calm.%s.lean" % who, "ordinary.%s.lean" % who)
        for ph in ("ordinary", "turned"):
            R.check("faces_flow_%s_%s" % (ph, who), "%s faces the measured lane flow in %s wind (within one eighth)" % (who, ph),
                    lambda f, x, z: K.bearing(x, z) is not None and K.ang(f, K.bearing(x, z)) <= EIGHTH,
                    "%s.%s.facing" % (ph, who), ph + ".lane_x", ph + ".lane_z")
        R.check("foil_no_turn_" + who, "%s keeps its heading through the held-bearing gust (within one eighth)" % who,
                lambda a, b: K.ang(a, b) <= EIGHTH, "turned.%s.facing" % who, "hold_gust.%s.facing" % who)
        R.check("foil_calm_slack_" + who, "%s is slack during the held-bearing calm" % who,
                lambda c, o: c <= o / 10.0, "hold_calm.%s.lean" % who, "turned.%s.lean" % who)
        R.check("foil_calm_heading_" + who, "%s keeps its heading if visibly leaning in the held-bearing calm" % who,
                lambda c, o, a, b: c <= o / 10.0 or K.ang(a, b) <= EIGHTH,
                "hold_calm.%s.lean" % who, "turned.%s.lean" % who,
                "turned.%s.facing" % who, "hold_calm.%s.facing" % who)
        R.check("foil_gust_lifts_" + who, "%s leans more in the held-bearing gust than after the turn" % who,
                lambda g, o: g > o, "hold_gust.%s.lean" % who, "turned.%s.lean" % who)
    R.check("calm_vector_zero", "true calm: the map reads calm and the lane vector is zero",
            lambda calm, s, x, z: calm is True and s == 0 and x == 0 and z == 0,
            "calm.calm", "calm.strength", "calm.lane_x", "calm.lane_z")
    R.check("foil_calm_vector_zero", "the held-bearing calm is true calm too",
            lambda calm, x, z: calm is True and x == 0 and z == 0, "hold_calm.calm", "hold_calm.lane_x", "hold_calm.lane_z")
    for ph in ("ordinary", "turned"):
        R.check("readers_agree_" + ph, "the four readers agree on one heading in %s wind (within one eighth)" % ph,
                lambda *f: max(K.ang(a, b) for a in f for b in f) <= EIGHTH, *["%s.%s.facing" % (ph, w) for w in READERS])
        R.check("plume_trails_" + ph, "the plume trails along the lane flow in %s wind (within one quarter)" % ph,
                lambda d, x, z: _plume_heading(d) is not None and K.bearing(x, z) is not None
                and K.ang(_plume_heading(d), K.bearing(x, z)) <= QUARTER, ph + ".plume", ph + ".lane_x", ph + ".lane_z")
    R.check("turn_is_seen", "the settled turn moves every reader's heading by more than two eighths",
            lambda *f: all(K.ang(a, b) > 2 * EIGHTH for a, b in zip(f[:4], f[4:])),
            *(["ordinary.%s.facing" % w for w in READERS] + ["turned.%s.facing" % w for w in READERS]))
    R.check("prevailing_no_lock", "the registered prevailing bearing is in force and the turn still reached its own bearing",
            lambda p, b: abs(p - PREVAILING) < 1e-3 and K.ang(b, 130.0) <= EIGHTH, "turned.prevailing", "turned.bearing")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    import math
    g = {"staged.fire_fuel": 30.0}
    state = {"ordinary": (1.0, 30.0, 0.5), "gust": (2.0, 30.0, 0.9), "calm": (0.0, 30.0, 0.0),
             "turned": (1.0, 130.0, 0.5), "hold_gust": (2.0, 130.0, 0.9), "hold_calm": (0.0, 130.0, 0.0)}
    for ph, (st, b, lean) in state.items():
        x, z = st * math.cos(math.radians(b)), st * math.sin(math.radians(b))
        g.update({ph + ".strength": st, ph + ".calm": st == 0, ph + ".bearing": b, ph + ".lane_x": x if st else 0,
                  ph + ".lane_z": z if st else 0, ph + ".prevailing": PREVAILING})
        for i, w in enumerate(READERS):
            g["%s.%s.facing" % (ph, w)] = (b + (i - 1.5) * 2.0) % 360.0
            g["%s.%s.lean" % (ph, w)] = lean
        g[ph + ".plume"] = [max(0.0, math.cos(math.radians(K.bearing(c[0] - FIRE[0], c[1] - FIRE[1]) - b))) + 0.05
                            for c in RING]
    return g


GOOD = _good()
PLANTS = {
    # readers that never turn (preset animation): every heading stays at 30 after the turn
    "readers_frozen": {"%s.%s.facing" % (ph, w): 30.0 for ph in ("turned", "hold_gust", "hold_calm") for w in READERS},
    # calm leaves a forced lean on the sock (a plume locked to horizontal)
    "calm_forced_lean": {"calm.sock.lean": 0.4},
    # the strength-only foil rotates the vane (strength mistaken for bearing)
    "foil_rotates": {"hold_gust.vane.facing": 220.0},
    # independent reader headings: the turbine keeps its own axis
    "turbine_own_axis": {"ordinary.turbine.facing": 90.0, "turned.turbine.facing": 90.0, "hold_gust.turbine.facing": 90.0},
    # the plume drifts against the wind
    "plume_upwind": {"ordinary.plume": GOOD["ordinary.plume"][4:] + GOOD["ordinary.plume"][:4]},
    # the prevailing bearing locks the wind: the turn ends at 60
    "prevailing_locks": {"turned.bearing": 60.0},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
