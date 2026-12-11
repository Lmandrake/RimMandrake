#!/usr/bin/env python3
"""selftest_stage_ceiling_never_started.py - a run that never started spends nothing at the stage ceiling
(RIMMANDRAKE_FIX_STAGE_CEILING_READS_SPENT_AT_NINE_MILLION_REAL; page design/specs/2026-11-19-stage-ceiling/boundary.md).

The defect, measured 2026-12-04: at 22:35:10Z the tick read Ignition's in-game stage as spent at 250,000,045 weighted
tokens of 250,000,000, and ArchSmall sat free with 17 checks owed until the Conductor released the ceiling by hand
(rel-1fdcb5cc95e9). The stage's three runs spent 9,037,545. The rest, 240,962,500, was the launch cap (budget_usd
963.85) of the visit 2 driver rm-detached-bench-rimmandrake-drive-ignition-in-game-accep-1796421566, whose record has
status "refused": control refused it (Ignition was OFF, act ct_000615), so no unit ever ran. view_tokens counted the
cap of a run that never started.

The records below are Ignition's four real in-game run records of that hour (dispatcher/detached/<unit>.json, the
fields the run view reads). The path read is the real one: run records -> maturation_now.run_view ->
maturation_dispatch.gather (box_runs, run_tokens) -> stage_spent -> ceiling_gate. Only the page's own gather and the
mod's build facts are stood in, each from these records.

  python3 selftest_stage_ceiling_never_started.py   # prints ALL PASS and exits 0, else names each FAIL and exits 1
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
_T = tempfile.mkdtemp(prefix="stage_ceiling_never_started_")
os.environ["RM_PIPE_CONTROL_DIR"] = os.path.join(_T, "control")        # an empty control store of its own
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(_T, "dispatch")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(_T, "voids.jsonl")       # no live hand voids (run_void.active)
os.makedirs(os.environ["RM_PIPE_CONTROL_DIR"], exist_ok=True)
os.makedirs(os.environ["RM_MATURATION_DISPATCH_DIR"], exist_ok=True)

import maturation_dispatch as MD  # noqa: E402
import maturation as M  # noqa: E402
import maturation_now as MN  # noqa: E402

FAILS = []
CASES = [0]


def check(ok, what, got=None, want=None):
    CASES[0] += 1
    tail = "" if got is None and want is None else "  (read %r, want %r)" % (got, want)
    print(("ok    " if ok else "FAIL  ") + what + tail)
    if not ok:
        FAILS.append(what)


def guarded(name, fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001  a missing name on the old code is a FAIL, never a crash of the test
        check(False, "%s raised %s: %s" % (name, type(e).__name__, e))


MOD = "Ignition"
NOW = 1796423710.0                  # 2026-12-04T22:35:10Z, the Conductor log line
CEILING, INGAME_CAP = 250_000_000, 75_000_000      # ./pipe settings of that day
SPENT = 4_568_930 + 1_711_455 + 2_757_160          # 9,037,545: what the three runs that ran spent
REFUSED = "rm-detached-bench-rimmandrake-drive-ignition-in-game-accep-1796421566"
RECORDS = [
    {"unit": "rm-detached-bench-rimmandrake-drive-ignition-in-game-accep-1796403543",
     "item": "RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_ONE", "model": "opus", "at": 1796403543.5198264,
     "ended": 1796416168.852799, "status": "finished", "result": "success (exited 0)", "tokens": 4568930,
     "token_unit": "weighted_v2", "cost_usd": 18.275719600000006, "budget_usd": 1000.0},
    {"unit": "rm-detached-bench-rimmandrake-route-ignition-visit-one-fai-1796416726",
     "item": "RIMMANDRAKE_ROUTE_IGNITION_VISIT_ONE_FAILURES_BACK", "model": "opus", "at": 1796416726.1256,
     "ended": 1796418814.0827177, "status": "finished", "result": "success (exited 0)", "tokens": 1711455,
     "token_unit": "weighted_v2", "cost_usd": 6.845818600000001, "budget_usd": 80.0},
    {"unit": "rm-detached-bench-rimmandrake-tame-ignition-red-sky-so-smo-1796419094",
     "item": "RIMMANDRAKE_TAME_IGNITION_RED_SKY_SO_SMOKE_READS_GREY", "model": "opus", "at": 1796419094.183713,
     "ended": 1796421073.609857, "status": "finished", "result": "success (exited 0)", "tokens": 2757160,
     "token_unit": "weighted_v2", "cost_usd": 11.028639400000007, "budget_usd": 150.0},
    {"unit": REFUSED, "item": "RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_TWO", "model": "opus",
     "at": 1796421566.5252984, "status": "refused", "budget_usd": 963.85},
]


def stand_in(records):
    views = [MN.run_view(r, NOW) for r in records]
    MN.gather = lambda root, live=True, tick=False: {"mods": [{"name": MOD, "runs": views, "boxes": {M.COL["in_game"]: {"runs": views}}}]}
    M.build_facts = lambda root, mod: {"mod": mod, "stage": "in_game"}
    M.load = lambda root, mod: {"stage": "in_game", "moves": []}
    MD.killed_runs = lambda runs, *a, **k: {}
    MD.lane_on_mod_files = lambda unit, mod, *a, **k: None
    return MD.gather("/nonexistent", {"advancing": [MOD]}, live=False)[MOD]


def gate(f):
    spent = MD.stage_spent(f, "in_game", [])
    over, rid = MD.ceiling_gate({"stage_ceiling_tokens": CEILING}, {}, MOD, "in_game", spent, INGAME_CAP,
                                "in-game acceptance", ([], 0))
    return spent, over, rid


def t_a_run_that_never_started_spends_nothing():
    f = stand_in(RECORDS)
    box = (f.get("box_runs") or {}).get(M.COL["in_game"]) or {}
    check(box.get(REFUSED) == 0, "a-run-that-never-started-spends-nothing: the refused visit 2 driver counts 0, not "
          "its 963.85 launch cap", box.get(REFUSED), 0)
    check((f.get("run_tokens") or {}).get(REFUSED) == 0, "a-run-that-never-started-spends-nothing: its run_tokens "
          "(the killed-run refund's reading) are 0 too", (f.get("run_tokens") or {}).get(REFUSED), 0)
    spent, over, rid = gate(f)
    check(spent == SPENT, "a-run-that-never-started-spends-nothing: Ignition's in-game stage at 22:35Z reads the "
          "9,037,545 its runs spent", spent, SPENT)
    check(over is None and rid is None, "a-run-that-never-started-spends-nothing: the gate lets the visit 2 driver "
          "start (9.0M + a 75M cap fits the 250M ceiling)", over, None)
    # the other state of a launch that never ran: systemd-run started no unit
    failed = [dict(r) for r in RECORDS]
    failed[-1]["status"] = "launch_failed"
    f2 = stand_in(failed)
    got = ((f2.get("box_runs") or {}).get(M.COL["in_game"]) or {}).get(REFUSED)
    check(got == 0, "a-run-that-never-started-spends-nothing: a launch_failed run counts 0", got, 0)
    got = (f2.get("run_tokens") or {}).get(REFUSED)
    check(got == 0, "a-run-that-never-started-spends-nothing: a launch_failed run has 0 in run_tokens", got, 0)


def t_a_stage_past_the_ceiling_still_stops():
    # a run that did run and spent 245M: the counted spend passes the ceiling with the next cap, and the gate stops
    ran = dict(RECORDS[0], unit="rm-detached-bench-rimmandrake-drive-ignition-in-game-accep-1796422000",
               at=1796422000.0, ended=1796423000.0, tokens=245_000_000, budget_usd=1000.0)
    f = stand_in(RECORDS + [ran])
    spent, over, rid = gate(f)
    check(spent == SPENT + 245_000_000, "a-stage-past-the-ceiling-still-stops: a run that ran counts its tokens",
          spent, SPENT + 245_000_000)
    check(bool(over) and rid is None and "release it" in (over or ""), "a-stage-past-the-ceiling-still-stops: the "
          "gate stops the next run and names its release", over, "a stop")
    # a live run with no tokens yet still holds its cap on the stage (a runaway is read at its reservation)
    live = {"unit": "rm-detached-bench-rimmandrake-drive-ignition-in-game-accep-1796423000",
            "item": "RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_TWO", "model": "opus", "at": 1796423000.0,
            "status": "running", "budget_usd": 963.85}
    f = stand_in(RECORDS + [live])
    got = ((f.get("box_runs") or {}).get(M.COL["in_game"]) or {}).get(live["unit"])
    check(got == 240_962_500, "a-stage-past-the-ceiling-still-stops: a started run with no tokens yet counts its cap",
          got, 240_962_500)
    spent, over, rid = gate(f)
    check(bool(over) and rid is None and "release it" in (over or ""), "a-stage-past-the-ceiling-still-stops: "
          "that reservation stops the next run and names its release", over, "a stop with its release")


TESTS = (t_a_run_that_never_started_spends_nothing, t_a_stage_past_the_ceiling_still_stops)
ONLY = set(sys.argv[sys.argv.index("--only") + 1:]) if "--only" in sys.argv else None
if ONLY is not None:
    unknown = ONLY - {fn.__name__ for fn in TESTS}
    if not ONLY or unknown:
        sys.exit("--only requires known test names%s" % (": " + ", ".join(sorted(unknown)) if unknown else ""))
for fn in TESTS:
    if ONLY is None or fn.__name__ in ONLY:
        guarded(fn.__name__, fn)
print("%d case(s) read, %d failed" % (CASES[0], len(FAILS)))
if FAILS:
    print("FAILED: %d" % len(FAILS))
    sys.exit(1)
print("ALL PASS")
