#!/usr/bin/env python3
"""The demand line: the account plan sees the waiting work and the allowance about to expire,
and changes nothing by itself.

Item: RIMMANDRAKE_SHOW_ACCOUNT_PLAN_THE_WAITING_WORK.
Page: design/specs/2026-12-07-one-decider/demand_line_boundary.md.
Design: design/specs/2026-12-07-one-decider/design.md sections 6.5 and 9.

Advisory only: this module never modifies control.db, the account plan revision,
history.jsonl, or the active account login. A timed pass writes demand_line.json
beside the account plan state and refreshes stale meters independently of ticket
readiness (preventing probe-empty blindness). `./acct demand` and `./acct status`
read demand_line.json without running slow sources or subprocesses.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(UTILS) not in sys.path:
    sys.path.insert(0, str(UTILS))

import account_plan as AP  # noqa: E402
import work_router as WR  # noqa: E402

CNL = "COULD NOT LOOK"
DEMAND_FILE = "demand_line.json"

# Limits (each documented with danger and evidence in demand_line_boundary.md §LIMITS):
# 45 min matches account_usage.STALE_AFTER (three missed 15-minute polls).
# budget: danger=stale Claude readings go unnoticed until an account nears its line; ends no work: a stale reading only triggers a refresh
CLAUDE_METER_STALE_MIN = 45.0
# 120 min for meter accounts (codex, agy): catches 3-hour probe-empty blindness while
# avoiding unnecessary codex_probe calls during normal 20-minute idle stretches.
# budget: danger=probe-empty blindness on a codex or agy meter (2026-12-01, 7.5 hours unprobed); ends no work: a stale reading only triggers a refresh
METER_STALE_MIN = 120.0
# 1 hour between refresh attempts on the same account (matches codex_lane.PROBE_SPACING_S).
# budget: danger=a broken meter probe that cures nothing fires on every 5-minute account-plan pass; ends no work: it only spaces refresh attempts
REFRESH_SPACING_S = 3600
# 20 min freshness window for demand_line.json display (matches account_plan.NOTICE_FRESH_S).
# budget: danger=an old demand_line.json read as current; ends no work: an old file is printed with its age and flagged stale
DEMAND_FRESH_S = 20 * 60


def _is_num(val) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _fmt_num(val: float) -> str:
    return "%g" % round(float(val), 1)


def _strip_cnl(text: str) -> str:
    s = str(text or "").strip()
    prefix = CNL + ":"
    if s.startswith(prefix):
        return s[len(prefix):].strip()
    return s


def _fmt_age(age_s) -> str:
    if not _is_num(age_s):
        return CNL
    sec = max(0.0, float(age_s))
    if sec < 60:
        return "%ds" % round(sec)
    if sec < 3600:
        return "%dm" % round(sec / 60)
    hours = sec / 3600.0
    if hours < 48:
        return "%gh" % round(hours, 1)
    return "%gd" % round(hours / 24.0, 1)


# Not a limit (it ends no work): a tolerance. An unused Antigravity pool reads its reset 168.0 h after each reading
# (445 of 445 readings at 100%, 2026-12-08..11); a pool whose week began reads less (151 h was the most seen at 100%).
WEEK_NOT_STARTED_SLACK_S = 600


def week_not_started(r, now) -> bool:
    """An Antigravity pool whose week has not begun: 100% left and its reset a full week after its reading. Its reset
    moves with the clock until the first use, so its points do not expire at the reset it shows."""
    left, reset, age = r.get("left"), r.get("reset"), r.get("age_min")
    if not (_is_num(left) and left >= 100.0 and _is_num(reset)):
        return False
    measured = now - 60.0 * (age if _is_num(age) else 0.0)
    return reset - measured >= AP.WEEK - WEEK_NOT_STARTED_SLACK_S


def expiring_allowance(*, left, hours_to_reset, rate_pct_h, line=0.0) -> dict:
    """Compute allowance (in weekly percentage points) that expires unused before reset.

    Pure function. Missing or unreadable left, reset, or burn rate returns status COULD NOT LOOK
    with expiring_unused_pts=None (never 0). Allowance below `line` is not counted as expiring
    usable allowance.
    """
    if not _is_num(left) or left < 0:
        return {
            "status": CNL,
            "expiring_unused_pts": None,
            "usable_pts": None,
            "why": "missing or unreadable remaining percentage",
        }
    if not _is_num(hours_to_reset):
        return {
            "status": CNL,
            "expiring_unused_pts": None,
            "usable_pts": None,
            "why": "reset time is unmeasured",
        }
    if hours_to_reset <= 0:
        return {
            "status": CNL,
            "expiring_unused_pts": None,
            "usable_pts": None,
            "why": "window reset has passed; awaiting fresh meter",
        }
    if not _is_num(rate_pct_h) or rate_pct_h < 0:
        return {
            "status": CNL,
            "expiring_unused_pts": None,
            "usable_pts": None,
            "why": "burn rate is unmeasured",
        }
    eff_line = float(line) if (_is_num(line) and line >= 0) else 0.0
    usable = max(0.0, float(left) - eff_line)
    expiring = round(max(0.0, usable - float(rate_pct_h) * float(hours_to_reset)), 1)
    return {
        "status": "MEASURED",
        "expiring_unused_pts": expiring,
        "usable_pts": round(usable, 1),
        "line": eff_line,
        "hours_to_reset": round(float(hours_to_reset), 2),
        "rate_pct_h": round(float(rate_pct_h), 3),
        "why": "",
    }


def _account_readings(plan, frame, snapshot, now) -> dict:
    """Merge account meter readings from account_plan frame and work_router snapshot."""
    frame = frame or {}
    snap_accounts = (snapshot or {}).get("accounts") or {}
    frame_rd = AP.readings_of(frame) if frame else {}
    if "codex" in frame and isinstance(frame.get("codex"), dict):
        frame_rd["codex"] = frame["codex"]
    if AP.AGY in frame and isinstance(frame.get(AP.AGY), dict):
        frame_rd[AP.AGY] = frame[AP.AGY]

    plan_accounts = (plan or {}).get("accounts") or {}
    names = list(dict.fromkeys([*plan_accounts.keys(), *snap_accounts.keys()]))
    out = {}
    for acct in names:
        if acct == "jpl-genai":
            gs = frame.get("genai")
            if isinstance(gs, (list, tuple)) and gs and gs[0] == "absent":
                continue
            if acct not in snap_accounts and acct not in frame_rd:
                continue
        kind = (plan_accounts.get(acct) or {}).get("kind")
        if kind is None:
            prov = str((snap_accounts.get(acct) or {}).get("provider") or "").lower()
            kind = "claude" if prov == "claude" and acct != "agy claude+gpt" else "meter"
        fr = frame_rd.get(acct) if isinstance(frame_rd.get(acct), dict) else None
        sr = snap_accounts.get(acct) if isinstance(snap_accounts.get(acct), dict) else None

        if sr is not None:
            stale = bool(sr.get("stale"))
            state = str(sr.get("state") or "UNMEASURED")
            reset_passed = bool(sr.get("reset_passed"))
            left = sr.get("left") if (state == "MEASURED" and not stale and not reset_passed and _is_num(sr.get("left"))) else None
            reset = sr.get("reset") if _is_num(sr.get("reset")) else (fr.get("reset") if fr and _is_num(fr.get("reset")) else None)
            age_min = sr.get("age_min") if _is_num(sr.get("age_min")) else (fr.get("age_min") if fr and _is_num(fr.get("age_min")) else None)
            why = sr.get("why") or (fr.get("why") if fr else "") or ""
            ok = state == "MEASURED" and not stale and not reset_passed and _is_num(left)
            burn_h = sr.get("burn_h") if _is_num(sr.get("burn_h")) else None
            if burn_h is None and fr and _is_num(fr.get("burn_h")):
                burn_h = fr["burn_h"]
            if burn_h is None and kind == "claude" and _is_num(frame.get("burn_h")):
                burn_h = frame["burn_h"]
        elif fr is not None:
            state = str(fr.get("state") or "UNMEASURED")
            reset_passed = bool(fr.get("reset_passed"))
            stale = state == "STALE" or bool(fr.get("stale"))
            ok = bool(fr.get("ok")) and not stale and not reset_passed and _is_num(fr.get("left"))
            left = fr.get("left") if ok else None
            reset = fr.get("reset") if _is_num(fr.get("reset")) else None
            age_min = fr.get("age_min") if _is_num(fr.get("age_min")) else None
            why = fr.get("why") or ""
            burn_h = fr.get("burn_h") if _is_num(fr.get("burn_h")) else (
                frame.get("burn_h") if kind == "claude" and _is_num(frame.get("burn_h")) else None
            )
        else:
            state, stale, reset_passed, ok = "UNMEASURED", False, False, False
            left, reset, age_min, burn_h = None, None, None, None
            why = "missing meter reading"

        if burn_h is None and acct in (AP.AGY, "agy claude+gpt"):   # an Antigravity pool: its history of readings
            import gemini_lane as GL
            burn_h = GL.history_burn(acct, now, AP.dig(plan or {}, "numbers.forecast.burn_window_h") or 24)

        # If reset timestamp is already in the past relative to now, treat as expired.
        if _is_num(reset) and reset <= now:
            reset_passed = True
            ok = False
            left = None
            state = "RESET PASSED"
            why = why or "window reset passed; awaiting fresh meter"

        out[acct] = {
            "account": acct,
            "kind": kind,
            "left": float(left) if _is_num(left) else None,
            "ok": ok,
            "state": state,
            "stale": stale,
            "reset": float(reset) if _is_num(reset) else None,
            "reset_passed": reset_passed,
            "age_min": float(age_min) if _is_num(age_min) else None,
            "burn_h": float(burn_h) if _is_num(burn_h) else None,
            "why": why,
        }
    return out


def _line_at_reset(plan, acct: str, reading: dict, all_readings: dict, frame: dict) -> float:
    """Effective leave line of `acct` just before its reset (matching account_plan reset-erasure rules)."""
    if not plan or acct not in (plan.get("accounts") or {}):
        return 0.0
    reset = reading.get("reset")
    if not _is_num(reset):
        return 0.0
    entry_map = (frame or {}).get("entry") or {}
    before_env = AP.Env(
        reset - 1.0,
        lambda a: (all_readings.get(a) or {}).get("left"),
        lambda a: (all_readings.get(a) or {}).get("reset"),
        entry=lambda a: entry_map.get(a),
    )
    rl = AP.rule_of(plan, acct, before_env)
    if rl is not None and _is_num(rl.get("line")):
        return float(rl["line"])
    st = AP.standing_line(plan, acct, before_env)
    if _is_num(st):
        return float(st)
    return 0.0


def _exclusive_account(*, offer=None, wait=None, whole_job=None, plan_row=None, reason="", plan=None):
    """Return the single account that only this waiting job can take, or None when multiple accounts can take it."""
    for src in (offer, wait, whole_job, plan_row):
        if isinstance(src, dict) and src.get("exclusive_account"):
            return str(src["exclusive_account"])

    low = str(reason or "").lower()
    state = str((wait or {}).get("state") or "").lower()

    if isinstance(offer, dict):
        ordered = str(offer.get("provider_order") or "").strip().lower()
        if ordered == "codex" or (not ordered and offer.get("codex_only") is True):
            return "codex"
        if ordered == "gemini":
            model_name = str(offer.get("model") or "").strip().lower()
            if model_name.startswith("claude-"):
                return "agy claude+gpt"
            return AP.AGY
        if ordered == "claude":
            claude_accts = AP.claude_accounts(plan) if plan else []
            if len(claude_accts) == 1:
                return claude_accts[0]
            return None

    if isinstance(whole_job, dict):
        prov = str(whole_job.get("provider") or "").strip().lower()
        if prov == "codex":
            return "codex"
        if prov == "gemini":
            return AP.AGY

    if state in ("codex_waits", "codex_order_waits", "codex_parked"):
        return "codex"
    if "ordered to codex" in low or "wait for codex" in low or "a fresh codex meter" in low or "a free codex slot" in low:
        return "codex"
    if "ordered to gemini" in low or "gemini whole-job" in low or "agy program not found" in low:
        return AP.AGY
    return None


def _end_event(*, reason: str, state: str, until, exclusive, accounts_meta: dict, now: float, explicit=None) -> str:
    """Derive a plain, standalone description of the event that ends a job's wait."""
    if explicit:
        return str(explicit)
    if _is_num(until):
        return "hold expires at %s" % AP.pacific(float(until))

    low = str(reason or "").lower()
    st = str(state or "").lower()

    if "fresh codex meter" in low or ("fresh" in low and "meter" in low):
        return "fresh Codex meter reading arrives"
    if "codex room above its line" in low or ("codex" in low and "line" in low and "account plan" not in low):
        rs = (accounts_meta.get("codex") or {}).get("reset")
        if _is_num(rs) and rs > now:
            return "codex reset at %s or account plan line change for codex" % AP.pacific(rs)
        return "codex reset or account plan line change for codex"
    if "codex line from the account plan" in low:
        return "account plan adds an active step for codex"
    if "free codex slot" in low:
        return "a running Codex job finishes and frees a Codex slot"
    if "program not found" in low or "sign-in" in low or "canary" in low:
        target = exclusive or "route"
        return "route probe clears the down mark for %s" % target
    if "5-hour provider window" in low or "0% weekly allowance left" in low:
        target = exclusive or "account"
        rs = (accounts_meta.get(target) or {}).get("reset")
        if _is_num(rs) and rs > now:
            return "%s allowance window resets at %s" % (target, AP.pacific(rs))
        return "%s allowance window resets" % target
    if "gemini slots are full" in low:
        return "a running Gemini job finishes and frees a Gemini slot"
    if "load room" in low or st == "machine_load" or "load" in low and "over" in low:
        return "machine load drops below the load line"
    if "no free claude slot" in low:        # the router's per-machine wait (work_router._claude_wait_reason)
        return "a running Claude job ends and frees a slot"
    if st in ("slots_full", "pool_full") or "slots are full" in low:
        return "a running job finishes and frees a worker slot"
    if "claude host with room on its plan account" in low or "account gate" in low:
        claude_resets = sorted(
            (r["reset"], a) for a, r in accounts_meta.items()
            if r.get("kind") == "claude" and _is_num(r.get("reset")) and r["reset"] > now
        )
        if claude_resets:
            rs, acct = claude_resets[0]
            return "a Claude account opens above its leave line (next reset: %s at %s)" % (acct, AP.pacific(rs))
        return "a Claude account opens above its leave line or resets"
    if "picture-capable provider" in low:
        return "a picture-capable provider decision is made"
    if "order is unreadable" in low:
        return "ticket provider order is repaired and re-read"
    if st in ("blocked", "waits_on"):
        return "blocking ticket finishes or block is cleared"
    if "work desktop" in low or "take" in low or "lane_hold" in st:
        return "open take or lane hold clears"
    if exclusive:
        rs = (accounts_meta.get(exclusive) or {}).get("reset")
        if _is_num(rs) and rs > now:
            return "%s opens for work (resets %s)" % (exclusive, AP.pacific(rs))
        return "%s opens for work" % exclusive
    return "blocking condition clears (%s)" % (reason or st or "unknown wait")


