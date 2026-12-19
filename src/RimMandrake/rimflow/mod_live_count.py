#!/usr/bin/env python3
"""The account manager's live-run count (max_live) for the Maturation Pipeline.

Item: RIMMANDRAKE_SET_LIVE_RUN_COUNT_FROM_SUPPLY_AND_DEMAND.
Page: design/specs/2026-12-07-one-decider/mod_live_count_boundary.md.
Design: design/specs/2026-12-07-one-decider/design.md sections 6.5 and 9.

Computes the Maturation Pipeline's concurrent Claude run count from three live inputs:
  1. Account supply (live Claude account runway, leave line, warning zone, Burn Mode,
     5-hour short-window closure, and time to the next Claude refill).
  2. Machine load (headroom under ticket_lane.machine_load_per_core * cores divided by
     ticket_lane.load_per_run, plus currently live Claude mod runs already in load).
  3. Waiting work (live Claude runs on advancing mods plus waiting Claude mod slots in
     maturation_dispatch reading.json, with demand_line.json visibility).

Advisory to the account plan: never mutates control.db, never changes the account plan
revision, and never triggers maturation_hands.py settings_edit hand acts. The account
plan timed pass writes mod_live_count.json atomically beside burn_mode.json and
demand_line.json; maturation_dispatch.tick reads it when mod_pipeline.auto_max_live is
enabled, falling back to static mod_pipeline.max_live whenever the switch is off or the
reading is absent, stale, or unmeasured.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(UTILS) not in sys.path:
    sys.path.insert(0, str(UTILS))

import account_plan as AP  # noqa: E402

CNL = "COULD NOT LOOK"
LIVE_COUNT_FILE = "mod_live_count.json"

# Limits (each documented with danger and evidence in mod_live_count_boundary.md §LIMITS):
# Measured 2026-12-06/07 (control.db act rev 751): ~0.5 weekly pct points/h per live Claude mod run.
# budget: danger=over-estimating slot supply burns into the leave line too fast; ends no work: only sizes concurrent slot cap
DEFAULT_RUN_BURN_PCT_H = 0.5
# Matches account_plan.numbers.entry_margin_pct (2%): avoids opening 3-4 runs on 1-2% runway.
# budget: danger=opening many parallel runs on thin runway wastes prompt cache; ends no work: bounds concurrency on small usable points
MIN_PTS_PER_SLOT = 2.0
# Matches account_plan.NOTICE_FRESH_S and demand_line.DEMAND_FRESH_S (four missed 5-min passes).
# budget: danger=a stopped account-plan timer leaves an obsolete live-run count binding; ends no work: falls back to static mod_pipeline.max_live
LIVE_COUNT_FRESH_S = 20 * 60
# Matches account_plan forward clock skew guard.
# budget: danger=a corrupt future-stamped file treated as forever fresh; ends no work: falls back to static mod_pipeline.max_live
FUTURE_SKEW_S = 5 * 60
# Matches quiet_scan.reading_max_age_s (ten missed 1-min maturation_dispatch ticks).
# budget: danger=stale maturation demand raises slots on obsolete state; ends no work: prevents raising above static fallback
READING_STALE_S = 10 * 60

# Share of an estimated account's points above its line that the pool counts (a reading that is an estimate is a
# ceiling: usage only rises inside a week). Page §LIMITS has the evidence. The count is read again every pass.
# budget: danger=the plan burns into a leave line on a wrong estimate; ends no work: only sizes concurrent slot cap
ESTIMATE_COUNT_PCT = 50.0

# An estimate this young counts in full. account_usage.py warms a dormant account's token at most once an hour
# (WARM_EVERY) and polls every 15 minutes, so each dormant account reads ESTIMATE for up to 45 minutes of an hour
# with nothing wrong. Counted at half, that took one run slot each time: on 2026-12-11 the cap fell 3 -> 2 at 11:00 PM
# (steven) and again at 11:40 PM (lukas) while three mods read slots_full and a game stood free.
# In 75 minutes another machine can spend only a few points of an account's week, and each pass reads the count again.
# budget: danger=points that another machine spent since the reading are counted; ends no work: only sizes concurrent slot cap
ESTIMATE_FRESH_MIN = 75.0
# An estimate older than this counts nothing (longer than one 8-hour vault-token life plus a missed warm).
# budget: danger=a figure unread for days counted as supply; ends no work: only leaves an account out of the pool
ESTIMATE_MAX_AGE_H = 12.0

DEFAULT_CEILING = 4
DEFAULT_FALLBACK_MAX_LIVE = 2
DEFAULT_LAUNCH_PER_CORE = 1.25
DEFAULT_ALARM_PER_CORE = 2.0
DEFAULT_LOAD_PER_RUN = 2.0

NON_CLAUDE_UNIT_PREFIXES = ("rm-codex-lane-", "rm-codex-job-", "rm-gemini-job-", "whole-job:")
OWED_KINDS = ("build", "certificate", "hand step", "ready to advance", "cycle", "resume", "run", "fix")
STEWARD_OWED_KINDS = ("hand step", "ready to advance", "fix")
NON_WAITING_KLASSES = ("paused", "owner", "planned", "held", "rested")
NON_WAITING_DECISIONS = (
    "live", "pipeline_paused", "owner_hold", "control_off", "whole_job_queued",
    "disabled", "paused", "held", "passed", "rested",
)
WAITING_DECISIONS = ("slots_full", "launched", "would_launch", "settling")


def _is_num(val) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _fmt_num(val) -> str:
    if not _is_num(val):
        return CNL
    return "%g" % round(float(val), 2)


def _read_store_setting(name: str, default):
    """Read a control-store setting safely; fall back to `default` when absent or unreadable."""
    try:
        import control_settings as CS
        return CS.setting(name)
    except Exception:  # noqa: BLE001 - absent/unreadable store falls back cleanly
        return default


def _read_auto_enabled_opt():
    """Return probe_result.Answer for mod_pipeline.auto_max_live."""
    import probe_result as PR
    try:
        import control_settings as CS
        return PR.value(bool(CS.setting("mod_pipeline.auto_max_live")))
    except Exception as exc:  # noqa: BLE001
        if type(exc).__name__ == "SettingMissing":
            return PR.empty()
        return PR.could_not_look("%s: %s" % (type(exc).__name__, exc))


def _read_maturation_reading():
    """Read maturation_dispatch reading.json without touching live host state under selftest.
    Returns probe_result.Answer (value(dict) | empty() | could_not_look(cause))."""
    import probe_result as PR
    env_dir = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    if env_dir:
        raw = AP.read_json(Path(env_dir) / "reading.json")
        return PR.value(raw) if isinstance(raw, dict) else PR.empty()
    if os.environ.get("RM_UNDER_SELFTEST"):
        return PR.empty()
    try:
        import maturation_dispatch as MD
        raw = AP.read_json(Path(MD.sdir()) / "reading.json")
        return PR.value(raw) if isinstance(raw, dict) else PR.empty()
    except Exception as exc:  # noqa: BLE001
        return PR.could_not_look("%s: %s" % (type(exc).__name__, exc))


def _read_demand_reading(out_dir: Path | None = None):
    """Read persisted demand_line.json as a probe_result.Answer."""
    import probe_result as PR
    try:
        import demand_line as DL
        raw = DL.read_demand(out_dir)
        return PR.value(raw) if isinstance(raw, dict) else PR.empty()
    except Exception as exc:  # noqa: BLE001
        return PR.could_not_look("%s: %s" % (type(exc).__name__, exc))


def _next_claude_refill_h(plan: dict, rd: dict, env, now: float) -> float | None:
    """Hours until the earliest future weekly reset of a Claude account with a usable step after reset."""
    candidates = []
    for acct, cfg in ((plan or {}).get("accounts") or {}).items():
        if (cfg or {}).get("kind") != "claude":
            continue
        r = rd.get(acct)
        if not isinstance(r, dict):
            continue
        reset = r.get("reset")
        if not _is_num(reset) or reset <= now:
            continue
        after_env = AP.Env(
            float(reset) + 1.0,
            lambda a, _acct=acct: 100.0 if a == _acct else (rd.get(a) or {}).get("left"),
            lambda a: (rd.get(a) or {}).get("reset"),
            entry=env.entry_left,
        )
        if AP.rule_of(plan, acct, after_env) is not None or AP.standing_line(plan, acct, after_env) is not None:
            candidates.append((float(reset) - now) / 3600.0)
    return min(candidates) if candidates else None


def pool_points(plan: dict, frame: dict, live: str | None, live_line: float | None) -> dict:
    """The Claude pool: every Claude account that the plan uses before its reset, at the points above the leave line
    that the plan's own rule gives at the moment before that reset (the reset event of account_plan.week_ahead).

    A measured account counts its measured level. An estimate (or a stale figure) is a ceiling: 100% of its points when
    age_min <= ESTIMATE_FRESH_MIN, ESTIMATE_COUNT_PCT when older and <= ESTIMATE_MAX_AGE_H, and nothing when older than
    ESTIMATE_MAX_AGE_H or missing age_min. An account with no step, no reset time or no reading is left
    out and named with its reason. -> {parts: [{account, pts, level, line, by_h, basis}], left_out: [{account, why}],
    total, rate_pct_h, deadline_h, deadline_account}. rate None when no account has points due in the future."""
    now = float(frame["now"])
    rd = AP.readings_of(frame)
    env = AP.frame_env(frame)
    parts, left_out = [], []
    for a in AP.claude_accounts(plan):
        r = rd.get(a)
        if not isinstance(r, dict):
            left_out.append({"account": a, "why": "no reading"})
            continue
        reset = r.get("reset")
        if not _is_num(reset) or reset <= now:
            left_out.append({"account": a, "why": "no reset time"})
            continue
        before = AP.Env(float(reset) - 1.0, env.left, env.reset, burn=frame.get("burn_h"), entry=env.entry_left)
        rl = AP.rule_of(plan, a, before)
        line = rl["line"] if rl else AP.standing_line(plan, a, before)
        if line is None and a == live:
            line = live_line
        if line is None:
            left_out.append({"account": a, "why": "no step of the account plan uses it before its reset"})
            continue
        if r.get("ok") and _is_num(r.get("left")):
            level, basis, share = float(r["left"]), "measured", 1.0
        elif _is_num(r.get("last_left")) and not r.get("reset_passed"):
            age = r.get("age_min")
            if not _is_num(age) or age > ESTIMATE_MAX_AGE_H * 60.0:
                left_out.append({"account": a, "why": "its estimate (%s%% left) is %s old, over %s h" % (
                    _fmt_num(r["last_left"]), "of unknown age" if not _is_num(age) else "%s h" % _fmt_num(age / 60.0),
                    _fmt_num(ESTIMATE_MAX_AGE_H))})
                continue
            level, basis = float(r["last_left"]), "estimate"
            share = 1.0 if age <= ESTIMATE_FRESH_MIN else ESTIMATE_COUNT_PCT / 100.0
        else:
            left_out.append({"account": a, "why": "unmeasured (%s)" % (r.get("state") or "UNMEASURED")})
            continue
        above = max(0.0, level - float(line))
        parts.append({"account": a, "pts": round(above * share, 1), "level": round(level, 1), "line": float(line),
                      "above_line": round(above, 1), "share_pct": round(share * 100.0, 1), "basis": basis,
                      "by_h": (float(reset) - now) / 3600.0})
    parts.sort(key=lambda x: x["by_h"])
    cum, rate, dl, dl_acct = 0.0, None, None, None
    for x in parts:
        cum += x["pts"]
        if x["by_h"] > 0 and (rate is None or cum / x["by_h"] > rate):
            rate, dl, dl_acct = cum / x["by_h"], x["by_h"], x["account"]
        x["by_h"] = round(x["by_h"], 2)
    return {"parts": parts, "left_out": left_out, "total": round(cum, 1),
            "rate_pct_h": None if rate is None else round(rate, 3),
            "deadline_h": None if dl is None else round(dl, 2), "deadline_account": dl_acct}


def _pool_text(pool: dict) -> str:
    out = []
    for x in pool["parts"]:
        if x["basis"] == "measured":
            out.append("%s %s (measured %s%%, line %s%% at its reset)" % (
                x["account"], _fmt_num(x["pts"]), _fmt_num(x["level"]), _fmt_num(x["line"])))
        else:
            out.append("%s %s (estimate: a ceiling of %s%% left, line %s%%, %s%% counted)" % (
                x["account"], _fmt_num(x["pts"]), _fmt_num(x["level"]), _fmt_num(x["line"]), _fmt_num(x["share_pct"])))
    text = "pool %s points: %s" % (_fmt_num(pool["total"]), "; ".join(out) or "none")
    if pool["left_out"]:
        text += "; not counted: " + "; ".join("%s (%s)" % (x["account"], x["why"]) for x in pool["left_out"])
    return text


def supply_capacity(plan: dict, frame: dict, decision: dict | None, bm: dict | None, *, now: float, ceiling: int) -> dict:
    """Compute concurrent Claude mod slots allowed by account supply.

    Pure function. Hard gates (soft/stop/stopped/switch, 5h short window closed, usable <= 0)
    return cap=0. Warning zone returns cap=1. Unmeasured live meter returns status COULD NOT LOOK
    with cap=None (never 0, never guessed high).
    """
    ceil_n = max(1, int(ceiling))
    d = decision if isinstance(decision, dict) else AP.decide(plan, frame)
    bm_doc = bm if isinstance(bm, dict) else AP.burn_mode(plan, frame)
    live = frame.get("live")
    rd = AP.readings_of(frame) if frame else {}
    env = AP.frame_env(frame) if frame else AP.Env(now, lambda _a: None, lambda _a: None)
    lr = rd.get(live) if live else None
    live_row = ((frame or {}).get("rows") or {}).get(live) if live else None
    do_act = str(d.get("do") or "normal")

    base = {
        "status": "MEASURED",
        "cap": None,
        "account": live,
        "do": do_act,
        "usable_pts": None,
        "pool_usable_pts": None,
        "horizon_h": None,
        "avail_rate_pct_h": None,
        "burn_mode": "off",
        "warning": bool(d.get("warning")),
        "why": "",
    }

    # 1. Hard account gates (account_plan.REFUSES: soft, stop, stopped, switch, hold) bind immediately.
    if do_act in AP.REFUSES:
        base["cap"] = 0
        base["why"] = "account decision is %s (%s)" % (do_act, d.get("why") or "account gate closed")
        return base

    closed_short = AP.closed_short_window(live_row, now)
    if closed_short is not None:
        base["cap"] = 0
        base["why"] = AP.short_window_reason(live or "claude", closed_short)
        return base

    # 2. Live account / meter must be MEASURED and fresh.
    if not live or not isinstance(lr, dict) or not lr.get("ok") or not _is_num(lr.get("left")):
        base["status"] = CNL
        base["cap"] = None
        base["why"] = (
            "live account %s meter is %s" % (live or "unknown", (lr or {}).get("state") or "UNMEASURED")
        )
        return base

    rl = AP.rule_of(plan, live, env)
    if rl is None:
        base["cap"] = 0
        base["why"] = "no active account-plan step uses %s now" % live
        return base

    line = float(rl["line"])
    usable = max(0.0, float(lr["left"]) - line)
    base["usable_pts"] = round(usable, 1)
    if usable <= 0.0:
        base["cap"] = 0
        base["why"] = "%s is at or below its %s%% leave line (%s%% left)" % (live, _fmt_num(line), _fmt_num(lr["left"]))
        return base

    # 3. Warning zone conserves runway at 1 concurrent slot.
    if d.get("warning"):
        base["cap"] = 1
        base["why"] = "%s is inside its warning zone (%s%% left, line %s%%): cap 1" % (
            live, _fmt_num(lr["left"]), _fmt_num(line),
        )
        return base

    # 4. The whole Claude pool: every account that the plan uses before its reset (pool_points), not only the
    #    accounts that can take over now.
    pool = pool_points(plan, frame, live, line)
    base["pool"] = pool["parts"]
    base["pool_left_out"] = pool["left_out"]
    pool_usable = max(usable, pool["total"])
    base["pool_usable_pts"] = round(pool_usable, 1)

    live_bm = ((bm_doc or {}).get("accounts") or {}).get(live) or {}
    bm_state = str(live_bm.get("state") or "off")
    base["burn_mode"] = bm_state

    horizon_h = pool["deadline_h"]
    if horizon_h is None:
        horizon_h = _next_claude_refill_h(plan, rd, env, now)
    if horizon_h is not None:
        base["horizon_h"] = round(horizon_h, 2)

    avail_rate = pool["rate_pct_h"]
    if avail_rate is None and horizon_h is not None and horizon_h > 0:
        avail_rate = pool_usable / horizon_h
    if bm_state == "on" and _is_num(live_bm.get("target_burn_pct_h")):
        target_burn = float(live_bm["target_burn_pct_h"])
        avail_rate = max(avail_rate or 0.0, target_burn)

    if avail_rate is None:
        pp = AP.pool_pace(plan, frame)
        if isinstance(pp, dict) and _is_num(pp.get("rate_pct_h")):
            avail_rate = float(pp["rate_pct_h"])

    if avail_rate is None:
        base["cap"] = 1
        base["why"] = "%s has %s%% usable above %s%% line with unmeasured reset horizon: cap 1" % (
            live, _fmt_num(usable), _fmt_num(line),
        )
        return base

    base["avail_rate_pct_h"] = round(avail_rate, 3)
    rate_slots = int(math.floor(avail_rate / DEFAULT_RUN_BURN_PCT_H))
    usable_slots = int(math.floor(pool_usable / MIN_PTS_PER_SLOT))
    cap = max(1, min(ceil_n, rate_slots, max(1, usable_slots)))
    base["cap"] = cap
    bm_tag = "; Burn Mode on" if bm_state == "on" else ""
    base["why"] = (
        "%s has %s%% usable; %s; %s%%/h by the reset of %s in %sh -> %d slot(s) at %s%%/h/run%s"
        % (
            live,
            _fmt_num(usable),
            _pool_text(pool),
            _fmt_num(avail_rate),
            pool["deadline_account"] or "the next account",
            _fmt_num(horizon_h) if horizon_h is not None else CNL,
            cap,
            _fmt_num(DEFAULT_RUN_BURN_PCT_H),
            bm_tag,
        )
    )
    return base


def _ml():
    import machine_line
    return machine_line


def load_capacity(
    load,
    ncpu,
    live_mod_runs: int,
    *,
    launch_per_core: float,
    alarm_per_core: float,
    load_per_run: float,
    ceiling: int,
) -> dict:
    """Compute concurrent Claude mod slots allowed by ONE machine's load headroom.

    Pure function. At or above launch_line (or alarm_line) returns cap=0 (no new runs; never
    kills live runs) and over_line=True. Below launch_line returns min(ceiling, live_mod_runs + floor(headroom / load_per_run)).
    Unreadable load/cores/line returns status COULD NOT LOOK with cap=None. Every why line states load per CPU first
    (machine_line.per_cpu_text); load_per_cpu is stored beside load and ncpu.
    """
    ML = _ml()
    ceil_n = max(1, int(ceiling))
    live_n = max(0, int(live_mod_runs))
    if not _is_num(load) or load < 0 or not isinstance(ncpu, int) or isinstance(ncpu, bool) or ncpu <= 0:
        return {
            "status": CNL,
            "cap": None,
            "load": load if _is_num(load) else None,
            "ncpu": ncpu if isinstance(ncpu, int) and not isinstance(ncpu, bool) else None,
            "load_per_cpu": None,
            "launch_line": None,
            "alarm_line": None,
            "headroom": None,
            "add_slots": None,
            "over_line": None,
            "why": "machine load or core count is unreadable",
        }
    per_cpu = ML.per_cpu(load, ncpu)
    if not _is_num(launch_per_core) or launch_per_core <= 0 or not _is_num(load_per_run) or load_per_run <= 0:
        return {
            "status": CNL,
            "cap": None,
            "load": round(float(load), 2),
            "ncpu": ncpu,
            "load_per_cpu": per_cpu,
            "launch_line": None,
            "alarm_line": None,
            "headroom": None,
            "add_slots": None,
            "over_line": None,
            "why": "machine load line settings are unreadable",
        }

    launch_line = float(launch_per_core) * ncpu
    alarm_line = float(alarm_per_core) * ncpu if (_is_num(alarm_per_core) and alarm_per_core > 0) else launch_line
    load_val = float(load)
    seen = ML.per_cpu_text(load_val, ncpu)

    def line_text(line, per):
        return "%s (%s per CPU)" % (_fmt_num(line), _fmt_num(per))

    if load_val >= alarm_line:
        return {
            "status": "MEASURED",
            "cap": 0,
            "load": round(load_val, 2),
            "ncpu": ncpu,
            "load_per_cpu": per_cpu,
            "launch_line": round(launch_line, 2),
            "alarm_line": round(alarm_line, 2),
            "headroom": 0.0,
            "add_slots": 0,
            "over_line": True,
            "why": "machine load %s is at or over alarm line %s: cap 0" % (
                seen, line_text(alarm_line, alarm_line / ncpu),
            ),
        }

    if load_val >= launch_line:
        return {
            "status": "MEASURED",
            "cap": 0,
            "load": round(load_val, 2),
            "ncpu": ncpu,
            "load_per_cpu": per_cpu,
            "launch_line": round(launch_line, 2),
            "alarm_line": round(alarm_line, 2),
            "headroom": 0.0,
            "add_slots": 0,
            "over_line": True,
            "why": "machine load %s is at or over launch line %s: cap 0" % (
                seen, line_text(launch_line, float(launch_per_core)),
            ),
        }

    headroom = launch_line - load_val
    add_slots = int(math.floor(headroom / float(load_per_run)))
    cap = min(ceil_n, live_n + add_slots)
    return {
        "status": "MEASURED",
        "cap": cap,
        "load": round(load_val, 2),
        "ncpu": ncpu,
        "load_per_cpu": per_cpu,
        "launch_line": round(launch_line, 2),
        "alarm_line": round(alarm_line, 2),
        "headroom": round(headroom, 2),
        "add_slots": add_slots,
        "over_line": False,
        "why": "machine load %s under launch line %s (%s headroom -> %d live + %d add = cap %d)" % (
            seen, line_text(launch_line, float(launch_per_core)), _fmt_num(headroom), live_n, add_slots, cap,
        ),
    }


def fleet_load_capacity(
    machines: dict,
    live_mod_runs: int,
    *,
    launch_per_core: float,
    alarm_per_core: float,
    load_per_run: float,
    ceiling: int,
) -> dict:
    """Compute concurrent Claude mod slots allowed by the load room of EACH machine that can take a run, added.

    machines: {name: {"load", "ncpu", optional "why" (the cause when the load could not be read)}}, in the order they
    are named. Pure function. A machine under its own launch line gives floor(headroom / load_per_run) more runs; a
    machine at or over its line gives none and takes none; a machine whose load cannot be read gives none and is named
    COULD NOT LOOK. cap = min(ceiling, live_mod_runs + the sum of the rooms): live_mod_runs are the live Claude mod runs on
    every machine, already inside each machine's load. No machine readable -> COULD NOT LOOK, cap None. Readable machines
    all over their lines and none with room -> cap 0 (the hard stop). The top-level load, ncpu, load_per_cpu,
    launch_line, alarm_line, headroom and add_slots fields are those of the first machine named (Archmagi), unchanged in
    meaning; `machines` holds every machine's own result.
    """
    ceil_n = max(1, int(ceiling))
    live_n = max(0, int(live_mod_runs))
    per = {}
    for name, m in (machines or {}).items():
        m = m if isinstance(m, dict) else {}
        r = load_capacity(m.get("load"), m.get("ncpu"), 0, launch_per_core=launch_per_core,
                          alarm_per_core=alarm_per_core, load_per_run=load_per_run, ceiling=ceil_n)
        if r["status"] == CNL and m.get("why"):
            r["why"] = "%s (%s)" % (r["why"], m["why"])
        elif r["status"] == "MEASURED" and not r["over_line"]:
            r["why"] = "machine load %s under launch line %s (%s headroom -> %d more run(s))" % (
                _ml().per_cpu_text(r["load"], r["ncpu"]), _fmt_num(r["launch_line"]), _fmt_num(r["headroom"]),
                r["add_slots"])
        per[name] = r
    measured = {n: r for n, r in per.items() if r["status"] == "MEASURED"}
    blind = {n: r for n, r in per.items() if r["status"] != "MEASURED"}
    room = sum(r["add_slots"] for r in measured.values())
    if not per:
        base: dict = {"load": None, "ncpu": None, "load_per_cpu": None, "launch_line": None, "alarm_line": None,
                      "headroom": None, "add_slots": None}
    else:
        first = per[next(iter(per))]
        base = {k: first.get(k) for k in ("load", "ncpu", "load_per_cpu", "launch_line", "alarm_line", "headroom",
                                          "add_slots")}
    parts = []
    for n, r in per.items():
        if r["status"] != "MEASURED":
            parts.append("%s %s: %s, no room" % (n, CNL, r["why"]))
        elif r["over_line"]:
            parts.append("%s %s is at or over its launch line %s, no room" % (
                n, _ml().per_cpu_text(r["load"], r["ncpu"]), _fmt_num(r["launch_line"])))
        else:
            parts.append("%s %s under its launch line %s, room for %d more" % (
                n, _ml().per_cpu_text(r["load"], r["ncpu"]), _fmt_num(r["launch_line"]), r["add_slots"]))
    detail = "; ".join(parts) if parts else "no machine named"
    if not measured:
        status, cap = CNL, None
        why = "no machine's load could be read: %s" % detail
    elif room == 0 and all(r["over_line"] for r in measured.values()):
        status, cap = "MEASURED", 0
        why = "no machine has load room (cap 0): %s" % detail
    else:
        status = "MEASURED"
        cap = min(ceil_n, live_n + room)
        why = "load room by machine: %s (%d live + %d add = cap %d)" % (detail, live_n, room, cap)
    out = dict(base, status=status, cap=cap, room=room, why=why,
               machines={n: {k: r.get(k) for k in ("status", "load", "ncpu", "load_per_cpu", "launch_line", "alarm_line",
                                                   "headroom", "add_slots", "over_line", "why")}
                         for n, r in per.items()})
    out["could_not_look_machines"] = sorted(blind)
    return out


DEFAULT_REMOTE_HOSTS = ("SteveDesktop",)
LOCAL_MACHINE = "Archmagi"


def gather_machine_loads(frame: dict, *, host_load=None) -> dict:
    """-> {machine: {"load", "ncpu", "why"}} for every machine that can take a Claude run: this machine from the frame, the
    others (list_dispatch.json "hosts") read over ssh by list_dispatch.host_load. A machine that cannot be read carries its
    cause in "why" and load None. Under a selftest only the frame's own machine is read (no ssh)."""
    out = {LOCAL_MACHINE: {"load": (frame or {}).get("load"), "ncpu": (frame or {}).get("ncpu"),
                           "why": None if _is_num((frame or {}).get("load")) else "the local load average could not be read"}}
    if os.environ.get("RM_UNDER_SELFTEST") and host_load is None:
        return out
    try:
        names = [n for n in (_ml().lane_cfg().get("hosts") or {}) if n != LOCAL_MACHINE] or list(DEFAULT_REMOTE_HOSTS)
    except Exception:  # noqa: BLE001 - the host list is static data; an unreadable file names the shipped default
        names = list(DEFAULT_REMOTE_HOSTS)
    if host_load is None:
        import list_dispatch as LD
        host_load = LD.host_load
    for name in names:
        try:
            ans = host_load(name)
        except Exception as exc:  # noqa: BLE001 - could not look: this machine gives no room
            out[name] = {"load": None, "ncpu": None, "why": "%s: %s" % (type(exc).__name__, exc)}
            continue
        if ans.ok and ans.kind == "value":
            out[name] = {"load": ans.value.get("load"), "ncpu": ans.value.get("cores"), "why": None}
        else:
            out[name] = {"load": None, "ncpu": None, "why": getattr(ans, "cause", None) or "no reading"}
    return out


