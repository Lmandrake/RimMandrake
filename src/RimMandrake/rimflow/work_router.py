#!/usr/bin/env python3
"""Read the work router's allowance and routes, and preview placements in shadow mode."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, time as midnight, timedelta
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Utils"))

import account_plan as AP
import account_usage as AU
import augur_snapshot as AS
import codex_lane as CL
import detached_helper as DH
import fresh_reader as FR
import game_names
import list_dispatch as LD
import list_home as LH
import list_pipeline as LP
import list_shape as LS
import mod_work as MW
import model
import new_machinery_review as NMR
import order_signals
import outside_review_lander as OR
import probe_result as PR
import role_launch as RL
import waiting_starts as WS

CNL = "COULD NOT LOOK"
UNMEASURED = "UNMEASURED"
ARCH, STEVE = "Archmagi", "SteveDesktop"      # the stored names; _shown(...) is the name a person reads
_shown = game_names.show_machine
ACTIVE = ("launching", "running")
SCREEN_ROWS = 3
# budget: danger=starting long Claude work inside the hour before a planned Claude account switch loses the run when the switch stops live Claude processes; evidence=2026-12-02 switches at 12:05 PM and 12:11 PM stopped 5 and 6 Claude processes while 5 Codex and Gemini jobs ran through both; ends no work: prefers Gemini or Codex inside this lead window and falls back to Claude when neither has room
PLANNED_SWITCH_WINDOW_S = 3600


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def read_source(errors, source, fn, *args):
    try:
        answer = fn(*args)
    except (Exception, SystemExit) as exc:  # a source failure must leave the other readings visible
        answer = PR.could_not_look(f"{type(exc).__name__}: {exc}")
    if not isinstance(answer, PR.Answer):
        answer = PR.value(answer)
    if not answer.ok:
        errors[source] = str(answer)
    return answer


def read_value(errors, source, fn, *args):
    """Project readable values. The source's cause stays in errors for the page."""
    answer = read_source(errors, source, fn, *args)
    return answer.value if answer.ok else None


def object_file(path):
    with open(path, encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path} has no status object")
    return value


def day_start(at, offset=0):
    day = datetime.fromtimestamp(at, AP.TZ).date() + timedelta(days=offset)
    return datetime.combine(day, midnight.min, AP.TZ).timestamp()


def account_row(provider, reading, stale=False):
    state = reading.get("state")
    left = reading.get("left")
    return {
        "provider": provider,
        "state": "MEASURED" if state == "MEASURED" else
                 "ESTIMATE" if state == "ESTIMATE" or (stale and reading.get("last_left") is not None) else UNMEASURED,
        "stale": bool(stale),
        "left": left if not stale and number(left) else None,
        "last_left": reading.get("last_left"),
        "line": None,
        "reset": reading.get("reset"),
        "age_min": reading.get("age_min"),
        "reset_passed": bool(reading.get("reset_passed")),
        "why": reading.get("why"),
        "periods": [],
    }


def plan_env(readings, entry, at):
    def reset(account):
        value = readings.get(account, {}).get("reset")
        if number(value):
            while value <= at:
                value += AP.WEEK
            return value
        return None

    def left(account):
        row = readings.get(account, {})
        return row.get("left") if row.get("reset") is None or at < row["reset"] else None

    return AP.Env(at, left, reset, age=lambda a: readings.get(a, {}).get("age_min"),
                  entry=entry.get if entry is not None else None)


def allowance_rule(policy, account, env):
    rule = AP.rule_of(policy, account, env)
    if rule is not None:
        return rule
    # rule_of returns None when no step grants permission, including steps with unread inputs.
    for step in policy["steps"]:
        if step["use"] != account:
            continue
        dated = dict(step, when=None)
        pool = step.get("ends_at_reset_of")
        reset_unread = pool and env.reset(pool) is None and AP.stamp(step.get("ends")) is None
        if reset_unread:
            dated["ends_at_reset_of"] = None
        if not AP.step_alive(dated, env):
            continue
        condition = AP.truth(AP.parse(step["when"]), env, account) if step.get("when") else True
        if condition is False:
            continue
        if reset_unread:
            cause = f"no reset reading for {pool} to place {step['name']}"
        elif condition is None:
            cause = f"inputs to {step['name']} condition are unmeasured"
        elif AP.line_of_step(policy, step, account, env) is None:
            cause = f"no switch-in level for {account}"
        else:
            continue
        return dict(line=None, note=str(PR.could_not_look(cause)))
    return dict(line=None, note="no active plan step")


def allowance(policy, readings, entry, account, now):
    """The existing plan evaluated at its explicit step, reset-day and schedule boundaries."""
    reset = readings[account].get("reset")
    steps = [step for step in policy["steps"] if step["use"] == account]
    starts = (now, day_start(now, 1), day_start(now, 2))
    cuts = set(starts)
    # Reset and step changes on another pool can also affect a conditional step.
    cuts.update(row["reset"] for row in readings.values() if number(row.get("reset")))
    reset_day = policy["numbers"]["reset_day"]
    if reset is not None and account in reset_day["accounts"]:
        cuts.add(reset - reset_day["hours"] * 3600)
    for step in steps:
        cuts.update(t for key in ("from", "ends") if (t := AP.stamp(step.get(key))) is not None)
        end_pool = step.get("ends_at_reset_of")
        began = AP.stamp(step.get("from"))
        if end_pool and began is not None:
            end = plan_env(readings, entry, now).first_reset_after(end_pool, began)
            if end is not None:
                cuts.add(end)
        for at in (now, reset):
            if at is None or at >= starts[-1]:
                continue
            rule = AP.line_of_step(policy, step, account, plan_env(readings, entry, at))
            schedule = rule.get("schedule") if rule is not None else None
            if schedule:
                cuts.update(p["at"] for p in schedule["points"] if not p["outside"])

    days = []
    for start, end in zip(starts, starts[1:]):
        boundaries = sorted(t for t in cuts if start <= t <= end)
        periods = []
        for lo, hi in zip(boundaries, boundaries[1:]):
            env = plan_env(readings, entry, lo + min(0.001, (hi - lo) / 2))
            rule = allowance_rule(policy, account, env)
            last = allowance_rule(policy, account, plan_env(readings, entry, hi - min(0.001, (hi - lo) / 2)))
            line, line_end = rule["line"], last["line"]
            await_meter = reset is not None and lo >= reset
            left = env.left(account)
            room = round(max(0, left - line), 2) if number(left) and number(line) else None
            period = dict(start=lo, end=hi, line=line, line_end=line_end, room_pts=room, await_meter=await_meter,
                          step=rule.get("step"), conditional=lo > now and room is not None,
                          note=rule.get("note"), end_note=last.get("note"))
            if (periods and periods[-1]["line"] == periods[-1]["line_end"] == line == line_end
                    and all(periods[-1][k] == period[k] for k in ("step", "await_meter", "note", "end_note"))):
                periods[-1]["end"] = hi
            else:
                periods.append(period)
        days.append(periods)
    return days


def _augur_claude_readings(now):
    rows = AS.read_accounts(now=now)
    if not rows:
        return None
    out = {}
    for name, r in rows.items():
        left = r.get("left_pct")
        rec = {
            "account": name,
            "source": r.get("source") or "MEASURED",
            "measured_at": AU.iso(r["measured_at"]) if number(r.get("measured_at")) else None,
            "machine": r.get("measured_on"),
            "week_pct_used": round(100.0 - left, 1) if number(left) else None,
            "week_resets_at": AU.iso(r["resets_at"]) if number(r.get("resets_at")) else None,
        }
        if number(r.get("fable_left_pct")):
            rec["other_weeks"] = {"Fable": {"pct_used": round(100.0 - r["fable_left_pct"], 1)}}
        out[name] = AU.derive_record(rec, now)
    return out


def claude_readings(now):
    # Use the meter's row reader after checking the publication it normally defaults.
    # When local latest.json is absent (e.g. a peer host), fall back to fresh Augur `fleet.accounts`.
    path = AU.DATA_DIR / "latest.json"
    try:
        published = object_file(path)
    except FileNotFoundError:
        aug = _augur_claude_readings(now)
        if aug is not None:
            return aug
        raise
    rows = published.get("accounts")
    if not isinstance(rows, dict):
        raise ValueError(f"{path} has no account readings map")
    return {name: AU.derive_record(row, now) for name, row in rows.items()}


def codex_reading(now):
    # Prefer fresh Augur `fleet.codex` (live app-server / rollout) before reading local frame.json.
    aug = AS.read_codex(now=now)
    if aug is not None:
        age_min = round(max(0.0, (now - aug["measured_at"]) / 60.0), 1) if number(aug.get("measured_at")) else None
        reset = aug.get("resets_at")
        left = aug["left_pct"]
        if number(reset) and reset <= now:
            while reset <= now:
                reset += AP.WEEK
            return {
                "left": None, "ok": False, "state": "RESET PASSED", "reset": reset, "reset_passed": True,
                "age_min": age_min, "last_left": None,
                "why": "the recorded Codex window reset; awaiting a fresh meter",
                "reset_approximate": True, "source": "augur",
            }, False
        return {
            "left": left, "ok": True, "state": "MEASURED", "reset": reset, "reset_passed": False,
            "age_min": age_min, "last_left": left, "why": "",
            "reset_approximate": number(reset), "source": "augur",
        }, False

    # gather(slow=True) writes this frame, and the direct rollout reader writes a cache.
    path = AP.plan_dir() / "frame.json"
    frame = object_file(path)
    reading, at = frame.get("codex"), frame.get("at")
    if not isinstance(reading, dict) or not number(at):
        raise ValueError(f"{path} has no timed Codex reading")
    reading = dict(reading)
    age = reading.get("age_min")
    if number(age):
        age = reading["age_min"] = round(age + (now - at) / 60, 1)
    reset = reading.get("reset")
    stale = reading.get("state") == "ESTIMATE" or not 0 <= now - at <= AP.NOTICE_FRESH_S
    if not stale and reading.get("state") == "MEASURED":
        # A fresh publication may carry a sample close to the meter's own expiry.
        # Read the same setting as the meter without its last-good cache write.
        import ops_watch

        rules = json.loads(ops_watch.rules_path().read_text(encoding="utf-8"))
        limit = rules.get("codex", {}).get("stale_h", 6)
        if not number(limit) or limit <= 0:
            raise ValueError("Codex meter stale_h must be a positive number")
        stale = not number(age) or not 0 <= age <= limit * 60
        if stale:
            reading["why"] = "the Codex meter sample has expired or its age could not be read"
    if stale or not reading.get("ok") or (number(reset) and reset <= now):
        reading.update(left=None, ok=False)
    if number(reset) and reset <= now:
        while reset <= now:
            reset += AP.WEEK
        reading.update(state="RESET PASSED", reset_passed=True, last_left=None, reset=reset,
                       why="the recorded Codex window reset; awaiting a fresh meter")
    reading["reset_approximate"] = number(reset)
    return reading, stale


def agy_readings(now, snapshot_path=None):
    from gemini_lane import read_augur_pools

    return read_augur_pools(now, snapshot_path=snapshot_path)


def antigravity_reading(now, pool=None, *, rows=...):
    """Read fresh Antigravity quota for one pool (`agy` or `agy claude+gpt`) from Augur `fleet.antigravity`."""
    from gemini_lane import AUGUR_POOL_MAP, POOL

    target = pool or POOL
    rows = AS.read_antigravity(now=now) if rows is ... else rows
    if not rows:
        return None
    pool_rows = [r for r in rows if AUGUR_POOL_MAP.get(r["pool"].lower()) == target]
    if not pool_rows:
        return None
    # Pick the binding window (lowest left_pct; break ties in favor of Weekly).
    row = min(pool_rows, key=lambda r: (r["left_pct"], 0 if "week" in r["window"].lower() else 1))
    reset = row.get("resets_at")
    age_min = round(max(0.0, (now - row["measured_at"]) / 60.0), 1) if number(row.get("measured_at")) else None
    passed = number(reset) and reset <= now
    left = None if passed else row["left_pct"]
    short = next((r for r in pool_rows if r["window"].lower() in ("five hour", "5h")), None)
    short_reset = short.get("resets_at") if short else None
    short_closed = (short_reset if short and number(short.get("left_pct")) and short["left_pct"] <= 0
                    and number(short_reset) and short_reset > now else None)
    return {
        "left": left, "ok": not passed,
        "state": "RESET PASSED" if passed else "MEASURED",
        "reset": reset, "reset_passed": passed,
        "age_min": age_min, "last_left": None if passed else row["left_pct"],
        "why": "the recorded Antigravity window reset; awaiting a fresh meter" if passed else "",
        "source": "augur",
        "session": {
            "pct_left": short.get("left_pct") if short else None,
            "resets_at": AP.iso(short_reset) if number(short_reset) else None,
            "closed_until": short_closed,
        },
    }


def account_rows(policy, frame, raw, codex, stale, now, errors, agy=None, *, periods=True):
    names = AP.claude_accounts(policy) if policy else AP.claude_accounts(AP.first_plan())
    meters = {name: AP.reading(raw.get(name) if raw is not None else None, now) for name in names}
    meters["codex"] = codex
    accounts = {}
    # The account plan only supplies entry levels for steps with a switch-in reserve.
    entry = frame.get("entry") if frame is not None else None
    for name, reading in meters.items():
        is_codex = name == "codex"
        source = raw.get(name) if raw is not None else None
        sample = stale if is_codex else source is not None and source.get("stale", False)
        row = account_row("Codex" if is_codex else "Claude", reading, sample)
        if is_codex and "Codex meter" in errors:
            row["why"] = errors["Codex meter"]
        elif is_codex:
            row["reset_approximate"] = reading.get("reset_approximate", False)
        elif not is_codex:
            if "Claude meter" in errors:
                row["why"] = errors["Claude meter"]
            row["session"] = {key: source.get(f"session_{key}") if source is not None else None
                              for key in ("pct_left", "resets_at")}
            row["session"]["closed_until"] = AP.closed_short_window(source, now)
            row["model_weeks"] = source.get("model_weeks") if source is not None else None
        if policy and name in policy["accounts"]:
            rule = allowance_rule(policy, name, plan_env(meters, entry, now))
            row.update(line=rule.get("line"), step=rule.get("step"), line_note=rule.get("note"),
                       periods=allowance(policy, meters, entry, name, now) if periods else [])
        accounts[name] = row
    from gemini_lane import CLAUDE_POOL, POOL, account as agy_budget

    augur_rows = (read_value(errors, "Antigravity meter", lambda: AS.read_antigravity(now=now))
                  if agy is None and "Antigravity meter" not in errors else None)
    for pool_name, label in ((POOL, "Gemini"), (CLAUDE_POOL, "Claude")):
        policy_row = agy_budget(pool_name)
        source = (agy or {}).get(pool_name)
        if source is None and agy is None:
            aug_row = antigravity_reading(now, pool=pool_name, rows=augur_rows)
            if aug_row is not None:
                row = dict(account_row(label, aug_row, False),
                           budget_basis=policy_row["budget_basis"], hosts=policy_row["hosts"])
                row["session"] = aug_row["session"]
                if policy and pool_name in policy["accounts"]:
                    meters[pool_name] = aug_row
                    rule = allowance_rule(policy, pool_name, plan_env(meters, entry, now))
                    row.update(line=rule.get("line"), step=rule.get("step"), line_note=rule.get("note"),
                               periods=allowance(policy, meters, entry, pool_name, now) if periods else [])
                accounts[pool_name] = row
                continue
        if source is None and raw is not None:
            source = raw.get(pool_name)
        reading = AP.reading(source, now)
        stale_pool = source is not None and source.get("stale", False)
        row = dict(account_row(label, reading, stale_pool),
                   budget_basis=policy_row["budget_basis"], hosts=policy_row["hosts"])
        row["session"] = {key: source.get(f"session_{key}") if source is not None else None
                          for key in ("pct_left", "resets_at")}
        row["session"]["closed_until"] = AP.closed_short_window(source, now)
        if source is None:
            row["why"] = errors.get("Antigravity meter") or errors.get("Claude meter", "no Antigravity quota reading")
        if policy and pool_name in policy["accounts"]:
            meters[pool_name] = dict(reading, left=None) if stale_pool else reading
            rule = allowance_rule(policy, pool_name, plan_env(meters, entry, now))
            row.update(line=rule.get("line"), step=rule.get("step"), line_note=rule.get("note"),
                       periods=allowance(policy, meters, entry, pool_name, now) if periods else [])
        accounts[pool_name] = row
    return accounts


def gemini_account():
    # The sign-in marker is evidence from disk. Leave credentials unopened and the CLI unstarted.
    marker = Path.home() / ".gemini/antigravity-cli/antigravity-oauth-token"
    try:
        marker.stat()
    except FileNotFoundError:
        # Without the marker there is no local sign-in evidence for this route.
        return PR.empty()
    # systemd's user PATH lacks ~/.local/bin: a unit there read "Gemini sign-in evidence is missing" while Gemini jobs
    # ran beside it (2026-12-12 and 2026-12-13). agy_transport.local_agy looks on the PATH, then in ~/.local/bin.
    import agy_transport
    return PR.value("agy") if agy_transport.local_agy() else PR.empty()


def claude_pause_of(cfg):
    """-> why the ticket lane starts no Claude run (list_dispatch `claude_pause` on, or unreadable), else None. The plan
    reads the lane's own text (list_dispatch.claude_pause_reason), so a plan row and the lane give one wait."""
    if not isinstance(cfg, dict):
        return None
    return LD.claude_pause_reason(cfg)


def planned_claude_switch(policy, frame, now=None):
    """-> {at, from, to, why, source} for the next planned Claude account switch from the account plan, or None.

    Reads account_plan.decide (active holds return None; an executing, draining, in-flight or pending switch returns
    at=now) and account_plan.week_ahead (first forecasted switch event). Returns None when the plan or burn rate
    cannot place a switch, so the router never invents a switch time."""
    if not policy or not isinstance(frame, dict):
        return None
    at = frame.get("now") if now is None else now
    if not number(at):
        return None
    live = frame.get("live")
    if not live or live not in AP.claude_accounts(policy):
        return None
    dec = AP.decide(policy, frame, polled=True)
    do = dec.get("do")
    if do in ("passive", "skip"):
        return None
    from_acct = dec.get("account") or live
    if do == "switch" or dec.get("drain_of") == "switch" or (do == "hold" and dec.get("to")):
        return {"at": at, "from": from_acct, "to": dec.get("to"), "why": dec.get("why") or "planned switch",
                "source": "decide"}
    pending = dec.get("pending")
    if isinstance(pending, dict) and pending.get("to"):
        return {"at": at, "from": from_acct, "to": pending.get("to"),
                "why": pending.get("why") or "pending switch", "source": "decide"}
    stay = dec.get("week")
    if stay is None:
        stay = AP.week_ahead(policy, frame)
    for ev in (stay or {}).get("events") or ():
        if ev.get("kind") == "switch" and number(ev.get("at")) and ev["at"] >= at:
            return {"at": ev["at"], "from": ev.get("from") or from_acct, "to": ev.get("to"),
                    "why": ev.get("why") or "its step is finished", "source": "week_ahead"}
    return None


def _gemini_max_live():
    import control_settings as CS
    return CS.setting("ticket_lane.gemini_max_live")


def _gemini_desktop_max_live():
    import control_settings as CS
    return CS.setting("ticket_lane.gemini_desktop_max_live")