def _extract_since(row, prev_entry, now: float):
    """Return (since_epoch, age_s, age_basis)."""
    if isinstance(row, dict):
        for key in ("since", "wait_since", "queued_at", "at"):
            val = row.get(key)
            if _is_num(val):
                since = float(val)
                return since, round(max(0.0, now - since), 1), "recorded"
            ts = AP.stamp(val) if isinstance(val, str) else None
            if ts is not None:
                return ts, round(max(0.0, now - ts), 1), "recorded"
    if isinstance(prev_entry, dict) and _is_num(prev_entry.get("since")):
        since = float(prev_entry["since"])
        return since, round(max(0.0, now - since), 1), prev_entry.get("age_basis") or "first_seen"
    return now, 0.0, "first_seen"


def stale_meters(readings: dict, now: float) -> list[dict]:
    """Identify accounts whose meter reading is stale, independently of ready or waiting work."""
    out = []
    for acct in sorted(readings):
        r = readings[acct]
        limit_min = CLAUDE_METER_STALE_MIN if r.get("kind") == "claude" else METER_STALE_MIN
        age_min = r.get("age_min")
        state = r.get("state") or "UNMEASURED"
        why = None
        if r.get("stale"):
            why = "%s meter is flagged stale (%s)" % (acct, ("%g min old" % round(age_min, 1)) if _is_num(age_min) else state)
        elif r.get("reset_passed") or state == "RESET PASSED":
            why = "%s window reset passed; fresh meter reading needed" % acct
        elif state in ("STALE", "ESTIMATE"):
            why = "%s meter reads %s%s" % (acct, state, (" (%g min old)" % round(age_min, 1)) if _is_num(age_min) else "")
        elif _is_num(age_min) and age_min > limit_min:
            why = "%s meter reading is %g min old (stale limit %g min)" % (acct, round(age_min, 1), limit_min)
        if why:
            out.append({
                "account": acct,
                "kind": r.get("kind") or "meter",
                "state": state,
                "age_min": round(float(age_min), 1) if _is_num(age_min) else None,
                "why": why,
            })
    return out


