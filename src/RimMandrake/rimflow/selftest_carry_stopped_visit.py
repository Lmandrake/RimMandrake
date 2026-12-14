#!/usr/bin/env python3
"""selftest_carry_stopped_visit.py -- the promises of design/specs/2026-12-13-tick-carries-stopped-visit-on/boundary.md,
by name.

Line RIMMANDRAKE_CARRY_STOPPED_VISIT_ON_BY_TICK_RESTORE_ITS_BUNDLE. The fixtures are the records of 2026-12-13:
LeaningScrub's driver ...1797158619 on SteveDesktop (ended by the write-now stop ct_000084, continue_plan act continue,
the stop carried) and the Conductor's hand relaunch ...1797186343; Pyrelands' work bundle run ...1797190723 on
RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_TWO_LIVE_PASS, which the tick read as "nothing is live" at 11:53 AM PST; the
Maturation tick's reading of a visit that waits for a game.

Fixtures only: temp run records, a temp bundle store, stand-in gates, kickers and restorers; no real unit, game,
ssh or lock.

    python3 src/RimMandrake/rimflow/selftest_carry_stopped_visit.py      exit 0: every check passes
"""
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
sys.dont_write_bytecode = True
import selftest_list_dispatch as SL             # noqa: E402  its sandbox first: the lane's own state dirs are temp
ROOT = tempfile.mkdtemp(prefix="carry_stopped_visit_")
atexit.register(shutil.rmtree, ROOT, True)
os.environ.update(RM_HOST="archmagi", RM_CONTROL_DB=os.path.join(ROOT, "control.db"),
                  RM_MATURATION_DISPATCH_DIR=os.path.join(ROOT, "state"), RM_RUN_VOIDS_FILE=os.path.join(ROOT, "voids.json"),
                  RM_CONDUCTOR_LOG=os.path.join(ROOT, "conductor.md"))
os.environ.pop("RM_CONTROL_SNAPSHOT", None)
import selftest_maturation as SM                # noqa: E402
import selftest_maturation_dispatch as SD       # noqa: E402
import control as C                             # noqa: E402
import detached_helper as DH                    # noqa: E402
import left_open_continue as LOC                # noqa: E402
import maturation_dispatch as MD                # noqa: E402
import maturation_now as MN                     # noqa: E402

C.init(os.environ["RM_CONTROL_DB"])
SM.isolate(ROOT)
FAILS = []
NOW = 1797191741.0                              # the tick of 11:55 AM PST 2026-12-13
LS = "LeaningScrub"
LS_ITEM = "RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE"
U3 = "rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797158619"
U4 = "rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797186343"
PY_ITEM = "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_TWO_LIVE_PASS"
U5 = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1797190723"
STOP = {"act": "ct_000084", "mode": "write_now", "scope": "unit:" + U3, "then": "continue",
        "why": "account end on stevedesktop: steven is at its end (1% left, line 1%)"}
PLAN = {"unit": U3, "item": LS_ITEM, "act": "continue", "target": LS_ITEM, "open_lane": [], "capped": False,
        "kind": None, "ladder": None, "stopped": STOP, "n": 1,
        "why": "LEFT OPEN: STOPPED (write-now, ct_000084, 10:05)"}


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def records(name):
    d = os.path.join(ROOT, name)
    os.makedirs(d, exist_ok=True)
    return d


def ls_record(**kw):
    """LeaningScrub's stopped driver as SteveDesktop's record holds it (fields the readers do not use left out)."""
    r = {"unit": U3, "item": LS_ITEM, "status": "finished", "at": 1797158619.654165, "seat": "BENCH", "model": "opus",
         "budget_usd": 300.0, "result": "success (exited 0)", "ended": 1797185208.43,
         "env": {"RM_CONTROL_MOD": LS, "RM_CONTROL_STAGE": "in_game"}, "continue_plan": dict(PLAN),
         "clone": "/home/mandrake/rmbig/runs/clones/%s.det" % LS_ITEM}
    r.update(kw)
    return r


def gates(**kw):
    g = {"paused": lambda m: None, "held": lambda m: None, "not_advancing": lambda m: None,
         "voided": lambda u: True, "blocked": lambda s: None, "stopped": lambda u: STOP,
         "ticket_switch": lambda rec, item: None, "games": lambda rec: (["ArchBig"], None)}
    g.update(kw)
    return g


def ingame_facts(**kw):
    """LeaningScrub visit 1 at 10:05 AM PST: its driver stopped, its SUMMARY.md written with no exit block."""
    f = {"mod": LS, "version": "0.1.0", "visit": 1, "stage": "in_game", "owed": "no exit block",
         "exit": {"state": "no_exit_block", "no_summary": False,
                  "record": "design/concepts/LeaningScrub/version/in_game/visit_1"},
         "live_units": [], "ingame_live": [], "ingame_games": {}, "ingame_runs": [U3], "hand_reads": {},
         "open_set": {}, "box_runs": {}, "run_tokens": {}, "killed": {},
         "visit_last": {"unit": U3, "item": LS_ITEM, "at": 1797158619.654165}}
    f.update(kw)
    return f


def tick_state():
    return {"ingame_auto": [{"visit_id": "0.1.0#1", "visit": 1, "unit": U3, "item": LS_ITEM, "at": 1797158511.7,
                             "cap_tokens": 75000000, "failed": None, "tries": 2, "filed": True}]}


def decide(f, s=None, **cfg_kw):
    s, row, puts = s if s is not None else tick_state(), {"mod": LS}, []

    def put(d, why, need=None):
        row["decision"], row["why"], row["need"] = d, why, need
        puts.append(d)
    cfg = dict(SD.load_cfg(), advancing=[LS], ingame_enabled=True, max_live=4, game_instances=["a", "b"],
               host_games=[], ingame_cap_tokens=1000000)
    cfg.update(cfg_kw)
    go = MD.decide_ingame(cfg, s, f, row, put, NOW, (True, "test account"), 0, [], lambda p, game="a": (True, "free"),
                          ([], 0), {})
    return go, row


# ---- promises -------------------------------------------------------------------------------------------------------

