#!/usr/bin/env python3
"""Read a dispatch tick, two local lock files and the alarm path with temporary state."""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
TMP = Path(tempfile.mkdtemp(prefix="ingame_visit_owed_"))
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
os.environ.update({
    "RM_DATA_ROOT": str(TMP / "data"), "RM_OPS_WATCH_DIR": str(TMP / "ops"),
    "RM_MATURATION_DISPATCH_DIR": str(TMP / "dispatch"), "RM_STREAMS_BENCH": str(TMP / "clone"),
    "RM_OWNER_HOLD_FILE": str(TMP / "holds.json"), "RM_CONTROL_DB": str(TMP / "control.db"),
    "RM_PIPELINE_PAUSE_FILE": str(TMP / "pause.json"), "RM_RUN_VOIDS_FILE": str(TMP / "voids.json"),
    "RIMFLOW_LEDGER": str(TMP / "ledger.jsonl"), "RIMFLOW_DRIVER_LOCK": str(TMP / "ArchBig.json"),
    "RM_INSTANCES_ROOT": str(TMP / "instances"), "RM_GAME_INSTANCE": "a", "RM_GAME_INSTANCES": "a,b",
    "RM_HOST": "archmagi", "RM_DISPATCHER_STATE": str(TMP / "dispatcher"),
})
os.environ.pop("METRONOME_DEADLINE", None)
os.environ.pop("RM_OPS_WATCH_RULES", None)

import ops_watch as OW  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import control  # noqa: E402

control.init(os.environ["RM_CONTROL_DB"])
KEY = "maturation.ingame_visit_owed_no_driver_min"
AID = "INGAME_VISIT_NO_DRIVER:" + KEY
NOW = 1795400000
ROOT = TMP / "clone"
LOCKS = (TMP / "ArchBig.json", TMP / "instances" / "b" / "DRIVER_LOCK.json")
READING = TMP / "dispatch" / "reading.json"
VERSION = ROOT / "design" / "concepts" / "FlowWorks" / "version"
FAILS = []


def check(ok, message):
    print(("ok   " if ok else "FAIL ") + message)
    if not ok:
        FAILS.append(message)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data) + "\n", encoding="utf-8")


def dispatch(age=60, *, now=NOW, checks=("bridge", "testq", "failed"), held=False, live=None, pause=None, fx=None,
             **visit):
    write(TMP / "holds.json", {"holds": [{"mod": "FlowWorks", "date": "2026-11-22", "said": "wait"}] if held else []})
    write(VERSION / "stage_record.json", {"stage": "in_game"})
    write(VERSION / "test_table.json", {"tests": {"bridge": {}, "failed": {}, "omitted": {},
                                                 "testq": {"testq": {}}}})
    write(VERSION / "in_game" / "visit_1" / "rows.jsonl", {"test": "bridge", "verdict": "PASS"})
    write(VERSION / "in_game" / "visit_2" / "rows.jsonl", {"test": "failed", "verdict": "FAIL"})
    facts = {"FlowWorks": dict({"stage": "in_game", "visit": 2, "opened": OW.iso(NOW - age * 60),
                                "owed": "run", "to_run": list(checks), "testq": ["testq"],
                                "live_units": [] if live is None else live}, **visit)}
    rd = MD.tick(str(ROOT), dict(MD.load_cfg(), advancing=["FlowWorks"], ingame_enabled=False), False, now=now,
                 fx={"autonomy": False, "facts": lambda: facts, "account": lambda: (True, ""), "known": set,
                     "releases": lambda: [], "convergence": lambda r, d: d, "code": lambda: "tree",
                     **({"pause": lambda t: pause} if pause else {}), **(fx or {})})
    write(READING, rd)
    return rd


def point():
    return OW.COLLECTORS["maturation"](NOW, OW.load_rules(), {}).get(KEY) or {}


def sample(now, rd=None, **visit):
    if rd is None:
        dispatch(now=now, **visit)
    else:
        write(READING, dict(rd, at=now))
    OW.run(now=now, families=["maturation"], rules=dict(OW.load_rules(), targets=[]))
    return OW.read_json(OW.ops_dir() / "status.json")["points"].get(KEY) or {}


def waited(rd, minutes):
    for lag in range(minutes, -1, -10):
        p = sample(NOW - lag * 60, rd)
    OW.series_path("maturation").unlink()
    return p


def state(p):
    return (p.get("x") or {}).get("state")


def t_only_owed_bridge_checks_wait():
    rd = dispatch()
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60 and p.get("m") == "MEASURED",
          "only-owed-bridge-checks-wait: both Arch locks free, expected waiting at 60 min, got %s/%s"
          % (state(p), p.get("v")))
    waiting = rd.get("ingame_testq", {}).get("FlowWorks", {}).get("bridge_checks")
    check(waiting == ["bridge"],
          "only-owed-bridge-checks-wait: earlier PASS leaves a check owed, current FAIL and testq exclude theirs (%s)"
          % waiting)
    for label, kw in (("all checked or testq", {"checks": ("failed", "testq")}),
                      ("owner hold", {"held": True}), ("blocked visit", {"blocked": ["a hold"]}),
                      ("exit met", {"owed": "exit met"})):
        dispatch(**kw)
        p = point()
        check(state(p) == "quiet" and p.get("m") == "MEASURED" and p.get("v") == 0,
              "only-owed-bridge-checks-wait: %s reads 0 quiet (%s)" % (label, state(p)))


def t_either_game_driving_the_mod_is_busy():
    rd = dispatch()
    for game, lock in zip(("ArchBig", "ArchSmall"), LOCKS):
        write(lock, {"seat": "BENCH", "purpose": "RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_TWO",
                     "identity": {"platform": "nt", "pid": 42}, "heartbeat": OW.iso(time.time())})
        p = point()
        check(state(p) == "busy" and p.get("m") == "MEASURED" and p.get("v") == 0,
              "either-game-driving-the-mod-is-busy: %s reads 0 busy (%s)" % (game, state(p)))
        lock.unlink()
    rd["ingame_testq"]["Pyrelands"] = dict(rd["ingame_testq"]["FlowWorks"], opened=OW.iso(NOW - 2400))
    rd["mods"]["Pyrelands"] = dict(rd["mods"]["FlowWorks"])
    for lag in (2400, 1800, 1200, 600):
        sample(NOW - lag, rd)
    write(LOCKS[0], {"seat": "BENCH", "purpose": "FlowWorks in-game acceptance visit 2",
                     "identity": {"platform": "nt", "pid": 42}, "heartbeat": OW.iso(time.time())})
    p = sample(NOW, rd)
    check(state(p) == "waiting" and p.get("v") == 40,
          "either-game-driving-the-mod-is-busy: a driver covers only its mod")
    LOCKS[0].unlink()
    p = sample(NOW + 60)
    check(state(p) == "waiting" and p.get("v") == 0,
          "either-game-driving-the-mod-is-busy: a covered mod restarts even when another mod kept waiting")
    OW.series_path("maturation").unlink()
    dispatch()
    write(LOCKS[1], {"seat": "BENCH", "purpose": "OtherFlowWorks in-game acceptance visit 2",
                     "identity": {"platform": "nt", "pid": 42}, "heartbeat": OW.iso(time.time())})
    p = point()
    LOCKS[1].unlink()
    check(state(p) == "waiting", "either-game-driving-the-mod-is-busy: an unrelated hold leaves it waiting")