def _default_refreshers(now: float) -> dict:
    """Default live meter refreshers (never used when RM_UNDER_SELFTEST is set)."""
    if os.environ.get("RM_UNDER_SELFTEST"):
        return {}

    def refresh_claude():
        import account_usage as AU
        AU.poll(now)

    def refresh_codex():
        import agent_runner as AR
        AR.codex_probe()

    def refresh_agy():
        import gemini_lane as GL
        GL.read_augur_pools(now)

    return {"claude": refresh_claude, "codex": refresh_codex, AP.AGY: refresh_agy}


def refresh_stale_meters(
    stale_list: list[dict],
    now: float,
    *,
    last_refresh: dict | None = None,
    refreshers: dict | None = None,
    spacing_s: float = REFRESH_SPACING_S,
    dry: bool = False,
) -> tuple[list[dict], dict]:
    """Ask for a fresh meter reading for each stale account, even when zero jobs are ready.

    Respects `spacing_s` per account so a failing refresher is not repeated on every 5-minute pass.
    Never raises if a refresher fails; records the outcome for each stale meter.
    """
    updated = dict(last_refresh or {})
    if refreshers is None:
        refreshers = _default_refreshers(now)
    results = []
    claude_polled = False
    for entry in stale_list:
        acct = entry["account"]
        kind = entry["kind"]
        prev_at = updated.get(acct)
        if _is_num(prev_at) and 0 <= now - float(prev_at) < spacing_s:
            results.append({
                "account": acct,
                "at": AP.iso(now),
                "age_min": entry["age_min"],
                "state": entry["state"],
                "requested": False,
                "skipped": True,
                "ok": None,
                "why": "%s; skipped (last refresh %g min ago, spacing %g min)" % (
                    entry["why"], round((now - float(prev_at)) / 60.0, 1), round(spacing_s / 60.0, 1)),
            })
            continue
        if dry:
            results.append({
                "account": acct,
                "at": AP.iso(now),
                "age_min": entry["age_min"],
                "state": entry["state"],
                "requested": False,
                "dry_run": True,
                "ok": None,
                "why": "%s; dry run: would ask for a fresh meter reading" % entry["why"],
            })
            continue
        fn = refreshers.get(acct) or refreshers.get(kind)
        if fn is None:
            results.append({
                "account": acct,
                "at": AP.iso(now),
                "age_min": entry["age_min"],
                "state": entry["state"],
                "requested": False,
                "ok": None,
                "why": "%s; no meter refresher configured" % entry["why"],
            })
            continue
        if kind == "claude" and acct not in refreshers and claude_polled:
            updated[acct] = now
            results.append({
                "account": acct,
                "at": AP.iso(now),
                "age_min": entry["age_min"],
                "state": entry["state"],
                "requested": True,
                "ok": True,
                "why": "%s; covered by this pass's Claude meter poll" % entry["why"],
            })
            continue
        updated[acct] = now
        try:
            fn()
            if kind == "claude" and acct not in refreshers:
                claude_polled = True
            results.append({
                "account": acct,
                "at": AP.iso(now),
                "age_min": entry["age_min"],
                "state": entry["state"],
                "requested": True,
                "ok": True,
                "why": entry["why"],
            })
        except Exception as exc:  # noqa: BLE001  a failed refresh never breaks the demand pass
            results.append({
                "account": acct,
                "at": AP.iso(now),
                "age_min": entry["age_min"],
                "state": entry["state"],
                "requested": True,
                "ok": False,
                "why": "%s; refresh failed (%s: %s)" % (entry["why"], type(exc).__name__, exc),
            })
    return results, updated


