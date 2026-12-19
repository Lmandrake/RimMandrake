#!/usr/bin/env python3
"""Unit tests for the promises of design/specs/2026-12-07-one-decider/mod_live_count_boundary.md.

Runs real mod_live_count.py, account_plan.py, maturation_dispatch.py, maturation_hands.py,
and control_settings.py against fakes (fake clock, temporary control.db, temporary plan_dir,
temporary maturation_dispatch dir). Never reads or writes live state and never runs a real
subprocess, game, or LLM call.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(UTILS))

os.environ["RM_UNDER_SELFTEST"] = "1"

import account_plan as AP  # noqa: E402
import control as C  # noqa: E402
import control_settings as CS  # noqa: E402
import mod_live_count as MLC  # noqa: E402


NOW = 1796800000.0
RESET_5H = NOW + 5 * 3600.0
RESET_15H = NOW + 15 * 3600.0
RESET_48H = NOW + 48 * 3600.0


def _make_frame(
    *,
    live="steven",
    steven_left=70.0,
    steven_reset=RESET_15H,
    steven_ok=True,
    system_left=1.0,
    system_reset=RESET_15H,
    lukas_left=1.0,
    lukas_reset=RESET_48H,
    burn_h=0.6,
    load=6.0,
    ncpu=14,
    short_closed=False,
    now=NOW,
):
    def row(left, reset, ok=True, short_left=50.0):
        if not ok:
            return {"source": "ESTIMATE", "stale": True, "week_pct_left": left, "age_min": 90.0}
        r = {
            "source": "MEASURED",
            "stale": False,
            "week_pct_left": left,
            "week_resets_at": AP.iso(reset),
            "age_min": 5.0,
        }
        if short_closed:
            r["session_pct_left"] = 0.0
            r["session_resets_at"] = AP.iso(now + 1800.0)
        else:
            r["session_pct_left"] = short_left
        return r

    rows = {
        "steven": row(steven_left, steven_reset, ok=steven_ok),
        "system": row(system_left, system_reset, ok=True),
        "lukas": row(lukas_left, lukas_reset, ok=True),
    }
    return {
        "now": now,
        "live": live,
        "rows": rows,
        "codex": {"left": 50.0, "ok": True, "state": "MEASURED", "reset": RESET_48H, "age_min": 5.0, "burn_h": 1.0},
        "agy": {"left": 80.0, "ok": True, "state": "MEASURED", "reset": RESET_48H, "age_min": 5.0, "burn_h": 0.5},
        "genai": ["absent", None],
        "notice": None,
        "published": None,
        "runs": [],
        "markers": {},
        "switches": [],
        "series": [],
        "burn_h": burn_h,
        "load": load,
        "ncpu": ncpu,
    }


def _make_plan(*, steven_line=52.0, steven_warn=None):
    plan = AP.first_plan()
    steven_step = {"name": "steven_test", "use": "steven", "leave": steven_line, "why": "unit test"}
    if steven_warn is not None:
        steven_step["warn"] = steven_warn
    plan["steps"] = [
        steven_step,
        {"name": "system", "use": "system", "leave": 1.0, "why": "standing"},
        {"name": "lukas", "use": "lukas", "leave": 1.0, "why": "standing"},
        {"name": "codex", "use": "codex", "leave": 25.0, "why": "standing"},
    ]
    return plan


def _mat_reading(mods: dict, *, at=NOW):
    return {"schema": 1, "at": at, "enabled": True, "mods": mods}


def t_supply_cap_follows_account_runway_and_gate():
    """Promise: supply_cap_follows_account_runway_and_gate."""
    plan = _make_plan(steven_line=52.0, steven_warn=5.0)
    plan_no_warn = _make_plan(steven_line=52.0)

    # 1. Moderate runway: 18% usable (70 - 52) over 15 h -> 1.2 %/h -> cap 2 at 0.5 %/h/run.
    f_mod = _make_frame(steven_left=70.0, steven_reset=RESET_15H, system_reset=RESET_15H)
    d_mod = AP.decide(plan, f_mod)
    bm_mod = AP.burn_mode(plan, f_mod)
    s_mod = MLC.supply_capacity(plan, f_mod, d_mod, bm_mod, now=NOW, ceiling=4)
    assert s_mod["status"] == "MEASURED" and s_mod["cap"] == 2, s_mod

    # 2. Tight runway (outside warning zone): 4% usable over 48 h -> 0.08 %/h -> clamps up to cap 1.
    f_tight = _make_frame(steven_left=56.0, steven_reset=RESET_48H, system_reset=RESET_48H)
    d_tight = AP.decide(plan_no_warn, f_tight)
    assert not d_tight.get("warning"), d_tight
    bm_tight = AP.burn_mode(plan_no_warn, f_tight)
    s_tight = MLC.supply_capacity(plan_no_warn, f_tight, d_tight, bm_tight, now=NOW, ceiling=4)
    assert s_tight["status"] == "MEASURED" and s_tight["cap"] == 1, s_tight

    # 3. Warning zone: 55% left with line 52% and warn 5% (warn_line=57%) -> cap 1 even when pool has headroom for 4.
    f_warn = _make_frame(steven_left=55.0, steven_reset=RESET_5H, system_left=26.0, system_reset=RESET_5H)
    d_warn = AP.decide(plan, f_warn)
    assert d_warn.get("warning"), d_warn
    bm_warn = AP.burn_mode(plan, f_warn)
    s_warn = MLC.supply_capacity(plan, f_warn, d_warn, bm_warn, now=NOW, ceiling=4)
    assert s_warn["status"] == "MEASURED" and s_warn["cap"] == 1, s_warn

    # 4. Burn Mode on: 25% usable (77 - 52) with 5 h to reset -> target 5.0 %/h -> cap 4 (ceiling).
    f_burn = _make_frame(steven_left=77.0, steven_reset=RESET_5H, system_reset=RESET_48H, burn_h=0.5)
    d_burn = AP.decide(plan, f_burn)
    bm_burn = AP.burn_mode(plan, f_burn)
    assert bm_burn["accounts"]["steven"]["state"] == "on", bm_burn
    s_burn = MLC.supply_capacity(plan, f_burn, d_burn, bm_burn, now=NOW, ceiling=4)
    assert s_burn["status"] == "MEASURED" and s_burn["cap"] == 4, s_burn

    # 4b. Burn Mode target_burn_pct_h lifts cap above pool rate alone: f_mod pool rate is 1.2 %/h (cap 2),
    #     while Burn Mode on with target_burn_pct_h=2.5 lifts avail_rate to 2.5 %/h -> cap 4.
    bm_lift = {"accounts": {"steven": {"state": "on", "target_burn_pct_h": 2.5}}}
    s_burn_lift = MLC.supply_capacity(plan, f_mod, d_mod, bm_lift, now=NOW, ceiling=4)
    assert (
        s_burn_lift["status"] == "MEASURED"
        and s_burn_lift["burn_mode"] == "on"
        and s_burn_lift["avail_rate_pct_h"] == 2.5
        and s_burn_lift["cap"] == 4
    ), s_burn_lift

    # 5. At or under leave line (soft/stop): cap 0.
    f_stop = _make_frame(steven_left=50.0, steven_reset=RESET_15H)
    d_stop = AP.decide(plan, f_stop)
    bm_stop = AP.burn_mode(plan, f_stop)
    s_stop = MLC.supply_capacity(plan, f_stop, d_stop, bm_stop, now=NOW, ceiling=4)
    assert s_stop["status"] == "MEASURED" and s_stop["cap"] == 0, s_stop

    # 5b. Account decision gate (AP.REFUSES: switch/stop/stopped/soft/hold): cap 0 even when usable points remain.
    f_switch = _make_frame(steven_left=50.0, steven_reset=RESET_15H, system_left=26.0, system_reset=RESET_15H)
    d_switch = AP.decide(plan, f_switch)
    assert d_switch.get("do") == "switch", d_switch
    bm_switch = AP.burn_mode(plan, f_switch)
    s_switch = MLC.supply_capacity(plan, f_switch, d_switch, bm_switch, now=NOW, ceiling=4)
    assert s_switch["status"] == "MEASURED" and s_switch["cap"] == 0, s_switch
    for gate_do in ("switch", "stop", "stopped", "soft", "hold"):
        s_gate = MLC.supply_capacity(plan, f_mod, {"do": gate_do}, bm_mod, now=NOW, ceiling=4)
        assert s_gate["status"] == "MEASURED" and s_gate["cap"] == 0, (gate_do, s_gate)

    # 6. Exhausted 5h short window: cap 0 even with 70% weekly left.
    f_short = _make_frame(steven_left=70.0, steven_reset=RESET_15H, short_closed=True)
    d_short = AP.decide(plan, f_short)
    bm_short = AP.burn_mode(plan, f_short)
    s_short = MLC.supply_capacity(plan, f_short, d_short, bm_short, now=NOW, ceiling=4)
    assert s_short["status"] == "MEASURED" and s_short["cap"] == 0, s_short

    # 7. Unmeasured meter: COULD NOT LOOK, cap=None (never 0, never guessed high).
    f_unm = _make_frame(steven_left=70.0, steven_ok=False)
    d_unm = {"do": "normal", "account": "steven", "can_now": []}
    bm_unm = AP.burn_mode(plan, f_unm)
    s_unm = MLC.supply_capacity(plan, f_unm, d_unm, bm_unm, now=NOW, ceiling=4)
    assert s_unm["status"] == "COULD NOT LOOK" and s_unm["cap"] is None, s_unm

    # 8. Thin runway bounded by MIN_PTS_PER_SLOT: 3% usable over 1 h -> rate 3.0 %/h (6 rate slots),
    #    but floor(3.0 / 2.0) = 1 usable slot -> cap 1.
    reset_1h = NOW + 3600.0
    f_thin = _make_frame(steven_left=55.0, steven_reset=reset_1h, system_reset=reset_1h)
    d_thin = AP.decide(plan_no_warn, f_thin)
    assert not d_thin.get("warning"), d_thin
    bm_thin = AP.burn_mode(plan_no_warn, f_thin)
    s_thin = MLC.supply_capacity(plan_no_warn, f_thin, d_thin, bm_thin, now=NOW, ceiling=4)
    assert s_thin["status"] == "MEASURED" and s_thin["cap"] == 1, s_thin

    # 9. Usable Claude pool points across ready accounts (can_now): steven 5% usable + system 25% usable
    #    = 30% pool over 15 h -> 2.0 %/h -> cap 4 (steven alone would be 0.33 %/h -> cap 1).
    f_pool = _make_frame(steven_left=57.0, steven_reset=RESET_15H, system_left=26.0, system_reset=RESET_15H)
    d_pool = AP.decide(plan_no_warn, f_pool)
    assert "system" in (d_pool.get("can_now") or ()), d_pool
    bm_pool = AP.burn_mode(plan_no_warn, f_pool)
    s_pool = MLC.supply_capacity(plan_no_warn, f_pool, d_pool, bm_pool, now=NOW, ceiling=4)
    assert s_pool["status"] == "MEASURED" and s_pool["pool_usable_pts"] == 30.0 and s_pool["cap"] == 4, s_pool


def _pool_case(*, lukas_row, drop_step=None):
    """The measured case of 2026-12-09 23:15 PST: system live at 93%, steven at 94% on its line schedule (52, 30, 20, 10),
    lukas a row that the caller gives (an estimate at 100% in the measured case)."""
    now = AP.stamp("2026-12-09T23:15:00-08:00")
    plan = _make_plan()
    if drop_step is not None:
        plan["steps"] = [s for s in plan["steps"] if s["use"] != drop_step]
    for s in plan["steps"]:
        if s["use"] == "steven":
            s.update(name="steven", leave=52.0,
                     schedule="Mon 00:00=52 hold; Tue 06:00=30 hold; Wed 06:00=20 hold; Wed 13:00=10 hold",
                     when="hours_since_reset <= 48 or hours_to_reset <= 62")
    frame = _make_frame(live="system", system_left=93.0, steven_left=94.0, burn_h=0.7, now=now)
    frame["rows"]["system"]["week_resets_at"] = "2026-12-16T11:59:00-08:00"
    frame["rows"]["steven"]["week_resets_at"] = "2026-12-16T14:00:00-08:00"
    frame["rows"]["lukas"] = lukas_row
    d, bm = AP.decide(plan, frame), AP.burn_mode(plan, frame)
    return MLC.supply_capacity(plan, frame, d, bm, now=now, ceiling=4)


def _lukas_estimate(age_min=120.0, left=100.0):
    return {"source": "ESTIMATE", "stale": False, "week_pct_left": left, "age_min": age_min,
            "week_resets_at": "2026-12-16T15:00:00-08:00"}


def t_supply_counts_the_whole_claude_pool():
    """Promise: supply_counts_the_whole_claude_pool (the measured case: system 93% live, steven 94% on its schedule,
    lukas an estimate at 100%; the old count read 1 slot and left 168 points to expire)."""
    # 1. the measured case: system 92 + steven 84 (its schedule ends at 10%) + lukas 99 x 50% = 225.5 points.
    s = _pool_case(lukas_row=_lukas_estimate())
    assert s["status"] == "MEASURED" and s["pool_usable_pts"] == 225.5, s
    assert s["cap"] == 2, s            # 225.5 / 159.75 h = 1.41 %/h -> 2 slots at 0.5 %/h/run (the old count: 1)
    for name in ("system", "steven", "lukas"):
        assert name in s["why"], s["why"]
    assert "estimate" in s["why"] and "codex" not in s["why"] and "agy" not in s["why"], s["why"]
    assert [a["account"] for a in s["pool"]] == ["system", "steven", "lukas"], s["pool"]
    # 1b. a FRESH estimate (the measured case's own age, 42.7 min: one missed token warm) counts in full. Danger of
    # the half count there: the run cap fell 3 -> 2 on 2026-12-11 at 11:00 PM (steven) and again at 11:40 PM (lukas)
    # for the 45 min until the next hourly warm, with three mods at slots_full and a game free.
    s = _pool_case(lukas_row=_lukas_estimate(age_min=42.7))
    assert s["pool_usable_pts"] == 275.0 and s["cap"] == 3, s
    assert next(x for x in s["pool"] if x["account"] == "lukas")["basis"] == "estimate", s["pool"]
    s = _pool_case(lukas_row=_lukas_estimate(age_min=MLC.ESTIMATE_FRESH_MIN + 1))
    assert s["pool_usable_pts"] == 225.5 and s["cap"] == 2, s
    # 2. lukas measured at 100%: the whole 275 points count -> 1.72 %/h -> 3 slots.
    row = {"source": "MEASURED", "stale": False, "week_pct_left": 100.0, "age_min": 5.0,
           "week_resets_at": "2026-12-16T15:00:00-08:00"}
    s = _pool_case(lukas_row=row)
    assert s["pool_usable_pts"] == 275.0 and s["cap"] == 3, s
    # 3. an estimate older than ESTIMATE_MAX_AGE_H counts nothing, and the why names it with its reason.
    s = _pool_case(lukas_row=_lukas_estimate(age_min=13 * 60.0))
    assert s["pool_usable_pts"] == 176.0, s
    assert "lukas" in s["why"] and "not counted" in s["why"], s["why"]
    # 3b. an estimate with missing/None age_min counts nothing and is named with its reason.
    for missing_age_row in (
        {"source": "ESTIMATE", "stale": False, "week_pct_left": 100.0, "age_min": None,
         "week_resets_at": "2026-12-16T15:00:00-08:00"},
        {"source": "ESTIMATE", "stale": False, "week_pct_left": 100.0,
         "week_resets_at": "2026-12-16T15:00:00-08:00"},
    ):
        s = _pool_case(lukas_row=missing_age_row)
        assert s["pool_usable_pts"] == 176.0, s
        assert any(x["account"] == "lukas" and "unknown age" in x["why"] for x in s["pool_left_out"]), s["pool_left_out"]
        assert "lukas" in s["why"] and "not counted" in s["why"], s["why"]
    # 3c. a measured reading with no reset time counts nothing and is named with its reason.
    no_reset_row = {"source": "MEASURED", "stale": False, "week_pct_left": 100.0, "age_min": 5.0}
    s = _pool_case(lukas_row=no_reset_row)
    assert s["pool_usable_pts"] == 176.0, s
    assert any(x["account"] == "lukas" and "no reset time" in x["why"] for x in s["pool_left_out"]), s["pool_left_out"]
    assert "lukas" in s["why"] and "not counted" in s["why"], s["why"]
    # 4. no reading at all: nothing counted for lukas, and it is named.
    s = _pool_case(lukas_row={})
    assert s["pool_usable_pts"] == 176.0 and "lukas" in s["why"] and "not counted" in s["why"], s
    # 5. an estimate is a ceiling: an estimate at 40% counts 50% of its 39 points above the line.
    s = _pool_case(lukas_row=_lukas_estimate(left=40.0))
    assert s["pool_usable_pts"] == 195.5, s
    # 6. a stale measured reading counts as an estimate ceiling (50% of 79 points above line = 39.5).
    stale_row = {"source": "MEASURED", "stale": True, "week_pct_left": 80.0, "age_min": 90.0,
                 "week_resets_at": "2026-12-16T15:00:00-08:00"}
    s = _pool_case(lukas_row=stale_row)
    assert s["pool_usable_pts"] == 215.5, s
    lukas_part = next(p for p in s["pool"] if p["account"] == "lukas")
    assert lukas_part["basis"] == "estimate" and lukas_part["pts"] == 39.5, lukas_part
    # 7. a reading whose reset has passed with no new reading counts nothing and is named with its reason.
    passed_row = {"source": "ESTIMATE", "stale": False, "week_pct_left": 100.0, "age_min": 10.0,
                  "week_resets_at": "2026-12-09T22:00:00-08:00"}
    s = _pool_case(lukas_row=passed_row)
    assert s["pool_usable_pts"] == 176.0, s
    assert any(x["account"] == "lukas" and "RESET PASSED" in x["why"] for x in s["pool_left_out"]), s["pool_left_out"]
    assert "lukas" in s["why"] and "not counted" in s["why"], s["why"]
    # 8. an account that no step of the account plan uses counts nothing and is named with its reason.
    s = _pool_case(lukas_row=row, drop_step="lukas")
    assert s["pool_usable_pts"] == 176.0, s
    assert any(x["account"] == "lukas" and "no step" in x["why"] for x in s["pool_left_out"]), s["pool_left_out"]
    assert "lukas" in s["why"] and "not counted" in s["why"], s["why"]
    # 9. earlier-resetting account dominates the pool rate over a later-resetting account (max cumulative pts/h
    #    in reset order, not total pts divided by the latest reset).
    plan_early = _make_plan(steven_line=52.0)
    f_early = _make_frame(
        steven_left=62.0, steven_reset=NOW + 5 * 3600.0,
        system_left=11.0, system_reset=NOW + 100 * 3600.0,
        lukas_left=1.0, lukas_reset=NOW + 120 * 3600.0,
        burn_h=3.0,
    )
    d_early, bm_early = AP.decide(plan_early, f_early), AP.burn_mode(plan_early, f_early)
    s_early = MLC.supply_capacity(plan_early, f_early, d_early, bm_early, now=NOW, ceiling=4)
    assert s_early["status"] == "MEASURED" and s_early["burn_mode"] == "off", s_early
    assert s_early["pool_usable_pts"] == 20.0 and s_early["avail_rate_pct_h"] == 2.0 and s_early["cap"] == 4, s_early


def t_supply_counts_points_expiring_in_fifteen_seconds():
    plan = _make_plan()
    frame = _make_frame(steven_left=60.0, steven_reset=NOW + 15, system_reset=NOW + 24 * 3600)
    supply = MLC.supply_capacity(plan, frame, {"do": "normal"}, {"accounts": {}}, now=NOW, ceiling=4)

    assert supply["cap"] == 4 and supply["avail_rate_pct_h"] == 1920.0, supply


def t_codex_gemini_agy_are_not_in_the_count():
    """Promise: codex_gemini_agy_are_not_in_the_count (the frame holds codex at 50% and agy at 80%; the plan has a codex
    step; none of the three enters the pool, and the pool is the same with them absent)."""
    s = _pool_case(lukas_row=_lukas_estimate())
    claude = set(AP.claude_accounts(_make_plan()))
    assert {x["account"] for x in s["pool"]} <= claude, s["pool"]
    assert not {"codex", "agy", "gemini"} & {x["account"] for x in s["pool"] + s["pool_left_out"]}, s
    assert s["pool_usable_pts"] == 225.5, s


def t_load_cap_bounds_slots_by_machine_headroom():
    """Promise: load_cap_bounds_slots_by_machine_headroom."""
    # 14 cores * 1.25 = 17.5 launch line, load_per_run = 2.0.
    lc_low = MLC.load_capacity(6.0, 14, 1, launch_per_core=1.25, alarm_per_core=2.0, load_per_run=2.0, ceiling=4)
    assert lc_low["status"] == "MEASURED" and lc_low["cap"] == 4, lc_low

    # Load 14.5 -> headroom 3.0 -> +1 slot on top of 1 live -> cap 2.
    lc_mid = MLC.load_capacity(14.5, 14, 1, launch_per_core=1.25, alarm_per_core=2.0, load_per_run=2.0, ceiling=4)
    assert lc_mid["status"] == "MEASURED" and lc_mid["cap"] == 2, lc_mid

    # Load at launch line 17.5 -> cap 0.
    lc_over = MLC.load_capacity(17.5, 14, 2, launch_per_core=1.25, alarm_per_core=2.0, load_per_run=2.0, ceiling=4)
    assert lc_over["status"] == "MEASURED" and lc_over["cap"] == 0, lc_over

    # Load over alarm line 30.0 -> cap 0.
    lc_alarm = MLC.load_capacity(30.0, 14, 2, launch_per_core=1.25, alarm_per_core=2.0, load_per_run=2.0, ceiling=4)
    assert lc_alarm["status"] == "MEASURED" and lc_alarm["cap"] == 0, lc_alarm

    # Unmeasured load -> COULD NOT LOOK, cap=None; compute_live_count never raises above fallback.
    lc_unm = MLC.load_capacity(None, 14, 1, launch_per_core=1.25, alarm_per_core=2.0, load_per_run=2.0, ceiling=4)
    assert lc_unm["status"] == "COULD NOT LOOK" and lc_unm["cap"] is None, lc_unm
    plan = _make_plan(steven_line=10.0)
    f = _make_frame(steven_left=90.0, steven_reset=RESET_15H, system_reset=RESET_15H, load=None)
    mat = _mat_reading({
        "A": {"decision": "live", "live": ["rm-detached-a"]},
        "B": {"decision": "slots_full", "owed": "build", "live": []},
        "C": {"decision": "slots_full", "owed": "build", "live": []},
    })
    res = MLC.compute_live_count(
        plan, f, mat_reading=mat, ceiling=4, fallback_max_live=2,
        launch_per_core=1.25, alarm_per_core=2.0, load_per_run=2.0, now=NOW,
    )
    assert res["max_live"] <= 2, res


def t_demand_counts_live_plus_waiting_claude_mod_work():
    """Promise: demand_counts_live_plus_waiting_claude_mod_work."""
    mat = _mat_reading({
        # 1 Claude live + 1 non-Claude Codex run on the same mod -> only 1 Claude live counts.
        "FlowWorks": {
            "decision": "live",
            "live": ["rm-detached-fw", "rm-codex-lane-fw-123"],
            "non_claude_live": ["rm-codex-lane-fw-123"],
        },
        # Waiting on slots_full -> counts as 1 waiting.
        "Pyrelands": {"decision": "slots_full", "owed": "build", "live": []},
        # Runnable owed build -> counts as 1 waiting.
        "Ignition": {"decision": "idle", "owed": "build", "klass": "owed", "live": []},
        # Paused mod -> does NOT count as waiting.
        "Graffiti": {"decision": "pipeline_paused", "owed": "build", "pipeline_paused": "paused", "live": []},
        # Non-Claude whole job queued -> does NOT count as Claude mod waiting.
        "DirectSun": {"decision": "whole_job_queued", "owed": "build", "live": []},
        # Non-Claude offline_build waiting decisions (would_launch, launched, settling) -> do NOT count as Claude waiting.
        "LeanScrub": {
            "stage": "offline_build", "build_provider": "gemini", "decision": "would_launch",
            "owed": "build", "live": [],
        },
        "Wrecked": {
            "stage": "offline_build", "build_provider": "codex", "decision": "settling",
            "owed": "build", "live": [],
        },
        "SandSled": {
            "stage": "offline_build", "build_provider": "gemini", "decision": "launched",
            "owed": "build", "live": ["rm-gemini-job-1"], "non_claude_live": ["rm-gemini-job-1"],
        },
        # Non-Claude blind_challenge and in_game stage routes -> do NOT count as Claude waiting.
        "BlindGem": {
            "stage": "blind_challenge", "blind_provider": "gemini", "decision": "would_launch",
            "owed": "certificate", "live": [],
        },
        "GameCodex": {
            "stage": "in_game", "in_game_provider": "codex", "decision": "would_launch",
            "owed": "build", "live": [],
        },
        # Mod outside mod_pipeline.mods_at_once (decision=waiting, klass=planned) -> does NOT count as waiting.
        "SaltFlats": {"stage": "offline_build", "decision": "waiting", "klass": "planned", "owed": "build", "live": []},
        # Non-Claude live unit with decision=live while build_provider=claude -> does NOT count as waiting.
        "LiveSteward": {
            "stage": "offline_build", "build_provider": "claude", "steward_provider": "gemini",
            "decision": "live", "klass": "wait", "owed": "ready to advance",
            "live": ["rm-gemini-job-2"], "non_claude_live": ["rm-gemini-job-2"],
        },
        # Claude-routed blind_challenge (owed=certificate/cycle/resume) and in_game (owed=run) under account_hold -> count as waiting.
        "BlindCertHold": {
            "stage": "blind_challenge", "blind_provider": "claude", "decision": "account_hold",
            "klass": "wait", "owed": "certificate", "live": [],
        },
        "BlindHold": {
            "stage": "blind_challenge", "blind_provider": "claude", "decision": "account_hold",
            "klass": "wait", "owed": "cycle", "live": [],
        },
        "BlindResumeHold": {
            "stage": "blind_challenge", "blind_provider": "claude", "decision": "account_hold",
            "klass": "wait", "owed": "resume", "live": [],
        },
        "InGameHold": {
            "stage": "in_game", "in_game_provider": "claude", "decision": "account_hold",
            "klass": "wait", "owed": "run", "live": [],
        },
        # Non-Claude blind_challenge/in_game under account_hold and planned/paused in_game -> do NOT count as waiting.
        "BlindGemHold": {
            "stage": "blind_challenge", "blind_provider": "gemini", "decision": "account_hold",
            "klass": "wait", "owed": "cycle", "live": [],
        },
        "InGameGemHold": {
            "stage": "in_game", "in_game_provider": "gemini", "decision": "account_hold",
            "klass": "wait", "owed": "run", "live": [],
        },
        "InGamePlanned": {
            "stage": "in_game", "in_game_provider": "claude", "decision": "waiting",
            "klass": "planned", "owed": "run", "live": [],
        },
        "InGamePaused": {
            "stage": "in_game", "in_game_provider": "claude", "decision": "stopped",
            "klass": "paused", "owed": "run", "live": [],
        },
        # Zero-token launches (deploy, autocard, cert rerun) and non-Claude whole-job launches (cap_tokens=0) ->
        # do NOT count as waiting for a Claude slot.
        "ZeroDeploy": {
            "stage": "in_game", "in_game_provider": "claude", "steward_provider": "gemini",
            "decision": "launched", "owed": "run", "live": [],
            "launch": {"kind": "game copy deploy", "model": "none (zero tokens)", "cap_tokens": 0},
        },
        "ZeroAutoCard": {
            "stage": "offline_build", "build_provider": "claude", "steward_provider": "claude",
            "decision": "launched", "owed": "ready to advance", "live": [],
            "launch": {"kind": "autocard", "model": "none (an act: one landing, no run)", "cap_tokens": 0},
        },
        "GemStewardLaunch": {
            "stage": "in_game", "in_game_provider": "claude", "steward_provider": "gemini",
            "decision": "would_launch", "owed": "fix", "live": [],
            "launch": {"kind": "steward (gemini whole job)", "model": "gemini", "cap_tokens": 0},
        },
        # Steward-routed owed work (hand step, ready to advance, fix) follows steward_provider, not stage provider.
        "BatchFixClaude": {
            "stage": "in_game", "in_game_provider": "gemini", "steward_provider": "claude",
            "decision": "account_hold", "klass": "wait", "owed": "fix", "live": [],
        },
        "BatchFixGem": {
            "stage": "in_game", "in_game_provider": "claude", "steward_provider": "gemini",
            "decision": "account_hold", "klass": "wait", "owed": "fix", "live": [],
        },
        "StewardGemOnClaudeBuild": {
            "stage": "offline_build", "build_provider": "claude", "steward_provider": "gemini",
            "decision": "account_hold", "klass": "wait", "owed": "hand step", "live": [],
        },
        "StewardClaudeOnGemBuild": {
            "stage": "offline_build", "build_provider": "gemini", "steward_provider": "claude",
            "decision": "account_hold", "klass": "wait", "owed": "hand step", "live": [],
        },
        "StewardReadyClaude": {
            "stage": "offline_build", "build_provider": "gemini", "steward_provider": "claude",
            "decision": "account_hold", "klass": "wait", "owed": "ready to advance", "live": [],
        },
        "StewardClaudePlanned": {
            "stage": "offline_build", "build_provider": "gemini", "steward_provider": "claude",
            "decision": "waiting", "klass": "planned", "owed": "fix", "live": [],
        },
    })
    dem = MLC.demand_summary(mat, None, now=NOW)
    assert dem["status"] == "MEASURED", dem
    assert dem["maturation_live"] == 1, dem
    assert dem["maturation_waiting"] == 9, dem
    assert dem["demand_slots"] == 10, dem
    assert MLC._mod_wants_claude_slot(mat["mods"]["LiveSteward"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["BlindCertHold"]) is True
    assert MLC._mod_wants_claude_slot(mat["mods"]["BlindHold"]) is True
    assert MLC._mod_wants_claude_slot(mat["mods"]["BlindResumeHold"]) is True
    assert MLC._mod_wants_claude_slot(mat["mods"]["InGameHold"]) is True
    assert MLC._mod_wants_claude_slot(mat["mods"]["BlindGemHold"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["InGameGemHold"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["InGamePlanned"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["InGamePaused"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["ZeroDeploy"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["ZeroAutoCard"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["GemStewardLaunch"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["BatchFixClaude"]) is True
    assert MLC._mod_wants_claude_slot(mat["mods"]["BatchFixGem"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["StewardGemOnClaudeBuild"]) is False
    assert MLC._mod_wants_claude_slot(mat["mods"]["StewardClaudeOnGemBuild"]) is True
    assert MLC._mod_wants_claude_slot(mat["mods"]["StewardReadyClaude"]) is True
    assert MLC._mod_wants_claude_slot(mat["mods"]["StewardClaudePlanned"]) is False

    # Claude offline_build with would_launch (with or without positive launch cap_tokens) stays counted as waiting.
    claude_build = {
        "stage": "offline_build", "build_provider": "claude", "decision": "would_launch",
        "owed": "build", "live": [], "launch": {"kind": "builder", "model": "opus", "cap_tokens": 2000000},
    }
    assert MLC._mod_wants_claude_slot(claude_build) is True, claude_build
    # Claude steward launched on a Gemini blind_challenge mod (positive launch cap_tokens) counts as a Claude slot.
    claude_steward_on_gem_blind = {
        "stage": "blind_challenge", "blind_provider": "gemini", "steward_provider": "claude",
        "decision": "launched", "owed": "exit met", "live": [],
        "launch": {"kind": "steward", "model": "opus", "cap_tokens": 2000000},
    }
    assert MLC._mod_wants_claude_slot(claude_steward_on_gem_blind) is True, claude_steward_on_gem_blind

    # Zero active/waiting mods still yields demand_slots=1 (minimum ready floor).
    dem_idle = MLC.demand_summary(_mat_reading({"Graffiti": {"decision": "pipeline_paused", "live": []}}), None, now=NOW)
    assert dem_idle["status"] == "MEASURED" and dem_idle["demand_slots"] == 1, dem_idle

    # Missing, non-numeric timestamp, stale, or future-skewed reading.json -> COULD NOT LOOK,
    # and compute_live_count never raises above fallback.
    for bad_reading in (
        None,
        {"schema": 1, "at": "not-a-number", "enabled": True, "mods": {}},
        _mat_reading({}, at=NOW - MLC.READING_STALE_S - 60),
        _mat_reading({}, at=NOW + MLC.FUTURE_SKEW_S + 60),
    ):
        dem_bad = MLC.demand_summary(bad_reading, None, now=NOW)
        assert dem_bad["status"] == "COULD NOT LOOK" and dem_bad["demand_slots"] is None, (bad_reading, dem_bad)
    plan = _make_plan(steven_line=10.0)
    f = _make_frame(steven_left=90.0, steven_reset=RESET_15H, system_reset=RESET_15H, load=4.0)
    res = MLC.compute_live_count(
        plan, f, mat_reading=_mat_reading({}, at=NOW - 3600), ceiling=4, fallback_max_live=2,
        launch_per_core=1.25, alarm_per_core=2.0, load_per_run=2.0, now=NOW,
    )
    assert res["max_live"] <= 2, res


def t_auto_max_live_never_mutates_plan_or_triggers_hand_act():
    """Promise: auto_max_live_never_mutates_plan_or_triggers_hand_act."""
    import maturation_hands as MH
    from selftest_accept_mod_live_count import MODS, NOW as DISPATCH_NOW, sandbox

    with sandbox(static_max_live=2, auto_enabled=True, auto_ceiling=4) as sb:
        plan = sb["plan"]
        with patch.object(MH, "observe", wraps=MH.observe) as observe:
            for now, left, expected in ((DISPATCH_NOW, 70.0, 2), (DISPATCH_NOW + 60, 92.0, 4)):
                frame = sb["make_frame"](steven_left=left, now=now)
                mat = _mat_reading({
                    mod: {"decision": "slots_full", "owed": "build", "live": []}
                    for mod in MODS
                }, at=now)
                rec = MLC.timed_pass(plan=plan, frame=frame, mat_reading=mat, out_dir=sb["pdir"], now=now)
                assert rec["max_live"] == expected, rec
                tick = sb["run_tick"](now=now)
                assert tick["effective_max_live"] == expected, tick
                assert "hand_acts_error" not in tick, tick["hand_acts_error"]
                assert CS.setting("mod_pipeline.max_live") == 2
                loaded_after, _ = AP.load_plan()
                assert loaded_after["rev"] == plan["rev"], loaded_after

        settings_acts = [a for a in MH.read_acts() if a.get("kind") == "settings_edit"]
        assert settings_acts == [], settings_acts
        shipped_caps = [call.args[1]["max_live"] for call in observe.call_args_list]
        assert shipped_caps == [2, 2], shipped_caps


def t_switch_off_or_stale_reading_falls_back_to_static():
    """Promise: switch_off_or_stale_reading_falls_back_to_static."""
    fresh = {"schema": 1, "epoch": NOW - 60, "status": "MEASURED", "max_live": 4, "ceiling": 4, "why": "ok"}

    # Auto on + fresh reading -> uses auto value (4).
    r_on = MLC.effective_max_live(2, auto_enabled=True, reading=fresh, now=NOW)
    assert r_on["max_live"] == 4 and r_on["source"] == "auto", r_on

    # Auto off -> falls back to static (2).
    r_off = MLC.effective_max_live(2, auto_enabled=False, reading=fresh, now=NOW)
    assert r_off["max_live"] == 2 and r_off["source"] == "static", r_off

    # Missing reading -> falls back to static (2).
    r_miss = MLC.effective_max_live(2, auto_enabled=True, reading=None, now=NOW)
    assert r_miss["max_live"] == 2 and r_miss["source"] == "fallback_missing", r_miss

    # Malformed mod_live_count.json on disk -> read_live_count returns None -> falls back to static (2).
    with tempfile.TemporaryDirectory(prefix="rm-unit-malformed-lc-") as tmp:
        p = Path(tmp) / MLC.LIVE_COUNT_FILE
        for bad_text in ("{not json", "[]", json.dumps({"schema": 99, "epoch": NOW - 60, "max_live": 4})):
            p.write_text(bad_text, encoding="utf-8")
            got = MLC.read_live_count(Path(tmp))
            assert got is None, (bad_text, got)
            r_bad_file = MLC.effective_max_live(2, auto_enabled=True, reading=got, now=NOW)
            assert r_bad_file["max_live"] == 2 and r_bad_file["source"] == "fallback_missing", (bad_text, r_bad_file)

    # Malformed reading dicts (missing/non-numeric epoch, non-int/bool/negative max_live) -> fall back to static (2).
    for bad_ep in (
        {"schema": 1, "status": "MEASURED", "max_live": 4},
        dict(fresh, epoch="not-a-number"),
        dict(fresh, epoch=True),
    ):
        r_bad_ep = MLC.effective_max_live(2, auto_enabled=True, reading=bad_ep, now=NOW)
        assert r_bad_ep["max_live"] == 2 and r_bad_ep["source"] == "fallback_missing", (bad_ep, r_bad_ep)
    for bad_val in (dict(fresh, max_live="four"), dict(fresh, max_live=True), dict(fresh, max_live=-1)):
        r_bad_val = MLC.effective_max_live(2, auto_enabled=True, reading=bad_val, now=NOW)
        assert r_bad_val["max_live"] == 2 and r_bad_val["source"] == "fallback_unmeasured", (bad_val, r_bad_val)

    # Stale reading (> 20 min) -> falls back to static (2).
    stale = dict(fresh, epoch=NOW - MLC.LIVE_COUNT_FRESH_S - 10)
    r_stale = MLC.effective_max_live(2, auto_enabled=True, reading=stale, now=NOW)
    assert r_stale["max_live"] == 2 and r_stale["source"] == "fallback_stale", r_stale

    # Future-skewed reading (> 5 min ahead) -> falls back to static (2).
    future = dict(fresh, epoch=NOW + MLC.FUTURE_SKEW_S + 10)
    r_fut = MLC.effective_max_live(2, auto_enabled=True, reading=future, now=NOW)
    assert r_fut["max_live"] == 2 and r_fut["source"] == "fallback_stale", r_fut

    # Unmeasured reading (max_live=None) -> falls back to static (2).
    unm = dict(fresh, status="COULD NOT LOOK", max_live=None, why="meter unread")
    r_unm = MLC.effective_max_live(2, auto_enabled=True, reading=unm, now=NOW)
    assert r_unm["max_live"] == 2 and r_unm["source"] == "fallback_unmeasured", r_unm

    # Explicit static 0 always wins even when auto is on and fresh reading says 4.
    r_zero = MLC.effective_max_live(0, auto_enabled=True, reading=fresh, now=NOW)
    assert r_zero["max_live"] == 0 and r_zero["source"] == "static_zero", r_zero


def t_status_and_live_count_read_no_slow_source():
    """Promise: status_and_live_count_read_no_slow_source."""
    with tempfile.TemporaryDirectory(prefix="rm-unit-cli-") as tmp:
        base = Path(tmp)
        db = base / "control.db"
        pdir = base / "account_plan"
        sdir = base / "switch_plan"
        fpath = base / "frame.json"
        pdir.mkdir()
        sdir.mkdir()
        C.init(str(db), seed_settings=True, seed_owner_holds=False)
        plan = _make_plan(steven_line=52.0)
        frame = _make_frame(steven_left=70.0, steven_reset=RESET_15H, system_reset=RESET_15H, load=6.0)
        fpath.write_text(json.dumps(frame), encoding="utf-8")
        env = {
            "RM_CONTROL_DB": str(db),
            "RM_ACCOUNT_PLAN_DIR": str(pdir),
            "RM_SWITCH_PLAN_DIR": str(sdir),
            "RM_ACCOUNT_PLAN_NOW": str(NOW),
            "RM_ACCOUNT_PLAN_FRAME": str(fpath),
        }
        with patch.dict(os.environ, env):
            AP.commit(lambda _old: plan, {"by": "selftest", "why": "cli fixture", "create": True})
            loaded, _ = AP.load_plan()
            rev_before = loaded["rev"]
            mat = _mat_reading({
                "ModA": {"decision": "live", "live": ["rm-detached-a"]},
                "ModB": {"decision": "slots_full", "owed": "build", "live": []},
            })
            MLC.timed_pass(
                plan=loaded, frame=frame, mat_reading=mat, out_dir=pdir, now=NOW,
                ceiling=4, fallback_max_live=2, launch_per_core=1.25, alarm_per_core=2.0, load_per_run=2.0,
            )

            # Fail if any slow gather or subprocess is invoked during status or live-count.
            import subprocess
            real_gather = AP.gather

            def checked_gather(now_arg=None, slow=False):
                assert not slow, "status/live-count must never request slow=True"
                return real_gather(now_arg, slow=slow)

            with patch.object(AP, "gather", side_effect=checked_gather), \
                    patch.object(subprocess, "run", side_effect=AssertionError("subprocess must not run")):
                buf_s = io.StringIO()
                with contextlib.redirect_stdout(buf_s):
                    rc_s = AP.main(["status"])
                assert rc_s == 0, buf_s.getvalue()
                out_s = buf_s.getvalue()
                prefix = "MOD LIVE COUNT:"
                lc_lines = [line for line in out_s.splitlines() if line.startswith(prefix)]
                assert len(lc_lines) == 1, out_s
                assert lc_lines[0][len(prefix):].split(maxsplit=1)[:1] == ["2"], out_s

                buf_lc = io.StringIO()
                with contextlib.redirect_stdout(buf_lc):
                    rc_lc = AP.main(["live-count", "--json"])
                assert rc_lc == 0, buf_lc.getvalue()
                payload = json.loads(buf_lc.getvalue())
                assert payload["max_live"] == 2 and payload["status"] == "MEASURED", payload

            loaded_after, _ = AP.load_plan()
            assert loaded_after["rev"] == rev_before


def t_genuine_hand_edit_of_max_live_still_records_hand_act():
    """STAYS GREEN: a real hand edit to control.db mod_pipeline.max_live is still caught by maturation_hands.py."""
    import maturation_hands as MH

    with tempfile.TemporaryDirectory(prefix="rm-unit-green-hand-") as tmp:
        base = Path(tmp)
        mdir = base / "mat_dispatch"
        mdir.mkdir()
        with patch.dict(os.environ, {"RM_MATURATION_DISPATCH_DIR": str(mdir)}):
            st = {}
            MH.observe(str(base), {"max_live": 2, "enabled": True, "advancing": ["ModA"]}, st, {}, NOW, {})
            MH.observe(str(base), {"max_live": 4, "enabled": True, "advancing": ["ModA"]}, st, {}, NOW + 60, {})
            edits = [a for a in MH.read_acts() if a.get("kind") == "settings_edit" and "max_live" in a.get("what", "")]
            assert len(edits) == 1 and "2 -> 4" in edits[0]["what"], edits


def _run_load_per_cpu(*names):
    """Run the named tests of selftest_load_per_cpu.py (imported late: that file imports this one)."""
    import selftest_load_per_cpu as L
    for n in names:
        getattr(L, n)()


def t_load_room_counts_each_machine_separately():
    _run_load_per_cpu("t_an_over_line_machine_does_not_block_a_machine_with_room", "t_room_of_two_machines_adds",
                      "t_every_machine_over_its_line_is_a_hard_stop", "t_an_unreadable_machine_gives_no_room_and_is_named",
                      "t_compute_live_count_sums_machine_rooms_and_stored_fields_stay",
                      "t_timed_pass_reads_remote_load_before_computing_the_cap")


def t_load_lines_state_load_per_cpu_first():
    _run_load_per_cpu("t_per_cpu_text_states_load_per_cpu_first",
                      "t_why_lines_state_load_per_cpu_first_then_the_raw_load_in_brackets",
                      "t_other_line_texts_state_load_per_cpu_first")


def main():
    tests = [
        t_supply_cap_follows_account_runway_and_gate,
        t_supply_counts_the_whole_claude_pool,
        t_supply_counts_points_expiring_in_fifteen_seconds,
        t_codex_gemini_agy_are_not_in_the_count,
        t_load_cap_bounds_slots_by_machine_headroom,
        t_load_room_counts_each_machine_separately,
        t_load_lines_state_load_per_cpu_first,
        t_demand_counts_live_plus_waiting_claude_mod_work,
        t_auto_max_live_never_mutates_plan_or_triggers_hand_act,
        t_switch_off_or_stale_reading_falls_back_to_static,
        t_status_and_live_count_read_no_slow_source,
        t_genuine_hand_edit_of_max_live_still_records_hand_act,
    ]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"ALL {len(tests)} UNIT TESTS PASSED")


if __name__ == "__main__":
    main()