def t_undriven_clock():
    p = sample(NOW - 120)
    check(state(p) == "waiting" and p.get("v") == 0, "undriven-clock: the first observation starts at zero")
    write(LOCKS[0], {"seat": "BENCH", "purpose": "FlowWorks in-game acceptance visit 2",
                     "identity": {"platform": "nt", "pid": 42}, "heartbeat": OW.iso(time.time())})
    check(state(sample(NOW - 60)) == "busy", "undriven-clock: observed the driver before release")
    LOCKS[0].unlink()
    p = sample(NOW)
    check(state(p) == "waiting" and p.get("v") == 0,
          "undriven-clock: after a driver releases, expected waiting/0, got %s/%s" % (state(p), p.get("v")))
    p = sample(NOW + 600)
    check(state(p) == "waiting" and p.get("v") == 10,
          "undriven-clock: consecutive waiting for one visit keeps the start (%s)" % p.get("v"))
    p = sample(NOW + 660, visit=3)
    check(state(p) == "waiting" and p.get("v") == 0, "undriven-clock: a different visit restarts the clock")
    check(state(sample(NOW + 720, checks=())) == "quiet", "undriven-clock: observed that nothing was owed")
    p = sample(NOW + 780, visit=3)
    check(state(p) == "waiting" and p.get("v") == 0, "undriven-clock: work newly owed restarts the clock")
    LOCKS[1].write_text("broken", encoding="utf-8")
    check(sample(NOW + 840, visit=3).get("m") == "UNMEASURED", "undriven-clock: observed an unreadable lock")
    LOCKS[1].unlink()
    p = sample(NOW + 900, visit=3)
    check(state(p) == "waiting" and p.get("v") == 0, "undriven-clock: a blind reading breaks the wait")
    p = sample(NOW + 900 + OW.compose_max_age_s(OW.load_rules())[0] + 1, visit=3)
    check(state(p) == "waiting" and p.get("v") == 0, "undriven-clock: a stale previous reading breaks the wait")
    OW.series_path("maturation").unlink()


def t_live_pipeline_visit_is_busy():
    unit = "rm-bench-flowworks-in-game-visit"
    rd = dispatch(live=[unit])
    check(rd["mods"]["FlowWorks"]["stage"] == "in_game" and rd["mods"]["FlowWorks"]["live"] == [unit],
          "live-pipeline-visit-is-busy: the dispatch tick names the in-game unit")
    run = subprocess.run
    for life, expected in (("active", "busy"), ("not-found", "waiting"), ("unknown", "UNMEASURED")):
        def probe(cmd, **kw):
            if cmd[0] == "systemctl":
                if life == "unknown":
                    raise subprocess.TimeoutExpired(cmd, kw["timeout"])
                return subprocess.CompletedProcess(cmd, 0, life + "\n", "")
            return run(cmd, **kw)

        with patch.object(subprocess, "run", side_effect=probe):
            p = point()
        got = state(p) or p.get("m")
        check(got == expected and (p.get("v") is None if expected == "UNMEASURED" else p.get("m") == "MEASURED")
              and (expected != "busy" or p.get("v") == 0),
              "live-pipeline-visit-is-busy: %s in-game unit with free locks, expected %s, got %s"
              % ({"active": "an active", "not-found": "a not-found", "unknown": "an unknown"}[life], expected, got))
    dispatch(live="UNMEASURED")
    p = point()
    check(p.get("m") == "UNMEASURED" and p.get("v") is None,
          "live-pipeline-visit-is-busy: unreadable dispatch occupancy is UNMEASURED (%s)" % p.get("m"))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="launched", unit=unit, launch={"rule": "decide_ingame"})
    write(READING, rd)
    with patch("role_launch.unit_state", return_value="active"):
        p = point()
    check(state(p) == "busy", "live-pipeline-visit-is-busy: a unit launched on this tick covers the visit")


def t_zero_token_rerun_wait_is_busy():
    """The visit gate waits on a zero-token certificate rerun (maturation_dispatch cert_wait): the rerun is the driver of
    the wait, named in the row's waits_on, not in its live list. A live rerun covers the visit; a dead one does not."""
    unit = "rm-cert-rerun-flowworks-1795907916"
    run = subprocess.run
    for life, expected in (("active", "busy"), ("not-found", "waiting"), ("unknown", "UNMEASURED")):
        rd = dispatch()
        rd["mods"]["FlowWorks"].update(decision="live", waits_on="%s (zero-token certificate rerun)" % unit)
        write(READING, rd)

        def probe(cmd, **kw):
            if cmd[0] == "systemctl":
                if life == "unknown":
                    raise subprocess.TimeoutExpired(cmd, kw["timeout"])
                return subprocess.CompletedProcess(cmd, 0, life + "\n", "")
            return run(cmd, **kw)

        with patch.object(subprocess, "run", side_effect=probe):
            p = point()
        got = state(p) or p.get("m")
        check(got == expected and (expected != "busy" or p.get("v") == 0),
              "zero-token-rerun-wait-is-busy: %s rerun named in waits_on, expected %s, got %s" % (life, expected, got))


def t_zero_token_deploy_wait_is_busy():
    unit = "rm-game-deploy-flowworks-1795399400"
    read_state = MD.read_state

    def with_deploy(path):
        st = read_state(path)
        st.setdefault("mods", {}).setdefault("FlowWorks", {})["game_deploy"] = {
            "unit": unit, "game": "a", "kind": "visit", "at": NOW - 600,
        }
        return st

    with patch.object(MD, "read_state", side_effect=with_deploy):
        rd = dispatch(fx={"unit_active": lambda name: name == unit})
    row = rd["mods"]["FlowWorks"]
    check(row.get("decision") == "live" and row.get("live") == []
          and row.get("waits_on") == "%s (zero-token deploy of its game copy)" % unit,
          "zero-token-deploy-wait-is-busy: the tick names the deploy only in waits_on (%r)" % row.get("waits_on"))

    def probe(name, **kwargs):
        return life if name == unit else "not-found"

    for life, expected in (("active", "busy"), ("not-found", "waiting")):
        with patch("role_launch.unit_state", side_effect=probe):
            p = point()
        check(p.get("m") == "MEASURED" and state(p) == expected and p.get("v") == 0,
              "zero-token-deploy-wait-is-busy: %s deploy reads measured zero %s (%s/%s)"
              % (life, expected, state(p), p.get("v")))


