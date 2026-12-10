"""Ignition scene sc_cover, bar cover: a moving pawn can use a smoke bank as cover -- the existing shot report worsens for an
eligible shot through the bank and gas-blockable targeting fails only while the bank intersects the firing line; targeting
returns as the line clears; native BlindSmoke and Ignition smoke each give the one existing smoke response, never two.

Staged: calm weather (RM_IgnitionFixture_WindScript_Calm) and seven matched walled lanes (inside x 1..38, z0+1..z0+9,
pitch 10, firing line z0+5). Each lane: a
Turret_Sniper (2 x 2 at (2, line); the one vanilla gun turret the SHIP Cherry Picker list keeps; its minimum range 11.9 is
short of the crossing) on two PowerConduits (its own cells (2, line) and (2, line+1)), UNPOWERED until the crossing order, when
its VanometricPowerCell (1 x 2, a power transmitter) is placed on the free cells (2, line+2) and (2, line+3), touching the
conduit at (2, line+1), so vanilla's net joins it to the turret; the shot preview RM_IgnitionFixture_ShotPreview at
(4, line+2) (every 30 ticks vanilla's ShotReport.HitReportFor for that turret aimed at the crosser: the hit chance a player
reads when aiming), a hostile Villager crosser held on (36, line) from staging, then at the order walked to (18, line) (the
crossing) with FleeAndCower and held there (Wait on the cell, FleeAndCower back to it when off it, every 60 ticks).
(Repair 2026-12-03, live pass 1: colonist shooters ordered to AttackStatic fired no shot in four lanes, so no report was
made, and the free crossers wandered off the line, where the overlap and shift turrets found them past the smoke.)
(Repair 2026-12-03, live pass 2: the crossers wandered free for the first 300 ticks while the turrets were already powered;
the native, ignition and shift crossers stepped out of the smoke's shadow (to z+3, z-3, z-4) and were found 46-49 ticks
later, and the clear, native, offline, shift and overhead turrets killed theirs before the order (265-279, 921), so the ids
read after the 300 ticks were unread; and a Goto that succeeded left the crosser wandering until the next hold tick
(GotoWander at 556, 577, 603). Now: ids are read at staging; no turret can search before the order (an unpowered
Building_TurretGun is not Active: no TryStartShootSomething, 1.6.4871); each crosser starts its walk on its line, which lies
in every smoked lane's shadow (offline instrument pass3prep/cover/tools/walk_check.py, a port of vanilla gas-blockable
sight: 0 of 19 walk cells seen in each smoked lane, 19 of 19 seen in each cleared lane); FleeAndCower ends in a 1200-tick
cower on the cell instead of a wander (JobDriver_FleeAndCower; it ends early only for a hostile searcher within 8 cells,
FleeUtility.ShouldFleeFrom: the turret is 15 away).)
(Repair 2026-12-04, live pass 3: the bridge refused the order's power cell in all seven lanes ("place VanometricPowerCell:
3,8: refused", 0 placed), because a third conduit stood at (2, line+2): a power transmitter spawned on a conduit wipes it
(GenSpawn.SpawningWipes), and the scene's place never wipes. No turret was powered, so none searched or found (every
t1.search -1) and every row that needs a find read -1. The crossers walked and cowered as ordered. Now nothing is staged
on the cell's footprint (_stage refuses it; offline instrument pass4prep/cover/tools/place_check.py: 0 of 7 places
refused, 7 of 7 on the pass-3 staging), and staged_power reads every turret's CompPowerTrader off before the order and on
after it.) The smoke, 8 cells from the turret: clear
(none); native (RM_IgnitionFixture_GasHold_BlindSmoke at (11, line) and (11, line+1), across both firing lines);
ignition (RM_IgnitionFixture_SmokeBank centred (10, line+1), its 3 x 3 covering both lines); overlap (both); offline (the same bank centred (10, line+3), off the line);
overhead (RM_IgnitionFixture_SmokeBank_Overhead centred (10, line+1): the same footprint in the overhead layer);
shift (RM_IgnitionFixture_SmokeBank_Shift, rot south, centred (10, line+1), moving 4 cells south at +1500). Reads are the
stored fields Ignition's postfixes write on the vanilla paths (RM_CompShotWatch: Verse.ShotReport.HitReportFor and
AttackTargetFinder.BestAttackTarget); a method result is never read. Rows:
  staged_*              no turret found a target before the crossing order; every turret was unpowered before it and powered
                        after it; every crosser stood on its line at the order and
                        every smoke-covered crosser on its crossing cell at +1200; every turret searched gas-blockably after it; every
                        turret's shot report was made after the crossing order; each lane's smoke is where it should be on and off
                        the line (head height, native gas, overhead layer); the shift bank moved off the line
  clear_baseline        the clear lane's report: smoke factor 1, source clear
  ignition_worsens      the ignition lane's report: factor < 1, source Ignition, hit chance under the clear lane's
  native_response       the native lane's report: factor < 1, source BlindSmoke
  one_response          the ignition factor equals the native factor (one existing smoke response)
  overlap_no_second     the overlap lane: source both, factor equal to the native factor (never multiplied)
  offline_clear / overhead_clear   factor 1, source clear, and the turret found the crosser
  turret_blocked_*      native, ignition and overlap turrets searched and never found the crosser while the bank stood
  clear_acquires        the clear turret found this lane's crosser after the crossing
  shift_returns         the shift turret found nothing while the bank stood and found the crosser after the bank moved
  report_matches_targeting   in every lane, a clear report (factor 1) goes with a found target and a smoked one with none
Left out (unlaid): the exempt weapon and the unflagged target search (no exempt weapon def or unflagged searcher has been
verified offline; RimSage was unavailable this run); the moving pawn's visible use of the bank (the judge's look).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_cover.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_cover.py --plant smokeCoverEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "cover", "sc_cover", "smokeCoverEnabled"
STATION = dict(size=(40, 71), margin=4)
VANILLA_VERIFIED = {"Wall", "BlocksGranite", "Villager", "Turret_Sniper", "VanometricPowerCell", "PowerConduit",
                    # Core Defs/JobDefs/Jobs_Misc.xml (driverClass JobDriver_FleeAndCower), read 2026-12-03
                    "FleeAndCower"}
# smoke under this head-height density obscures nothing (RM_IgnitionMapComponent.ObscureDensity): an off-line bank's thin
# tail on the line is not cover (live pass 1: the offline bank's tail read 0.064 on the line and the moved shift bank's 0.12;
# the rows read == 0; repair 2026-12-03)
OBSCURE = 0.15
HOLD_EVERY = 60
LANES = ("clear", "native", "ignition", "overlap", "offline", "overhead", "shift")
START_X, CROSS_X = 36, 18   # the crosser's start and crossing cells on its line (x 18..36 all in the smoked lanes' shadow)
SMOKE_X = 10
GAS_X = SMOKE_X + 1      # native gas cells sit inside the bank's 3 x 3 (x 9..11), beside the bank's own cell
SMOKED = ("native", "ignition", "overlap")
CLEARED = ("clear", "offline", "overhead")


def _line(lane):
    return 10 * LANES.index(lane) + 5


def _smoke(lane):
    z = _line(lane)
    on = (SMOKE_X, z + 1)
    gas = {"gas": ("RM_IgnitionFixture_GasHold_BlindSmoke", (GAS_X, z), None),
           "gas2": ("RM_IgnitionFixture_GasHold_BlindSmoke", (GAS_X, z + 1), None)}
    return {"clear": {}, "native": gas,
            "ignition": {"bank": ("RM_IgnitionFixture_SmokeBank", on, None)},
            "overlap": dict(gas, bank=("RM_IgnitionFixture_SmokeBank", on, None)),
            "offline": {"bank": ("RM_IgnitionFixture_SmokeBank", (SMOKE_X, z + 3), None)},
            "overhead": {"bank": ("RM_IgnitionFixture_SmokeBank_Overhead", on, None)},
            "shift": {"bank": ("RM_IgnitionFixture_SmokeBank_Shift", on, 2)}}[lane]


def _cell_cells(lane):
    """The order's VanometricPowerCell footprint: 1 x 2 (Core Buildings_Special.xml <size>(1, 2)</size>) at (2, line+2)."""
    z = _line(lane) + 2
    return [(2, z), (2, z + 1)]