def build_demand_line(
    plan,
    frame,
    snapshot,
    *,
    now: float | None = None,
    prev: dict | None = None,
    meter_refreshes: list[dict] | None = None,
    last_refresh: dict | None = None,
    readings: dict | None = None,
) -> dict:
    """Build the demand line reading from the account plan, frame, and work_router snapshot.

    Pure function: reads inputs only, changes no account plan or live state. `readings` is the
    _account_readings merge of the same inputs at the same `now` (a timed pass passes its own, so
    each Antigravity history is read once a pass); None merges them here.
    """
    now = float(now if now is not None else (snapshot or {}).get("at") or (frame or {}).get("now") or AP.clock())
    if readings is None:
        readings = _account_readings(plan, frame, snapshot, now)
    prev_waits = {
        w["item"]: w for w in ((prev or {}).get("waits") or ())
        if isinstance(w, dict) and w.get("item")
    }

    waits_by_id = {}
    read_gaps = {}
    if snapshot is None:
        waits_status = CNL
        waits_why = "no router snapshot has been written by a timed pass yet"
    else:
        snap_errors = snapshot.get("errors") or {}
        offers = snapshot.get("offers")
        lane_waits = snapshot.get("waits")
        whole_jobs = snapshot.get("whole_jobs") or []

        if offers is None and lane_waits is None:
            waits_status = CNL
            waits_why = (
                snap_errors.get("Ready offers")
                or snap_errors.get("Claude lane")
                or "neither ready offers nor lane waits could be read"
            )
        else:
            waits_status = "MEASURED"
            waits_why = ""
            if offers is None:
                read_gaps["offers"] = snap_errors.get("Ready offers") or f"{CNL}: ready offers unreadable"
            if lane_waits is None:
                read_gaps["waits"] = snap_errors.get("Claude lane") or f"{CNL}: lane waits unreadable"

            offer_by_id = {
                o["item"]: o for o in (offers or ())
                if isinstance(o, dict) and o.get("item")
            }
            if offers is not None:
                for row in WR.plan(snapshot):
                    if row.get("provider") is not None:
                        continue
                    iid = row.get("item")
                    if not iid:
                        continue
                    offer = offer_by_id.get(iid) or {}
                    reason = str(row.get("why") or "waiting for an open route")
                    excl = _exclusive_account(offer=offer, plan_row=row, reason=reason, plan=plan)
                    since, age_s, basis = _extract_since(offer, prev_waits.get(iid), now)
                    waits_by_id[iid] = {
                        "item": iid,
                        "source": "router_plan",
                        "state": "plan_wait",
                        "reason": reason,
                        "since": since,
                        "age_s": age_s,
                        "age_basis": basis,
                        "until": None,
                        "exclusive_account": excl,
                        "end_event": _end_event(
                            reason=reason, state="plan_wait", until=None,
                            exclusive=excl, accounts_meta=readings, now=now,
                            explicit=offer.get("end_event"),
                        ),
                    }

            for w in (lane_waits or ()):
                if not isinstance(w, dict) or not w.get("item"):
                    continue
                iid = w["item"]
                until = w.get("until")
                if iid in waits_by_id:
                    existing = waits_by_id[iid]
                    if existing.get("until") is None and _is_num(until):
                        existing["until"] = float(until)
                        existing["end_event"] = _end_event(
                            reason=existing["reason"], state=w.get("state") or existing["state"],
                            until=until, exclusive=existing["exclusive_account"],
                            accounts_meta=readings, now=now,
                        )
                    continue
                reason = str(w.get("why") or w.get("state") or "waiting")
                state = str(w.get("state") or "waiting")
                excl = _exclusive_account(wait=w, reason=reason, plan=plan)
                since, age_s, basis = _extract_since(w, prev_waits.get(iid), now)
                waits_by_id[iid] = {
                    "item": iid,
                    "source": "lane_wait",
                    "state": state,
                    "reason": reason,
                    "since": since,
                    "age_s": age_s,
                    "age_basis": basis,
                    "until": float(until) if _is_num(until) else None,
                    "exclusive_account": excl,
                    "end_event": _end_event(
                        reason=reason, state=state, until=until,
                        exclusive=excl, accounts_meta=readings, now=now,
                        explicit=w.get("end_event"),
                    ),
                }

            for job in whole_jobs:
                if not isinstance(job, dict) or job.get("status") != "queued" or not job.get("item"):
                    continue
                iid = job["item"]
                if iid in waits_by_id:
                    continue
                reason = str(job.get("why") or f"queued for {job.get('provider') or 'provider'}")
                excl = _exclusive_account(whole_job=job, reason=reason, plan=plan)
                since, age_s, basis = _extract_since(job, prev_waits.get(iid), now)
                waits_by_id[iid] = {
                    "item": iid,
                    "source": "whole_job",
                    "state": "queued",
                    "reason": reason,
                    "since": since,
                    "age_s": age_s,
                    "age_basis": basis,
                    "until": None,
                    "exclusive_account": excl,
                    "end_event": _end_event(
                        reason=reason, state="queued", until=None,
                        exclusive=excl, accounts_meta=readings, now=now,
                        explicit=job.get("end_event"),
                    ),
                }

    waits_list = list(waits_by_id.values())
    excl_counts = {}
    for w in waits_list:
        acct = w.get("exclusive_account")
        if acct:
            excl_counts[acct] = excl_counts.get(acct, 0) + 1

    all_accts = sorted(set(readings) | set(excl_counts))
    accounts_out = {}
    for acct in all_accts:
        r = readings.get(acct) or {
            "account": acct, "kind": "meter", "left": None, "ok": False, "state": "UNMEASURED",
            "stale": False, "reset": None, "reset_passed": False, "age_min": None, "burn_h": None,
            "why": "missing meter reading",
        }
        reset = r.get("reset")
        hours_to_reset = (reset - now) / 3600.0 if _is_num(reset) else None
        line_at_reset = _line_at_reset(plan, acct, r, readings, frame)
        if not r.get("ok"):
            exp = {
                "status": CNL,
                "expiring_unused_pts": None,
                "usable_pts": None,
                "why": r.get("why") or ("meter reads %s" % (r.get("state") or "UNMEASURED")),
            }
        elif acct in (AP.AGY, "agy claude+gpt") and week_not_started(r, now):
            exp = {
                "status": "MEASURED",
                "expiring_unused_pts": 0.0,
                "usable_pts": None,
                "why": "the week of %s has not started: at 100%% its reset is a week after each reading and moves "
                       "with the clock, so nothing expires" % acct,
            }
        else:
            exp = expiring_allowance(
                left=r.get("left"),
                hours_to_reset=hours_to_reset,
                rate_pct_h=r.get("burn_h"),
                line=line_at_reset,
            )
        accounts_out[acct] = {
            "account": acct,
            "kind": r.get("kind") or "meter",
            "waiting_exclusive": excl_counts.get(acct, 0) if waits_status != CNL else None,
            "left": r.get("left"),
            "line_at_reset": line_at_reset,
            "hours_to_reset": round(hours_to_reset, 2) if _is_num(hours_to_reset) else None,
            "reset": reset,
            "rate_pct_h": r.get("burn_h"),
            "age_min": r.get("age_min"),
            "meter_state": r.get("state") or "UNMEASURED",
            "expiring_status": exp["status"],
            "expiring_unused_pts": exp["expiring_unused_pts"],
            "expiring_why": exp["why"],
        }

    stale = stale_meters(readings, now)
    return {
        "schema": 1,
        "at": AP.iso(now),
        "epoch": now,
        "plan_rev": (plan or {}).get("rev"),
        "advisory_only": True,
        "waits_status": waits_status,
        "waits_why": waits_why,
        "waits_total": len(waits_list) if waits_status != CNL else None,
        "waits": waits_list,
        "accounts": accounts_out,
        "stale_meters": stale,
        "meter_refreshes": list(meter_refreshes or ()),
        "last_refresh": dict(last_refresh or {}),
        "read_gaps": read_gaps,
    }