def _gemini_guardian_max_live():
    import control_settings as CS
    return CS.setting("ticket_lane.gemini_guardian_max_live")


def machines_of(dispatch, cfg, frame, policy, now, errors, *, loads_only=False, state=...):
    import machine_line as ML
    from gemini_lane import WORK_DESKTOP, desktop_room
    from test_process import under_test
    from whole_jobs import read_room, room_refusal

    machines = {}
    published = (dispatch or {}).get("machines") or {}
    arch_load = LD.load_now()
    steve_load = None if under_test() else LD.host_load(STEVE)
    if loads_only:
        for name in (ARCH, STEVE):
            row = published.get(name) or {}
            reading = arch_load if name == ARCH else steve_load
            if reading is not None:
                load = reading.value if name == ARCH and reading.ok else (reading.value.get("load") if reading.ok else None)
                cores = (row.get("cores") or os.cpu_count()) if name == ARCH else (reading.value.get("cores") if reading.ok else None)
                if not reading.ok:
                    errors[f"{name} load"] = f"{CNL}: {reading.cause}"
            else:
                cx = row.get("codex") or {}
                load = row.get("load") if number(row.get("load")) else cx.get("load")
                cores = row.get("cores") or cx.get("cores")
            line, _, _ = ML.line_of(cores, cfg or {})
            machines[name] = dict(load=load, load_line=line if number(line) else row.get("machine_line"),
                                  live=row.get("live"), gate=row.get("gate"), load_why=row.get("load_why"))
        return machines
    local = {"account": frame.get("live"), "at": now} if frame is not None else None
    remote = read_value(errors, f"{STEVE} account notice", object_file,
                        AP.plan_dir() / "machine.stevedesktop.json")
    gemini = read_source(errors, f"{ARCH} Gemini sign-in", gemini_account)
    for host, notice in ((ARCH, local), (STEVE, remote)):
        row = published.get(host) or {}
        # With the ticket lane switched off the tick reads no host's launch room (list_dispatch.host_facts_unread) and
        # publishes it unread. A route still needs the room: a hand launch pinned to the host was refused "gate not
        # read" and the host stood idle (2026-12-11). Such a row is read from the host here; a row that is unread for
        # another cause stays unread.
        # Room is published before inline starts; the older ticket rows retain their own date until tick end.
        slots_at = (dispatch or {}).get("machines_at", (dispatch or {}).get("at"))
        recent = number(slots_at) and now - slots_at <= AP.NOTICE_FRESH_S
        lane_off = row.get("gate") is None and LD.ROOM_NOT_READ in str(row.get("gate_why") or "")
        # A tick that starts many runs ends long after it read each host's room, so its reading lands stale and the
        # next one too: on 2026-12-12 a tick of 21.5 min refused every hand launch "Claude slot reading is stale" for
        # over 40 min while the host had a free slot. Such a row of a remote host is read from the host here as well,
        # and the reading is then as old as this read; a read that fails leaves the row stale. This machine's own row
        # is counted again from its run records (2026-12-24: 15.5 min of queued launches ran before the tick's reading).
        long_tick = not recent and number(slots_at) and isinstance(row, dict) and bool(row)
        if host != ARCH and (lane_off or long_tick):
            source = f"{host} launch room (the ticket lane is off)" if lane_off \
                else f"{host} launch room (the tick's reading is stale)"
            fresh = read_value(errors, source, LD.host_facts,
                               dict(cfg or {}, hosts={host: ((cfg or {}).get("hosts") or {}).get(host) or {}}),
                               {host: row.get("live") or 0})
            if isinstance((fresh or {}).get(host), dict):
                row = dict(row, **fresh[host])
                if long_tick and not lane_off:
                    recent, slots_at = True, now
        elif long_tick:
            own = read_value(errors, f"{host} live runs (the tick's reading is stale)", LD.own_live_now,
                             row.get("slot_items"), slots_at)
            if number(own):
                row, recent, slots_at = dict(row, live=own), True, now
        live, limit = row.get("live"), row.get("max_live")
        free = max(0, limit - live) if number(live) and number(limit) else None
        slot_free = free
        if number(row.get("pool_more")) and free is not None:
            free = min(free, row["pool_more"])
        # the-refusal-names-the-disk: slots stand free but the disk floor holds no clone; the wait says the disk
        pool_wait = (row.get("pool_why") or "disk floor: no room for another clone") \
            if (number(slot_free) and slot_free > 0 and free == 0) else None
        notice_source = "Account plan facts" if host == ARCH else f"{STEVE} account notice"
        notice_gap = errors.get(notice_source)
        account = notice.get("account") if notice is not None else None
        if notice is not None and (not account or notice.get("could_not_look")):
            cause = frame.get("live_why") if host == ARCH else notice.get("message")
            errors[f"{host} account"] = f"{CNL}: {cause or 'no live account was reported'}"
            account = None
        if free is None:
            errors[f"{host} slots"] = f"{CNL}: the dispatcher published no live count or slot limit"
        if host == ARCH:
            load = arch_load.value if arch_load.ok else row.get("load")
            if not number(load):
                load = None
                errors[f"{host} load"] = f"{CNL}: {arch_load.cause}"
            cores = row.get("cores") or os.cpu_count()
            over, why, blind = LD.machine_load(cfg or {}, load, cores)
            load_open = None if blind or cfg is None or load is None else not over
            decision = (read_value(errors, f"{host} account gate", AP.can_use, policy, frame, account)
                        if policy and account else None)
            verdict, gate_why = decision if decision is not None else (None, notice_gap)
            gate = None if verdict in (None, AP.COULD_NOT_LOOK) else verdict == AP.OK
        else:
            cx = row.get("codex") or {}
            if steve_load is not None:
                if steve_load.ok:
                    load = steve_load.value.get("load")
                    cores = steve_load.value.get("cores")
                else:
                    load, cores = None, None
                if not number(load):
                    load = None
                    errors[f"{host} load"] = f"{CNL}: {steve_load.cause}"
            else:
                load = row.get("load") if number(row.get("load")) else (cx.get("load") if number(cx.get("load")) else None)
                rcores = row.get("cores")
                cores = rcores if type(rcores) is int and rcores > 0 else cx.get("cores")
                if not number(load):
                    load = None
                    reason = row.get("load_why") or "the dispatcher publishes no remote load"
                    errors[f"{host} load"] = f"{CNL}: {reason}"
            over, why, blind = LD.machine_load(cfg or {}, load, cores)
            load_open = None if blind or load is None else not over
            refusal = AP.notice_refusal(notice, now)
            gate_why = notice_gap or refusal or row.get("gate_why")
            gate = (False if refusal else row.get("gate")) if AP.fresh_record(notice, now) else None
        computed_line, _, _ = ML.line_of(cores, cfg or {})
        load_line = computed_line if number(computed_line) else (row.get("machine_line") if number(row.get("machine_line")) else None)
        if gate is None and not notice_gap:
            errors.setdefault(f"{host} account gate", f"{CNL}: {gate_why or 'no current plan decision'}")
        machines[host] = dict(live_account=account, account_at=LP.epoch(notice.get("at")) if notice is not None else None, load=load,
                              load_line=load_line, load_open=load_open, load_why=why,
                              live=live, free_slots=free, slots_at=slots_at, slots_stale=not recent,
                              account_stale=host == STEVE and not AP.fresh_record(notice, now),
                              gate=gate, gate_why=gate_why, codex=row.get("codex"),
                              gemini_account=gemini.value if host == ARCH and gemini.kind == "value" else None,
                              claude_pause=claude_pause_of(cfg), pool_wait=pool_wait,
                              pool_more_mod=row.get("pool_more_mod"), pool_why_mod=row.get("pool_why_mod"))
    if not under_test():        # the accounts whose login here can carry a run of their own (_model_account)
        import account_route as AR
        machines[ARCH]["vaults"] = read_value(errors, f"{ARCH} account vaults",
                                              lambda: [a for a in AR.registry() if AR.usable(a)])
    room = desktop_room(LD.REPO, now)
    wait = room_refusal(cfg or {}, room)
    # Each machine's Gemini slots, as the lane counts them (codex_lane.plan): a sent Gemini job holds a slot of the
    # machine it runs on. Archmagi's sign-in and load alone said "room" while its 4 slots were full (2026-12-07).
    import control_settings as CS
    lane = read_value(errors, "Codex lane", CL.saved_status) if state is ... else state
    if lane is not None:
        landed = read_value(errors, "Work Desktop landed jobs", CL.desktop_landed)
        if landed is None:      # unread: its cause is in errors, and every sent job counts against its machine
            landed = {}
        arch_held, desk_held = CL.gemini_slots_held(lane.get("items") or {}, landed)
        for name, held, most in (
                (ARCH, arch_held, _gemini_max_live()),
                (WORK_DESKTOP, desk_held,
                 _gemini_desktop_max_live())):
            if held >= most:
                full = f"its {most} Gemini slots are full"
                if name == ARCH:
                    machines[ARCH]["gemini_why"] = full
                else:
                    wait = wait or full
    desktop_line, _, _ = ML.line_of(room.get("cores"), cfg or {})
    machines[WORK_DESKTOP] = dict(load=room.get("load"), load_line=desktop_line, load_open=not wait, gemini_why=wait,
                                  gemini_account=None if wait else "agy")
    if not under_test():
        steve = read_value(errors, f"{STEVE} Gemini room", read_room, STEVE, "gemini")
        if steve is not None:
            why = room_refusal(cfg or {}, steve)
            most = _gemini_guardian_max_live()
            if not why and lane is not None and CL.gemini_guardian_held(lane.get("items")) >= most:
                why = f"its {most} Gemini slots are full"
            machines[STEVE].update(gemini_why=why, gemini_load_open=not why,
                                   gemini_account=None if why else "agy")
        else:
            machines[STEVE]["gemini_why"] = errors[f"{STEVE} Gemini room"]
    return machines


def _machine_reachable(name, host, reachable=None):
    """-> True when machine `name` is known to be reachable in a router snapshot, False when unreachable."""
    if reachable is not None and name in reachable:
        return bool(reachable[name])
    if name == ARCH:
        return True
    if name == STEVE:
        return host.get("live") is not None or host.get("gate") is not None
    return False


def machine_load_check(snapshot, *, reachable=None):
    """-> list of failure lines for reachable machines lacking a finite numeric load or load_line.
    Empty list when every reachable machine carries both readings (even when over its line)."""
    machines = (snapshot or {}).get("machines") or {}
    errors = (snapshot or {}).get("errors") or {}
    failures = []
    for name in (ARCH, STEVE):
        if name not in machines:
            if name == ARCH or (reachable is not None and reachable.get(name)):
                failures.append(f"{_shown(name)}: machine row is missing from router snapshot")
            continue
        host = machines[name] or {}
        if not _machine_reachable(name, host, reachable=reachable):
            continue
        missing = [k for k in ("load", "load_line") if not number(host.get(k))]
        if missing:
            cause = errors.get(f"{name} load") or host.get("load_why") or "no cause recorded"
            failures.append(f"{_shown(name)}: reachable machine has no {', '.join(missing)} reading ({cause})")
    return failures


