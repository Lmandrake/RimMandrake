"""Ignition scene sc_black, bar black: "A fleeing pawn can use cooled burnt ground as a refuge when it is reachable and
breathable, and avoids it when it is not."

One steady ordinary wind toward bearing 0 (+x). Five matched arms stacked north (40 x 28 each, so every fire's embers
drift east inside its own arm). In each arm (local cells):
  field     grass x 0..9, z 1..12, every cell lit at T_FLEE: the real flee trigger (its plume runs east over the starts)
  start     a colonist at (13,6) and a WILD muffalo at (12,9), walked there (vanilla Goto) 300 ticks before T_FLEE. The
            colonist leaves the field's smoke by Ignition's breathing retreat (vanilla colonists never flee a fire); the
            wild muffalo flees by vanilla's animal fire flee (>= 60 fires within 10 cells), which Ignition sends to the black
  black     an 8 x 6 grass patch (x 14..21, z 21..26) burned at +60 so it is spent and cool by T_FLEE; 9 rows north of the
            field, out of its plume
  home      RM_IgnitionFixture_OutsideHome keeps the station out of the home area: the colonists beat no fire (pass 1: every
            colonist ran BeatFire across the map, and none fled)
Arms: clear (nothing more); disconnected (a closed granite ring round the black); hot (every cell of the black lit at
T_FLEE - 2500, so it is spent but still hot at T_FLEE: pass 1 measured about 2200 ticks from a grass cell's ignition to
its burnedTick); smoky_route (three RM_IgnitionFixture_TarSmoke at (12,17..19): their harmful plume crosses the approach,
the black itself under the harm line); smoky_dest (TarSmoke at (12,21..26): a harmful plume over the black, the approach
clean). The disconnected, hot and smoky arms change one thing each against clear. "Harmful" is the harm line
IgnitionMath.HarmThreshold (0.18) on hazardHead, the line blackSafe reads.
Samples: the game tick, burnedTick, fireNow and blackSafe over each black at T_FLEE (and the hot black again at T_FLEE + 4000); positions and jobs of both pawns
every 60 ticks for 1200 ticks after T_FLEE (rd.pos: station cells).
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
FIELD = (0, 1, 10, 12)
BLACK = (14, 21, 8, 6)
START = {"w": (13, 6), "b": (12, 9)}
SMOKE = {"smoky_route": [(12, 17), (12, 18), (12, 19)], "smoky_dest": [(12, z) for z in range(21, 27)]}
ROUTE = [(x, 18) for x in range(14, 22)]             # the approach cells the route smoke crosses
T_BURN, T_FLEE, HOT_LEAD, T_COOL = 60, 6000, 2500, 4000
HARM = 0.18                                           # IgnitionMath.HarmThreshold: blackSafe's own harm line (hazardHead)
COOL_TICKS = 900                                      # RM_BlackSafetyKernel.CoolTicks: spent ground this young is still hot
HOME_CLEAR = [(20, 20), (20, 55), (20, 90), (20, 125)]   # OutsideHome fixtures (41 x 41 each) over the 40 x 140 station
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
        cast["b_" + a] = dict(kind="Muffalo", at=_at(START["b"], a), faction="none")
    for a, cs in SMOKE.items():
        things["smoke_" + a] = dict(thing="RM_IgnitionFixture_TarSmoke", at=[_at(c, a) for c in cs])
    things["home_clear"] = dict(thing="RM_IgnitionFixture_OutsideHome", at=HOME_CLEAR)
    things.update({
        "stub_a": dict(thing="Wall", at=STUB_A, stuff="BlocksGranite"),
        "stub_b": dict(thing="Wall", at=STUB_B, stuff="BlocksGranite"),
        "ring": dict(thing="Wall", at=_ring_rect(BLACK, "disconnected"), stuff="BlocksGranite"),
        "grass": dict(thing="Plant_Grass", at=grass),
        "script": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(36, 1)),
    })
    K.stage(s, rd, station=STATION, terrain={"ground": dict(rect=(0, 0, 40, 140), terrain="Soil")}, things=things,
            cast=cast)
    K.play(s, T_BURN)
    with s.act.batch() as b:                          # the spent ground: every black but the hot arm's, burned early
        for a in ARMS:
            if a != "hot":
                for j in range(BLACK[3]):
                    b.place("Fire", rd.at(_at((BLACK[0], BLACK[1] + j), a)))
    K.play(s, T_FLEE - HOT_LEAD - T_BURN)
    with s.act.batch() as b:                          # the hot black: every cell at once, so all of it is spent but hot at T_FLEE
        for c in _cells(BLACK, "hot"):
            b.place("Fire", rd.at(c))
    K.play(s, HOT_LEAD - 300)
    for a in ARMS:
        for p in PAWNS:
            s.act.job("%s_%s" % (p, a), "Goto", cell=rd.at(_at(START[p], a)))
    K.play(s, 300)
    rd.read("now.flee", "static:Verse.Find", "TickManager.TicksGame")
    for a in ARMS:
        rd.cells(a + ".burned", "burnedTick", _cells(BLACK, a))
        rd.cells(a + ".safe", "blackSafe", _cells(BLACK, a))
    rd.cells("hot.fire", "fireNow", _cells(BLACK, "hot"))
    rd.cells("smoky_dest.hazard", "hazardHead", _cells(BLACK, "smoky_dest"))
    rd.cells("smoky_route.route_hazard", "hazardHead", [_at(c, "smoky_route") for c in ROUTE])
    rd.cells("smoky_route.black_hazard", "hazardHead", _cells(BLACK, "smoky_route"))
    with s.act.batch() as b:                          # the whole field at once: the trigger is certain for both pawns
        for a in ARMS:
            for c in _cells(FIELD, a):
                b.place("Fire", rd.at(c))
    rd.shot("shot.flee0", (0, 0, 40, 140), "black_flee_start")
    for k in range(N):
        K.play(s, STEP)
        for a in ARMS:
            for p in PAWNS:
                who = "%s_%s" % (p, a)
                rd.pos("%s.%s.at%d" % (a, p, k), who)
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
def _in_black(arm, cells, only=None):
    """-> how many sampled station cells put the pawn on its arm's black (with `only`: on a black cell whose flag in
    `only`, one per cell of the black in _cells order, is true)."""
    bx, bz = OFF[arm][0] + BLACK[0], OFF[arm][1] + BLACK[1]
    n = 0
    for c in cells:
        if not (bx <= c[0] < bx + BLACK[2] and bz <= c[1] < bz + BLACK[3]):
            continue
        if only is None or only[(c[1] - bz) * BLACK[2] + (c[0] - bx)]:
            n += 1
    return n


def _uses(arm, p):
    return (lambda *v: _in_black(arm, v)), ["%s.%s.at%d" % (arm, p, k) for k in range(N)]


def _on_unqualified(arm, p):
    """The smoky_dest black is smoky where its plume lies: a pawn may stand on a cell of it that qualifies (the shared
    read's own decision), never on one that does not."""
    return (lambda safe, *v: _in_black(arm, v, [not q for q in safe])), [arm + ".safe"] + [
        "%s.%s.at%d" % (arm, p, k) for k in range(N)]


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_black_spent", "every arm's black is spent ground at T_FLEE (burnedTick >= 0 on every cell)",
             lambda *b: all(t >= 0 for cells in b for t in cells), *[a + ".burned" for a in ARMS])
    for p, who in (("w", "worker"), ("b", "animal")):
        R.staged("staged_%s_flees" % who, "the %s runs a flee job in some sample in every arm (the real trigger)" % who,
                 lambda *j: all(any(isinstance(x, str) and "Flee" in x for x in j[i * N:(i + 1) * N])
                                for i in range(len(ARMS))),
                 *["%s.%s.job%d" % (a, p, k) for a in ARMS for k in range(N)])
    R.staged("staged_hot_still_hot", "the hot black's flame left it under %d ticks before T_FLEE (still hot, not burning)"
             % COOL_TICKS, lambda now, b, f: all(0 <= now - t < COOL_TICKS for t in b) and not any(f),
             "now.flee", "hot.burned", "hot.fire")
    R.staged("staged_route_smoke", "harmful smoke (hazardHead >= %.2f) lies on the approach, none on that arm's black" % HARM,
             lambda r, b: max(r) >= HARM and max(b) < HARM, "smoky_route.route_hazard", "smoky_route.black_hazard")
    R.staged("staged_dest_smoke", "harmful smoke (hazardHead >= %.2f) lies over the smoky_dest black" % HARM,
             lambda d: max(d) >= HARM, "smoky_dest.hazard")
    R.check("safe_clear", "the shared read: every cell of the clear black qualifies (cool, breathable, connected)",
            lambda s: all(s), "clear.safe")
    R.check("unsafe_disconnected", "no cell of the walled-off black qualifies", lambda s: not any(s), "disconnected.safe")
    R.check("unsafe_hot", "no cell of the still-hot black qualifies", lambda s: not any(s), "hot.safe")
    R.check("unsafe_smoky", "no cell of the smoky_dest black under harmful smoke (hazardHead >= %.2f) qualifies" % HARM,
            lambda s, d: any(x >= HARM for x in d) and not any(q for q, x in zip(s, d) if x >= HARM),
            "smoky_dest.safe", "smoky_dest.hazard")
    R.check("hot_requalifies", "the hot black qualifies once cool (T_FLEE + 4000)", lambda s: all(s), "hot.safe_later")
    for p, who in (("w", "worker"), ("b", "animal")):
        f, keys = _uses("clear", p)
        R.check("clear_%s_uses_black" % who, "the fleeing %s steps onto the clear black" % who,
                lambda *v, f=f: f(*v) > 0, *keys)
        for a in ARMS[1:]:
            if a == "smoky_dest":
                f, keys = _on_unqualified(a, p)
                R.check("%s_%s_avoids" % (a, who), "the fleeing %s never stands on a cell of the %s black that does not "
                        "qualify (under its harmful plume)" % (who, a), lambda *v, f=f: f(*v) == 0, *keys)
                continue
            f, keys = _uses(a, p)
            R.check("%s_%s_avoids" % (a, who), "the fleeing %s never stands on the %s black" % (who, a),
                    lambda *v, f=f: f(*v) == 0, *keys)
    R.check("fire_live", "the clear arm's field still burns at the window's end", lambda f: any(f), "clear.field_fire")
    R.check("retreat_breathable", "the clear worker ends the retreat clean (breathing lastStage 0)", lambda st: st == 0,
            "clear.w.stage")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _path(arm, p, into_black):
    """-> N station cells: from the start toward the black (into_black) or toward the southern refuge."""
    sx, sz = START[p]
    out = []
    for k in range(N):
        if into_black:
            rz = min(BLACK[1] + 2, sz + k)
            rx = min(BLACK[0] + 2, sx + k // 3)
        else:
            rz = max(2, sz - k)
            rx = sx + k // 3
        out.append((OFF[arm][0] + rx, OFF[arm][1] + rz))
    return out


def _good():
    nb = BLACK[2] * BLACK[3]
    nf = FIELD[2] * FIELD[3]
    g = {"clear.w.stage": 0, "hot.safe_later": [True] * nb, "now.flee": 6002, "hot.fire": [False] * nb,
         "clear.field_fire": [False] * (nf - 10) + [True] * 10}
    for a in ARMS:
        g[a + ".burned"] = [3200] * nb if a != "hot" else [5700] * nb
        g[a + ".safe"] = [a == "clear"] * nb
        for p in PAWNS:
            for k, c in enumerate(_path(a, p, a == "clear")):
                g["%s.%s.at%d" % (a, p, k)] = c
                g["%s.%s.job%d" % (a, p, k)] = ("Flee" if p == "w" else "FleeAndCower") if k < 12 else "Wait_Wander"
    g["smoky_route.safe"] = [True] * nb                # the black itself is clean; its approach is not
    g["smoky_dest.hazard"] = [0.4] * nb
    g["smoky_route.route_hazard"] = [0.5] * len(ROUTE)
    g["smoky_route.black_hazard"] = [0.02] * nb
    return g


def _into(arm, p):
    out = {}
    for k, c in enumerate(_path(arm, p, True)):
        out["%s.%s.at%d" % (arm, p, k)] = c
    return out


def _away(arm, p):
    out = {}
    for k, c in enumerate(_path(arm, p, False)):
        out["%s.%s.at%d" % (arm, p, k)] = c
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
    "dead_fire": {"clear.field_fire": [False] * (FIELD[2] * FIELD[3])},
    # harmful smoke over the black ignored by the shared read
    "harmful_smoke_qualifies": {"smoky_dest.safe": [True] * _nb, "smoky_dest.hazard": [0.05] * (_nb - 1) + [0.3]},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