def t_visit_writer_wait_is_busy():
    """live-pipeline-visit-is-busy, the writer case: the visit gate (decide_ingame) waits for a live run that writes the
    mod's files but that the page placed on no mod (a fast add, visit_writers). The real dispatch tick names it in the
    row's waits_on, not in its live list. A live writer covers the visit; a dead one does not."""
    unit = "rm-detached-bench-flowworks-fast-add-1795900000"
    run = subprocess.run
    for life, expected in (("active", "busy"), ("not-found", "waiting"), ("unknown", "UNMEASURED")):
        rd = dispatch(visit_writers=[unit], visit_writer_why={unit: "an item is a fast add of FlowWorks"})
        row = rd["mods"]["FlowWorks"]

        def probe(cmd, **kw):
            if cmd[0] == "systemctl":
                if life == "unknown":
                    raise subprocess.TimeoutExpired(cmd, kw["timeout"])
                return subprocess.CompletedProcess(cmd, 0, life + "\n", "")
            return run(cmd, **kw)

        with patch.object(subprocess, "run", side_effect=probe):
            p = point()
        got = state(p) or p.get("m")
        check(row.get("waits_on") == unit and row.get("live") == [] and got == expected
              and (expected != "busy" or p.get("v") == 0),
              "live-pipeline-visit-is-busy: %s visit writer named in waits_on (%r), expected %s, got %s"
              % (life, row.get("waits_on"), expected, got))


def t_slow_lock_query_is_unmeasured():
    """could-not-look-is-unmeasured, the lock query's budget: the Arch lock query is a python start (game_lock.py query
    all --json): 0.134 s at load 4 on SteveDesktop (2026-12-14), and past a 0.25 s budget under run_selftests.py's six
    workers, where the first sample read UNMEASURED and planned-stop-is-quiet read waiting/50 where 60 was owed. A query
    that needs 0.6 s is given its time and reads MEASURED; a query still running at its budget reads UNMEASURED, with
    no value, and is given no more than OW.INGAME_LOCK_QUERY_S."""
    run = subprocess.run
    rd = dispatch()
    for need, hangs in ((0.6, False), (None, True)):
        lock_timeouts = []

        def slow(cmd, **kw):
            if Path(cmd[1]).name == "game_lock.py":
                timeout = kw.get("timeout")
                lock_timeouts.append(timeout)
                if hangs or timeout is None or timeout < need:
                    raise subprocess.TimeoutExpired(cmd, timeout)   # the query would still be running at its budget
            return run(cmd, **kw)

        with patch.object(subprocess, "run", side_effect=slow):
            p = waited(rd, 60) if not hangs else point()
        bounded = bool(lock_timeouts) and all(t is not None and 0 < t <= OW.INGAME_LOCK_QUERY_S for t in lock_timeouts)
        if hangs:
            check(bounded and p.get("m") == "UNMEASURED" and p.get("v") is None,
                  "could-not-look-is-unmeasured: a lock query still running at its budget yields no value (%s, %s/%s)"
                  % (lock_timeouts, p.get("m"), p.get("v")))
        else:
            check(bounded and p.get("m") == "MEASURED" and state(p) == "waiting" and p.get("v") == 60,
                  "could-not-look-is-unmeasured: a lock query that needs 0.6 s reads waiting at 60 min (%s/%s/%s)"
                  % (p.get("m"), state(p), p.get("v")))


def pause_state(scope="all"):
    """The pause the tick reads: the whole pipeline's, or one mod's (pipeline_pause.state's shape)."""
    e = {"why": "his order: no new work starts until Archmagi's load falls", "by": "BENCH@Archmagi", "at": NOW - 3600,
         "until": None, "until_release": True}
    return {"all": e if scope == "all" else None, "mods": {} if scope == "all" else {scope: dict(e, mod=scope)},
            "error": None, "said": []}


