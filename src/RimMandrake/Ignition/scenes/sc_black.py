"""Ignition scene sc_black, bar black: "A fleeing pawn can use cooled burnt ground as a refuge when it is reachable and
breathable, and avoids it when it is not."

One steady ordinary wind toward bearing 0 (+x). Five matched arms stacked north (40 x 28 each, so every fire's embers
drift east inside its own arm). In each arm (local cells):
  field     grass x 0..9, z 1..12, every cell lit at T_FLEE: the real flee trigger (its plume runs east over the starts)
  start     a colonist at (12,13), held there by a player Wait from staging, and a WILD muffalo at (12,9), walked back
            there (vanilla Goto) 300 ticks before T_FLEE. The colonist stands at the north edge of the field's plume; it
            is let go (a Goto to its own cell, so no player order is left) at the first sample it coughs (lastStage >= 1)
            or at sample RELEASE_BY, and then leaves the smoke by Ignition's breathing retreat (Breathing.MaybeAvoid: a
            Goto to CleanAirNear, which prefers a black refuge; vanilla colonists never flee a fire). The wild muffalo
            flees by vanilla's animal fire flee (>= 60 fires within 10 cells), which Ignition sends to the black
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
Samples: the game tick, burnedTick, fireNow, blackSafe and the regrown cells (a plant on the cell: Fire.cs FuelRegrown
ends its spent state) over each black at T_FLEE (and blackSafe and regrowth of the hot black again at T_FLEE + 4000);
positions and jobs of both pawns every 60 ticks for 1200 ticks after T_FLEE (rd.pos: station cells); per worker its
stage, its release tick, the hazard on its walk north, and its retreat destination (the target of the Goto its own AI
started after the release, read every 15 ticks until seen).
Rows:
  staged_*                 every black is spent ground and keeps a cell with nothing regrown; each worker coughs and its
                           own retreat starts after its release; the clear worker's walk north is breathable; the animal
                           flees in every arm; the hot black is still hot; the smoke lies where its arm says
  safe_clear / unsafe_*    the shared read: every still-spent cell of the clear black qualifies; the disconnected and the
                           hot black do not; no smoky black cell qualifies
  hot_requalifies          every still-spent cell of the hot black qualifies once cool
  clear_<pawn>_uses_black  the worker's retreat destination and the fleeing animal's steps are on the clear black
  <arm>_<pawn>_avoids      in each hazard arm the worker's retreat destination is not on the black and the animal never
                           stands on it (smoky_dest: on no cell that does not qualify)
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
# the worker stands one row north of the field's top row (z 12), 3 cells east of it: the edge of the field's plume, where
# the air is harmful enough to start its retreat while the walk north to the black is clean (pass 2: a worker left to
# wander took StudyInteract or BuildRoof and was never smoked; the tar plume measured in pass 2 falls under 0.05 two rows off
# its source row)
START = {"w": (12, 13), "b": (12, 9)}
CORRIDOR = (12, 14, 3, 7)                             # x 12..14, z 14..20: the clear worker's walk from its start to the black
COLUMN = [(12, z) for z in range(8, 21)]              # diagnostic, no row: the plume's north edge over the worker's column
RELEASE_BY = 8                                        # the sample the held worker is let go at if it is not yet coughing
SUB = 15                                              # a released worker is read every 15 ticks until its retreat is seen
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


def _rect(r, arm):
    return (OFF[arm][0] + r[0], OFF[arm][1] + r[1], r[2], r[3])


def _now(rd, key):
    return rd.read(key, "static:Verse.Current", "gameInt.tickManager.ticksGameInt")


def _regrown(s, rd, key, arm):
    """-> one flag per cell of the arm's black (_cells order): a plant stands on it. A plant on burned ground ends the cell's
    spent state (Fire.cs FuelRegrown), so that cell is no longer black and the shared read rightly leaves it out (pass 2: a
    FireEcology ScorchFruit sprouted on (14,24) of the clear black). One rectangle read of def.category, then each plant's
    position."""
    try:
        vals = s.read_many(rect=rd.rect(_rect(BLACK, arm)), path="def.category")
    except Exception as e:   # a refusal or a fault is this reading's state, never an empty list
        return rd.put(key, K.unread("%s: %s" % (type(e).__name__, e)))
    bad = [v for v in vals if getattr(v, "state", "error") != "ok"]
    if bad:
        return rd.put(key, K.unread("%s: %s" % (getattr(bad[0], "state", "error"), getattr(bad[0], "detail", ""))))
    flags = [False] * (BLACK[2] * BLACK[3])
    bx, bz = _at((BLACK[0], BLACK[1]), arm)
    for n, v in enumerate(vals):
        if getattr(v, "v", None) != "Plant":
            continue
        got = rd.pos("%s.plant%d" % (key, n), str(getattr(v, "of", "")))
        if got["state"] != K.OK:
            return rd.put(key, got)
        x, z = got["v"]
        if bx <= x < bx + BLACK[2] and bz <= z < bz + BLACK[3]:
            flags[(z - bz) * BLACK[2] + (x - bx)] = True
    return rd.put(key, K.ok(flags))


def _release(s, rd, a, stage, released):
    """Let the held worker go (a Goto to its own cell ends at once; no player-forced job is left, so its own AI decides)."""
    now = _now(rd, a + ".w.release")
    rd.put(a + ".w.stage_release", stage)
    rd.pos(a + ".w.at_release", "w_" + a)              # the hold kept it at its start (pass 2: unheld workers wandered off)
    rd.cells(a + ".w.column", "hazardHead", [_at(c, a) for c in COLUMN])
    if a == "clear":
        rd.cells("clear.w.corridor", "hazardHead", _cells(CORRIDOR, "clear"))
    s.act.job("w_" + a, "Goto", cell=rd.at(_at(START["w"], a)))
    released[a] = now["v"] if now["state"] == K.OK else None


def _retreat(rd, a, released, retreat):
    """The worker's own retreat after its release: the destination of the Goto that Breathing.MaybeAvoid started (its
    lastAvoidTick at or after the release), or where it stands when that Goto has already ended."""
    who = "w_" + a
    if released[a] is None:
        retreat[a] = rd.put(a + ".w.retreat_to", K.unread("the release tick was not read"))
        return
    av = rd.read(a + ".w.avoid", who, S.comp(S.BREATH, "lastAvoidTick"))
    if av["state"] != K.OK:
        retreat[a] = rd.put(a + ".w.retreat_to", av)
        return
    if av["v"] < released[a]:
        return
    job = rd.read(a + ".w.retreat_job", who, "jobs.curJob.def.defName")
    if job["state"] == K.OK and job["v"] == "Goto":
        retreat[a] = rd.pos(a + ".w.retreat_to", who, "jobs.curJob.targetA.cellInt")
    else:
        retreat[a] = rd.pos(a + ".w.retreat_to", who)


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
    for a in ARMS:                                    # each worker held where it was cast until the field's plume reaches it
        s.act.job("w_" + a, "Wait", cell=rd.at(_at(START["w"], a)))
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
    for a in ARMS:                                    # the wild muffalo is walked back to its start (it cannot be held)
        s.act.job("b_" + a, "Goto", cell=rd.at(_at(START["b"], a)))
    K.play(s, 300)
    _now(rd, "now.flee")
    for a in ARMS:
        rd.cells(a + ".burned", "burnedTick", _cells(BLACK, a))
        rd.cells(a + ".safe", "blackSafe", _cells(BLACK, a))
        _regrown(s, rd, a + ".regrown", a)
    rd.cells("hot.fire", "fireNow", _cells(BLACK, "hot"))
    rd.cells("smoky_dest.hazard", "hazardHead", _cells(BLACK, "smoky_dest"))
    rd.cells("smoky_route.route_hazard", "hazardHead", [_at(c, "smoky_route") for c in ROUTE])
    rd.cells("smoky_route.black_hazard", "hazardHead", _cells(BLACK, "smoky_route"))
    with s.act.batch() as b:                          # the whole field at once: the trigger is certain for both pawns
        for a in ARMS:
            for c in _cells(FIELD, a):
                b.place("Fire", rd.at(c))
    # a frame is at most 8192 px a side at 64 px a cell (pass 2: a 40 x 140 shot was refused): two 40 x 70 tiles
    rd.shot("shot.flee0_south", (0, 0, 40, 70), "black_flee_start_south")
    rd.shot("shot.flee0_north", (0, 70, 40, 70), "black_flee_start_north")
    released, retreat = {}, {}
    for k in range(N):
        chunks = STEP // SUB if any(a in released and a not in retreat for a in ARMS) else 1
        for _ in range(chunks):
            K.play(s, STEP // chunks)
            for a in ARMS:
                if a in released and a not in retreat:
                    _retreat(rd, a, released, retreat)
        for a in ARMS:
            for p in PAWNS:
                who = "%s_%s" % (p, a)
                rd.pos("%s.%s.at%d" % (a, p, k), who)
                rd.read("%s.%s.job%d" % (a, p, k), who, "jobs.curJob.def.defName")
            if a not in released:
                st = rd.read("%s.w.stage%d" % (a, k), "w_" + a, S.BREATH + ".lastStage")
                if (st["state"] == K.OK and st["v"] >= 1) or k == RELEASE_BY:
                    _release(s, rd, a, st, released)
        if k == N // 2:
            rd.shot("shot.flee_mid_south", (0, 0, 40, 70), "black_flee_mid_south")
            rd.shot("shot.flee_mid_north", (0, 70, 40, 70), "black_flee_mid_north")
    for a in ARMS:
        if a not in retreat:                          # never released or never retreated: the rows read it as unread
            rd.put(a + ".w.retreat_to", K.unread("no retreat of the worker after its release was seen"))
            if a + ".w.avoid" not in rd.r:
                rd.read(a + ".w.avoid", "w_" + a, S.comp(S.BREATH, "lastAvoidTick"))
            for key in (a + ".w.release", a + ".w.stage_release", a + ".w.at_release"):
                if key not in rd.r:
                    rd.put(key, K.unread("the worker was never released"))
    if "clear.w.corridor" not in rd.r:
        rd.put("clear.w.corridor", K.unread("the clear worker was never released"))
    rd.cells("clear.field_fire", "fireNow", _cells(FIELD, "clear"))
    rd.read("clear.w.stage", "w_clear", S.BREATH + ".lastStage")
    rd.shot("shot.flee_end", (0, 0, 40, 56), "black_flee_end")
    K.play(s, T_COOL)
    rd.cells("hot.safe_later", "blackSafe", _cells(BLACK, "hot"))
    _regrown(s, rd, "hot.regrown_later", "hot")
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


def _spent_all_safe(safe, regrown):
    """Every cell of the black that is still spent ground (no plant regrown on it) qualifies, and one such cell exists."""
    left = [q for q, g in zip(safe, regrown) if not g]
    return len(safe) == len(regrown) and bool(left) and all(left)


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_black_spent", "every arm's black is spent ground at T_FLEE (burnedTick >= 0 on every cell)",
             lambda *b: all(t >= 0 for cells in b for t in cells), *[a + ".burned" for a in ARMS])
    R.staged("staged_black_left", "every black keeps at least one cell with no plant regrown on it (a regrown cell is not "
             "black: Fire.cs FuelRegrown), at T_FLEE and the hot black again when cool",
             lambda *g: all(not all(cells) for cells in g), *([a + ".regrown" for a in ARMS] + ["hot.regrown_later"]))
    R.staged("staged_worker_flees", "each worker stands at its start %s and coughs (breathing lastStage >= 1) when let go, "
             "and its own AI then starts the smoke retreat (lastAvoidTick at or after the release tick), in every arm"
             % (START["w"],),
             lambda *v: all(tuple(v[4 * i + 3]) == _at(START["w"], a) and v[4 * i] >= 1 and v[4 * i + 2] >= v[4 * i + 1]
                            for i, a in enumerate(ARMS)),
             *[a + ".w." + f for a in ARMS for f in ("stage_release", "release", "avoid", "at_release")])
    R.staged("staged_worker_route_clean", "the clear worker's walk north to the black is breathable when it is let go "
             "(hazardHead < %.2f over x 12..14, z 14..20)" % HARM, lambda c: max(c) < HARM, "clear.w.corridor")
    R.staged("staged_animal_flees", "the animal runs a flee job in some sample in every arm (the real trigger)",
             lambda *j: all(any(isinstance(x, str) and "Flee" in x for x in j[i * N:(i + 1) * N])
                            for i in range(len(ARMS))),
             *["%s.b.job%d" % (a, k) for a in ARMS for k in range(N)])
    R.staged("staged_hot_still_hot", "the hot black's flame left it under %d ticks before T_FLEE (still hot, not burning)"
             % COOL_TICKS, lambda now, b, f: all(0 <= now - t < COOL_TICKS for t in b) and not any(f),
             "now.flee", "hot.burned", "hot.fire")
    R.staged("staged_route_smoke", "harmful smoke (hazardHead >= %.2f) lies on the approach, none on that arm's black" % HARM,
             lambda r, b: max(r) >= HARM and max(b) < HARM, "smoky_route.route_hazard", "smoky_route.black_hazard")
    R.staged("staged_dest_smoke", "harmful smoke (hazardHead >= %.2f) lies over the smoky_dest black" % HARM,
             lambda d: max(d) >= HARM, "smoky_dest.hazard")
    R.check("safe_clear", "the shared read: every cell of the clear black that is still spent (no plant regrown on it) "
            "qualifies (cool, breathable, connected)", _spent_all_safe, "clear.safe", "clear.regrown")
    R.check("unsafe_disconnected", "no cell of the walled-off black qualifies", lambda s: not any(s), "disconnected.safe")
    R.check("unsafe_hot", "no cell of the still-hot black qualifies", lambda s: not any(s), "hot.safe")
    R.check("unsafe_smoky", "no cell of the smoky_dest black under harmful smoke (hazardHead >= %.2f) qualifies" % HARM,
            lambda s, d: any(x >= HARM for x in d) and not any(q for q, x in zip(s, d) if x >= HARM),
            "smoky_dest.safe", "smoky_dest.hazard")
    R.check("hot_requalifies", "every still-spent cell of the hot black qualifies once cool (T_FLEE + 4000)",
            _spent_all_safe, "hot.safe_later", "hot.regrown_later")
    # the worker: where its own smoke retreat sends it (positions after it would also show later idle jobs, such as
    # studying a plant that sprouted on the black, which are not the retreat)
    R.check("clear_worker_uses_black", "the retreating worker's own retreat goes onto the clear black",
            lambda c: _in_black("clear", [c]) > 0, "clear.w.retreat_to")
    for a in ARMS[1:]:
        if a == "smoky_dest":
            R.check("%s_worker_avoids" % a, "the retreating worker's own retreat never goes onto a cell of the %s black "
                    "that does not qualify (under its harmful plume)" % a,
                    lambda safe, c, a=a: _in_black(a, [c], [not q for q in safe]) == 0, a + ".safe", a + ".w.retreat_to")
            continue
        R.check("%s_worker_avoids" % a, "the retreating worker's own retreat never goes onto the %s black" % a,
                lambda c, a=a: _in_black(a, [c]) == 0, a + ".w.retreat_to")
    f, keys = _uses("clear", "b")
    R.check("clear_animal_uses_black", "the fleeing animal steps onto the clear black", lambda *v, f=f: f(*v) > 0, *keys)
    for a in ARMS[1:]:
        if a == "smoky_dest":
            f, keys = _on_unqualified(a, "b")
            R.check("%s_animal_avoids" % a, "the fleeing animal never stands on a cell of the %s black that does not "
                    "qualify (under its harmful plume)" % a, lambda *v, f=f: f(*v) == 0, *keys)
            continue
        f, keys = _uses(a, "b")
        R.check("%s_animal_avoids" % a, "the fleeing animal never stands on the %s black" % a,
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


def _idx(c):
    """A black-local cell (x, z) -> its index in _cells order."""
    return (c[1] - BLACK[1]) * BLACK[2] + (c[0] - BLACK[0])


# pass 2 (20261203T180540): a FireEcology ScorchFruit stood on clear (14,24); smoky_route's black had two more regrown cells
REGROWN = {"clear": [(14, 24)], "smoky_route": [(14, 22), (19, 23)]}
INTO, AWAY = (BLACK[0] + 2, BLACK[1] + 2), (START["w"][0] + 4, START["w"][1] + 2)   # a retreat onto / off the black


def _good():
    nb = BLACK[2] * BLACK[3]
    nf = FIELD[2] * FIELD[3]
    g = {"clear.w.stage": 0, "hot.safe_later": [True] * nb, "now.flee": 6002, "hot.fire": [False] * nb,
         "clear.field_fire": [False] * (nf - 10) + [True] * 10, "hot.regrown_later": [False] * nb,
         "clear.w.corridor": [0.03] * (CORRIDOR[2] * CORRIDOR[3])}
    g["hot.regrown_later"][0] = True                  # a sprout on the cool hot black: that cell is no longer black
    g["hot.safe_later"][0] = False
    for a in ARMS:
        g[a + ".burned"] = [3200] * nb if a != "hot" else [5700] * nb
        g[a + ".safe"] = [a in ("clear", "smoky_route")] * nb   # smoky_route: the black itself is clean, its approach is not
        g[a + ".regrown"] = [False] * nb
        for c in REGROWN.get(a, []):
            g[a + ".regrown"][_idx(c)] = True
            g[a + ".safe"][_idx(c)] = False
        g[a + ".w.stage_release"] = 1
        g[a + ".w.at_release"] = _at(START["w"], a)
        g[a + ".w.release"] = 6302
        g[a + ".w.avoid"] = 6362
        g[a + ".w.retreat_to"] = _at(INTO if a == "clear" else AWAY, a)
        for k, c in enumerate(_path(a, "b", a == "clear")):
            g["%s.b.at%d" % (a, k)] = c
            g["%s.b.job%d" % (a, k)] = "FleeAndCower" if k < 12 else "Wait_Wander"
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
    "scar_always_safe": {"disconnected.safe": [True] * _nb, "hot.safe": [True] * _nb, "hot.w.retreat_to": _at(INTO, "hot")},
    # cooled but disconnected ground selected (the pawn reaches it by a gap the read ignores)
    "disconnected_selected": dict({"disconnected.w.retreat_to": _at(INTO, "disconnected")}, **_into("disconnected", "b")),
    # a special-purpose scripted escape: both pawns go to the black whatever lies over it or on the way
    "scripted_escape": dict({"smoky_dest.w.retreat_to": _at(INTO, "smoky_dest")}, **_into("smoky_route", "b")),
    # the worker's retreat crosses the harmful approach to the smoky_route black
    "worker_through_smoke": {"smoky_route.w.retreat_to": _at(INTO, "smoky_route")},
    # smoke ignored by the shared read
    "smoke_ignored": {"smoky_dest.safe": [True] * _nb},
    # black never chosen while the ordinary route is open (black only as the sole exit)
    "black_only_sole_exit": dict({"clear.w.retreat_to": _at(AWAY, "clear")}, **_away("clear", "b")),
    # the worker's retreat alone ignores the open clear black
    "worker_ignores_black": {"clear.w.retreat_to": _at(AWAY, "clear")},
    # spent, cool, open ground left out of the shared read (a still-spent cell of the clear black does not qualify)
    "spent_cell_left_out": {"clear.safe": [True] * (_nb - 1) + [False]},
    # hot black written off for good: it never qualifies again once cool
    "never_requalifies": {"hot.safe_later": [False] * _nb},
    # the retreat ends in smoke (the worker still choking at the window's end)
    "retreat_into_smoke": {"clear.w.stage": 2},
    # the fire dies before the flagship ends
    "dead_fire": {"clear.field_fire": [False] * (FIELD[2] * FIELD[3])},
    # harmful smoke over the black ignored by the shared read
    "harmful_smoke_qualifies": {"smoky_dest.safe": [True] * _nb, "smoky_dest.hazard": [0.05] * (_nb - 1) + [0.3]},
    # the feature off (the --plant movingFireEnabled_off run): nothing qualifies, every flee is vanilla
    "moving_fire_off": dict({a + ".safe": [False] * _nb for a in ARMS},
                            **{"hot.safe_later": [False] * _nb, "clear.w.retreat_to": _at(AWAY, "clear")},
                            **_away("clear", "b")),
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
