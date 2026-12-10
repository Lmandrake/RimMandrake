"""Ignition scene sc_black, bar black (bars.md): "A fleeing pawn or animal can retreat into cooled black ground when the
route and air there are safe."

One steady ordinary wind toward bearing 0 (+x). Five matched arms stacked north (40 x 28 each, so every fire's embers
drift east inside its own arm). In each arm (local cells):
  field     grass x 0..9, z 1..12, every cell lit at T_FLEE: the real flee trigger and the smoke
  animal    a WILD muffalo at P = (12, 10), held there by a player Wait from staging (re-held at T_FLEE - 600 if it lost the
            hold). Vanilla's constant think tree ends any job, a player's too, when JobGiver_AnimalFlee gives a fire flee
            (FleeLargeFireJob: >= 60 fires within 20 cells, the closest within 10; pass 3: the flee of 6035 interrupted a
            player Goto), so the lit field ends the hold and the animal's own first decision is read: its first job and, for a
            Flee, the job's destination (targetA), which Ignition's postfix sets to the nearest black refuge
  black     a 6 x 5 grass patch (x 13..18, z 15..19) burned at +60 so it is spent and cool by T_FLEE. Every cell of it lies
            within FLEE_NEAR (24 - 10 - sqrt 2 = 12.59 cells) of P: vanilla's animal flee destination lies at least that far
            from the animal (GetFleeDestAnimal: a cell 24 - d cells out, d <= 10 the distance of the closest fire, minus one
            diagonal of rounding), so vanilla alone never sends it onto the black and every flee onto it is Ignition's choice
  home      RM_IgnitionFixture_OutsideHome keeps the station out of the home area: no colonist fights the fire
Arms: clear (nothing more); disconnected (a closed granite ring round the black); hot (every cell of the black lit at
T_FLEE - 2500, so it is spent but still hot at T_FLEE: pass 3 measured 2220 ticks from the ignition of a grass cell to its
burnedTick, so about 280 ticks old, under the 900 ticks of RM_BlackSafetyKernel.CoolTicks); smoky_route (three
RM_IgnitionFixture_TarSmoke at (9..11, 13), upwind of every cell where a shortest walk from P to the black crosses
row 13 (x 12..18): their plume lies along that row, the black two rows off it clean (pass 3: the tar plume read 0.25 to
0.50 two to nine cells downwind on its own row and at most 0.047 two rows off)); smoky_dest (TarSmoke at (12, 15..19): a
harmful plume over the black, the approach clean). The disconnected, hot and smoky arms change one thing each against clear.
"Harmful" is the harm line IgnitionMath.HarmThreshold (0.18) on hazardHead, the line blackSafe reads. No other arm's black
lies within 18 cells (RefugeSearchRadius) of an animal, and the blacks' own burn puts fewer than 60 fires within 20 cells of
it (asserted below), so no flee starts before the field is lit.
The worker clause (a colonist's smoke retreat onto a safe black) is decided offline, not here (repair 2026-12-04, the
Conductor's advice of 3:56 AM PST: live passes 2, 3 and 4 each read the worker staging INVALID, the plume at a held worker's
cell too thin to make it cough; the cheapest test that decides the bar is the test): BlackTests
black/smoke_retreat_never_ends_on_unsafe_black runs RM_BlackSafetyKernel.SmokeRetreat, the shipped choice of
Breathing.CleanAirNear, over one case per arm of this scene. Its first run found a mod fault: the retreat's ground fallback
took the still-hot black. This scene keeps the animal, whose flee is the vanilla think tree's own and only the game runs.
Samples: the game tick, burnedTick, fireNow, blackSafe and the regrown cells (a plant on the cell: Fire.cs FuelRegrown
ends its spent state) over each black at T_FLEE (and blackSafe and regrowth of the hot black again at T_FLEE + 4000); each
animal's position and job at T_FLEE before the field is lit; its first job other than the hold (read every 15 ticks), with
that job's destination, tick and the animal's cell; the animal's position and job every 60 ticks for 1200 ticks
(diagnostics, no row).
Rows:
  staged_*                  every black is spent ground and keeps a cell with nothing regrown; each animal is held at P
                            when the field is lit; its first decision is vanilla's fire flee; the hot black is still hot;
                            the smoky_route black qualifies and its approach is smoky; the smoke lies over smoky_dest
  safe_clear / unsafe_*     the shared read: every still-spent cell of the clear black qualifies; the disconnected and the
                            hot black do not; no smoky black cell qualifies
  hot_requalifies           every still-spent cell of the hot black qualifies once cool
  clear_animal_uses_black   the animal's flee destination is a cell of the clear black that qualified at T_FLEE
  <arm>_animal_avoids       in each hazard arm the destination is not on the black (smoky_dest: on no cell that does not
                            qualify)
  fire_live                 the field still burns at the window's end
The 15- and 60-tick sampling and the times are this scene's reading choices, never a mod number.
Not rows: the matched repeat after the smoke or the ring is removed (remove is not a scene verb); the look of spent ground
at play zoom (shot.*); the animal's later flees (its start is no longer held: the first flee is Ignition's whole choice;
the reassessment of a running flee is the kernel case a_running_flee_is_reassessed).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_black.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_black.py --plant movingFireEnabled_off
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "black", "sc_black", "movingFireEnabled"
STATION = dict(size=(40, 140), margin=4)
# vanilla defs read in the game's own XML (Data/Core/Defs) on 2026-12-02: RimSage was not available in this session. The job
# names read back: "Wait" (a player Wait, live pass 3 readings), "Flee" (JobDefOf.Flee, live pass 3 trace job_start) and
# "Goto" (a player Goto, the walk back of an animal that lost its hold)
VANILLA_VERIFIED = {"Fire", "Wall", "BlocksGranite", "Soil", "Muffalo", "Goto"}

ARMS = ("clear", "disconnected", "hot", "smoky_route", "smoky_dest")
OFF = {a: (0, 28 * i) for i, a in enumerate(ARMS)}
FIELD = (0, 1, 10, 12)
BLACK = (13, 15, 6, 5)
P = (12, 10)                                          # the animal's held start
# vanilla JobGiver_AnimalFlee (1.6, decompiled 2026-12-04): FleeLargeFireJob(pawn, 60, 10, 24) and GetFleeDestAnimal's first
# 17 tries at 24 - d cells (d <= 10): its destination is never nearer than this
FLEE_FIRES, FLEE_FIRE_NEAR, FLEE_DIST, FLEE_COUNT_R = 60, 10, 24, 20
FLEE_NEAR = FLEE_DIST - FLEE_FIRE_NEAR - math.sqrt(2)
REFUGE_R = 18                                         # RM_IgnitionMapComponent.RefugeSearchRadius (= AvoidSearchRadius)
SMOKE = {"smoky_route": [(9, 13), (10, 13), (11, 13)], "smoky_dest": [(12, z) for z in range(15, 20)]}
ROUTE = [(x, 13) for x in range(12, 19)]              # where a shortest walk from P to the black crosses the route smoke
T_BURN, T_FLEE, HOT_LEAD, T_COOL = 60, 6000, 2500, 4000
HOLD, REHOLD, REHOLD_STEP = 600, 540, 30              # the hold is checked HOLD ticks before T_FLEE; a lost hold is walked back
HARM = 0.18                                           # IgnitionMath.HarmThreshold: blackSafe's own harm line (hazardHead)
COOL_TICKS = 900                                      # RM_BlackSafetyKernel.CoolTicks: spent ground this young is still hot
HOME_CLEAR = [(20, 20), (20, 55), (20, 90), (20, 125)]   # OutsideHome fixtures (41 x 41 each) over the 40 x 140 station
STEP, N, SUB = 60, 20, 15
STUB_A, STUB_B = (38, 1), (38, 138)
JOB = "jobs.curJob.def.defName"


def _cells(r, arm):
    ox, oz = OFF[arm]
    return [(ox + r[0] + i, oz + r[1] + j) for j in range(r[3]) for i in range(r[2])]


def _at(c, arm):
    return (OFF[arm][0] + c[0], OFF[arm][1] + c[1])


def _rect(r, arm):
    return (OFF[arm][0] + r[0], OFF[arm][1] + r[1], r[2], r[3])


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _geometry():
    """The staging promises the rows rest on, checked on the station's own cells (an edit that breaks one stops the import)."""
    for a in ARMS:
        p, black, field = _at(P, a), _cells(BLACK, a), _cells(FIELD, a)
        assert max(_d(p, c) for c in black) < FLEE_NEAR, "a black cell vanilla's flee could reach"
        assert min(_d(p, c) for c in field) <= FLEE_FIRE_NEAR, "the field is too far to start the fire flee"
        assert sum(_d(p, c) <= FLEE_COUNT_R for c in field) >= FLEE_FIRES, "too few field fires to start the fire flee"
        others = [c for b in ARMS if b != a for c in _cells(BLACK, b)]
        assert min(_d(p, c) for c in others) > REFUGE_R, "another arm's black is inside the refuge search"
        burning = [c for b in ARMS for c in _cells(BLACK, b) if _d(p, c) <= FLEE_COUNT_R]
        assert len(burning) < FLEE_FIRES, "the blacks' own burn could start a fire flee before T_FLEE"
        assert min(_d(c, f) for c in black for f in field) > 2.25, "a fire can jump between the field and the black"
    assert all(x < ROUTE[0][0] and z == ROUTE[0][1] for x, z in SMOKE["smoky_route"]), "the route smoke is not upwind"
    assert ROUTE[0][0] <= P[0] and ROUTE[-1][0] >= BLACK[0] + BLACK[2] - 1 and P[1] < ROUTE[0][1] < BLACK[1]