def t_the_tick_carries_the_last_driver_on():
    go, row = decide(ingame_facts())
    check(go is True and row.get("decision") == "carry_on" and (row.get("carry_on") or {}).get("unit") == U3
          and not row.get("need"),
          "the-tick-carries-the-last-driver-on: LeaningScrub's stopped visit reads carry_on on its driver %s, no "
          "Needs Conductor line (%s: %s)" % (U3, row.get("decision"), row.get("why")))
    go, row = decide(ingame_facts(), ingame_enabled=False)
    check(go is False and row.get("decision") == "visit_unfinished",
          "the-tick-carries-the-last-driver-on: with ingame_enabled off the tick carries nothing on (%s)"
          % row.get("decision"))
    go, row = decide(ingame_facts(visit_last=None, ingame_runs=[]))
    check(go is False and row.get("decision") == "visit_unfinished" and row.get("need"),
          "the-tick-carries-the-last-driver-on: a visit with no driver run keeps the visit_unfinished pause (%s)"
          % row.get("decision"))
    runs = [{"unit": "u-old", "item": LS_ITEM, "at": 100.0}, {"unit": "u-share", "at": 300.0,
            "item": "RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_VISIT_ONE_SHARE"},
            {"unit": "u-new", "item": LS_ITEM, "at": 200.0}, {"unit": "u-failed", "item": LS_ITEM, "at": 400.0,
                                                               "state": "launch_failed"}]
    last = MD.last_driver(runs, 50.0, set())
    check((last or {}).get("unit") == "u-new", "the-tick-carries-the-last-driver-on: the last driver is the newest "
          "run of the visit, never a share or a launch that never ran (%s)" % last)
    check(MD.last_driver(runs, 5000.0, set()) is None, "the-tick-carries-the-last-driver-on: a run more than 10 min before the visit "
          "opened is no driver of it")


def t_the_step_answers_the_row():
    cases = (({"act": "started", "unit": U3, "why": "continue kicked %s-continue" % U3}, "carried_on", False),
             ({"act": "live", "unit": U4, "why": "%s is running" % U4}, "carried_on", False),
             ({"act": "waits", "unit": U3, "why": "switch: a hold"}, "carry_waits", False),
             ({"act": "none", "unit": U3, "why": "no continuation planned"}, "visit_unfinished", True),
             (None, "visit_unfinished", True))
    for ans, want, need in cases:
        row = {"mod": LS, "carry_on": {"unit": U3, "host": "stevedesktop", "visit": 1,
                                       "record": "design/concepts/LeaningScrub/version/in_game/visit_1"}}
        MD.carry_on_act(row, ans if ans is not None else {"act": "unread", "why": "ssh: exit 255"})
        check(row.get("decision") == want and bool(row.get("need")) == need
              and (not need or ((ans or {}).get("why", "ssh: exit 255") in row["need"]
                                and row["need"].startswith(LS + ": "))),
              "the-step-answers-the-row: %s -> %s, Needs Conductor line %s (%s: %s)" % (
                  (ans or {}).get("act", "unread"), want, need, row.get("decision"), row.get("need")))
    # through the tick's execute: the step is called for the driver's machine, and its answer is the row
    seen = []
    row = {"mod": LS, "decision": "carry_on", "carry_on": {"unit": U3, "host": "stevedesktop", "visit": 1}}
    st = {"mods": {LS: {}}}
    MD.execute(ROOT, dict(SD.load_cfg()), st, [row], [LS], NOW,
               fx={"known": lambda: set(), "carry": lambda unit, host: seen.append((unit, host)) or {
                   "act": "live", "unit": U4, "why": "%s is running" % U4}})
    check(seen == [(U3, "stevedesktop")] and row.get("decision") == "carried_on" and U4 in str(row.get("waits_on")),
          "the-step-answers-the-row: execute asks the driver's host and books the live continuation (%s, %s)" % (
              seen, row.get("waits_on")))
    argv = MD.carry_argv(U3, "SteveDesktop")
    check(argv[0] == "ssh" and "left_open_continue.py carry --unit %s" % U3 in argv[-1] and "./sync" in argv[-1],
          "the-step-answers-the-row: a remote driver's step runs on its host's synced seat clone (%s)" % argv[-1])
    argv = MD.carry_argv(U3, None)
    check(argv[0] != "ssh" and argv[-3:] == ["--unit", U3, "--json"],
          "the-step-answers-the-row: a driver of this machine is carried on here (%s)" % argv)


def t_the_carry_step_follows_the_chain():
    root = records("chain")
    DH.write_record(ls_record(continued_by=U4), root)
    DH.write_record({"unit": U4, "item": LS_ITEM, "status": "running", "at": 1797186343.79, "seat": "CONDUCTOR"}, root)
    kicked = []
    got = LOC.carry(U3, now=NOW, root=root, gates=gates(), kicker=lambda r, p: kicked.append(r["unit"]) or "x",
                    plan_dir=records("plan_a"), live=lambda r: r.get("status") == "running")
    check(got.get("act") == "live" and got.get("unit") == U4 and not kicked,
          "the-carry-step-follows-the-chain: continued_by leads to the live continuation, nothing kicked (%s)" % got)
    root = records("hand")
    DH.write_record(ls_record(), root)      # the record as it stood: no continued_by; the Conductor's hand relaunch
    DH.write_record({"unit": U4, "item": LS_ITEM, "status": "running", "at": 1797186343.79, "seat": "CONDUCTOR"}, root)
    got = LOC.carry(U3, now=NOW, root=root, gates=gates(), kicker=lambda r, p: kicked.append(r["unit"]) or "x",
                    plan_dir=records("plan_b"), live=lambda r: r.get("status") == "running")
    check(got.get("act") == "live" and got.get("unit") == U4 and not kicked,
          "the-carry-step-follows-the-chain: a later hand relaunch of the item is the chain's end (%s)" % got)
    got = LOC.carry("rm-detached-nobody-1", now=NOW, root=root, gates=gates(), kicker=lambda r, p: "x",
                    plan_dir=records("plan_c"))
    check(got.get("act") == "none" and "no record" in got.get("why", ""),
          "the-carry-step-follows-the-chain: no record is none, named (%s)" % got)


