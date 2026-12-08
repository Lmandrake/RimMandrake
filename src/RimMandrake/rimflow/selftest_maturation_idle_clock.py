#!/usr/bin/env python3
"""selftest_maturation_idle_clock.py -- class guard for OPS_MATURATION_IDLE_ADVANCING_MOD_CBFQ_PJIH.

Guards the whole class of false MATURATION_IDLE readings in maturation_dispatch.py where non-idle time
(live runs with delayed host_end/last_end, paused/blind/stopped mods, held/control_off/not_advancing mods,
queued whole jobs, owner holds, or pipeline pauses) leaks into `idle_owed_max_min` once the mod returns
to waiting:
  1. Outage 1 (2026-12-06 07:27 PST, GimmeSomeSlack 86..94 min): a live run ends before host_end updates
     last_end; the mod must not fall back to an older benched_at/last_end/since.
  2. Late-arriving last_end: once a newer last_end arrives on a later tick, an existing stale owed_since
     advances to it.
  3. Outage 2 (2026-12-06 08:38 PST, UtilityCreatures 61..91 min): a mod paused on `blind` (unreadable
     test table) must not bill its paused time when the table becomes readable.
  4. Outage 3 (2026-12-06 11:34 PST, UtilityCreatures & GimmeSomeSlack 60..103 min): a mod paused on
     `stopped` must not bill its stopped time when the stop lifts.
  5. Held classes (`not_advancing`, `control_off`): neither alarms while held nor bills held time when
     lifted.
  6. Queued whole job (`whole_job_queued`): neither alarms while queued nor bills queued time if dropped
     back to waiting.
  7. Owner hold and pipeline pause (original 2026-12-05 WreckedMachines 121 min ring): preserved.
  8. Positive control: a genuinely idle advancing mod (slots_full, never held/paused, or sitting past
     60 min after unpausing) still reads its full idle minutes and alarms past idle_alarm_min.

Runs completely offline in an isolated temp tree; touches no live state or repo ledger.
"""
import atexit
import datetime as dt
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")

TMP = tempfile.mkdtemp(prefix="maturation_idle_clock_")
atexit.register(lambda: shutil.rmtree(TMP, ignore_errors=True))

os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "disp")
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "mstate")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(TMP, "list_disp")
os.environ["RM_REFUSAL_DIR"] = os.path.join(TMP, "refusals")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(TMP, "ops")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(TMP, "wb")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ["RM_OWNER_HOLD_FILE"] = os.path.join(TMP, "mod_owner_hold.json")
os.environ["RM_PIPELINE_PAUSE_FILE"] = os.path.join(TMP, "pause.json")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "control.sqlite")
os.environ["RM_CONTROL_MODS"] = "Alpha"
os.environ["MATURATION_NOW_OUT"] = os.path.join(TMP, "page")
os.environ["RM_STAGE_LAND"] = "1"
for _sub in ("disp", "mstate", "list_disp", "refusals", "ops", "wb", "page", "repo"):
    os.makedirs(os.path.join(TMP, _sub), exist_ok=True)

for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import control as CTL  # noqa: E402
import maturation_dispatch as MD  # noqa: E402

MOD = "Alpha"
T0 = 1796600000.0
FAILS = []


def ok(name, cond, why=""):
    print("%s  %s%s" % ("ok   " if cond else "FAIL ", name, "" if cond else ": %s" % why))
    if not cond:
        FAILS.append("%s: %s" % (name, why))
    return cond


def _iso(epoch):
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_CLEAN_DB = os.path.join(TMP, "control_template.sqlite")
CTL.init(_CLEAN_DB)


def _reset():
    sd = MD.sdir()
    shutil.rmtree(sd, ignore_errors=True)
    os.makedirs(sd, exist_ok=True)
    for p in (os.environ["RM_OWNER_HOLD_FILE"], os.environ["RM_PIPELINE_PAUSE_FILE"]):
        if os.path.exists(p):
            os.remove(p)
    shutil.copyfile(_CLEAN_DB, os.environ["RM_CONTROL_DB"])
    with open(os.environ["RM_OWNER_HOLD_FILE"], "w", encoding="utf-8") as fh:
        json.dump({"holds": []}, fh)


def _cfg(**kw):
    c = dict(MD.load_cfg(), advancing=[MOD], enabled=True, max_live=0, idle_alarm_min=60,
             cap_tokens=500_000, stage_ceiling_tokens=5_000_000, settle_s=0,
             build_provider="claude", steward_provider="claude")
    c.update(kw)
    return c