def read_demand(out_dir: Path | None = None) -> dict | None:
    """Read the persisted demand_line.json, or None when absent or unreadable."""
    base = Path(out_dir) if out_dir is not None else AP.plan_dir()
    data = AP.read_json(base / DEMAND_FILE)
    if isinstance(data, dict) and data.get("schema") == 1:
        return data
    return None


def timed_pass(
    *,
    plan=None,
    frame=None,
    snapshot=None,
    snapshot_fn=None,
    out_dir: Path | None = None,
    now: float | None = None,
    refreshers: dict | None = None,
    spacing_s: float = REFRESH_SPACING_S,
    dry: bool = False,
) -> dict:
    """Run one timed pass of the demand line: collect snapshot, refresh stale meters even when
    no job is ready, write demand_line.json atomically, and never modify the account plan."""
    now = float(now if now is not None else AP.clock())
    base = Path(out_dir) if out_dir is not None else AP.plan_dir()
    prev = read_demand(base)

    if plan is None:
        plan, _why = AP.plan_in_force()
    if frame is None:
        frame = AP.gather(now, slow=False)
    if snapshot is None:
        collector = snapshot_fn or WR.collect
        try:
            snapshot = collector()
        except Exception as exc:  # noqa: BLE001  an unreadable snapshot yields COULD NOT LOOK
            snapshot = {
                "schema": 1, "at": now, "accounts": {}, "offers": None, "waits": None,
                "whole_jobs": [], "machines": {}, "lanes": {}, "route_marks": [],
                "errors": {"Ready offers": f"{CNL}: {type(exc).__name__}: {exc}"},
            }

    readings = _account_readings(plan, frame, snapshot, now)
    stale = stale_meters(readings, now)
    prev_last = (prev or {}).get("last_refresh") if isinstance(prev, dict) else {}
    refreshes, new_last = refresh_stale_meters(
        stale, now, last_refresh=prev_last, refreshers=refreshers, spacing_s=spacing_s, dry=dry,
    )
    reading = build_demand_line(
        plan, frame, snapshot, now=now, prev=prev, meter_refreshes=refreshes, last_refresh=new_last,
        readings=readings,
    )
    if not dry:
        AP.write_atomic(base / DEMAND_FILE, reading)
    return reading