def t_the_continuation_guard_decides():
    root = records("guard")
    DH.write_record(ls_record(), root)
    kicked = []

    def kick(r, p):
        kicked.append(r["unit"])
        rec = DH.read_record(r["unit"], root)
        rec["continue_claim"] = NOW        # what run() writes as it starts
        DH.write_record(rec, root)
        return "continue kicked %s-continue (%s)" % (r["unit"], p.get("why"))
    kw = dict(now=NOW, root=root, gates=gates(), kicker=kick, plan_dir=records("plan_d"),
              reader=lambda t: {"state": "open"}, live=lambda r: False)
    one = LOC.carry(U3, **kw)
    two = LOC.carry(U3, **kw)
    check(one.get("act") == "started" and two.get("act") == "started" and kicked == [U3],
          "the-continuation-guard-decides: two carry steps in a row start one continuation (%s; %s; kicked %s)" % (
              one, two, kicked))
    root = records("held")
    DH.write_record(ls_record(), root)
    kicked[:] = []
    got = LOC.carry(U3, now=NOW, root=root, kicker=kick, plan_dir=records("plan_e"), reader=lambda t: {"state": "open"},
                    gates=gates(ticket_switch=lambda rec, item: "Launch waits for HELD BY OWNER (mod:LeaningScrub)"),
                    live=lambda r: False)
    check(got.get("act") == "waits" and "HELD BY OWNER" in got.get("why", "") and not kicked,
          "the-continuation-guard-decides: a switch that still holds the stopped run is a wait, nothing kicked (%s)"
          % got)
    root = records("account_gate")
    DH.write_record(ls_record(), root)
    plan_dir = records("plan_account_gate")
    Path(plan_dir, "notice.json").write_text(json.dumps({"state": "stop", "account": "steven", "at": DH.iso(NOW)}))
    got = LOC.carry(U3, now=NOW, root=root, kicker=kick, plan_dir=plan_dir, reader=lambda t: {"state": "open"},
                    gates=gates(), live=lambda r: False)
    check(got.get("act") == "waits" and "the account gate" in got.get("why", "")
          and "the account steven is out" in got.get("why", "") and not kicked,
          "the-continuation-guard-decides: a stopped account holds the stopped driver's continuation (%s)" % got)
    root = records("none")
    DH.write_record(ls_record(continue_plan={"act": "none", "why": "the item is closed"}), root)
    got = LOC.carry(U3, now=NOW, root=root, gates=gates(), kicker=kick, plan_dir=records("plan_f"), live=lambda r: False)
    check(got.get("act") == "none" and "the item is closed" in got.get("why", "") and not kicked,
          "the-continuation-guard-decides: a plan of none is the Conductor's, with the plan's reason (%s)" % got)
    root = records("gone")
    DH.write_record(ls_record(), root)
    got = LOC.carry(U3, now=NOW, root=root, gates=gates(), kicker=kick, plan_dir=records("plan_g"),
                    reader=lambda t: {"state": "done"}, live=lambda r: False)
    check(got.get("act") == "none" and "now done" in got.get("why", "") and not kicked,
          "the-continuation-guard-decides: recheck's no (the target closed since) starts nothing (%s)" % got)


def t_a_lane_driver_of_the_visit_is_live():
    lane = {"unit": U5, "item": PY_ITEM, "status": "running", "at": 1797190723.0, "seat": "BENCH",
            "env": {"RM_ROUTER_DECIDED": "1",
                    "RM_WORK_BUNDLE": "WB-item-RIMMANDRAKE-DRIVE-PYRELANDS-IN-GAME-VISIT-TWO-LIVE-PASS-20261213-193500"}}
    other = {"unit": "rm-detached-bench-port-pyrelands-1", "item": "RIMMANDRAKE_PORT_PYRELANDS_SCENES_ONTO_RANGE",
             "status": "running", "at": 1797190000.0, "seat": "BENCH", "next_act_owner": "list_dispatch"}
    out = MN.runs_for_mods(["Pyrelands", "WreckedMachines"], [lane, other], [], {}, NOW,
                           spend=lambda *a, **k: None)
    got = {r["unit"]: r for r in out.get("Pyrelands") or []}
    check(U5 in got and got[U5].get("live") and got[U5].get("by") == MN.BY_ITEM_ID,
          "a-lane-driver-of-the-visit-is-live: the work bundle's run on Pyrelands visit 2 is placed on Pyrelands, live "
          "(%s)" % sorted(got))
    check(other["unit"] not in got, "a-lane-driver-of-the-visit-is-live: a lane run on any other item stays on no mod")
    f = ingame_facts(live_units=[U5], ingame_live=[U5])
    go, row = decide(f)
    check(go is not True or row.get("decision") != "carry_on",
          "a-lane-driver-of-the-visit-is-live: with the lane's driver live the tick carries nothing on (%s)"
          % row.get("decision"))