_geometry()


def _now(rd, key):
    return rd.read(key, "static:Verse.Current", "gameInt.tickManager.ticksGameInt")


def _regrown(s, rd, key, arm):
    """-> one flag per cell of the arm's black (_cells order): a plant stands on it. A plant on burned ground ends the cell's
    spent state (Fire.cs FuelRegrown), so that cell is no longer black and the shared read rightly leaves it out (pass 2: a
    FireEcology ScorchFruit sprouted on the clear black). One rectangle read of def.category, then each plant's position."""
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


def _held(rd, a, pos_key, job_key):
    at = rd.pos(pos_key, "b_" + a)
    job = rd.read(job_key, "b_" + a, JOB)
    return at["state"] == K.OK and tuple(at["v"]) == _at(P, a) and job["state"] == K.OK and job["v"] == "Wait"


def _hold(s, rd):
    """Check the hold HOLD ticks before T_FLEE; an animal that lost it is walked back to P and held again on arrival. Ends at
    T_FLEE."""
    lost = []
    for a in ARMS:
        if not _held(rd, a, a + ".b.pre_at", a + ".b.pre_job"):
            s.act.job("b_" + a, "Goto", cell=rd.at(_at(P, a)))
            lost.append(a)
    played = 0
    while lost and played < REHOLD:
        K.play(s, REHOLD_STEP)
        played += REHOLD_STEP
        for a in list(lost):
            at = rd.pos(a + ".b.rehold_at", "b_" + a)
            if at["state"] == K.OK and tuple(at["v"]) == _at(P, a):
                s.act.job("b_" + a, "Wait", cell=rd.at(_at(P, a)))
                lost.remove(a)
    K.play(s, HOLD - played)