def _claude_live_count(row: dict) -> int:
    live = row.get("live")
    if not isinstance(live, list):
        return 1 if live else 0
    non_claude = set(row.get("non_claude_live") or ())
    return sum(
        1 for unit in live
        if unit and unit not in non_claude and not str(unit).startswith(NON_CLAUDE_UNIT_PREFIXES)
    )


def _mod_wants_claude_slot(row: dict) -> bool:
    """True when an advancing mod row is waiting for a Claude run slot."""
    if not isinstance(row, dict):
        return False
    if row.get("pipeline_paused"):
        return False
    dec = str(row.get("decision") or "")
    if dec == "slots_full":
        return True
    if dec in NON_WAITING_DECISIONS:
        return False
    if _claude_live_count(row) > 0:
        return False
    launch = row.get("launch")
    if dec in ("launched", "would_launch") and isinstance(launch, dict):
        cap_tok = launch.get("cap_tokens")
        if _is_num(cap_tok):
            return cap_tok > 0
    owed = str(row.get("owed") or "")
    if owed in STEWARD_OWED_KINDS:
        sp = str(row.get("steward_provider") or "").strip().lower()
        if sp in ("gemini", "codex"):
            return False
        if dec in WAITING_DECISIONS:
            return True
        klass = str(row.get("klass") or "")
        return klass not in NON_WAITING_KLASSES
    bp = str(row.get("build_provider") or "").strip().lower()
    if row.get("stage") == "offline_build" and bp in ("gemini", "codex"):
        return False
    blp = str(row.get("blind_provider") or "").strip().lower()
    if row.get("stage") == "blind_challenge" and blp in ("gemini", "codex"):
        return False
    igp = str(row.get("in_game_provider") or "").strip().lower()
    if row.get("stage") == "in_game" and igp in ("gemini", "codex"):
        return False
    if dec in WAITING_DECISIONS:
        return True
    klass = str(row.get("klass") or "")
    if klass in NON_WAITING_KLASSES:
        return False
    return owed in OWED_KINDS