def status_lines(plan, frame, reading: dict | None) -> list[str]:
    """Return the exact two summary lines for `./acct status`:
    1. DEMAND waiting: waiting jobs exclusive to each account.
    2. DEMAND expiring: allowance expiring unused before reset for each account.
    Runs no slow source and never mutates the plan.
    """
    now = float((frame or {}).get("now") or AP.clock())
    if reading is None:
        fallback = build_demand_line(plan, frame, None, now=now)
        wait_line = "DEMAND waiting: %s (no timed pass has written %s yet)" % (CNL, DEMAND_FILE)
        accounts = fallback["accounts"]
    else:
        accounts = reading.get("accounts") or {}
        if reading.get("waits_status") == CNL:
            wait_line = "DEMAND waiting: %s (%s)" % (CNL, _strip_cnl(reading.get("waits_why") or "waiting jobs unreadable"))
        else:
            parts = [
                "%s %s" % (acct, info["waiting_exclusive"] if info.get("waiting_exclusive") is not None else CNL)
                for acct, info in sorted(accounts.items())
            ]
            total = reading.get("waits_total")
            age_note = ""
            at_ep = reading.get("epoch")
            if _is_num(at_ep):
                age_s = max(0.0, now - float(at_ep))
                if age_s > DEMAND_FRESH_S:
                    age_note = "; stale reading (%g min old)" % round(age_s / 60.0, 1)
            wait_line = "DEMAND waiting: %s (%s waiting job%s total%s)" % (
                ", ".join(parts) if parts else "none",
                total if total is not None else CNL,
                "" if total == 1 else "s",
                age_note,
            )

    exp_parts = []
    for acct, info in sorted(accounts.items()):
        if info.get("expiring_status") == "MEASURED" and _is_num(info.get("expiring_unused_pts")):
            exp_parts.append("%s %s pts" % (acct, _fmt_num(info["expiring_unused_pts"])))
        else:
            why = _strip_cnl(info.get("expiring_why") or "meter unreadable")
            exp_parts.append("%s %s (%s)" % (acct, CNL, why))
    exp_line = "DEMAND expiring: %s" % (", ".join(exp_parts) if exp_parts else CNL)
    return [wait_line, exp_line]