def _stage():
    th, cast = {}, {}
    for x in range(0, 40):
        for z in range(0, 71):
            if x in (0, 39) or z % 10 == 0:
                th["w_%d_%d" % (x, z)] = dict(thing="Wall", at=(x, z), stuff="BlocksGranite")
    # calm weather: a bank stays where it was staged (repair 2026-12-03, b9: with no wind script the map's weather moved
    # the offline bank onto the line and the shift bank before its +1500 shift, and drifted the overlap lane's gas)
    th["wind"] = dict(thing="RM_IgnitionFixture_WindScript_Calm", at=(38, 1))
    for ln in LANES:
        z = _line(ln)
        th["t_" + ln] = dict(thing="Turret_Sniper", at=(2, z))   # its power cell is placed at the crossing order (_cell_cells)
        th["c1_" + ln] = dict(thing="PowerConduit", at=(2, z))
        th["c2_" + ln] = dict(thing="PowerConduit", at=(2, z + 1))
        for k, (d, at, rot) in _smoke(ln).items():
            th["%s_%s" % (k, ln)] = dict(thing=d, at=at) if rot is None else dict(thing=d, at=at, rot=rot)
        th["pv_" + ln] = dict(thing="RM_IgnitionFixture_ShotPreview", at=(4, z + 2))
        cast["x_" + ln] = dict(kind="Villager", at=(START_X, z), faction="hostile")
    # the order's place never wipes (s.act.place sends wipeExisting false), so a thing staged on the cell's footprint makes
    # the bridge refuse the cell and leaves the turret unpowered (live pass 3: a conduit there, 7 of 7 refused). Staged cells
    # are compared: every thing staged here is 1 x 1 but the turret, whose 2 x 2 ends at line+1.
    clash = sorted(a for a, sp in th.items() for ln in LANES if tuple(sp["at"]) in _cell_cells(ln))
    if clash:
        raise ValueError("sc_cover: staged on the order's power-cell footprint, the bridge would refuse the cell: %s"
                         % ", ".join(clash))
    return th, cast


