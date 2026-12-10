"""Ignition scene sc_whole_fire, bar whole_fire: "A player can read a turning fire, pull a crew into clean air and reclaim
supplies after the ash settles."

Staged on soil: a grass bank (x 4..18, z 4..23) with a two-cell gravel break (x 19..20, z 4..18) and a far grass bank
beyond it (x 21..23); RM_IgnitionFixture_WindScript_TurnNorth (toward +x, toward +z from +1500); a lighter who lights the
bank at (8, 11) (RM_IgnitionLightFire) and is then held at (1, 11); a crew of two held with Wait north of the bank at
(10, 25) and (12, 25), in the turned plume; RM_IgnitionFixture_OutsideHome at (19, 14) keeps x -1..39 out of the home
area (nobody beats the fire, and ash may bury the stack at x 35: it buries nothing in the home area); two matched granite refuges with a roof each
(RM_IgnitionFixture_RoofRoomWhole): refuge A's clean entry is open (door west), refuge B's same entry is shut (a wall) so
its only door is on the far side (the shut-entry control); a marked steel stack under a declared ash fall
(RM_IgnitionFixture_AshPlumeWhole) north of it; a tar source (RM_IgnitionFixture_TarSmoke) declared only at +2600, its
probe read before and after (the absent-declaration control).
Samples: P1 +1400 (before the turn), P2 +2600, T +3000, END +6600 (the ash fall ended at +6000), SW after a sweep
(RM_SweepAsh). O: from +1500 (the turn) the crew's lung dose is read every 30 ticks; the retreat order (vanilla Goto to a
cell inside each refuge) is given on the first read where both doses are above 0 (the player reads the turned plume on
his crew), at the latest at +2700; the walk is read every 30 ticks for 30 samples after it. Every held pawn is walked back
and held with Wait every 300 ticks (a pawn is given Wait only while it stands on its cell).
Rows (each a clause of the expect or the control):
  ran_east / turned_north      cells lit by P1 (litTick) lie east of the ignition more than north or south of it; cells
                               first lit between P1 and P2 lie north of the P1 lit cells more than east of them
  front_continues              the front still has cells at P1 and at P2 (one front, not a restaged one)
  footprint_spent              each cell burned by P1 keeps its burn tick at P2 and at END (no reburn)
  break_holds                  no cell of the far bank burns
  smoke_follows_plume          at P1 the east probes read more smoke than the north probes; at P2 the reverse
  plume_carries_P2             at P2 the north probes read at least a tenth of the densest smoke over the bank
  crew_no_collapse_A/B         lastStage < 4 at every sample
  crew_sheltered_A/B           each crew pawn ends inside its refuge and Mobile
  shut_entry_detour            B is seen east of its refuge (the far door) before it is first inside, later than A
  refuge_clear_P1/P2/END       each refuge's interior reads under an eighth of the plume probes' smoke
  no_invented_tar / tar_declared   before its declaration the tar cell has no tar smoke, no burn and no ember; after, tar
  native_loop                  the lighter is still Mobile at END
  mound_marks_payload / sweep_recovers_payload   one mound holds the stack's ThingID; the sweep gives the same stack once
Left out: the reload clauses (the same ember, warning and queued order continuing once across a save and load, and the
reload-versus-no-reload comparison): the scene library's reload verb is not built
(RIMMANDRAKE_BUILD_LOAD_CROSSING_ACT_REBINDS_ALIASES). The ember landing on a dry and a wet bank: sc_embers decides it
(bank_lit_across_break, wet_unlit); this bar needed the ember only as the flight the reload clause carries. The alternate
order walk (shelter first, then a controlled fire and a sweep) is a second keeper walk of the same mechanics; its parts are
the rows above. Looks are for the fresh judge (shots).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_whole_fire.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_whole_fire.py --plant movingFireEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import whole_reads as W  # noqa: E402

BAR, SCENE, FEATURE = "whole_fire", "sc_whole_fire", "movingFireEnabled"
STATION = dict(size=(40, 30), margin=4)
VANILLA_VERIFIED = {"Wall", "Door", "BlocksGranite", "Steel", "Colonist", "Soil", "Gravel", "Goto"}   # Data/Core XML, 2026-12-02
EIGHTH = 1.0 / 8.0                                  # a player-readable share: an eighth of the plume is clear air


def _rect(x0, x1, z0, z1):
    return [(x, z) for z in range(z0, z1 + 1) for x in range(x0, x1 + 1)]


def _ring(x0, x1, z0, z1):
    return [c for c in _rect(x0, x1, z0, z1) if c[0] in (x0, x1) or c[1] in (z0, z1)]


IGNITE, LIGHTER, LIGHTER_REST = (8, 11), (5, 11), (1, 11)
# The bank runs to z 23 and the ignition sits at x 8 (repair 2026-12-03): with the pass-1 bank (z ..18, ignition x 5) the
# cells first lit between P1 and P2 drifted east (the bank east of the P1 front was still unlit) and the north run was
# cut at z 18; the arrival model fitted to the pass-1 trace (mean error 118 ticks over 225 cells) gives this geometry
# turned_north +0.31 cells and ran_east +1.29 cells at the worst of 1155 rate, wind and P2 cases (scratch
# whole_fire_repair/model.py, sweep2.py), the pass-1 geometry -2.33 (live -1.76).
BANK, FAR = _rect(4, 18, 4, 23), _rect(21, 23, 4, 18)
EDGE = [(18, z) for z in range(4, 19)]               # the bank's last column before the break
PROBE_E, PROBE_N = [(24, 13), (24, 14), (24, 16)], [(8, 25), (11, 25), (14, 25)]
DOOR_A, SHUT_B, DOOR_B = (26, 21), (26, 7), (32, 7)
WALLS_A = [c for c in _ring(26, 32, 18, 24) if c != DOOR_A]
WALLS_B = [c for c in _ring(26, 32, 4, 10) if c != DOOR_B]   # SHUT_B is one of these: the shut clean entry
IN_A, IN_B = (27, 19, 5, 5), (27, 5, 5, 5)           # the interiors (x, z, w, h)
GO = {"A": (28, 22), "B": (28, 8)}
INSIDE = {"A": [(28, 20), (30, 22)], "B": [(28, 6), (30, 8)]}
# In the turned plume, north of the bank (pass 1 held them at x 24 east of it: smoke 0.008 there at P1, under the
# kernel's harmful-air floor 0.05, so the dose stayed 0 and staged_exposed read INVALID).
CREW = {"A": (10, 25), "B": (12, 25)}
HOME_CLEAR = (19, 14)                                # OutsideHome: x -1..39, z -6..34 (41 x 41 centred) holds the 40 x 30
# station whole, PAY included: ash buries nothing in the home area (repair 2026-12-04, visit 2: at (14, 11) the fixture
# covered x -6..34, the stack at x 35 stayed home and loose, and mound_marks_payload read FAIL for the site)
# The tar source stands in the south-west corner, upwind of the bank in both winds (repair 2026-12-04, Test Pilot sitting:
# at (2, 26) it stood inside the bank's turned plume once a fire's smoke left its own inflow (7621b0cb): the north probes
# read 2.8 there, the cell showed its dominant material, grass, and tar_declared read FAIL for the site).
TAR, TAR_PROBE = (2, 2), (2, 3)
PLUME, PAY = (35, 14), (35, 17)
ANCHORS = {"anchor_a": (0, 29), "anchor_b": (39, 29)}
P1_AT, P2_AT, T_AT, END_AT, SWEEP = 1400, 2600, 3000, 6600, 1200
TURN_AT = 1500                                       # the fixture's turn (WindScript_TurnNorth)
POLL_EVERY, ORDER_BY = 30, 2700                      # the dose is read every 30 ticks from the turn; the order at the latest
# at +2700 (the arrival model puts the fire at z 23, two cells from the crew, at +1816..+3424 over its rate range)
WALK_STEP, WALK_N = 30, 30                           # a colonist crosses a cell in ~13 ticks: 30 ticks sees B's ~6-cell
# approach to its far door at least twice (pass 1 sampled every 60 ticks)
HOLD_EVERY = 300                                     # sc_shelter's hold cadence
DOSE = "comp<RM_CompBreathingWatch>.dose"


def contract():
    return K.standard_contract("a player reads a turning fire, pulls a crew into clean air and reclaims supplies",
                               sorted(ANCHORS))


def _on(got, cell):
    return got.get("state") == K.OK and tuple(got.get("v") or ()) == tuple(cell)


def _above_zero(got):
    v = got.get("v")
    return got.get("state") == K.OK and isinstance(v, (int, float)) and v > 0


def stage_trial(s, rd):
    things = {k: dict(thing="Wall", at=c, stuff="BlocksGranite") for k, c in ANCHORS.items()}
    things.update({
        "grass": dict(thing="Plant_Grass", at=BANK + FAR),
        "wind": dict(thing="RM_IgnitionFixture_WindScript_TurnNorth", at=(1, 1)),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=HOME_CLEAR),
        "walls_a": dict(thing="Wall", at=WALLS_A, stuff="BlocksGranite"),
        "walls_b": dict(thing="Wall", at=WALLS_B, stuff="BlocksGranite"),
        "door_a": dict(thing="Door", at=DOOR_A, stuff="BlocksGranite"),
        "door_b": dict(thing="Door", at=DOOR_B, stuff="BlocksGranite"),
        "roof_a": dict(thing="RM_IgnitionFixture_RoofRoomWhole", at=(29, 21)),
        "roof_b": dict(thing="RM_IgnitionFixture_RoofRoomWhole", at=(29, 7)),
        "plume": dict(thing="RM_IgnitionFixture_AshPlumeWhole", at=PLUME),
        "pay": dict(thing="Steel", at=PAY),
    })
    K.stage(s, rd, station=STATION, things=things,
                   cast={"lighter": dict(kind="Colonist", at=LIGHTER), "crewA": dict(kind="Colonist", at=CREW["A"]),
                         "crewB": dict(kind="Colonist", at=CREW["B"])},
                   terrain={"soil": dict(rect=(0, 0, 40, 30), terrain="Soil"),
                            "break": dict(rect=(19, 4, 2, 15), terrain="Gravel")})


def read_trial(s, rd):
    rd.read("t0.pay.id", "pay", "thingIDNumber")
    rd.read("t0.pay.count", "pay", "stackCount")
    s.act.job("lighter", "RM_IgnitionLightFire", cell=rd.at(IGNITE))
    # where each held pawn is held now (the crew: its start until the order, its refuge cell after it)
    st = {"order": None, "walked": 0, "at": {"crewA": CREW["A"], "crewB": CREW["B"]}}
    for p, c in st["at"].items():
        s.act.job(p, "Wait", cell=rd.at(c))

    def air(ph):
        rd.cells(ph + ".probeE", "smokeHead", PROBE_E)
        rd.cells(ph + ".probeN", "smokeHead", PROBE_N)
        for k in ("A", "B"):
            rd.cells("%s.in%s" % (ph, k), "smokeHead", INSIDE[k])

    def crew(ph):
        for k in ("A", "B"):
            rd.read("%s.%s.stage" % (ph, k), "crew" + k, "comp<RM_CompBreathingWatch>.lastStage")

    def hold(p, cell):
        """Walk `p` back to `cell`, or hold it there with Wait when it stands on it (sc_shelter's _hold)."""
        s.act.job(p, "Wait" if _on(rd.pos("hold.%s.at" % p, p), cell) else "Goto", cell=rd.at(cell))

    def p1():
        rd.cells("P1.lit", "litTick", BANK)
        rd.cells("P1.bank", "burnedTick", BANK)
        rd.map_field("P1.front", "frontCellCount")
        air("P1")
        crew("P1")
        rd.shot("shot.P1", (0, 0, 40, 30), "whole_fire_P1_east")

    def p2():
        rd.cells("P2.lit", "litTick", BANK)
        rd.cells("P2.bank", "burnedTick", BANK)
        rd.map_field("P2.front", "frontCellCount")
        air("P2")
        rd.cells("P2.core", "smokeHead", BANK)
        rd.map_field("pre.tar.mat", "smokeMaterial", TAR_PROBE)
        rd.map_field("pre.tar.burn", "burnedTick", TAR)
        rd.map_field("pre.tar.ember", "emberLitTick", TAR)
        rd.shot("shot.P2", (0, 0, 40, 30), "whole_fire_P2_turned")
        s.act.place("RM_IgnitionFixture_TarSmoke", rd.at(TAR))

    def tar():
        rd.map_field("T.tar.mat", "smokeMaterial", TAR_PROBE)
        air("T")
        crew("T")

    phases = {P1_AT: p1, P2_AT: p2, T_AT: tar}

    def order(t):
        st["order"] = t
        rd.put("O.tick", K.ok(t))
        crew("O")
        st["at"] = {"crewA": GO["A"], "crewB": GO["B"]}
        for p, c in st["at"].items():
            s.act.job(p, "Goto", cell=rd.at(c))

    def walk_sample():
        i = st["walked"]
        for k in ("A", "B"):
            if _on(rd.pos("W%02d.%s.pos" % (i, k), "crew" + k), GO[k]):
                s.act.job("crew" + k, "Wait", cell=rd.at(GO[k]))
        crew("W%02d" % i)
        st["walked"] = i + 1
        if st["walked"] == 20:
            rd.shot("shot.walk", (20, 0, 20, 30), "whole_fire_retreat")

    def walk_due():
        return st["order"] + WALK_STEP * (st["walked"] + 1) if st["order"] is not None and st["walked"] < WALK_N else None

    def nxt(t):
        due = [a for a in phases if a > t] + [END_AT, (t // HOLD_EVERY + 1) * HOLD_EVERY]
        if st["order"] is None:
            due.append(max(TURN_AT, (t // POLL_EVERY + 1) * POLL_EVERY))
        elif walk_due() is not None:
            due.append(walk_due())
        return min(due)

    t = 0
    while t < END_AT:
        n = nxt(t)
        K.play(s, n - t)
        t = n
        if t >= END_AT:
            break
        if t in phases:
            phases[t]()
        if st["order"] is None and t >= TURN_AT and t % POLL_EVERY == 0:
            a, b = rd.read("O.A.dose", "crewA", DOSE), rd.read("O.B.dose", "crewB", DOSE)
            if (_above_zero(a) and _above_zero(b)) or t >= ORDER_BY:
                order(t)
        elif walk_due() == t:
            walk_sample()
        if t % HOLD_EVERY == 0 and st["order"] != t:
            for p, c in st["at"].items():
                hold(p, c)
            if t >= 300:                             # the lighter's RM_IgnitionLightFire ended at +126 in pass 1
                hold("lighter", LIGHTER_REST)
    rd.cells("END.bank", "burnedTick", BANK)
    rd.cells("END.far", "burnedTick", FAR)
    rd.cells("END.edge", "burnedTick", EDGE)
    rd.cells("END.inA", "smokeHead", INSIDE["A"])
    rd.cells("END.inB", "smokeHead", INSIDE["B"])
    crew("END")
    for k in ("A", "B"):
        rd.pos("END.%s.pos" % k, "crew" + k)
        rd.read("END.%s.health" % k, "crew" + k, "health.healthState")
    rd.read("END.lighter.health", "lighter", "health.healthState")
    W.things(s, rd, "END.pay.loose", PAY, "Steel", 1)
    W.mound(s, rd, "END.pay", PAY)
    rd.shot("shot.END", (0, 0, 40, 30), "whole_fire_END_settled")
    s.act.job("lighter", "RM_SweepAsh", cell=rd.at(PAY))
    rd.read("SW.job_started", "lighter", "jobs.curJob.def.defName")
    for _ in range(SWEEP // HOLD_EVERY):             # the crew stays held while the lighter sweeps
        for p, c in st["at"].items():
            hold(p, c)
        K.play(s, HOLD_EVERY)
    W.things(s, rd, "SW.pay.loose", PAY, "Steel", 1)
    W.mound(s, rd, "SW.pay", PAY)
    rd.read("SW.pay.count", "pay", "stackCount")
    rd.shot("shot.SW", (30, 12, 10, 10), "whole_fire_reclaimed")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


# ---------------------------------------------------------------- the pure half
def _lit(v):
    """The bank cells a fire has stood on (litTick >= 0; burnedTick is the spend tick, about 2200 ticks later for
    grass: pass 1 read no burnedTick at P1 though the trace lit (5, 11) at +126)."""
    return [c for c, t in zip(BANK, v) if t is not None and t >= 0]


def _centre(cells):
    return (K.mean([c[0] for c in cells]), K.mean([c[1] for c in cells])) if cells else None


def _ran_east(p1):
    b = _lit(p1)
    c = _centre(b)
    return bool(b) and c[0] - IGNITE[0] > abs(c[1] - IGNITE[1])


def _turned_north(p1, p2):
    old = set(_lit(p1))
    new = [c for c in _lit(p2) if c not in old]
    if not old or not new:
        return False
    c0, c1 = _centre(list(old)), _centre(new)
    return c1[1] - c0[1] > abs(c1[0] - c0[0])


def _kept(p1, later):
    return all(later[i] == t for i, t in enumerate(p1) if t is not None and t >= 0)


def _first_in(rd_pos, box):
    for i, p in enumerate(rd_pos):
        if W.inside(_cell(p), box):
            return i
    return None


def _cell(p):
    return tuple(p) if isinstance(p, (list, tuple)) and len(p) == 2 else None


def _walk(k):
    return ["W%02d.%s.pos" % (i, k) for i in range(WALK_N)]


def _stages(k):
    return ["%s.%s.stage" % (ph, k) for ph in ["P1", "O"] + ["W%02d" % i for i in range(WALK_N)] + ["T", "END"]]


def _detour(*v):
    a, b = v[:WALK_N], v[WALK_N:]
    ia, ib = _first_in(a, IN_A), _first_in(b, IN_B)
    if ia is None or ib is None or ib <= ia:
        return False
    return any(_cell(p) is not None and _cell(p)[0] >= DOOR_B[0] for p in b[:ib])


def _clear(n, a, b):
    return all(x < EIGHTH * K.mean(n) for x in list(a) + list(b))


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_payload", "the marked stack is there with its count", lambda c: c > 0, "t0.pay.count")
    R.staged("staged_exposed", "the crew is really exposed when the order is given (lung dose above 0 for both, O)",
             lambda a, b: a > 0 and b > 0, "O.A.dose", "O.B.dose")
    R.staged("staged_front_at_break", "the fire reached the break (a cell of the bank's last column burned by END)",
             lambda e: any(t >= 0 for t in e), "END.edge")
    R.check("ran_east", "before the turn the lit cells lie east of the ignition more than north or south of it (P1)",
            _ran_east, "P1.lit")
    R.check("turned_north", "after the turn the newly lit cells lie north of the earlier lit cells more than east of them "
            "(P2)", _turned_north, "P1.lit", "P2.lit")
    R.check("front_continues", "the same front still has cells at P1 and P2", lambda a, b: a > 0 and b > 0,
            "P1.front", "P2.front")
    R.check("footprint_spent", "every cell burned by P1 keeps its burn tick at P2 and END (the spent footprint does not "
            "reburn)", lambda p1, p2, e: _kept(p1, p2) and _kept(p1, e), "P1.bank", "P2.bank", "END.bank")
    R.check("break_holds", "the break holds: no cell of the far bank burns (END)", lambda v: all(t < 0 for t in v), "END.far")
    R.check("smoke_follows_P1", "before the turn the east probes read more smoke than the north probes (P1)",
            lambda e, n: K.mean(e) > K.mean(n), "P1.probeE", "P1.probeN")
    R.check("smoke_follows_P2", "after the turn the north probes read more smoke than the east probes (P2)",
            lambda e, n: K.mean(n) > K.mean(e), "P2.probeE", "P2.probeN")
    # the plume leaves the fire (Test Pilot sitting 2026-12-04): with the fire's own inflow holding its smoke, the walk
    # save read 16.07 over the bank and visit 2 read 0.026, 0.065, 0.010 at these probes, and smoke_follows_P2 passed.
    # A tenth of the densest smoke over the bank still paints at half strength or more (RM_SmokePaint.FullDensity).
    R.check("plume_carries_P2", "the turned plume carries the fire's smoke out: the north probes read at least a tenth "
            "of the densest smoke over the bank (P2)", lambda n, core: max(core) > 0 and K.mean(n) >= 0.1 * max(core),
            "P2.probeN", "P2.core")
    for k in ("A", "B"):
        R.check("crew_no_collapse_" + k, "crew %s never collapses (lastStage below 4 at every sample)" % k,
                lambda *v: all(x < 4 for x in v), *_stages(k))
        R.check("crew_sheltered_" + k, "crew %s ends inside its refuge and Mobile (END)" % k,
                lambda p, h, box=(IN_A if k == "A" else IN_B): W.inside(_cell(p), box) and h == "Mobile",
                "END.%s.pos" % k, "END.%s.health" % k)
    R.check("shut_entry_detour", "with its clean entry shut, B reaches the refuge through its far door: seen east of the "
            "refuge before it is first inside, and later than A", _detour, *(_walk("A") + _walk("B")))
    for ph in ("P1", "P2", "T"):
        R.check("refuge_clear_" + ph, "both refuges read under an eighth of the plume probes' mean smoke inside (%s)" % ph,
                _clear, ph + (".probeE" if ph == "P1" else ".probeN"), ph + ".inA", ph + ".inB")
    R.check("refuge_clear_END", "both refuges still read under an eighth of the plume's smoke at P2 (END)",
            _clear, "P2.probeN", "END.inA", "END.inB")
    R.check("no_invented_tar", "before its declaration the tar cell has no tar smoke, no burn and no ember",
            lambda m, b, e: m != 1 and b < 0 and e < 0, "pre.tar.mat", "pre.tar.burn", "pre.tar.ember")
    R.check("tar_declared", "once declared, the tar source's smoke reads as tar (T)", lambda m: m == 1, "T.tar.mat")
    R.check("native_loop", "the lighter is still Mobile after the fire (END)", lambda h: h == "Mobile", "END.lighter.health")
    R.check("mound_marks_payload", "one mound marks the marked stack: its contentIds hold the ThingID, the stack is off the "
            "map (END)", lambda n, ids, loose, t: len(n) == 1 and t in W.nums(ids) and W.nums(loose) == [],
            "END.pay.mounds", "END.pay.payload", "END.pay.loose", "t0.pay.id")
    R.staged("staged_sweep_started", "the lighter starts the RM_SweepAsh order",
             lambda j: j == "RM_SweepAsh", "SW.job_started")
    R.check("sweep_recovers_payload", "the sweep recovers the same stack once with the same count, and no mound (SW)",
            lambda n, loose, c, t, c0: len(n) == 0 and W.nums(loose) == [t] and c == c0,
            "SW.pay.mounds", "SW.pay.loose", "SW.pay.count", "t0.pay.id", "t0.pay.count")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _bank(burn):
    return [burn.get(c, -1) for c in BANK]


def _good():
    lit1 = {c: 126 + 127 * (c[0] - 8) + 330 * abs(c[1] - 11) for c in _rect(8, 15, 9, 13)}
    lit2 = dict(lit1)
    lit2.update({c: 1500 + 127 * (c[1] - 14) for c in _rect(8, 15, 14, 21)})
    p1 = {c: 600 + 20 * (c[0] - 8) for c in _rect(8, 12, 10, 12)}       # spent cells (burnedTick)
    p2 = dict(p1)
    p2.update({c: 2200 + 20 * (c[1] - 13) for c in _rect(8, 12, 13, 16)})
    end = dict(p2)
    end.update({c: 3000 for c in _rect(13, 18, 9, 23)})
    g = {"t0.pay.id": 4242, "t0.pay.count": 75, "P1.lit": _bank(lit1), "P2.lit": _bank(lit2),
         "P1.bank": _bank(p1), "P2.bank": _bank(p2), "END.bank": _bank(end),
         "P1.front": 30, "P2.front": 24, "O.A.dose": 0.3, "O.B.dose": 0.25,
         "P1.probeE": [0.6, 0.5, 0.4], "P1.probeN": [0.05, 0.04, 0.03], "P2.probeE": [0.1, 0.1, 0.05],
         "P2.probeN": [0.7, 0.6, 0.5], "P2.core": [1.0] * len(BANK),
         "T.probeE": [0.1, 0.1, 0.05], "T.probeN": [0.6, 0.6, 0.5],
         "END.far": [-1] * len(FAR), "END.edge": [3000] * len(EDGE), "pre.tar.mat": 0, "pre.tar.burn": -1,
         "pre.tar.ember": -1, "T.tar.mat": 1, "END.lighter.health": "Mobile",
         "END.pay.mounds": ["thing:RM_Dunes_BuriedCache9000"], "END.pay.payload": ["Steel4242"], "END.pay.loose": [],
         "SW.job_started": "RM_SweepAsh", "SW.pay.mounds": [], "SW.pay.payload": [], "SW.pay.loose": ["thing:Steel4242"], "SW.pay.count": 75}
    for ph in ("P1", "P2", "T"):
        g[ph + ".inA"], g[ph + ".inB"] = [0.0, 0.0], [0.0, 0.01]
    g["END.inA"], g["END.inB"] = [0.0, 0.0], [0.0, 0.0]
    # A: east along the bank's north side to its open west door; B: round refuge A to the far door of refuge B
    walk_a = [(12, 25), (14, 25), (16, 24), (18, 24), (20, 24), (22, 23), (24, 22), (25, 21), (27, 21), (28, 22)]
    walk_b = [(14, 25), (16, 25), (18, 25), (20, 25), (22, 25), (24, 25), (26, 25), (28, 25), (30, 25), (32, 25),
              (33, 23), (33, 21), (33, 19), (33, 17), (33, 15), (33, 13), (33, 11), (33, 9), (33, 7), (32, 7),
              (31, 7), (29, 8), (28, 8)]
    walk_a += [GO["A"]] * (WALK_N - len(walk_a))
    walk_b += [GO["B"]] * (WALK_N - len(walk_b))
    for i in range(WALK_N):
        g["W%02d.A.pos" % i], g["W%02d.B.pos" % i] = tuple(walk_a[i]), tuple(walk_b[i])
    for k in ("A", "B"):
        for key in _stages(k):
            g[key] = 1
        g["END.%s.pos" % k] = tuple(GO[k])
        g["END.%s.health" % k] = "Mobile"
    for k in ("shot.P1", "shot.walk", "shot.P2", "shot.END", "shot.SW"):
        g[k] = "fake.png"
    return g


GOOD = _good()
_g = GOOD
PLANTS = {
    # a prescripted front: it keeps running east after the wind turned north
    "prescripted_front": {"P2.lit": [t if t >= 0 or c not in _rect(16, 18, 9, 13) else 1700
                                     for c, t in zip(BANK, _g["P1.lit"])]},
    # nothing stood on the bank before the turn (the ignition failed, or only a spent field was read)
    "front_never_lit": {"P1.lit": [-1] * len(BANK)},
    # the fire jumps the prepared break into the far bank
    "break_jumped": {"END.far": [3200] + [-1] * (len(FAR) - 1)},
    # the clean-looking refuge fills with the plume's smoke
    "smoke_in_refuge": {"T.inA": [0.4, 0.5]},
    # the retreat is too slow: B collapses on the detour
    "crew_collapsed": {"W03.B.stage": 4},
    # the crew is ordered in but walks back out into the plume (no shelter at END)
    "crew_left_refuge": {"END.A.pos": CREW["A"]},
    # the shut entry is walked through: B is inside as soon as A, never seen at the far door
    "shut_door_ignored": {"W%02d.B.pos" % i: GO["B"] for i in range(WALK_N)},
    # the spent footprint reburns (a restaged front)
    "footprint_reburns": {"END.bank": [t if t < 0 else t + 4000 for t in _g["END.bank"]]},
    # the fire's own inflow holds its smoke over the bank (the live readings of 2026-12-04 before 7621b0cb: the north
    # probes still read more than the east probes, so only plume_carries_P2 sees it)
    "smoke_held_over_fire": {"P2.probeN": [0.026, 0.065, 0.010], "P2.probeE": [0.005, 0.004, 0.002],
                             "P2.core": [16.07] + [1.0] * (len(BANK) - 1)},
    # tar smoke appears before anything declared it
    "invented_tar": {"pre.tar.mat": 1},
    # the sweep spawns a replacement stack instead of the buried one
    "replacement_payload": {"SW.pay.loose": ["thing:Steel5555"]},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