def t_a_continuation_restores_its_predecessor_s_bundle():
    root = records("bundle")
    bundle = os.path.join(ROOT, "store", "orphans", "bundles", "20261213T180915Z-%s.det" % LS_ITEM)
    os.makedirs(bundle)
    DH.write_record(ls_record(bundle=bundle), root)
    got = []
    clone = os.path.join(ROOT, "pool", "clones", LS_ITEM + ".det")
    line = DH.continuation_restore(LS_ITEM, {"continued_from": U3}, None, clone, clone,
                                   restorer=lambda i, b, c: got.append((b, c)) or [], root=root)
    check(got == [(bundle, clone)] and "restored the work of run %s" % U3 in line,
          "a-continuation-restores-its-predecessor-s-bundle: the fresh clone takes the stopped run's bundle (%s)" % line)
    line = DH.continuation_restore(LS_ITEM, {"continued_from": U3}, None, clone, clone,
                                   restorer=lambda i, b, c: ["patch: does not apply"], root=root)
    check("NOT restored: patch: does not apply" in line, "a-continuation-restores-its-predecessor-s-bundle: what did "
          "not come back is said (%s)" % line)
    DH.write_record(ls_record(), root)
    line = DH.continuation_restore(LS_ITEM, {"continued_from": U3}, None, clone, clone,
                                   restorer=lambda i, b, c: got.append("x") or [], root=root)
    check("restored nothing" in line and "x" not in got,
          "a-continuation-restores-its-predecessor-s-bundle: a predecessor with no bundle restores nothing, said (%s)"
          % line)
    DH.write_record(ls_record(bundle=os.path.join(ROOT, "store", "bundle_that_is_gone")), root)
    line = DH.continuation_restore(LS_ITEM, {"continued_from": U3}, None, clone, clone,
                                   restorer=lambda i, b, c: got.append("y") or [], root=root)
    check("gone" in line and "y" not in got, "a-continuation-restores-its-predecessor-s-bundle: a bundle that is gone "
          "is said, nothing restored (%s)" % line)
    check(DH.continuation_restore(LS_ITEM, {}, None, clone, clone, restorer=lambda i, b, c: [], root=root) == "",
          "a-continuation-restores-its-predecessor-s-bundle: a launch that continues nothing restores nothing")
    fresh = os.path.join(ROOT, "pool", "clones", LS_ITEM + ".r1797190000.det")
    seen = []
    real = DH.restore_session_bundle
    DH.restore_session_bundle = lambda i, s, c, restorer=None, root=None: seen.append(("session", c)) or "restored S"
    try:
        line = DH.continuation_restore(LS_ITEM, {"continued_from": U3}, "sess-1", fresh, fresh,
                                       restorer=lambda i, b, c: seen.append(("bundle", c)) or [], root=root)
    finally:
        DH.restore_session_bundle = real
    check(seen == [("session", fresh)], "a-continuation-restores-its-predecessor-s-bundle: a resume into a fresh .r "
          "clone keeps its own session restore (%s)" % seen)
    head = LOC.header(ls_record(), dict(PLAN), NOW)
    check("git status" in head, "a-continuation-restores-its-predecessor-s-bundle: the fresh header names `git status` "
          "for the restored work")


def t_a_continuation_launch_restores_before_admission():
    import run_host
    import run_store

    bundle = Path(ROOT, "launch_bundle")
    bundle.mkdir()
    clone = Path(ROOT, "launch_pool", LS_ITEM + ".det")
    marker = clone / "restored_work.txt"
    admissions = []

    def take_clone(item, **kwargs):
        clone.mkdir(parents=True)
        return str(clone), "made " + str(clone)

    def restore(effects, item, source, target):
        if (item, source, target) == (LS_ITEM, str(bundle), str(clone)):
            marker.write_text("predecessor work", encoding="utf-8")
        return []

    def runner(argv, **kwargs):
        event = json.dumps({"event": "file", "id": LS_ITEM}, separators=(",", ":"))
        return CompletedProcess(argv, 0, event if argv[:2] == ["git", "grep"] else "", "")

    def admit(argv, spec, **kwargs):
        admissions.append((spec["unit"], marker.is_file()))
        return CompletedProcess(argv, 0, "", "")

    with (patch.dict(os.environ, RM_DISPATCHER_STATE=records("restore_launch"), RM_PICKED_ACCOUNT="fixture"),
          patch.object(DH, "clone_dest", return_value=str(clone)),
          patch.object(DH, "take_clone", side_effect=take_clone),
          patch.object(DH._RL(), "unit_state", return_value="not-found"),
          patch.object(run_host, "bind_account", return_value=("fixture", None)),
          patch.object(run_store.Effects, "restore_bundle", restore),
          patch.object(C, "launch_unit", admit)):
        DH.write_record(ls_record(bundle=str(bundle)))
        rc, line = DH.launch("BENCH", LS_ITEM, "Continue the visit.", "opus", None, 5, now=NOW,
                             runner=runner, known={LS_ITEM}, events_dir=records("restore_events"),
                             skip_launch_checks="selftest", extra={"continued_from": U3})
        child = DH.read_record(admissions[0][0]) if admissions else {}
    check(rc == 0 and len(admissions) == 1 and admissions[0][1] and child.get("clone") == str(clone)
          and "restored the work of run %s" % U3 in child.get("clone_how", ""),
          "a-continuation-restores-its-predecessor-s-bundle: launch restores into its new clone before admission "
          "and records the result (%s; %s; %s)" % (line, admissions, child.get("clone_how")))


def t_a_free_game_goes_first_to_a_waiting_visit():
    reading = {"at": NOW, "mods": {"Pyrelands": {"decision": "bridge_held", "visit": 2, "stage": "in_game",
                                                 "games_full": ["ArchBig", "ArchSmall"], "for_min": 25},
                                   "LeaningScrub": {"decision": "live", "visit": 1, "stage": "in_game"}}}
    vg = MD.visit_games(reading)
    check(set((vg.get("games") or {})) == {"ArchBig", "ArchSmall"} and "Pyrelands" in vg["games"]["ArchBig"],
          "a-free-game-goes-first-to-a-waiting-visit: the reading names the games Pyrelands' ready visit waits for "
          "(%s)" % vg)
    check(MD.visit_games({"mods": {"Pyrelands": {"decision": "visit_unfinished", "visit": 2}}}).get("games") == {},
          "a-free-game-goes-first-to-a-waiting-visit: a paused visit waits for no game")
    check(MD.visit_games(None).get("unread"), "a-free-game-goes-first-to-a-waiting-visit: no reading is could not look")
    out = "exit 2 (only 0 holds and 1 fails)\nUNMEASURED: not in the RUNNING mod list: mandrake.rsw.swbestiary"
    live = SL.it(effect="cmd:python.exe src/X/live_x.py", verdict="unmeasured", needs="bridge", out=out)
    free = [{"game": "ArchBig", "state": "FREE", "line": "ArchBig: FREE"},
            {"game": "ArchSmall", "state": "HELD", "line": "ArchSmall: HELD by BENCH"}]
    rows, launches, _ = SL.run({"A": live}, games=free, visit_games=vg)
    r = rows["A"]
    check(r["decision"] == "waits_game" and launches == [] and "Pyrelands" in r["why"],
          "a-free-game-goes-first-to-a-waiting-visit: the ticket's live check leaves ArchBig to Pyrelands' visit (%s: "
          "%s)" % (r["decision"], r["why"]))
    busy = {"at": NOW, "mods": {"Pyrelands": {"decision": "driver_busy", "visit": 2, "stage": "in_game"}}}
    rows, launches, _ = SL.run({"A": live}, games=free, visit_games=MD.visit_games(busy))
    r = rows["A"]
    check(r["decision"] == "waits_game" and launches == [] and "Pyrelands's in-game visit 2" in r["why"],
          "a-free-game-goes-first-to-a-waiting-visit: when a driver_busy reading names Pyrelands visit 2, "
          "the ticket leaves the newly free ArchBig to it (%s: %s)" % (r["decision"], r["why"]))
    rows, launches, _ = SL.run({"A": live}, games=free, visit_games={"games": {}})
    check(launches == ["A"] and rows["A"].get("game") == "ArchBig",
          "a-free-game-goes-first-to-a-waiting-visit: with no visit waiting the ticket takes the free game (%s)"
          % rows["A"]["decision"])
    rows, launches, _ = SL.run({"A": live}, games=free, visit_games={"unread": "reading.json: no file"})
    check(launches == ["A"] and "could not look" in str(rows["A"].get("visit_games")),
          "a-free-game-goes-first-to-a-waiting-visit: an unread reading leaves the game to the ticket, said (%s)"
          % rows["A"].get("visit_games"))