def _other_claude_waits(demand_reading: dict | None) -> int | None:
    if not isinstance(demand_reading, dict) or demand_reading.get("waits_status") == CNL:
        return None
    waits = demand_reading.get("waits")
    if not isinstance(waits, list):
        return None
    count = 0
    for w in waits:
        if not isinstance(w, dict):
            continue
        excl = str(w.get("exclusive_account") or "").strip().lower()
        if excl in ("codex", AP.AGY, "agy claude+gpt"):
            continue
        reason = str(w.get("reason") or "").lower()
        if "claude" in reason or excl in ("steven", "system", "lukas"):
            count += 1
    return count


def demand_summary(
    mat_reading: dict | None,
    demand_reading: dict | None = None,
    *,
    now: float,
) -> dict:
    """Summarize active and waiting Claude Maturation Pipeline work.

    Pure function. Counts live Claude mod runs plus advancing mods waiting for a Claude slot,
    returning demand_slots = max(1, live + waiting) so one ready slot stays available when
    supply and load allow. Missing or stale maturation reading returns status COULD NOT LOOK
    with demand_slots=None.
    """
    other_waits = _other_claude_waits(demand_reading)
    if not isinstance(mat_reading, dict) or not isinstance(mat_reading.get("mods"), dict):
        return {
            "status": CNL,
            "maturation_live": None,
            "maturation_waiting": None,
            "other_claude_waiting": other_waits,
            "demand_slots": None,
            "reading_age_s": None,
            "why": "maturation_dispatch reading.json is missing or unreadable",
        }
    at = mat_reading.get("at")
    if not _is_num(at):
        return {
            "status": CNL,
            "maturation_live": None,
            "maturation_waiting": None,
            "other_claude_waiting": other_waits,
            "demand_slots": None,
            "reading_age_s": None,
            "why": "maturation_dispatch reading.json has no timestamp",
        }
    age_s = now - float(at)
    if age_s > READING_STALE_S or age_s < -FUTURE_SKEW_S:
        return {
            "status": CNL,
            "maturation_live": None,
            "maturation_waiting": None,
            "other_claude_waiting": other_waits,
            "demand_slots": None,
            "reading_age_s": round(age_s, 1),
            "why": "maturation_dispatch reading.json is %s min old (stale limit %s min)" % (
                _fmt_num(age_s / 60.0), _fmt_num(READING_STALE_S / 60.0),
            ),
        }

    live_n = 0
    wait_n = 0
    for row in mat_reading["mods"].values():
        if not isinstance(row, dict):
            continue
        live_n += _claude_live_count(row)
        if _mod_wants_claude_slot(row):
            wait_n += 1
    slots = max(1, live_n + wait_n)
    return {
        "status": "MEASURED",
        "maturation_live": live_n,
        "maturation_waiting": wait_n,
        "other_claude_waiting": other_waits,
        "demand_slots": slots,
        "reading_age_s": round(max(0.0, age_s), 1),
        "why": "%d live + %d waiting Claude mod(s) -> demand %d slot(s)" % (live_n, wait_n, slots),
    }