def _probe_remote_reachable(host, runner=subprocess.run):
    """-> probe_result: value(True) when `host` answers ssh echo up, could_not_look(cause) otherwise."""
    import run_host
    target = run_host.door(host)
    if not target:
        return PR.could_not_look(f"no ssh door for {_shown(host)}")
    try:
        r = runner(run_host._ssh(target, "echo up"), stdin=subprocess.DEVNULL,
                   capture_output=True, text=True,
                   # budget: danger=a hung ssh to the other machine holds the router's reachability probe; evidence=none of a hang; longest=0.4s (3 runs of ssh echo up, SteveDesktop to Archmagi, 2026-12-10: 0.31 to 0.33 s)
                   timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        return PR.could_not_look(f"ssh {_shown(host)}: {type(exc).__name__}: {exc}")
    if r.returncode == 0 and (r.stdout or "").strip() == "up":
        return PR.value(True)
    detail = ((r.stderr or "") + (r.stdout or "")).strip()
    return PR.could_not_look(f"ssh {_shown(host)} exited {r.returncode}{': ' + detail if detail else ''}")


def workshop_host(provider, cfg, facts, offer, placed=None, exclude=None):
    """The applied tick's machine decision for a ready, unclaimed Workshop offer. A machine the user closed to new
    launches (machine_closed.py) is left out of the hosts, so the offer places on Archmagi."""
    closed = _closed_machines({})
    if closed and cfg.get("hosts"):
        cfg = dict(cfg, hosts={name: room for name, room in cfg["hosts"].items() if name not in closed})
    if provider == "claude":
        if exclude:
            cfg = dict(cfg, hosts={name: room for name, room in (cfg.get("hosts") or {}).items() if name != exclude})
        return LD.host_first(cfg, facts.get("hosts"), placed or {}, offer)
    from codex_host import place

    return place(cfg, facts.get("hosts"), offer, {"load": facts.get("load"), "cores": facts.get("cores")}, placed)


def codex_lane(state, cfg):
    if state is None:
        return None
    records = state.get("items") or {}
    options = CL.lane_cfg(cfg or {})
    sent = Counter(row.get("kind") or "build" for row in records.values() if row.get("state") == "sent")
    slots = None if cfg is None else {
        kind: max(0, int(options.get(key, 2)) - sent[kind]) if options.get("enabled") else 0
        for kind, key in (("build", "max_live"), ("review", "max_live_reviews"))
    }
    return dict(states=dict(Counter(r.get("state") or UNMEASURED for r in records.values())),
                tickets={i: {k: r.get(k) for k in ("state", "kind", "why")} for i, r in records.items()},
                slots=slots, last=state.get("last"))


def claude_lane(status):
    if status.get("partial") or not isinstance(status.get("items"), dict):
        raise ValueError("no full Workshop ticket status")
    rows = [r for r in status["items"].values() if not (r.get("decision") or "").startswith("codex")]
    return dict(at=status.get("at"), ready=sum(r.get("decision") in LD.READY_ROWS or r.get("stage") == "ready" for r in rows),
                running=sum(r.get("decision") in ("live", "launched", "in_bundle") for r in rows))


def codex_ordered(text):
    direct = r"(?:\b(?:run|runs|use|send|route|assign)\b.{0,70}\b(?:in|on|to|with|using)\s+Codex\b|\buse\s+Codex\b)"
    for line in (text or "").splitlines():
        line = re.sub(r"[*`_]", "", line)
        if re.search(r"^\s*(?:[-#]+\s*)?(?:owner(?:'s)?\s+)?(?:order|provider)\s*:\s*(?:Codex\b|" + direct + ")",
                     line, re.I) or re.search(r"^\s*(?:[-#]+\s*)?(?:please\s+)?(?:" + direct + r")|^\s*Codex[- ]only\b",
                                              line, re.I):
            return True
    return False


def ticket_order(it):
    prose = order_signals.prose_text(it.id, model)
    read_only = re.search(r"^(?:[-#*]+\s*)?(?:Work|Mode|Work kind)\s*:\s*read[- ]only\b", prose, re.I | re.M)
    provider = getattr(it, "provider", None)
    return provider == "codex" if provider else codex_ordered(it.title) or codex_ordered(prose), bool(read_only)


def outside_tickets(items):
    return sorted(i for i, it in items.items() if it.state not in LH.CLOSED and (FR.is_reader(it) or NMR.is_review(it)))


def offer_rows(items, status, state, cfg, now, errors):
    lane = status["items"]
    # Use the Workshop's ready rows as the evidence of readiness, then its existing offer filter for blocks and mods.
    candidates = {i: r for i, r in lane.items() if i in items and
                  (r.get("decision") in LD.READY_ROWS or r.get("stage") == "ready"
                   or r.get("decision") in ("ordered", "codex_order_waits"))}
    mods = MW.mods()
    offered = LH.offer(items, candidates, mods, now=now, any_provider=True)
    codex_records = (state or {}).get("items") or {}
    held_by_bundle = {}
    for lead_id, rec in codex_records.items():
        if rec.get("state") in ("queued", "sent", "built", "landing", "unknown"):
            for m in (rec.get("request") or {}).get("bundle_members") or rec.get("bundle_members") or ():
                if m != lead_id:
                    held_by_bundle[m] = lead_id
    rx = CL.check_rx(cfg or {})
    # the Work Desktop's open takes, read as the lane reads them; unread (None, named in errors), the lane holds none,
    # so neither does the plan
    takes = read_value(errors, "Work Desktop takes", CL.desktop_takes)
    import work_bundle as WB
    rows = []
    unread_orders = {}
    for iid in offered["offer"]:
        rec, view = codex_records.get(iid) or {}, candidates[iid]
        if (iid in held_by_bundle or rec.get("state") in ("queued", "sent", "built", "landing", "unknown")
                or view.get("decision") in ("codex_sent", "codex_live", "launched")):
            continue
        it = items[iid]
        decision = read_value(unread_orders, iid, ticket_order, it)
        order, read_only = decision if decision is not None else (None, False)
        facts = dict(title=it.title, effect=it.effect, provider=getattr(it, "provider", None),
                     verdict=LP.lane_verdict(view.get("decision"), bool(it.effect)),
                     needs=it.needs, home=(it.home or {}).get("home"), group=(it.home or {}).get("group"))
        kind = CL.kind_of(facts)
        test_proven, _ = CL.eligible(facts, rx, now)
        route_info = LS.first_route((getattr(it, "shape", None) or {}).get("parts"))
        blind_judge = bool(view.get("judge") or view.get("decision") == "judge"
                           or (route_info or {}).get("who") == "judge")
        mwd = MW.reading(it, mods, model.ITEMS)
        sys_name = WB.system_of(it, lambda _x, m=mwd: m, items)
        offer = dict(item=iid, mod=mwd.get("mod"), kind="review" if NMR.is_review(it) else
                     "repair" if facts.get("verdict") == "fails" else "build", codex_only=order, provider_order=getattr(it, "provider", None),
                     provider_user=bool(getattr(it, "provider_user", False)),
                     model=view.get("model"), blind_judge=blind_judge, art=CL.graphics(facts),
                     audio=_is_audio_job(facts), effect=it.effect,
                     has_check=bool(it.effect), home=(it.home or {}).get("home"),
                     picture=CL.picture_product(dict(title=it.title)), test_proven=test_proven,
                     codex_kind=kind, needs=it.needs, is_review=bool(NMR.is_review(it)),
                     read_only=read_only or FR.is_reader(it) or NMR.is_review(it) or iid.startswith(OR.TICKET_PREFIX),
                     host_no=view.get("host_no") or {})
        if str(it.effect or "").startswith("cmd:python3 src/RimMandrake/rimflow/visit_fix_reads.py holds "):
            offer.update(kind="fresh_reader", fresh_reader=True, blind=True, blind_judge=True, paperwork=True,
                         impact={"mod_stage": mwd.get("mod") or "visit fix"})
        if sys_name:
            offer["system"] = sys_name
        if view.get("reserved"):
            offer["reserved"] = view["reserved"]
        if LD.climb_enabled(cfg):
            if rec.get("routes_tried"):
                offer["routes_tried"] = list(rec["routes_tried"])
            if isinstance(rec.get("climb"), dict):
                offer["climb"] = dict(rec["climb"])
        hold = LD.lane_hold(iid, it, takes)
        if hold:
            offer["lane_hold"] = hold       # the lanes' own gate holds it: the plan shows the lane's wait
        if view.get("decision"):
            offer["lane_decision"] = view["decision"]   # reserve_work: a row the lane refuses is not ready work
        rows.append(offer)
    if unread_orders:
        errors["Ticket orders"] = f"{CNL}: {len(unread_orders)} unread, including {next(iter(unread_orders.values()))}"
    if offered["blind"]:
        errors["Ticket homes"] = f"{CNL}: {len(offered['blind'])} unread, including {next(iter(offered['blind'].values()))}"
    return rows


BLIND_JUDGE_ROLES = frozenset(("judge", "blind_judge", "art_judge", "coverage_judge", "examiner", "challenger"))
AUDIO_RX = re.compile(
    r"\b(?:listen(?:s|ing)?\s+to\s+audio|audio\s+(?:listen|judge|review|eval|check)|sound\s+eval)\b",
    re.I,
)


def _is_blind_judge(offer):
    if offer.get("blind_judge") or offer.get("judge") or offer.get("blind") or offer.get("fresh_reader"):
        return True
    role = str(offer.get("role") or "").strip().lower().replace("-", "_")
    return role in BLIND_JUDGE_ROLES


def _is_art_job(offer):
    return bool(offer.get("picture") or offer.get("art") or offer.get("graphics")
                or str(offer.get("home") or "").startswith("game:art"))


def _is_audio_job(offer):
    return bool(offer.get("audio") or offer.get("listens_to_audio")
                or str(offer.get("home") or "").startswith("game:audio")
                or str(offer.get("job_kind") or offer.get("kind") or "").strip().lower() == "audio"
                or AUDIO_RX.search(str(offer.get("title") or ""))
                or AUDIO_RX.search(str(offer.get("effect") or "")))


def _is_reserved(offer):
    return bool(offer.get("reserved") or offer.get("reservation"))


def default_reservations():
    """Shipped provider reservations (graphics->codex, audio->gemini) from control_settings."""
    import control_settings as CS
    return [dict(r) for r in CS.DEFAULT_ROUTER_RESERVATIONS]


def active_reservations(snapshot=None, *, p=None):
    """Read provider reservations with evidence from the snapshot or control store (`router.reservations`)."""
    if snapshot is not None and "reservations" in snapshot:
        return [dict(r) for r in (snapshot.get("reservations") or ()) if isinstance(r, dict)]
    import control_settings as CS
    # A missing or unreadable setting raises (CS.SettingMissing, CS.SettingUnreadable): no reader falls back to a default
    # (selftest_settings_legacy_readers). The router's snapshot carries the reservations it read, so plan() never gets here.
    rows = CS.setting("router.reservations", p=p)
    if not isinstance(rows, list):
        return default_reservations()
    return [dict(r) for r in rows if isinstance(r, dict)]


def format_reservation(res):
    """Format a reservation record with its provider, evidence and date for waits and refusals."""
    job = res.get("job") or "reserved"
    prov = res.get("provider") or "unknown"
    ev = res.get("evidence") or "no evidence recorded"
    dt = str(res.get("date") or "").strip()
    suffix = f"; {dt}" if dt else ""
    return f"reservation {job} -> {prov} ({ev}{suffix})"


def reservation_for(offer, reservations=None):
    """-> {job, provider, evidence, date} when `offer` matches an active reservation, else None."""
    rows = default_reservations() if reservations is None else reservations
    by_job = {str(r.get("job") or "").strip().lower(): r
              for r in (rows or ()) if isinstance(r, dict) and r.get("provider")}
    explicit = offer.get("reservation")
    if isinstance(explicit, dict) and explicit.get("provider"):
        return {
            "job": str(explicit.get("job") or "reserved").strip(),
            "provider": str(explicit["provider"]).strip().lower(),
            "evidence": str(explicit.get("evidence") or "ticket reservation record").strip(),
            "date": str(explicit.get("date") or "").strip(),
        }
    if _is_art_job(offer) and "graphics" in by_job:
        return dict(by_job["graphics"])
    if _is_audio_job(offer) and "audio" in by_job:
        return dict(by_job["audio"])
    for key in ("reserved_job", "job_class", "role"):
        val = str(offer.get(key) or "").strip().lower()
        if val and val in by_job:
            return dict(by_job[val])
    raw = offer.get("reserved")
    if isinstance(raw, str) and raw.strip():
        low = raw.strip().lower()
        if low in by_job:
            return dict(by_job[low])
        if low in ("claude", "codex", "gemini"):
            return {
                "job": str(offer.get("reserved_job") or "reserved").strip(),
                "provider": low,
                "evidence": str(offer.get("reservation_evidence") or f"ticket reserved to {low}").strip(),
                "date": str(offer.get("reservation_date") or "").strip(),
            }
    return None


def first_choice_model(offer, cfg=None):
    """First-choice Claude model for `offer`: matches list_dispatch.pick_model without changing today's decision."""
    if offer.get("after_gemini") or offer.get("is_review") or _is_blind_judge(offer):
        return "opus"
    if offer.get("effect") is not None:
        model_name, _ = LD.pick_model(cfg or {}, offer.get("effect"))
        return model_name
    if offer.get("test_proven"):
        return "sonnet"
    return "opus"


def _sonnet_class_or_unset(model_name):
    if not model_name or not str(model_name).strip():
        return True
    low = str(model_name).strip().lower()
    if "opus" in low or "fable" in low:
        return False
    return "sonnet" in low or low.startswith("gemini-")


def _is_fable_model(model_name):
    return bool(model_name and "fable" in str(model_name).strip().lower())


def _switch_label(sw, now):
    from_acct, to_acct = sw.get("from"), sw.get("to")
    pair = f"{from_acct} -> {to_acct}" if (from_acct and to_acct) else (to_acct or from_acct or "account switch")
    if number(sw.get("at")) and number(now):
        mins = max(0, round((sw["at"] - now) / 60))
        when = "now" if mins == 0 else f"in {mins} min"
        return f"{pair} {when}"
    return pair


def _imminent_claude_switch(snapshot, destinations, machines, accounts, offer, marks):
    """-> planned switch dict when a planned Claude account switch is within PLANNED_SWITCH_WINDOW_S and affects
    the candidate Claude hosts (no open Claude host is on an unaffected account), else None."""
    sw = snapshot.get("planned_claude_switch")
    now = snapshot.get("at")
    if not isinstance(sw, dict) or not number(sw.get("at")) or not number(now):
        return None
    lead = sw["at"] - now
    if not (0 <= lead <= PLANNED_SWITCH_WINDOW_S):
        return None
    from_acct = sw.get("from")
    if from_acct:
        has_affected = False
        for name in destinations:
            host = machines.get(name) or {}
            account = host.get("live_account")
            if account == from_acct:
                has_affected = True
                continue
            if account:
                cmark = _route_mark_for(marks, name, "Claude", account)
                quota = accounts.get(account) or {}
                if _claude_wait_reason(name, host, quota, offer, cmark) is None:
                    return None
        if not has_affected:
            return None
    return sw


def _gemini_first_enabled(snapshot=None):
    """Read `ticket_lane.codex_lane.gemini_first` from the snapshot or the control store through
    `codex_lane.gemini_first_on` so the router plan and the ticket lane read the same setting."""
    if snapshot is not None and "gemini_first" in snapshot:
        val = snapshot.get("gemini_first")
        if isinstance(val, dict):
            return bool(val.get("on") is True), str(val.get("why") or ("on" if val.get("on") is True else "off"))
        return val is True, ("on" if val is True else f"the switch {CL.GEMINI_FIRST} is off: today's routes")
    return CL.gemini_first_on()


def _agy_pool_closed(agy_pool, agy_pool_row):
    """-> refusal reason when `agy_pool_row` is closed (0% weekly, exhausted 5-hour window,
    at/under its account-plan leave line, stale/unmeasured against an active account-plan line,
    or closed in the account plan with no active step), else None."""
    row = agy_pool_row or {}
    if (row.get("state") == "MEASURED" and not row.get("stale")
            and number(row.get("left")) and row["left"] <= 0):
        return f"{agy_pool} has 0% weekly allowance left"
    if (closed := (row.get("session") or {}).get("closed_until")) is not None:
        return AP.short_window_reason(agy_pool, closed)
    line = row.get("line")
    if number(line):
        if row.get("stale") or row.get("state") != "MEASURED" or not number(row.get("left")):
            return f"{agy_pool} meter is unmeasured or stale against its {line:g}% account-plan line"
        if row["left"] <= line:
            return f"{agy_pool} is at or under its account-plan line ({row['left']:g}% left <= {line:g}% line)"
    elif row.get("line_note"):
        return f"{agy_pool} is closed in the account plan ({row['line_note']})"
    return None


def _active_route_marks(snapshot):
    """Read active down route marks from the snapshot or control store (empty when router.route_marks is off)."""
    if "route_marks" in snapshot:
        return [m for m in (snapshot.get("route_marks") or ()) if isinstance(m, dict) and m.get("state") == "down"]
    import control as C
    on, _ = C.route_marks_enabled()
    return C.route_marks(only_down=True) if on else []


def _route_mark_for(marks, machine, provider, account=None):
    if not marks:
        return None
    prov_key = str(provider or "").strip().lower()
    if prov_key not in ("agy", "gemini", "codex", "claude"):
        return None
    import control as C
    return C.route_down_mark(machine, prov_key, account, marks=marks)


def _harness_route_mark(marks, machine, provider):
    """-> a harness-wide down mark (`missing_program` or `canary_failed`) on `(machine, provider)` regardless of account."""
    if not marks:
        return None
    prov_key = str(provider or "").strip().lower()
    if prov_key not in ("agy", "gemini", "codex", "claude"):
        return None
    import control as C
    h = C.normalize_harness(prov_key)
    mach = C._machine_id(str(machine or "").strip())
    for m in marks:
        if (m.get("state") == "down" and C._machine_id(m.get("machine")) == mach
                and m.get("harness") == h and m.get("reason_kind") in ("missing_program", "canary_failed")):
            return m
    return None


NEED_RANK = {"offline": 0, "bridge": 1, "deploy": 2, "game-up": 3}


def strictest_needs(values):
    """-> strictest `needs` across a bundle's members (offline < bridge < deploy < game-up < other non-offline)."""
    best, best_rank = "offline", 0
    for v in values:
        need = v or "offline"
        if need == "offline":
            continue
        rank = NEED_RANK.get(need, 4)
        if rank > best_rank:
            best, best_rank = need, rank
    return best


def _effective_order(offer, reservations=None):
    """-> normalized provider order/reservation ('claude'|'codex'|'gemini'), '__unreadable__' for unreadable codex_only, or None."""
    ordered = offer.get("provider_order")
    if ordered:
        return str(ordered).strip().lower()
    if "codex_only" in offer and offer.get("codex_only") is None:
        return "__unreadable__"
    if offer.get("codex_only"):
        return "codex"
    res = reservation_for(offer, reservations)
    if res:
        return res["provider"]
    return None


# A provider mark that carries no words of the user is a preference (model._provider_is_order). The router leaves such a
# mark when the provider's account is measured, has no room above its line, and resets more than this many hours away.
# DANGER the limit guards: a code ticket waits behind an exhausted provider for days while other providers have room;
# a limit that is too short would hand work away on the provider's short dips and churn marks (a Codex window that
# reopens in a few hours should be waited for). EVIDENCE: 2026-12-13, 12 code tickets marked `codex` at filing waited
# 5 days "for Codex room above its line" while two Claude accounts had over 95% left. A reservation (graphics, audio),
# an order with his words, a ticket the lanes hold (Dispatch's own filing, a climb) and a launch refused for machine
# load are never touched. The limit is not in the control store: it is one number of one rule and the user ruled
# "a day" (card 2026-12-13); the store gets it when a second reader needs it.
ORDER_OUT_HOURS = 24
ORDER_PROVIDERS = ("codex", "gemini")


def offer_kind(offer):
    """-> the kind of job an offer is for a provider stop that names kinds (control.JOB_KINDS): `art` for picture work, its
    `work` when that is a kind, else `other`. Pure."""
    if _is_art_job(offer):
        return "art"
    w = str(offer.get("work") or "").strip().lower()
    return w if w in ("design", "pipeline") else "other"


def codex_stop_of(snapshot):
    """-> {act, why, except_kind} of the Temporary Stop that holds Codex (his order of 2026-12-20: Codex is for art
    generation only; codex_art_only.py), as the snapshot carries it or the control store holds it now; None when none
    stands or the store cannot be read (the launcher and every Codex door ask the store again and refuse there)."""
    if "codex_stop" in snapshot:
        return snapshot["codex_stop"] or None
    try:
        import codex_art_only
        return codex_art_only.stop_row()
    except Exception:  # noqa: BLE001 - the router places work; admission is the gate that refuses it
        return None


def codex_stop_for(offer, snapshot):
    """-> the Codex stop (codex_stop_of) when it holds this offer's kind of job, else None. Pure but for that read."""
    stop = codex_stop_of(snapshot)
    return stop if stop and offer_kind(offer) not in (stop.get("except_kind") or ()) else None


def provider_out(snapshot, provider):
    """-> {provider, left, line, reset, hours} when the account of `provider` (codex, gemini) is MEASURED, fresh, at or
    under its line, and resets more than ORDER_OUT_HOURS ahead; else None. An unmeasured, stale or passed-reset meter is
    not "out": a missing reading is no finding about the provider."""
    from gemini_lane import POOL
    row = (snapshot.get("accounts") or {}).get({"codex": "codex", "gemini": POOL}.get(provider) or "")
    at = snapshot.get("at")
    if not isinstance(row, dict) or not number(at):
        return None
    if row.get("stale") or row.get("state") != "MEASURED" or not number(row.get("left")) or not number(row.get("line")):
        return None
    if row["left"] > row["line"] or not number(row.get("reset")):
        return None
    hours = (row["reset"] - at) / 3600
    if hours <= ORDER_OUT_HOURS:
        return None
    return dict(provider=provider, left=row["left"], line=row["line"], reset=row["reset"], hours=round(hours, 1))


def stale_order(offer, snapshot, reservations=None):
    """-> provider_out(...) plus `from` when `offer` carries a provider PREFERENCE that the router leaves now, else None.
    Leaves: a mark with no words of the user, on codex or gemini, with no reservation, no lane hold, no climb and no
    stated model, whose provider is out for over ORDER_OUT_HOURS. Pure."""
    order = str(offer.get("provider_order") or "").strip().lower()
    if order not in ORDER_PROVIDERS or offer.get("provider_user"):
        return None
    if (offer.get("lane_hold") or offer.get("climb") or offer.get("keep_model") or _is_art_job(offer)
            or _is_audio_job(offer) or reservation_for(offer, reservations)):
        return None
    out = provider_out(snapshot, order)
    return dict(out, **{"from": order}) if out else None


def lift_argv(iid, frm, why):
    """-> the argv of the ledger line that lifts a left preference: `rimflow provider <ID> --to none --from <provider>`.
    The `why` starts `delegated:` so delegated_digest.py lists it; a program never speaks with his words."""
    return [sys.executable, str(HERE / "cli.py"), "provider", iid, "--to", "none", "--from", frm, "--reason", why,
            "--why", why, "--seat", "BENCH", "--publish"]


def _lift_run(iid, frm, why):
    r = subprocess.run(lift_argv(iid, frm, why), cwd=CL.REPO, capture_output=True, text=True,
                       timeout=CL.GIT_TIMEOUT_S, stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout + r.stderr).strip()


def _still_a_preference(iid, provider):
    w = model.replay_clone()
    it = w.items.get(iid)
    return it is not None and it.provider == provider and not getattr(it, "provider_user", False)


def lift_left_orders(rows, *, lift=None, still_marked=None):
    """Lift, in the ledger, the mark of each ticket of a plan row that carries `order_left` (stale_order's answer): one
    `delegated:` line per ticket, shown by the daily digest. A ticket whose mark changed since the plan (lifted,
    re-marked, or ordered with his words) is not touched. -> [{item, from, rc, text}]; a failed lift is a row with rc != 0
    and the mark stays (the next plan finds it again)."""
    lift, still_marked = lift or _lift_run, still_marked or _still_a_preference
    done = []
    for row in rows:
        left = row.get("order_left")
        if not left or not row.get("provider"):
            continue
        for iid in row.get("members") or [row["item"]]:
            if not still_marked(iid, left["from"]):
                continue
            why = ("delegated: technical: provider out: %s has no room above its line (%g%% left, line %g%%) and resets in %g hours, "
                   "over %d; its mark here carried no word of the user, so the router places %s on its own merits"
                   % (left["from"], left["left"], left["line"], left["hours"], ORDER_OUT_HOURS, iid))
            rc, text = lift(iid, left["from"], why)
            done.append(dict(item=iid, rc=rc, text=text, **{"from": left["from"]}))
    return done


def _strictest_model(models):
    """-> strictest model class among bundle members (fable > opus > first named > None)."""
    first = None
    opus = None
    for m in models:
        if not m or not str(m).strip():
            continue
        s = str(m).strip()
        low = s.lower()
        if "fable" in low:
            return s
        if "opus" in low and opus is None:
            opus = s
        if first is None:
            first = s
    return opus or first


def merge_bundle_offer(system, members, *, lead=None):
    """Aggregate one compatible bundle's members into a single offer carrying the strictest need of its members."""
    if not members:
        raise ValueError("merge_bundle_offer requires at least one member")
    lead_id = lead if lead is not None else members[0]["item"]
    host_no = {}
    for m in members:
        for h, why in (m.get("host_no") or {}).items():
            if why and h not in host_no:
                host_no[h] = why
    provider_order = next((str(m["provider_order"]).strip().lower() for m in members if m.get("provider_order")), None)
    unreadable_codex = any("codex_only" in m and m.get("codex_only") is None for m in members)
    codex_only = None if unreadable_codex else any(bool(m.get("codex_only")) for m in members)
    homes = [m.get("home") for m in members if m.get("home")]
    game_home = next((h for h in homes if str(h).startswith("game:")), None)
    mod_work = next((m.get("mod_work") for m in members if m.get("mod_work")), None)
    kinds = [m.get("codex_kind", "build") for m in members]
    out = dict(
        item=lead_id,
        system=system,
        mod=next((m["mod"] for m in members if m.get("mod")), None),
        members=[m["item"] for m in members],
        member_offers=[dict(m) for m in members],
        needs=strictest_needs(m.get("needs") for m in members),
        provider_order=provider_order,
        provider_user=any(bool(m.get("provider_user")) for m in members if m.get("provider_order")),
        codex_only=codex_only,
        model=_strictest_model(m.get("model") for m in members),
        blind_judge=any(_is_blind_judge(m) for m in members),
        art=any(bool(m.get("art") or m.get("graphics")) for m in members),
        audio=any(_is_audio_job(m) for m in members),
        picture=any(bool(m.get("picture")) for m in members),
        has_check=all(m.get("has_check", True) for m in members),
        home=game_home or (homes[0] if homes else None),
        test_proven=all(bool(m.get("test_proven")) for m in members),
        codex_kind="review" if kinds and all(k == "review" for k in kinds) else "build",
        read_only=all(bool(m.get("read_only")) for m in members),
        host_no=host_no,
    )
    if len(members) == 1 and "effect" in members[0]:
        out["effect"] = members[0]["effect"]
    if any(m.get("after_gemini") for m in members):
        out["after_gemini"] = True
    if any(m.get("is_review") for m in members):
        out["is_review"] = True
    if len(members) == 1 and members[0].get("effort"):
        out["effort"] = members[0]["effort"]
    if mod_work:
        out["mod_work"] = mod_work
    for key in ("reserved", "reservation", "reserved_job", "job_class", "role"):
        value = next((m[key] for m in members if m.get(key)), None)
        if value:
            out[key] = value
    tried = []
    for m in members:
        for rk in m.get("routes_tried") or ():
            if rk not in tried:
                tried.append(rk)
    if tried:
        out["routes_tried"] = tried
    if len(members) == 1 and isinstance(members[0].get("climb"), dict):
        out["climb"] = dict(members[0]["climb"])
    return out


def group_offers(offers, reservations=None):
    """Group ready offers into work bundles by system before routing.
    - Held members (lane_hold) are left out and stay alone with their reason.
    - Two members with different provider orders or reservations never share a bundle.
    - A single provider order among unordered members stays one bundle and takes that order.
    - Each bundle carries the strictest need of its members (merge_bundle_offer)."""
    entries = []
    by_system = {}
    for offer in offers or ():
        sys_name = offer.get("system")
        if (offer.get("lane_hold") or offer.get("members") or offer.get("solo")
                or offer.get("climb") or offer.get("routes_tried")
                or _is_blind_judge(offer) or not sys_name or str(sys_name).startswith("item:")):
            entries.append(("single", offer))
            continue
        if sys_name not in by_system:
            by_system[sys_name] = []
            entries.append(("system", sys_name))
        by_system[sys_name].append(offer)
    out = []
    for kind, val in entries:
        if kind == "single":
            out.append(val)
            continue
        group = by_system[val]
        orders = {_effective_order(m, reservations) for m in group if _effective_order(m, reservations) is not None}
        if len(orders) <= 1 and "__unreadable__" not in orders:
            out.append(merge_bundle_offer(val, group))
            continue
        buckets = {}
        order_keys = []
        for m in group:
            key = _effective_order(m, reservations)
            if key not in buckets:
                buckets[key] = []
                order_keys.append(key)
            buckets[key].append(m)
        for key in order_keys:
            out.append(merge_bundle_offer(val, buckets[key]))
    return out


def _look_builder_units(offer, snapshot, machine):
    """Only observed live builders on this mod and destination lend their slot to a mod judge."""
    if offer.get("kind") != "judge" or not offer.get("mod") or offer.get("work") == "pipeline":
        return []
    return [r["unit"] for r in snapshot.get("runs") or ()
            if r.get("builder") and r.get("mod") == offer["mod"] and r.get("machine") == machine
            and r.get("provider") == "Claude" and r.get("status") in ACTIVE and not r.get("ended")]


CLAUDE_WAIT_DEFAULT = "wait for a Claude host with room on its plan account"


def _load_wait_text(name, host):
    """-> the wait text of a machine over its load line (the one wording `_claude_wait_reason` and the judge move read)."""
    return f"{_shown(name)}: {host.get('load_why') or 'machine over its load line'}"


def _claude_wait_reason(name, host, quota, offer, cmark, builder_units=()):
    """-> why Claude host `name` cannot take `offer` now, naming the account or load line, else None when open."""
    if not host:    # reserve_work.pool_snapshot leaves out a machine on another account; its load was not misread
        return f"{_shown(name)}: not in this reading's machines (another account is live there, or it was not read)"
    if host.get("claude_pause"):
        return f"{_shown(name)}: {host['claude_pause']}"
    if cmark:
        return f"{_shown(name)}: {cmark['cause']}"
    account = host.get("live_account")
    acct_label = f"account {account}" if account else "its live Claude account"
    if offer.get("host_no", {}).get(name):
        return f"{_shown(name)}: {offer['host_no'][name]}"
    if host.get("disk_open") is False:
        return f"{_shown(name)}: {host.get('disk_why') or 'disk floor'}"
    if host.get("load_open") is False:
        return _load_wait_text(name, host)
    if host.get("load_open") is not True:
        return f"{_shown(name)}: machine load reading is unreadable"
    closed = (quota.get("session") or {}).get("closed_until")
    if closed is not None:
        return f"{_shown(name)}: {AP.short_window_reason(account or 'Claude', closed)}"
    if number(quota.get("left")) and number(quota.get("line")) and quota["left"] <= quota["line"]:
        return f"{_shown(name)}: {acct_label} is at its line ({quota['left']:g}% left <= {quota['line']:g}% line)"
    if host.get("gate") is None:    # not read: never worded as a line that was not reached
        gwhy = host.get("gate_why") or "no current plan decision"
        if CNL.lower() not in str(gwhy).lower():
            gwhy = f"{CNL}: {gwhy}"
        return f"{_shown(name)}: {acct_label} gate not read ({gwhy})"
    if host.get("gate") is not True:
        gwhy = host.get("gate_why") or "the plan refused it, with no reason given"
        return f"{_shown(name)}: {gwhy}" if (account and account in str(gwhy)) else f"{_shown(name)}: {acct_label} gate closed ({gwhy})"
    if host.get("slots_stale"):
        return f"{_shown(name)}: Claude slot reading is stale"
    if builder_units and not number(host.get("free_slots")):
        return f"{_shown(name)}: Claude slot reading is unreadable"
    if builder_units and (host.get("account_stale") or quota.get("stale")):
        return f"{_shown(name)}: {acct_label} reading is stale"
    if offer.get("mod") and host.get("pool_more_mod") == 0:     # a mod run's clone goes to the fast disk
        return f"{_shown(name)}: {host.get('pool_why_mod') or 'disk floor: no room for a mod run clone'}"
    if not builder_units and (host.get("free_slots") or 0) <= 0:
        if host.get("pool_wait"):
            return f"{_shown(name)}: {host['pool_wait']}"
        return f"{_shown(name)}: no free Claude slots"
    if not (number(quota.get("left")) and number(quota.get("line"))):
        return f"{_shown(name)}: {acct_label} allowance or line is unreadable"
    return None


def _model_account(name, host, accounts, model, marks):
    """The account of a Claude run of `model` on host `name`. -> (account, why, wait): the live account and no words for a
    model with no weekly meter of its own, and while that meter has room there; else another account of the host whose
    meter has room (account_route.for_model); none has: `wait` names each account's percent."""
    import account_route as AR
    live = host.get("live_account")
    if not live or not model:
        return live, "", None
    levels = {a: dict(r, closed_until=(r.get("session") or {}).get("closed_until")) for a, r in accounts.items()
              if r.get("provider") == "Claude" and not a.startswith(AP.AGY)}
    vaults = host.get("vaults")     # None: another machine's logins, which its own launcher reads
    got = AR.for_model(model, live, levels, usable=lambda a: (vaults is None or a in vaults)
                       and not _route_mark_for(marks, name, "Claude", a))
    if got is None:
        return live, "", None
    if got["refused"]:
        return None, "", f"{_shown(name)}: {got['refused']}"
    return got["account"], "; " + got["why"] if got["why"] else "", None


def _resolve_offer_route_model(prov, offer, *, agy_claude=False):
    """Resolve `(model, effort)` for provider `prov` from `effort.py` without guessing unknown models."""
    import effort as EF

    offer_model = offer.get("model")
    offer_effort = offer.get("effort")
    if prov == "gemini" and agy_claude and offer_model:
        emb = next((lv for lv in ("xhigh", "high", "medium", "low") if str(offer_model).endswith("-" + lv)), None)
        eff = offer_effort or emb or "high"
        if eff not in EF.LEVELS:
            return None, None, f"unknown effort {eff!r} (valid efforts: {', '.join(EF.LEVELS)})"
        if emb and offer_effort and emb != offer_effort:
            return None, None, f"conflicting model {offer_model!r} and effort {offer_effort!r}"
        return offer_model, eff, None
    if offer_model:
        lm, eff, err = EF.resolve_model(prov, offer_model, offer_effort)
        if err is None:
            return lm, eff, None
        if EF.is_known_model(offer_model, prov):
            return None, None, err
        if EF.is_known_model(offer_model):
            return EF.resolve_model(prov, None, offer_effort)
        return None, None, f"unknown model {offer_model!r} (not in effort.py); valid names: {EF.valid_model_names(prov)}"
    if prov == "claude":
        return EF.resolve_model("claude", first_choice_model(offer), offer_effort)
    return EF.resolve_model(prov, None, offer_effort)


def router_binds_on(fx=None):
    """-> (on, why) from the control store's `router.binds` switch (delegates to list_dispatch.router_binds_on).
    Off on SteveDesktop: the router reads the account plan and each machine's notice, which live on Archmagi only, so
    a router asked there read its own machine's gate as COULD NOT LOOK and refused every Claude start and every fresh
    read (6:46 and 6:52 AM PST 2026-12-08). Archmagi's launcher decides, and carries RM_ROUTER_DECIDED to this machine."""
    away = (fx or {}).get("on_stevedesktop")
    if away is None:
        import control as C
        import control_snapshot as CS
        away = CS.is_stevedesktop() and not C.test_process()
    if away:
        return False, "this machine is Guardian: the router's inputs are on Archmagi, which decides"
    return LD.router_binds_on(fx)


def canonical_game(game):
    """-> canonical display name ('ArchBig', 'ArchSmall', 'Steve1', 'Steve2') for a game name/letter/key, or None."""
    if game is None or not str(game).strip():
        return None
    import game_names as GN
    return GN.show(str(game).strip())


def game_host(game):
    """-> host name ('Archmagi' or 'SteveDesktop') for a game name/letter/key, or None when unknown."""
    name = canonical_game(game)
    if not name:
        return None
    import game_names as GN
    for gname, _k, mach, _l in GN.GAMES:
        if gname.lower() == name.lower():
            return ARCH if mach == "archmagi" else STEVE if mach == "stevedesktop" else mach
    return None


def _normalize_sessions(raw):
    """-> deduplicated list of non-empty session id strings from a string or iterable."""
    if raw is None:
        return []
    if isinstance(raw, str):
        s = raw.strip()
        return [s] if s else []
    out = []
    for x in raw:
        s = str(x or "").strip()
        if s and s not in out:
            out.append(s)
    return out


def _model_provider(model):
    """-> 'claude' | 'codex' | 'gemini' for a model known to effort.py, else None."""
    if not model or not str(model).strip():
        return None
    import effort as EF
    for p in EF.PROVIDERS:
        if EF.is_known_model(model, p):
            return p
    return None


def _pass_load_line(snapshot):
    """-> (snapshot, [machine]) with each Claude machine that stands closed for its measured load line alone opened: the
    Conductor's hand launch with --despite-load passes the router's load line as --despite-off passes a control off
    (detached_helper.hand_load_hold keeps WHY and the reading, and writes the ledger note). A disk floor, an unreadable
    load and a class start line under the machine's line (waiting_starts.lowered) still close the machine. Pure.
    2026-12-12: fifteen --despite-load launches were refused here before the flag was read
    (RIMMANDRAKE_FIX_DISPATCHER_CLONES_RUN_OLD_CODE_FILES_REWRITTEN)."""
    machines, passed = {}, []
    for name, host in snapshot["machines"].items():
        h = dict(host)
        if (name in (ARCH, STEVE) and h.get("load_open") is False and h.get("disk_open") is not False
                and number(h.get("load")) and number(h.get("load_line")) and h["load"] >= h["load_line"]):
            h.update(load_open=True, load_why=None)
            passed.append(name)
        machines[name] = h
    return dict(snapshot, machines=machines), passed


def _closed_machines(snapshot):
    """-> {machine: wait text} for each machine the user closed to new launches (machine_closed.py). A snapshot that
    carries `closed_machines` (a replay, a test) is read as it stands; otherwise the control store is read afresh, and
    a store that cannot be read closes the machine (COULD NOT LOOK). Pure but for that read."""
    if "closed_machines" in snapshot:
        return dict(snapshot["closed_machines"] or {})
    import machine_closed as MC
    return MC.closed_texts()


def _mark_closed(snapshot, closed):
    """-> snapshot with each closed machine's row shut to every provider (Claude pause, load and Gemini room), after the
    load-line pass so `--despite-load` cannot open it. Never changes the snapshot it was given."""
    machines = {}
    for name, host in snapshot["machines"].items():
        h = dict(host)
        if name in closed:
            h.update(claude_pause=closed[name], load_open=False, load_why=closed[name], gemini_load_open=False,
                     gemini_why=closed[name], closed=True)
        machines[name] = h
    return dict(snapshot, machines=machines)


def _route_offer(offer, snapshot, marks=None, reservations=None):
    import reserve_work as RW
    if not RW.route_jobs(offer, snapshot):
        return _route_offer_core(offer, snapshot, marks, reservations)
    if snapshot.get("reserve_work") is None:
        try:
            snapshot = dict(snapshot, reserve_work=RW.context())
        except Exception as exc:
            return dict(item=offer["item"], provider=None, account=None, machine=None, model=None, effort=None,
                        why="COULD NOT LOOK at reserve work: " + str(exc))
    why, account = RW.route_guard(offer, snapshot,
        lambda o, ss: _route_offer_core(o, ss, marks, reservations))
    if why:
        return dict(item=offer["item"], provider=None, account=None, machine=None, model=None, effort=None, why=why)
    data = snapshot["reserve_work"]
    job = data["jobs"][RW.route_jobs(offer, snapshot)[0]]
    metadata = RW.offer(job)
    metadata.pop("item")
    offer = dict(offer, **metadata)
    result = _route_offer_core(offer, RW.pool_snapshot(account, snapshot), marks, reservations)
    if result.get("provider") and result.get("account") != account:
        return dict(result, provider=None, machine=None, account=None,
                    why="reserve work waits for its expiring account pool: " + str(account))
    return result


def _route_offer_core(offer, snapshot, marks=None, reservations=None):
    """Route one offer (single ticket, merged bundle, or step-3 start) against one observed snapshot."""
    import effort as EF
    from gemini_lane import POOL, WORK_DESKTOP, is_claude_model, pool_of, usable_model

    if (snapshot.get("waiting_policy") or {}).get("enabled"):
        guarded = {}
        for name, host in snapshot["machines"].items():
            h = dict(host)
            if not number(h.get("load")) or not number(h.get("load_line")):
                why = "COULD NOT LOOK: machine load or machine line"
                h.update(load_open=None, gemini_load_open=False, load_why=why, gemini_why=why)
            if number(h.get("load")) and number(h.get("load_line")) and h["load"] >= h["load_line"]:
                h.update(load_open=False, gemini_load_open=False,
                         load_why=h.get("load_why") or "machine load line",
                         gemini_why=h.get("gemini_why") or "machine load line")
            if h.get("disk_open") is False:
                h.update(load_open=False, gemini_load_open=False, gemini_why=h.get("disk_why") or "disk floor")
            guarded[name] = h
        snapshot = dict(snapshot, machines=guarded)
    passed_load = []
    if offer.get("despite_load"):
        snapshot, passed_load = _pass_load_line(snapshot)
    closed = _closed_machines(snapshot)
    if closed:
        snapshot = _mark_closed(snapshot, closed)
    machines, accounts = snapshot["machines"], snapshot["accounts"]
    codex = accounts.get("codex") or {}
    codex_slots = (snapshot["lanes"].get("Codex") or {}).get("slots")
    arch = machines.get(ARCH) or {}
    if marks is None:
        marks = _active_route_marks(snapshot)
    if reservations is None:
        reservations = active_reservations(snapshot)
    route = dict(item=offer["item"], machine=None, provider=None, account=None, model=None, effort=None)
    if offer.get("system"):
        route["system"] = offer["system"]
    if offer.get("members"):
        route["members"] = list(offer["members"])

    # Step 3 pins & blind-boundary metadata
    pins = dict(offer.get("pins") or {})
    pin_game = canonical_game(pins.get("game") or offer.get("pin_game"))
    import machine_route as MR      # a pin typed `archmagi` is the router's `Archmagi` (it read "absent from router snapshot")
    pin_machine = pins.get("machine") or offer.get("pin_machine")
    if pin_machine:
        pin_machine = MR.canonical_machine(pin_machine)
    pin_session = pins.get("session") or offer.get("pin_session")
    pin_session = str(pin_session).strip() if pin_session is not None and str(pin_session).strip() else None
    if pin_game:
        route["game"] = pin_game
    if pin_session:
        route["session"] = pin_session
    is_blind = _is_blind_judge(offer)
    maker_sessions = _normalize_sessions(offer.get("maker_session") or offer.get("maker_sessions"))
    if is_blind:
        route["blind"] = True
        route["excluded_sessions"] = list(maker_sessions)
    effective_machine_pin = pin_machine
    pin_conflict = None
    # A judge look prefers one machine (its evidence is there) and moves to the other only for a load line: the game's
    # host is then that preference, not a pin (selftest_step_three.py::t_a_judge_look_moves_off_a_loaded_machine).
    judge_prefer = MR.canonical_machine(offer["judge_prefer"]) if offer.get("judge_prefer") and not pin_machine else None
    look_moved = judge_prefer in closed
    if look_moved:
        judge_prefer = None     # a look moves off a closed machine, as off one at its load line; it is no pin
    if judge_prefer:
        effective_machine_pin = judge_prefer
    elif pin_game and not look_moved:
        gh = game_host(pin_game)
        if pin_machine and gh and pin_machine != gh:
            pin_conflict = f"pinned game {pin_game} runs on {gh}, not pinned machine {pin_machine}"
        elif gh and not effective_machine_pin:
            effective_machine_pin = gh
    if pin_session and not effective_machine_pin and ARCH in machines:
        effective_machine_pin = ARCH
    keep_model = bool(offer.get("keep_model") and offer.get("model"))
    stated_model_prov = _model_provider(offer.get("model")) if keep_model else None

    why = CLAUDE_WAIT_DEFAULT
    cs = LD.climb_state(item=offer)
    ordered = offer.get("provider_order")
    if ordered:
        ordered = str(ordered).strip().lower()
    offer_model = offer.get("model")
    offer_effort = offer.get("effort")
    agy_claude = ordered == "gemini" and is_claude_model(offer_model) and usable_model(offer_model)
    res = reservation_for(offer, reservations)
    order_left = stale_order(offer, snapshot, reservations)
    if order_left:      # a preference whose provider is out: the ticket is placed as if it carried no mark
        offer = dict(offer, provider_order=None, **({"codex_only": False} if "codex_only" in offer else {}))
        ordered = None
    cstop = codex_stop_for(offer, snapshot)
    if cstop:           # his order of 2026-12-20: Codex is for art generation only; any other job goes to Claude or Gemini
        if ordered == "codex" or offer.get("codex_only"):
            offer = dict(offer, provider_order=None, **({"codex_only": False} if "codex_only" in offer else {}))
            ordered = None
        if keep_model and stated_model_prov == "codex":
            offer = dict(offer, keep_model=False, model=None)
            offer_model, keep_model, stated_model_prov = None, False, None
        codex = dict(codex, stopped="Codex is held for %s jobs only (stop %s)" % (
            "/".join(cstop.get("except_kind") or ()) or "no kind of", cstop.get("act") or "-"))

    if offer.get("owner_hold"):
        route["held"] = True
        why = str(offer["owner_hold"])
    elif offer.get("pipe_stop"):
        route["stopped"] = True
        why = str(offer["pipe_stop"])
    elif offer.get("game_lock_wait"):
        why = str(offer["game_lock_wait"])
    elif is_blind and pin_session and pin_session in maker_sessions:
        route["session"] = None
        why = f"blind boundary: session {pin_session} belongs to the maker run; a judge never receives the maker's session"
    elif pin_conflict:
        why = pin_conflict
    elif effective_machine_pin in closed:
        why = (f"pinned game {pin_game}: " if pin_game else "") + closed[effective_machine_pin]
    elif effective_machine_pin and effective_machine_pin not in machines:
        why = f"pinned machine {effective_machine_pin} is unavailable (absent from router snapshot)"
    elif offer.get("lane_hold"):
        why = offer["lane_hold"]
    elif cs["conflict"]:
        why = cs["conflict"]
    elif cs["pending"]:
        p = cs["pending"]
        offline = (offer.get("needs") or "offline") == "offline"
        if p["provider"] == "claude":
            destinations = (effective_machine_pin,) if effective_machine_pin else ((STEVE, ARCH) if offline else (ARCH,))
            waits = []
            for name in destinations:
                host = machines.get(name) or {}
                harness_mark = _harness_route_mark(marks, name, "Claude")
                if harness_mark:
                    waits.append(f"{_shown(name)}: {harness_mark['cause']}")
                    continue
                live_account = host.get("live_account")
                quota = accounts.get(live_account) or {}
                builders = _look_builder_units(offer, snapshot, name)
                account, own, w = _model_account(name, host, accounts, p["model"], marks)
                cmark = _route_mark_for(marks, name, "Claude", account) if account else None
                w = w or _claude_wait_reason(name, host, quota, offer, cmark, builders)
                if w is None:
                    route.update(machine=name, provider="Claude", account=account,
                                 model=p["model"], effort=p["effort"], climb_route=p["key"])
                    why = f"climb named {p['key']}; {_shown(name)} has a free Claude slot and account {account} has room"
                    if builders:
                        why = f"climb named {p['key']}; look rides on live builder {', '.join(builders)} slot; account {account} has room"
                    why += own
                    break
                waits.append(w)
            if route["provider"] is None:
                why = f"climb route {p['key']} is closed: " + ("; ".join(waits) or "no Claude host is open")
        elif p["provider"] == "codex":
            slots = None if codex_slots is None else codex_slots.get(offer.get("codex_kind", "build"))
            codex_host = effective_machine_pin or ARCH
            worker = machines.get(codex_host) or {}
            remote = machines.get(STEVE) or {}
            arch_codex_mark = _route_mark_for(marks, ARCH, "Codex", "codex")
            steve_codex_mark = _route_mark_for(marks, STEVE, "Codex", "codex")
            if (not effective_machine_pin
                    and (arch.get("load_open") is False or arch_codex_mark) and offline and offer.get("codex_kind") != "review"
                    and remote.get("load_open") is True and (remote.get("codex") or {}).get("pool")
                    and not offer.get("host_no", {}).get(STEVE) and not steve_codex_mark):
                codex_host, worker = STEVE, remote
            codex_mark = _route_mark_for(marks, codex_host, "Codex", "codex")
            block = codex_mark["cause"] if codex_mark else codex_block(codex, worker, slots, offline)
            if block is None:
                route.update(machine=codex_host, provider="Codex", account="codex",
                             model=p["model"], effort=p["effort"], climb_route=p["key"])
                why = f"climb named {p['key']}; Codex has room on {_shown(codex_host)}"
            else:
                why = f"climb route {p['key']} is closed: wait for {block} (account codex)"
        else:
            agy_pool = pool_of(p["model"]) or POOL
            agy_pool_row = accounts.get(agy_pool) or {}
            pool_closed = _agy_pool_closed(agy_pool, agy_pool_row)
            gemini_waits = []
            cand_machines = ((effective_machine_pin, machines[effective_machine_pin]),) if effective_machine_pin else machines.items()
            for name, host in cand_machines:
                if not offline:
                    gemini_waits.append("the Gemini whole-job route needs offline work")
                    break
                route_acct = host.get("gemini_account") or agy_pool
                gmark = _route_mark_for(marks, name, "Gemini", route_acct)
                if gmark:
                    gemini_waits.append(f"{_shown(name)}: {gmark['cause']}")
                    continue
                reason = pool_closed or offer.get("host_no", {}).get(name) or host.get("gemini_why")
                if not reason and name == WORK_DESKTOP:
                    reason = CL.desktop_refuses(offer["item"], dict(needs=offer.get("needs") or "offline",
                                                                    home=offer.get("home"),
                                                                    mod_work=offer.get("mod_work")))
                if not reason and host.get("gemini_load_open", host.get("load_open")) is not True:
                    reason = host.get("load_why") or "whole-job machine room is unreadable"
                if not reason and host.get("gemini_account"):
                    route.update(machine=name, provider="Gemini", account=host["gemini_account"],
                                 model=p["model"], effort=p["effort"], climb_route=p["key"])
                    why = f"climb named {p['key']}; Gemini has room on {_shown(name)}"
                    break
                gemini_waits.append(f"{_shown(name)}: {reason or 'Gemini sign-in evidence is missing'}")
            if route["provider"] is None:
                why = f"climb route {p['key']} is closed: " + ("; ".join(gemini_waits) or f"account {agy_pool} closed")
    elif offer_model and not agy_claude and not EF.is_known_model(offer_model):
        target_prov = ordered if ordered in EF.PROVIDERS else (res["provider"] if res and res["provider"] in EF.PROVIDERS else None)
        why = f"unknown model {offer_model!r} (not in effort.py); valid names: {EF.valid_model_names(target_prov)}"
        print(f"work_router: {offer['item']}: {why}", file=sys.stderr)
    elif keep_model and ordered and stated_model_prov and ordered != stated_model_prov:
        why = f"refused: stated model {offer_model!r} belongs to {stated_model_prov}, not ordered provider {ordered}"
    elif offer.get("codex_only") is None and "codex_only" in offer:
        why = f"{CNL}: the ticket's order is unreadable"
    elif res and ((ordered and ordered != res["provider"])
                  or (ordered is None and offer.get("codex_only") and res["provider"] != "codex")):
        want = ordered or "codex"
        why = f"refused: ordered to {want}, but {format_reservation(res)}"
    else:
        tried = cs["tried"]
        tried_skips = []

        def _is_tried(prov, mdl=None, eff=None):
            if not tried:
                return False
            k = EF.route_key(prov, mdl, eff)
            return bool(k and k in tried)

        offline = (offer.get("needs") or "offline") == "offline"
        needs = offer.get("needs") or "offline"
        slots = None if codex_slots is None else codex_slots.get(offer.get("codex_kind", "build"))
        codex_host = effective_machine_pin or ARCH
        worker = machines.get(codex_host) or {}
        remote = machines.get(STEVE) or {}
        arch_codex_mark = _route_mark_for(marks, ARCH, "Codex", "codex")
        steve_codex_mark = _route_mark_for(marks, STEVE, "Codex", "codex")
        if (not effective_machine_pin
                and (arch.get("load_open") is False or arch_codex_mark) and offline and offer.get("codex_kind") != "review"
                and remote.get("load_open") is True and (remote.get("codex") or {}).get("pool")
                and not offer.get("host_no", {}).get(STEVE) and not steve_codex_mark):
            codex_host, worker = STEVE, remote
        codex_mark = _route_mark_for(marks, codex_host, "Codex", "codex")
        block = codex_mark["cause"] if codex_mark else codex_block(codex, worker, slots, offline)

        res_prov = res["provider"] if res else None
        res_text = format_reservation(res) if res else None
        eff_ordered = stated_model_prov if (keep_model and stated_model_prov) else (res_prov or ordered)
        codex_only = eff_ordered == "codex" or (eff_ordered is None and offer.get("codex_only"))
        cx_model, cx_effort, cx_err = _resolve_offer_route_model("codex", offer)
        codex_tried = _is_tried("codex", cx_model, cx_effort) if cx_err is None else False

        agy_pool = pool_of(offer_model) if agy_claude else POOL
        agy_pool_row = accounts.get(agy_pool) or {}
        pool_closed = _agy_pool_closed(agy_pool, agy_pool_row)
        gf_on, _ = _gemini_first_enabled(snapshot)
        base_unordered_agy = (eff_ordered is None and not codex_only and offline
                              and not offer.get("after_gemini")
                              and not _is_blind_judge(offer)
                              and not _is_art_job(offer)
                              and not _is_reserved(offer))
        read_only_gemini_first = bool(offer.get("read_only")) and gf_on and base_unordered_agy

        def _place_on_gemini(reason_mode, switch_note=None):
            gm_model, gm_effort, gm_err = _resolve_offer_route_model("gemini", offer, agy_claude=agy_claude)
            g_tried = (_is_tried("gemini", gm_model, gm_effort)
                       if (gm_err is None and not agy_claude) else False)
            if g_tried:
                tried_skips.append(EF.route_key("gemini", gm_model, gm_effort))
            waits = []
            if gm_err:
                waits.append(gm_err)
                print(f"work_router: {offer['item']}: {gm_err}", file=sys.stderr)
                return None, gm_model, gm_effort, gm_err, g_tried, waits
            if g_tried:
                return None, gm_model, gm_effort, gm_err, g_tried, waits
            cand_machines = ((effective_machine_pin, machines[effective_machine_pin]),) if effective_machine_pin else machines.items()
            for name, host in cand_machines:
                if needs == "bridge" and name != ARCH:
                    waits.append(f"{_shown(name)}: bridge work on an agy claude- model runs on Archmagi only")
                    continue
                route_acct = agy_pool if agy_claude else (host.get("gemini_account") or POOL)
                gmark = _route_mark_for(marks, name, "Gemini", route_acct)
                if gmark:
                    waits.append(f"{_shown(name)}: {gmark['cause']}")
                    continue
                reason = pool_closed or offer.get("host_no", {}).get(name) or host.get("gemini_why")
                if not reason and name == WORK_DESKTOP:
                    reason = CL.desktop_refuses(offer["item"], dict(needs=needs, home=offer.get("home"),
                                                                    mod_work=offer.get("mod_work")))
                if not reason and host.get("gemini_load_open", host.get("load_open")) is not True:
                    reason = host.get("load_why") or "whole-job machine room is unreadable"
                if not reason and host.get("gemini_account"):
                    route.update(machine=name, provider="Gemini",
                                 account=agy_pool if agy_claude else host["gemini_account"],
                                 model=gm_model, effort=gm_effort)
                    if keep_model:
                        placed_why = f"kept stated model {gm_model}; {_shown(name)} has Gemini room"
                    elif res_prov == "gemini":
                        placed_why = f"reserved to Gemini ({res_text}); {_shown(name)} has Gemini room"
                    elif ordered == "gemini":
                        placed_why = "ordered to Gemini and this machine has room"
                    elif reason_mode == "read_only_gemini_first":
                        placed_why = f"read-only work with {CL.GEMINI_FIRST} on and Gemini open"
                    elif reason_mode == "near_claude_switch":
                        placed_why = (f"planned Claude switch ({switch_note}); "
                                      f"long offline work starts on Gemini ({_shown(name)}) so it survives the switch")
                    elif offer.get("read_only"):
                        placed_why = "read-only work and this machine has Gemini sign-in evidence"
                    elif offer.get("has_check") is False:
                        placed_why = "unordered Sonnet-class offline work (check-first whole job) and this machine has Gemini room"
                    else:
                        placed_why = "unordered Sonnet-class offline work and this machine has Gemini room"
                    return placed_why, gm_model, gm_effort, gm_err, g_tried, waits
                waits.append(f"{_shown(name)}: {reason or 'Gemini sign-in evidence is missing'}")
            return None, gm_model, gm_effort, gm_err, g_tried, waits

        gemini_placed_early = False
        read_waits_for_gemini = None
        if read_only_gemini_first:
            placed_why, _, _, gf_err, gf_tried, gf_waits = _place_on_gemini("read_only_gemini_first")
            if placed_why is not None:
                why = placed_why
                gemini_placed_early = True
            elif not pool_closed and not gf_tried and gf_waits:
                # Gemini is open in the account plan but no machine can take the read now (its slots are full, its load
                # is over the line, or its route is marked down): the read waits, as the ticket lane waits for the slot.
                # It is never placed on Claude or Codex (boundary: read_only_read_waits_when_gemini_slots_are_full).
                read_waits_for_gemini = (f"read-only work with {CL.GEMINI_FIRST} on waits for Gemini: "
                                         + "; ".join(gf_waits))

        if not gemini_placed_early and codex_tried and (codex_only or (eff_ordered is None and offer.get("test_proven"))):
            tried_skips.append(EF.route_key("codex", cx_model, cx_effort))
        if gemini_placed_early:
            pass
        elif read_waits_for_gemini:
            why = read_waits_for_gemini
        elif (codex_only or (eff_ordered is None and offer.get("test_proven"))) and block is None and not codex_tried:
            if cx_err:
                why = cx_err
                print(f"work_router: {offer['item']}: {why}", file=sys.stderr)
            else:
                route.update(machine=codex_host, provider="Codex", account="codex", model=cx_model, effort=cx_effort)
                if keep_model:
                    why = f"kept stated model {cx_model}; Codex has room on {_shown(codex_host)}"
                elif res_prov == "codex":
                    why = f"reserved to Codex ({res_text}); Codex has room on {_shown(codex_host)}"
                elif codex_only:
                    why = "ordered to Codex"
                else:
                    why = "its check fails and runs a test; Codex has room"
        elif codex_only:
            if res_prov == "codex":
                why = (f"reserved to Codex ({res_text}); route {EF.route_key('codex', cx_model, cx_effort)} is already in routes_tried ({', '.join(cs['tried_list'])})"
                       if codex_tried else f"reserved to Codex ({res_text}); wait for {block}")
            elif keep_model:
                why = f"stated model {offer_model} requires Codex on {_shown(codex_host)}; wait for {block}"
            else:
                why = (f"route {EF.route_key('codex', cx_model, cx_effort)} is already in routes_tried ({', '.join(cs['tried_list'])})"
                       if codex_tried else f"ordered to Codex; wait for {block}")
        else:
            unordered_agy = base_unordered_agy and _sonnet_class_or_unset(offer_model)
            claude_destinations = (effective_machine_pin,) if effective_machine_pin else ((STEVE, ARCH) if offline else (ARCH,))
            if judge_prefer and judge_prefer in (STEVE, ARCH):
                claude_destinations = (judge_prefer, STEVE if judge_prefer == ARCH else ARCH)
            near_switch = None
            if (base_unordered_agy and not offer.get("read_only") and not offer.get("short")
                    and not pin_session and not offer.get("picture")
                    and not is_blind and not _is_fable_model(offer_model)):
                near_switch = _imminent_claude_switch(snapshot, claude_destinations, machines, accounts, offer, marks)
            agy_eligible = (eff_ordered == "gemini" and (offline or (needs == "bridge" and agy_claude))) or unordered_agy or bool(near_switch)
            gm_model = gm_effort = gm_err = None
            gemini_tried = False
            gemini_waits = []
            if agy_eligible and not read_only_gemini_first:
                reason_mode = "near_claude_switch" if (near_switch and not unordered_agy and eff_ordered != "gemini") else "default"
                sw_note = _switch_label(near_switch, snapshot.get("at")) if near_switch else None
                placed_why, gm_model, gm_effort, gm_err, gemini_tried, gemini_waits = _place_on_gemini(reason_mode, switch_note=sw_note)
                if placed_why is not None:
                    why = placed_why
            if route["provider"] is None and near_switch:
                if codex_tried:
                    tried_skips.append(EF.route_key("codex", cx_model, cx_effort))
                elif block is None and not cx_err:
                    route.update(machine=codex_host, provider="Codex", account="codex", model=cx_model, effort=cx_effort)
                    why = (f"planned Claude switch ({_switch_label(near_switch, snapshot.get('at'))}); "
                           f"long offline work starts on Codex ({_shown(codex_host)}) so it survives the switch")
            if route["provider"] is None:
                destinations = claude_destinations
                cl_model, cl_effort, cl_err = _resolve_offer_route_model("claude", offer)
                claude_tried = _is_tried("claude", cl_model, cl_effort) if cl_err is None else False
                if eff_ordered == "gemini":
                    destinations = ()
                    if gm_err:
                        why = gm_err
                    elif gemini_tried:
                        detail = f"route {EF.route_key('gemini', gm_model, gm_effort)} is already in routes_tried ({', '.join(cs['tried_list'])})"
                        why = f"reserved to Gemini ({res_text}); {detail}" if res_prov == "gemini" else detail
                    else:
                        detail = ("; ".join(gemini_waits) if (offline or (needs == "bridge" and agy_claude))
                                  else "the Gemini whole-job route needs offline work")
                        why = f"reserved to Gemini ({res_text}); {detail}" if res_prov == "gemini" else detail
                elif cl_err:
                    destinations = ()
                    why = cl_err
                    print(f"work_router: {offer['item']}: {why}", file=sys.stderr)
                elif offer.get("picture"):
                    destinations = ()
                    why = "wait for a picture-capable provider decision"
                elif claude_tried:
                    destinations = ()
                    ck = EF.route_key("claude", cl_model, cl_effort)
                    tried_skips.append(ck)
                    why = f"route {ck} is already in routes_tried ({', '.join(cs['tried_list'])}); never starting a tried route again"
                claude_mark_waits = []
                claude_detail_waits = []
                moved_from = None
                for name in destinations:
                    host = machines.get(name) or {}
                    if judge_prefer and name != judge_prefer:
                        # the other machine is read only when the preferred machine stands closed for its load line alone
                        pref_host = machines.get(judge_prefer) or {}
                        if (pref_host.get("disk_open") is False or not claude_detail_waits
                                or claude_detail_waits[0] != _load_wait_text(judge_prefer, pref_host)):
                            break
                        moved_from = judge_prefer
                        if host.get("load_open") is not True:      # a look is never moved onto a load it could not read
                            claude_detail_waits.append(_load_wait_text(name, host) if host.get("load_open") is False
                                                       else f"{_shown(name)}: machine load reading is unreadable")
                            continue
                    harness_mark = _harness_route_mark(marks, name, "Claude")
                    if harness_mark:
                        claude_mark_waits.append(f"{_shown(name)}: {harness_mark['cause']}")
                        continue
                    live_account = host.get("live_account")
                    quota = accounts.get(live_account) or {}
                    builders = _look_builder_units(offer, snapshot, name)
                    account, own, cwait = _model_account(name, host, accounts, cl_model, marks)
                    cmark = _route_mark_for(marks, name, "Claude", account) if account else None
                    if cmark:
                        claude_mark_waits.append(f"{_shown(name)}: {cmark['cause']}")
                        continue
                    cwait = cwait or _claude_wait_reason(name, host, quota, offer, cmark, builders)
                    if cwait is None:
                        route.update(machine=name, provider="Claude", account=account, model=cl_model, effort=cl_effort)
                        if keep_model:
                            why = f"kept stated model {cl_model}; {_shown(name)} has a free Claude slot and account {account} has room"
                        elif res_prov == "claude":
                            why = f"reserved to Claude ({res_text}); {_shown(name)} has Claude room"
                        else:
                            why = "the host has a free Claude slot and its live plan account has room"
                        if builders:
                            why = f"look rides on live builder {', '.join(builders)} slot under the machine load line; account {account} has room"
                        why += own
                        if moved_from:
                            why = f"{claude_detail_waits[0]}; the look runs on {_shown(name)}: {why}"
                        break
                    claude_detail_waits.append(cwait)
                pause_waits = [f"{_shown(n)}: {(machines.get(n) or {})['claude_pause']}" for n in destinations
                               if (machines.get(n) or {}).get("claude_pause")]
                if route["provider"] is None and pause_waits and len(pause_waits) == len(destinations) and eff_ordered != "gemini":
                    why = "; ".join(pause_waits)     # the lane's pause decides before the account plan does
                elif route["provider"] is None and claude_mark_waits and eff_ordered != "gemini":
                    why = "; ".join(claude_mark_waits)
                elif route["provider"] is None and effective_machine_pin and claude_detail_waits and eff_ordered != "gemini":
                    why = f"pinned machine {effective_machine_pin} is closed: " + "; ".join(claude_detail_waits)
                elif route["provider"] is None and res_prov == "claude":
                    why = f"reserved to Claude ({res_text}); {why}"
                elif route["provider"] is None and tried_skips and not claude_tried and eff_ordered != "gemini":
                    why = f"tried routes ({', '.join(dict.fromkeys(tried_skips))}) skipped; {why}"
                elif route["provider"] is None and keep_model and claude_detail_waits and eff_ordered != "gemini":
                    why = f"stated model {offer_model} waits: " + "; ".join(claude_detail_waits)
                elif (route["provider"] is None and claude_detail_waits and eff_ordered != "gemini"
                      and why == CLAUDE_WAIT_DEFAULT):
                    # the default text names the account, but the machines' own causes (a full slot count, a load line)
                    # were read and dropped: 14 tickets waited an hour on 2026-12-13 under "plan account" while
                    # SteveDesktop had no free slot and Archmagi stood at its line
                    why = "wait for a Claude host with room: " + "; ".join(claude_detail_waits)
    if is_blind and route.get("session") in maker_sessions:
        route.update(machine=None, provider=None, account=None, model=None, effort=None, session=None)
        why = "blind boundary: judge route cannot reuse a maker session"
    if route.get("provider") and route.get("machine") in closed:      # the hold stands whatever path placed it
        why = closed[route["machine"]]
        route.update(machine=None, provider=None, account=None, model=None, effort=None)
        route.pop("climb_route", None)
    if route.get("provider") and route.get("machine") in passed_load:
        why = f"{why}; --despite-load passed {_shown(route['machine'])}'s load line: {offer['despite_load']}"
    if route.get("provider") is None and closed:      # a wait that skipped a closed machine says so
        why = "; ".join([str(why)] + [t for t in closed.values() if t not in str(why)])
    if order_left and route.get("provider"):
        route["order_left"] = order_left
    return dict(route, why=why)


def _order_of(value):
    """-> the request's ordered fix as control reads one ({"why": ...}), or None. A launch or the Conductor window gives
    the WHY as a string (`--ordered-fix`, `fresh_reader.py read --ordered`); a gate that resolved a launched run's own
    order gives its dict. The router only reads the order; the gates record its pass. Pure."""
    if isinstance(value, str):
        return {"why": value.strip()} if value.strip() else None
    if isinstance(value, dict) and isinstance(value.get("why"), str) and value["why"].strip():
        return value
    return None


def _passed_by_order(got, order):
    """-> True when hold row `got` is a readable `pipe off <Mod>` row (control layer) and the start carries an ordered
    fix: the stop check then decides it with the order (control.ordered_fix_passes). His owner hold never. Pure."""
    return bool(order) and isinstance(got, dict) and bool(got.get("control")) and not got.get("unreadable")


def _check_start_hold(mod, holds=None, order=None, design=False):
    """-> refusal text when `mod` carries an owner hold (or holds cannot be read), else None. A `pipe off <Mod>` row
    under an ordered fix is left to the stop check (item RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD)."""
    if not mod:
        return None
    if holds is not None:
        got = holds(mod) if callable(holds) else (holds.get(mod) if isinstance(holds, dict) else holds)
        if not got or _passed_by_order(got, order) or (design and isinstance(got, dict) and got.get("design_allowed")):
            return None
        if isinstance(got, dict):
            return f"{mod} is held: {got.get('why') or got.get('reason') or got.get('said') or got}"
        return str(got)
    import mod_owner_hold as H
    try:
        got = H.held(mod)
    except H.Unreadable as exc:
        return f"{CNL}: owner holds for {mod}: {exc}"
    if not got or _passed_by_order(got, order) or (design and H.design_allowed(got)):
        return None
    return f"{mod} is held: {H.status(got)}"


def _check_start_stop(request, pin_game=None, stops=None):
    """-> refusal text when `./pipe` stops block `request` (or control store is unreadable), else None."""
    kind = str(request.get("kind") or "start")
    family = request.get("family") or {"mod_stage": "detached", "judge": "card_look", "fresh_reader": "role",
              "fast_add": "detached", "hand_launch": "detached"}.get(kind, "detached")
    spec = {
        "family": family,
        "item": request.get("item") or request.get("job"),
        "mod": request.get("mod"),
        "stage": request.get("stage"),
        "game": pin_game,
    }
    if request.get("mods"):
        spec["mods"] = list(request["mods"])
    if request.get("role"):
        spec["role"] = request["role"]
    elif kind == "fresh_reader":
        spec["role"] = "fresh_reader"   # control reads it: the one-mod rule passes a read, `pipe off role:` holds it
    if request.get("despite_off"):
        spec["despite_off"] = request["despite_off"]
    if request.get("despite_hold"):
        spec["despite_hold"] = request["despite_hold"]
    if _order_of(request.get("ordered_fix")):
        spec["ordered_fix"] = _order_of(request["ordered_fix"])
    if request.get("work"):
        spec["work"] = request["work"]
    if stops is not None:
        got = stops(spec) if callable(stops) else stops
        return str(got) if got else None
    import control as C
    try:
        blocked = C.blocked(spec)
    except Exception as exc:  # noqa: BLE001 - unreadable control store starts nothing
        return f"{CNL}: control store stops: {exc}"
    return str(blocked) if blocked else None


def _check_start_game_lock(pin_game, game_lock=None, far_idle=None, mach=None):
    """-> wait text when `pin_game` is locked/unavailable, else None.
    A game of another machine (Steve1, Steve2 read on Archmagi) is read from its lock on that machine, over its door,
    as the tick reads it (maturation.bridge_idle): this check read only this machine's locks and refused a live fixer
    placed beside a free Steve2, "COULD NOT LOOK: ... Steve2 is a game on stevedesktop, not on this machine"
    (2026-12-13 8:40 AM PST, Pyrelands). far_idle: a stand-in for that reading; mach: the machine that asks (tests)."""
    if not pin_game:
        return None
    if game_lock is not None:
        got = game_lock(pin_game) if callable(game_lock) else (game_lock.get(pin_game) if isinstance(game_lock, dict) else game_lock)
        return str(got) if got else None
    from test_process import under_test
    import game_names as _GN
    try:
        far = _GN.elsewhere(pin_game, mach)
    except Exception:  # noqa: BLE001 - a name that is no game is refused by the local reader below, by name
        far = None
    if far:
        if far_idle is None:
            if under_test():
                return None
            import maturation as _M
            far_idle = lambda g: _M.bridge_idle("the work router's start check", game=g)  # noqa: E731
        try:
            ok, text = far_idle(pin_game)
        except Exception as exc:  # noqa: BLE001 - a reading that fails is could not look, never free
            return f"{CNL}: game lock for {pin_game}: {exc}"
        return None if ok else str(text)
    if under_test():
        return None
    import game_lock as GL
    import game_names as GN
    try:
        letter = GN.letter(pin_game)
        q = GL.query(letter)
    except Exception as exc:  # noqa: BLE001
        return f"{CNL}: game lock for {pin_game}: {exc}"
    if isinstance(q, dict) and q.get("held"):
        holder = (q.get("holder") or {}).get("unit") or (q.get("holder") or {}).get("who") or "another run"
        return f"pinned game {pin_game} is held by {holder}"
    return None


def route_start(request, *, snapshot=None, marks=None, reservations=None, binds=None, holds=None, stops=None,
                game_lock=None):
    """One router door for mod stage runs, judges, fresh readers, fast adds and hand launches (Step 3).

    With `router.binds` off, returns `{"bound": False, ...}` and starts/decides nothing.
    With `router.binds` on, enforces owner holds, `./pipe` stops, game locks, pins, blind boundaries and stated hand-launch
    models, then routes against `snapshot` (or `collect()`).
    """
    req = dict(request or {})
    item = req.get("item") or req.get("job") or "start"
    if binds is None:
        on, binds_why = router_binds_on()
    else:
        on, binds_why = bool(binds), ("on" if binds else "router.binds is off")
    if not on:
        return dict(bound=False, item=item, machine=None, provider=None, account=None, model=None, effort=None,
                    why=binds_why)

    pins = dict(req.get("pins") or {})
    pin_game = canonical_game(pins.get("game") or req.get("pin_game") or req.get("game"))
    pin_machine = pins.get("machine") or req.get("pin_machine") or req.get("machine")
    pin_session = pins.get("session") or req.get("pin_session") or req.get("session")
    norm_pins = {}
    if pin_game:
        norm_pins["game"] = pin_game
    if pin_machine:
        norm_pins["machine"] = pin_machine
    if pin_session:
        norm_pins["session"] = pin_session

    offer = dict(req, item=item, pins=norm_pins)
    if req.get("kind") in ("judge", "fresh_reader"):
        offer["blind_judge"] = True
    if req.get("kind") == "fresh_reader":
        offer["fresh_reader"] = True
        offer.setdefault("read_only", True)
    if pin_game and offer.get("needs") in (None, "offline"):
        offer["needs"] = "bridge"

    # Owner holds, ./pipe stops and game locks bind BEFORE routing.
    order = _order_of(req.get("ordered_fix"))
    rank_on = ((snapshot.get("waiting_policy") if snapshot is not None else WS.policy()) or {}).get("enabled")
    skip_hold = req.get("work") in ("art", "pipeline") or (req.get("work") == "design" and not rank_on)
    hold_why = None if skip_hold else _check_start_hold(
        req.get("mod"), holds=holds, order=order, design=req.get("work") == "design")
    if hold_why:
        offer["owner_hold"] = hold_why
    else:
        stop_why = _check_start_stop(req, pin_game=pin_game, stops=stops)
        if stop_why:
            offer["pipe_stop"] = stop_why
        elif pin_game:
            gl_why = _check_start_game_lock(pin_game, game_lock=game_lock)
            if gl_why:
                offer["game_lock_wait"] = f"pinned game {pin_game} waits: {gl_why}"

    if (offer.get("owner_hold") or offer.get("pipe_stop") or offer.get("game_lock_wait")) and not (
            (snapshot.get("waiting_policy") if snapshot is not None else WS.policy()) or {}).get("enabled"):
        empty_snap = snapshot or {"machines": {}, "accounts": {}, "lanes": {}, "route_marks": [], "reservations": []}
        res = _route_offer(offer, empty_snap, marks=marks or [], reservations=reservations or [])
        return dict(res, bound=True)

    import reserve_work as RW
    snap = snapshot if snapshot is not None else (collect(scope="plan", reserve=True) if RW.route_jobs(offer, {})
                                                 else collect(scope="start"))
    p = snap.get("waiting_policy") or WS.policy()
    route = lambda o, ss: _route_offer(o, ss, marks=marks, reservations=reservations)
    if p.get("enabled"):
        try:
            res = WS.admit([offer], snap, route, p)[0]
        except (OSError, ValueError) as exc:
            res = dict(item=item, provider=None, machine=None, why=f"{CNL}: waiting starts: {exc}")
    else:
        res = route(offer, snap)
    return dict(res, bound=True)


def _bundle_specs_to_offers(bundles, snapshot_offers, reservations=None):
    """Expand lane-grouped bundle specs into router offers (one per bundle; held members wait alone)."""
    by_id = {o["item"]: o for o in snapshot_offers or ()}
    out = []
    for b in bundles:
        sys_name = b.get("system")
        raw_members = b.get("member_offers")
        if raw_members:
            members = []
            for m in raw_members:
                base = dict(by_id.get(m["item"]) or {})
                prev_ro = base.get("read_only")
                base.update(m)
                if prev_ro:
                    base["read_only"] = True
                if "host_no" in by_id.get(m["item"], {}) or "host_no" in m:
                    merged_hn = dict((by_id.get(m["item"]) or {}).get("host_no") or {})
                    merged_hn.update(m.get("host_no") or {})
                    base["host_no"] = merged_hn
                members.append(base)
        elif b.get("members"):
            members = []
            for iid in b["members"]:
                if iid in by_id:
                    members.append(dict(by_id[iid]))
                else:
                    members.append(dict(item=iid, system=sys_name, needs=b.get("needs") or "offline",
                                        provider_order=b.get("provider_order")))
        else:
            out.append(b)
            continue
        unheld = []
        for m in members:
            if m.get("lane_hold"):
                out.append(m)
            else:
                unheld.append(m)
        if not unheld:
            continue
        lead_id = b.get("item") if b.get("item") in {m["item"] for m in unheld} else unheld[0]["item"]
        orders = {_effective_order(m, reservations) for m in unheld if _effective_order(m, reservations) is not None}
        if len(orders) <= 1 and "__unreadable__" not in orders:
            out.append(merge_bundle_offer(sys_name, unheld, lead=lead_id))
        else:
            buckets, keys = {}, []
            for m in unheld:
                k = _effective_order(m, reservations)
                if k not in buckets:
                    buckets[k] = []
                    keys.append(k)
                buckets[k].append(m)
            for k in keys:
                out.append(merge_bundle_offer(sys_name, buckets[k]))
    return out


def plan(snapshot, *, group_bundles=False, apply_starts=False):
    """One independent recommendation per ready offer (or per work bundle when bundles are given), based on one
    observed snapshot."""
    # Offers are independent what-ifs. Shadow has no reservations to carry from one row to the next.
    marks = _active_route_marks(snapshot)
    reservations = active_reservations(snapshot)
    snap_eval = snapshot if "reservations" in snapshot else dict(snapshot, reservations=reservations)
    if "gemini_first" not in snap_eval:
        gf_on, _ = _gemini_first_enabled(snapshot)
        snap_eval = dict(snap_eval, gemini_first=gf_on)
    if snapshot.get("bundles") is not None:
        offers = _bundle_specs_to_offers(snapshot["bundles"], snapshot.get("offers"), reservations=reservations)
    elif group_bundles or snapshot.get("group_bundles"):
        offers = group_offers(snapshot.get("offers") or (), reservations=reservations)
    else:
        offers = []
        for offer in snapshot.get("offers") or ():
            if offer.get("member_offers") and not offer.get("lane_hold"):
                offers.append(merge_bundle_offer(offer.get("system"), offer["member_offers"], lead=offer.get("item")))
            else:
                offers.append(offer)
    p = snapshot.get("waiting_policy") or {"enabled": False}
    route = lambda o, ss: _route_offer(o, ss, marks)
    if apply_starts:
        return WS.admit(offers, snap_eval, route, p)
    return WS.plan(offers, snap_eval, route, p)


def codex_block(meter, host, slots, offline):
    if meter.get("stopped"):
        return meter["stopped"]
    if not offline:
        return "a Codex host that fits its work"
    if meter.get("stale") or not number(meter.get("left")):
        return "a fresh Codex meter"
    if not number(meter.get("line")):
        return "a Codex line from the account plan"
    if meter["left"] <= meter["line"]:
        return "Codex room above its line"
    if host.get("load_open") is not True:
        return "Archmagi load room"
    if not number(slots):
        return "a readable Codex slot count"
    if slots <= 0:
        return "a free Codex slot"
    return None


def detached_records(errors):
    bad = []
    rows = list(DH.all_records(unreadable=bad.append, create=False))
    if bad:
        errors["Detached records"] = f"{CNL}: {len(bad)} record(s) could not be read, including {', '.join(bad[:3])}"
    return rows


def finished_today(ended, now):
    return number(ended) and day_start(now) <= ended <= now


def run_rows(records, reasons, now, errors, *, spend=True, keep_items=None):
    import machine_route as MR
    from whole_jobs import local_host

    rows = []
    for record in records:
        unit, status = record["unit"], record.get("status")
        ended = LP.epoch(record.get("ended") or (record.get("host_end") or {}).get("ended"))
        if status in ACTIVE:
            seen = record.get("observed")
            if seen == "dead":
                continue
            if seen in ("remote", DH.UNIT_COULD_NOT_LOOK):
                source = f"{record.get('host') or ARCH} detached status"
                errors[source] = f"{CNL}: only the stored running state is available for some units"
                status = "recorded live"
        elif not finished_today(ended, now) and record.get("item") not in (keep_items or ()):
            continue
        try:
            tokens, basis = RL.tokens_v2(record) if spend else (None, UNMEASURED)
        except (ValueError, TypeError, KeyError, RL.UnknownModel):
            tokens, basis = None, UNMEASURED
        env = record.get("env") or {}
        stage = env.get("RM_CONTROL_STAGE")
        builder = (status in ACTIVE and record.get("observed") == "live" and not ended
                   and stage in ("offline_build", "in_game") and record.get("next_act_owner") != "list_dispatch"
                   and (not env.get("RM_WORK_BUNDLE") or str(env["RM_WORK_BUNDLE"]).startswith("WB-mod-"))
                   and str(env.get("RM_READ_ONLY") or "").strip() in ("", "0")
                   and env.get("RM_CONTROL_WORK") in (None, "", "game"))
        rows.append(dict(item=record.get("item") or unit, unit=unit, at=LP.epoch(record.get("at")), ended=ended,
                         mod=env.get("RM_CONTROL_MOD"), stage=stage, builder=builder,
                         status=status, provider=record.get("provider") or "Claude",
                         machine=MR.canonical_machine(record.get("machine") or record.get("host") or local_host()),
                         account=record.get("account"),
                         why=reasons.get(unit) or record.get("route_reason") or record.get("why"),
                         weighted_tokens=tokens, spend_basis=basis))
    return rows


def codex_runs(state, reasons, now, errors, *, only_prefix=None, keep_items=None):
    items = state.get("items")
    if items is None:
        # A saved Codex lane can omit items until its first tracked job.
        items = {}
    tracked = {str(Path(r["job"])): (iid, r) for iid, r in items.items() if r.get("job")}
    path = Path(LD.sdir(create=False)) / "codex_lane/jobs"
    try:
        jobs = sorted(path.iterdir())
    except FileNotFoundError:
        if tracked:
            raise
        # The lane creates its jobs directory when it sends its first job.
        jobs = []
    rows = []
    for job in jobs:
        tracked_iid, rec = tracked.get(str(job), (None, {}))
        sent = rec.get("state") == "sent"
        if only_prefix and not (job.name.startswith(only_prefix)
                                or str(tracked_iid or "").startswith(only_prefix)):
            continue
        in_keep = (keep_items is not None
                   and (tracked_iid in keep_items
                        or any(job.name == iid or job.name.startswith(iid + "-") for iid in keep_items)))
        if keep_items is not None and not sent and not in_keep:
            continue
        if not job.is_dir():
            continue
        # A result can finish today even when the run started before midnight.
        result_path = job / "result.json"
        try:
            end = result_path.stat().st_mtime
        except FileNotFoundError:
            end = None
        except OSError as exc:
            errors["Codex run records"] = f"{CNL}: {exc}"
            continue
        if rec.get("remote_finished_at"):
            end = rec["remote_finished_at"]
        if not sent and not in_keep and not finished_today(end, now):
            continue
        launch = read_value(errors, f"Codex run {job.name}", object_file, job / "job.json")
        if launch is None:
            continue
        if only_prefix and not str(launch.get("item") or "").startswith(only_prefix):
            continue
        result = rec.get("remote_result") if rec.get("host") else (CL.result_of(job) if end is not None else None)
        if end is not None and result is None:
            errors[f"Codex run {job.name}"] = f"{CNL}: {result_path} could not be read"
        if not result and not sent:
            continue
        status = (result or {}).get("state")
        if not status:
            alive = rec.get("remote_alive") if rec.get("host") else (CL.unit_alive(rec["unit"]) if rec.get("unit") else None)
            if alive is False:
                continue
            status = "running" if alive else "recorded live"
            if alive is None:
                errors["Codex unit status"] = f"{CNL}: systemd did not confirm all sent units"
        from gemini_lane import pool_of

        provider = "Gemini" if launch.get("provider") == "gemini" else "Codex"
        account = (launch.get("account") or pool_of(launch.get("model"))) if provider == "Gemini" else "codex"
        rows.append(dict(item=launch["item"], unit=rec.get("unit"), at=LP.epoch(launch.get("at")),
                         ended=end if result else None, status=status, provider=provider,
                         machine=rec.get("host") or ARCH, account=account,
                         why=reasons.get(rec.get("unit")) or launch.get("route_reason"),
                         weighted_tokens=None, spend_basis=UNMEASURED))
    return rows


GEMINI_HEADER = re.compile(r"^##\s+(\S+)\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+"
                           r"(\w+\s+\d+\s+\d\d:\d\d:\d\d)\s+P[SD]T\s+(\d{4})")
GEMINI_DATE = re.compile(r"^- Date:\s+(\d{4}-\d\d-\d\d\s+\d\d:\d\d)\s+P[SD]T\b", re.M)


def gemini_runs(now):
    text = (Path(OR.REPO) / OR.LOG).read_text(encoding="utf-8")
    rows = []
    for entry in OR.log_entries(OR.log_lines(text)):
        heading = entry.splitlines()[0]
        if not heading.startswith("## RIMMANDRAKE_"):
            continue
        timed = GEMINI_HEADER.match(heading)
        dated = GEMINI_DATE.search(entry)
        if timed:
            at = datetime.strptime(f"{timed[2]} {timed[3]}", "%b %d %H:%M:%S %Y")
        elif dated:
            at = datetime.fromisoformat(dated[1])
        else:
            continue
        ended = at.replace(tzinfo=AP.TZ).timestamp()
        if not finished_today(ended, now):
            continue
        machine = re.search(r"^- machine:\s*(Archmagi|SteveDesktop|Guardian|Work Desktop)\b", entry, re.M | re.I)
        rows.append(dict(item=heading.split()[1], at=None, ended=ended, status="reported",
                         provider="Gemini", machine=game_names.machine_id(machine[1]) if machine else None, account=None,
                         why=None, weighted_tokens=None, spend_basis=UNMEASURED))
    return rows


def whole_job_rows(state, records):
    units = {row["unit"]: row for row in records}
    rows = {}
    for iid, rec in ((state or {}).get("items") or {}).items():
        if not rec.get("direct") or not rec.get("request"):
            continue
        request = rec["request"]
        artifacts = rec.get("outside_paths") or []
        unit = units.pop(rec.get("unit"), None)
        machine = rec.get("host") or (ARCH if rec.get("unit") else request.get("preferred"))
        status, since, why = "queued", rec["queued_at"], rec.get("admission_why") or rec.get("why")
        if rec["state"] == "whole_returned":
            status, since = "ended", rec.get("ended") or rec["at"]
            copy = next((row["copy_error"] for row in artifacts if row.get("copy_error")), None)
            why = ". ".join(filter(None, (rec.get("outcome"), rec.get("result_path"), copy, why)))
        elif unit and unit["status"] == "running":
            status, since = "running", unit["at"]
        elif rec.get("remote_alive") and number(rec.get("remote_started_at")):
            status, since = "running", rec["remote_started_at"]
        elif unit and unit["ended"] is not None:
            status, since = "ended", unit["ended"]
        elif rec["state"] == "sent" and machine:
            why = f"pickup on {_shown(machine)} is unconfirmed. {why or ''}"
        rows[iid] = dict(item=iid, provider=request["provider"].capitalize(), machine=machine,
                         status=status, since=since, why=why, outside_paths=artifacts)
    historical = [dict(item=row["item"], provider=row["provider"], machine=row["host"],
                       status="running" if row["status"] == "running" else "ended",
                       since=row["ended"] or row["at"], why=None) for row in units.values()]
    return sorted([*rows.values(), *historical], key=lambda row: (
        row["status"] == "ended", row["status"] != "running", -(row["since"] or 0), row["item"]))


def given_world():
    """-> the World that the lane's tick folded and pickled for this plan (list_dispatch._world_for_child), or None when
    none was given or the file cannot be read: the plan then reads and folds the ledger itself."""
    path = os.environ.get(LD.ROUTER_WORLD_ENV)
    if not path:
        return None
    try:
        import pickle
        with open(path, "rb") as f:
            world = pickle.load(f)
    except Exception:  # noqa: BLE001 - a World that cannot be read is made again, never trusted
        return None
    return world if hasattr(world, "items") else None


def collect(*, scope="page", reserve=False):
    from whole_jobs import fleet_runs

    now = AP.clock()
    errors = {}
    page = scope == "page"
    history = page or scope == "agreement"
    if scope == "check-loads":
        dispatch = read_value(errors, "Claude lane", LD.saved_status)
        cfg = read_value(errors, "Dispatcher settings", LD.load_cfg)
        return dict(machines=machines_of(dispatch, cfg, None, None, now, errors, loads_only=True), errors=errors)
    loaded = read_value(errors, "Account plan", AP.plan_in_force)
    policy, plan_note = loaded if loaded is not None else (None, None)
    if policy is None and plan_note:
        errors["Account plan"] = f"{CNL}: {plan_note.removeprefix(CNL + ': ')}"
    elif plan_note:
        errors["Account plan file"] = f"{CNL}: {plan_note}"
    raw = read_value(errors, "Claude meter", claude_readings, now)
    codex_meter = read_value(errors, "Codex meter", codex_reading, now)
    codex, stale = codex_meter if codex_meter is not None else (AP.reading(None, now), False)
    frame = read_value(errors, "Account plan facts", AP.gather, now, False)
    if frame is not None:
        frame = dict(frame, now=now, rows=raw, codex=codex)
    agy = read_value(errors, "Antigravity meter", agy_readings, now)
    accounts = account_rows(policy, frame, raw, codex, stale, now, errors, agy=agy, periods=page)
    burn = (read_value(errors, "Burn Mode", AP.burn_mode, policy, frame)
            if (page or reserve) and policy and frame is not None and raw is not None else None)
    planned_switch = (read_value(errors, "Planned Claude switch", planned_claude_switch, policy, frame, now)
                      if policy and frame is not None and raw is not None else None)
    dispatch = read_value(errors, "Claude lane", LD.saved_status)
    state = read_value(errors, "Codex lane", CL.saved_status)
    cfg = read_value(errors, "Dispatcher settings", LD.load_cfg)
    machines = machines_of(dispatch, cfg, frame, policy, now, errors, state=state)
    cl_state = read_value(errors, "Claude lane", claude_lane, dispatch) if dispatch is not None else None
    world = read_value(errors, "Ticket ledger (checkout)", given_world) if scope != "start" else None    # the lane's own World, when it passed one
    if world is None and scope != "start":
        evs = read_value(errors, "Ticket ledger (checkout)", model.read)
        world = read_value(errors, "Ticket ledger (checkout)", model.replay, evs) if evs is not None else None
    items = world.items if world is not None else None
    outside = outside_tickets(items) if page and items is not None else None
    offers = (read_value(errors, "Ready offers", offer_rows, items, dispatch, state, cfg, now, errors)
              if scope in ("page", "plan") and items is not None and cl_state is not None else None)
    if offers is None and scope in ("page", "plan"):
        errors.setdefault("Ready offers", f"{CNL}: needs both the ticket ledger and a full Claude lane reading")
    lane_rows = dispatch["items"] if cl_state is not None else None
    reasons = {r["unit"]: r["why"] for r in (lane_rows.values() if lane_rows is not None else ())
               if r.get("unit") and r.get("why") and r.get("decision") in ("launched", "codex_sent", "codex_landing")}
    import reserve_work as RW
    open_reserve = ({iid for iid, it in items.items()
                     if RW.is_reserve(iid) and getattr(it, "state", None) not in RW.CLOSED}
                    if reserve and not history and items is not None else None)
    records = read_value(errors, "Detached records", detached_records, errors)
    runs = []
    if records is not None:
        if not history:
            records = [r for r in records if (
                (r.get("status") in ACTIVE
                 and (r.get("env") or {}).get("RM_CONTROL_STAGE") in ("offline_build", "in_game"))
                or (reserve and RW.is_reserve(r.get("item"))
                    and (r.get("status") in ACTIVE or open_reserve is None or r.get("item") in open_reserve))
            )]
        for rec in records:
            if rec.get("status") in ACTIVE:
                rec["observed"] = DH.unit_reading(rec, now=now)
        detached = read_source(errors, "Detached records",
                               lambda: run_rows(records, reasons, now, errors, spend=history, keep_items=open_reserve))
        if detached.ok:
            runs.extend(detached.value)
    if state is not None and (history or reserve):
        codex_records = (read_source(errors, "Codex run records", codex_runs, state, reasons, now, errors)
                         if history else
                         read_source(errors, "Codex run records",
                                     lambda: codex_runs(state, reasons, now, errors,
                                                        only_prefix=RW.PREFIX, keep_items=open_reserve)))
        if codex_records.ok:
            runs.extend(codex_records.value)
    if history:
        gemini_records = read_source(errors, "Outside reviewer log", gemini_runs, now)
        if gemini_records.ok:
            runs.extend(gemini_records.value)
    whole = read_value(errors, "Whole jobs", fleet_runs, day_start(now)) if page else None
    if whole is not None:
        records, unread = whole
        errors.update({f"{machine} whole jobs": f"{CNL}: {why}" for machine, why in unread.items()})
    else:
        records = []
    runs.sort(key=lambda r: (r.get("ended") or r.get("at") or 0, r["item"]), reverse=True)
    waits = None if lane_rows is None else [
        {"item": i, "state": r.get("decision"), "why": r.get("why"), "until": LP.epoch(r.get("hold_until"))}
        for i, r in lane_rows.items() if r.get("stage") == "waiting" or
        r.get("decision") in ("codex_waits", "codex_parked", "codex_built", "slots_full", "machine_load", "pool_full")]
    import control as C
    route_marks = (read_value(errors, "Route marks", C.route_marks)
                   if C.route_marks_enabled()[0] else [])
    reservations = read_value(errors, "Reservations", active_reservations)
    gf_on, gf_why = CL.gemini_first_on()
    if gf_why.startswith(CNL):
        errors["Gemini-first switch"] = gf_why
    waiting_policy = WS.policy()
    waiting = []
    readiness_blocks = None
    stages_left = {}
    if waiting_policy.get("enabled"):
        try:
            waiting = list(WS.read()["waiting"].values())
        except (OSError, ValueError, KeyError) as exc:
            errors["Waiting starts"] = f"{CNL}: {exc}"
        try:
            import work_bundle as WB
            texts = LD.readiness_texts()
            readiness_blocks = {mod: list(WB.readiness_blocks({mod: text})) for mod, text in texts.items()}
            import maturation as MAT
            for mod in texts:
                rec = object_file(Path(LD.REPO) / "design" / "concepts" / mod / "version" / "stage_record.json")
                stage = rec.get("stage")
                names = list(MAT.WORDS)
                if stage in names:
                    stages_left[mod] = len(names) - names.index(stage)
        except Exception as exc:
            errors["Waiting dependencies"] = f"{CNL}: {exc}"
    return dict(schema=1, at=now, accounts=accounts, machines=machines,
                policy={"revision": policy.get("rev") if policy else None, "note": plan_note}, burn_mode=burn,
                lanes={"Claude": cl_state, "Codex": read_value(errors, "Codex lane", codex_lane, state, cfg),
                       "Outside reviewer": {"open": len(outside), "tickets": outside} if outside is not None else None},
                offers=offers, runs=runs, waits=waits, errors=errors,
                waiting_policy=waiting_policy, waiting=waiting, readiness_blocks=readiness_blocks, stages_left=stages_left,
                open_items=([i for i,it in items.items() if it.state not in ("done","dropped","superseded")]
                            if items is not None else None),
                whole_jobs=whole_job_rows(state, records) if page else [], route_marks=route_marks or [],
                reservations=reservations if reservations is not None else default_reservations(),
                gemini_first=gf_on, planned_claude_switch=planned_switch)


def pac(at, fmt="%a %H:%M %Z"):
    return datetime.fromtimestamp(at, AP.TZ).strftime(fmt) if number(at) else UNMEASURED


def compact(text, width=135):
    text = " ".join(str(text or "").split()).replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)",
                  lambda m: pac(AP.stamp(m[0])), text)
    text = re.sub(r"\s*\(\d\d:\d\dZ\)", "", text)
    text = re.sub(r"\$\s*\d[\d,.]*|\b\d[\d,.]*\s+(?:USD|dollars)\b", "provider budget", text)
    return text if len(text) <= width else text[:width - 1] + "…"