ANCHORS = ["w_0_0", "w_39_0", "w_0_70", "w_39_70"]


def contract():
    return K.standard_contract("smoke on the firing line worsens the shot report and blocks gas-blockable targeting",
                               ANCHORS, ticks=60)


def _w(field):
    return S.comp("RM_CompShotWatch", field)


def _hold(s, rd, done, until, x=CROSS_X):
    """Play to `until`, walking every living crosser that stands off its cell (x, line) back onto it and holding the ones on
    it with Wait, every HOLD_EVERY ticks. -> the tick reached. The walk is FleeAndCower, not Goto: a Goto that succeeds
    leaves the pawn to its think tree (a hostile with no lord wanders: GotoWander at once, live pass 2), while
    FleeAndCower's last toil cowers on the cell for 1200 ticks (JobDriver_FleeAndCower, 1.6.4871)."""
    while done < until:
        for ln in LANES:
            cell = (x, _line(ln))
            got = rd.pos("hold.%s.at" % ln, "x_" + ln)
            if got.get("state") != K.OK:
                continue                          # dead or gone: the turret's work, nothing to hold
            if tuple(got.get("v") or ()) == cell:
                s.act.job("x_" + ln, "Wait", cell=rd.at(cell))
            else:
                s.act.job("x_" + ln, "FleeAndCower", cell=rd.at(cell))
        step = min(HOLD_EVERY, until - done)
        K.play(s, step)
        done += step
    return done


def stage_trial(s, rd):
    th, cast = _stage()
    K.stage(s, rd, station=STATION, things=th, cast=cast)