def _facts(since_t, live=(), last_end=None, owed="build", refused=("b1",), table_error=None,
           whole_queued=(), whole_live=()):
    ids = None if table_error else list(refused)
    return {
        MOD: {
            "mod": MOD,
            "version": "0.1.0",
            "stage": "offline_build",
            "since": _iso(since_t),
            "owed": owed,
            "build_refusals": [],
            "refused_bars": ids,
            "bar_fp": {x: "fp-" + x for x in (ids or [])},
            "table_error": table_error,
            "other_refusals": [],
            "observed": {},
            "hand_steps": [],
            "live_units": list(live),
            "last_end": last_end,
            "stage_runs": {},
            "box_runs": {},
            "run_tokens": {},
            "ended_runs": [],
            "runs_seen": [],
            "dead_unfinished": [],
            "killed": {},
            "arrived": {"offline_build": since_t},
            "whole_queued": list(whole_queued),
            "whole_live": list(whole_live),
            "whole_by_item": {},
            "ingame_live_other": [],
        }
    }


def _fx(facts_fn, **extra):
    base = {
        "autonomy": False,
        "facts": facts_fn,
        "account": lambda: (True, "test account KEEP"),
        "releases": lambda: ([], 0),
        "code": lambda: "testcode000",
        "known": lambda: set(),
        "clone": lambda: (0, 0),
        "clone_head": lambda: "deadbeef0000",
        "sync_clone": lambda: {"ok": True},
        "build_provider": "claude",
        "steward_provider": "claude",
        "pins": lambda: {},
        "drain": lambda now: None,
        "pause": lambda now: {"all": None, "mods": {}, "error": None, "said": []},
        "pipe_off_end": lambda now: ([], None),
        "convergence": lambda root_, rd: rd.update(convergence={}),
        "whole_room": lambda: {"Archmagi": {"ok": True, "providers": {"gemini": {"ok": True, "room": 1}}}},
        "hands": None,
        "rescue": None,
        "page_wake": lambda: None,
    }
    base.update(extra)
    return base


def _run_tick(cfg, facts_dict, now, **fx_extra):
    root = os.path.join(TMP, "repo")
    return MD.tick(root, cfg, True, fx=_fx(lambda: facts_dict, **fx_extra), now=now, page=False)