def t_planned_stop_is_quiet():
    """2026-11-29 7:07 to 11:18 AM PST: FlowWorks visit 15 owed 9 bridge checks under the owner's PIPELINE PAUSED (all)
    (no new work until Archmagi's load falls), and INGAME_VISIT_NO_DRIVER rang at 239 min. A planned stop (the
    pipeline's pause of all or of the mod, or `pipe off`: dispatch klass planned or held) is no missing driver."""
    for label, pz in (("pause of all", pause_state()), ("pause of the mod", pause_state("FlowWorks"))):
        rd = dispatch(pause=pz)
        row = rd.get("mods", {}).get("FlowWorks", {})
        check(bool(row.get("pipeline_paused")), "planned-stop-is-quiet: the tick marks the %s on the row (%s)"
              % (label, row.get("decision")))
        p = waited(rd, 60)
        check(p.get("m") == "MEASURED" and p.get("v") == 0 and state(p) == "quiet",
              "planned-stop-is-quiet: a visit under the %s reads 0 quiet, not waiting (%s/%s)" % (label, state(p), p.get("v")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="control_off", klass="held", why="OFF by pipe (stage:in_game)")
    p = waited(rd, 60)
    check(p.get("m") == "MEASURED" and p.get("v") == 0 and state(p) == "quiet",
          "planned-stop-is-quiet: a visit under `pipe off` reads 0 quiet (%s/%s)" % (state(p), p.get("v")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="owner", klass="owner", why="a card for him")
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60,
          "planned-stop-is-quiet: any other stop still waits (%s/%s)" % (state(p), p.get("v")))
    rd = dispatch(pause=pause_state())
    rd["ingame_testq"]["Pyrelands"] = dict(rd["ingame_testq"]["FlowWorks"])
    rd["mods"]["Pyrelands"] = dict(rd["mods"]["FlowWorks"], pipeline_paused=None, klass="wait", decision="settling")
    p = waited(rd, 60)
    check(state(p) == "waiting" and (p.get("x") or {}).get("waiting") == {"Pyrelands": 1},
          "planned-stop-is-quiet: a paused mod does not quiet another mod's wait (%s)" % (p.get("x") or {}).get("waiting"))


def t_could_not_look_is_unmeasured():
    rd = dispatch()
    LOCKS[1].write_text("broken", encoding="utf-8")
    p = point()
    LOCKS[1].unlink()
    check(p.get("m") == "UNMEASURED" and p.get("v") is None and "ArchSmall" in (p.get("why") or ""),
          "could-not-look-is-unmeasured: unreadable ArchSmall (%s)" % p.get("m"))
    with patch.dict(os.environ, {"RM_GAME_INSTANCES": "a"}):
        p = point()
    check(p.get("m") == "UNMEASURED", "could-not-look-is-unmeasured: one missing Arch game (%s)" % p.get("m"))
    with patch.dict(os.environ, {"RM_HOST": "stevedesktop"}):
        p = point()
    check(p.get("m") == "UNMEASURED", "could-not-look-is-unmeasured: a different game host (%s)" % p.get("m"))
    rd["at"] = NOW - 1801
    write(READING, rd)
    p = point()
    check(p.get("m") == "UNMEASURED", "could-not-look-is-unmeasured: stale dispatch reading (%s)" % p.get("m"))
    rd["at"] = NOW
    rd["ingame_testq"]["FlowWorks"].pop("bridge_checks", None)
    write(READING, rd)
    p = point()
    check(p.get("m") == "UNMEASURED", "could-not-look-is-unmeasured: old dispatch schema (%s)" % p.get("m"))
    with patch.dict(os.environ, {"METRONOME_DEADLINE": "0"}):
        dispatch()
        p = point()
    check(p.get("m") == "UNMEASURED", "could-not-look-is-unmeasured: sense beat out of time (%s)" % p.get("m"))
    (VERSION / "in_game" / "visit_2" / "rows.jsonl").write_text("broken", encoding="utf-8")
    # The dispatch extractor must tell an unreadable row file from an empty one.
    rd = MD.ingame_testq(str(ROOT), {"FlowWorks": {"stage": "in_game", "visit": 2, "opened": OW.iso(NOW - 3600),
                                                   "to_run": ["bridge"]}}, {})
    write(READING, {"at": NOW, "ingame_testq": rd})
    p = point()
    check(p.get("m") == "UNMEASURED", "could-not-look-is-unmeasured: unreadable visit rows (%s)" % p.get("m"))


def t_alarm_crosses_and_reopens():
    rules = OW.load_rules()
    rd = dispatch()
    at_limit = waited(rd, 30)
    check(OW.target_state({KEY: at_limit}, rules).get(AID) is False,
          "alarm-crosses-and-reopens: 30 min is clear")
    check(OW.target_state({KEY: dict(at_limit, v=31)}, rules).get(AID) is True,
          "alarm-crosses-and-reopens: 31 min crosses the rule")
    points = {KEY: waited(rd, 60)}
    check(OW.target_state(points, rules).get(AID) is True, "alarm-crosses-and-reopens: 60 min crosses the rule")
    log = TMP / "conductor.md"
    tg = next((t for t in rules["targets"] if t.get("key") == KEY), {})
    configured = tg.get("conductor_log") == "/mnt/d/ClaudeWork/rimmandrake/conductor/log.md"
    if tg:
        tg["conductor_log"] = str(log) if configured else None
    check(configured, "alarm-crosses-and-reopens: the configured sink is the Conductor log")
    calls = []

    def file(todo, conf):
        calls.extend(todo)
        return {a["name"]: None for a in todo}

    alarm = OW.run_alarms(points, rules, NOW, set(), file, open_ids=set()).get(AID) or {}
    name = alarm.get("item")
    if name:
        OW.run_alarms(points, rules, NOW + 60, {name}, file, open_ids=set())
    check(bool(name and name.startswith("OPS_INGAME_VISIT_DRIVE_") and len(calls) == 2
               and calls[1].get("reopen") and calls[1]["name"] == name),
          "alarm-crosses-and-reopens: the same alarm item reopens (%s)" % name)
    check(log.exists() and log.read_text(encoding="utf-8").count("ALARM " + (name or "?")) == 2,
          "alarm-crosses-and-reopens: opening and reopening write the temporary Conductor log")


STUCK = "maturation.ingame_visit_stuck_h"
STUCK_AID = "INGAME_VISIT_STUCK:" + STUCK


def visit_rd(at, owed=("sc_river", "PIT_LOOK"), ran=("sc_ice",), visit=14, held=False, blocked=(), exit_met=False,
             row=None):
    return {"at": at, "mods": {"FlowWorks": row or {"decision": "settling", "klass": "wait"}}, "ingame_testq": {"FlowWorks": {
        "visit": visit, "opened": OW.iso(NOW - 86400), "owed": "exit met" if exit_met else "exit not met",
        "blocked": list(blocked), "held": held, "hold_unreadable": False, "ran_in_visit": list(ran),
        "bridge_checks": list(owed)}}}


def stuck(now, rd):
    return OW.ingame_visit_stuck(now, rd)


def t_visit_stuck_clock():
    """2026-11-27 4:48 PM PST to 2026-11-28 4:18 PM PST: FlowWorks visit 14 owed 6 to 8 bridge checks with both Arch
    games free for hours, and the no-driver clock never passed 30 min, because a run on the mod read busy every hour."""
    (OW.ops_dir() / OW.VISIT_PROGRESS).unlink(missing_ok=True) if (OW.ops_dir() / OW.VISIT_PROGRESS).exists() else None
    t0 = NOW
    first = stuck(t0, visit_rd(t0))
    check(first.get("m") == "MEASURED" and first.get("v") == 0, "visit-stuck-clock: the first sight starts at 0 (%s)" % first)
    for k in range(1, 110):                         # 20 h of 11-minute passes; owed checks grow, none runs
        p = stuck(t0 + k * 660, visit_rd(t0 + k * 660, owed=("sc_river", "PIT_LOOK", "A%d" % (k % 3))))
    check(p.get("m") == "MEASURED" and 19.5 < p.get("v", 0) < 20.5,
          "visit-stuck-clock: 20 h with no check run reads about 20 h, whatever drives the mod (%s)" % p.get("v"))
    rules = OW.load_rules()
    check(OW.target_state({STUCK: p}, rules).get(STUCK_AID) is True, "visit-stuck-clock: 20 h crosses the alarm line")
    check(OW.target_state({STUCK: dict(p, v=3.5)}, rules).get(STUCK_AID) is False, "visit-stuck-clock: 3.5 h is clear")
    check(OW.target_state({STUCK: dict(p, v=4)}, rules).get(STUCK_AID) is False,
          "visit-stuck-clock: 4 h is clear")
    check(OW.target_state({STUCK: dict(p, v=4.01)}, rules).get(STUCK_AID) is True,
          "visit-stuck-clock: 4.01 h crosses the alarm line")
    tg = next((t for t in rules["targets"] if t.get("key") == STUCK), {})
    check(tg.get("name") == "OPS_INGAME_VISIT_NO_PROGRESS" and tg.get("conductor_log"),
          "visit-stuck-clock: one fixed alarm name and a Conductor log line (%s)" % tg.get("name"))
    t1 = t0 + 110 * 660
    p = stuck(t1, visit_rd(t1, ran=("sc_ice", "sc_river"), owed=("PIT_LOOK", "A1", "A2")))
    check(p.get("v") == 0, "visit-stuck-clock: a check that ran restarts the clock (%s)" % p.get("v"))
    p = stuck(t1 + 3600, visit_rd(t1 + 3600, ran=("sc_ice", "sc_river"), owed=("A1",)))
    check(p.get("v") == 0, "visit-stuck-clock: a shorter owed list restarts the clock (%s)" % p.get("v"))
    p = stuck(t1 + 7200, visit_rd(t1 + 7200, ran=("sc_ice", "sc_river"), owed=("A1", "B", "C")))
    check(abs(p.get("v", -1) - 1.0) < 0.01, "visit-stuck-clock: a check added to the list is no progress (%s)" % p.get("v"))


def t_visit_stuck_quiet_resets():
    t = NOW + 200000
    for name, kw in (("held", {"held": True}), ("blocked", {"blocked": ["x"]}),
                     ("exit met", {"exit_met": True}), ("no owed checks", {"owed": ()}),
                     ("paused", {"row": {"decision": "pipeline_paused", "klass": "planned",
                                         "pipeline_paused": "PIPELINE PAUSED (all): his order"}}),
                     ("pipe-off", {"row": {"decision": "control_off", "klass": "held"}}),
                     ("account-stop", {"row": {"decision": "account_hold", "klass": "wait", "why": "waiting: account switch: refused: ACCOUNT GATE (./acct can-use): the account steven is out: the fleet is stopped and nothing starts until an account resets"}})):
        stuck(t, visit_rd(t))
        before = stuck(t + 7200, visit_rd(t + 7200))
        p = stuck(t + 7300, visit_rd(t + 7300, **kw))
        q = stuck(t + 7400, visit_rd(t + 7400))
        check(before.get("v", 0) >= 2.0 and p.get("m") == "MEASURED" and p.get("v") == 0
              and state(p) == "quiet" and q.get("v") == 0,
              "visit-stuck-quiet-resets: a %s visit reads 0 quiet and forgets its clock (before=%s, p=%s/%s, q=%s)" % (
                  name, before.get("v"), state(p), p.get("v"), q.get("v")))
        t += 10000
    stuck(t + 9000, visit_rd(t + 9000))
    p = stuck(t + 9000 + 7200, visit_rd(t + 9000 + 7200, visit=15))
    check(p.get("v") == 0, "visit-stuck-quiet-resets: a new visit starts its own clock (%s)" % p.get("v"))


def t_visit_stuck_unmeasured():
    t = NOW + 400000
    stuck(t, visit_rd(t))
    p = stuck(t + 3600, visit_rd(t + 3600 - 2 * 3600))
    check(p.get("m") == "UNMEASURED", "visit-stuck-unmeasured: a stale dispatch reading is UNMEASURED (%s)" % p.get("m"))
    p = stuck(t + 3600, {"at": t + 3600})
    check(p.get("m") == "UNMEASURED", "visit-stuck-unmeasured: no visit block is UNMEASURED (%s)" % p.get("m"))
    rd = visit_rd(t + 3600)
    del rd["ingame_testq"]["FlowWorks"]["bridge_checks"]
    check(stuck(t + 3600, rd).get("m") == "UNMEASURED", "visit-stuck-unmeasured: no owed-check list is UNMEASURED")
    p = stuck(t + 7200, visit_rd(t + 7200))
    check(abs(p.get("v", -1) - 2.0) < 0.01, "visit-stuck-unmeasured: an UNMEASURED pass keeps the clock (%s)" % p.get("v"))
    (OW.ops_dir() / OW.VISIT_PROGRESS).write_text("{torn", encoding="utf-8")
    p = stuck(t + 7300, visit_rd(t + 7300))
    check(p.get("m") == "MEASURED" and p.get("v") == 0,
          "visit-stuck-unmeasured: a torn clock file starts the clock again, never a false age (%s)" % p)


def t_slot_queue_is_driven():
    """2026-12-09 9:44 PM PST: GimmeSomeSlack, Pyrelands and UtilityCreatures each owed bridge checks at decision
    slots_full (Archmagi load 20.67 over its launch line, live-run cap 0; static mod_pipeline.max_live 2 full), and
    INGAME_VISIT_NO_DRIVER rang again: its item OPS_INGAME_VISIT_DRIVE_DPOF reopened 66 notes deep on a true capacity
    wait. A visit the dispatch tick holds at slots_full has a driver, the tick, which launches it when a slot frees; a
    visit starved there is the no-progress clock's (visit-stuck-clock), which keeps running."""
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="slots_full", klass="wait",
                                   why="2 live Claude runs on advancing mods, the most is 2")
    p = waited(rd, 60)
    check(p.get("m") == "MEASURED" and p.get("v") == 0 and state(p) == "queued"
          and (p.get("x") or {}).get("queued") == "FlowWorks",
          "slot-queue-is-driven: a visit held at slots_full reads 0 queued naming FlowWorks, not waiting (%s/%s/%r)"
          % (state(p), p.get("v"), (p.get("x") or {}).get("queued")))
    rd["ingame_testq"]["Pyrelands"] = dict(rd["ingame_testq"]["FlowWorks"])
    rd["mods"]["Pyrelands"] = dict(rd["mods"]["FlowWorks"], decision="settling")
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60 and (p.get("x") or {}).get("waiting") == {"Pyrelands": 1},
          "slot-queue-is-driven: a queued mod does not cover another mod's wait (%s/%s)"
          % (p.get("v"), (p.get("x") or {}).get("waiting")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="slots_full", visit=1)
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60,
          "slot-queue-is-driven: a slots_full row of another visit leaves this visit waiting (%s/%s)"
          % (state(p), p.get("v")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="slots_full")
    (OW.ops_dir() / OW.VISIT_PROGRESS).unlink(missing_ok=True)
    s0 = OW.ingame_visit_stuck(NOW, dict(rd, at=OW.iso(NOW)))
    s = OW.ingame_visit_stuck(NOW + 7200, dict(rd, at=OW.iso(NOW + 7200)))
    check(s0.get("m") == "MEASURED" and s0.get("v") == 0 and s.get("m") == "MEASURED"
          and (s.get("x") or {}).get("state") == "owed" and abs(s.get("v", -1) - 2.0) < 0.01,
          "slot-queue-is-driven: the no-progress clock still counts a queued visit (%s/%s)"
          % ((s.get("x") or {}).get("state"), s.get("v")))