DS = "DirectSun"
DS_ITEM = "RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_RUN_TWO"
D0 = "rm-detached-bench-rimmandrake-drive-directsun-in-game-visi-1797120349"
D1 = "rm-detached-bench-rimmandrake-drive-directsun-in-game-visi-1797217044"
D_ALARM = {"unit": D1, "item": DS_ITEM, "act": "alarm",
           "why": "continuation 1 of %s landed no work commit, so the next one does not start: 0 work commit(s) naming "
                  "%s on origin/main between 2026-12-13 06:57 PM PST and 2026-12-13 07:01 PM PST" % (DS_ITEM, DS_ITEM)}
D_NOTE = {"event": "note", "id": DS_ITEM, "ts": "2026-12-14T03:01:00Z", "role_unit": D1,
          "text": "LEFT OPEN: Rehearsal 9 did not run: ArchBig and ArchSmall were both held, and the brief says not to "
                  "wait for a game."}
NOW_DS = 1797221100.0                           # the tick of 10:25 PM PST 2026-12-13


def ds_record(**kw):
    """DirectSun's continuation 1 as Archmagi's record holds it: it ran 6:57 to 7:01 PM PST with no game free."""
    r = {"unit": D1, "item": DS_ITEM, "status": "finished", "at": 1797217044.93, "ended": 1797217289.99,
         "seat": "BENCH", "model": "sonnet", "result": "success (exited 0)", "continued_from": D0, "continue_root": D0,
         "continue_root_item": DS_ITEM, "continue_n": 1, "continue_plan": dict(D_ALARM),
         "continue_alarm": {"at": 1797217289.99, "why": D_ALARM["why"]},
         "clone": "/home/mandrake/rm/runs/clones/%s.det" % DS_ITEM}
    r.update(kw)
    return r


def t_the_carry_step_plans_a_dead_continuation_again():
    root = records("dead")
    DH.write_record(ds_record(), root)
    landed, kicked = [], []

    def g(free, holds=None):
        return gates(stopped=lambda u: None, voided=lambda u: False, games=lambda rec: free,
                     landed=lambda rec, now: landed.append(rec["unit"]) or (0, "0 work commit(s)", []),
                     holds=lambda rec, since, until: holds or {"ArchBig": [], "ArchSmall": []})

    def kick(r, p):
        kicked.append(r["unit"])
        return "continue kicked %s-continue (%s)" % (r["unit"], p.get("why"))
    reader = lambda t: {"state": "doing", "notes": [D_NOTE]}     # noqa: E731
    none_free = ([], "no game it may take is free (ArchBig: HIS HOLD: pipe off game:ArchBig; ArchSmall: HELD by BENCH)")
    one = LOC.carry(D1, now=NOW_DS, root=root, gates=g(none_free), kicker=kick, reader=reader,
                    plan_dir=records("plan_ds1"), live=lambda r: False)
    rec = DH.read_record(D1, root)
    check(one.get("act") == "waits" and "no game it may take is free" in one.get("why", "") and not kicked
          and (rec.get("continue_plan") or {}).get("act") == "continue"
          and (rec.get("continue_replanned") or {}).get("was", {}).get("act") == "alarm",
          "the-carry-step-plans-a-dead-continuation-again: the alarm of a run that had no game is planned again, and "
          "it waits for a game (%s; plan %s)" % (one, (rec.get("continue_plan") or {}).get("act")))
    two = LOC.carry(D1, now=NOW_DS + 133, root=root, gates=g((["ArchSmall"], None)), kicker=kick, reader=reader,
                    plan_dir=records("plan_ds2"), live=lambda r: False)
    check(two.get("act") == "started" and kicked == [D1] and landed == [D1],
          "the-carry-step-plans-a-dead-continuation-again: a free game starts it, planned only once (%s; kicked %s; "
          "landed read %d time(s))" % (two, kicked, len(landed)))
    row = {"carry_on": {"unit": D1, "item": DS_ITEM, "visit": 2, "record": "design/concepts/DirectSun/version/in_game/visit_2",
                        "host": None}}
    MD.carry_on_act(row, one)
    check(row.get("decision") == "carry_waits" and not row.get("need"),
          "the-carry-step-plans-a-dead-continuation-again: the tick's row reads a wait for a game, no Needs Conductor "
          "line (%s)" % row.get("why"))
    root = records("dead_held")
    DH.write_record(ds_record(), root)
    landed[:], kicked[:] = [], []
    took = {"ArchBig": [], "ArchSmall": [{"event": "take", "at": "2026-12-14T02:58:00Z", "role_unit": D1}]}
    got = LOC.carry(D1, now=NOW_DS, root=root, gates=g((["ArchBig"], None), took), kicker=kick, reader=reader,
                    plan_dir=records("plan_ds3"), live=lambda r: False)
    again = LOC.carry(D1, now=NOW_DS + 133, root=root, gates=g((["ArchBig"], None), took), kicker=kick, reader=reader,
                      plan_dir=records("plan_ds4"), live=lambda r: False)
    check(got.get("act") == "none" and "landed no work commit" in got.get("why", "") and again.get("act") == "none"
          and not kicked and landed == [D1],
          "the-carry-step-plans-a-dead-continuation-again: one that held a game stays the alarm, planned only once "
          "(%s; landed read %d time(s))" % (got, len(landed)))