def read_trial(s, rd):
    for ln in LANES:
        rd.read(ln + ".id", "x_" + ln, "thingIDNumber")      # at staging: a crosser the turret kills later stays named
    done = _hold(s, rd, 0, 300, x=START_X)  # held on its start cell (on its line) while the smoke settles; no turret powered
    for ln in LANES:
        rd.read(ln + ".t0.found", "t_" + ln, _w("lastFoundTick"))
        rd.read(ln + ".t0.powered", "t_" + ln, "comp<CompPowerTrader>.powerOnInt")
        rd.pos(ln + ".t0.at", "x_" + ln)
    rd.map_field("tick.order", "ignitionTick")
    for ln in LANES:                        # the crossing order: every turret powered, every crosser walked along its line
        s.act.place("VanometricPowerCell", rd.at(_cell_cells(ln)[0]))
        s.act.job("x_" + ln, "FleeAndCower", cell=rd.at((CROSS_X, _line(ln))))
    done = _hold(s, rd, done, 1200)         # +1200 from staging; the shift bank has not moved (+1500)
    for ln in LANES:
        z = _line(ln)
        # 900 ticks after the order: vanilla's PowerNetTick turns a waiting consumer on within 200 ticks of a net with spare
        # power (PowerNet.cs: one part every 200 / waiting ticks)
        rd.read(ln + ".t1.powered", "t_" + ln, "comp<CompPowerTrader>.powerOnInt")
        for f, key in (("lastSmokeFactor", "factor"), ("lastSmokeSource", "source"), ("lastHitChance", "hit"),
                       ("lastReportTick", "report"), ("lastFoundTick", "found"), ("lastFoundTargetIdNumber", "found_id"),
                       ("lastSearchTick", "search"), ("lastSearchGasBlockable", "flag")):
            rd.read("%s.t1.%s" % (ln, key), "t_" + ln, _w(f))
        rd.map_field(ln + ".t1.line_smoke", "smokeHead", (SMOKE_X, z))
        rd.map_field(ln + ".t1.line_gas", "gasBlindSmoke", (GAS_X, z))
        rd.map_field(ln + ".t1.line_over", "smokeOverhead", (SMOKE_X, z))
        rd.pos(ln + ".t1.crosser_at", "x_" + ln)      # staged_on_crossing (smoked lanes); the cleared lanes' are shot
    rd.map_field("offline.t1.off_smoke", "smokeHead", (SMOKE_X, _line("offline") + 3))
    rd.shot("shot.t1", (0, 0, 40, 71), "cover_t1")
    done = _hold(s, rd, done, 1499)
    rd.read("shift.before_move.found", "t_shift", _w("lastFoundTick"))
    K.play(s, 1)
    done += 1
    rd.map_field("tick.shift", "ignitionTick")
    _hold(s, rd, done, 2700)
    z = _line("shift")
    rd.read("shift.t2.found", "t_shift", _w("lastFoundTick"))
    rd.read("shift.t2.found_id", "t_shift", _w("lastFoundTargetIdNumber"))
    rd.map_field("shift.t2.line_smoke", "smokeHead", (SMOKE_X, z))
    rd.map_field("shift.t2.moved_smoke", "smokeHead", (SMOKE_X, z - 3))
    rd.shot("shot.t2", (0, 0, 40, 71), "cover_t2")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def decide(readings):
    R = K.Rows(readings)
    # every turret is unpowered until the crossing order, so none has found a target before it: a find before it is a turret
    # that was powered early or a crosser killed before its lane's reading (live pass 2: found 204-215, killed 265-279)
    R.staged("staged_none_before", "no turret had found a target before the crossing order",
             lambda *f: all(x == -1 for x in f), *[ln + ".t0.found" for ln in LANES])
    # the turret's power is vanilla's net: no producer before the order, the placed cell after it (live pass 2: a cell staged
    # at the start powered every turret early; live pass 3: the order's cell was refused and every turret stayed off)
    R.staged("staged_power", "every turret was unpowered before the crossing order and powered after it",
             lambda *p: all(v is False for v in p[:len(LANES)]) and all(v is True for v in p[len(LANES):]),
             *([ln + ".t0.powered" for ln in LANES] + [ln + ".t1.powered" for ln in LANES]))
    # the walk is on the line only when it starts there: from off the line the path leaves the smoke's shadow (live pass 2:
    # the ignition crosser walked from (36, 22) and was found at 452)
    R.staged("staged_start_on_line", "every crosser stood on its start cell on its line at the crossing order",
             lambda *p: all(tuple(v) == (START_X, _line(ln)) for v, ln in zip(p, LANES)), *[ln + ".t0.at" for ln in LANES])
    R.staged("staged_on_crossing", "every smoke-covered crosser stood on its crossing cell at +1200",
             lambda *p: all(tuple(v) == (CROSS_X, _line(ln)) for v, ln in zip(p, SMOKED + ("shift",))),
             *[ln + ".t1.crosser_at" for ln in SMOKED + ("shift",)])
    R.staged("staged_turrets_search", "every turret searched gas-blockably after the crossing order",
             lambda o, *a: all(s >= o and f is True for s, f in zip(a[::2], a[1::2])), "tick.order",
             *[k for ln in LANES for k in (ln + ".t1.search", ln + ".t1.flag")])
    R.staged("staged_reports", "every turret's shot report was made after the crossing order",
             lambda o, *r: all(x >= o for x in r), "tick.order", *[ln + ".t1.report" for ln in LANES])
    R.staged("staged_smoke_on_line", "head-height smoke stands on the line in the ignition, overlap and shift lanes",
             lambda *v: all(x > 0 for x in v), "ignition.t1.line_smoke", "overlap.t1.line_smoke", "shift.t1.line_smoke")
    R.staged("staged_native_on_line", "native BlindSmoke stands on the line in the native and overlap lanes",
             lambda a, b: a > 0 and b > 0, "native.t1.line_gas", "overlap.t1.line_gas")
    R.staged("staged_native_only", "the native lane's line holds no Ignition smoke and the ignition lane's no native gas",
             lambda a, b: a == 0 and b == 0, "native.t1.line_smoke", "ignition.t1.line_gas")
    R.staged("staged_offline", "the offline bank stands off the line and leaves the line clear",
             lambda off, on, g: off >= OBSCURE and on < OBSCURE and g == 0, "offline.t1.off_smoke", "offline.t1.line_smoke",
             "offline.t1.line_gas")
    R.staged("staged_overhead", "the overhead bank is over the line in the overhead layer and absent at head height",
             lambda o, h, g: o > 0 and h == 0 and g == 0, "overhead.t1.line_over", "overhead.t1.line_smoke",
             "overhead.t1.line_gas")
    R.staged("staged_clear", "the clear lane's line holds no smoke and no native gas", lambda a, b: a == 0 and b == 0,
             "clear.t1.line_smoke", "clear.t1.line_gas")
    R.staged("staged_shift_moved", "after +1500 the shift bank left the line and stands 3 cells south",
             lambda on, moved: on < OBSCURE and moved >= OBSCURE, "shift.t2.line_smoke", "shift.t2.moved_smoke")
    R.check("clear_baseline", "the clear lane's report: smoke factor 1, source clear", lambda f, s: f == 1 and s == 0,
            "clear.t1.factor", "clear.t1.source")
    R.check("ignition_worsens", "an eligible shot through Ignition smoke: factor < 1, source Ignition, hit chance under clear",
            lambda f, s, h, hc: f < 1 and s == 2 and h < hc, "ignition.t1.factor", "ignition.t1.source", "ignition.t1.hit",
            "clear.t1.hit")
    R.check("native_response", "a shot through native BlindSmoke: factor < 1, source BlindSmoke", lambda f, s: f < 1 and s == 1,
            "native.t1.factor", "native.t1.source")
    R.check("one_response", "Ignition smoke gives the same one smoke factor as native BlindSmoke",
            lambda a, b: abs(a - b) <= 1e-6, "ignition.t1.factor", "native.t1.factor")
    R.check("overlap_no_second", "overlapping native and Ignition smoke: source both, the one factor (never multiplied)",
            lambda f, s, n: s == 3 and abs(f - n) <= 1e-6, "overlap.t1.factor", "overlap.t1.source", "native.t1.factor")
    for ln in ("offline", "overhead"):
        R.check(ln + "_clear", "the %s bank leaves the clear report and targeting: factor 1, source clear, crosser found" % ln,
                lambda f, s, fid, xid: f == 1 and s == 0 and fid == xid, ln + ".t1.factor", ln + ".t1.source",
                ln + ".t1.found_id", ln + ".id")
    for ln in SMOKED:
        R.check("turret_blocked_" + ln, "the %s turret searched after the crossing and never found the crosser" % ln,
                lambda found, srch, o: found == -1 and srch >= o, ln + ".t1.found", ln + ".t1.search", "tick.order")
    R.check("clear_acquires", "the clear turret found this lane's crosser after the crossing",
            lambda fid, xid, ft, o: fid == xid and ft >= o, "clear.t1.found_id", "clear.id", "clear.t1.found", "tick.order")
    R.check("shift_returns", "the shift turret found nothing while the bank stood and found the crosser after it moved",
            lambda f1, pre, f2, fid, xid, sh: f1 == pre == -1 and f2 >= sh and fid == xid, "shift.t1.found",
            "shift.before_move.found", "shift.t2.found",
            "shift.t2.found_id", "shift.id", "tick.shift")
    R.check("report_matches_targeting", "in every lane a clear report goes with a found target and a smoked report with none",
            lambda *v: all((f == 1) == (fd >= 0) for f, fd in zip(v[::2], v[1::2])),
            *[k for ln in LANES for k in (ln + ".t1.factor", ln + ".t1.found")])
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
def _good():
    g = {"tick.order": 1000, "tick.shift": 2200, "shift.before_move.found": -1}
    for i, ln in enumerate(LANES):
        g[ln + ".t0.found"] = -1
        g[ln + ".t0.powered"] = False
        g[ln + ".t1.powered"] = True
        g[ln + ".t0.at"] = [START_X, _line(ln)]
        g[ln + ".id"] = 500 + i
        if ln in SMOKED or ln == "shift":
            g[ln + ".t1.crosser_at"] = [CROSS_X, _line(ln)]
        smoked = ln in SMOKED or ln == "shift"
        g.update({ln + ".t1.factor": 0.7 if smoked else 1.0, ln + ".t1.source": {"native": 1, "ignition": 2, "overlap": 3,
                                                                                 "shift": 2}.get(ln, 0),
                  ln + ".t1.hit": 0.35 if smoked else 0.5, ln + ".t1.report": 1500, ln + ".t1.search": 1800,
                  ln + ".t1.flag": True, ln + ".t1.found": -1 if smoked else 1100,
                  ln + ".t1.found_id": -1 if smoked else 500 + i,
                  ln + ".t1.line_smoke": 0.6 if ln in ("ignition", "overlap", "shift") else 0.0,
                  ln + ".t1.line_gas": 0.5 if ln in ("native", "overlap") else 0.0,
                  ln + ".t1.line_over": 0.6 if ln == "overhead" else 0.0})
    g.update({"offline.t1.off_smoke": 0.6, "shift.t2.found": 2300, "shift.t2.found_id": 506,
              "shift.t2.line_smoke": 0.0, "shift.t2.moved_smoke": 0.6})
    return g


GOOD = _good()
PLANTS = {
    # a static report unconnected to targeting: the preview worsens but the turret still acquires through the bank
    "report_without_targeting": {"ignition.t1.found": 1100, "ignition.t1.found_id": 502},
    # a map-wide cover penalty: the clear lane's report is smoked too
    "map_wide_penalty": {"clear.t1.factor": 0.7, "clear.t1.hit": 0.35},
    # duplicated smoke modifiers: the overlap multiplies the two factors
    "overlap_multiplies": {"overlap.t1.factor": 0.49},
    # native-only response: Ignition smoke changes nothing in the report
    "ignition_ignored": {"ignition.t1.factor": 1.0, "ignition.t1.source": 0, "ignition.t1.hit": 0.5},
    "acquires_before_shift": {"shift.before_move.found": 2000},
    # a stuck block: targeting never returns after the bank moves away
    "no_reacquire": {"shift.t2.found": -1, "shift.t2.found_id": -1},
    # a different (second, stronger) response for Ignition smoke than vanilla's
    "two_responses": {"ignition.t1.factor": 0.5},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