def t_remote_driver_is_busy():
    """2026-12-10 8:54 PM PST: FlowWorks visit 3 owed 3 bridge checks while its driver
    rm-detached-bench-rimmandrake-drive-flowworks-in-game-visi-1796960248 ran on SteveDesktop (active since 7:38 PM
    PST, named in the row's live list and waits_on; `maturation_dispatch status` read it "[on stevedesktop: not read
    from here]"). This machine's systemd never holds a run on another host, so the alarm read the unit as not found and
    rang "no driver" at 34 min, reopening OPS_INGAME_VISIT_DRIVE_DPOF. A dispatch-named unit whose run record here puts
    it on another host, still launching or running, is that host's run: the dispatch tick read it live through its host
    (detached_helper.live_status); the alarm takes that reading and runs no ssh in the sense beat."""
    import detached_helper as DH
    # run records live under RM_DISPATCHER_STATE (doorbell.state_dir), set to TMP above: a first draft of this test
    # wrote and deleted the live driver's own record there (2026-12-10 8:55 PM PST), so it refuses any folder outside TMP
    if not os.path.realpath(DH.runs_dir()).startswith(os.path.realpath(str(TMP)) + os.sep):
        raise AssertionError("run records outside the test's temp folder: %s" % DH.runs_dir())
    unit = "rm-detached-bench-selftest-flowworks-in-game-visit-remote"
    run = subprocess.run
    asked = []

    def probe(cmd, **kw):
        asked.append(cmd[0])
        if cmd[0] == "systemctl":
            return subprocess.CompletedProcess(cmd, 0, "inactive\n", "")
        if cmd[0] == "ssh":
            raise AssertionError("the alarm ran ssh in the sense beat")
        return run(cmd, **kw)

    for host, status, in_live, expected in (
        ("stevedesktop", "running", True, "busy"),
        ("stevedesktop", "running", False, "busy"),
        ("stevedesktop", "launching", True, "busy"),
        ("stevedesktop", "finished", True, "waiting"),
        (None, "running", True, "waiting"),
    ):
        rd = dispatch()
        rd["mods"]["FlowWorks"].update(decision="live", live=[unit] if in_live else [], waits_on=unit)
        write(READING, rd)
        DH.write_record(dict({"unit": unit, "item": "RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_THREE_RUN_THREE",
                              "status": status, "at": NOW - 600}, **({"host": host, "remote": True} if host else {})))
        del asked[:]
        with patch.object(subprocess, "run", side_effect=probe):
            p = point()
        got = state(p) or p.get("m")
        check(got == expected and p.get("m") == "MEASURED" and (expected != "busy" or p.get("v") == 0)
              and "ssh" not in asked,
              "remote-driver-is-busy: a %s run record on %s (%s), expected %s, got %s (asked %s)"
              % (status, host or "this machine", "live and waits_on" if in_live else "waits_on only",
                 expected, got, sorted(set(asked))))
    os.remove(DH.record_path(unit))