def allowance_cell(periods):
    out = []
    for idx, row in enumerate(periods):
        line = row["line"]
        detail = f"{line:g}% line" if number(line) else compact(row.get("note")) or "line unknown"
        if number(line) and number(row["line_end"]) and row["line_end"] != line:
            detail = f"{line:g}→{row['line_end']:g}% line"
        for note in dict.fromkeys((row.get("note"), row.get("end_note"))):
            if note and note.startswith(CNL) and compact(note) != detail:
                detail += f", {compact(note)}"
        if len(periods) > 1:
            key, at = ("to", row["end"]) if idx == 0 else ("from", row["start"])
            detail += f" {key} {pac(at, '%H:%M')}"
        if row["await_meter"]:
            detail += ", await fresh meter"
        elif row["room_pts"] is not None:
            detail += f", {row['room_pts']:g} pts" + (" if unchanged" if row["conditional"] else "")
        out.append(detail)
    return " / ".join(out) or UNMEASURED


def meter_cell(row):
    if (row.get("why") or "").startswith(CNL):
        return CNL
    age = row.get("age_min")
    mark = row["state"] + (" STALE" if row.get("stale") else "")
    if number(age):
        mark += f" {age:g}m"
    if (reset := (row.get("session") or {}).get("closed_until")) is not None:
        mark += f", 5-hour window exhausted until {pac(reset)}"
    if number(row.get("left")):
        return f"{row['left']:g}% LEFT ({mark})"
    if number(row.get("last_left")):
        return f"{row['last_left']:g}% last seen ({mark})"
    return mark + (" · window reset" if row.get("reset_passed") else "")


