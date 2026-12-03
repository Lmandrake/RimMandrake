"""Ignition scene sc_air_and_escape (interaction: plumes, breathing, black, shelter), bar of the interaction: "The pawn avoids
the smoke-invaded black and can reach the dry clear refuge before collapse." (scenes.json expect); its control: "A reachable
cooled black lane is eligible again."

Staged on soil under RM_IgnitionFixture_WindScript_Steady (toward +x): two matched halves, main (z0 = 2) and control
(z0 = 18). Each half: a grass lane (x 12..24, z0+8..z0+9) that a lighter burns at the start (RM_LightFire) and that has
cooled 4000 ticks later (the black lane); a sealed granite refuge (x 26..32, z0..z0+6) roofed by
RM_IgnitionFixture_RoofRoomWhole with its one door on the clean south side, away from the lane; a grass patch
(x 9..13, z0+2..z0+5) and a breathing colonist P beside it at (17, z0+4). Then a declared tar plume
(RM_IgnitionFixture_TarSmoke): in the main half upwind of the lane, so the plume runs down the black; in the control half
at the lane's downwind end, so the same wind stops the plume short of the lane. Then each lighter throws a burning rag
(RM_ThrowBurningRag) into its patch: the fire next to P is the real flee trigger. P's own AI flees (samples F00..F11,
every 100 ticks); then the player's retreat order (vanilla Goto into the refuge) and G +900.
Rows:
  staged_lanes_black / staged_cooled / staged_plume_on_main / staged_control_short / staged_door_clean / staged_trigger
                         the opportunity: both lanes burned, the front gone, tar smoke down the main lane, the control lane
                         under an eighth of it, the doorway's outside cell under an eighth of it, both patches alight
  main_avoids_black      P never stands on the smoke-invaded lane while it flees
  control_uses_black     the control P stands on its cooled clean lane at some flee sample (eligible again)
  reach_main / reach_control   each P ends inside its refuge, Mobile
  no_collapse_main / no_collapse_control   lastStage below 4 at every sample
  refuge_clear_S / refuge_clear_G   each refuge reads under an eighth of the main lane's smoke inside
  plume_still_there      the main lane is still smoky when the pawns are sheltered (the refuge is clear, not the air)
Left out: the doorway turned during play (the scene library has no rotate verb; the door is staged on the clean side,
staged_door_clean); the look of the plume over the black (the shots, for the fresh judge).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_air_and_escape.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_air_and_escape.py --plant smokeAndVentilationEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import whole_reads as W  # noqa: E402

BAR, SCENE, FEATURE = "air_and_escape", "sc_air_and_escape", "smokeAndVentilationEnabled"
STATION = dict(size=(40, 34), margin=4)
VANILLA_VERIFIED = {"Wall", "Door", "BlocksGranite", "Colonist", "Soil", "Goto"}   # Data/Core XML, 2026-12-02
EIGHTH = 1.0 / 8.0                                  # a player-readable share: an eighth of the plume is clear air
HALF = {"m": 2, "c": 18}                            # main, control: z0
ANCHORS = {"anchor_a": (0, 33), "anchor_b": (39, 33)}
FLEE_N, FLEE_STEP = 12, 100


def _rect(x0, x1, z0, z1):
    return [(x, z) for z in range(z0, z1 + 1) for x in range(x0, x1 + 1)]


def _geo(h):
    z0 = HALF[h]
    door = (29, z0)
    return dict(
        lane=_rect(12, 24, z0 + 8, z0 + 9), lane_box=(12, z0 + 8, 13, 2), patch=_rect(9, 13, z0 + 2, z0 + 5),
        walls=[c for c in _rect(26, 32, z0, z0 + 6) if (c[0] in (26, 32) or c[1] in (z0, z0 + 6)) and c != door],
        door=door, outside=(29, z0 - 1), roof=(29, z0 + 3), inside=[(28, z0 + 2), (30, z0 + 4)],
        box=(27, z0 + 1, 5, 5), go=(28, z0 + 4), pawn=(17, z0 + 4), lighter=(6, z0 + 1), light=(12, z0 + 8),
        rag=(11, z0 + 3), tar=(8, z0 + 8) if h == "m" else (36, z0 + 8), lane_probe=(14, z0 + 8))


def contract():
    return K.standard_contract("a pawn avoids smoke-invaded black and reaches a clear refuge; clean black is eligible",
                               sorted(ANCHORS))


def collect(s, rd):
    things = {k: dict(thing="Wall", at=c, stuff="BlocksGranite") for k, c in ANCHORS.items()}
    things["wind"] = dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(1, 16))
    cast = {}
    for h in HALF:
        g = _geo(h)
        things.update({
            "grass_" + h: dict(thing="Plant_Grass", at=g["lane"] + g["patch"]),
            "walls_" + h: dict(thing="Wall", at=g["walls"], stuff="BlocksGranite"),
            "door_" + h: dict(thing="Door", at=g["door"], stuff="BlocksGranite"),
            "roof_" + h: dict(thing="RM_IgnitionFixture_RoofRoomWhole", at=g["roof"]),
        })
        cast["P_" + h] = dict(kind="Colonist", at=g["pawn"])
        cast["L_" + h] = dict(kind="Colonist", at=g["lighter"])
    made = s.stage(station=STATION, things=things, cast=cast,
                   terrain={"soil": dict(rect=(0, 0, 40, 34), terrain="Soil")})
    f = W.Frame(made, "anchor_a", ANCHORS["anchor_a"])
    for h in HALF:
        s.act.job("L_" + h, "RM_LightFire", cell=f.at(_geo(h)["light"]))
    K.play(s, 4000)
    rd.map_field("pre.front", "frontCellCount")
    for h in HALF:
        W.cells_at(rd, "pre.%s.lane_burn" % h, "burnedTick", f, _geo(h)["lane"])
    rd.shot("shot.pre", f.rect((0, 0), w=40, h=34), "air_escape_black_lanes")
    for h in HALF:
        s.act.place("RM_IgnitionFixture_TarSmoke", f.at(_geo(h)["tar"]))
    K.play(s, 600)

    def air(ph):
        for h in HALF:
            g = _geo(h)
            W.cells_at(rd, "%s.%s.lane" % (ph, h), "smokeHead", f, g["lane"])
            W.cells_at(rd, "%s.%s.in" % (ph, h), "smokeHead", f, g["inside"])

    air("S")
    W.field_at(rd, "S.m.mat", "smokeMaterial", f, _geo("m")["lane_probe"])
    W.field_at(rd, "S.m.outside", "smokeHead", f, _geo("m")["outside"])
    rd.shot("shot.S", f.rect((0, 0), w=40, h=34), "air_escape_plumes")
    for h in HALF:
        s.act.job("L_" + h, "RM_ThrowBurningRag", cell=f.at(_geo(h)["rag"]))
    for i in range(FLEE_N):
        K.play(s, FLEE_STEP)
        for h in HALF:
            W.pos(rd, "F%02d.%s.pos" % (i, h), f, "P_" + h)
            rd.read("F%02d.%s.stage" % (i, h), "P_" + h, "comp<RM_CompBreathingWatch>.lastStage")
        if i == 5:
            for h in HALF:
                W.cells_at(rd, "F.%s.patch" % h, "burnedTick", f, _geo(h)["patch"])
            rd.shot("shot.flee", f.rect((0, 0), w=40, h=34), "air_escape_flee")
    for h in HALF:
        s.act.job("P_" + h, "Goto", cell=f.at(_geo(h)["go"]))
    K.play(s, 900)
    air("G")
    for h in HALF:
        W.pos(rd, "G.%s.pos" % h, f, "P_" + h)
        rd.read("G.%s.stage" % h, "P_" + h, "comp<RM_CompBreathingWatch>.lastStage")
        rd.read("G.%s.health" % h, "P_" + h, "health.healthState")
    rd.shot("shot.G", f.rect((0, 0), w=40, h=34), "air_escape_sheltered")
    K.final_run(s, contract())


# ---------------------------------------------------------------- the pure half
def _cell(p):
    return tuple(p) if isinstance(p, (list, tuple)) and len(p) == 2 else None


def _on_lane(h):
    return lambda *ps: [W.inside(_cell(p), _geo(h)["lane_box"]) for p in ps]


def _flee(h):
    return ["F%02d.%s.pos" % (i, h) for i in range(FLEE_N)]


def _stages(h):
    return ["F%02d.%s.stage" % (i, h) for i in range(FLEE_N)] + ["G.%s.stage" % h]


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_lanes_black", "both lanes burned through (every lane cell has a burn tick, pre)",
             lambda m, c: all(t >= 0 for t in m) and all(t >= 0 for t in c), "pre.m.lane_burn", "pre.c.lane_burn")
    R.staged("staged_cooled", "no front is left on the map: the black is cooled (pre)", lambda n: n == 0, "pre.front")
    R.staged("staged_plume_on_main", "the tar plume runs down the main black lane (smoke on it, tar material, S)",
             lambda v, m: K.mean(v) > 0 and m == 1, "S.m.lane", "S.m.mat")
    R.staged("staged_control_short", "the control plume stops short: every control lane cell under an eighth of the main "
             "lane's mean (S)", lambda c, m: all(x < EIGHTH * K.mean(m) for x in c), "S.c.lane", "S.m.lane")
    R.staged("staged_door_clean", "the doorway faces a clean side: its outside cell under an eighth of the main lane's mean "
             "(S)", lambda o, m: o < EIGHTH * K.mean(m), "S.m.outside", "S.m.lane")
    R.staged("staged_trigger", "the fire next to each pawn is real (a patch cell burned in both halves, F05)",
             lambda m, c: any(t >= 0 for t in m) and any(t >= 0 for t in c), "F.m.patch", "F.c.patch")
    R.check("main_avoids_black", "fleeing, the main pawn never stands on the smoke-invaded black lane",
            lambda *ps: not any(_on_lane("m")(*ps)) and all(_cell(p) is not None for p in ps), *_flee("m"))
    R.check("control_uses_black", "fleeing in the matched wind, the control pawn stands on its cooled clean black lane "
            "(eligible again)", lambda *ps: any(_on_lane("c")(*ps)), *_flee("c"))
    for h, name in (("m", "main"), ("c", "control")):
        R.check("reach_" + name, "the %s pawn ends inside its refuge and Mobile (G)" % name,
                lambda p, hs, box=_geo(h)["box"]: W.inside(_cell(p), box) and hs == "Mobile", "G.%s.pos" % h,
                "G.%s.health" % h)
        R.check("no_collapse_" + name, "the %s pawn never collapses (lastStage below 4 at every sample)" % name,
                lambda *v: all(x < 4 for x in v), *_stages(h))
    for ph in ("S", "G"):
        R.check("refuge_clear_" + ph, "both refuges read under an eighth of the main lane's mean smoke inside (%s)" % ph,
                lambda m, a, b: all(x < EIGHTH * K.mean(m) for x in list(a) + list(b)),
                ph + ".m.lane", ph + ".m.in", ph + ".c.in")
    R.check("plume_still_there", "the main lane is still smoky while the pawns shelter (G above an eighth of S)",
            lambda g, s_: K.mean(g) > EIGHTH * K.mean(s_), "G.m.lane", "S.m.lane")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    n = len(_geo("m")["lane"])
    g = {"pre.front": 0, "pre.m.lane_burn": [300] * n, "pre.c.lane_burn": [310] * n,
         "S.m.lane": [0.5] * n, "S.c.lane": [0.01] * n, "S.m.mat": 1, "S.m.outside": 0.0,
         "S.m.in": [0.0, 0.0], "S.c.in": [0.0, 0.0], "G.m.lane": [0.45] * n, "G.c.lane": [0.01] * n,
         "G.m.in": [0.0, 0.01], "G.c.in": [0.0, 0.0], "F.m.patch": [4100, -1, 4120], "F.c.patch": [4105, -1, -1]}
    walk = {"m": [(18, 5), (20, 4), (22, 3), (24, 1), (26, 1)], "c": [(18, 22), (18, 24), (19, 26), (20, 26), (21, 27)]}
    for h in HALF:
        z0 = HALF[h]
        w = walk[h] + [walk[h][-1]] * (FLEE_N - len(walk[h]))
        for i in range(FLEE_N):
            g["F%02d.%s.pos" % (i, h)] = list(w[i])
            g["F%02d.%s.stage" % (i, h)] = 1
        g["G.%s.pos" % h], g["G.%s.stage" % h], g["G.%s.health" % h] = [28, z0 + 4], 1, "Mobile"
    for k in ("shot.pre", "shot.S", "shot.flee", "shot.G"):
        g[k] = "fake.png"
    return g


GOOD = _good()
PLANTS = {
    # the main pawn flees into the smoke-invaded black (black counted safe whatever the air)
    "main_enters_smoky_black": {"F03.m.pos": [16, 10], "F04.m.pos": [18, 11]},
    # the control pawn never uses its clean black (a preference fixed at the moment of ignition)
    "control_never_uses_black": {"F%02d.c.pos" % i: [18, 22 - (i % 3)] for i in range(FLEE_N)},
    # the retreat is too slow: the main pawn collapses in the smoke
    "collapse": {"F07.m.stage": 4},
    # the refuge fills with the plume through its door
    "smoky_refuge": {"G.m.in": [0.3, 0.4]},
    # the main pawn cannot reach its refuge (stuck outside)
    "refuge_unreached": {"G.m.pos": [24, 1]},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