def compute_live_count(
    plan: dict,
    frame: dict,
    *,
    decision: dict | None = None,
    bm: dict | None = None,
    mat_reading: dict | None = None,
    demand_reading: dict | None = None,
    ceiling: int = DEFAULT_CEILING,
    fallback_max_live: int = DEFAULT_FALLBACK_MAX_LIVE,
    launch_per_core: float | None = None,
    alarm_per_core: float | None = None,
    load_per_run: float | None = None,
    now: float | None = None,
) -> dict:
    """Compute the Maturation Pipeline's live-run count from supply, machine load, and waiting work.

    Pure function: reads inputs only, changes no account plan or control store state.
    """
    now_f = float(now if now is not None else (frame or {}).get("now") or AP.clock())
    ceil_n = max(1, int(ceiling))
    fallback_n = max(0, int(fallback_max_live))

    lpc = float(launch_per_core) if _is_num(launch_per_core) else float(
        _read_store_setting("ticket_lane.machine_load_per_core", DEFAULT_LAUNCH_PER_CORE)
    )
    apc = float(alarm_per_core) if _is_num(alarm_per_core) else float(
        _read_store_setting("ticket_lane.alarm_load_per_core", DEFAULT_ALARM_PER_CORE)
    )
    lpr = float(load_per_run) if _is_num(load_per_run) else float(
        _read_store_setting("ticket_lane.load_per_run", DEFAULT_LOAD_PER_RUN)
    )

    dem = demand_summary(mat_reading, demand_reading, now=now_f)
    live_mod_runs = dem["maturation_live"] if isinstance(dem.get("maturation_live"), int) else 0
    sup = supply_capacity(plan, frame, decision, bm, now=now_f, ceiling=ceil_n)
    machines = (frame or {}).get("machine_loads")
    if not isinstance(machines, dict) or not machines:
        machines = {LOCAL_MACHINE: {"load": (frame or {}).get("load"), "ncpu": (frame or {}).get("ncpu")}}
    ld = fleet_load_capacity(
        machines,
        live_mod_runs,
        launch_per_core=lpc,
        alarm_per_core=apc,
        load_per_run=lpr,
        ceiling=ceil_n,
    )

    # Hard stops (0) from either supply or load bind immediately even if another input is unmeasured.
    if sup["cap"] == 0:
        status, chosen, limiter = "MEASURED", 0, "supply"
        why = "max_live=0 (supply): %s" % sup["why"]
    elif ld["cap"] == 0:
        status, chosen, limiter = "MEASURED", 0, "load"
        why = "max_live=0 (load): %s" % ld["why"]
    elif sup["cap"] is None:
        status, chosen, limiter = CNL, None, "supply"
        why = "%s: %s" % (CNL, sup["why"])
    else:
        candidates = [("ceiling", ceil_n), ("supply", sup["cap"])]
        notes = []
        if ld["cap"] is not None:
            candidates.append(("load", ld["cap"]))
        else:
            candidates.append(("fallback_load_unmeasured", fallback_n))
            notes.append("load %s: capped at static fallback %d" % (CNL, fallback_n))
        if dem["demand_slots"] is not None:
            candidates.append(("demand", dem["demand_slots"]))
        else:
            candidates.append(("fallback_demand_unmeasured", fallback_n))
            notes.append("demand %s: capped at static fallback %d" % (CNL, fallback_n))

        # Deterministic tie-breaking: prefer supply -> load -> demand -> ceiling when tied at minimum.
        priority = {"supply": 0, "load": 1, "demand": 2, "ceiling": 3,
                    "fallback_load_unmeasured": 4, "fallback_demand_unmeasured": 5}
        limiter, chosen = min(candidates, key=lambda pair: (pair[1], priority.get(pair[0], 9)))
        chosen = max(0, min(ceil_n, int(chosen)))
        status = "MEASURED"
        parts = [
            "supply=%s" % (sup["cap"] if sup["cap"] is not None else CNL),
            "load=%s" % (ld["cap"] if ld["cap"] is not None else CNL),
            "demand=%s" % (dem["demand_slots"] if dem["demand_slots"] is not None else CNL),
            "ceiling=%d" % ceil_n,
        ]
        suffix = ("; " + "; ".join(notes)) if notes else ""
        why = "max_live=%d (limited by %s; %s)%s" % (chosen, limiter, ", ".join(parts), suffix)

    return {
        "schema": 1,
        "at": AP.iso(now_f),
        "epoch": now_f,
        "plan_rev": (plan or {}).get("rev"),
        "advisory_to_plan": True,
        "status": status,
        "max_live": chosen,
        "ceiling": ceil_n,
        "fallback_max_live": fallback_n,
        "limiting_factor": limiter,
        "why": why,
        "supply": sup,
        "load": ld,
        "demand": dem,
    }