def codex_idle(snapshot, shadow):
    lane = snapshot["lanes"].get("Codex")
    if not lane or lane["states"].get("sent"):
        return ""
    meter = snapshot["accounts"]["codex"]
    if snapshot.get("offers") is None:
        return f"Codex idle at last tick · {CNL}: ready offers"
    if not snapshot["offers"]:
        why = "no ready ticket"
    elif any(row["provider"] == "Codex" for row in shadow):
        why = "ready Codex work in the shadow plan"
    elif not any(o.get("codex_only") or o.get("test_proven") for o in snapshot["offers"]):
        why = "no ready Codex ticket"
    else:
        why = "ready work waits for Codex room"
    if meter.get("stale"):
        why += " · a fresh Codex meter is due"
    return "Codex idle · " + why


def spend_line(runs, now, incomplete=False):
    spend = defaultdict(int)
    unknown = 0
    for rec in runs:
        if not finished_today(rec["ended"], now):
            continue
        tokens = rec["weighted_tokens"]
        if tokens is None or rec["spend_basis"] == "v1_bound":
            unknown += 1
            continue
        pool = rec["account"] or f"{rec['provider']} / unattributed"
        spend[pool] += tokens
    parts = [f"{pool} {tokens:,} weighted tokens" for pool, tokens in sorted(spend.items())]
    if unknown:
        parts.append(f"{unknown} run(s) UNMEASURED")
    if incomplete:
        parts.append(f"{CNL} for complete spend")
    return "Recorded spend on runs ended today · " + (" · ".join(parts) if parts else UNMEASURED)