def t_pointer_landing_wait_is_driven():
    """2026-12-11 9:29 PM PST: ExplosiveKnockback visit 1 owed 12 bridge checks at decision `repairing`: its form repair
    run rm-detached-bench-rimmandrake-repair-explosiveknockback-fo-1797046878 had ended done, and the tick held the mod
    until the code it runs holds the fix 1ab9430c639e (landing_wait: "it does once the verified pointer passes it";
    the pointer stood at 55c637c1e37b behind reds on main). The ended repair unit, named in waits_on, read inactive, and
    INGAME_VISIT_NO_DRIVER rang "no driver" at 32 min, reopening OPS_INGAME_VISIT_DRIVE_DPOF. A visit the tick holds for
    the verified pointer is driven: the tip check moves the pointer and the tick launches when its code holds the fix.
    A pointer that never moves starves the visit, and that stays the no-progress clock's (visit-stuck-clock). A landing
    the tick could not read (None) names no driver, and the visit still waits."""
    real = MD.read_state
    unit = "rm-detached-bench-selftest-repair-flowworks-ended"
    rec = {"fp": "selftest", "what": "a form refusal of FlowWorks", "text": "refused", "state": "done", "landing": True,
           "unit": unit, "tip": "b" * 40, "at": NOW - 3600, "ended_at": NOW - 1800}

    def with_landing(p):
        st = real(p)
        st.setdefault("mods", {}).setdefault("FlowWorks", {})["form_repairs"] = [dict(rec)]
        return st

    for got, expected in ((False, "queued"), (None, "waiting")):
        why = ("the code this tick runs (%s) does not hold %s; it does once the verified pointer passes it" % ("a" * 12,
               "b" * 12) if got is False else "could not look: git merge-base: boom")
        with patch.object(MD, "read_state", side_effect=with_landing):
            rd = dispatch(fx={"repair_landed": lambda w, g=got, y=why: (g, y)})
        row = rd["mods"]["FlowWorks"]
        if row.get("decision") != "repairing":
            check(False, "pointer-landing-wait-is-driven: the tick's row reads %r, not repairing (%s)"
                  % (row.get("decision"), row.get("why")))
            continue
        p = waited(rd, 60)
        check(p.get("m") == "MEASURED" and state(p) == expected
              and (expected != "queued" or (p.get("v") == 0 and (p.get("x") or {}).get("queued") == "FlowWorks"))
              and (expected != "waiting" or p.get("v") == 60),
              "pointer-landing-wait-is-driven: a repair landing the tick read %r: expected %s, got %s/%s/%r"
              % (got, expected, state(p) or p.get("m"), p.get("v"), (p.get("x") or {}).get("queued")))
    with patch.object(MD, "read_state", side_effect=with_landing):
        rd = dispatch(fx={"repair_landed": lambda w: (False, "the code this tick runs does not hold it")})
    (OW.ops_dir() / OW.VISIT_PROGRESS).unlink(missing_ok=True)
    s0 = OW.ingame_visit_stuck(NOW, dict(rd, at=OW.iso(NOW)))
    s = OW.ingame_visit_stuck(NOW + 5 * 3600, dict(rd, at=OW.iso(NOW + 5 * 3600)))
    check(s0.get("v") == 0 and (s.get("x") or {}).get("state") == "owed" and abs(s.get("v", -1) - 5.0) < 0.01,
          "pointer-landing-wait-is-driven: the no-progress clock still counts a visit held for the pointer (%s/%s)"
          % ((s.get("x") or {}).get("state"), s.get("v")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="repairing", why="repairing: x (refused for a fault of form)")
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60,
          "pointer-landing-wait-is-driven: a repairing row with no landing record still waits (%s/%s)"
          % (state(p), p.get("v")))


def t_far_whole_job_is_busy():
    """2026-12-12 4:00-4:39 AM PST: GimmeSomeSlack visit 2 owed 20 bridge checks at decision `live`: its Codex whole job
    rm-codex-job-a919193d9bf146b797e1cf65a7e4e583 (RIMMANDRAKE_GREEN_GIMMESOMESLACK_T_WIRE_JOBS_OFFLINE_RED_DECIDER) ran
    on SteveDesktop (codex_lane record: state sent, host SteveDesktop). The tick read it live from that record; the alarm
    has no detached run record for a whole job (far_run False), probed Archmagi's systemd, read the unit not found, and
    INGAME_VISIT_NO_DRIVER rang "no driver" at 36 min, reopening OPS_INGAME_VISIT_DRIVE_DPOF. A whole job the tick reads
    live on another host is a driver (the row's far_live); one on this host is probed here as before."""
    run = subprocess.run
    unit = "rm-codex-job-selftestfarwholejob"
    iid = "RIMMANDRAKE_GREEN_FLOWWORKS_SELFTEST_FAR_WHOLE_JOB"

    def probe(cmd, **kw):
        if cmd[0] == "systemctl":
            return subprocess.CompletedProcess(cmd, 0, "inactive\n", "")
        if cmd[0] == "ssh":
            raise AssertionError("the alarm ran ssh in the sense beat")
        return run(cmd, **kw)

    for how, host, expected in (("lane", "SteveDesktop", "busy"), ("fleet", "stevedesktop", "busy"),
                                ("lane", "Archmagi", "waiting"), ("lane", None, "waiting"),
                                ("fleet", "archmagi", "waiting")):
        rec = dict({"state": "sent", "unit": unit, "direct": True, "whole": True, "mod": "FlowWorks",
                    "provider": "codex"}, **({"host": host} if host else {}))
        row = dict({"item": iid, "mod": "FlowWorks", "status": "running", "unit": unit, "provider": "codex",
                    "at": NOW - 600}, **({"host": host} if host else {}))
        ws = {"items": {iid: rec}, "fleet": []} if how == "lane" else {"items": {}, "fleet": [row]}
        rd = dispatch(fx={"whole_state": ws})
        r = rd["mods"]["FlowWorks"]
        with patch.object(subprocess, "run", side_effect=probe):
            p = point()
        got = state(p) or p.get("m")
        check(unit in (r.get("live") or []) and got == expected and p.get("m") == "MEASURED"
              and (expected != "busy" or p.get("v") == 0),
              "far-whole-job-is-busy: a %s whole job on %s, expected %s, got %s (row %s, live %s, far_live %s)"
              % (how, host or "no host", expected, got, r.get("decision"), r.get("live"), r.get("far_live")))