def read_live_count(out_dir: Path | None = None) -> dict | None:
    """Read persisted mod_live_count.json, or None when absent or unreadable."""
    if out_dir is None and os.environ.get("RM_UNDER_SELFTEST") and not os.environ.get("RM_ACCOUNT_PLAN_DIR"):
        return None
    base = Path(out_dir) if out_dir is not None else AP.plan_dir()
    data = AP.read_json(base / LIVE_COUNT_FILE)
    if isinstance(data, dict) and data.get("schema") == 1:
        return data
    return None


def effective_max_live(
    static_max_live: int,
    *,
    auto_enabled: bool,
    reading: dict | None,
    now: float,
) -> dict:
    """Resolve the effective max_live for maturation_dispatch.tick.

    Pure function. Explicit static 0 always wins. Switch off, missing, stale, future-skewed,
    or COULD NOT LOOK readings fall back cleanly to static_max_live.
    """
    static_n = max(0, int(static_max_live))
    if static_n == 0:
        return {
            "max_live": 0,
            "source": "static_zero",
            "static_max_live": 0,
            "auto_enabled": bool(auto_enabled),
            "reading_age_s": None,
            "why": "mod_pipeline.max_live is 0 in the control store (explicit zero always binds)",
        }
    if not auto_enabled:
        return {
            "max_live": static_n,
            "source": "static",
            "static_max_live": static_n,
            "auto_enabled": False,
            "reading_age_s": None,
            "why": "mod_pipeline.auto_max_live is off; using static mod_pipeline.max_live=%d" % static_n,
        }
    if not isinstance(reading, dict) or reading.get("schema") != 1:
        return {
            "max_live": static_n,
            "source": "fallback_missing",
            "static_max_live": static_n,
            "auto_enabled": True,
            "reading_age_s": None,
            "why": "%s is absent or unreadable; using static mod_pipeline.max_live=%d" % (LIVE_COUNT_FILE, static_n),
        }
    ep = reading.get("epoch")
    if not _is_num(ep):
        return {
            "max_live": static_n,
            "source": "fallback_missing",
            "static_max_live": static_n,
            "auto_enabled": True,
            "reading_age_s": None,
            "why": "%s has no valid epoch; using static mod_pipeline.max_live=%d" % (LIVE_COUNT_FILE, static_n),
        }
    age_s = float(now) - float(ep)
    if age_s > LIVE_COUNT_FRESH_S or age_s < -FUTURE_SKEW_S:
        return {
            "max_live": static_n,
            "source": "fallback_stale",
            "static_max_live": static_n,
            "auto_enabled": True,
            "reading_age_s": round(age_s, 1),
            "why": "%s is %s min old (fresh limit %s min); using static mod_pipeline.max_live=%d" % (
                LIVE_COUNT_FILE, _fmt_num(age_s / 60.0), _fmt_num(LIVE_COUNT_FRESH_S / 60.0), static_n,
            ),
        }
    val = reading.get("max_live")
    if not isinstance(val, int) or isinstance(val, bool) or val < 0:
        return {
            "max_live": static_n,
            "source": "fallback_unmeasured",
            "static_max_live": static_n,
            "auto_enabled": True,
            "reading_age_s": round(max(0.0, age_s), 1),
            "why": "%s (%s); using static mod_pipeline.max_live=%d" % (
                CNL, reading.get("why") or "unmeasured live count", static_n,
            ),
        }
    bounded = min(12, val)
    return {
        "max_live": bounded,
        "source": "auto",
        "static_max_live": static_n,
        "auto_enabled": True,
        "reading_age_s": round(max(0.0, age_s), 1),
        "limiting_factor": reading.get("limiting_factor"),
        "why": str(reading.get("why") or "auto max_live=%d" % bounded),
    }