def count_text(counts):
    return ", ".join(f"{key} {value}" for key, value in sorted(counts.items())) or "none"


def machine_line(name, host):
    from gemini_lane import WORK_DESKTOP

    if name == WORK_DESKTOP:
        wait = host.get("gemini_why")
        if wait:
            return f"{_shown(name)} · Gemini whole jobs wait · {compact(wait)}"
        return f"{_shown(name)} · Gemini whole-job worker has room · load {host['load']:g} MEASURED"
    account, load, slots = host["live_account"], host.get("load"), host["free_slots"]
    login = account + (" (stale notice)" if host.get("account_stale") else "") if account else CNL
    return (f"{_shown(name)} · {login} · load {f'{load:.1f}' if number(load) else CNL} · "
            f"{str(slots) + ' free Claude slots' if slots is not None else CNL}"
            + (" (last tick, stale)" if host.get("slots_stale") and slots is not None else ""))


def destination(row):
    return " / ".join(_shown(row.get(k)) or UNMEASURED for k in ("machine", "provider", "account"))


def route_preview(runs):
    """One recent route per provider first, then additional rows when space remains."""
    by_provider = {}
    for row in runs:
        by_provider.setdefault(row["provider"], row)
    preview = list(by_provider.values())[:SCREEN_ROWS]
    if len(preview) < SCREEN_ROWS:
        preview.extend(row for row in runs if row not in preview)
    return preview[:SCREEN_ROWS]