# ---- a-first-driver-that-had-no-game-is-a-system-failure -------------------------------------------------------------
# ExplosiveKnockback visit 6, 2026-12-14: driver ...1797242606 launched on game c (Steve3) at 2:03 AM PST; Ignition's
# walk look took Steve3 at 2:05 AM PST (10:05:31Z); the driver's take was refused (exit 75) and it ended at 2:08 AM
# PST with a LEFT OPEN: bridge held note and no visit folder.
EK = "ExplosiveKnockback"
EK_ITEM = "RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_SIX_RUN_TWO"
EK_U = "rm-detached-bench-rimmandrake-drive-explosiveknockback-in-1797242606"
EK_NOW = 1797243000.0
IGNITION_TAKE = {"event": "take", "at": "2026-12-14T10:05:31Z", "seat": "BENCH", "role_unit": None,
                 "clone": "/home/mandrake/rmbig/runs/clones/RIMMANDRAKE_LOOK_AT_WALK_OF_IGNITION.det",
                 "purpose": "walk_stage Ignition (one-call walk staging)"}


def ek_record(**kw):
    r = {"unit": EK_U, "item": EK_ITEM, "status": "finished", "at": 1797242606.6256323, "ended": 1797242889.7499125,
         "result": "success (exited 0)", "returned": 1797242945.2306037,
         "clone": "/home/mandrake/rmbig/runs/clones/%s.det" % EK_ITEM,
         "env": {"RM_CONTROL_MOD": EK, "RM_CONTROL_STAGE": "in_game", "RM_GAME_INSTANCE": "a"}}
    r.update(kw)
    return r


def ek_facts(ng, **kw):
    f = {"mod": EK, "version": "0.3.0", "visit": 6, "stage": "in_game", "owed": "run",
         "exit": {"state": "no_record", "no_summary": True,
                  "record": "design/concepts/ExplosiveKnockback/version/in_game/visit_6"},
         "live_units": [], "ingame_live": [], "ingame_games": {}, "ingame_runs": [EK_U], "hand_reads": {},
         "open_set": {}, "box_runs": {}, "run_tokens": {}, "killed": {}, "no_game": {EK_U: ng} if ng else {},
         "visit_last": {"unit": EK_U, "item": EK_ITEM, "at": 1797242606.6256323}}
    f.update(kw)
    return f


def ek_state():
    return {"ingame_auto": [{"visit_id": "0.3.0#6", "visit": 6, "unit": EK_U, "item": EK_ITEM, "at": 1797242514.0,
                             "cap_tokens": 75000000, "failed": None, "tries": 1, "filed": True}]}


def ek_decide(f, s=None, free=True):
    s, row = s if s is not None else ek_state(), {"mod": EK}

    def put(d, why, need=None):
        row["decision"], row["why"], row["need"] = d, why, need
    put.row = row
    cfg = dict(SD.load_cfg(), advancing=[EK], ingame_enabled=True, max_live=4, game_instances=["a", "b"],
               host_games=[], ingame_cap_tokens=1000000)
    bridge = (lambda p, game="a": (True, "free")) if free else (
        lambda p, game="a": (False, "held by BENCH (walk_stage Ignition (one-call walk staging))"))
    go = MD.decide_ingame(cfg, s, f, row, put, EK_NOW, (True, "test account"), 0, [], bridge, ([], 0), {})
    return go, row, s