def timed_pass(
    *,
    plan=None,
    frame=None,
    decision=None,
    bm=None,
    mat_reading=None,
    demand_reading=None,
    out_dir: Path | None = None,
    now: float | None = None,
    ceiling: int | None = None,
    fallback_max_live: int | None = None,
    launch_per_core: float | None = None,
    alarm_per_core: float | None = None,
    load_per_run: float | None = None,
    dry: bool = False,
) -> dict:
    """Compute and atomically write mod_live_count.json during the account plan timed pass.

    Never modifies control.db or the account plan revision.
    """
    now_f = float(now if now is not None else (frame or {}).get("now") or AP.clock())
    base = Path(out_dir) if out_dir is not None else AP.plan_dir()
    if plan is None:
        plan, _why = AP.plan_in_force()
    if frame is None:
        frame = AP.gather(now_f, slow=False)
    if mat_reading is None:
        mat_ans = _read_maturation_reading()
        mat_reading = mat_ans.value if (mat_ans.ok and mat_ans.kind == "value") else None
    if demand_reading is None:
        dem_ans = _read_demand_reading(base)
        demand_reading = dem_ans.value if (dem_ans.ok and dem_ans.kind == "value") else None
    if isinstance(frame, dict) and "machine_loads" not in frame:
        frame = dict(frame, machine_loads=gather_machine_loads(frame))
    if ceiling is None:
        ceiling = int(_read_store_setting("mod_pipeline.auto_max_live_ceiling", DEFAULT_CEILING))
    if fallback_max_live is None:
        fallback_max_live = int(_read_store_setting("mod_pipeline.max_live", DEFAULT_FALLBACK_MAX_LIVE))

    reading = compute_live_count(
        plan,
        frame,
        decision=decision,
        bm=bm,
        mat_reading=mat_reading,
        demand_reading=demand_reading,
        ceiling=ceiling,
        fallback_max_live=fallback_max_live,
        launch_per_core=launch_per_core,
        alarm_per_core=alarm_per_core,
        load_per_run=load_per_run,
        now=now_f,
    )
    if not dry:
        AP.write_atomic(base / LIVE_COUNT_FILE, reading)
    return reading