def _first_job(rd, a, seen):
    """The animal's first job other than the hold, and for a Flee its destination (the cell Ignition's postfix chose, or
    vanilla's). A failed read is kept and polled again."""
    who = "b_" + a
    j = rd.read(a + ".b.poll", who, JOB)
    if j["state"] != K.OK or j["v"] == "Wait":
        return
    seen.add(a)
    rd.put(a + ".b.first_job", j)
    _now(rd, a + ".b.flee_tick")
    rd.pos(a + ".b.flee_at", who)
    if j["v"] == "Flee":
        rd.pos(a + ".b.flee_to", who, "jobs.curJob.targetA.cellInt")
    else:
        rd.put(a + ".b.flee_to", K.unread("the animal's first job after the field was lit is %s, not Flee" % (j["v"],)))


def _ring_rect(r, arm):
    x0, z0, x1, z1 = r[0] - 1, r[1] - 1, r[0] + r[2], r[1] + r[3]
    out = [(x, z) for x in range(x0, x1 + 1) for z in (z0, z1)] + [(x, z) for z in range(z0 + 1, z1) for x in (x0, x1)]
    return [_at(c, arm) for c in out]


def contract():
    return K.standard_contract("a fleeing pawn or animal retreats onto cooled burnt ground only when its route and air are "
                               "safe",
                               ["stub_a", "stub_b"])