def t_game_queue_is_driven():
    """2026-12-13 1:34 and 9:34 AM UTC: ExplosiveKnockback visit 2 (2 checks) and LeaningScrub visit 1 (80 checks) owed
    bridge checks at decision `bridge_held`: no game was free (ArchBig held by the WreckedMachines driver, ArchSmall by the
    DirectSun rehearsal, Steve1 and Steve2 by live visits), and INGAME_VISIT_NO_DRIVER rang "no driver" at 30 and 33 min,
    reopening OPS_INGAME_VISIT_DRIVE_DPOF twice in a day on a capacity wait that two Operations runs found real and not
    worth the touch. A visit the tick holds because every game it tried is taken has a driver, the tick, which launches it
    when a game frees (the row's games_full names the games it tried). A bridge_held row with no games tried (a pinned
    game that is not this machine's) still waits; a visit starved in the game queue stays the no-progress clock's."""
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="bridge_held", games_full=["ArchBig", "ArchSmall"],
                                   why="no game is free: ArchBig: driven by rm-x; ArchSmall: NOT TAKEABLE")
    p = waited(rd, 60)
    check(p.get("m") == "MEASURED" and p.get("v") == 0 and state(p) == "queued"
          and (p.get("x") or {}).get("queued") == "FlowWorks",
          "game-queue-is-driven: a visit held with every tried game taken reads 0 queued naming FlowWorks (%s/%s/%r)"
          % (state(p), p.get("v"), (p.get("x") or {}).get("queued")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="bridge_held", why="pinned game 'z' is not an Archmagi game for claude")
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60,
          "game-queue-is-driven: a bridge_held row that tried no game still waits (%s/%s)" % (state(p), p.get("v")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="bridge_held", games_full=["ArchBig"], visit=1)
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60,
          "game-queue-is-driven: a bridge_held row of another visit leaves this visit waiting (%s/%s)"
          % (state(p), p.get("v")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="bridge_held", games_full=["ArchBig", "ArchSmall"])
    (OW.ops_dir() / OW.VISIT_PROGRESS).unlink(missing_ok=True)
    s0 = OW.ingame_visit_stuck(NOW, dict(rd, at=OW.iso(NOW)))
    s = OW.ingame_visit_stuck(NOW + 7200, dict(rd, at=OW.iso(NOW + 7200)))
    check(s0.get("v") == 0 and (s.get("x") or {}).get("state") == "owed" and abs(s.get("v", -1) - 2.0) < 0.01,
          "game-queue-is-driven: the no-progress clock still counts a visit in the game queue (%s/%s)"
          % ((s.get("x") or {}).get("state"), s.get("v")))


def t_carry_wait_is_driven():
    """2026-12-13 7:01 PM PST: DirectSun visit 2's driver continuation found every game held and landed nothing; the
    tick's carry step stopped the visit (visit_unfinished) and INGAME_VISIT_NO_DRIVER rang at 30 min. The continuation
    now waits for a free game (left_open_continue GAME_WAIT, bec442c37e), and the tick's row reads `carry_waits` naming the ended
    run in waits_on. A visit the carry step holds waiting (a free game, a switch, the account gate) has a driver, the
    tick, which carries it on when the wait lifts: 0 queued. A carry_waits row of another visit leaves the visit
    waiting, and visit_unfinished (the Conductor's line) still waits."""
    unit = "rm-detached-bench-rimmandrake-drive-flowworks-in-game-visi-1797217044"
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="carry_waits", waits_on="%s: switch: no game of this machine reads free "
                                   "for FlowWorks: a HELD; b HELD" % unit)
    p = waited(rd, 60)
    check(p.get("m") == "MEASURED" and p.get("v") == 0 and state(p) == "queued"
          and (p.get("x") or {}).get("queued") == "FlowWorks",
          "carry-wait-is-driven: a visit the carry step holds waiting reads 0 queued naming FlowWorks (%s/%s/%r)"
          % (state(p), p.get("v"), (p.get("x") or {}).get("queued")))
    # A continuation waiting for a game can still starve without any check running.
    (OW.ops_dir() / OW.VISIT_PROGRESS).unlink(missing_ok=True)
    s0 = stuck(NOW, dict(rd, at=NOW))
    s = stuck(NOW + 5 * 3600, dict(rd, at=NOW + 5 * 3600))
    check(s0.get("m") == "MEASURED" and state(s0) == "owed" and s0.get("v") == 0
          and s.get("m") == "MEASURED" and state(s) == "owed" and s.get("v") == 5,
          "carry-wait-is-driven: the no-progress clock still counts a carry wait (%s/%s)"
          % (state(s), s.get("v")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="carry_waits", waits_on=unit, visit=1)
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60,
          "carry-wait-is-driven: a carry_waits row of another visit leaves this visit waiting (%s/%s)"
          % (state(p), p.get("v")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="visit_unfinished", why="nothing is live; the carry step of %s: none" % unit)
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60,
          "carry-wait-is-driven: a visit the carry step left for the Conductor still waits (%s/%s)"
          % (state(p), p.get("v")))