def status_line(plan, frame, reading: dict | None, *, auto_enabled: bool | None = None) -> str:
    """Return one concise status line for `./acct status` without invoking slow sources."""
    now_f = float((frame or {}).get("now") or AP.clock())
    if auto_enabled is None:
        ans = _read_auto_enabled_opt()
        auto_enabled = ans.value if (ans.ok and ans.kind == "value") else None
    switch_tag = (
        "auto ON" if auto_enabled is True else
        "auto OFF" if auto_enabled is False else
        "auto UNREAD"
    )
    if reading is None:
        return "MOD LIVE COUNT: %s (%s; no timed pass has written %s yet)" % (CNL, switch_tag, LIVE_COUNT_FILE)
    ep = reading.get("epoch")
    age_note = ""
    if _is_num(ep):
        age_s = now_f - float(ep)
        if age_s > LIVE_COUNT_FRESH_S or age_s < -FUTURE_SKEW_S:
            age_note = "; stale (%s min old)" % _fmt_num(age_s / 60.0)
    val = reading.get("max_live")
    if val is None:
        return "MOD LIVE COUNT: %s (%s%s; %s)" % (CNL, switch_tag, age_note, reading.get("why") or "unmeasured")
    return "MOD LIVE COUNT: %d of %d (%s, limited by %s%s; %s)" % (
        val,
        int(reading.get("ceiling") or DEFAULT_CEILING),
        switch_tag,
        reading.get("limiting_factor") or "unknown",
        age_note,
        reading.get("why") or "",
    )