def stage_trial(s, rd):
    grass, things, cast = [], {}, {}
    for a in ARMS:
        grass += _cells(FIELD, a) + _cells(BLACK, a)
        cast["b_" + a] = dict(kind="Muffalo", at=_at(P, a), faction="none")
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


def read_trial(s, rd):
    for a in ARMS:                                    # each animal held until the field's fire ends the hold
        s.act.job("b_" + a, "Wait", cell=rd.at(_at(P, a)))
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
    K.play(s, HOT_LEAD - HOLD)
    _hold(s, rd)
    _now(rd, "now.flee")
    for a in ARMS:
        rd.cells(a + ".burned", "burnedTick", _cells(BLACK, a))
        rd.cells(a + ".safe", "blackSafe", _cells(BLACK, a))
        _regrown(s, rd, a + ".regrown", a)
        rd.pos(a + ".b.held", "b_" + a)
        rd.read(a + ".b.held_job", "b_" + a, JOB)
    rd.cells("hot.fire", "fireNow", _cells(BLACK, "hot"))
    rd.cells("smoky_dest.hazard", "hazardHead", _cells(BLACK, "smoky_dest"))
    rd.cells("smoky_route.route_hazard", "hazardHead", [_at(c, "smoky_route") for c in ROUTE])
    rd.cells("smoky_route.black_hazard", "hazardHead", _cells(BLACK, "smoky_route"))
    with s.act.batch() as b:                          # the whole field at once: the trigger is certain
        for a in ARMS:
            for c in _cells(FIELD, a):
                b.place("Fire", rd.at(c))
    # a frame is at most 8192 px a side at 64 px a cell (pass 2: a 40 x 140 shot was refused): two 40 x 70 tiles
    rd.shot("shot.flee0_south", (0, 0, 40, 70), "black_flee_start_south")
    rd.shot("shot.flee0_north", (0, 70, 40, 70), "black_flee_start_north")
    seen = set()
    for k in range(N):
        chunks = STEP // SUB if len(seen) < len(ARMS) else 1
        for _ in range(chunks):
            K.play(s, STEP // chunks)
            for a in ARMS:
                if a not in seen:
                    _first_job(rd, a, seen)
        for a in ARMS:                                # diagnostics: where each animal went
            rd.pos("%s.b.at%d" % (a, k), "b_" + a)
            rd.read("%s.b.job%d" % (a, k), "b_" + a, JOB)
        if k == N // 2:
            rd.shot("shot.flee_mid_south", (0, 0, 40, 70), "black_flee_mid_south")
            rd.shot("shot.flee_mid_north", (0, 70, 40, 70), "black_flee_mid_north")
    for a in ARMS:
        if a not in seen:                             # still held, or never read: the rows read it as unread
            last = rd.r.get(a + ".b.poll") or K.unread("never polled")
            why = "no job other than the hold in %d ticks after the field was lit (last read %s)" % (STEP * N, last)
            rd.put(a + ".b.first_job", K.unread(why))
            rd.put(a + ".b.flee_to", K.unread(why))
    rd.cells("clear.field_fire", "fireNow", _cells(FIELD, "clear"))
    rd.shot("shot.flee_end", (0, 0, 40, 56), "black_flee_end")
    K.play(s, T_COOL)
    rd.cells("hot.safe_later", "blackSafe", _cells(BLACK, "hot"))
    _regrown(s, rd, "hot.regrown_later", "hot")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


# ---------------------------------------------------------------- the pure half
def _in_black(arm, c, only=None):
    """-> the station cell c is on its arm's black (with `only`: on a black cell whose flag in `only`, one per cell of the
    black in _cells order, is true)."""
    bx, bz = OFF[arm][0] + BLACK[0], OFF[arm][1] + BLACK[1]
    x, z = c[0], c[1]
    if not (bx <= x < bx + BLACK[2] and bz <= z < bz + BLACK[3]):
        return False
    return only is None or bool(only[(z - bz) * BLACK[2] + (x - bx)])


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
    R.staged("staged_animal_held", "each animal waits (a player Wait) at its start %s when the field is lit, every cell of "
             "its black under %.2f cells away (vanilla's flee never lands nearer) in every arm" % (P, FLEE_NEAR),
             lambda *v: all(tuple(v[2 * i]) == _at(P, a) and v[2 * i + 1] == "Wait" for i, a in enumerate(ARMS)),
             *[a + ".b." + f for a in ARMS for f in ("held", "held_job")])
    R.staged("staged_animal_flees", "each animal's first job after the field is lit is the fire flee (Flee), in every arm",
             lambda *j: all(x == "Flee" for x in j), *[a + ".b.first_job" for a in ARMS])
    R.staged("staged_hot_still_hot", "the hot black's flame left it under %d ticks before T_FLEE (still hot, not burning)"
             % COOL_TICKS, lambda now, b, f: all(0 <= now - t < COOL_TICKS for t in b) and not any(f),
             "now.flee", "hot.burned", "hot.fire")
    R.staged("staged_route_smoke", "the smoky_route black qualifies (some cell) and is clean (hazardHead < %.2f), and "
             "harmful smoke lies on every cell where a shortest walk to it crosses row 13" % HARM,
             lambda s, r, b: any(s) and min(r) >= HARM and max(b) < HARM,
             "smoky_route.safe", "smoky_route.route_hazard", "smoky_route.black_hazard")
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
    R.check("clear_animal_uses_black", "the fleeing animal's flee destination is a cell of the clear black that qualified "
            "at T_FLEE", lambda safe, c: _in_black("clear", c, safe), "clear.safe", "clear.b.flee_to")
    for a in ARMS[1:]:
        if a == "smoky_dest":
            R.check("%s_animal_avoids" % a, "the fleeing animal's flee destination is no cell of the %s black that does "
                    "not qualify (under its harmful plume)" % a,
                    lambda safe, c, a=a: not _in_black(a, c, [not q for q in safe]), a + ".safe", a + ".b.flee_to")
            continue
        R.check("%s_animal_avoids" % a, "the fleeing animal's flee destination is not on the %s black" % a,
                lambda c, a=a: not _in_black(a, c), a + ".b.flee_to")
    R.check("fire_live", "the clear arm's field still burns at the window's end", lambda f: any(f), "clear.field_fire")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _idx(c):
    """A black-local cell (x, z) -> its index in _cells order."""
    return (c[1] - BLACK[1]) * BLACK[2] + (c[0] - BLACK[0])


# pass 2 (20261203T180540): a FireEcology ScorchFruit stood on the clear black; smoky_route's black had two more regrown cells
REGROWN = {"clear": [(13, 17)], "smoky_route": [(14, 16), (17, 18)]}
INTO = (BLACK[0], BLACK[1])                           # the black cell nearest P: Ignition's refuge
AWAY = (P[0] + 18, P[1] + 3)                          # a vanilla destination: 18.2 cells out, east of the black


def _good():
    nb = BLACK[2] * BLACK[3]
    nf = FIELD[2] * FIELD[3]
    g = {"hot.safe_later": [True] * nb, "now.flee": 6002, "hot.fire": [False] * nb,
         "clear.field_fire": [False] * (nf - 10) + [True] * 10, "hot.regrown_later": [False] * nb}
    g["hot.regrown_later"][0] = True                  # a sprout on the cool hot black: that cell is no longer black
    g["hot.safe_later"][0] = False
    for a in ARMS:
        g[a + ".burned"] = [3000] * nb if a != "hot" else [5720] * nb
        g[a + ".safe"] = [a in ("clear", "smoky_route")] * nb   # smoky_route: the black itself is clean, its approach is not
        g[a + ".regrown"] = [False] * nb
        for c in REGROWN.get(a, []):
            g[a + ".regrown"][_idx(c)] = True
            g[a + ".safe"][_idx(c)] = False
        g[a + ".b.held"] = _at(P, a)
        g[a + ".b.held_job"] = "Wait"
        g[a + ".b.first_job"] = "Flee"
        g[a + ".b.flee_to"] = _at(INTO if a == "clear" else AWAY, a)
    g["smoky_dest.hazard"] = [0.4] * nb
    g["smoky_route.route_hazard"] = [0.5] * len(ROUTE)
    g["smoky_route.black_hazard"] = [0.02] * nb
    return g


GOOD = _good()
_nb = BLACK[2] * BLACK[3]
PLANTS = {
    # a burn scar treated as inherently safe: the shared read passes the walled and the hot black, the animal is sent there
    "scar_always_safe": {"disconnected.safe": [True] * _nb, "hot.safe": [True] * _nb, "hot.b.flee_to": _at(INTO, "hot")},
    # cooled but disconnected ground selected (the animal reaches it by a gap the read ignores)
    "disconnected_selected": {"disconnected.b.flee_to": _at(INTO, "disconnected")},
    # a still-hot black chosen as the refuge while the shared read is right (pass 3's reported fault)
    "hot_black_chosen": {"hot.b.flee_to": _at(INTO, "hot")},
    # a special-purpose scripted escape: the animal goes to the black whatever lies over it or on the way
    "scripted_escape": {"smoky_dest.b.flee_to": _at(INTO, "smoky_dest"), "smoky_route.b.flee_to": _at(INTO, "smoky_route")},
    # the refuge's route air ignored: the animal is sent across the harmful approach to the smoky_route black
    "route_smoke_ignored": {"smoky_route.b.flee_to": _at(INTO, "smoky_route")},
    # smoke ignored by the shared read
    "smoke_ignored": {"smoky_dest.safe": [True] * _nb},
    # black never chosen while the ordinary route is open (black only as the sole exit)
    "black_only_sole_exit": {"clear.b.flee_to": _at(AWAY, "clear")},
    # spent, cool, open ground left out of the shared read (a still-spent cell of the clear black does not qualify)
    "spent_cell_left_out": {"clear.safe": [True] * (_nb - 1) + [False]},
    # hot black written off for good: it never qualifies again once cool
    "never_requalifies": {"hot.safe_later": [False] * _nb},
    # the fire dies before the flagship ends
    "dead_fire": {"clear.field_fire": [False] * (FIELD[2] * FIELD[3])},
    # harmful smoke over the black ignored by the shared read
    "harmful_smoke_qualifies": {"smoky_dest.safe": [True] * _nb, "smoky_dest.hazard": [0.05] * (_nb - 1) + [0.3]},
    # the feature off (the --plant movingFireEnabled_off run): no spent mark, nothing qualifies, every flee is vanilla's
    "moving_fire_off": dict({a + ".safe": [False] * _nb for a in ARMS}, **{a + ".burned": [-1] * _nb for a in ARMS},
                            **{"hot.safe_later": [False] * _nb, "clear.b.flee_to": _at(AWAY, "clear")}),
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