def route_line(row, width=80):
    return (f"- {pac(row.get('ended') or row.get('at'), '%a %H:%M')} · {row['item']} · "
            f"{destination(row)} · {row.get('status') or UNMEASURED} · "
            f"{compact(row.get('why') or 'route reason UNMEASURED', width)}")


def shadow_line(row):
    place = "WOULD " + destination(row) if row["provider"] else "WAIT"
    return f"- {row['item']} · {place} · {compact(row['why'])}"


def render(snapshot, *, shadow=None):
    now = snapshot["at"]
    today, tomorrow = pac(now, "%a %b %d"), pac(day_start(now, 1), "%a %b %d")
    out = [f"# Work router · {pac(now, '%a %b %d %H:%M %Z')}", "",
           f"| Account | Meter | Today {today} | Tomorrow {tomorrow} | Next reset |",
           "| --- | --- | --- | --- | --- |"]
    for name, row in snapshot["accounts"].items():
        days = row.get("periods") or ([], [])
        reset = pac(row.get("reset"))
        if row.get("reset_approximate") and reset != UNMEASURED:
            reset = "≈ " + reset
        out.append(f"| {row['provider']} {name} | {meter_cell(row)} | "
                   f"{allowance_cell(days[0])} | {allowance_cell(days[1])} | {reset} |")
    gemini = snapshot["accounts"].get("agy") or {}
    if gemini.get("budget_basis") and gemini.get("left") is None:
        out.extend(["", f"Gemini budget assumption · {gemini['budget_basis']} shared by "
                         + " and ".join(gemini["hosts"])])
    errors, runs, waits = snapshot["errors"], snapshot["runs"], snapshot["waits"]
    incomplete = any(source in ("Detached records", "Codex lane", "Outside reviewer log")
                     or source.startswith("Codex run ") for source in errors)
    out.extend(["", spend_line(runs, now, incomplete)])
    for name, host in snapshot["machines"].items():
        out.append(f"- {machine_line(name, host)}")
    lanes = snapshot["lanes"]
    codex, claude, outside = (lanes.get(name) for name in ("Codex", "Claude", "Outside reviewer"))
    out.append("- Lanes · Codex " + (count_text(codex["states"]) if codex else CNL)
               + " · Claude " + (f"{claude['ready']} ready, {claude['running']} running" if claude else CNL)
               + " · Outside reviewer " + (f"{outside['open']} open" if outside else CNL))
    risk = {name: row["at_risk_pts"] for name, row in (snapshot.get("burn_mode") or {}).get("accounts", {}).items()
            if row.get("state") == "on"}
    if risk:
        out.append("- At risk before reset · " + " · ".join(f"{name} {pts:g} pts" for name, pts in risk.items()))
    if snapshot.get("whole_jobs"):
        out += ["", "**Whole jobs**"]
        for job in snapshot["whole_jobs"]:
            destination = job["provider"] + (f" on {_shown(job['machine'])}" if job["machine"] else "")
            since = pac(job["since"], "%a %H:%M %Z")
            reading = f" · since {since} (MEASURED)" if since != UNMEASURED else f" · since {UNMEASURED}"
            why = f" · {compact(job['why'], 240)}" if job.get("why") else ""
            out.append(f"- {job['item']} · {destination} · {job['status']}{reading}{why}")
    shadow = plan(snapshot) if shadow is None else shadow
    shown_runs = route_preview(runs)
    route_count = f"{len(runs)} recorded live or ended today"
    if incomplete:
        route_count = f"{CNL} for all sources" + (f" · {route_count}" if runs else "")
    out += ["", f"**Routes** · {route_count}"]
    out.extend(route_line(row) for row in shown_runs)
    offer_count = f"{CNL} (shadow rows)" if snapshot["offers"] is None else f"{len(shadow)} shadow rows"
    wait_count = f"{CNL} (recorded waits)" if waits is None else f"{len(waits)} recorded waits"
    out += ["", f"**Shadow plan and waits** · {offer_count}, {wait_count}"]
    idle = codex_idle(snapshot, shadow)
    if idle:
        out.append(f"- {idle}")
    out.extend(shadow_line(row) for row in shadow[:SCREEN_ROWS])
    if waits:
        by_state = defaultdict(list)
        for row in waits:
            by_state[row["state"] or UNMEASURED].append(row)
        states = sorted(by_state, key=lambda key: (key != "codex_waits", -len(by_state[key]), key))
        for state in states[:2]:
            group = by_state[state]
            wait = sorted(group, key=lambda r: (r["until"] is None, r["until"] or 0, r["item"]))[0]
            until = f" to {pac(wait['until'])}" if wait["until"] else ""
            label = f"{len(group)} {state.replace('_', ' ')}{until}"
            out.append(f"- {label} · e.g. {compact(wait['why'], 85) or UNMEASURED}")
    if errors:
        out += ["", "**Read gaps** · " + " · ".join(f"{name.replace(STEVE, _shown(STEVE))} {compact(why, 100)}"
                                                    for name, why in sorted(errors.items()))]
    detail = []
    if len(runs) > len(shown_runs):
        detail += ["", "**Recorded routes**", ""]
        detail.extend(route_line(row, width=300) for row in runs)
    if len(shadow) > SCREEN_ROWS:
        detail += ["", "**More shadow decisions**", ""]
        detail.extend(shadow_line(row) for row in shadow[SCREEN_ROWS:])
    if waits:
        detail += ["", "**Recorded waits**", ""]
        detail.extend(f"- {row['item']} · {row['state']} · {compact(row['why'], 200) or UNMEASURED}"
                      for row in waits)
    if detail:
        out += ["", "<details>", "<summary>Route, shadow and wait details</summary>", *detail, "", "</details>"]
    return "\n".join(out) + "\n"