def format_live_count(reading: dict | None, *, now: float | None = None, auto_enabled: bool | None = None) -> str:
    """Human-readable breakdown for `./acct live-count`."""
    now_f = float(now if now is not None else AP.clock())
    if auto_enabled is None:
        ans = _read_auto_enabled_opt()
        auto_enabled = ans.value if (ans.ok and ans.kind == "value") else None
    if reading is None:
        return "MOD LIVE COUNT: %s (no timed pass has written %s yet)" % (CNL, LIVE_COUNT_FILE)
    ep = reading.get("epoch")
    age_s = (now_f - float(ep)) if _is_num(ep) else None
    stale_tag = ""
    if age_s is not None and (age_s > LIVE_COUNT_FRESH_S or age_s < -FUTURE_SKEW_S):
        stale_tag = " [STALE %s min old]" % _fmt_num(age_s / 60.0)
    switch_tag = "ON" if auto_enabled is True else "OFF" if auto_enabled is False else CNL
    val = reading.get("max_live")
    head = "MOD LIVE COUNT: %s (ceiling %s, static fallback %s, auto_max_live %s)%s" % (
        val if val is not None else CNL,
        reading.get("ceiling"),
        reading.get("fallback_max_live"),
        switch_tag,
        stale_tag,
    )
    sup = reading.get("supply") or {}
    ld = reading.get("load") or {}
    dem = reading.get("demand") or {}
    lines = [
        head,
        "  at:      %s (plan rev %s)" % (reading.get("at") or CNL, reading.get("plan_rev")),
        "  why:     %s" % (reading.get("why") or "-"),
        "  supply:  cap=%s | %s" % (sup.get("cap") if sup.get("cap") is not None else CNL, sup.get("why") or "-"),
        "  load:    cap=%s | %s" % (ld.get("cap") if ld.get("cap") is not None else CNL, ld.get("why") or "-"),
        "  demand:  slots=%s | %s" % (
            dem.get("demand_slots") if dem.get("demand_slots") is not None else CNL, dem.get("why") or "-",
        ),
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Compute or show the Maturation Pipeline's live-run count.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_pass = sub.add_parser("pass", help="run one live-run count pass")
    p_pass.add_argument("--dry-run", action="store_true")
    p_pass.add_argument("--json", dest="as_json", action="store_true")
    p_show = sub.add_parser("show", help="print the persisted mod_live_count.json reading")
    p_show.add_argument("--json", dest="as_json", action="store_true")
    o = ap.parse_args(argv)
    now_f = AP.clock()
    if o.cmd == "pass":
        reading = timed_pass(dry=o.dry_run, now=now_f)
        print(json.dumps(reading, indent=1) if o.as_json else format_live_count(reading, now=now_f))
        return 0 if reading.get("status") == "MEASURED" else AP.COULD_NOT_LOOK
    reading = read_live_count()
    if reading is None:
        print(json.dumps({"status": CNL, "max_live": None, "why": f"{LIVE_COUNT_FILE} absent"}, indent=1)
              if o.as_json else format_live_count(None, now=now_f))
        return AP.COULD_NOT_LOOK
    print(json.dumps(reading, indent=1) if o.as_json else format_live_count(reading, now=now_f))
    return 0


if __name__ == "__main__":
    sys.exit(main())