def t_account_hold_is_driven():
    """2026-12-16 02:06Z: DirectSun visit 3 owed 19 bridge checks while the Dispatcher's account pick held every Claude
    launch (decision account_hold, 38 min; steven's pacing line, lukas at runway 0), and INGAME_VISIT_NO_DRIVER rang at
    31 min on a hold the plan itself set. A visit the tick holds at account_hold has a driver, the tick, which launches
    it when the account gate lifts: 0 queued. A starved hold is the no-progress clock's (visit-stuck-clock), which keeps
    running; an account_hold row of another visit leaves this visit waiting."""
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="account_hold", klass="wait",
                                   why="waiting on account hold (38 min)")
    p = waited(rd, 60)
    check(p.get("m") == "MEASURED" and p.get("v") == 0 and state(p) == "queued"
          and (p.get("x") or {}).get("queued") == "FlowWorks",
          "account-hold-is-driven: a visit held at account_hold reads 0 queued naming FlowWorks (%s/%s/%r)"
          % (state(p), p.get("v"), (p.get("x") or {}).get("queued")))
    (OW.ops_dir() / OW.VISIT_PROGRESS).unlink(missing_ok=True)
    s0 = stuck(NOW, dict(rd, at=NOW))
    s = stuck(NOW + 5 * 3600, dict(rd, at=NOW + 5 * 3600))
    check(s0.get("m") == "MEASURED" and state(s0) == "owed" and s0.get("v") == 0
          and s.get("m") == "MEASURED" and state(s) == "owed" and s.get("v") == 5,
          "account-hold-is-driven: the no-progress clock still counts an account hold (%s/%s)"
          % (state(s), s.get("v")))
    rd = dispatch()
    rd["mods"]["FlowWorks"].update(decision="account_hold", visit=1)
    p = waited(rd, 60)
    check(state(p) == "waiting" and p.get("v") == 60,
          "account-hold-is-driven: an account_hold row of another visit leaves this visit waiting (%s/%s)"
          % (state(p), p.get("v")))


def t_queued_whole_job_is_driven():
    """2026-12-13 2:44 AM PST: GimmeSomeSlack visit 3 owed 13 bridge checks at decision `live`: its steward whole job
    RIMMANDRAKE_ROUTE_GIMMESOMESLACK_VISIT_THREE_FAILURES_RUN_TWO (Gemini) sat in codex_lane state `queued` (Archmagi load
    20.6 over its 17.5 line, no Gemini sign-in on SteveDesktop). The tick booked it as the mod's ledger run
    `whole-job:<item>` and counted it live; the alarm probed systemd for that name, read it not found, and called the
    visit undriven. A whole job the lane holds queued is driven by the lane, which sends it when a machine has room: the
    row's whole_queued names it, and the point reads 0 queued. Once the lane no longer holds it queued, the name is probed
    as before."""
    run = subprocess.run
    real = MD.read_state
    iid = "RIMMANDRAKE_ROUTE_FLOWWORKS_SELFTEST_QUEUED_WHOLE_JOB"
    unit = "whole-job:" + iid
    active = "rm-bench-flowworks-active-with-queued-job"
    probed = set()

    def probe(cmd, **kw):
        if cmd[0] == "systemctl":
            probed.add(cmd[-1])
            if cmd[-1] == active:
                return subprocess.CompletedProcess(cmd, 0, "active\n", "")
            return subprocess.CompletedProcess(cmd, 4, "", "Unit %s.service could not be found.\n" % unit)
        return run(cmd, **kw)

    def with_run(p):
        st = real(p)
        st.setdefault("mods", {}).setdefault("FlowWorks", {})["ledger_runs"] = [
            {"unit": unit, "item": iid, "at": NOW - 600}]
        return st

    for lane_state, other, expected, expected_probes in (
        ("queued", None, "queued", set()),
        ("queued", active, "busy", {active}),
        (None, None, "waiting", {unit}),
    ):
        rec = {"state": lane_state, "direct": True, "whole": True, "mod": "FlowWorks", "provider": "gemini",
               "queued_at": NOW - 600}
        ws = {"items": {iid: rec} if lane_state else {}, "fleet": []}
        with patch.object(MD, "read_state", side_effect=with_run):
            rd = dispatch(live=[other] if other else [], fx={"whole_state": ws})
        r = rd["mods"]["FlowWorks"]
        probed.clear()
        with patch.object(subprocess, "run", side_effect=probe):
            p = waited(rd, 60)
        check(probed == expected_probes and unit in (r.get("live") or []) and p.get("m") == "MEASURED" and state(p) == expected
              and (expected != "queued" or (p.get("v") == 0 and (p.get("x") or {}).get("queued") == "FlowWorks"))
              and (expected != "busy" or p.get("v") == 0)
              and (expected != "waiting" or p.get("v") == 60),
              "queued-whole-job-is-driven: a whole job the lane reads %r: expected %s, got %s/%s (row %s, live %s, "
              "whole_queued %s, probed %s, expected probes %s)" % (lane_state, expected, state(p) or p.get("m"), p.get("v"), r.get("decision"),
                                    r.get("live"), r.get("whole_queued"), probed, expected_probes))


def main():
    t_only_owed_bridge_checks_wait()
    t_either_game_driving_the_mod_is_busy()
    t_undriven_clock()
    t_live_pipeline_visit_is_busy()
    t_zero_token_rerun_wait_is_busy()
    t_zero_token_deploy_wait_is_busy()
    t_visit_writer_wait_is_busy()
    t_slow_lock_query_is_unmeasured()
    try:
        t_remote_driver_is_busy()
    except Exception as e:  # noqa: BLE001  red on the base code, not a crash of the rest
        check(False, "t_remote_driver_is_busy raised %s: %s" % (type(e).__name__, e))
    try:
        t_planned_stop_is_quiet()
    except Exception as e:  # noqa: BLE001  red on the base code, not a crash of the rest
        check(False, "t_planned_stop_is_quiet raised %s: %s" % (type(e).__name__, e))
    try:
        t_slot_queue_is_driven()
    except Exception as e:  # noqa: BLE001  red on the base code, not a crash of the rest
        check(False, "t_slot_queue_is_driven raised %s: %s" % (type(e).__name__, e))
    try:
        t_pointer_landing_wait_is_driven()
    except Exception as e:  # noqa: BLE001  red on the base code, not a crash of the rest
        check(False, "t_pointer_landing_wait_is_driven raised %s: %s" % (type(e).__name__, e))
    try:
        t_far_whole_job_is_busy()
    except Exception as e:  # noqa: BLE001  red on the base code, not a crash of the rest
        check(False, "t_far_whole_job_is_busy raised %s: %s" % (type(e).__name__, e))
    for t in (t_game_queue_is_driven, t_queued_whole_job_is_driven, t_carry_wait_is_driven,
              t_account_hold_is_driven):
        try:
            t()
        except Exception as e:  # noqa: BLE001  red on the base code, not a crash of the rest
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    t_could_not_look_is_unmeasured()
    t_alarm_crosses_and_reopens()
    for t in (t_visit_stuck_clock, t_visit_stuck_quiet_resets, t_visit_stuck_unmeasured):
        try:
            t()
        except Exception as e:  # noqa: BLE001  red on the base code, not a crash of the rest
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("modules: %s %s" % (OW.__file__, MD.__file__))
    print("selftest_ingame_visit_owed: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return bool(FAILS)


if __name__ == "__main__":
    sys.exit(main())