REPLAY_FIXTURE = Path(__file__).resolve().parents[3] / "design/specs/2026-12-01-work-router/dec1_replay.json"


def replay(fixture):
    """Compare recorded starts with today's shared starter check and count measured reset room."""
    if fixture.get("schema") == "waiting-starts/1":
        import waiting_replay
        return waiting_replay.replay(fixture, fixture.get("proposal"))
    import start_check
    from whole_jobs import room_refusal

    wrong = []
    for event in fixture["starts"]:
        if event["ordered"] == event["started"]:
            continue
        at = datetime.fromisoformat(event["at"]).timestamp()
        verdict = start_check.check_facts({"provider": event["ordered"]}, at, starter=event["started"])
        wrong.append(dict(event, new_verdict=verdict.kind if verdict else "allowed"))
    resets = fixture["resets"]
    complete = bool(resets) and all(r.get("source") and isinstance(r.get("waited"), bool)
                                    and number(r.get("left")) and number(r.get("line")) for r in resets)
    points = sum(max(0, r["left"] - r["line"]) for r in resets if r["waited"]) if complete else None
    evening = []
    for event in fixture.get("evening_sends", ()):
        load = event.get("pickup_load")
        verdict = "UNMEASURED"
        if number(load):
            why = room_refusal({"machine_load_per_core": 1}, {"load": load, "cores": event.get("cores")})
            verdict = "queued" if why else "room"
        evening.append(dict(event, pickup_now=verdict))
    return dict(date=fixture["date"], wrong_starts=wrong, points_erased=points,
                reset_gap=None if complete else fixture.get("reset_gap", "reset or ready work could not be read"),
                evening_sends=evening, evening_gap=fixture.get("evening_gap"))


def ticket_is_published(item):
    from codex_host import SSH_READ_S

    def git(*args):
        return subprocess.run(["git", *args], cwd=LD.REPO, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=SSH_READ_S)

    # Ledger file events have an id, while older spawn events use name.
    pattern = rf'"(id|name)"[[:space:]]*:[[:space:]]*"{re.escape(item)}"'

    def on_origin():
        reading = git("grep", "-h", "-E", "-e", pattern, "origin/main", "--",
                      "infrastructure/state/ledger/events.jsonl", "infrastructure/state/ledger/events/")
        if reading.returncode == 1:
            return False
        if reading.returncode:
            raise ValueError(reading.stderr.strip() or "could not read the origin/main ledger")
        for line in reading.stdout.rstrip("\n").split("\n"):
            event = json.loads(line)
            if ((event.get("event") == "file" and event.get("id") == item) or
                    (event.get("event") == "spawn" and event.get("name") == item)):
                return True
        return False

    if on_origin():
        return True
    fetched = git("fetch", "--quiet", "origin", "main")
    if fetched.returncode:
        raise ValueError(fetched.stderr.strip() or "could not refresh origin/main")
    return on_origin()


def preview_send(item, provider, model=None, host=None, ordered_fix=None):
    """Check the ticket itself before a whole-job pickup, without taking a claim."""
    import gemini_lane as GL
    from whole_jobs import refusal

    if provider == "gemini":
        model = model or GL.DEFAULT_MODEL
        if not GL.usable_model(model):
            return dict(item=item, decision="refused",
                        why="agy work requires a gemini- or claude- model listed by 'agy models'")
    now = AP.clock()
    identity = {"provider": provider, "model": model}
    if ordered_fix:
        identity["ordered_fix"] = ordered_fix
    why = refusal(CL.hand_facts(item, now, **identity), item, provider, now, model=model, host=host)
    return dict(item=item, decision="refused" if why else "admissible",
                why=why or "ticket gates pass; pickup still checks machine and account room")


def agreement(log, runs):
    """RIMMANDRAKE_MEASURE_ROUTER_PLAN_AGAINST_REAL_PLACEMENT: join each real launch (a run row: item, at, provider,
    machine) to the LAST plan row for its item in a log taken at or before the launch (`record_plan`'s lines). Counts, each
    launch in exactly one: agree, provider_differs, machine_differs (same provider), planned_to_wait (the plan placed
    nothing and the launch happened anyway), no_plan_before (no plan row for the item at or before the launch: not
    agreement). A launch with no start time is counted no_plan_before: it cannot be joined."""
    lines = sorted((line for line in log if number(line.get("at"))), key=lambda line: line["at"])
    out = dict(launches=0, agree=0, provider_differs=0, machine_differs=0, planned_to_wait=0, no_plan_before=0)
    latest = {}
    cursor = 0
    ordered_runs = sorted(runs, key=lambda r: r["at"] if number(r.get("at")) else float("-inf"))
    for run in ordered_runs:
        out["launches"] += 1
        planned = None
        if number(run.get("at")):
            while cursor < len(lines) and lines[cursor]["at"] <= run["at"]:
                for row in lines[cursor].get("rows") or ():
                    latest[row.get("item")] = row
                cursor += 1
            planned = latest.get(run.get("item"))
        if planned is None:
            out["no_plan_before"] += 1
        elif planned.get("provider") is None:
            out["planned_to_wait"] += 1
        elif planned.get("provider") != run.get("provider"):
            out["provider_differs"] += 1
        elif planned.get("machine") != run.get("machine"):
            out["machine_differs"] += 1
        else:
            out["agree"] += 1
    return out


def record_plan(snapshot, path=None, *, rows=None):
    """RIMMANDRAKE_MEASURE_ROUTER_PLAN_AGAINST_REAL_PLACEMENT: keep this cycle's plan rows, with the snapshot time, in
    the jsonl named by RM_ROUTER_PLAN_LOG (the page unit sets it; no variable, no log), so a later read can join each
    real placement to the last plan before it. One line per cycle, only the route fields and the plan's own reason (`why`, cut to
    200 characters: without it a launch that the plan placed nowhere cannot be judged right or wrong). A log that cannot be written
    never fails the page: the page is the product, and the missing line shows as a gap in `at`."""
    path = path or os.environ.get("RM_ROUTER_PLAN_LOG")
    if not path:
        return
    try:
        rows = plan(snapshot) if rows is None else rows
        rows = [dict({k: r.get(k) for k in ("item", "machine", "provider", "account")},
                     why=str(r.get("why") or "")[:200]) for r in rows]    # cut-ok: the plan log's reason is a 200-character line by its own docstring
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path, encoding="utf-8") as f:
                previous = [json.loads(line) for line in f if line.strip()]
        except FileNotFoundError:
            previous = []
        # Keep today's samples, or the longer window needed by a run still in this snapshot.
        cutoff = min([day_start(snapshot["at"]), *[r["at"] for r in snapshot.get("runs") or () if number(r.get("at"))]])
        relevant = snapshot.get("open_items")
        relevant = (set(relevant) | {r["item"] for r in snapshot.get("runs") or ()}) if relevant is not None else None
        baseline = {}
        recent = []
        for line in sorted(previous, key=lambda line: line["at"]):
            if line["at"] >= cutoff:
                recent.append(line)
            else:
                for row in line.get("rows") or ():
                    if relevant is None or row["item"] in relevant:
                        baseline[row["item"]] = (line["at"], row)
        before = defaultdict(list)
        for at, row in baseline.values():
            before[at].append(row)
        kept = [dict(at=at, rows=before[at]) for at in sorted(before)] + recent
        kept.append(dict(at=snapshot["at"], rows=rows))
        # Replace one complete log; a failed write leaves the previous complete log available.
        pending = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=os.path.dirname(path), delete=False) as f:
                pending = f.name
                for line in kept:
                    f.write(json.dumps(line, allow_nan=False) + "\n")
            os.replace(pending, path)
        finally:
            if pending and os.path.exists(pending):
                os.unlink(pending)
    except (OSError, ValueError, KeyError) as exc:
        print(f"plan log not written: {exc}", file=sys.stderr)


def main(argv=None):
    from gemini_lane import WORK_DESKTOP
    import ledger_index     # the ledger's read and fold (page, plan without a given World) are the kept current state
    ledger_index.share()    # (design/specs/2026-12-12-ledger-current-state/boundary.md)

    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for command in ("snapshot", "page"):
        subs.add_parser(command)
    subs.add_parser("check-loads", help="exit 1 when any reachable machine has no load or load_line reading")
    plan_p = subs.add_parser("plan")
    plan_p.add_argument("--admit", action="store_true", help="apply the shared waiting queue before a lane starts work")
    plan_p.add_argument("--bundles", help="JSON file (or '-' for stdin) of grouped work bundles to route once each")
    subs.add_parser("agreement", help="the plan log against the launches of today (runs the snapshot read)")
    subs.add_parser("replay").add_argument("fixture", nargs="?", type=Path)
    send = subs.add_parser(
        "send",
        help="send an open ticket as a whole item (offline, or bridge on Archmagi with an agy claude- model)",
        description=("Send an open ticket as a whole item. Offline tickets run on any permitted host. "
                     "With --provider gemini, --model accepts a gemini- or claude- model listed by 'agy models' "
                     "(refusing orchestrator and unknown names); claude- models book to the agy claude+gpt pool "
                     "(not the gemini pool) and may take bridge work on Archmagi."),
    )
    send.add_argument("item")
    send.add_argument("--provider", choices=("codex", "gemini"), default="codex")
    send.add_argument("--brief", type=Path)
    send.add_argument("--ordered-fix", metavar="WHY",
                      help="Conductor window or owner only: order a fix past a mod Temporary Stop; "
                           "carry who ordered it and why into the job control spec for its fresh reader and judges. "
                           "Standing holds and OWNER holds still bind.")
    send.add_argument("--dry-run", action="store_true", help="read the ticket gates without starting or queuing work")
    send.add_argument("--host", type=game_names.machine_id, choices=(ARCH, STEVE, WORK_DESKTOP),
                      help="Archmagi, Guardian (SteveDesktop, its old name, still works) or Work Desktop")
    send.add_argument("--sandbox", choices=CL.SANDBOXES)
    send.add_argument(
        "--model",
        help="choose an agy model listed by 'agy models' (gemini-* for the agy gemini pool, "
             "or claude-* for the agy claude+gpt pool; a claude- model on Archmagi may take bridge work)",
    )
    withdraw = subs.add_parser(
        "withdraw",
        help="remove a queued whole-job request that has no attempt",
        description="Remove a queued whole-job request that has no attempt and return any owned hands_off.txt block.",
    )
    withdraw.add_argument("item")
    withdraw.add_argument("--why", default="", help="reason for withdrawing the queued request")
    withdraw.add_argument("--dry-run", action="store_true", help="check withdrawal eligibility without changing state")
    args = parser.parse_args(argv)
    if args.command == "withdraw":
        from whole_jobs import withdraw as withdraw_whole

        try:
            receipt = withdraw_whole(args.item, why=args.why, dry_run=args.dry_run)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"COULD NOT LOOK: whole-job withdraw: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(receipt))
        return 0 if receipt["decision"] in ("withdrawn", "would_withdraw") else 4
    if args.command == "send":
        from whole_jobs import send as send_whole

        try:
            brief = args.brief.read_text(encoding="utf-8") if args.brief else ""
            refused, order_extra = DH.hand_order_pass(args)
            if refused:
                receipt = dict(item=args.item, decision="refused", why=refused)
            elif not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", args.item):
                receipt = dict(item=args.item, decision="refused", why="No job started. Give a ledger item ID.")
            elif not ticket_is_published(args.item):
                receipt = dict(item=args.item, decision="refused",
                               why="No job started. The ticket is missing from origin/main. "
                                   "Publish its existing ledger filing and any item prose with ./publish, then retry.")
            elif args.dry_run:
                receipt = preview_send(args.item, args.provider, model=args.model, host=args.host, **order_extra)
            else:
                receipt = send_whole(args.item, args.provider, brief, args.host, args.sandbox, args.model, **order_extra)
                if receipt.get("why") == "no open ledger item":
                    receipt["why"] = ("No job started. The Workshop has no open ledger item with this ID. "
                                      "If it was just published, retry after the Workshop checkout syncs.")
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"COULD NOT LOOK: whole-job send: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(receipt))
        return 0 if receipt["decision"] in ("admissible", "queued", "codex_sent", "gemini_sent") else 4
    if args.command == "replay":
        print(json.dumps(replay(object_file(args.fixture or REPLAY_FIXTURE)), indent=2, allow_nan=False))
        return 0
    snapshot = collect(scope=args.command if args.command in ("plan", "agreement", "check-loads") else "page")
    if args.command == "check-loads":
        from test_process import under_test
        remote = snapshot.get("machines", {}).get(STEVE) or {}
        measured = number(remote.get("load")) and number(remote.get("load_line"))
        reach = None if under_test() else {ARCH: True, STEVE: measured or _probe_remote_reachable(STEVE).ok}
        failures = machine_load_check(snapshot, reachable=reach)
        if failures:
            for line in failures:
                print(line, file=sys.stderr)
            return 1
        parts = [f"{_shown(n)} load={h.get('load')} line={h.get('load_line')}"
                 for n, h in (snapshot.get("machines") or {}).items()
                 if n in (ARCH, STEVE) and _machine_reachable(n, h or {}, reachable=reach)]
        print("OK: " + ", ".join(parts))
        return 0
    if args.command == "agreement":
        path = os.environ.get("RM_ROUTER_PLAN_LOG")
        if not path or not os.path.exists(path):
            print(f"{CNL}: no plan log at {path or 'RM_ROUTER_PLAN_LOG (unset)'}; the page unit writes it", file=sys.stderr)
            return 2
        try:
            with open(path, encoding="utf-8") as f:
                log = [json.loads(line) for line in f if line.strip()]
        except (OSError, ValueError) as exc:
            print(f"{CNL}: plan log: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(agreement(log, [r for r in snapshot.get("runs") or () if r.get("at") is not None]),
                         indent=2, allow_nan=False))
        return 0
    if args.command == "page":
        shadow = plan(snapshot)
        print(render(snapshot, shadow=shadow), end="")
        record_plan(snapshot, rows=shadow)
    else:
        if args.command == "plan" and getattr(args, "bundles", None):
            raw_b = sys.stdin.read() if args.bundles == "-" else Path(args.bundles).read_text(encoding="utf-8")
            parsed = json.loads(raw_b)
            bundles = parsed.get("bundles") if isinstance(parsed, dict) else parsed
            if not isinstance(bundles, list):
                raise ValueError("--bundles must be a JSON list or an object with a 'bundles' list")
            snapshot = dict(snapshot, bundles=bundles)
        result = snapshot if args.command == "snapshot" else dict(schema=snapshot["schema"], at=snapshot["at"],
                                                                 rows=plan(snapshot, apply_starts=getattr(args, "admit", False)), errors=snapshot["errors"])
        if args.command == "plan" and getattr(args, "admit", False):
            try:    # the live plan lifts the marks it left; a failed lift never fails the plan (the next plan finds it again)
                result["lifted"] = lift_left_orders(result["rows"])
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                result["errors"] = dict(result["errors"], **{"Provider marks": f"{CNL}: lifting left marks: {exc}"})
        print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