def t_a_first_driver_that_had_no_game_is_a_system_failure():
    took = {"ArchBig": [dict(IGNITION_TAKE)]}
    read = ek_record
    ng = MD.no_game_runs([EK_U], read=lambda u: read(), now=EK_NOW, gates={"holds": lambda rec, a, b: took})
    one = ng.get(EK_U) or {}
    check(bool(one.get("why")) and "taken at 2026-12-14T10:05:31Z" in one["why"] and one.get("returned") is True,
          "a-first-driver-that-had-no-game-is-a-system-failure: the facts read ExplosiveKnockback's driver as one that "
          "had no game, its launch game lost to Ignition's walk look (%s)" % one)
    kept = MD.no_game_runs([EK_U], read=lambda u: read(), now=EK_NOW, gates={"holds": lambda rec, a, b: {"ArchBig": []}})
    k = kept.get(EK_U) or {}
    check(not k.get("why") and "no other holder took it" in str(k.get("reading")),
          "a-first-driver-that-had-no-game-is-a-system-failure: a driver whose launch game nobody else took had a "
          "game (%s)" % k)
    bare = MD.no_game_runs([EK_U], read=lambda u: ek_record(env={"RM_CONTROL_MOD": EK}), now=EK_NOW,
                           gates={"holds": lambda rec, a, b: took})
    check(not (bare.get(EK_U) or {}).get("why"),
          "a-first-driver-that-had-no-game-is-a-system-failure: a driver whose record names no game is not read as "
          "one that had none (%s)" % bare.get(EK_U))
    blind = MD.no_game_runs([EK_U], read=lambda u: read(), now=EK_NOW, gates={"holds": lambda rec, a, b: {"ArchBig": None}})
    check(not (blind.get(EK_U) or {}).get("why") and "could not be read" in str((blind.get(EK_U) or {}).get("reading")),
          "a-first-driver-that-had-no-game-is-a-system-failure: an unread hold history keeps the stop (%s)"
          % blind.get(EK_U))

    go, row, _ = ek_decide(ek_facts(one), free=False)
    check(go is False and row.get("decision") == "bridge_held" and "Ignition" in str(row.get("why"))
          and not row.get("need"),
          "a-first-driver-that-had-no-game-is-a-system-failure: with every game held the row waits for a game and "
          "names its holder, no stop (%s: %s)" % (row.get("decision"), row.get("why")))
    go, row, s = ek_decide(ek_facts(one))
    check(go is True and row.get("decision") == "launch" and (row.get("retry_of") or {}).get("unit") == EK_U
          and row.get("retry_kind") == "no_game",
          "a-first-driver-that-had-no-game-is-a-system-failure: a free game launches the visit's driver again "
          "(%s: %s; retry %s)" % (row.get("decision"), row.get("why"), row.get("retry_kind")))
    seen = []

    def launch(item):
        seen.append(item)
        return 0, "launched", "rm-detached-bench-rimmandrake-drive-explosiveknockback-in-1797243100"
    ok, item, unit, _text, entry = MD.launch_counted(
        {}, s, row, EK_NOW, "ingame_auto", {"visit_id": "0.3.0#6", "visit": 6}, lambda: "UNUSED",
        lambda i: (True, "filed"), lambda i: (True, "published"), launch)
    check(ok and item == EK_ITEM and entry.get("no_game_before") == [EK_U] and not entry.get("killed_before")
          and entry.get("tries") == 1 and len(s["ingame_auto"]) == 1,
          "a-first-driver-that-had-no-game-is-a-system-failure: the relaunch takes the ended entry's place on the "
          "same item, spends no try and no kill try (%s)" % {k: entry.get(k) for k in (
              "item", "tries", "no_game_before", "killed_before")})
    spend_facts = ek_facts(one, box_runs={MD.M.COL["in_game"]: {EK_U: 900_000}},
                           run_tokens={unit: 100_000})
    counted, void = MD.stage_spent(spend_facts, "in_game", s["ingame_auto"], s, both=True)
    check((counted, void) == (100_000, 900_000),
          "a-first-driver-that-had-no-game-is-a-system-failure: only the retry's spend counts toward the stage "
          "ceiling (%s counted, %s void)" % (counted, void))
    kept_st = ek_state()
    kept_facts = ek_facts(k, box_runs={MD.M.COL["in_game"]: {EK_U: 900_000}})
    counted_k, void_k = MD.stage_spent(kept_facts, "in_game", kept_st["ingame_auto"], kept_st, both=True)
    check(EK_U not in MD.void_units(kept_facts, kept_st) and (counted_k, void_k) == (900_000, 0),
          "a-first-driver-that-had-no-game-is-a-system-failure: a driver that had a game stays on the stage ceiling "
          "(%s counted, %s void)" % (counted_k, void_k))
    own_take = {"ArchBig": [{"event": "take", "at": "2026-12-14T10:04:00Z", "seat": "BENCH", "role_unit": EK_U}]}
    held_own = (MD.no_game_runs([EK_U], read=lambda u: read(), now=EK_NOW,
                                gates={"holds": lambda rec, a, b: own_take}).get(EK_U) or {})
    go, row, _ = ek_decide(ek_facts(held_own))
    check(not held_own.get("why") and go is False and row.get("decision") == "stopped"
          and "held ArchBig" in str(row.get("why")),
          "a-first-driver-that-had-no-game-is-a-system-failure: a driver that took a game still stops the mod, "
          "naming the reading (%s)" % row.get("why"))
    go, row, _ = ek_decide(ek_facts(dict(one, returned=False)))
    check(go is False and row.get("decision") == "launch_retry" and not row.get("need"),
          "a-first-driver-that-had-no-game-is-a-system-failure: an ended driver whose clone is not back waits for its "
          "return (%s: %s)" % (row.get("decision"), row.get("why")))
    go, row, _ = ek_decide(ek_facts(k))
    check(go is False and row.get("decision") == "stopped" and "ended and wrote no record" in str(row.get("why"))
          and "no other holder took it" in str(row.get("why")),
          "a-first-driver-that-had-no-game-is-a-system-failure: a driver that had a free game nobody else took still "
          "stops the mod, naming the reading (%s)" % row.get("why"))
    go, row, _ = ek_decide(ek_facts(None))
    check(go is False and row.get("decision") == "stopped",
          "a-first-driver-that-had-no-game-is-a-system-failure: with no reading the stop stands (%s)" % row.get("why"))


# ---- 2026-12-14: Pyrelands visit 6's driver on SteveDesktop, killed by the account end's write-now stop ------------
PY6 = "Pyrelands"
PY6_ITEM = "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR"
PY6_U = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1797268204"
PY6_R = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1797273656"
PY6_NOW = 1797273632.66                        # the tick of 10:40 AM PST that read "stopped"
PY6_KILL = "killed: killed by the account end's stop order (ct_000090): escalated"


def py6_stub(**kw):
    """Archmagi's record of the remote run, as it stood at 10:40 AM PST (fields copied)."""
    r = {"unit": PY6_U, "item": PY6_ITEM, "host": "stevedesktop", "status": "finished", "at": 1797268252.403181,
         "model": "opus", "seat": "BENCH", "remote": True, "account": "lukas",
         "host_end": {"status": "finished", "result": PY6_KILL, "ended": 1797272562.718266},
         "env": {"RM_CONTROL_MOD": PY6, "RM_CONTROL_STAGE": "in_game", "RM_GAME_INSTANCE": "c"}}
    r.update(kw)
    return r


def py6_host(**kw):
    """SteveDesktop's own record of it (fields copied)."""
    r = {"unit": PY6_U, "item": PY6_ITEM, "status": "finished", "at": 1797268204.0, "seat": "BENCH", "model": "opus",
         "result": PY6_KILL, "ended": 1797272562.718266, "returned": 1797272677.53018, "ran_on": "SteveDesktop",
         "bundle": "/home/mandrake/rm/runs/store/orphans/bundles/20261214T182443Z-%s.det" % PY6_ITEM,
         "out": os.path.join(ROOT, "py6_empty.out.json"), "err": os.path.join(ROOT, "py6.err"),
         "env": {"RM_CONTROL_MOD": PY6, "RM_CONTROL_STAGE": "in_game", "RM_GAME_INSTANCE": "c"}}
    r.update(kw)
    return r


