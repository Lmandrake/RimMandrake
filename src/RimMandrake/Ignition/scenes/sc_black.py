"""Ignition scene sc_black, bar black: "A fleeing pawn can use cooled burnt ground as a refuge when it is reachable and
breathable, and avoids it when it is not."

One steady ordinary wind toward bearing 0 (+x). Five matched arms stacked north (40 x 28 each, so every fire's embers
drift east inside its own arm). In each arm (local cells):
  field     dry grass x 0..9, z 4..21, lit along its west column at T_FLEE: the live advancing fire (the real flee trigger)
  start     a colonist at (13,12) and a muffalo at (13,14), walked there (vanilla Goto) 300 ticks before T_FLEE
  black     an 8 x 6 grass patch (x 14..21, z 21..26) burned at +60 so it is spent and cool by T_FLEE, 7..9 cells north
  refuge    open soil to the south (z 0..5), 7..9 cells away: the ordinary safe route, always open
Arms: clear (nothing more); disconnected (a closed granite ring round the black); hot (the black is burned at T_FLEE - 600,
still hot); smoky_route (RM_IgnitionFixture_TarSmoke at (12,18): its plume crosses the approach, the black itself clean);
smoky_dest (TarSmoke at (12,24): its plume lies over the black, the approach clean). The disconnected, hot and smoky arms
change one thing each against clear.
Samples: blackSafe over each black at T_FLEE (and the hot black again at T_FLEE + 4000); positions and jobs of both pawns
every 60 ticks for 1200 ticks after T_FLEE (station cells through the stub anchor's position).
Rows:
  staged_*                 every black is spent ground; both pawns flee in every arm; the smoke lies where its arm says
  safe_clear / unsafe_*    the shared read: the clear black qualifies; the disconnected and the hot black do not; no smoky
                           black cell qualifies
  hot_requalifies          the hot black qualifies once cool
  clear_<pawn>_uses_black  the fleeing worker and animal step onto the clear black (the ordinary route stays open)
  <arm>_<pawn>_avoids      in each hazard arm neither pawn ever stands on the black
  fire_live / retreat_breathable   the field still burns at the window's end; the clear worker ends clean (lastStage 0)
The 60-tick sampling and the times are this scene's reading choices, never a mod number.
Not rows: the matched repeat after the smoke or the ring is removed (remove is not a scene verb), the look of spent ground
at play zoom (shot.*).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_black.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_black.py --plant movingFireEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "black", "sc_black", "movingFireEnabled"
STATION = dict(size=(40, 140), margin=4)
# vanilla defs read in the game's own XML (Data/Core/Defs) on 2026-12-02: RimSage was not available in this session
VANILLA_VERIFIED = {"Fire", "Wall", "BlocksGranite", "Soil", "Colonist", "Muffalo", "Goto"}

ARMS = ("clear", "disconnected", "hot", "smoky_route", "smoky_dest")
OFF = {a: (0, 28 * i) for i, a in enumerate(ARMS)}
FIELD = (0, 4, 10, 18)
BLACK = (14, 21, 8, 6)
START = {"w": (13, 12), "b": (13, 14)}
SMOKE = {"smoky_route": (12, 18), "smoky_dest": (12, 24)}
ROUTE = [(x, 18) for x in range(14, 22)]             # the approach cells the route smoke crosses
T_BURN, T_FLEE, HOT_LEAD, T_COOL = 60, 6000, 600, 4000
STEP, N = 60, 20
STUB_A, STUB_B = (38, 1), (38, 138)
PAWNS = ("w", "b")


def _cells(r, arm):
    ox, oz = OFF[arm]
    return [(ox + r[0] + i, oz + r[1] + j) for j in range(r[3]) for i in range(r[2])]


def _at(c, arm):
    return (OFF[arm][0] + c[0], OFF[arm][1] + c[1])


def _ring_rect(r, arm):
    x0, z0, x1, z1 = r[0] - 1, r[1] - 1, r[0] + r[2], r[1] + r[3]
    out = [(x, z) for x in range(x0, x1 + 1) for z in (z0, z1)] + [(x, z) for z in range(z0 + 1, z1) for x in (x0, x1)]
    return [_at(c, arm) for c in out]


def contract():
    return K.standard_contract("a fleeing pawn uses cooled burnt ground only when it is reachable and breathable",
                               ["stub_a", "stub_b"])


def collect(s, rd):
    grass, things, cast = [], {}, {}
    for a in ARMS:
        grass += _cells(FIELD, a) + _cells(BLACK, a)
        cast["w_" + a] = dict(kind="Colonist", at=_at(START["w"], a))
        cast["b_" + a] = dict(kind="Muffalo", at=_at(START["b"], a))
    for a, c in SMOKE.items():
        things["smoke_" + a] = dict(thing="RM_IgnitionFixture_TarSmoke", at=_at(c, a))
    things.update({
        "stub_a": dict(thing="Wall", at=STUB_A, stuff="BlocksGranite"),
        "stub_b": dict(thing="Wall", at=STUB_B, stuff="BlocksGranite"),
        "ring": dict(thing="Wall", at=_ring_rect(BLACK, "disconnected"), stuff="BlocksGranite"),
        "grass": dict(thing="Plant_Grass", at=grass),
        "script": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(36, 1)),
    })
    s.stage(station=STATION, terrain={"ground": dict(rect=(0, 0, 40, 140), terrain="Soil")}, things=things, cast=cast)
    rd.read("origin.x", "stub_a", "Position.x")
    rd.read("origin.z", "stub_a", "Position.z")
    K.play(s, T_BURN)
    with s.act.batch() as b:                          # the spent ground: every black but the hot arm's, burned early
        for a in ARMS:
            if a != "hot":
                for j in range(BLACK[3]):
                    b.place("Fire", _at((BLACK[0], BLACK[1] + j), a))
    K.play(s, T_FLEE - HOT_LEAD - T_BURN)
    with s.act.batch() as b:
        for j in range(BLACK[3]):
            b.place("Fire", _at((BLACK[0], BLACK[1] + j), "hot"))
    K.play(s, HOT_LEAD - 300)
    for a in ARMS:
        for p in PAWNS:
            s.act.job("%s_%s" % (p, a), "Goto", cell=_at(START[p], a))
    K.play(s, 300)
    for a in ARMS:
        rd.cells(a + ".burned", "burnedTick", _cells(BLACK, a))
        rd.cells(a + ".safe", "blackSafe", _cells(BLACK, a))
    rd.cells("smoky_dest.smoke", "smokeHead", _cells(BLACK, "smoky_dest"))
    rd.cells("smoky_route.route_smoke", "smokeHead", [_at(c, "smoky_route") for c in ROUTE])
    rd.cells("smoky_route.black_smoke", "smokeHead", _cells(BLACK, "smoky_route"))
    with s.act.batch() as b:
        for a in ARMS:
            for j in range(FIELD[3]):
                b.place("Fire", _at((FIELD[0], FIELD[1] + j), a))
    rd.shot("shot.flee0", (0, 0, 40, 140), "black_flee_start")
    for k in range(N):
        K.play(s, STEP)
        for a in ARMS:
            for p in PAWNS:
                who = "%s_%s" % (p, a)
                rd.read("%s.%s.x%d" % (a, p, k), who, "Position.x")
                rd.read("%s.%s.z%d" % (a, p, k), who, "Position.z")
                rd.read("%s.%s.job%d" % (a, p, k), who, "jobs.curJob.def.defName")
        if k == N // 2:
            rd.shot("shot.flee_mid", (0, 0, 40, 140), "black_flee_mid")
    rd.cells("clear.field_fire", "fireNow", _cells(FIELD, "clear"))
    rd.read("clear.w.stage", "w_clear", S.BREATH + ".lastStage")
    rd.shot("shot.flee_end", (0, 0, 40, 56), "black_flee_end")
    K.play(s, T_COOL)
    rd.cells("hot.safe_later", "blackSafe", _cells(BLACK, "hot"))
    K.final_run(s, contract())


# ---------------------------------------------------------------- the pure half
def _in_black(arm, ox, oz, xs, zs):
    """-> how many samples put the pawn on its arm's black (station cells: absolute minus the anchor's origin)."""
    bx, bz = OFF[arm][0] + BLACK[0], OFF[arm][1] + BLACK[1]
    n = 0
    for x, z in zip(xs, zs):
        rx, rz = x - (ox - STUB_A[0]), z - (oz - STUB_A[1])
        if bx <= rx < bx + BLACK[2] and bz <= rz < bz + BLACK[3]:
            n += 1
    return n


def _track(arm, p):
    return ["%s.%s.x%d" % (arm, p, k) for k in range(N)], ["%s.%s.z%d" % (arm, p, k) for k in range(N)]


def _uses(arm, p):
    def f(ox, oz, *v):
        return _in_black(arm, ox, oz, v[:N], v[N:])
    xs, zs = _track(arm, p)
    return f, ["origin.x", "origin.z"] + xs + zs


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_black_spent", "every arm's black is spent ground at T_FLEE (burnedTick >= 0 on every cell)",
             lambda *b: all(t >= 0 for cells in b for t in cells), *[a + ".burned" for a in ARMS])
    for p, who in (("w", "worker"), ("b", "animal")):
        R.staged("staged_%s_flees" % who, "the %s runs a flee job in some sample in every arm (the real trigger)" % who,
                 lambda *j: all(any(isinstance(x, str) and "Flee" in x for x in j[i * N:(i + 1) * N])
                                for i in range(len(ARMS))),
                 *["%s.%s.job%d" % (a, p, k) for a in ARMS for k in range(N)])
    R.staged("staged_route_smoke", "the route smoke lies on the approach and not on that arm's black",
             lambda r, b: max(r) > 0 and max(b) == 0, "smoky_route.route_smoke", "smoky_route.black_smoke")
    R.staged("staged_dest_smoke", "the destination smoke lies over the smoky_dest black", lambda d: max(d) > 0,
             "smoky_dest.smoke")
    R.check("safe_clear", "the shared read: every cell of the clear black qualifies (cool, breathable, connected)",
            lambda s: all(s), "clear.safe")
    R.check("unsafe_disconnected", "no cell of the walled-off black qualifies", lambda s: not any(s), "disconnected.safe")
    R.check("unsafe_hot", "no cell of the still-hot black qualifies", lambda s: not any(s), "hot.safe")
    R.check("unsafe_smoky", "no smoke-covered cell of the smoky_dest black qualifies",
            lambda s, d: any(x > 0 for x in d) and not any(q for q, x in zip(s, d) if x > 0),
            "smoky_dest.safe", "smoky_dest.smoke")
    R.check("hot_requalifies", "the hot black qualifies once cool (T_FLEE + 4000)", lambda s: all(s), "hot.safe_later")
    for p, who in (("w", "worker"), ("b", "animal")):
        f, keys = _uses("clear", p)
        R.check("clear_%s_uses_black" % who, "the fleeing %s steps onto the clear black" % who,
                lambda *v, f=f: f(*v) > 0, *keys)
        for a in ARMS[1:]:
            f, keys = _uses(a, p)
            R.check("%s_%s_avoids" % (a, who), "the fleeing %s never stands on the %s black" % (who, a),
                    lambda *v, f=f: f(*v) == 0, *keys)
    R.check("fire_live", "the clear arm's field still burns at the window's end", lambda f: any(f), "clear.field_fire")
    R.check("retreat_breathable", "the clear worker ends the retreat clean (breathing lastStage 0)", lambda st: st == 0,
            "clear.w.stage")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
ORIGIN = (51, 31)                                    # stub_a's absolute cell in the fixture game


def _path(arm, p, into_black):
    """-> N absolute positions: from the start toward the black (into_black) or toward the southern refuge."""
    sx, sz = START[p]
    out = []
    for k in range(N):
        if into_black:
            rz = min(BLACK[1] + 2, sz + k)
            rx = min(BLACK[0] + 2, sx + k // 3)
        else:
            rz = max(2, sz - k)
            rx = sx + k // 3
        out.append((ORIGIN[0] - STUB_A[0] + OFF[arm][0] + rx, ORIGIN[1] - STUB_A[1] + OFF[arm][1] + rz))
    return out


def _good():
    nb = BLACK[2] * BLACK[3]
    g = {"origin.x": ORIGIN[0], "origin.z": ORIGIN[1], "clear.w.stage": 0, "hot.safe_later": [True] * nb,
         "clear.field_fire": [False] * 170 + [True] * 10}
    for a in ARMS:
        g[a + ".burned"] = [300] * nb if a != "hot" else [5500] * nb
        g[a + ".safe"] = [a == "clear"] * nb
        for p in PAWNS:
            for k, (x, z) in enumerate(_path(a, p, a == "clear")):
                g["%s.%s.x%d" % (a, p, k)], g["%s.%s.z%d" % (a, p, k)] = x, z
                g["%s.%s.job%d" % (a, p, k)] = ("Flee" if p == "w" else "FleeAndCower") if k < 12 else "Wait_Wander"
    g["smoky_route.safe"] = [True] * nb                # the black itself is clean; its approach is not
    g["smoky_dest.smoke"] = [0.4] * nb
    g["smoky_route.route_smoke"] = [0.5] * len(ROUTE)
    g["smoky_route.black_smoke"] = [0.0] * nb
    return g


def _into(arm, p):
    out = {}
    for k, (x, z) in enumerate(_path(arm, p, True)):
        out["%s.%s.x%d" % (arm, p, k)], out["%s.%s.z%d" % (arm, p, k)] = x, z
    return out


def _away(arm, p):
    out = {}
    for k, (x, z) in enumerate(_path(arm, p, False)):
        out["%s.%s.x%d" % (arm, p, k)], out["%s.%s.z%d" % (arm, p, k)] = x, z
    return out


GOOD = _good()
_nb = BLACK[2] * BLACK[3]
PLANTS = {
    # a burn scar treated as inherently safe: the shared read passes the walled and the hot black, the worker uses it
    "scar_always_safe": dict({"disconnected.safe": [True] * _nb, "hot.safe": [True] * _nb}, **_into("hot", "w")),
    # cooled but disconnected ground selected (the pawn reaches it by a gap the read ignores)
    "disconnected_selected": _into("disconnected", "b"),
    # a special-purpose scripted escape: both pawns go to the black whatever lies over it or on the way
    "scripted_escape": dict(_into("smoky_dest", "w"), **_into("smoky_route", "b")),
    # smoke ignored by the shared read
    "smoke_ignored": {"smoky_dest.safe": [True] * _nb},
    # black never chosen while the ordinary route is open (black only as the sole exit)
    "black_only_sole_exit": dict(_away("clear", "w"), **_away("clear", "b")),
    # hot black written off for good: it never qualifies again once cool
    "never_requalifies": {"hot.safe_later": [False] * _nb},
    # the retreat ends in smoke (the worker still choking at the window's end)
    "retreat_into_smoke": {"clear.w.stage": 2},
    # the fire dies before the flagship ends
    "dead_fire": {"clear.field_fire": [False] * 180},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