def format_demand(reading: dict, *, now: float | None = None) -> str:
    """Format the full demand line reading for `./acct demand`."""
    now = float(now if now is not None else AP.clock())
    ep = reading.get("epoch")
    age_txt = "%g min ago" % round(max(0.0, now - float(ep)) / 60.0, 1) if _is_num(ep) else "age unknown"
    stale_tag = " [STALE]" if (_is_num(ep) and now - float(ep) > DEMAND_FRESH_S) else ""
    at_label = AP.pacific(float(ep)) if _is_num(ep) else str(reading.get("at") or CNL)
    out = [
        "DEMAND LINE (read %s, %s%s; advisory only, changes no plan or switch)" % (at_label, age_txt, stale_tag),
        "ACCOUNTS",
    ]
    accounts = reading.get("accounts") or {}
    if not accounts:
        out.append("  %s: no accounts in reading" % CNL)
    else:
        for acct, info in sorted(accounts.items()):
            w_cnt = info.get("waiting_exclusive")
            w_txt = str(w_cnt) if w_cnt is not None else CNL
            if info.get("expiring_status") == "MEASURED" and _is_num(info.get("expiring_unused_pts")):
                exp_txt = "%s pts before reset (%s%% left, line %s%%, %s h to reset at %s pts/h)" % (
                    _fmt_num(info["expiring_unused_pts"]),
                    _fmt_num(info["left"]),
                    _fmt_num(info["line_at_reset"]),
                    _fmt_num(info["hours_to_reset"]),
                    _fmt_num(info["rate_pct_h"]),
                )
            else:
                exp_txt = "%s (%s)" % (CNL, _strip_cnl(info.get("expiring_why") or "meter unreadable"))
            out.append("  %-14s waiting (exclusive): %s | expiring unused: %s" % (acct, w_txt, exp_txt))

    if reading.get("waits_status") == CNL:
        out.append("WAITING JOBS (%s: %s)" % (CNL, _strip_cnl(reading.get("waits_why") or "unreadable")))
    else:
        waits = reading.get("waits") or []
        out.append("WAITING JOBS (%d)" % len(waits))
        if not waits:
            out.append("  none")
        for w in waits:
            excl = w.get("exclusive_account") or "any"
            out.append(
                "  %s | age %s | exclusive: %s | reason: %s | ends when: %s"
                % (w["item"], _fmt_age(w.get("age_s")), excl, w.get("reason") or CNL, w.get("end_event") or CNL)
            )

    refreshes = reading.get("meter_refreshes") or []
    if refreshes:
        out.append("METER REFRESHES (%d)" % len(refreshes))
        for r in refreshes:
            age_part = ("%g min old" % round(float(r["age_min"]), 1)) if _is_num(r.get("age_min")) else "age unknown"
            act = "asked" if r.get("requested") else ("skipped" if r.get("skipped") else "not asked")
            status = "" if r.get("ok") is None else (", ok" if r["ok"] else ", failed")
            out.append("  %-14s %s (%s, %s%s): %s" % (
                r["account"], act, age_part, r.get("state") or "UNMEASURED", status, r.get("why") or "",
            ))
    gaps = reading.get("read_gaps") or {}
    if gaps:
        out.append("READ GAPS: " + "; ".join("%s: %s" % (k, v) for k, v in sorted(gaps.items())))
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Demand line for the account plan (advisory only).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_pass = sub.add_parser("pass", help="run one timed demand-line pass and write demand_line.json")
    p_pass.add_argument("--dry-run", action="store_true")
    p_pass.add_argument("--json", dest="as_json", action="store_true")
    p_show = sub.add_parser("show", help="print the persisted demand line")
    p_show.add_argument("--json", dest="as_json", action="store_true")
    args = ap.parse_args(argv)
    now = AP.clock()
    if args.cmd == "pass":
        reading = timed_pass(dry=args.dry_run, now=now)
        print(json.dumps(reading, indent=1) if args.as_json else format_demand(reading, now=now))
        return AP.OK
    reading = read_demand()
    if reading is None:
        print("%s: no demand line reading found at %s; repair: python3 src/RimMandrake/rimflow/demand_line.py pass" % (
            CNL, AP.plan_dir() / DEMAND_FILE))
        return AP.COULD_NOT_LOOK
    print(json.dumps(reading, indent=1) if args.as_json else format_demand(reading, now=now))
    return AP.OK


if __name__ == "__main__":
    raise SystemExit(main())