def main():
    saved_oh_load = MD.OH.load
    saved_record_spend = MD.record_spend
    saved_end_ledger = MD.end_ledger_runs
    saved_slow = MD.slow_chores
    saved_book = MD.book_refunds
    MD.record_spend = lambda *a, **k: {}
    MD.end_ledger_runs = lambda *a, **k: []
    MD.slow_chores = lambda *a, **k: None
    MD.book_refunds = lambda *a, **k: []
    try:
        # 1. Outage 1 replay (GimmeSomeSlack, 2026-12-06 07:27 PST: 86..94 min):
        #    Held at T0 -> live remote steward at T0+80m -> steward ends at T0+81m BEFORE host_end updates last_end.
        _reset()
        cfg = _cfg(max_live=0)
        MD.OH.load = lambda: {MOD: {"mod": MOD, "date": "2026-12-06", "said": "hold"}}
        _run_tick(cfg, _facts(T0 - 7200), T0)
        MD.OH.load = lambda: {}
        _run_tick(cfg, _facts(T0 - 7200, live=["rm-detached-remote-steward-1"], last_end=T0 - 3600), T0 + 80 * 60)
        rd = _run_tick(cfg, _facts(T0 - 7200, live=[], last_end=T0 - 3600), T0 + 81 * 60)
        ok("outage1_live_end_before_host_end",
           rd["idle_owed_max_min"] <= 1 and rd["idle_owed_mods"] == [],
           "after live run ends before host_end updates last_end, expected <=1 min, got %s (%s)"
           % (rd["idle_owed_max_min"], rd["idle_owed_mods"]))

        # 2. Delayed last_end arriving on a later tick advances an already-set stale owed_since.
        _reset()
        with open(os.path.join(MD.sdir(), "state.json"), "w", encoding="utf-8") as fh:
            json.dump({"mods": {MOD: {"owed_since": T0 - 90 * 60}}}, fh)
        rd1 = _run_tick(cfg, _facts(T0 - 120 * 60, last_end=None), T0)
        rd2 = _run_tick(cfg, _facts(T0 - 120 * 60, last_end=T0 + 30), T0 + 60)
        ok("late_last_end_advances_owed_since",
           rd1["idle_owed_max_min"] == 90 and rd2["idle_owed_max_min"] <= 1 and rd2["idle_owed_mods"] == [],
           "expected 90 -> <=1 min once delayed last_end arrived, got %s -> %s"
           % (rd1["idle_owed_max_min"], rd2["idle_owed_max_min"]))

        # 3. Outage 2 replay (UtilityCreatures, 2026-12-06 08:38 PST: jumped 0 -> 61..91 min):
        #    Mod sits `blind` (klass=paused) for 60 min, then test table becomes readable -> slots_full.
        _reset()
        r_b1 = _run_tick(cfg, _facts(T0 - 120 * 60, table_error="missing every_decider_runnable_today"), T0)
        r_b2 = _run_tick(cfg, _facts(T0 - 120 * 60, table_error="missing every_decider_runnable_today"), T0 + 60 * 60)
        r_b3 = _run_tick(cfg, _facts(T0 - 120 * 60, table_error=None, refused=("b1",)), T0 + 61 * 60)
        ok("outage2_paused_blind_does_not_bill_paused_time",
           r_b1["idle_owed_max_min"] == 0 and r_b2["idle_owed_max_min"] == 0
           and r_b3["idle_owed_max_min"] <= 1 and r_b3["idle_owed_mods"] == [],
           "expected 0, 0 -> <=1 min after blind pause cleared, got %s, %s -> %s (%s)"
           % (r_b1["idle_owed_max_min"], r_b2["idle_owed_max_min"], r_b3["idle_owed_max_min"], r_b3["idle_owed_mods"]))

        # 4. Outage 3 replay (UtilityCreatures & GimmeSomeSlack, 2026-12-06 11:34 PST: jumped 0 -> 60..103 min):
        #    Mod sits `stopped` (klass=paused) for 60 min, then stop lifts (refused subset shrinks) -> slots_full.
        _reset()
        with open(os.path.join(MD.sdir(), "state.json"), "w", encoding="utf-8") as fh:
            json.dump({"mods": {MOD: {"stopped": {"ids": ["b1", "b2"], "at": T0, "why": "failed 2 times"}}}}, fh)
        r_s1 = _run_tick(cfg, _facts(T0 - 120 * 60, refused=("b1", "b2")), T0)
        r_s2 = _run_tick(cfg, _facts(T0 - 120 * 60, refused=("b1", "b2")), T0 + 60 * 60)
        r_s3 = _run_tick(cfg, _facts(T0 - 120 * 60, refused=("b1",)), T0 + 61 * 60)
        ok("outage3_paused_stopped_does_not_bill_stopped_time",
           r_s1["mods"][MOD]["decision"] == "stopped" and r_s1["idle_owed_max_min"] == 0
           and r_s2["idle_owed_max_min"] == 0
           and r_s3["mods"][MOD]["decision"] == "slots_full"
           and r_s3["idle_owed_max_min"] <= 1 and r_s3["idle_owed_mods"] == [],
           "expected 0, 0 -> <=1 min after stop lifted, got %s, %s -> %s (%s)"
           % (r_s1["idle_owed_max_min"], r_s2["idle_owed_max_min"], r_s3["idle_owed_max_min"], r_s3["idle_owed_mods"]))

        # 5. Held classes (`not_advancing` via one_mod_gate and `control_off` via pipe off):
        #    Must read 0 while held (klass=held) AND <=1 min right after lifting.
        _reset()
        CTL.switch("stage:offline_build", True, why="test pipe off")
        cfg_go = _cfg(max_live=4)
        r_c1 = _run_tick(cfg_go, _facts(T0 - 120 * 60, refused=("b1",)), T0)
        r_c2 = _run_tick(cfg_go, _facts(T0 - 120 * 60, refused=("b1",)), T0 + 60 * 60)
        CTL.switch("stage:offline_build", False, why="test pipe on")
        r_c3 = _run_tick(_cfg(max_live=0), _facts(T0 - 120 * 60, refused=("b1",)), T0 + 61 * 60)
        ok("held_control_off_excluded_and_benched",
           r_c1["mods"][MOD]["decision"] == "control_off" and r_c1["idle_owed_max_min"] == 0
           and r_c2["idle_owed_max_min"] == 0
           and r_c3["idle_owed_max_min"] <= 1 and r_c3["idle_owed_mods"] == [],
           "control_off expected 0, 0 -> <=1 min, got %s (dec=%s), %s -> %s"
           % (r_c1["idle_owed_max_min"], r_c1["mods"][MOD]["decision"], r_c2["idle_owed_max_min"],
              r_c3["idle_owed_max_min"]))

        # 5b. reading() excludes klass="held" (not_advancing, control_off) and klass="rested" directly.
        r_held = MD.reading(cfg, [
            {"mod": MOD, "stage": "offline_build", "owed": "build", "live": [],
             "decision": "not_advancing", "klass": "held", "idle_min": 240},
            {"mod": "Beta", "stage": "offline_build", "owed": "build", "live": [],
             "decision": "rested", "klass": "rested", "idle_min": 240},
        ], T0)
        ok("reading_excludes_held_and_rested_classes",
           r_held["idle_owed_max_min"] == 0 and r_held["idle_owed_mods"] == [],
           "held/rested rows must read 0 idle, got %s (%s)"
           % (r_held["idle_owed_max_min"], r_held["idle_owed_mods"]))

        # 6. Queued whole job (`whole_job_queued`): neither alarms while queued nor bills queued time when dropped.
        _reset()
        wq = [{"item": "RIMMANDRAKE_AUTOBUILD_ALPHA_ONE", "provider": "gemini", "state": "queued", "why": "waiting"}]
        r_q1 = _run_tick(cfg, _facts(T0 - 120 * 60, whole_queued=wq), T0)
        r_q2 = _run_tick(cfg, _facts(T0 - 120 * 60, whole_queued=wq), T0 + 70 * 60)
        r_q3 = _run_tick(cfg, _facts(T0 - 120 * 60, whole_queued=()), T0 + 71 * 60)
        ok("whole_job_queued_does_not_bill_queued_time",
           r_q1["mods"][MOD]["decision"] == "whole_job_queued" and r_q1["idle_owed_max_min"] == 0
           and r_q2["idle_owed_max_min"] == 0
           and r_q3["idle_owed_max_min"] <= 1 and r_q3["idle_owed_mods"] == [],
           "whole_job_queued expected 0, 0 -> <=1 min, got %s, %s -> %s"
           % (r_q1["idle_owed_max_min"], r_q2["idle_owed_max_min"], r_q3["idle_owed_max_min"]))

        # 7. Owner hold & pipeline pause (original WreckedMachines 2026-12-05 ring preserved).
        _reset()
        MD.OH.load = lambda: {MOD: {"mod": MOD, "date": "2026-12-05", "said": "hold"}}
        _run_tick(cfg, _facts(T0 - 7200), T0)
        MD.OH.load = lambda: {}
        r_h = _run_tick(cfg, _facts(T0 - 7200), T0 + 60)
        ok("owner_hold_lift_starts_clock_fresh",
           r_h["idle_owed_max_min"] <= 1 and r_h["idle_owed_mods"] == [],
           "after owner hold lift expected <=1 min, got %s" % r_h["idle_owed_max_min"])

        _reset()
        pz_entry = {"why": "planted pause", "by": "test", "at": T0 - 600, "mod": MOD}
        pz = {"all": None, "mods": {MOD: pz_entry}, "error": None, "said": []}
        _run_tick(cfg, _facts(T0 - 7200), T0, pause=lambda now: pz)
        r_p = _run_tick(cfg, _facts(T0 - 7200), T0 + 60)
        ok("pipeline_pause_lift_starts_clock_fresh",
           r_p["idle_owed_max_min"] <= 1 and r_p["idle_owed_mods"] == [],
           "after pipeline pause lift expected <=1 min, got %s" % r_p["idle_owed_max_min"])

        # 8. Positive controls: genuinely idle advancing mods STILL alarm!
        _reset()
        r_g1 = _run_tick(cfg, _facts(T0 - 90 * 60), T0)
        r_g2 = _run_tick(cfg, _facts(T0 - 90 * 60), T0 + 5 * 60)
        ok("genuine_idle_never_benched_still_alarms",
           r_g1["idle_owed_max_min"] == 90 and r_g1["idle_owed_mods"] == [MOD]
           and r_g2["idle_owed_max_min"] == 95 and r_g2["idle_owed_mods"] == [MOD],
           "expected 90 -> 95 min on genuine slots_full wait, got %s -> %s (%s)"
           % (r_g1["idle_owed_max_min"], r_g2["idle_owed_max_min"], r_g2["idle_owed_mods"]))

        # Genuine idle AFTER a pause clears: 1 min right after unpause, 65 min after sitting slots_full for 65 min.
        _reset()
        _run_tick(cfg, _facts(T0 - 120 * 60, table_error="missing field"), T0)
        r_u1 = _run_tick(cfg, _facts(T0 - 120 * 60, table_error=None), T0 + 60)
        r_u2 = _run_tick(cfg, _facts(T0 - 120 * 60, table_error=None), T0 + 65 * 60)
        ok("genuine_idle_after_unpause_still_alarms_past_60",
           r_u1["idle_owed_max_min"] == 1 and r_u1["idle_owed_mods"] == []
           and r_u2["idle_owed_max_min"] == 65 and r_u2["idle_owed_mods"] == [MOD],
           "expected 1 (clear) -> 65 (alarm) after unpause + 65m slots_full, got %s (%s) -> %s (%s)"
           % (r_u1["idle_owed_max_min"], r_u1["idle_owed_mods"], r_u2["idle_owed_max_min"], r_u2["idle_owed_mods"]))
    finally:
        MD.OH.load = saved_oh_load
        MD.record_spend = saved_record_spend
        MD.end_ledger_runs = saved_end_ledger
        MD.slow_chores = saved_slow
        MD.book_refunds = saved_book

    if FAILS:
        print("%d failed" % len(FAILS))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