def t_a_driver_the_account_end_killed_is_carried_on():
    killed = MD.host_killed_runs([PY6_U], read=lambda u: py6_stub()) if hasattr(MD, "host_killed_runs") else {}
    check((killed.get(PY6_U) or {}).get("host") == "stevedesktop",
          "a-driver-the-account-end-killed-is-carried-on: the facts read the remote driver's end as a stop's kill from "
          "its host's report (%s)" % killed)
    local = MD.host_killed_runs([PY6_U], read=lambda u: py6_stub(host=None, remote=None, host_end=None,
                                                                   result=PY6_KILL)) if killed else {"x": 1}
    pipe = MD.host_killed_runs([PY6_U], read=lambda u: py6_stub(host_end={"result": "killed by pipe stop --kill (ct_1): "
                                                                                   "his stop"})) if killed else {"x": 1}
    check(local == {} and pipe == {},
          "a-driver-the-account-end-killed-is-carried-on: a run of this machine (the tick retries its own) and a pipe "
          "stop kill are not read so (%s, %s)" % (local, pipe))
    f = {"mod": PY6, "version": "0.3.0", "visit": 6, "stage": "in_game", "owed": "run",
         "exit": {"state": "no_record", "no_summary": True, "record": "design/concepts/Pyrelands/version/in_game/visit_6"},
         "live_units": [], "ingame_live": [], "ingame_games": {}, "ingame_runs": [PY6_U], "hand_reads": {},
         "open_set": {}, "box_runs": {}, "run_tokens": {}, "killed": {},
         "no_game": {PY6_U: {"why": None, "reading": "the hold history of archmagi.c could not be read",
                             "returned": False}},
         "host_killed": {PY6_U: {"host": "stevedesktop", "result": PY6_KILL}},
         "visit_last": {"unit": PY6_U, "item": PY6_ITEM, "at": 1797268252.4}}
    st = {"ingame_auto": [{"visit_id": "0.3.0#6", "visit": 6, "unit": PY6_U, "item": PY6_ITEM, "at": 1797268076.48,
                           "cap_tokens": 75000000, "failed": None, "tries": 1, "filed": True}]}
    row = {"mod": PY6}

    def put(d, why, need=None):
        row["decision"], row["why"], row["need"] = d, why, need
    cfg = dict(SD.load_cfg(), advancing=[PY6], ingame_enabled=True, max_live=4, game_instances=["a", "b"],
               host_games=[], ingame_cap_tokens=1000000)
    go = MD.decide_ingame(cfg, st, f, row, put, PY6_NOW, (True, "test account"), 0, [], lambda p, game="a": (True, "free"),
                          ([], 0), {})
    check(go is True and row.get("decision") == "carry_on" and (row.get("carry_on") or {}).get("host") == "stevedesktop"
          and not row.get("need"),
          "a-driver-the-account-end-killed-is-carried-on: the tick carries it on through its host's carry step (red: "
          "stopped, 'ended and wrote no record') (%s: %s)" % (row.get("decision"), row.get("why")))
    # the carry step there: stop_resume is the one decider of a killed run's carry-on
    root = records("py6")
    open(os.path.join(ROOT, "py6_empty.out.json"), "w").close()
    DH.write_record(py6_host(), root)
    asked = []

    def resumer(act):
        def scan(unit):
            asked.append(("scan", unit))
            return [{"unit": unit, "act": act, "why": "the plan's notice reads %s" % act}]

        def kick(unit):
            asked.append(("kick", unit))
            return "stop_resume: 1 owed (resume %s); sweep unit started" % unit
        return {"scan": scan, "kick": kick}
    got = LOC.carry(PY6_U, now=PY6_NOW, root=root, gates=gates(), kicker=lambda r, p: "x", plan_dir=records("py6p"),
                    live=lambda r: r.get("status") == "running", resumer=resumer("resume")) \
        if "resumer" in LOC.carry.__code__.co_varnames else LOC.carry(
            PY6_U, now=PY6_NOW, root=root, gates=gates(), kicker=lambda r, p: "x", plan_dir=records("py6p"),
            live=lambda r: r.get("status") == "running")
    check(got.get("act") == "started" and ("kick", PY6_U) in asked,
          "a-driver-the-account-end-killed-is-carried-on: the carry step kicks stop_resume for it (red: none, killed "
          "runs are never continued) (%s)" % got)
    if "resumer" in LOC.carry.__code__.co_varnames:
        asked.clear()
        got = LOC.carry(PY6_U, now=PY6_NOW, root=root, gates=gates(), kicker=lambda r, p: "x",
                        plan_dir=records("py6p"), live=lambda r: r.get("status") == "running",
                        resumer=resumer("park"))
        check(got.get("act") == "waits" and not [a for a in asked if a[0] == "kick"],
              "a-driver-the-account-end-killed-is-carried-on: while no account has headroom it waits (%s)" % got)
    DH.write_record({"unit": PY6_R, "item": PY6_ITEM, "status": "running", "at": 1797273656.0, "seat": "BENCH",
                     "resumed_from": PY6_U}, root)
    asked.clear()
    got = LOC.carry(PY6_U, now=PY6_NOW + 60, root=root, gates=gates(), kicker=lambda r, p: "x",
                    plan_dir=records("py6p"), live=lambda r: r.get("status") == "running")
    check(got.get("act") == "live" and got.get("unit") == PY6_R and not asked,
          "a-driver-the-account-end-killed-is-carried-on: once resumed, the resume is the live end of its chain, "
          "nothing kicked again (%s)" % got)


def main():
    for t in (t_the_tick_carries_the_last_driver_on, t_the_step_answers_the_row, t_the_carry_step_follows_the_chain,
              t_the_continuation_guard_decides, t_a_lane_driver_of_the_visit_is_live,
              t_a_continuation_restores_its_predecessor_s_bundle, t_a_continuation_launch_restores_before_admission,
              t_a_free_game_goes_first_to_a_waiting_visit,
              t_the_carry_step_plans_a_dead_continuation_again,
              t_a_first_driver_that_had_no_game_is_a_system_failure,
              t_a_driver_the_account_end_killed_is_carried_on):
        try:
            t()
        except Exception as e:      # noqa: BLE001  a crash is that promise's FAIL, the others still run
            import traceback
            traceback.print_exc()
            check(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
