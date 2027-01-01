#!/usr/bin/env python3
"""ops_watch: the Dispatcher's deterministic measurement arm for Operations (V3_ROLES_BUILD_EIGHT_CHAIRS_ONE_TABLE).

The owner, 2026-10-26: "I am most eager to have a competent agent appearing to check the spend of all the accounts
including CODEX, SteveDesktop's operation... monitor the disk." and (ledger 2026-10-27T05:59:41Z) Operations "should
just have those things automatically gathered for it, so it's not constantly burning tokens gathering it all up for
every question considered." So this program, with no AI, as the metronome's sense phase, listed in
rimflow/dispatcher_schedule.json "measure":

  GATHER   one record per metric family, reusing the instruments that already exist:
             accounts    account_usage.read_now() + slot_allocator.slope(): week % left, hours to reset, runway;
                         and the fleet's (fleet_readings): its summed burn, the hours until the account plan has no
                         account for it (fleet_stop_h), each account's runway were the fleet moved there (moved_runway)
                         and the points of burn the week ahead finds no account for before the first refill
                         (fleet_unserved_pts, fleet_unserved_reading)
             codex       sim/csuite_codex_limits.readings(): the weekly window's used %, reset, runway
             steve       Guardian: its Claude seats, who holds and waits for its games, their memory, its work disk
             testing     how long the runner clones have run older code than origin/main holds
             disk        free GB on / (WSL ext4), C:, D:; D: used GB (agent storage growth); scratch under the reaper
                         (the last line of rm-scratch-reap's runs.jsonl, written hourly: no 160 s dry run here)
                         clones outside the pool cap (scratch_outside: the reaper's sanity record, read only)
                         machine load: each machine's 1/5/15 minute load averages (here, and each host of
                         run_host.HOSTS over ssh) against its line (rimflow/machine_line.py), and how many stay over it
             timers      systemctl --user: failed units, timers overdue
             flow        the rimflow ledger (the dispatch clone's local origin/main):
                         closes and verify passes in 24 h, lapsed leases
             tps         tps_record.py --json: tick ratio, stalls, coverage
             production  every stream measure (rm-streams-collect's series.jsonl, reused, not recomputed)
             seats       idle_with_work_min: how long a seat has sat idle through rings it did not answer with work, from
                         the Dispatcher's journal.jsonl and state.json (OP2); blind when either is missing or frozen
   STORE   JSONL, one file per family: $RM_OPS_WATCH_DIR/series/<family>.jsonl (default
           D:\\ClaudeWork\\rimmandrake\\ops_watch), appended each pass and trimmed to series_days + 1 about once a
           day (trim_series). Every point is {v, m: MEASURED|ESTIMATE|UNMEASURED, why?, unit?}.
           An instrument that errors writes UNMEASURED with the error, never 0.
   RANGES  the rules' ranges block (OP1): each metric's idle, sane, distressed, emergency classes with owner, ack_within_min
           and max_age_min. The seats verdict reads it; each reading carries its class. `lint` refuses a
           metric short of any of these, and so does load_rules, which then keeps the last good copy and flags it.
   FLAG    Andon rules from ops_watch_rules.json over MEASURED points: band (outside the 7-day mean +/- 3 sigma),
           run (n same-direction changes), silent (a series that stopped being MEASURED), target (a line crossed).
           Each flag names the series and the window. flags.json keeps when each flag first opened.
   WORSE   an alarm still crossed re-raises when its severity rises or its value passes the target's stated `worse` step
           ({"factor": 2} doubling, {"add": 50}), measured from the worst value told (ALARM_REPEAT_FIX_BREAK_ON_WORSE).
   ALARM   a target with alarm true files ONE rimflow item when its condition is NEW (alarms.json dedupes; it re-arms
           only after the condition clears; a failed filing stays PENDING and is retried next pass). Filed as RUNNER
           from the dispatch clone (its ledger_publish.py) under QHOME/ingest.lock. Only with --file-alarms.
   HAND    status.json (every current point: slot_allocator.py reads it), digest.json and digest.md: per KPI the
   OVER    current value, its mark, the change over 24 h and 7 d, and its open flags; one cheap read for Operations.
           digest_blind.md: an ALLOW-LIST (BLIND_KEYS: machine health, disk, stalls, flow, production output
           counts) and only their alarms and flags; everything else is withheld by default, and any line holding a
           token_talk term is dropped too: the only digest the token-blind roles read (review U N2, review V V1).
           Account and runway alarms (TOKEN_FAMILIES) are Operations': kept in alarms.json, never filed as items.

    python3 src/RimMandrake/Utils/ops_watch.py run [--file-alarms]   one pass (the timer passes --file-alarms)
           a --family pass without --compose is a sample: refused on the live store and refused --file-alarms
    python3 src/RimMandrake/Utils/ops_watch.py digest                 print digest.md
    python3 src/RimMandrake/Utils/ops_watch.py backfill               seed production from rm-streams-collect' history
"""
import argparse
import fnmatch
import importlib.util
import inspect
import contextlib
import json
import math
import os

os.environ.setdefault("RIMFLOW_MACHINE_MINT", "1")  # machine minter: fixed alarm prefixes, see rimflow/model.py mint_problems
import re
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

_SETTINGS_MODULE = str(Path(__file__).resolve().parents[1] / "rimflow")
if _SETTINGS_MODULE not in sys.path:
    sys.path.insert(0, _SETTINGS_MODULE)
from enomem_read import retry_read  # noqa: E402
import game_names  # noqa: E402  the one list of games
import removed_readings as RR  # noqa: E402  the readings taken out on purpose
from settings_source import settings_path  # noqa: E402

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE / "ops_core", HERE / "sim"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

SCHEMA = "rm.ops_watch/1"
HOUR = 3600.0
DAY = 24 * HOUR
# the readings taken out on purpose: their old keys never read as silent and their alarms leave
REMOVED_FAMILIES, REMOVED_KEYS, removed_key = RR.FAMILIES, RR.KEYS, RR.removed
FAMILIES = ("accounts", "codex", "steve", "testing", "disk", "timers", "flow", "tps", "production",
            "companion", "seats", "queues", "wrapup", "maturation", "pager")


LIVE_OPS_DIR = "/mnt/d/ClaudeWork/rimmandrake/ops_watch"


def ops_dir() -> Path:
    return Path(os.environ.get("RM_OPS_WATCH_DIR", LIVE_OPS_DIR))


def live_store() -> bool:
    """Whether ops_dir() is the store the allocator, the Dispatcher and the alarms read (RM_OPS_WATCH_LIVE_DIR names
    it, default LIVE_OPS_DIR; a selftest points it at its own dir to prove the refusal)."""
    live = os.environ.get("RM_OPS_WATCH_LIVE_DIR", LIVE_OPS_DIR)
    try:
        return ops_dir().resolve() == Path(live).resolve()
    except OSError:
        return True     # cannot tell: treat it as live, so a partial pass refuses rather than eats the slot


class PartialPass(RuntimeError):
    """A limited (--family, no --compose) pass asked to write where the live readers look, or to file real alarms.
    Its status.json held only its own families, so role_launch refused a scheduled slot, and its fixture readings
    filed two false scratch alarms (STATUS_FIX_HALF_PASS_ATE_THE_SLOT). Only the metronome's compose pass is whole."""


def rules_path() -> Path:
    return Path(settings_path(os.environ.get("RM_OPS_WATCH_RULES", HERE / "ops_watch_rules.json")))


def qhome() -> Path:
    return Path(os.environ.get("TESTQ_QUEUE", "/mnt/d/ClaudeWork/rimmandrake/testq"))


def nonfinite_at(x, at="rules"):
    """-> the path of the first nonfinite number in a parsed JSON value, or None."""
    if isinstance(x, dict):
        return next(filter(None, (nonfinite_at(v, "%s.%s" % (at, k)) for k, v in x.items())), None)
    if isinstance(x, list):
        return next(filter(None, (nonfinite_at(v, "%s[%d]" % (at, i)) for i, v in enumerate(x))), None)
    return at if isinstance(x, float) and not finite(x) else None


CLASSES = ("idle", "sane", "distressed", "emergency")     # OP1's vocabulary; a metric fills the ones it can act on
ALARMED = ("distressed", "emergency")
SEVERITY = ("idle", "sane", "distressed", "emergency")      # the ranges classes, least to worst


def ranges_of(rules) -> dict:
    """The metrics of the ranges block, {} when there is none."""
    r = rules.get("ranges")
    return {k: v for k, v in r.items() if not k.startswith("_")} if isinstance(r, dict) else {}


def is_limit(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def metric_problem(key, m, metrics):
    """-> what is wrong with one metric of the ranges block, or None. Numeric classes are lower bounds, so they cannot
    gap or overlap; the lowest must be 0 or a reading could fall outside every class."""
    if not isinstance(m, dict):
        return "%s is not an object" % key
    if not isinstance(m.get("owner"), str) or not m["owner"].strip():
        return "%s has no owner" % key
    if not isinstance(m.get("why"), str) or not m["why"].strip():
        return "%s names no why" % key
    if not is_limit(m.get("max_age_min")) or m["max_age_min"] <= 0:
        return "%s has no max_age_min" % key
    cl = m.get("classes")
    if not isinstance(cl, dict) or not cl:
        return "%s fills no class" % key
    odd = sorted(set(cl) - set(CLASSES))
    if odd:
        return "%s fills unknown classes %s" % (key, odd)
    if any(c in cl for c in ALARMED) and (not is_limit(m.get("ack_within_min")) or m["ack_within_min"] <= 0):
        return "%s can read distressed or emergency and has no ack_within_min" % key
    specs = list(cl.values())
    if not all(isinstance(c, dict) and len(c) == 1 for c in specs):
        return "%s: a class is one of at_least, in, otherwise" % key
    if all("at_least" in c for c in specs):
        bounds = [c["at_least"] for c in specs]
        if not all(is_limit(b) for b in bounds) or len(set(bounds)) != len(bounds):
            return "%s: bounds are numbers and differ: %s" % (key, bounds)
        if min(bounds) != 0:
            return "%s: the lowest class starts at %s, not 0: a reading could fit no class" % (key, min(bounds))
    else:
        rest = [c for c in specs if c.get("otherwise") is True]
        lists = [c.get("in") for c in specs if "otherwise" not in c]
        if len(rest) != 1 or not all(isinstance(x, list) and x and all(isinstance(t, str) for t in x) for x in lists):
            return "%s: text classes are in-lists and exactly one otherwise" % key
    gates = m.get("idle_if") or []
    if not isinstance(gates, list) or not all(isinstance(g, str) for g in gates):
        return "%s: idle_if is a list of metric names" % key     # refused here, so load_rules keeps the last good copy
    for g in gates:
        gate = metrics.get(g)
        if not isinstance(gate, dict) or "idle" not in (gate.get("classes") or {}) or gate.get("idle_if"):
            return "%s: idle_if %s must name a metric that fills idle and has no idle_if of its own" % (key, g)
        if g.split(".", 1)[0] != key.split(".", 1)[0]:
            # stamp_ranges runs per family on that family's points alone: a gate from another family is never there,
            # so the metric would never be classed (and a verdict built on its class would skip it)
            return "%s: idle_if %s is another family's metric; a gate must share its family" % (key, g)
    return None


def ranges_problems(rules):
    """-> what `lint` and load_rules refuse: no ranges block, or any metric short of an owner, class, age or why."""
    r = rules.get("ranges")
    if not isinstance(r, dict):
        return ["no ranges block"]
    ms = ranges_of(rules)
    return [p for p in (metric_problem(k, ms[k], ms) for k in sorted(ms)) if p] or ([] if ms else ["the ranges block is empty"])


def base_class(m, v):
    """The class a reading falls in by value alone, None when it fits none."""
    cl = m["classes"]
    if isinstance(v, str):
        hit = [c for c, s in cl.items() if v in (s.get("in") or [])]
        return hit[0] if hit else next((c for c, s in cl.items() if s.get("otherwise")), None)
    if not is_num(v):
        return None
    fit = [(s["at_least"], c) for c, s in cl.items() if "at_least" in s and v >= s["at_least"]]
    return max(fit)[1] if fit else None


def read_class(ms, key, points):
    """The class of points[key] under the ranges metrics `ms`, or None: a reading not MEASURED has no class, and a
    gate not MEASURED leaves it unjudged, so nothing reads sane or idle on what was not seen."""
    p, m = points.get(key), ms.get(key)
    if not isinstance(p, dict) or not isinstance(m, dict) or p.get("m") != "MEASURED":
        return None
    gates = [read_class({g: ms.get(g)}, g, points) for g in m.get("idle_if") or []]
    return "idle" if "idle" in gates else None if None in gates else base_class(m, p.get("v"))


def stamp_ranges(points, rules):
    """Every reading the ranges block names carries its class, owner, ack_within_min and max_age_min. -> the keys of
    MEASURED readings that fit no class: a value the block did not foresee, flagged by the caller."""
    ms, lost = ranges_of(rules), []
    for k, m in ms.items():
        p = points.get(k)
        if not isinstance(p, dict) or not isinstance(m, dict) or not isinstance(m.get("classes"), dict):
            continue
        p["class"] = read_class(ms, k, points)
        p["owner"] = m.get("owner")
        p["max_age_min"] = m.get("max_age_min")
        if "ack_within_min" in m:
            p["ack_within_min"] = m["ack_within_min"]
        if p["class"] is None and p.get("m") == "MEASURED" and all(
                (points.get(g) or {}).get("m") == "MEASURED" for g in m.get("idle_if") or []):
            lost.append(k)
    return lost


def need_ranges(rules, keys):
    """-> why these metrics cannot be judged, or None: a limit that is missing must read blind, never sane."""
    ms = ranges_of(rules)
    bad = [k for k in keys if metric_problem(k, ms.get(k), ms)]
    return "the ranges block cannot judge %s" % ", ".join(bad) if bad else None


def load_rules(path=None) -> dict:
    """The rules, or the last good copy with `_load_error` set when the file is torn: a bad write to the rules must not
    stop every reading and alarm. With no good copy yet it raises, and the unit fails aloud."""
    last_good = ops_dir() / "rules_last_good.json"
    try:
        rules = json.loads(Path(settings_path(path or rules_path())).read_text(encoding="utf-8"))
        if not isinstance(rules, dict):
            raise ValueError("the rules file's root is not an object")
        sd = rules.get("series_days", 8)
        if isinstance(sd, bool) or not isinstance(sd, (int, float)) or not finite(sd) or sd <= 0:
            raise ValueError("series_days is not a positive number: %r" % (sd,))  # every pass needs it before any collector
        at = nonfinite_at(rules)
        if at:      # 1e309 parses as infinity: every comparison against that limit would silently stay false
            raise ValueError("%s is not a finite number" % at)
        if "ranges" in rules and ranges_problems(rules):      # a metric nobody answers for must not reach a pass
            raise ValueError("ranges refused: " + "; ".join(ranges_problems(rules)))
    except (OSError, ValueError) as e:
        saved = read_json(last_good)
        if not isinstance(saved, dict):
            raise
        saved["_load_error"] = "%s: %s" % (type(e).__name__, str(e))
        return saved
    try:
        atomic_json(last_good, rules)
    except OSError:
        pass            # the copy is a spare; the rules in hand are good
    return rules


def iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def finite(v):
    """math.isfinite that says False for a JSON integer too large for a float, instead of raising OverflowError."""
    try:
        return math.isfinite(v)
    except OverflowError:
        return False


def epoch(s):
    if s is None:
        return None
    if isinstance(s, bool):
        return None
    if isinstance(s, (int, float)):
        return float(s) if finite(s) else None
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (ValueError, OverflowError, OSError):
        return None


def M(v, unit=None, **x):
    p = {"v": v, "m": "MEASURED"}
    if unit:
        p["unit"] = unit
    if x:
        p["x"] = x
    return p


def E(v, why, unit=None, **x):
    p = {"v": v, "m": "ESTIMATE", "why": why}
    if unit:
        p["unit"] = unit
    if x:
        p["x"] = x
    return p


def U(why, unit=None):
    p = {"v": None, "m": "UNMEASURED", "why": why}
    if unit:
        p["unit"] = unit
    return p


def read_json_answer(p):
    """-> monitor_read Answer. A 9p ENOMEM refusal can outlast one 0.2 s retry (Designer sweep, 2026-12-02), so each
    attempt reads through enomem_read's three backed-off ENOMEM retries; monitor_read classifies and retries once."""
    import monitor_read as MR
    from enomem_read import read_json as read_enomem
    return MR.read_with_retry(lambda: read_enomem(p), retries=1, label=str(p))


def read_json(p):
    ans = read_json_answer(p)
    return ans.value if ans.ok else None


def runway(left_pct, rate_pct_h, hours_to_reset):
    """Hours the quota lasts at the burn rate / hours to the reset; capped at 10 (a quota not being spent)."""
    if left_pct is not None and left_pct <= 0:
        return 0.0          # spent: runs out now, whatever the rate (known even before there is a rate)
    if left_pct is None or rate_pct_h is None or hours_to_reset is None or hours_to_reset <= 0:
        return None         # an unknown burn is not "no burn"
    if not all(math.isfinite(x) for x in (left_pct, rate_pct_h, hours_to_reset)):
        return None         # NaN would pass min(10.0, NaN) as a full runway
    if rate_pct_h <= 0:
        return 10.0
    return round(min(10.0, (left_pct / rate_pct_h) / hours_to_reset), 2)


FRESH_WEEK_H = 6.0  # a week younger than this has its age floored here when its average burn is the rate
FLAT_H = 3.0        # a Codex meter unmoved this long up to now is flat: a real pause, not a gap between jobs
RECENT_H = 6        # a flat meter's burn is its slope over this many hours ending now
METER_STEP = 1.0    # the Codex meter counts whole points: a rise this small inside FLAT_H is still flat


def week_avg_rate(used_pct, hours_to_reset, week_h=168.0):
    """The week's average burn (% per h) and how it was got. A FRESH week (under FRESH_WEEK_H old) counts as
    FRESH_WEEK_H old: its own average over a few minutes is noise (1% in 10 min reads as a 0.1 runway), while
    reading it UNMEASURED made a just-reset, full account an alarm every tick (OPSWATCH_SILENCE_FRESH_WEEK_RUNWAY).
    The floor can understate the rate only inside those first hours, by at most FRESH_WEEK_H / age; a heavy early
    burn still reads low (30% in 3 h -> 5%/h). -> (rate | None, how | None)."""
    if used_pct is None or hours_to_reset is None:
        return None, None
    elapsed = week_h - hours_to_reset
    if elapsed >= FRESH_WEEK_H:
        return used_pct / elapsed, "the week's average burn (%.0f%% over %.0f h)" % (used_pct, elapsed)
    return used_pct / FRESH_WEEK_H, "a fresh week's burn (%.0f%% in its first %.1f h, counted over %.0f h)" % (
        used_pct, max(0.0, elapsed), FRESH_WEEK_H)


def flat_rate(readings, now, flat_h=FLAT_H, recent_h=RECENT_H):
    """The burn while the meter is flat, or None if it moved inside flat_h. Flat is within ONE point under today's value:
    the meter counts whole points and concurrent sessions report it a point apart, so one tick is no resumed burn
    (2026-12-27: one point after 7 h quiet put the refill burst's 24 h slope back, runway 10.0 -> 0.51, a false
    RUNWAY_LOW). Two points inside flat_h is a move. `readings` are (epoch, used %) of one
    weekly window, oldest first. Codex writes a reading only when used, so silence up to `now` counts as flatness;
    a slope over the readings alone ends at the last one and would keep the last burst's rate through the quiet.
    -> (% per h over the last recent_h ending now, time the meter came within a point of today's value) | None."""
    t, used = readings[-1]
    since = t
    for a, b in reversed(readings):
        if not 0 <= used - b <= METER_STEP:
            break
        since = a
    if (now - since) / HOUR < flat_h:
        return None
    start = now - recent_h * HOUR
    before = [b for a, b in readings if a <= start]
    base, base_t = (before[-1], start) if before else (readings[0][1], readings[0][0])
    return max(0.0, used - base) / ((now - base_t) / HOUR), since


def loan_runway(name, reading, rate, how, src, loan, live, now):
    """A lent account's runway against the loan, not the week. The loan is the line of the account's step in the
    account plan (its one home; account_plan.loan): its line schedule, its `when` window and any temporary line decide
    how much we may draw and until when, so extrapolating to his weekly reset measures nothing of ours. Open loan: x the
    hours the loan stays open that the allowance lasts at this burn. Closed loan (allowance 0: no step alive, at or under
    the line): nothing of ours to run out unless this machine is still on it, which is 0. The meter cannot tell his use
    from ours, so a closed loan with a burn and no live login here is his week, not an alarm.
    loan(name, left, h, now) -> (cap, why, open_h); None when the plan cannot be read.
    reading: {"left", "used", "h"}; live: this machine's account label, or None when unknown."""
    unit = "x the time to the end of the loan"
    def mark(v, why, **x):
        return M(v, unit, why=why, **x) if src == "MEASURED" else E(v, why + "; the reading is an ESTIMATE", unit, **x)
    h = reading["h"]
    if h is None:
        return U("no reset time, so the loan cannot be placed")
    if loan is None:
        return U("the account plan cannot be read, so the loan of %s is unknown" % name)
    cap, why, open_h = loan(name, reading["left"], h, now)
    if cap > 0 and open_h > 0:
        rw = runway(cap, rate, open_h)
        if rw is None:
            return U("the loan is open and no burn rate is known: " + why)
        extra = {"rate_pct_h": round(rate, 3), "loan_left_pct": round(cap, 1), "loan_h_left": round(open_h, 1)}
        if src == "MEASURED" and how.startswith("meter"):
            return M(rw, unit, rate_from=how, **extra)
        return E(rw, "rate from %s%s" % (how, "" if src == "MEASURED" else "; the reading is an ESTIMATE"), unit, **extra)
    if live is None:
        return U("the loan is closed and this machine's account cannot be read: " + why)
    if live == name:
        return mark(0.0, "this machine is on a closed loan: " + why)
    return mark(10.0, "the loan is closed and this machine is on %s: %s" % (live, why))


def live_label(au):
    """The registry label of the account this machine's new sessions start on, or None when that cannot be read."""
    try:
        return au.new_process_account()
    except Exception:  # noqa: BLE001  an unknown login is None; the callers hold on it
        return None


# ================================================================================================== collectors
def c_accounts(now, rules, ctx):
    import account_usage as AU
    import slot_allocator as SA
    out = {}
    acc = (AU.read_now(now).get("accounts") or {})
    if not acc:
        return {"accounts._collector": U("account_usage.read_now() returned no account")}
    fit = {"fit": rules.get("accounts_fit")}
    live = live_label(AU)
    plan, pwhy = SA.lent_plan()
    if plan is None:    # no lent set: every account stays judged by its week, which alarms early
        loan, lent = None, set()
        out["accounts._collector"] = U("the account plan is unreadable, no account is judged by its loan: %s" % pwhy)
    else:
        lent = SA.lent_set(plan)
        loan = lambda name, left, h, t: SA.loan(plan, name, left, h, t)  # noqa: E731
    def account(name, a):
        src = a.get("source") or "UNMEASURED"
        if a.get("stale"):
            src = "ESTIMATE" if src == "MEASURED" else src
        left, h = a.get("week_pct_left"), a.get("hours_to_week_reset")
        k = "accounts.%s." % name
        reset = epoch(a.get("week_resets_at"))
        if (src in ("MEASURED", "ESTIMATE") and left is None and a.get("week_pct_used") is not None
                and reset is not None and 0 <= now - reset < 168 * 3600):
            # OPS_READING_FIX_SHUT_WINDOW_IS_FULL: the week reset AFTER the reading (read_now blanks a passed window's
            # figure). A reset quota is a fresh week, not an unknown one: up to one poll of new burn is unread, so 100%
            # left is an upper bound (ESTIMATE). It read UNMEASURED and raised role:<name>:ops on every launch inside
            # the gap (2026-11-04 20:20Z, 21 min after the system account's reset).
            h = round(168.0 - (now - reset) / 3600.0, 2)
            why = "the weekly reset at %s passed after the reading: a fresh week, its burn not yet read" % a.get(
                "week_resets_at")
            out[k + "week_left_pct"] = E(100.0, why + " (an upper bound)", "% of the weekly quota left",
                                         measured_at=a.get("measured_at"))
            out[k + "hours_to_reset"] = E(h, why + "; one week after the passed reset", "h to the weekly reset")
            out[k + "runway"] = E(10.0, why + "; nothing spent yet reads the cap", "x the time to reset")
            if name in lent:
                out[k + "loan_runway"] = loan_runway(name, {"left": 100.0, "used": 0.0, "h": h}, 0.0, why, "ESTIMATE",
                                                     loan, live, now)
                out[k + "runway"]["judged_by"] = k + "loan_runway"
            return
        if src not in ("MEASURED", "ESTIMATE") or left is None:
            # the record's own why can describe another field (a closed session window): name the week's own gap
            why = "account_usage: %s" % (
                (a.get("why") or src) if src not in ("MEASURED", "ESTIMATE") else
                "a %s reading with no week figure left%s" % (src, " (record note: %s)" % a["why"] if a.get("why") else ""))
            for f in ("week_left_pct", "hours_to_reset", "runway") + (("loan_runway",) if name in lent else ()):
                out[k + f] = U(why)
            return
        mk = (lambda v, u, **x: M(v, u, **x)) if src == "MEASURED" else \
            (lambda v, u, **x: E(v, "account_usage reading is an ESTIMATE%s" % (" (stale)" if a.get("stale") else ""), u, **x))
        out[k + "week_left_pct"] = mk(left, "% of the weekly quota left", measured_at=a.get("measured_at"))
        # each per-model weekly limit as its own point (RIMMANDRAKE_READ_FABLE_WEEKLY_METER_USAGE_LINE_NEVER_SHOWED): a
        # launch of that model reads the lower of the two (role_launch.ops_reading); a window reset since the reading
        # is no point at all, so the all-models figure alone applies, never a guessed 100
        for scope, w in sorted((a.get("model_weeks") or {}).items()):
            if (w or {}).get("pct_left") is None:
                continue
            if w.get("carried_from"):    # the record's source could not see it: the last reading, carried
                out[k + "model_week_left_pct." + scope] = E(w["pct_left"], "carried from the reading at %s" % w[
                    "carried_from"], "%% of the %s weekly limit left" % scope, scope=scope, measured_at=w["carried_from"])
            else:
                out[k + "model_week_left_pct." + scope] = mk(w["pct_left"], "%% of the %s weekly limit left" % scope,
                                                             scope=scope, measured_at=a.get("measured_at"))
        out[k + "hours_to_reset"] = mk(h, "h to the weekly reset") if h is not None else U("no reset time")
        rate, how = None, None
        try:
            # the slope reads only MEASURED records, so it stays true of an ESTIMATE reading: flat readings mean flat
            r, n, span = SA.slope(name, a.get("week_resets_at"), now, fit)
        except (KeyError, TypeError, ValueError) as e:  # a bad rule costs the slope: the week average still reads
            r, n, span = None, 0, 0
            out["accounts._collector"] = U("accounts_fit unusable, runway uses the week average: %s: %s"
                                           % (type(e).__name__, str(e)))
        if r is not None:
            rate, how = r, "meter slope, %d readings over %.1f h" % (n, span)
        # an ESTIMATE says only that nothing was read: on an account not in use the week's average would invent a draw
        if rate is None and (src == "MEASURED" or live == name):
            rate, how = week_avg_rate(a.get("week_pct_used"), h)
        rw = runway(left, rate, h)
        if rw is None:
            out[k + "runway"] = U("no burn rate: the reading is an ESTIMATE of an account not in use, with no slope"
                                  if src != "MEASURED" and live != name else
                                  "no burn rate: no week figure or reset time, and the meter has no slope")
        elif rate is None:      # spent before any rate exists: 0 is as certain as the reading
            out[k + "runway"] = (M(0.0, "x the time to reset", why="quota spent") if src == "MEASURED" else
                                 E(0.0, "quota spent per an ESTIMATE reading", "x the time to reset"))
        elif src == "MEASURED" and how and how.startswith("meter"):
            out[k + "runway"] = M(rw, "x the time to reset", rate_pct_h=round(rate, 3), rate_from=how)
        else:
            out[k + "runway"] = E(rw, "rate from %s%s" % (how, "" if src == "MEASURED" else "; the reading is an ESTIMATE"),
                                  "x the time to reset", rate_pct_h=round(rate, 3))
        if name in lent:
            out[k + "loan_runway"] = loan_runway(name, {"left": left, "used": 100.0 - left, "h": h}, rate, how, src,
                                                 loan, live, now)
            out[k + "runway"]["judged_by"] = k + "loan_runway"
    for name, a in sorted(acc.items()):
        try:
            account(name, a)
        except Exception as e:  # noqa: BLE001  one malformed account costs only itself
            for f in ("week_left_pct", "hours_to_reset", "runway"):
                out["accounts.%s.%s" % (name, f)] = U("account_usage: malformed account row: %s: %s" % (
                    type(e).__name__, str(e)))
    try:
        out.update(fleet_readings(acc, live, now, rules, SA.slope))
    except Exception as e:  # noqa: BLE001  a broken plan or rule costs the fleet readings, said aloud, not the rest
        why = "fleet readings failed: %s: %s" % (type(e).__name__, str(e))
        out["accounts.fleet_burn_pct_h"] = U(why)
        out["accounts.fleet_stop_h"] = U(why)
        for n in sorted(acc):
            out["accounts.%s.moved_runway" % n] = U(why)
    try:
        out.update(fleet_unserved_reading(acc, live, now))
    except Exception as e:  # noqa: BLE001  as above: it costs itself only
        out[UNSERVED_KEY] = U("the forecast failed: %s: %s" % (type(e).__name__, str(e)))
    return out


UNSERVED_KEY = "accounts.fleet_unserved_pts"


def fleet_unserved_reading(meter, live, now, plan=None):
    """-> {accounts.fleet_unserved_pts: point}: the points of burn that the plan's own week ahead (what `./acct
    forecast` runs: account_plan.week_ahead at the plan's burn) finds no account for BEFORE the first refill. Above 0,
    the Claude accounts do not last to that refill: the alarm FLEET_UNSERVED (OP-20261225T1515Z, in place of each
    account's own runway, which reads under 1 whenever the plan spends one account first on purpose).
    The first refill is the earliest next reset of an account whose burn is the fleet's: a reset of an account the plan
    holds at a 100% line gives the fleet nothing. The week ahead is cut there, so a stop after it counts 0.
    meter, live, now: as fleet_readings; plan: default the plan in force."""
    import account_actuator as ACT
    import account_plan as AP
    if plan is None:
        plan, why_plan = AP.plan_in_force()
        if plan is None:
            return {UNSERVED_KEY: U("no account plan: " + why_plan)}
    f = AP.frame_for_pass(ACT, meter, live, now, {}, [], False, None, None, plan)
    if f["burn_h"] is None:
        return {UNSERVED_KEY: U("no burn rate: under an hour of MEASURED readings in the reader's series")}
    fleet = AP.fleet_accounts(plan, f) & set(AP.claude_accounts(plan))
    resets = [(r["reset"], a) for a, r in AP.readings_of(f).items() if a in fleet and r["reset"] is not None]
    if not resets:
        return {UNSERVED_KEY: U("no reset time for any account of the fleet: no first refill to look to")}
    first, account = min(resets)
    res = AP.week_ahead(plan, f, hours=(first - now) / HOUR)
    if res is None:
        return {UNSERVED_KEY: U("the week ahead cannot be run: the live account (%s) or its level is unknown" % live)}
    unit = "points of a week of burn that find no account before the first refill"
    x = {"rate_pct_h": round(res["rate"], 3), "first_refill": iso(first), "first_refill_account": account,
         "idle_from": None if res["idle_from"] is None else iso(res["idle_from"])}
    guessed = sorted(a for a in fleet if not AP.reading(meter.get(a), now)["ok"])
    if guessed:
        return {UNSERVED_KEY: E(res["idle_pts"], "no MEASURED week figure for %s" % ", ".join(guessed), unit, **x)}
    return {UNSERVED_KEY: M(res["idle_pts"], unit, **x)}


# RIMMANDRAKE_READ_FLEET_MOVED_RUNWAY_IDLE_ACCOUNT_READS_TEN: runway() judges each account by its OWN burn, so an account
# not in use reads 10 by construction; nothing warned before the fleet stops of 2026-11-17 03:35 and 05:50 PST (lukas
# at its floor, system at 1% left, steven outside his window). These readings apply the FLEET's burn instead.
FLEET_KEYS = ("accounts.fleet_burn_pct_h", "accounts.fleet_stop_h")


def fleet_rate(meter, now, rules, slope_of, reserved=()):
    """The fleet's measured burn: the SUM of every account's meter slope, over the short window (rules
    fleet_fit.short_window_h, "a fast burn inside a few hours") and over the runway's own window (accounts_fit),
    the faster of the two. A sum, not the live account's slope: the fleet moves between accounts, and right after a
    move the new account's slope is mostly its idle hours. It counts every burn on the pool (the owner's own sessions,
    a lent account's owner), which errs early, never late. An account in `reserved` (the plan holds it at a 100% line
    for runs on its own config folder) is left out: the fleet is never moved there and that burn never draws on the
    fleet's accounts (fleet_stop_h read 16.6 h on 2026-12-19 from the HanSolo reservations' burn alone, with the fleet
    idle). -> (rate %/h, how) or (None, why)."""
    ff = rules["fleet_fit"]
    short = {"window_h": ff["short_window_h"], "slope_min_points": ff["slope_min_points"],
             "slope_min_span_h": ff["slope_min_span_h"]}
    got = []
    for fit in (short, rules["accounts_fit"]):
        parts = []
        for n, r in sorted(meter.items()):
            if n in reserved:
                continue
            b, k, span = slope_of(n, (r or {}).get("week_resets_at"), now, {"fit": fit})
            if b is not None:
                parts.append((n, b))
        if parts:
            got.append((sum(b for _n, b in parts), "the meter slopes over the last %g h, summed: %s%s" % (
                fit["window_h"], ", ".join("%s %.2f" % x for x in parts),
                "; reserved, not the fleet's: " + ", ".join(sorted(reserved)) if reserved else "")))
    if not got:
        return None, "no account's meter has enough readings for a slope" + (
            " (reserved, not counted: %s)" % ", ".join(sorted(reserved)) if reserved else "")
    return max(got)


def fleet_readings(meter, live, now, rules, slope_of, plan=None):
    """-> points: accounts.fleet_burn_pct_h, accounts.fleet_stop_h and accounts.<name>.moved_runway for every Claude
    account of the account plan. meter: account_usage.read_now()'s accounts; live: this machine's account label (None
    when unreadable); slope_of: slot_allocator.slope; plan: the account plan (default account_plan.plan_in_force(),
    the rules of the timed pass).
      fleet_stop_h   hours until the plan has no account to run the fleet on: the plan's own week ahead
                     (account_plan.week_ahead, its `idle_from`) run at the fleet's burn, capped at fleet_fit.horizon_h.
                     0 = the plan has no account now: the fleet is stopped.
      moved_runway   that account's room above its line now / (the fleet's burn x the hours to its reset), capped at 10
                     like runway(); 0 when the plan cannot move there now (no step of it is alive, or it is at its line).
    An account with no week figure counts as no room in the forecast (a stop may come later than it says: ESTIMATE),
    an ESTIMATE or stale figure as its upper bound (ESTIMATE). No burn rate: every point UNMEASURED."""
    import account_plan as AP
    why_plan = None
    if plan is None:
        plan, why_plan = AP.plan_in_force()
    if plan is None:
        return {**{k: U("no account plan: " + why_plan) for k in FLEET_KEYS},
                **{"accounts.%s.moved_runway" % n: U("no account plan: " + why_plan) for n in sorted(meter)}}
    ff = rules["fleet_fit"]
    unit_h = "h until the plan has no account for the fleet (capped at %g)" % ff["horizon_h"]
    unit_rw = "x the time to reset, at the fleet's burn"
    accts = AP.claude_accounts(plan)
    names = accts + sorted(n for n in meter if n not in accts)
    rate, how = fleet_rate(meter, now, rules, slope_of)
    if rate is None:
        return {**{k: U("no fleet burn rate: " + how) for k in FLEET_KEYS},
                **{"accounts.%s.moved_runway" % n: U("no fleet burn rate: " + how) for n in names}}
    out = {"accounts.fleet_burn_pct_h": M(round(rate, 3), "% of the weekly quota per h", live=live, rate_from=how)}
    # every reading as the plan's pass would believe it (blind near-empty = 0), handed to the forecast as MEASURED
    sm, guessed, blind = {}, [], plan["numbers"]["blind_pct"]
    for n in accts:
        r = meter.get(n) or {}
        rd = AP.reading(r, now)
        p = rd["last_left"]
        if p is None and not rd["reset_passed"]:
            guessed.append("%s has no week figure (counted as no room)" % n)
        elif p is not None and not rd["ok"]:
            if p <= blind:
                p = 0.0
            else:
                guessed.append("%s is an ESTIMATE (its figure is an upper bound)" % n)
        sm[n] = {**r, "source": "MEASURED" if p is not None else "UNMEASURED", "stale": False, "week_pct_left": p}
    if why_plan:
        guessed.append("the plan file is not in force: " + why_plan)

    def mark(v, unit, why, **x):
        return E(v, why + "; " + "; ".join(guessed), unit, **x) if guessed else M(v, unit, why=why, **x)
    f = {"now": now, "rows": sm, "burn_h": rate, "entry": {}}
    rdg = AP.readings_of(f)
    env = AP.Env(now, lambda a: (rdg.get(a) or {}).get("left"), lambda a: (rdg.get(a) or {}).get("reset"), burn=rate)
    rules_now = {a: AP.rule_of(plan, a, env) for a in accts}
    reserved = sorted(a for a in accts if rules_now.get(a) and rules_now[a]["line"] >= 100)
    if reserved:
        rate, how = fleet_rate(meter, now, rules, slope_of, reserved)
        if rate is None:
            return {**{k: U("no fleet burn rate: " + how) for k in FLEET_KEYS},
                    **{"accounts.%s.moved_runway" % n: U("no fleet burn rate: " + how) for n in names}}
        out["accounts.fleet_burn_pct_h"] = M(round(rate, 3), "% of the weekly quota per h", live=live, rate_from=how)
        f = {**f, "burn_h": rate}
        rdg = AP.readings_of(f)
        env = AP.Env(now, lambda a: (rdg.get(a) or {}).get("left"), lambda a: (rdg.get(a) or {}).get("reset"),
                     burn=rate)
        rules_now = {a: AP.rule_of(plan, a, env) for a in accts}
    room = {a: (rdg[a]["left"] - rules_now[a]["line"]) for a in accts
            if rules_now.get(a) and a in rdg and rdg[a]["left"] is not None}
    start = live if live in room else next((a for a in AP.order_now(plan, rules_now) if room.get(a, 0) > 0), None)
    res = AP.week_ahead(plan, {**f, "live": start}, rate=rate, hours=ff["horizon_h"], step_min=ff["step_min"]) \
        if start else None
    if start is None:
        out["accounts.fleet_stop_h"] = mark(0.0, unit_h, "the plan has no account now", rate_pct_h=round(rate, 3))
    elif res is None:
        out["accounts.fleet_stop_h"] = U("the week ahead cannot be run: no reset time for an account of the plan")
    elif res.get("idle_from") is None:
        out["accounts.fleet_stop_h"] = mark(float(ff["horizon_h"]), unit_h, "no stop inside %g h at %.2f%%/h" % (
            ff["horizon_h"], rate), rate_pct_h=round(rate, 3))
    else:
        stop = res["idle_from"]
        on = [start] + [e["to"] for e in res["events"] if e["kind"] == "switch" and e["at"] <= stop]
        out["accounts.fleet_stop_h"] = mark(round(max(0.0, (stop - now) / HOUR), 2), unit_h,
                                            "the plan stops at %s at %.2f%%/h, after %s" % (
                                                iso(stop), rate, " -> ".join(on)),
                                            rate_pct_h=round(rate, 3), stop_at=iso(stop))
    for n in names:
        k = "accounts.%s.moved_runway" % n
        rd = rdg.get(n)
        if n not in accts:
            out[k] = M(0.0, unit_rw, why="not in the account plan: the fleet is never moved here")
        elif (meter.get(n) or {}).get("week_pct_left") is None and not (rd or {}).get("reset_passed"):
            out[k] = U("no week figure for %s" % n)
        elif rd["reset_passed"]:
            out[k] = mark(0.0, unit_rw, "the plan cannot move the fleet here now: its reading is from before a passed "
                                        "reset", eligible=False)
        elif rules_now.get(n) is None:
            out[k] = mark(0.0, unit_rw, "the plan cannot move the fleet here now: no step of it is alive now",
                          eligible=False)
        elif room.get(n, 0) <= 0:
            out[k] = mark(0.0, unit_rw, "the plan cannot move the fleet here now: at or under its line %g%%" %
                          rules_now[n]["line"], eligible=False)
        else:
            h = None if rd["reset"] is None else (rd["reset"] - now) / HOUR
            rw = runway(room[n], rate, h)
            out[k] = (U("no reset time for %s" % n) if rw is None else
                      mark(rw, unit_rw, "%.1f%% above its line %g%% at the fleet's %.2f%%/h, %.1f h to its reset" % (
                          room[n], rules_now[n]["line"], rate, h), room_pct=round(room[n], 1),
                           hours=round(room[n] / rate, 2) if rate > 0 else None, live=(n == live)))
    return out


def codex_dirs():
    # One account: the newest reading in any known session folder (the ChatGPT desktop app writes there too).
    import csuite_codex_limits as CX
    env = os.environ.get("RM_CODEX_SESSIONS")
    return env.split(os.pathsep) if env else list(CX.DIRS)


def _c_codex_from_augur(now, cr):
    """Read Codex weekly quota from Augur's `snapshot.json` (`fleet.codex`) when fresh,
    without scanning rollout files. Returns a collector dict on hit, or `None` to fall back."""
    if os.environ.get("RM_CODEX_SESSIONS") and not any(
        os.environ.get(k) for k in ("AUGUR_SNAPSHOT", "AUGUR_LIVE_DIR", "AUGUR_HOME")
    ):
        return None
    import augur_snapshot as AS
    max_age_s = cr.get("augur_max_age_s", AS.DEFAULT_MAX_AGE_S)
    aug = AS.read_codex(now=now, max_age_s=max_age_s)
    if aug is None:
        return None
    t, used, reset = aug["measured_at"], aug["used_pct"], aug["resets_at"]
    src = aug.get("source") or "augur"
    out = {}
    if reset is not None and reset <= now:
        why = "the weekly window of the last reading (%s) reset at %s; no reading since" % (iso(t), iso(reset))
        out["codex.week_used_pct"] = E(0.0, why, "% of the weekly quota used")
        out["codex.hours_to_reset"] = U(why)
        out["codex.runway"] = U(why)
        return out
    out["codex.week_used_pct"] = M(used, "% of the weekly quota used", reading_at=iso(t), source="augur:" + src)
    if reset is None:
        out["codex.hours_to_reset"] = U("no reset time in Augur fleet.codex")
        out["codex.runway"] = U("no reset time in Augur fleet.codex")
        return out
    h = (reset - now) / HOUR
    out["codex.hours_to_reset"] = M(round(h, 1), "h to the weekly reset")
    rate, how = week_avg_rate(used, h)
    rw = runway(100.0 - used, rate, h)
    if rw is None:
        out["codex.runway"] = U("no burn rate")
    elif rate is None:
        out["codex.runway"] = M(0.0, "x the time to reset", why="quota spent")
    else:
        out["codex.runway"] = E(rw, "rate from " + how, "x the time to reset",
                                rate_pct_h=round(rate, 3), rate_from=how)
    return out


SERVER_TAIL_B = 200_000     # account_resets writes about 350 B a poll, 4 polls an hour: about 5 days of them
SERVER_SEEN_H = 1.0         # a server percent this new says what every machine spent: silence up to now was looked at


def codex_server_rows(now):
    """[(epoch, used %, reset epoch)] of Codex's weekly window as its server counts it (`codex app-server`, asked by
    account_resets.py each 15 min and kept in its series.jsonl), oldest first. A rollout is written only when Codex runs
    here; the server counts every machine, idle or not. A poll with no answer, a torn line, another limit's meter or a
    row from the future is no row. Under a test's RM_CODEX_SESSIONS the live file is not read unless it is named too."""
    if os.environ.get("RM_CODEX_SESSIONS") and not os.environ.get("RM_ACCOUNT_RESETS_DIR"):
        return []
    path = os.path.join(os.environ.get("RM_ACCOUNT_RESETS_DIR", "/mnt/d/ClaudeWork/rimmandrake/account_resets"), "series.jsonl")
    try:
        with open(path, "rb") as fh:
            fh.seek(max(0, os.fstat(fh.fileno()).st_size - SERVER_TAIL_B))
            lines = fh.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            r = json.loads(line)
            t, meters = epoch(r["ts"]), r.get("codex_meters") or {}
            for w in ("codex primary", "codex secondary"):      # account_resets keeps weekly windows only
                used, reset = meters.get(w) or (None, None)
                if is_num(used) and used >= 0 and is_num(reset) and t is not None and t <= now + 300:
                    out.append((t, float(used), float(reset)))
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    return sorted(out)


def codex_plan():
    """The account plan in force, or None when it cannot be read: then no plan line bounds Codex's burn."""
    try:
        import account_plan as AP
        return AP.plan_in_force()[0]
    except Exception:  # noqa: BLE001  a plan that broke bounds nothing: the raw reading, which alarms early
        return None


def codex_line_floor(plan, now, left, reset):
    """The lowest percent left that the plan's Codex line keeps from now to the reset, when that line is holding the
    meter (at or above it, within METER_STEP). -> the percent, or None when the line bounds nothing: no plan, a Codex
    step this cannot judge here (`when`, entry-N), an hour with no line or with one at 0, a schedule that cannot be
    read, or a meter further under the line (spend the line did not hold)."""
    import account_plan as AP
    if plan is None or any(s["use"] == "codex" and (s.get("when") or AP.entry_points(s) is not None)
                           for s in plan["steps"]):
        return None
    def line(t):
        r = AP.rule_of(plan, "codex", AP.Env(t, lambda a: left, lambda a: reset))
        return None if r is None or str(r.get("note")).startswith("COULD NOT LOOK") else r["line"]
    at_now = line(now)
    if at_now is None or left < at_now - METER_STEP:
        return None
    lines = [at_now] + [line(t) for t in range(int(now) + 3600, int(reset), 3600)] + [line(reset - 60)]
    if any(x is None or x <= 0 for x in lines):
        return None
    return min(lines)


def codex_line_bound(out, now):
    """codex.runway of `out`, with the burn still ahead capped by the plan's line: a line that keeps points to the
    reset means Codex cannot run out, however the last few whole points fell (2026-12-30: one point, 1.05 -> 0.51 under
    a ramp to 3%, a false RUNWAY_LOW). Only a MEASURED meter: an ESTIMATE is a floor of the spend. rate_pct_h stays
    the observed burn, which the plan's forecasts read."""
    used, hrs, pt = (out.get("codex." + k) or {} for k in ("week_used_pct", "hours_to_reset", "runway"))
    rate, h = (pt.get("x") or {}).get("rate_pct_h"), hrs.get("v")
    if used.get("m") != "MEASURED" or rate is None or not h or h <= 0:
        return out
    left = 100.0 - used["v"]
    floor = codex_line_floor(codex_plan(), now, left, now + h * HOUR)
    if floor is None:
        return out
    cap = max(0.0, left - floor) / h
    if rate > cap:
        pt["v"] = runway(left, cap, h)
        pt["why"] = "the plan's Codex line keeps %g%% to the reset: it cannot run out (burn seen %.3g%%/h, at most " \
                    "%.3g%%/h ahead)" % (floor, rate, cap)
        pt["x"]["line_floor_pct"] = floor
    return out


def c_codex(now, rules, ctx):
    return codex_line_bound(_c_codex_meter(now, rules), now)


def _c_codex_meter(now, rules):
    """Codex's weekly meter and the runway at the burn seen, before the plan's line."""
    cr = rules["codex"]
    aug = _c_codex_from_augur(now, cr)
    if aug is not None:
        return aug
    import csuite_codex_limits as CX
    dirs = [d for d in codex_dirs() if os.path.isdir(d)]
    server = codex_server_rows(now)
    if not dirs and not server:
        return {k: U("no codex sessions directory (%s)" % os.pathsep.join(codex_dirs())) for k in
                ("codex.week_used_pct", "codex.hours_to_reset", "codex.runway")}
    recs, nfiles = CX.readings(dirs, newer_than=now - cr["lookback_days"] * DAY,
                              cache=str(ops_dir() / "codex_readings_cache.json")) if dirs else ([], 0)
    week, bad = [], []      # bad: the time of each record that cannot be used; None when not even that reads
    for r in recs:      # (ts, p_used, p_win, p_reset, s_used, s_win, s_reset, plan)
        try:
            if isinstance(r[2], str) or isinstance(r[5], str):
                raise ValueError("window is text")      # a weekly record in the wrong shape must not read as no record
            if r[2] == 10080:
                week.append((epoch(r[0]), float(r[1]), epoch(r[3])))
            elif r[5] == 10080 and r[4] is not None:
                week.append((epoch(r[0]), float(r[4]), epoch(r[6])))
        except (TypeError, ValueError, OverflowError, IndexError, KeyError):
            try:        # one bad record costs itself; a good one still reads, marked if the bad one is the newer
                bad.append(epoch(r[0]))
            except (TypeError, IndexError, KeyError):
                bad.append(None)
    def usable(w):      # negative usage is no reading: it would clamp to no burn and read as a healthy runway
        return w[0] is not None and w[2] is not None and finite(w[1]) and w[1] >= 0 and w[0] <= now + 300
    bad += [w[0] for w in week if not usable(w)]
    week = sorted([w for w in week if usable(w)] + server)
    if not week:
        why = "no weekly rate_limits reading in %d rollout file(s) modified in %d d" % (nfiles, cr["lookback_days"])
        return {k: U(why) for k in ("codex.week_used_pct", "codex.hours_to_reset", "codex.runway")}
    t, used, reset = week[-1]
    out = {}
    if reset <= now:
        why = "the weekly window of the last reading (%s) reset at %s; no reading since" % (iso(t), iso(reset))
        out["codex.week_used_pct"] = E(0.0, why, "% of the weekly quota used")
        out["codex.hours_to_reset"] = U(why)
        out["codex.runway"] = U(why)
        return out
    h = (reset - now) / HOUR
    age_h = (now - t) / HOUR
    newer = sum(1 for b in bad if b is None or b > t)
    if newer:
        out["codex.week_used_pct"] = E(used, "%d record(s) newer than the reading of %s cannot be read: a floor" % (newer, iso(t)),
                                       "% of the weekly quota used", reading_at=iso(t), files=nfiles)
    elif age_h > cr.get("stale_h", 6):
        # no Codex session here since; another machine may have spent it, so the % is a floor, not a reading
        out["codex.week_used_pct"] = E(used, "last reading %.1f h old (%s): a floor; spend elsewhere is unseen" % (
            age_h, iso(t)), "% of the weekly quota used", reading_at=iso(t), files=nfiles)
    else:
        out["codex.week_used_pct"] = M(used, "% of the weekly quota used", reading_at=iso(t), files=nfiles)
    out["codex.hours_to_reset"] = M(round(h, 1), "h to the weekly reset")
    window = [(a, b) for a, b, c in week if abs(c - reset) < HOUR]
    same = [w for w in window if w[0] >= now - cr["slope_window_h"] * HOUR]
    rate, how = None, None
    if len(same) >= 2 and (same[-1][0] - same[0][0]) / HOUR >= cr["slope_min_span_h"]:
        rate = max(0.0, (same[-1][1] - same[0][1]) / ((same[-1][0] - same[0][0]) / HOUR))
        how = "readings over the last %d h" % cr["slope_window_h"]
    if rate is None:
        rate, how = week_avg_rate(used, h)
    # Quiet only lowers the burn: a burst still inside the last RECENT_H would otherwise read above the slope
    # (2026-12-21: flat 3 h after a burst, 0.448 -> 1.0 %/h, runway 1.43 -> 0.64, a false RUNWAY_LOW)
    flat = None if newer else flat_rate(window, now)
    if flat and (rate is None or flat[0] <= rate):
        seen = bool(server) and now - server[-1][0] <= SERVER_SEEN_H * HOUR
        rate, how = flat[0], "the last %d h to now: the meter is flat since %s (within one point); %s" % (
            RECENT_H, iso(flat[1]), "the server counts every machine" if seen else "spend elsewhere is unseen")
    else:
        flat, seen = None, False
    rw = runway(100.0 - used, rate, h)
    if rw is None:
        out["codex.runway"] = U("no burn rate")
    elif rate is None:
        out["codex.runway"] = (M(0.0, "x the time to reset", why="quota spent")
                               if out["codex.week_used_pct"]["m"] == "MEASURED" else
                               E(0.0, "quota spent per an ESTIMATE reading", "x the time to reset"))
    elif (seen or how.startswith("readings")) and out["codex.week_used_pct"]["m"] == "MEASURED":
        out["codex.runway"] = M(rw, "x the time to reset", rate_pct_h=round(rate, 3), rate_from="flat" if flat else how)
    else:
        out["codex.runway"] = E(rw, "rate from " + how, "x the time to reset", rate_pct_h=round(rate, 3),
                                rate_from="flat" if flat else how)
    return out


# STEVE_SEATS_FIX_DIE_ON_REBOOT: are SteveDesktop's two Claude seats up AND connected? Each lives in a tmux session
# (accounts/stevedesktop_fleet.ps1 in claude-remote-control), so its screen is readable over ssh. A live process is
# not the test: on 2026-10-31 the Server sat alive at a trust prompt, never connected.
SEAT_PROBE = """cut -d. -f1 /proc/uptime
for s in %s; do p=$(tmux capture-pane -p -t "$s" 2>/dev/null); echo "$p" | grep -qE '%s' && echo "up $s"; done
echo runners-start
cat /home/mandrake/rm/tip-check/runners.json 2>/dev/null || true
echo
echo runners-end
echo "rmbig-free $(df -B1 --output=avail /home/mandrake/rmbig 2>/dev/null | tail -n +2 | tr -d ' ')"
echo probe-done"""
SEAT_PROBE_RESERVE_S = 2.0   # inside a beat: room left after the ssh for c_steve_seats to write its reading
SEAT_PROBE_MIN_S = 2.0       # a probe given less than this would read a slow ssh as an unreachable machine
STEVE_RUNNER_SYNC_KEY = "steve.runner_sync_fail_min"


def steve_seat_probe(cfg, runners_out=None):
    """(reachable, uptime_s, {seats up}). Reachable is False unless the whole probe ran to its last line. Inside a
    metronome beat (15 s) the ssh ends SEAT_PROBE_RESERVE_S before the beat's kill: a 30 s wait on a hung host was
    killed with the pass every beat, so absent_since was never written and STEVE_SEATS never fired. A beat with no
    room left for a probe -> (None, None, set()): no reading, not an unreachable machine. When `runners_out` (dict) is
    passed and the probe output carries a runners-start..runners-end block, stores `runners` or `runners_err` there, and
    `rmbig_free`, the free bytes of Guardian's second work disk, when the probe read them."""
    cmd = SEAT_PROBE % (" ".join(cfg["seats"]), cfg["ready"])
    budget = 30.0
    dl = beat_deadline()
    if dl is not None:
        budget = min(budget, dl - time.time() - SEAT_PROBE_RESERVE_S)
        if budget < SEAT_PROBE_MIN_S:
            return None, None, set()
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=%d" % max(1, min(10, int(budget))),
                            cfg["ssh"], cmd], capture_output=True, text=True, timeout=budget)
    except (OSError, subprocess.TimeoutExpired):
        return False, None, set()
    lines = r.stdout.split("\n")
    if "probe-done" not in lines or not lines[0].isdigit():
        return False, None, set()
    if runners_out is not None:
        free = next((x.split()[1:] for x in lines if x.startswith("rmbig-free")), [])
        if len(free) == 1 and free[0].isdigit():
            runners_out["rmbig_free"] = int(free[0])
    if runners_out is not None and "runners-start" in lines:
        i0 = lines.index("runners-start") + 1
        if "runners-end" not in lines[i0:]:
            runners_out["runners_err"] = "runners.json framing cut short on Guardian"
        else:
            i1 = lines.index("runners-end", i0)
            raw = "\n".join(lines[i0:i1]).strip()
            if not raw:
                runners_out["runners_err"] = "runners.json absent on Guardian"
            else:
                try:
                    doc = json.loads(raw)
                    if isinstance(doc, dict):
                        runners_out["runners"] = doc
                    else:
                        runners_out["runners_err"] = "runners.json on Guardian is not an object"
                except ValueError as e:
                    runners_out["runners_err"] = "runners.json on Guardian unreadable: %s" % e
    return True, int(lines[0]), {x[3:] for x in lines if x.startswith("up ")}


def c_steve_runner_sync(now, rules, ctx, runners=None, runners_err=None):
    """steve.runner_sync_fail_min: how long any runner entry in SteveDesktop's runners.json has reported ok=False
    (RIMMANDRAKE_ALARM_STEVEDESKTOP_RUNNER_SYNC_REFUSED_SIX_HOURS_UNSEEN). Absent/unreadable runners.json reads
    UNMEASURED, never 0."""
    unit = "min Steve runner sync refused"
    if runners is None:
        if runners_err:
            return {STEVE_RUNNER_SYNC_KEY: U(runners_err, unit)}
        return {}
    if not isinstance(runners, dict) or not runners:
        return {STEVE_RUNNER_SYNC_KEY: U("runners.json on Guardian has no runner entries", unit)}
    bad = []
    for clone, rec in sorted(runners.items()):
        if isinstance(rec, dict) and rec.get("ok") is False:
            rc = rec.get("rc")
            why = (rec.get("why") or "ok is false").strip()
            rc_txt = (" (rc %s)" % rc) if rc is not None else ""
            bad.append("%s%s: %s" % (clone, rc_txt, why))
    p = ops_dir() / "steve_runner_sync.json"
    st = read_json(p) if p.exists() else None
    since = st.get("fail_since") if isinstance(st, dict) else None
    if not bad:
        if since is not None:
            p.unlink(missing_ok=True)
        return {STEVE_RUNNER_SYNC_KEY: M(0.0, unit, runners=len(runners))}
    if not is_num(since):
        since = now
    atomic_json(p, {"fail_since": since})
    said = "; ".join(bad)
    return {STEVE_RUNNER_SYNC_KEY: M(round((now - since) / 60.0, 1), unit, said=said)}


# steve.work_disk_free_gb: the free room of ~/rmbig, where Guardian's runs, clones and check trees write. Danger it guards: a
# full disk loses a command's output and a run's writes. 2026-12-27 it read 0 MB at 4:26 AM PST after 9 h of steady fall, and
# only the pool's "holds 10 runs" ticket rang. Whether ~/rmbig is its own mounted disk is rm_ssd_check.py's reading.
STEVE_WORK_DISK_KEY = "steve.work_disk_free_gb"


def c_steve_work_disk(box):
    """From the seat probe's one ssh (`rmbig_free`, bytes). A probe with no number reads UNMEASURED, never 0."""
    unit, free = "GB free on Guardian's ~/rmbig", box.get("rmbig_free")
    if free is None:
        return {STEVE_WORK_DISK_KEY: U("the probe of Guardian gave no free room of ~/rmbig", unit)}
    gb = round(free / 1e9, 1)
    return {STEVE_WORK_DISK_KEY: M(gb, unit, said="Guardian's work disk ~/rmbig has %s GB free" % gb)}


def c_steve_seats(now, rules, ctx, probed=None):
    """steve.seats_absent_min: how long a seat has been missing, not connected, or the machine out of reach (0 = both
    live). Over the rule's line it alarms: a ledger item and a Conductor log line. Absent since boot counts from the
    boot, so a reboot that never brought them back alarms at the first look past the line; a seat lost later counts
    from the first look that saw it, so one account switch (seconds) does not. Reach failing counts too: a machine
    gone is seats gone, and UNMEASURED would be silent."""
    cfg = rules.get("steve_seats")
    if not cfg:
        return {}
    reach, up, seen = probed if probed is not None else steve_seat_probe(cfg)
    if reach is None:     # the beat had no room to probe: no reading (absent_since stands for the next look)
        return {}
    missing = sorted(set(cfg["seats"]) - seen)
    p = ops_dir() / "steve_seats.json"
    st = read_json(p) if p.exists() else None
    since = st.get("absent_since") if isinstance(st, dict) else None
    if reach and not missing:
        if since is not None:
            p.unlink()
        return {"steve.seats_absent_min": M(0.0, "min a Steve seat has been absent", uptime_min=round(up / 60.0, 1))}
    if not is_num(since):
        since = now
    if reach and up <= HOUR:
        since = min(since, now - up)
    atomic_json(p, {"absent_since": since})
    said = "unreachable" if not reach else ", ".join(missing) + " absent"
    return {"steve.seats_absent_min": M(round((now - since) / 60.0, 1), "min a Steve seat has been absent", said=said,
                                        uptime_min=round(up / 60.0, 1) if reach else None)}


# steve.game_hold_max_h (RIMMANDRAKE_MEASURE_STEVE_GAME_HOLD_AGE_PER_HOLDER): the hours the longest current holder has
# held one Steve game, from each game's own driver lock on SteveDesktop. Danger it guards: on 2026-12-10 one Codex run
# held Steve1 for 9 h with no progress and no reading saw it (steve.last_done_age_min stays low while the other game
# keeps finishing jobs); the Conductor found it by hand (ct_000928). Its own ssh in its own thread, never inside the
# seat probe, so a slow Steve python cannot push that probe past its beat and read the seats as gone.
STEVE_HOLD_KEY = "steve.game_hold_max_h"
STEVE_HOLD_UNIT = "h the longest current holder has held one Steve game"
STEVE_HOLD_GAMES = game_names.keys_on("stevedesktop")
STEVE_HOLD_MAX_S = 20.0      # hang guard of the one ssh: a hung host must not hold the pass
STEVE_HOLD_MIN_S = 4.0       # less than this cannot cover ssh + two python starts on Steve: no reading, not "unreachable"
STEVE_HOLD_RESERVE_S = 2.0   # inside a beat: room left after the ssh for the family to write its readings


def steve_hold_probe(run=None, deadline="beat"):
    """-> {game: its `host_guard.py status --json` output}, a string naming why the probe could not read, or None
    when the beat leaves no room. One ssh runs both games' status, each framed and in its own subshell."""
    import host_guard  # noqa: E402 - rimflow is on sys.path
    parts, argv = [], None
    for g in STEVE_HOLD_GAMES:
        argv = host_guard.remote_argv(g, ["status", "--json"])
        parts.append("echo hold-start %s; ( %s ) 2>&1; echo hold-end" % (g, argv[-1]))
    q = host_guard.remote_argv(STEVE_HOLD_GAMES[0], ["status", "--json"])[-1].replace(
        "src/RimMandrake/rimflow/host_guard.py status --json", "src/RimMandrake/rimflow/game_lock.py query all --json")
    parts.append("echo hold-start %s; ( %s ) 2>/dev/null; echo hold-end" % (STEVE_WAIT_FRAME, q))   # steve.game_wait_max_min
    budget = STEVE_HOLD_MAX_S
    dl = beat_deadline() if deadline == "beat" else deadline
    if dl is not None:
        budget = min(budget, dl - time.time() - STEVE_HOLD_RESERVE_S)
    if budget < STEVE_HOLD_MIN_S:
        return None
    try:
        r = (run or subprocess.run)(argv[:-1] + ["; ".join(parts)], capture_output=True, text=True, timeout=budget)
    except subprocess.TimeoutExpired:
        return "ssh to %s timed out after %d s" % (argv[-2], budget)
    except OSError as e:
        return "ssh: %s" % e
    out, got, cur = r.stdout or "", {}, None
    for ln in out.split("\n"):
        if ln.startswith("hold-start "):
            cur, buf = ln.split(" ", 1)[1].strip(), []
        elif ln == "hold-end" and cur:
            got[cur], cur = "\n".join(buf).strip(), None
        elif cur:
            buf.append(ln)
    if not got:
        return "ssh to %s gave no framed output (rc %s): %s" % (argv[-2], r.returncode, ((r.stderr or "") + out).strip())
    return got


# steve.game_wait_max_min: the minutes the longest live waiter in a Steve game's queue has waited, from its ticket's
# `since` (game_lock.py query all --json on SteveDesktop, in the hold probe's one ssh). A job's kept place keeps its
# `since`, so a run that re-arms its wait keeps its age. Danger it guards: on 2026-12-22 the Miasma run waited for a
# Steve game from 10:00 to 16:10 PST with no turn (each re-arm after 10 min went to the back) and no reading saw it.
STEVE_WAIT_KEY = "steve.game_wait_max_min"
STEVE_WAIT_UNIT = "min the longest live waiter has waited for a Steve game"
STEVE_WAIT_FRAME = "queue"


def c_steve_waits(now, probed):
    """steve.game_wait_max_min from steve_hold_probe's result. A queue answer that is no JSON, a game missing from it or a
    waiter with no `since` reads UNMEASURED, never 0; no waiter anywhere reads 0."""
    if probed is None:
        return {}
    if isinstance(probed, str):
        return {STEVE_WAIT_KEY: U(probed, STEVE_WAIT_UNIT)}
    raw = probed.get(STEVE_WAIT_FRAME)
    try:
        games = json.loads(raw).get("games") if raw else None
    except (ValueError, AttributeError):
        games = None
    if not isinstance(games, list):
        return {STEVE_WAIT_KEY: U("game_lock.py query all on SteveDesktop: %s" % (
            (raw or "no answer").strip()[:200]), STEVE_WAIT_UNIT)}  # cut-ok: a reading's cause line
    seen = {g.get("game") for g in games if isinstance(g, dict)}
    want = set(game_names.letters_on("stevedesktop"))
    if not want <= seen:
        return {STEVE_WAIT_KEY: U("the queue answer lacks game(s) %s" % ", ".join(sorted(want - seen)),
                                  STEVE_WAIT_UNIT)}
    worst, per, blind = 0.0, {}, []
    for g in games:
        if not isinstance(g, dict) or g.get("game") not in want:
            continue
        ws = g.get("waiting") or []
        oldest = None
        for w in ws:
            t = epoch((w or {}).get("since"))
            if t is None:
                blind.append("%s: a waiter (%s) has no since" % (g["game"], (w or {}).get("purpose")))
                continue
            m = round(max(0.0, now - t) / 60.0, 1)
            if oldest is None or m > oldest[0]:
                oldest = (m, (w or {}).get("purpose") or "")
        per[g["game"]] = {"waiting": len(ws), "oldest_min": oldest[0] if oldest else 0, "purpose": oldest[1] if oldest else ""}
        if oldest:
            worst = max(worst, oldest[0])
    if blind:
        return {STEVE_WAIT_KEY: U("; ".join(blind), STEVE_WAIT_UNIT)}
    return {STEVE_WAIT_KEY: M(worst, STEVE_WAIT_UNIT, games=per,
                              said="a Steve waiter has waited %d min (%s)" % (worst, "; ".join(
                                  "%s: %d waiting, oldest %s min %s" % (k, v["waiting"], v["oldest_min"], v["purpose"])
                                  for k, v in sorted(per.items()))))}


# steve.game_private_max_gb: the private memory of the largest Guardian game, from upkeep.py's guardian_games.json, written
# every 5 min (that look stops a swollen or idle game nobody holds, and a held game is only reported here). Danger it guards: one swollen game starves the others (Steve1 at 23.9 GB private left Windows 22.6 GB
# free on 2026-12-14; design/RimMandrake/stevedesktop_fourth_game_2026-12-14.md), and with four games two of them do.
STEVE_SIZE_KEY = "steve.game_private_max_gb"
STEVE_SIZE_UNIT = "GB of private memory of the largest Guardian game"
STEVE_SIZE_STALE_S = 30 * 60     # six looks missed: the reading is old, never "no swollen game"


def c_steve_sizes(now, path=None):
    """A missing, failed or old look reads UNMEASURED, never 0; a look that found no game up reads 0."""
    if path is None:
        import upkeep
        path = os.path.join(upkeep.udir(), "guardian_games.json")
    p = Path(path)
    rec = read_json(p)
    if not isinstance(rec, dict) or epoch(rec.get("at")) is None:
        return {STEVE_SIZE_KEY: U("no readable size look at %s" % p, STEVE_SIZE_UNIT)}
    age = now - epoch(rec["at"])
    if age > STEVE_SIZE_STALE_S:
        return {STEVE_SIZE_KEY: U("the last size look is %d min old" % (age // 60), STEVE_SIZE_UNIT)}
    if not isinstance(rec.get("games"), list):
        return {STEVE_SIZE_KEY: U("the size look failed: %s" % (rec.get("error") or "no games in it"), STEVE_SIZE_UNIT)}
    # a game the look stopped is gone; one it could not stop still holds its memory
    up = sorted((g for g in rec["games"] if g.get("act") != "stopped"), key=lambda g: -g["private_gb"])
    if not up:
        return {STEVE_SIZE_KEY: M(0, STEVE_SIZE_UNIT, games={}, said="no Guardian game is up")}
    top = up[0]
    return {STEVE_SIZE_KEY: M(top["private_gb"], STEVE_SIZE_UNIT, games={g["game"]: g["private_gb"] for g in up},
                              said="%s holds %.1f GB of private memory (%s)" % (
                                  top["game"], top["private_gb"], top.get("holder") or "limit %s GB" % rec.get("limit_gb")))}


def c_steve_holds(now, probed):
    """steve.game_hold_max_h from steve_hold_probe's result. A lock with no acquired time, an unreadable status or a
    game with no answer reads UNMEASURED, never 0; a STALE lock still counts (the game is not takeable until cleared)."""
    if probed is None:
        return {}
    if isinstance(probed, str):
        return {STEVE_HOLD_KEY: U(probed, STEVE_HOLD_UNIT)}
    games, blind, worst = {}, [], 0.0
    for g in STEVE_HOLD_GAMES:
        raw = probed.get(g)
        try:
            st = json.loads(raw) if raw else None
        except ValueError:
            st = None
        if not isinstance(st, dict):
            blind.append("%s: %s" % (g, (raw or "no answer").strip()))
            continue
        state = st.get("state")
        if state == "FREE":
            games[g] = {"state": "FREE"}
        elif state in ("HELD", "STALE"):
            acq = epoch(st.get("acquired"))
            if acq is None:
                blind.append("%s: %s lock has no acquired time (the Steve runner's driver_lock predates it)" % (g, state))
                continue
            h = round(max(0.0, now - acq) / HOUR, 2)
            games[g] = {"state": state, "seat": st.get("seat"), "purpose": st.get("purpose") or "", "held_h": h}
            worst = max(worst, h)
        else:
            blind.append("%s: state %s" % (g, state))
    if blind:
        return {STEVE_HOLD_KEY: U("; ".join(blind), STEVE_HOLD_UNIT)}
    return {STEVE_HOLD_KEY: M(worst, STEVE_HOLD_UNIT, games=games)}


def c_steve_all(now, rules, ctx):
    """The seat probe runs beside the hold probe (STEVE_SEATS_FIX_SIBLINGS_EAT_THE_BEAT): run after its siblings it had
    less than SEAT_PROBE_MIN_S left of the 15 s beat, so STEVE_SEATS stayed quiet through an outage. Its budget is the
    beat's, not what is left."""
    cfg = rules.get("steve_seats")
    out, box, t = {}, {}, None
    hold, th = {}, None
    if cfg:
        def run_hold():
            try:
                hold["r"] = steve_hold_probe()
            except Exception as e:  # noqa: BLE001  this reading failing never costs the family's other points
                hold["r"] = "%s: %s" % (type(e).__name__, e)
        th = threading.Thread(target=run_hold, name="steve_hold_probe", daemon=True)
        th.start()
    if cfg:
        def run():
            try:
                box["r"] = steve_seat_probe(cfg, runners_out=box)
            except BaseException as e:  # noqa: BLE001  raised again on the pass's own thread below
                box["e"] = e
        t = threading.Thread(target=run, name="steve_seat_probe", daemon=True)
        t.start()
    if t is not None:
        t.join()        # bounded: the probe's ssh times out inside the beat (or at 30 s outside one)
        if "e" in box:
            raise box["e"]
        out.update(c_steve_seats(now, rules, ctx, probed=box["r"]))
        if box["r"][0] is True:
            out.update(c_steve_runner_sync(now, rules, ctx, runners=box.get("runners"),
                                           runners_err=box.get("runners_err")))
            out.update(c_steve_work_disk(box))
    if th is not None:
        th.join(STEVE_HOLD_MAX_S + 1)   # bounded: the probe's ssh has its own timeout inside the beat
        if not th.is_alive():
            out.update(c_steve_holds(now, hold.get("r")))
            out.update(c_steve_waits(now, hold.get("r")))
    if cfg:
        out.update(c_steve_sizes(now))
    return out


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def c_testing(now, rules, ctx):
    return runner_code_lag_reading(now)


RUNNER_LAG_KEY = "testing.runner_code_lag_min"


def runner_code_lag_reading(now, repo=None, root=None):
    """testing.runner_code_lag_min: minutes since the oldest code commit of origin/main that the last-verified pointer
    does not hold yet landed, 0 when it holds them all. The runner clones (the dispatch clones on both machines) run the
    pointer's code by the owner's card of 2026-12-04 ("Land first, pointer guards"), so a landed repair is not live
    there until the tip check passes it, and their ` M` files are that overlay, not dirt (SEAT_CLONE_DIRT reads the
    rest). On 2026-12-12 the pointer held code landed at 10:34 AM PST until 12:53 PM while the tip check bisected two
    reds, unseen until the Conductor took the overlay for a rogue writer
    (RIMMANDRAKE_FIX_DISPATCHER_CLONES_RUN_OLD_CODE_FILES_REWRITTEN). This repo's origin/main is the tip it compares;
    the dispatch clone fetches it every sync. No pointer or an unreadable range is UNMEASURED, never 0."""
    unit = "min the runner clones run old code"
    try:
        import verified_pointer as VP
        repo = repo or str(HERE.parents[2])
        p, why = VP.read(root)
        if not p:
            return {RUNNER_LAG_KEY: U("no last-verified pointer (%s)" % why, unit)}
        lag = VP.code_lag(repo, p["sha"], now=now)
    except Exception as e:  # noqa: BLE001 - this reading failing never costs the family's other points
        return {RUNNER_LAG_KEY: U("%s: %s" % (type(e).__name__, e), unit)}
    if not lag["first"]:
        return {RUNNER_LAG_KEY: M(0.0, unit, pointer=p["sha"][:12])}
    said = ("each runner clone runs old code: the verified pointer %s (%s) does not hold %d code commit(s) of "
            "origin/main, the first %s landed %.0f min ago; `verified_pointer.py show` names the held files, "
            "rm-tip-check.service's journal says why the pointer stays" % (
                p["sha"][:12], str(p.get("why") or "")[:120], lag["commits"], lag["first"][:12], lag["min"]))  # cut-ok: one alarm title line
    return {RUNNER_LAG_KEY: M(lag["min"], unit, said=said, pointer=p["sha"][:12], first=lag["first"][:12],
                              commits=lag["commits"])}


def rerun_root() -> Path:
    """The dispatch clone, which upkeep keeps level with origin/main: its ledger is read there."""
    return Path(os.environ.get("RM_OPS_RERUN_ROOT", "/home/mandrake/rm/dispatch"))


def scratch_runs_path() -> Path:
    return Path(os.environ.get("RM_SCRATCH_REAP_RUNS", Path.home() / ".local/state/rm-scratch-reap/runs.jsonl"))


def last_line(path, chunk=1 << 22):
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        pos = max(0, size - chunk)
        while True:
            f.seek(pos)
            buf = f.read(size - pos)
            lines = [ln for ln in buf.split(b"\n") if ln.strip()]
            if len(lines) >= 2 or pos == 0:
                return lines[-1].decode("utf-8", "replace") if lines else None
            pos = max(0, pos - chunk)


def disk_mounts():
    env = os.environ.get("RM_OPS_DISKS")
    if env:
        # each entry on its own: a bad one reads as its own UNMEASURED disk (mount None), never the whole family lost
        out = {}
        for i, kv in enumerate(env.split(",")):
            name, sep, mnt = kv.strip().partition("=")
            out[name if re.fullmatch(r"\w+", name) else "bad%d" % i] = mnt if sep and mnt else None
        return out
    # tmp: the /tmp tmpfs (18 GB, RAM-backed); full, every selftest's mkdtemp fails ENOSPC (TMP_SCRATCH_ENFORCE_MUTANTS_CLEAN_UP)
    return {"root": "/", "c": "/mnt/c", "d": "/mnt/d", "tmp": "/tmp"}


SO_RANGES = ("disk.scratch_outside_cap", "disk.scratch_outside_blind")


def _so_judgment(d, at, limit):
    """-> (row name, its stamp, count) of the cleaner's last finished judgment: rm_scratch_left, the rm/scratch clones a run LEFT
    that are not young work, from `end`, or from the `prev_end` a run's start keeps while it works. None when no run
    ended, the count is no number, or the judgment is over `limit` min older than the newest phase (two runs died)."""
    best = None
    for name in ("end", "prev_end"):
        r = d.get(name)
        if isinstance(r, dict) and is_num(r.get("at")) and finite(r["at"]) and (best is None or r["at"] > best[1]["at"]):
            best = (name, r)
    if best is None or at - best[1]["at"] > limit * 60 or not isinstance(best[1].get("measures"), dict):
        return None
    v = best[1]["measures"].get("rm_scratch_left")
    return (best[0], best[1]["at"], v) if is_num(v) and finite(v) and v >= 0 else None


def scratch_outside(san, now, rules):
    """disk.scratch_outside_cap (OP2): clones the pool cap cannot see and the cleaner cannot take, from its sanity
    record. Read only. The count is the last judgment's rm_scratch_left (_so_judgment): a live run's young clones are
    work, not a pile-up (2026-11-19 to 11-25 it rang on 13 to 37 clones, all but one or two YOUNG;
    OPS_SCRATCH_OUTSIDE_CAP_DRAIN_CLCI_TBVP). With no judgment, the newest phase's whole rm_scratch_clones, an upper
    bound. A record that is missing, torn, stale, dated ahead or without the count reads UNMEASURED and counts in
    disk.scratch_outside_blind, whose target alarms: unlike disk.scratch_dirty_*, no record is never a pass.
    Freshness is the stamp inside the file (the phase row or the running reaper's `beat`), never its mtime."""
    ms, why, phase, j = ranges_of(rules), need_ranges(rules, SO_RANGES), None, None
    limit = None if why else ms["disk.scratch_outside_cap"]["max_age_min"]
    if why is None:
        d = read_json(san)
        rows = [(r["at"], n) for n, r in (d.items() if isinstance(d, dict) else ())
                if n in ("start", "end") and isinstance(r, dict) and is_num(r.get("at")) and finite(r["at"])]
        if not rows:
            why = "sanity record missing or torn: %s" % san
        else:
            at, phase = max(rows)
            got = d[phase].get("measures")
            v = got.get("rm_scratch_clones") if isinstance(got, dict) else None
            # A run in progress stamps `beat` (scratch_reap.sanity_beat): a slow run that still moves is fresh, a hung
            # one stops beating (OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC). A beat older than the phase or ahead of the
            # clock says nothing.
            beat = d.get("beat")
            seen = beat if is_num(beat) and finite(beat) and at <= beat <= now + 300 else at
            if at > now + 300:
                why = "sanity record is dated %d s ahead of the clock" % (at - now)
            elif now - seen > limit * 60:
                why = "sanity record frozen: last stamped %s%s, %.0f min ago, limit %g" % (
                    iso(at), "" if seen == at else ", last beat %s" % iso(seen), (now - seen) / 60.0, limit)
            else:
                j = _so_judgment(d, at, limit)
                if j:
                    phase, at, v = j
                elif not is_num(v) or not finite(v) or v < 0:
                    why = "sanity record holds no rm_scratch_clones at its %s: %s" % (phase, str(d[phase].get("problems")))
    if why:
        return {"disk.scratch_outside_cap": U(why, "clones"), "disk.scratch_outside_distressed": U(why),
                "disk.scratch_outside_blind": M(1, "sources not seen", cause=why)}
    counts = "rm_scratch_left" if j else "rm_scratch_clones"
    pts = {"disk.scratch_outside_cap": M(v, "clones", phase=phase, at=iso(at), max_age_min=limit, counts=counts)}
    state = read_class(ms, "disk.scratch_outside_cap", pts)
    if state not in ALARMED:
        cause = "none"
    elif j:
        cause = "%s clones outside the pool cap left by the reaper (not young work) at the end of its run of %s" % (fmt(v), iso(at))
    else:
        cause = ("%s clones outside the pool cap at the %s of the reaper run of %s (young work counted: no finished run "
                 "judged them)" % (fmt(v), phase, iso(at)))
    pts["disk.scratch_outside_distressed"] = M(int(state in ALARMED), "1 when clones pile up outside the cap", state=state, cause=cause)
    pts["disk.scratch_outside_blind"] = M(0, "sources not seen", cause="none")
    return pts


RG_RANGES = ("disk.root_fall_gb", "disk.root_fall_blind")


def grower_line(w):
    """One writer of a growth capture, as the alarm title names it: the title is cut at 160, so who comes first."""
    return "pid %s %s %s GB: %s (cwd %s)" % (w.get("pid"), w.get("unit"), w.get("gb"), str(w.get("cmd") or "")[:60],
                                            w.get("cwd"))


def window_writers(sd, cap, t, window_s, chunk=1 << 20):
    """The writers of every capture in the fall's window, each pid once at its most, biggest first. The alarm rings a
    tick after the fall (it must hold), so the ringing tick's capture alone can name a bystander."""
    caps = [cap]
    try:
        with open(sd / "growth_captures.jsonl", "rb") as f:
            f.seek(max(0, f.seek(0, 2) - chunk))
            for line in f.read().split(b"\n"):
                try:
                    c = json.loads(line)
                    at = epoch(c.get("ts"))
                except (ValueError, AttributeError):
                    continue            # the cut first line of the tail, or a torn last one
                if at is not None and t - window_s - 60 <= at <= t + 1:
                    caps.append(c)
    except OSError:
        pass                            # the ringing tick's capture still names its writers
    most = {}
    for w in (w for c in caps for w in c.get("writers") or [] if isinstance(w, dict) and is_num(w.get("gb"))):
        if w["gb"] > most.get(w.get("pid"), {}).get("gb", -1):
            most[w.get("pid")] = w
    return sorted(most.values(), key=lambda w: -w["gb"])


def root_growth(sd, now, rules):
    """disk.root_fall_gb (GROWER_ALARM_WIRE_NOBODY_READS_IT): how far the root fell in disk_grower's window, from the
    newest row of growth.jsonl, which rm-scratch-pressure writes every 10 min. Distressed, the cause names the writers
    disk_grower caught in the captures of the fall's window (growth_capture.json must be of that same tick), so the grower is named while it still exists (the
    2026-10-31 and 11-04 falls went unnamed; alarms.log held the only GROWER line and nothing reads it). A row that is
    missing, torn, stale or dated ahead reads UNMEASURED and counts in disk.root_fall_blind. Read only; freshness is
    the row's own stamp."""
    ms, why = ranges_of(rules), need_ranges(rules, RG_RANGES)
    limit = None if why else ms["disk.root_fall_gb"]["max_age_min"]
    gp = sd / "growth.jsonl"
    if why is None:
        try:
            r = json.loads(last_line(gp) or "null")
            if not isinstance(r, dict):
                raise ValueError("no row")
            t, fall = r.get("t"), r.get("fall_gb")
            # OPS_ROOT_GROWER_MEASURE_CAUGHT_WRITING_QMOX: the alarm reads the fall that held for a tick (disk_grower
            # held_fall_gb), so walled-box churn reaped within a tick is not a grower; a row from before it reads fall_gb
            if "held_fall_gb" in r:
                fall = r.get("held_fall_gb")
            if not (is_num(t) and finite(t)):
                raise ValueError("the newest row has no stamp")
            if t > now + 300:
                raise ValueError("the newest row is dated %d s ahead of the clock" % (t - now))
            if now - t > limit * 60:
                raise ValueError("frozen: last row %s, %.0f min ago, limit %g" % (iso(t), (now - t) / 60.0, limit))
            if not (is_num(fall) and finite(fall)) or fall < 0:
                raise ValueError("the newest row holds no fall_gb" + (" (held_fall_gb)" if "held_fall_gb" in r else ""))
        except (OSError, ValueError) as e:
            why = "growth record %s: %s" % (gp, e)
    if why:
        return {"disk.root_fall_gb": U(why, "GB"), "disk.root_fall_distressed": U(why),
                "disk.root_fall_blind": M(1, "sources not seen", cause=why)}
    win = r.get("window_min")
    pts = {"disk.root_fall_gb": M(fall, "GB the root fell within %s min and still down a tick later" % win, at=iso(t),
                                  free_gb=r.get("free_gb"), raw_fall_gb=r.get("fall_gb"),
                                  top_writer_gb=r.get("top_writer_gb"), max_age_min=limit)}
    state = read_class(ms, "disk.root_fall_gb", pts)
    cause, writers = "none", []
    if state in ALARMED:
        cap = read_json(sd / "growth_capture.json")
        if isinstance(cap, dict) and cap.get("ts") == r.get("ts"):
            writers = window_writers(sd, cap, r["t"], (win if is_num(win) else 30) * 60)[:3]
            named = "; ".join(grower_line(w) for w in writers) or "no readable writer this tick (%s blind)" % cap.get("blind")
            gone = [f for f in cap.get("open_big") or [] if isinstance(f, dict) and f.get("deleted")][:1]
            named += "".join("; open deleted %s %s GB" % (f.get("path"), f.get("alloc_gb")) for f in gone)
        else:
            named = "writer unnamed: no growth_capture.json for the row of %s" % r.get("ts")
        cause = "%s; root fell %s GB in %s min (held a tick) to %s GB free at %s" % (named, fmt(fall), win, r.get("free_gb"),
                                                                                r.get("ts"))
    pts["disk.root_fall_distressed"] = M(int(state in ALARMED), "1 when the root falls fast", state=state,
                                         cause=cause, writers=writers)
    pts["disk.root_fall_blind"] = M(0, "sources not seen", cause="none")
    return pts


# WHEA (DDRIVE_PCIE_MONITOR_CORRECTED_FOR_NOW): Archmagi's D: NVMe (Kingston SFYRD4000G behind root port 0:6.3) logs
# WHEA-Logger 17, corrected PCIe AER errors, at a rising rate (6..16 a day, 2026-10-26..11-02). The System event log is
# readable without admin. Corrected = Level 3 (Warning); severe = Level 1/2 (Critical/Error) or id 18/20 (fatal), or
# 19, a corrected machine check: corrected, but the CPU, not this drive, so any one is news. Absolute path: a systemd
# user service has no /mnt/c on PATH (memwatch.py measured it). RM_OPS_WHEA_EVENTS names a file of canned lines (tests).
POWERSHELL = "/mnt/c/WINDOWS/System32/WindowsPowerShell/v1.0/powershell.exe"
WHEA_DAYS = 8
WHEA_SEVERE_IDS = (18, 19, 20)
WHEA_SKEW_S = 300      # a row this far ahead of WSL's clock still counts; further ahead, the reading is blind
WHEA_PS = ("$ErrorActionPreference='Stop'; try { $e = @(Get-WinEvent -FilterHashtable @{LogName='System'; "
           "ProviderName='Microsoft-Windows-WHEA-Logger'; StartTime=(Get-Date).AddDays(-%d)}) } catch { "
           "if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*') { $e = @() } else { 'ERR|' + $_.Exception.Message; exit 3 } }; "
           "foreach ($x in $e) { 'EV|{0}|{1}|{2}' -f $x.Id, $x.Level, $x.TimeCreated.ToUniversalTime().ToString('o') }; 'END|' + $e.Count")


def whea_lines():
    """-> the collector's raw lines: EV|id|level|iso-utc per event, then END|n. Raises OSError when it cannot ask."""
    canned = os.environ.get("RM_OPS_WHEA_EVENTS")
    if canned:
        return Path(canned).read_text(encoding="utf-8").splitlines()
    if not os.path.exists(POWERSHELL):
        raise OSError("no %s on this host (no Windows to ask)" % POWERSHELL)
    # A lost WSL launch (rc 1, "UtilAcceptVsock: accept4 failed 110", powershell never ran) goes again, as winbuild's
    # does: under host load it read blind on 4 single passes of 2026-11-25..26 and rejoined disk-20261115210535 each time.
    import winbuild  # lazy: only this collector needs it
    try:
        r = winbuild.run_interop_captured([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", WHEA_PS % WHEA_DAYS],
                                          capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, OSError) as e:
        raise OSError("powershell: %s" % e)
    out = (r.stdout or "").replace("\r", "").splitlines()
    if r.returncode != 0:
        raise OSError("powershell exit %d: %s" % (r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()))
    return out


def whea_parse(lines, now):
    """-> (events [(id, level, epoch)], why-not or None). A run with no END line, an END count that disagrees with the
    rows, or a row that will not parse is a blind reading: zero is claimed only when Windows said zero."""
    evs, end = [], None
    for ln in lines:
        f = ln.strip().split("|")
        if f[0] == "ERR":
            return [], "event log: " + "|".join(f[1:])
        if f[0] == "END":
            if end is not None:
                return [], "a second END line %r: the collector prints one" % ln
            end = f[1] if len(f) > 1 else ""
        elif f[0] == "EV":
            try:
                t = epoch(f[3])
                if t is None:
                    raise ValueError(f[3])
                evs.append((int(f[1]), int(f[2]), t))
            except (IndexError, ValueError):
                return [], "unreadable event row %r" % ln
        elif f[0]:
            return [], "unexpected line %r" % ln
    if end is None:
        return [], "no END line: the query did not finish"
    if not re.fullmatch(r"[0-9]+", end) or int(end) != len(evs):
        return [], "END says %r, %d rows read" % (end, len(evs))
    return evs, None


def whea_reading(now):
    """disk.whea_corrected_24h, disk.whea_severe_24h (rolling 24 h) and disk.whea_blind, with per-UTC-day counts of the
    last WHEA_DAYS days on the corrected point, so the daily curve is one read."""
    try:
        evs, why = whea_parse(whea_lines(), now)
    except (OSError, UnicodeError) as e:     # undecodable output is a blind reading, never a crash
        evs, why = [], str(e)
    ahead = max((e[2] - now for e in evs), default=0)
    if not why and ahead > WHEA_SKEW_S:
        # Windows' clock runs ahead of this one: the 24 h window cannot be placed, and dropping the row read a fatal as 0
        why = "a row dated %d s ahead of this clock (allowance %d s): the clocks disagree" % (ahead, WHEA_SKEW_S)
    if why:
        return {"disk.whea_corrected_24h": U(why, "events"), "disk.whea_severe_24h": U(why, "events"),
                "disk.whea_blind": M(1, "WHEA sources not seen", cause="WHEA count blind: " + why)}
    recent = [e for e in evs if now - DAY <= e[2] <= now + WHEA_SKEW_S]
    severe = [e for e in recent if e[1] in (1, 2) or e[0] in WHEA_SEVERE_IDS]
    corrected = [e for e in recent if e not in severe]
    by_day = {}
    for i, lv, t in evs:
        if not (i in WHEA_SEVERE_IDS or lv in (1, 2)):
            d = time.strftime("%Y-%m-%d", time.gmtime(t))
            by_day[d] = by_day.get(d, 0) + 1
    ids = sorted({e[0] for e in severe})
    newest = iso(max(e[2] for e in evs)) if evs else None
    return {"disk.whea_corrected_24h": M(len(corrected), "corrected WHEA hardware errors in 24 h", by_day_utc=by_day,
                                         newest=newest, days=WHEA_DAYS,
                                         cause="%d corrected WHEA errors in 24 h (by UTC day %s)" % (len(corrected), by_day)),
            "disk.whea_severe_24h": M(len(severe), "fatal or CPU WHEA errors in 24 h", ids=ids,
                                      cause="%d WHEA event(s) id %s (fatal 18/20, CPU machine check 19, or Level Error) in 24 h"
                                      % (len(severe), ids)),
            "disk.whea_blind": M(0, "WHEA sources not seen", cause="none")}


WHEA_QUIET_HOURS = 72   # 3 days: the drive logged at least 3 a day on every day of 2026-10-26..11-25, so 3 quiet days are a change


def whea_quiet(now, hours=WHEA_QUIET_HOURS):
    """-> (exit, line). The outcome check of DDRIVE_NVME_REPAIR_RESEAT_NEXT_SITTING: 0 when Windows reports no WHEA event
    in the last `hours` but a CPU machine check (19, not the drive), 1 when it reports one, 2 when it could not look."""
    try:
        evs, why = whea_parse(whea_lines(), now)
    except (OSError, UnicodeError) as e:
        evs, why = [], str(e)
    ahead = max((e[2] - now for e in evs), default=0)
    if not why and ahead > WHEA_SKEW_S:
        why = "a row dated %d s ahead of this clock (allowance %d s): the clocks disagree" % (ahead, WHEA_SKEW_S)
    if why:
        return 2, "UNMEASURED: WHEA count blind: %s" % why
    if hours > WHEA_DAYS * 24:
        return 2, "UNMEASURED: %d h is past the query's %d days" % (hours, WHEA_DAYS)
    hit = [e for e in evs if now - hours * HOUR <= e[2] and e[0] != 19]
    if hit:
        return 1, "NOT QUIET: %d WHEA event(s) in %d h, ids %s, newest %s" % (
            len(hit), hours, sorted({e[0] for e in hit}), iso(max(e[2] for e in hit)))
    return 0, "QUIET: no drive WHEA event in %d h (Windows listed %d in %d days)" % (hours, len(evs), WHEA_DAYS)

# ---- machine load (RIMMANDRAKE_WATCH_MACHINE_LOAD_OPS_MEASURES_NONE_HAND_LAUNCHES_SKIP; page
# design/specs/2026-11-29-machine-load-watch/boundary.md). 2026-11-29 Archmagi's load read 38 to 50 on 14 cores for hours
# and nothing rang; under it rm-family-clean.service failed with ENOMEM on D: (4:02 AM PST) and a copy to D: ended a vv
# matrix rerun (5:00 AM PST). The line: rimflow/machine_line.py.
LOAD_KEY = "disk.load_over_line"
LOAD_SSH_MAX_S = 30.0       # hang guard of one ssh reading, the seat probe's own bound through the same door: a hung host
                            # held the seat probe's ssh to the beat's kill every beat (steve_seat_probe's docstring)
LOAD_SSH_RESERVE_S = 2.0    # inside a beat: room left after the ssh for the family to write its points
HELD_GAP_MAX_S = 45 * 60    # a host rings only beside an earlier sample over the line at most this old: four
                            # disk passes (one each 10 to 12 min), so a jam that takes some Windows readings still rings
LOAD_SSH_MIN_S = 2.0        # a reading given less than this would read a slow ssh as a blind host


def _machine_line():
    rf = str(HERE.parent / "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import machine_line
    return machine_line


def load_hosts():
    """-> [(key part, display name, ssh target or None)]: this machine first ("here"), then each host of
    run_host.HOSTS (the machines with an ssh door) that is not this machine."""
    import socket
    _machine_line()                        # puts rimflow on the path
    import run_host
    me = re.sub(r"[^a-z0-9]+", "", (socket.gethostname() or "").lower())
    return [("here", socket.gethostname() or "this machine", None)] + [
        (k, run_host.show(k), door) for k, door in sorted(run_host.HOSTS.items()) if k != me]


def load_text(key, target, budget_s):
    """-> (text of machine_line.REMOTE_CMD's output, or None, why not). RM_OPS_LOADAVG (a JSON {key: text}) stands in
    for every machine (a test); else /proc/loadavg and the core count here, and ssh for a host, on the live store only."""
    canned = os.environ.get("RM_OPS_LOADAVG")
    if canned:
        try:
            d = json.loads(canned)
        except ValueError as e:
            return None, "RM_OPS_LOADAVG is not JSON: %s" % e
        return (d[key], None) if isinstance(d, dict) and isinstance(d.get(key), str) else (
            None, "RM_OPS_LOADAVG has no reading of %s" % key)
    ML = _machine_line()
    if target is None and key == "here":
        r = ML.read_local()
        if "could_not_look" in r:
            return None, r["could_not_look"]
        return "%s %s %s\n%d" % (r["load1"], r["load5"], r["load15"], r["cores"]), None
    if not target:
        return None, "no ssh door for %s (rimflow/run_host.py HOSTS)" % key
    if not live_store():    # a test's or a sample's pass on its own store never reaches a real host
        return None, "a pass on %s, not the live store: no ssh to %s" % (ops_dir(), key)
    if budget_s < LOAD_SSH_MIN_S:
        return None, "the beat left %.1f s, under the %.0f s an ssh reading needs" % (budget_s, LOAD_SSH_MIN_S)
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=%d" % max(1, min(10, int(budget_s))),
                            target, ML.REMOTE_CMD], capture_output=True, text=True, timeout=budget_s,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "ssh %s: %s" % (target, e)
    if r.returncode:
        return None, "ssh %s exit %d: %s" % (target, r.returncode, ((r.stderr or "") + (r.stdout or "")).strip())
    return r.stdout, None


def _smooth_machine_reading(key, r, now):
    """A host's Windows-side reading (machine_line.parse, source "machine") is ONE 3 s sample copied into the 1, 5 and
    15 minute slots, so a single spike read as a load held for 15 minutes (SteveDesktop 2026-12-13 00:30Z 41.8, 00:39Z
    45.3, 03:46Z 36.4, each back under 5 by the next pass: three false MACHINE_LOAD alarms). Smooth it across passes with
    machine_line.smooth (the local reader's own law) so 5 and 15 minute loads stay what they say; load1 stays the
    instant sample. State: load_smooth.json in the ops dir; a gap over 15 min restarts the averages at the sample. One
    sample then fills all three, and a pass comes about every 11 minutes, so even without a restart one sample carries
    9/10 of the 5 minute load and half the 15 minute one (Guardian 2026-12-25: 25.9 and then one 47.0 rang; 5 of the 7
    rings of 2026-12-23..25 began on one sample over the line). So r["before"] is the sample of the pass before, when it
    is at most HELD_GAP_MAX_S old (else None), and load_reading rings only when that sample was over the line too.
    Changes r in place."""
    ML = _machine_line()
    path = ops_dir() / "load_smooth.json"
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        state = state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        state = {}
    rec = state.get(key)
    prev, dt = None, None
    if isinstance(rec, dict) and isinstance(rec.get("at"), (int, float)) and isinstance(rec.get("avg"), list) \
            and len(rec["avg"]) == 3 and all(isinstance(v, (int, float)) for v in rec["avg"]):
        prev, dt = tuple(float(v) for v in rec["avg"]), now - rec["at"]
    avg = ML.smooth(prev, r["load1"], dt)
    last = rec.get("sample") if prev is not None and 0 <= dt <= HELD_GAP_MAX_S else None
    r["before"] = last if isinstance(last, (int, float)) else None
    state[key] = {"at": now, "avg": list(avg), "sample": r["load1"]}
    try:
        atomic_json(path, state)
    except OSError:
        pass        # the averages then restart at the next sample: a spike alone never rings, but may ring once more
    r["load5"], r["load15"] = avg[1], avg[2]


def load_reading(now):
    """disk.load5_<machine> (the 5 minute load average, with the 1 and 15 minute ones, the cores and the line beside it)
    for this machine and each host, and LOAD_KEY: how many machines have their 5 and 15 minute loads at or over their
    line (machine_line.sustained_over), with a cause that names each. A machine that cannot be read is UNMEASURED and
    named under `unread`; with none read, LOAD_KEY is UNMEASURED too: no reading is never 0."""
    ML = _machine_line()
    dl = beat_deadline()
    budget = LOAD_SSH_MAX_S if dl is None else min(LOAD_SSH_MAX_S, dl - time.time() - LOAD_SSH_RESERVE_S)
    out, over, unread, read = {}, [], [], 0
    for key, name, target in load_hosts():
        text, why = load_text(key, target, budget)
        r = ML.parse(text) if text is not None else {"could_not_look": why}
        if r.get("source") == "machine":
            _smooth_machine_reading(key, r, now)
        hit, said = ML.sustained_over(r)
        if hit is None:
            out["disk.load5_%s" % key] = U("%s: %s" % (name, said), "load")
            unread.append("%s (%s)" % (name, said))
            continue
        read += 1
        line, per, _ = ML.line_of(r["cores"])
        alarm_line, _ap, _ = ML.alarm_line_of(r["cores"])
        if hit and "before" in r and (r["before"] is None or r["before"] < alarm_line):
            hit = False     # one sample is not a load that stayed; the next pass's sample decides
        out["disk.load5_%s" % key] = M(round(r["load5"], 2), "5 minute load average on %s" % name, machine=name,
                                       load1=r["load1"], load15=r["load15"], cores=r["cores"], line=line,
                                       alarm_line=alarm_line, over=hit)
        if hit:
            over.append("%s %s" % (name, said))
    if not read:
        out[LOAD_KEY] = U("no machine's load could be read: %s" % "; ".join(unread), "machines")
        return out
    cause = ("machine load over its line: " + "; ".join(over)) if over else "no machine over its load line"
    out[LOAD_KEY] = M(len(over), "machines whose 5 and 15 minute loads are at or over their line", over=over,
                      unread=unread, cause=cause + ("; not read: " + "; ".join(unread) if unread else ""))
    return out


# The RimWorld version guard's standing reading (RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG; page
# design/specs/2026-12-03-game-version-guard/boundary.md): each game here and on each ssh host either reads the version
# our work expects (RimWorldExpectedVersion in src/Directory.Build.props) or is counted, and so is a Steam-managed game that Steam will update. A
# host's games are read by its own clone's game_version.py, through the load reading's door and hang guard.
# RM_OPS_GAMEVER (a JSON {key: check --json text}) stands in for every machine (a test).
GAMEVER_KEY = "disk.rimworld_version_off"
GAMEVER_REMOTE = "cd ~/rm/bench && python3 src/RimMandrake/Utils/game_version.py check --json"


def gamever_json(key, target, budget_s):
    """-> ({expected, games: [row]}, None) or (None, why not)."""
    canned = os.environ.get("RM_OPS_GAMEVER")
    if canned:
        try:
            d = json.loads(canned)
        except ValueError as e:
            return None, "RM_OPS_GAMEVER is not JSON: %s" % e
        text = d.get(key) if isinstance(d, dict) else None
        if not isinstance(text, str):
            return None, "RM_OPS_GAMEVER has no reading of %s" % key
    elif target is None and key == "here":
        try:
            import game_version as GV
            want, rows = GV.check()
            return {"expected": want, "games": rows, "workshop": GV.workshop_check(rows, want)}, None
        except Exception as e:  # noqa: BLE001 - could not look is said, never read as a match
            return None, "game_version.check: %s: %s" % (type(e).__name__, e)
    elif not target:
        return None, "no ssh door for %s (rimflow/run_host.py HOSTS)" % key
    elif not live_store():
        return None, "a pass on %s, not the live store: no ssh to %s" % (ops_dir(), key)
    elif budget_s < LOAD_SSH_MIN_S:
        return None, "the beat left %.1f s, under the %.0f s an ssh reading needs" % (budget_s, LOAD_SSH_MIN_S)
    else:
        try:
            r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=%d" % max(1, min(10, int(budget_s))),
                                target, GAMEVER_REMOTE], capture_output=True, text=True, timeout=budget_s,
                               stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            return None, "ssh %s: %s" % (target, e)
        text = r.stdout
        if r.returncode not in (0, 3):     # 3: a game is off, and the JSON says which
            return None, "ssh %s exit %d: %s" % (target, r.returncode, ((r.stderr or "") + (r.stdout or "")).strip()[-300:])  # cut-ok: the tail of a remote error
    try:
        d = json.loads(text)
        if not isinstance(d, dict) or not isinstance(d.get("games"), list):
            raise ValueError("no games list")
        return d, None
    except ValueError as e:
        return None, "%s: the reading is not check --json output: %s" % (key, e)


def rimworld_version_reading(now):
    """GAMEVER_KEY: MEASURED, how many games read another major.minor or will be updated by Steam, with a cause naming
    each; UNMEASURED when no game could be read (never 0). Games that could not be read are named under `unread`."""
    import game_version as GV
    dl = beat_deadline()
    budget = LOAD_SSH_MAX_S if dl is None else min(LOAD_SSH_MAX_S, dl - time.time() - LOAD_SSH_RESERVE_S)
    off, unread, read = [], [], 0
    for key, name, target in load_hosts():
        d, why = gamever_json(key, target, budget)
        if d is None:
            unread.append("%s (%s)" % (name, why))
            continue
        for r in d["games"]:
            o = GV.off(r) if isinstance(r, dict) and "name" in r else None
            if o is None:
                unread.append("%s %s (%s)" % (name, r.get("name", "?") if isinstance(r, dict) else "?",
                                              r.get("could_not_look", "no reading") if isinstance(r, dict) else "no row"))
                continue
            read += 1
            if o:
                off.append("%s on %s: %s" % (r["name"], name, "RimWorld %s, expects %s" % (r["version"], r["expected"])
                                             if not r["match"] else "Steam will update it (buildid %s, target %s)" % (
                                                 (r.get("steam") or {}).get("buildid"), (r.get("steam") or {}).get("TargetBuildID"))))
        ws = d.get("workshop") if isinstance(d.get("workshop"), dict) else {"could_not_look": "no Workshop reading"}
        if "could_not_look" in ws:
            unread.append("%s Workshop (%s)" % (name, ws["could_not_look"]))
        for x in ws.get("lost") or []:
            off.append("Workshop mod %s (%s) on %s, loaded by %s, lost RimWorld %s: %s" % (
                x.get("packageId"), x.get("wsid"), name, ",".join(x.get("games") or []), d.get("expected"), x.get("why")))
    if not read:
        return {GAMEVER_KEY: U("no game's RimWorld version could be read: %s" % "; ".join(unread), "games")}
    cause = ("games off the expected RimWorld version: " + "; ".join(off)) if off else "every game read reads the expected RimWorld version"
    return {GAMEVER_KEY: M(len(off), "games off their RimWorld version, about to be updated by Steam, or loading a Workshop "
                                     "mod that lost that version", off=off,
                           unread=unread, cause=cause + ("; not read: " + "; ".join(unread) if unread else ""))}


CENSUS_FILE = "census.json"
CENSUS_PARTS = ("pool", "stranded", "seat")
# The clone censuses (the worker-clone pool, the stranded scratch clones, the seat and role clones' dirt) are about 75 % of
# the disk pass's cost (a git process or six for every clone, 144 starts a pass) and do not change in one round. The clock
# rm-ops-census.timer (every 30 min) reads them into census.json and the disk family carries that reading with its age. The
# bound guards a dead clock: past it the pass reads the censuses itself, as it did before the clock, so no reading freezes.
CENSUS_MAX_AGE_S = 45 * 60


def run_census(now=None):
    """Read the three censuses (each is git and find subprocesses, so in parallel) and keep them in census.json:
    {"v", "t", "at", "took_s", "errors": {part: why}, "pool", "stranded", "seat"}. A part that failed is in `errors` and
    the record is then not carried (census_kept): the next pass reads again. -> the record."""
    from concurrent.futures import ThreadPoolExecutor
    now = time.time() if now is None else now
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    t0 = time.time()
    rec = {"v": 1, "t": now, "at": iso(now), "errors": {}}
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {}
        try:
            import scratch_clone
            try:
                import scratch_reap
                scratch_reap.mirror_tips()     # its cache fills by appending: fill it before scratch_stranded's threads read it
            except Exception:  # noqa: BLE001 - scratch_stranded raises the same cause in its own future, read below
                pass
            futs["pool"] = ex.submit(scratch_clone.pool_reading, cached_sizes=True)     # sizes up to SIZE_MAX_AGE_S old
            futs["stranded"] = ex.submit(scratch_clone.scratch_stranded)
        except Exception as e:  # noqa: BLE001 - an import that fails is the pool alarm, never silence
            rec["errors"]["pool"] = rec["errors"]["stranded"] = "%s: %s" % (type(e).__name__, e)
        futs["seat"] = ex.submit(seat_dirt_reading)
        for part, f in futs.items():
            try:
                rec[part] = f.result()
            except Exception as e:  # noqa: BLE001 - one census failing never costs the others
                rec["errors"][part] = "%s: %s" % (type(e).__name__, e)
    rec["took_s"] = round(time.time() - t0, 1)
    atomic_json(ops_dir() / CENSUS_FILE, rec)
    return rec


def census_kept(now):
    """-> the census record when it is whole (a part that failed is absent from it) and not older than CENSUS_MAX_AGE_S,
    else None."""
    p = ops_dir() / CENSUS_FILE
    rec = _obj(read_json(p)) if p.exists() else {}
    if (rec.get("v") == 1 and is_num(rec.get("t")) and all(isinstance(rec.get(k), dict) for k in CENSUS_PARTS)
            and -300 <= now - rec["t"] <= CENSUS_MAX_AGE_S):
        return rec
    return None


class _Census:
    """One part of a census record, as the future that c_disk's readers took (result() raises when the part failed)."""

    def __init__(self, fut, part, age_s):
        self.fut, self.part, self.age_s = fut, part, age_s

    def result(self):
        rec = self.fut.result() if hasattr(self.fut, "result") else self.fut
        if self.part in (rec.get("errors") or {}):
            raise RuntimeError(rec["errors"][self.part])
        return rec[self.part]


def c_disk(now, rules, ctx):
    # The slow reads wait on subprocesses (find over the pool, git over the scratch clones and the seat and role clones).
    # They are the censuses (run_census): rm-ops-census.timer keeps them, this pass carries the last reading with its age,
    # and takes them itself only when that record is missing, failed or older than CENSUS_MAX_AGE_S. In series they took
    # 21-29 s at load 45 on 2026-11-22, past the sense phase's 15 s kill (RIMMANDRAKE_UNBLIND_OPS_DISK_FAMILY_TWENTY_OVERRUNS_STRAIGHT).
    from concurrent.futures import ThreadPoolExecutor
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    ex = ThreadPoolExecutor(max_workers=3)
    f_load = ex.submit(load_reading, now)       # an ssh to each host: overlaps the slow reads below
    f_ver = ex.submit(rimworld_version_reading, now)     # the same door, the same overlap
    try:
        rec = census_kept(now)
        if rec is None:
            f_cen, age_s = ex.submit(run_census, now), 0.0
        else:
            f_cen, age_s = rec, max(0.0, now - rec["t"])
        f_pool, f_scr, f_seat = (_Census(f_cen, k, age_s) for k in CENSUS_PARTS)
        out = _c_disk(now, rules, ctx, f_pool, f_scr, f_seat)
        try:
            out.update(f_load.result())
        except Exception as e:  # noqa: BLE001 - this reading failing never costs the family's other points
            out[LOAD_KEY] = U("%s: %s" % (type(e).__name__, e), "machines")
        try:
            out.update(f_ver.result())
        except Exception as e:  # noqa: BLE001 - this reading failing never costs the family's other points
            out[GAMEVER_KEY] = U("%s: %s" % (type(e).__name__, e), "games")
        return out
    finally:
        ex.shutdown(wait=True)


def scratch_reading(now, out):
    """disk.scratch_total_gb and disk.scratch_refused_gb from the reaper's last runs.jsonl row. The row is aged from
    `end_epoch`, when it was written (an old row without it: from `ts`, its run's start). Aged by the start, a 2 h run
    read 2 h stale the moment it landed (RIMMANDRAKE_SPEED_SCRATCH_REAP_APPLY_RUNS_PASS_TWO_HOURS). The 3 h bound: danger,
    a dead or hung reaper writes no row and its last reading freezes; evidence, runs ended 1.5-2.3 h apart on Archmagi
    (journal, 2026-11-24..26), so a live reaper's row is never 3 h old."""
    p = scratch_runs_path()
    try:
        r = json.loads(last_line(p) or "null")
        t = r["end_epoch"] if "end_epoch" in r else epoch(r["ts"])
        if not (is_num(t) and finite(t)):
            raise ValueError("the reaper's last row has a bad end_epoch (%r)" % (t,))
        age_h = (now - t) / HOUR
        tot, nob = {}, 0
        rows = r.get("rows")
        if not rows:
            raise ValueError("the reaper's last run has no rows (a scan that saw nothing is not 0 GB)")
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("verdict"), str):
                nob += 1
                continue
            if row.get("verdict") != "DELETED":
                if not (is_num(row.get("bytes")) and finite(row["bytes"])):
                    nob += 1
                    continue
                tot[row.get("verdict")] = tot.get(row.get("verdict"), 0) + row["bytes"]
        if age_h < -5 / 60:
            raise ValueError("the reaper's last row is dated in the future (%s)" % iso(t))
        if age_h > 3:
            raise ValueError("the reaper's last row was written %.1f h ago (run of %s)" % (age_h, r["ts"]))
        mk = M if not nob else (lambda v, u, **x: E(v, "%d scratch row(s) with no byte count (not counted)" % nob, u, **x))
        out["disk.scratch_total_gb"] = mk(round(sum(tot.values()) / 1e9, 1), "GB of agent scratch the reaper sees",
                                         run=r["ts"], written=iso(t), young_gb=round(tot.get("YOUNG", 0) / 1e9, 1),
                                         refuse_gb=round(tot.get("REFUSE", 0) / 1e9, 1))
        out["disk.scratch_refused_gb"] = mk(round(tot.get("REFUSE", 0) / 1e9, 1), "GB old enough to reap but refused")
    except (OSError, ValueError, KeyError, TypeError) as e:
        out["disk.scratch_total_gb"] = U("scratch_reap runs.jsonl (%s): %s" % (p, e))
        out["disk.scratch_refused_gb"] = U("scratch_reap runs.jsonl: %s" % e)


def _c_disk(now, rules, ctx, f_pool, f_scr, f_seat):
    out = {}
    for name, mnt in disk_mounts().items():
        try:
            if mnt is None:
                raise OSError("bad RM_OPS_DISKS entry (want name=mount)")
            if mnt.startswith("/mnt/") and not os.path.ismount(mnt):
                raise OSError("not a mount point (the drive is not mounted; df would read the parent volume)")
            du = shutil.disk_usage(mnt)
            if du.total <= 0:
                raise OSError("total 0")
            out["disk.%s_free_gb" % name] = M(round(du.free / 1e9, 1), "GB free on %s" % mnt,
                                             total_gb=round(du.total / 1e9, 1))
            out["disk.%s_used_gb" % name] = M(round(du.used / 1e9, 1), "GB used on %s" % mnt)
            if name == "tmp":       # a small volume: the share is the honest line, GB free the absolute floor
                out["disk.tmp_used_pct"] = M(round(100 * du.used / du.total, 1), "% used on " + mnt)
        except OSError as e:
            out["disk.%s_free_gb" % name] = U("%s: %s" % (mnt or name, e))
            out["disk.%s_used_gb" % name] = U("%s: %s" % (mnt or name, e))
            if name == "tmp":
                out["disk.tmp_used_pct"] = U("%s: %s" % (mnt or name, e))
    p = scratch_runs_path()
    scratch_reading(now, out)
    # The expiry's own record. A missing or torn record is the alarm, not silence: nothing proves the expiry runs.
    rec = p.with_name("last_run.json")
    try:
        d = json.loads(rec.read_text())
        ok_t = d.get("last_ok_epoch") if isinstance(d, dict) else None
        if not (is_num(ok_t) and finite(ok_t)):
            raise ValueError("no successful run on record")
        if ok_t > now + 900:    # one pass of slack, as `now` is taken before this runs; a record from a fast clock would hold the alarm off for as long as it was fast
            raise ValueError("last clean run is in the future")
        out["disk.scratch_ok_age_h"] = M(math.ceil((now - ok_t) / HOUR * 100) / 100, "hours since the expiry last ran clean",
                                         failures=d.get("failures"), freed_bytes=d.get("freed_bytes"))
    except (OSError, ValueError) as e:
        out["disk.scratch_ok_age_h"] = M(9999, "hours since the expiry last ran clean", why="%s: %s" % (rec, e))
    # The cleaner's own sanity at each end of its last run (CLEANER_SANITY_BUILD_SPEAKS_UP_WHEN_FILTHY). The Dispatcher
    # carries it to the Conductor log; these file or reopen its one fixed item. No record yet is a clean reading of 0:
    # disk.scratch_ok_age_h above already alarms on a cleaner that never ran.
    san = rec.with_name("sanity.json")
    out.update(scratch_dirty(san))
    out.update(scratch_outside(san, now, rules))
    out.update(root_growth(rec.parent, now, rules))
    out.update(whea_reading(now))
    # The bounded worker-clone pool (WORKER_CLONES_MONITOR_POOL_NOT_RABBITS): read live each tick, never from a cache.
    # One number alarms: clones over the cap, bytes over the cap, plus every clone holding unpushed work nobody is using,
    # in the pool or anywhere else a helper clones (rm/scratch, session dirs: LIQUIDNET_SURFACEGAP_FIX_UNLANDED_CLONES).
    # A pool that cannot be read is the alarm too (9999), not silence.
    age_min = round(f_pool.age_s / 60.0, 1)     # how old the censuses are (0: read by this pass)
    try:
        pr, ss = f_pool.result(), f_scr.result()
        out["disk.pool_clones"] = M(pr["count"], "worker clones in the pool (cap %d)" % pr["max_clones"])
        out["disk.pool_gb"] = M(pr["gb"], "GB the pool holds")
        # the pool's limit is the disk floor (scratch_clone.pool_admit): its margin is the reading, unreadable floor = UNMEASURED
        out["disk.pool_floor_margin_gb"] = (M(pr["margin_gb"], "GB free on / above the pool floor, after the largest clone",
                                              floor_gb=pr["floor_gb"], root_free_gb=pr["root_free_gb"])
                                            if pr.get("margin_gb") is not None else U(pr.get("floor_error") or "no floor", "GB"))
        out["disk.pool_oldest_h"] = M(pr["oldest_h"], "hours since the oldest pool clone was made")
        # holds: what the reader saw in each stranded clone, so a one-pass ring can be told from real work afterwards
        # (work_belt-20261209112455: two clean clones read stranded once, and the row kept only their paths)
        holds = {r["path"]: r.get("holds") for r in ss.get("rows") or () if r.get("stranded")}
        holds.update({r["name"]: r.get("unpushed") for r in pr.get("clones") or () if r.get("stranded")})
        out["disk.pool_breach"] = M(pr["breach"] + len(ss["stranded"]), "pool breaches: over count, under the disk floor, stranded unpushed clones",
                                    stranded=pr["stranded"] + ss["stranded"], unpushed=pr["unpushed"], holds=holds, census_age_min=age_min)
    except Exception as e:
        out["disk.pool_breach"] = M(9999, "pool breaches", why="pool unreadable: %s" % str(e))
    seat = f_seat.result()
    for p in seat.values():
        if isinstance(p, dict):
            p["x"] = dict(p.get("x") or {}, census_age_min=age_min)
    out.update(seat)
    return out


def scratch_dirty(san):
    """disk.scratch_dirty_start/_end from the cleaner's sanity.json. Mid-run the end is the last finished run's
    (`prev_end`, marked running), never a clean 0 (RIMMANDRAKE_HOLD_SCRATCH_DIRTY_END_WHILE_CLEANER_RUNS)."""
    out = {}
    for end in ("start", "end"):
        try:
            d = json.loads(san.read_text()) if san.exists() else {}
            row = d.get(end)
            running = end == "end" and not row and isinstance(d.get("prev_end"), dict)
            row = (d["prev_end"] if running else row) or {}
            x = {"running": True} if running else {}
            out["disk.scratch_dirty_" + end] = M(len(row.get("problems") or []), "sanity problems at the %s of the last run" % end,
                                                 problems=(row.get("problems") or [])[:6],
                                                 residual=(row.get("residual") or [])[:4], **x)
        except (OSError, ValueError, AttributeError) as e:
            out["disk.scratch_dirty_" + end] = M(9999, "sanity problems at the %s of the last run" % end, why="%s: %s" % (san, e))
    return out


def seat_dirt_reading():
    """disk.seat_dirt (RIMMANDRAKE_ALARM_SEAT_CLONE_DIRT_OLDER_THAN_AN_HOUR): paths dirty for over an hour that no safe
    class covers, and safe-class paths the tidy left past seat_dirt.TIDY_LATE_MIN, in the seat clone and in every role
    clone (seat_dirt.clones; the Dispatcher's role runs and the art daemon write there:
    RIMMANDRAKE_MOVE_SEAT_CLONE_WRITERS_INTO_OWN_POOL_CLONES). A read only: the tidy that lands the safe classes fetches
    and pushes, so it runs in rm-seat-tidy.timer, never here under the sense phase's 15 s kill
    (RIMMANDRAKE_UNBLIND_OPS_DISK_FAMILY_TWENTY_OVERRUNS_STRAIGHT). Unreadable is 9999, never silence."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import seat_dirt
        from concurrent.futures import ThreadPoolExecutor
        stale, fresh, late, paths, unread = 0, 0, 0, [], []

        def one(clone):
            try:
                return seat_dirt.reading(clone)
            except Exception as e:  # noqa: BLE001 - one unreadable clone makes the whole reading unreadable below
                return e
        cl = seat_dirt.clones()
        with ThreadPoolExecutor(max_workers=max(1, len(cl))) as ex:     # each clone's reading is git subprocesses
            got = list(ex.map(one, cl))
        for clone, r in zip(cl, got):
            tag = "" if clone == seat_dirt.SEAT_CLONE else os.path.basename(clone) + ":"
            if isinstance(r, Exception):
                unread.append("%s %s" % (clone, str(r)))
                continue
            stale += r["stale"]
            fresh += r["fresh"]
            late += r.get("tidy_late", 0)
            paths += [tag + p for p in r["stale_paths"]]
        if unread:
            return {"disk.seat_dirt": M(9999, "paths dirty in the seat and role clones", why="unreadable: " + "; ".join(unread))}
        return {"disk.seat_dirt": M(stale, "paths dirty in the seat and role clones over %d min" % seat_dirt.STALE_MIN,
                                    paths=paths[:12], fresh=fresh, tidy_late=late)}
    except Exception as e:
        return {"disk.seat_dirt": M(9999, "paths dirty in the seat clone", why="unreadable: %s" % str(e))}


def systemctl_json(*args):
    r = subprocess.run(["systemctl", "--user"] + list(args) + ["-o", "json", "--no-pager"], capture_output=True,
                       text=True, timeout=30)
    if r.returncode != 0:
        raise RuntimeError("systemctl %s: exit %d %s" % (" ".join(args), r.returncode, r.stderr.strip()))
    return json.loads(r.stdout or "[]")


def one_shot_units(names):
    """signal_watch.one_shots: a dead harness scope or arena run is reported by whoever started it, not a failed timer
    (SCOPE_ALARM_FIX_DEAD_SELFTEST_STILL_SHOUTS). No timer list, or no reading: nothing is excused."""
    rf = str(HERE.parent / "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import signal_watch
    try:
        timers = [t.get("unit") for t in systemctl_json("list-timers", "--all") if isinstance(t, dict)]
    except Exception:  # noqa: BLE001
        return set()
    return signal_watch.one_shots(names, timers)


BLIP_GRACE_MIN = 45     # a timer unit still failed this long after its failed run is not waiting on its next run
BLIP_DAY_FAILS = 3      # this many failed runs of one unit in 24 h is a flapping unit, never a blip


def journal_runs(unit, since_h=24, run=None):
    """-> [(t, failed)] oldest first, one row per run of `unit` in the last since_h hours, read from systemd's own lines
    (a job-start "Starting" line opens a run; JOB_RESULT=failed or a UNIT_RESULT line fails it; t is the run's last
    failure, else its start). None when the journal cannot be read: the caller then counts the failure."""
    cmd = ["journalctl", "--user", "-u", unit, "--since", "-%dh" % since_h, "-o", "json", "--no-pager"]
    try:
        r = (run or subprocess.run)(cmd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    runs = []
    for line in r.stdout.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict) or e.get("SYSLOG_IDENTIFIER") != "systemd":
            continue
        try:
            t = int(e.get("__REALTIME_TIMESTAMP")) / 1e6
        except (TypeError, ValueError):
            continue
        job = e.get("JOB_RESULT")
        if e.get("JOB_TYPE") == "start" and not job:
            runs.append([t, False, False])
        elif job == "failed" or e.get("UNIT_RESULT") not in (None, "", "success"):
            if not runs or runs[-1][2]:   # no open run (its Starting fell before the window, or a start-limit hit):
                runs.append([t, True, False])   # a failed run of its own, never painted over an earlier one
            runs[-1][:2] = [t, True]
            runs[-1][2] = job == "failed"
        elif job and runs:
            runs[-1][2] = True
    return [(x[0], x[1]) for x in runs]


def blip_wait(runs, now, grace_min=BLIP_GRACE_MIN, day_fails=BLIP_DAY_FAILS):
    """-> why a failed timer unit is only awaiting its next run (one failed run after a good one, recent, not flapping),
    or None when its failure counts. RELAPSE_TIMERS_FIX_DIED_TWICE: timers-20261106020038 reopened twice on such blips
    (testq-tick 2026-11-06T06:30Z, rm-deploy-update 10:20Z), each healed by its own next run, while the real defects
    (rm-account-handover-system, rm-scratch-reap) failed run after run. Unreadable or silent journal: counts."""
    if not runs or not runs[-1][1]:
        return None
    fails = sum(1 for r in runs if r[1])
    if fails >= day_fails:
        return None
    if len(runs) >= 2 and runs[-2][1]:
        return None
    age = (now - runs[-1][0]) / 60.0
    if age >= grace_min:
        return None
    return "one failed run %.0f min ago after a good one (%d failed in 24 h); counts at %d min or on a second" % (
        max(age, 0), fails, grace_min)


CANT_OPEN = re.compile(r"can't open file '(/[^']+?)/(src/[^']+)': \[Errno 2\]")


def program_arriving(unit, run=None):
    """-> why a failed unit's last start only lacked its script, which is here now or on its way, else None. A unit
    enabled before the verified pointer holds its program fails "can't open file" until the pointer passes the commit
    (rm-troubleshooter-prod 2026-12-11). A script that is absent and not held absent, or a pointer that does not guard
    (it may never bring it), counts."""
    cmd = ["journalctl", "--user", "-u", unit, "-n", "20", "-o", "cat", "--no-pager"]
    try:
        r = (run or subprocess.run)(cmd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    last = r.stdout[r.stdout.rfind("Starting ") + 1:]
    hit = CANT_OPEN.search(last)
    if not hit:
        return None
    root, rel = hit.groups()
    if os.path.exists(os.path.join(root, rel)):
        return "%s was not there at its last start and is now; its next timer run decides" % rel
    import verified_pointer as VP
    if rel in VP.held_absent(root, [rel])[0] and VP.guarding()[0]:
        return "%s waits for the verified pointer; its next timer run after that decides" % rel
    return None


def awaiting_retry(units, now, timers=None, runs_of=None, most=4, arriving_of=None):
    """-> {unit: why} for the failed units whose same-named timer is armed (a next elapse on record: something will run
    them again) and whose failure is a blip_wait blip or a program_arriving one. Timer rows are list-timers --all rows. No timer list, a timer with
    no next elapse, a unit past the first `most` (bounds journalctl at most x 20 s), or an error: nothing is excused."""
    if not units:
        return {}
    try:
        if timers is None:
            timers = systemctl_json("list-timers", "--all")
        armed = {t.get("unit") for t in timers if isinstance(t, dict) and t.get("next")}
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for n in units[:most]:
        if n.rsplit(".", 1)[0] + ".timer" not in armed:
            continue
        try:
            why = (arriving_of or program_arriving)(n) or blip_wait((runs_of or journal_runs)(n), now)
        except Exception:  # noqa: BLE001  one unit's bad journal costs that unit its excuse, never the reading
            why = None
        if why:
            out[n] = why
    return out


PULSE_DEPLOY = "/home/mandrake/rm/pulse-deploy"   # rm-deploy-update's checkout (env RM_PULSE_DEPLOY overrides)


def deploy_update_age(now, root=None):
    """-> (minutes since rm-deploy-update last fast-forwarded the pulse-deploy checkout, why) or (None, why).
    pulse.update_code touches .git/pulse_update_last_good only on a good pull, so a pull refused for a dirty tree or a
    stale ref lock ages it while the unit may read anything (PULSE_DEPLOY_UNSTICK_DIRTY_CHECKOUT: stuck 2026-11-01 to
    11-02, the units it feeds ran old code, nothing alarmed). No checkout: UNMEASURED; a checkout with no stamp has
    never had a good pass on record, which is the alarm, not a blank."""
    root = Path(root or os.environ.get("RM_PULSE_DEPLOY") or PULSE_DEPLOY)
    if not (root / ".git").is_dir():
        return None, "no deploy checkout at %s" % root
    try:
        return round(max(now - (root / ".git" / "pulse_update_last_good").stat().st_mtime, 0) / 60.0, 1), "stamp"
    except FileNotFoundError:
        return 99999.0, "no good update pass on record (%s/.git/pulse_update_last_good absent)" % root
    except OSError as e:
        return None, "stamp unreadable: %s" % str(e)


def timer_cost_remote(target):
    """Read a remote host through the load watch's existing SSH door and deadline."""
    deadline = beat_deadline()
    budget = LOAD_SSH_MAX_S if deadline is None else min(LOAD_SSH_MAX_S, deadline - time.time() - LOAD_SSH_RESERVE_S)
    if budget < LOAD_SSH_MIN_S:
        raise OSError("the beat left too little time for the timer cost host reading")
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", target,
                        "python3 /home/mandrake/rm/dispatch/src/RimMandrake/Utils/timer_cost.py pending"],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=budget)
    if r.returncode:
        raise OSError("timer costs on %s: %s" % (target, r.stderr or r.stdout))
    rows = json.loads(r.stdout)
    if not isinstance(rows, list):
        raise ValueError("timer costs on %s are not a list" % target)
    return rows


def timer_cost_point():
    """Unacknowledged per-job breaches; a later good run cannot erase an unseen overrun."""
    import timer_cost
    rows, unread, read = [], [], 0
    try:
        rows.extend(timer_cost.pending())
        read += 1
    except (OSError, ValueError, timer_cost.sqlite3.Error) as e:
        unread.append("local timer cost records: " + str(e))
    if live_store():
        for key, name, target in load_hosts():
            if target:
                try:
                    rows.extend(timer_cost_remote(target))
                    read += 1
                except (OSError, ValueError, subprocess.SubprocessError) as e:
                    unread.append("%s: %s" % (name, e))
            elif key != "here":
                unread.append("no timer cost SSH door for " + name)
    if not read or (unread and not rows):
        return U("; ".join(unread))
    import game_names as GN
    why = "; ".join("%s/%s: %s; inspect timer_cost.py report, then timer_cost.py acknowledge %s on %s" %
                    (GN.show_machine(r["host"]), r["unit"], json.dumps(r["over"], sort_keys=True), r["unit"],
                     GN.show_machine(r["host"])) for r in rows)
    return M(len(rows), "timer jobs over their stated cost line", jobs=rows, unread=unread,
             units=[r["host"] + "/" + r["unit"] for r in rows],
             why=why + ("; NOT READ: " + "; ".join(unread) if unread else ""))


PROMISE_STANDS_S = 1800     # a promise broken for two deadman passes (15 min each): one late reading rings nobody


def promises_point(now, path=None):
    """The live promises that the dead-man check (deadman_check.py) reads broken for PROMISE_STANDS_S. Its own phone
    route is off, and its ticket waits for a worker that no program starts: one promise stood broken from Dec 25 to
    Dec 28, 2026 and nobody was told."""
    p = Path(path or ops_dir() / "live_sweep.json")
    d = read_json(p)
    if not isinstance(d, dict) or not isinstance(d.get("t"), (int, float)):
        return U("no readable sweep at %s" % p)
    if now - d["t"] > 4 * PROMISE_STANDS_S:
        return M(1, "live promises broken for 30 min", units=["rm-deadman.timer"],
                 why="the dead-man check last swept %d min ago" % ((now - d["t"]) // 60))
    if d.get("blind"):
        return U("the last sweep could not see systemd")
    rows = [b for b in d.get("broken") or [] if now - b.get("since", now) >= PROMISE_STANDS_S]
    return M(len(rows), "live promises broken for 30 min", units=[b["item"] for b in rows][:12],
             why="; ".join("%s: %s" % (b["item"], b["why"]) for b in rows[:4]))


def c_timers(now, rules, ctx):
    out = {"timers.cost_over_line": timer_cost_point(), "timers.promises_broken": promises_point(now)}
    age, why = deploy_update_age(now)
    out["timers.deploy_update_age_min"] = (U(why, "min") if age is None
                                           else M(age, "min since the deploy checkout last fast-forwarded", why=why))
    try:                # two sources: neither one's failure takes the other's reading
        failed = systemctl_json("list-units", "--failed", "--all")
        names = sorted(str(u.get("unit") if isinstance(u, dict) else u) for u in failed)
        real = [n for n in names if n not in one_shot_units(names)]
        shots = sorted(set(names) - set(real))[:12]
        waiting = awaiting_retry(real, now)
        real = [n for n in real if n not in waiting]
        out["timers.failed_units"] = M(len(real), "failed user units", units=real[:12], one_shots=shots,
                                       awaiting_retry=waiting)
    except Exception as e:  # noqa: BLE001
        out["timers.failed_units"] = U("list-units: %s: %s" % (type(e).__name__, str(e)))
    try:
        timers = systemctl_json("list-timers", "--all")
    except Exception as e:  # noqa: BLE001
        out["timers.overdue_timers"] = U("list-timers: %s: %s" % (type(e).__name__, str(e)))
        return out
    over, nob = [], 0
    for t in timers:
        nxt = t.get("next") if isinstance(t, dict) else "bad"
        if nxt and (isinstance(nxt, bool) or not isinstance(nxt, (int, float))):
            nob += 1
        elif nxt and nxt / 1e6 < now - 600:
            over.append(t.get("unit"))
    mk = M if not nob else (lambda v, u, **x: E(v, "%d timer row(s) unreadable (not counted)" % nob, u, **x))
    out["timers.overdue_timers"] = mk(len(over), "timers whose next elapse is over 10 min past", units=over[:12])
    return out


def c_flow(now, rules, ctx):
    import ops_ledger as pc
    model = pc._model()
    events = pc.read_ledger(origin=rerun_root())
    ctx["events"] = events
    world = model.replay(events)
    ctx["known_ids"] = set(world.items)
    ctx["open_ids"] = {i for i, it in world.items.items() if it.open}
    closes = {}
    c24 = set()
    v24 = 0
    for ev in events:
        t = model.epoch(ev.get("ts")) or 0
        if ev.get("event") == "close":
            closes.setdefault(ev.get("id"), []).append(t)
            if t >= now - DAY:
                c24.add(ev.get("id"))
        elif ev.get("event") == "verify" and t >= now - DAY and ev.get("result") == "pass":
            v24 += 1
    ctx["closes"] = closes
    ctx["closed_fixes"] = {i: it.closed_sha for i, it in world.items.items() if it.state == "done" and it.closed_sha}
    out = {"flow.closes_24h": M(len(c24), "items closed, 24 h"),
           "flow.verify_pass_24h": M(v24, "verify pass events, 24 h (maker or not)")}
    lapsed = sum(1 for it in world.items.values() if it.open and model.lease_status(it, now) == "lapsed")
    out["flow.lapsed_leases"] = M(lapsed, "open items with a lapsed lease")
    out["flow.ghost_runs"] = ghost_runs_reading()
    return out


def ghost_runs_reading(p=None, now=None, unit_loaded=None):
    """flow.ghost_runs (RIMMANDRAKE_END_GHOST_RUNS_STORE_SAYS_STARTED_SYSTEMD_GONE): runs the control store holds started
    whose unit systemd reads gone, so their end receipt never ran (an account switch stops units this way). The pass
    ends them itself first (control.reconcile, what `pipe doctor` does) and says what it ended in `healed`; the value
    is what is still left, so the alarm is for a ghost the heal could not end. A unit systemd cannot read is listed,
    never counted, never ended; an unreadable store is UNMEASURED."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "rimflow"))
        import control
        kw = {"p": p, "now": now, "unit_loaded": unit_loaded}
        before = {r["unit"] for r in control.ghosts(**kw)["gone"]}
        control.reconcile(**kw)
        g = control.ghosts(**kw)
    except Exception as e:  # noqa: BLE001  could not look: said, never a 0
        return U("control store or systemd unreadable: %s: %s" % (type(e).__name__, str(e)))
    left = [r["unit"] for r in g["gone"]]
    return M(len(left), "runs the store holds started that systemd reads gone",
             gone=left, unreadable=[r["unit"] for r in g["unreadable"]], healed=sorted(before - set(left)))


def game_health(now):
    """The standing game health check (HEALTH_CHECK_MONITOR_MEMORY_TPS_OVER_TIME, owner C24): record every finished
    full-list session not yet in game_health_check.py's history, then read the newest row's breaches. A breach rings
    OPS_GAME_HEALTH_DEBUG (rules targets): a debug item, as C24 asks ("When it goes worse ... debug why")."""
    keys = ("tps.health_breaches", "tps.health_age_h", "tps.health_sessions")
    try:
        r = subprocess.run([sys.executable, str(HERE / "game_health_check.py"), "record", "--json"],
                           capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise RuntimeError("exit %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()))
        json.loads(r.stdout)
        r = subprocess.run([sys.executable, str(HERE / "game_health_check.py"), "latest", "--json"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise RuntimeError("latest exit %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()))
        row = json.loads(r.stdout)
    except Exception as e:  # noqa: BLE001  a broken health check costs these readings, not the tps family's
        return {k: U("game_health_check.py failed: %s" % str(e)) for k in keys}
    if not isinstance(row, dict) or not isinstance(row.get("breaches"), list):
        return {k: U("no full-list game session recorded yet") for k in keys}
    end = epoch(row.get("end"))
    # breaches already debugged for this session (game_health_check.py debugged, a committed record) are carried, not
    # counted: else a finished session re-rings until the next full-list session (OPS_GAME_HEALTH_DEBUG_PXQI, 19 times)
    opn = row.get("open_breaches") if isinstance(row.get("open_breaches"), list) else row["breaches"]
    opn = [b for b in opn if isinstance(b, dict)]
    br = [b.get("key") for b in opn]
    out = {"tps.health_breaches": M(len(br), "limits crossed by the newest full-list session", session=row.get("session"),
                                    keys=br, said="; ".join("%s=%s (limit %s %s)" % (b.get("key"), b.get("value"),
                                                                                     b.get("op"), b.get("limit"))
                                                            for b in opn) or None,
                                    debugged=row.get("debugged") or None,
                                    # what the session was doing when each limit fell (game_health_check.py attribute)
                                    attribution={k: "; ".join(v) for k, v in (row.get("attribution") or {}).items()
                                                 if isinstance(v, list) and k in br} or None),
           "tps.health_age_h": M(round((now - end) / 3600.0, 1), "h since the newest full-list session ended")
           if end is not None else U("newest row has no readable end time")}
    try:
        with open(os.path.join(os.environ.get("RM_GAME_HEALTH_DIR", "/mnt/d/ClaudeWork/rimmandrake/game_health"),
                               "history.jsonl")) as fh:
            out["tps.health_sessions"] = M(sum(1 for ln in fh if ln.strip().endswith("}")), "full-list sessions recorded")
    except OSError as e:
        out["tps.health_sessions"] = U("history unreadable: %s" % e)
    return out


def _driven_games_fps():
    """Lowest median fps across currently driven graphical games of this machine
    (RIMMANDRAKE_MAKE_A_GAME_S_SPEED_INDEPENDENT_OF_THE_WINDOWS). Headless games draw nothing and are skipped."""
    rf = str(HERE.parent / "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import game_names
    graphical = {n for n, *_ in game_names.GAMES}
    by_letter = {l: n for n, _k, m, l in game_names.GAMES if m == game_names.machine()}
    try:
        r = subprocess.run([sys.executable, str(HERE.parent / "rimflow" / "game_lock.py"), "query", "all", "--json"],
                           capture_output=True, text=True, timeout=INGAME_LOCK_QUERY_S)
        if r.returncode not in (0, 2, 75):
            return {"tps.driven_fps_min": U("game_lock.py query all exit %d: %s" % (r.returncode, (r.stderr or "").strip()))}
        got = json.loads(r.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        return {"tps.driven_fps_min": U("game_lock.py query all failed: %s" % e)}
    games = got.get("games") if isinstance(got, dict) else None
    if not isinstance(games, list):
        return {"tps.driven_fps_min": U("game_lock.py query all returned no games list")}
    driven = []
    for g in games:
        if not isinstance(g, dict) or g.get("state") not in ("HELD", "HIS_HOLD"):
            continue
        name = g.get("name") or by_letter.get(g.get("game"))
        if name in graphical:
            driven.append((name, g.get("purpose") or ""))
    if not driven:
        return {"tps.driven_fps_min": U("no graphical game is currently driven")}
    by_game, misses = {}, []
    for name, purpose in driven:
        try:
            r = subprocess.run([sys.executable, str(HERE / "tps_record.py"), "--game", name, "--recent", "--json"],
                               capture_output=True, text=True, timeout=INGAME_LOCK_QUERY_S)
            if r.returncode != 0:
                misses.append("%s: exit %d" % (name, r.returncode))
                continue
            s = (json.loads(r.stdout) or {}).get("summary") or {}
        except (OSError, subprocess.SubprocessError, ValueError) as e:
            misses.append("%s: %s" % (name, e))
            continue
        fps = s.get("fpsMedian") if isinstance(s, dict) else None
        if isinstance(s, dict) and s.get("coverage") == "FRESH" and is_num(fps):
            by_game[name] = {"fps": round(float(fps), 1), "ratio": s.get("ratioMedian"), "purpose": purpose}
        else:
            misses.append("%s: coverage %s" % (name, s.get("coverage") if isinstance(s, dict) else "unknown"))
    if not by_game:
        return {"tps.driven_fps_min": U("driven graphical game(s) have no fresh fps reading (%s)" % "; ".join(misses))}
    worst_game, info = min(by_game.items(), key=lambda kv: kv[1]["fps"])
    ratio_s = ("%.2f" % info["ratio"]) if is_num(info.get("ratio")) else "unmeasured"
    said = "%s reading %.1f fps while driven (ratio %s)" % (worst_game, info["fps"], ratio_s)
    return {"tps.driven_fps_min": M(info["fps"], "lowest median fps among driven graphical games",
                                    game=worst_game, fps_by_game={k: v["fps"] for k, v in by_game.items()}, said=said)}


def c_tps(now, rules, ctx):
    health = game_health(now)
    out = dict(health)      # a recorder that fails must not take the game-health readings, measured apart, down with it
    out.update(_driven_games_fps())
    try:
        r = subprocess.run([sys.executable, str(HERE / "tps_record.py"), "--recent", "--json"], capture_output=True,
                           text=True, timeout=90)
        if r.returncode != 0:
            raise RuntimeError("tps_record.py exit %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()))
        s = (json.loads(r.stdout) or {}).get("summary") or {}
        if not isinstance(s, dict):
            raise ValueError("tps_record gave a summary that is not an object")
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError, AttributeError) as e:
        why = "tps_record failed: %s: %s" % (type(e).__name__, str(e))
        out.update({k: U(why) for k in ("tps.ratio_median", "tps.stalls", "tps.stall_max_s")})
        return out
    if s.get("coverage") != "FRESH":
        why = "no fresh TPS session (coverage %s): the game is not running or the recorder is off" % s.get("coverage")
        out.update({k: U(why) for k in ("tps.ratio_median", "tps.stalls", "tps.stall_max_s")})
        return out
    rm = s.get("ratioMedian")
    if rm is None:
        out["tps.ratio_median"] = U("fresh session but no run window (paused or stalled the whole time)")
    elif is_num(rm):
        out["tps.ratio_median"] = M(rm, "tick ratio to target, median", speed=s.get("speed"), run=s.get("run"))
    else:
        out["tps.ratio_median"] = U("tps_record gave a ratio that is not a number: %r" % (rm,))
    out["tps.stalls"] = M(s.get("stalls"), "stalls in the window", samples=s.get("samples")) \
        if is_num(s.get("stalls")) else U("tps_record gave no stall count")
    out["tps.stall_max_s"] = M(s.get("stallMaxS"), "longest stall s") if is_num(s.get("stallMaxS")) else \
        M(0.0, "longest stall s", why="no stall in the window") if s.get("stalls") == 0 else U("tps_record gave no stall length")
    return out


def streams_series() -> Path:
    return Path(os.environ.get("RM_STREAMS_DIR", "/mnt/d/ClaudeWork/rimmandrake/streams")) / "series.jsonl"


def soft_point(p):
    """A streams measure that is not MEASURED, held to the three marks: an unknown mark is UNMEASURED with no value."""
    m = p.get("m") if p.get("m") in ("ESTIMATE", "UNMEASURED") else "UNMEASURED"
    out = {"v": p.get("v") if m == "ESTIMATE" else None, "m": m,
           "why": ("streams mark %r: " % p.get("m") if m != p.get("m") else "") + str(p.get("why") or "")}
    if isinstance(p.get("judged_by"), str):     # a quiet instrument's judge: the silent rule defers to it
        out["judged_by"] = p["judged_by"]
    return out


def c_production(now, rules, ctx):
    rec = json.loads(last_line(streams_series()) or "null")
    rt = epoch(rec.get("t")) if isinstance(rec, dict) else None
    if rt is None:
        return {"production._collector": U("streams series has no record with a readable time (%s)" % streams_series())}
    age = (now - rt) / 60.0
    if age < -5:
        return {"production._collector": U("the streams record is dated %.0f min in the future" % -age)}
    out = {"production.record_age_min": M(round(age, 1), "min since rm-streams-collect' last record")}
    stale = age > 60
    for k, p in sorted((rec.get("measures") or {}).items()):
        if not isinstance(p, dict):
            out["production." + k] = U("malformed measure in the streams record (%s)" % type(p).__name__)
            continue
        if stale:
            out["production." + k] = U("the streams record is %.0f min old (rm-streams-collect stopped?)" % age)
        elif p.get("m") == "MEASURED" and not (is_num(p.get("v")) and finite(p["v"])):
            out["production." + k] = U("the streams record marks this MEASURED with no number: %r" % (p.get("v"),))
        elif p.get("m") == "MEASURED":
            unit = ((p.get("x") or {}).get("unit")) if isinstance(p.get("x"), dict) else None
            unit = unit if isinstance(unit, str) else None
            out["production." + k] = M(p.get("v"), unit, asof=p.get("asof"))
        else:
            out["production." + k] = soft_point(p)
    ctx["production_src_t"] = rec["t"]
    return out


# ================================================= the token word list (what the blind digest withholds a line for)
def tt_regex(rules):
    """The rules' token_talk.terms as one case-insensitive whole-word regex (each term is a regex fragment)."""
    terms = (rules.get("token_talk") or {}).get("terms") or []
    if not terms:
        raise RuntimeError("rules token_talk.terms is empty: no word list, no line can be checked")
    return re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(terms) + r")(?![A-Za-z0-9_])", re.I)


def c_companion(now, rules, ctx):
    """companion.grant_test (1/0): the companion's grant file names a test profile (COMPANION_GRANT_WIRE_LAPSES_AT_
    BEDTIME), read by rimflow/companion_grant.py. An absent, torn or non-test file is MEASURED 0, since the companion
    reads it as campaign and `rimflow next` withholds bridge/game-up work; only an unseeable folder is UNMEASURED.
    expiresUtc is not read (RIMMANDRAKE_REMOVE_GRANT_EXPIRY_CHECKS_ONCE_FOUR_COMPANIONS_REDEPLOYED).
    companion.grant_visible (1/0) is MEASURED always: a folder that cannot be seen, or a reader that fails, is 0 and
    alarms on its own target, so a blind grant fails closed instead of holding the test alarm silent forever (blind
    review 2026-10-29 #1)."""
    try:
        rf = str(HERE.parent / "rimflow")
        if rf not in sys.path:
            sys.path.insert(0, rf)
        import companion_grant as cg
        g = cg.read()
    except Exception as e:  # noqa: BLE001 - a reader that cannot run is a grant nobody can see
        why = "grant reader raised %s: %s" % (type(e).__name__, e)
        return {"companion.grant_test": U(why), "companion.grant_visible": M(0, why=why)}
    if g["state"] == "UNMEASURED":
        return {"companion.grant_test": U(g["why"]),
                "companion.grant_visible": M(0, why=g["why"], file=g["file"])}
    return {"companion.grant_test": M(1 if g["state"] == "OK" else 0, state=g["state"], profile=g["profile"],
                                      file=g["file"], why=g["why"]),
            "companion.grant_visible": M(1, file=g["file"])}


def tail_json_lines(p, chunk=1 << 21):
    """-> the parsed objects at the end of a JSONL file, oldest first. A torn line is skipped; a missing file raises.
    A read refused with ENOMEM is tried again (deploy_index._read_retry): one such 9p read of the Dispatcher's
    journal.jsonl opened SEATS_BLIND on 2026-12-01T22:10Z (OPS_SEATS_READING_RESTORE_IMJA_SQKP)."""
    from deploy_index import _read_retry
    with retry_read(open, p, "rb", buffering=0) as f:  # unbuffered: a refused read moves nothing
        size = retry_read(f.seek, 0, 2)
        retry_read(f.seek, max(0, size - chunk))
        parts = []
        while True:
            part = _read_retry(f)
            if not part:
                break
            parts.append(part)
        lines = b"".join(parts).split(b"\n")
    out = []
    for ln in lines[1:] if size > chunk else lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def st_suppressed(points, fam):
    """A pass that did not measure <fam>.blind (the collector raised, or was taken out of the pass) must not read as
    quiet: the point is written here so its target alarms, on this pass, whatever stopped the collection."""
    why = str((points.get(fam + "._collector") or {}).get("why") or "the %s collector did not run this pass" % fam)
    return M(1, "sources not seen", cause=why)


# ---------------------------------------------------------------- seats: idle with work ready, from the Dispatcher (OP2)
ST_KEYS = ("seats.idle_with_work_min", "seats.paused", "seats.distressed", "seats.cause")
ST_RANGES = ("seats.paused", "seats.tick_age_s", "seats.idle_with_work_min", "seats.blind")


def st_dir(cfg) -> Path:
    return Path(os.environ.get("RM_DISPATCHER_STATE") or cfg.get("state_dir") or "/mnt/d/ClaudeWork/rimmandrake/dispatcher")


def st_paused(rows, now, limit):
    """The Dispatcher journals a skip each tick while its PAUSE file is up: a stop somebody chose."""
    for r in reversed(rows):
        t = epoch(r.get("at"))
        if t is None or t > now:
            continue
        if now - t > limit * 60:
            return False
        if r.get("do") == "skip" and str(r.get("why") or "").startswith("PAUSE file present"):
            return True
    return False


def st_idle_since(rows, seat, ss, now):
    """-> (epoch the seat's idle run began, rings in it), or None when the journal does not hold the rings state.json
    says are open, or False when the seat has no ring out and its current idle began after every ring in the run (it
    worked since; no ring yet in this idle). `ss` is that seat's state.json entry, already known to be open.
    Each ring row carries the seat's idle_since, which the Dispatcher restarts at a ring and drops the tick it sees the
    seat busy. So a ring whose idle_since is no later than the ring before it continues that idle; a later one means
    the seat worked in between (2026-10-31: no ring from 05:43 joins the 14:18 one, whose idle began 14:14:17). A
    verified hand-off ends the run. Reading from the end of the record, never from nh_streak, which a busy spell keeps."""
    rings, ids = [], set()
    for r in reversed(rows):
        t = epoch(r.get("at"))
        if r.get("seat") != seat or t is None or t > now:
            continue
        if r.get("do") == "verified":
            break
        if r.get("do") == "ring":
            since = r.get("idle_since")
            since = since if is_num(since) and finite(since) and since <= t else t
            if rings and rings[-1][1] > t + 1:
                break
            rings.append((t, since))
            ids.add(r.get("ring_id"))
    want = (ss.get("ring") or {}).get("ring_id") if isinstance(ss.get("ring"), dict) else None
    if not rings or (want and want not in ids):     # the open ring must be in THIS run, read at `now`, not any row
        return None
    cur = ss.get("idle_since")
    if not ss.get("ring") and is_num(cur) and finite(cur) and cur > rings[0][0] + 1:
        return False    # idle again after a busy spell (nh_streak outlives it), no ring yet: not idle WITH work
    return rings[-1][1], len(rings)


def c_seats(now, rules, ctx):
    """seats.idle_with_work_min (OP2): the longest any seat has sat idle since its first unanswered ring's idle began.
    A ring goes out only when the seat's queue has work, so an open ring run is idle WITH work; a seat at work, or with
    an empty queue, holds none. Limits in rules["seats"]. A state.json whose last_ok_tick stands still, dated ahead, or
    a journal that lacks a ring state.json calls open, reads UNMEASURED and counts in seats.blind, whose target alarms:
    nothing here reads sane on a source it did not see move. Freshness is the stamp inside the file, never its mtime."""
    cfg = rules.get("seats")
    if not isinstance(cfg, dict):
        return {**{k: U("ops_watch_rules.json has no seats block") for k in ST_KEYS},
                "seats.tick_age_s": U("ops_watch_rules.json has no seats block", "s"),
                "seats.blind": M(1, "sources not seen", cause="ops_watch_rules.json has no seats block")}
    no_range = need_ranges(rules, ST_RANGES)
    if no_range:
        return {**{k: U(no_range) for k in ST_KEYS}, "seats.tick_age_s": U(no_range, "s"),
                "seats.blind": M(1, "sources not seen", cause=no_range)}
    ms = ranges_of(rules)
    root = st_dir(cfg)
    limit = ms["seats.tick_age_s"]["max_age_min"]
    st = read_json(root / "state.json")
    t = epoch(st.get("last_ok_tick")) if isinstance(st, dict) else None
    why = None
    if t is None or not isinstance(st.get("seats"), dict):
        why = "state.json missing or torn in %s" % root
    elif t > now + 300:
        why = "state.json is dated %d s ahead of the clock" % (t - now)
    elif now - t > limit * 60:
        why = "state.json frozen: last good tick %s, %.0f min ago, limit %g" % (iso(t), (now - t) / 60.0, limit)
    rows = []
    if why is None:
        try:
            rows = tail_json_lines(root / "journal.jsonl")
        except OSError as e:
            why = "journal.jsonl unreadable: %s" % e
    sch_err = ""
    if cfg.get("schedule"):
        sch = read_json(settings_path(Path(cfg["schedule"])))
    else:
        import dispatcher as D
        try:
            sch = D.load_schedule()
        except Exception as e:  # noqa: BLE001 - unreadable schedule/store is blind below; the error is its cause
            sch, sch_err = None, ": %s: %s" % (type(e).__name__, e)
    if why is None and not (isinstance(sch, dict) and isinstance(sch.get("seats"), dict)):
        why = "dispatcher_schedule.json missing or torn" + sch_err
    worst, per, cause = 0, {}, "none"
    if why is None:
        for seat, ss in sorted(st["seats"].items()):
            sc = sch["seats"].get(seat) if isinstance(sch["seats"].get(seat), dict) else {}
            if not isinstance(ss, dict) or not sc.get("enabled", True) or not sc.get("wake", True):
                continue
            if not (ss.get("ring") or (ss.get("nh_streak") and ss.get("idle_since"))):
                continue            # no ring out, and no idle seat left with an unanswered one
            found = st_idle_since(rows, seat, ss, now)
            if found is False:
                continue
            if found is None:
                rung = (ss.get("ring") or {}).get("rung_at") if isinstance(ss.get("ring"), dict) else None
                if is_num(rung) and finite(rung) and abs(now - rung) < cfg["journal_grace_s"]:
                    continue        # the tick journals after state.json holds the ring; `now` is this run's start, so
                                    # a ring rung during the run is dated after it (21:22 alarm: now 21:22:00, ring 21:22:25)
                why = "journal.jsonl lacks the rings state.json holds open for %s" % seat
                break
            per[seat] = round((now - found[0]) / 60.0, 1)
            if per[seat] >= worst:
                worst = per[seat]
                cause = "%s idle %.0f min with work: %d ring(s) unanswered, since %s" % (seat, worst, found[1], iso(found[0]))
    pts = {}
    if t is not None and t <= now + 300:
        pts["seats.tick_age_s"] = M(round(max(now - t, 0)), "s", max_age_min=limit)
    else:
        pts["seats.tick_age_s"] = U(why, "s")
    if why is not None:
        for k in ST_KEYS:
            pts[k] = U(why, "min" if k.endswith("_min") else None)
        pts["seats.blind"] = M(1, "sources not seen", cause=why)
        return pts
    pts["seats.paused"] = M(int(bool(st_paused(rows, now, limit))), "1 while a PAUSE file stands")
    pts["seats.idle_with_work_min"] = M(worst, "min", per_seat=per)
    state = read_class(ms, "seats.idle_with_work_min", pts)
    cause = cause if state in ALARMED else "none"
    pts["seats.idle_with_work_min"]["x"]["state"] = state
    pts["seats.distressed"] = M(int(state in ALARMED), "1 when a seat is idle with work", state=state, cause=cause)
    pts["seats.cause"] = M(cause)
    pts["seats.blind"] = M(0, "sources not seen", cause="none")
    return pts


def _mtimes(d, pattern, skip_worker_msg=False, skip=()):
    """mtimes of the files still there: one moved between the listing and the stat (a claim or a finish) is skipped,
    and so is each name in `skip`. A directory that is absent holds nothing; one that cannot be listed raises, so the
    queue reads UNMEASURED, never a calm 0 (Path.glob swallows a PermissionError into an empty listing)."""
    try:
        names = os.listdir(d)
    except FileNotFoundError:
        return []
    ts = []
    for name in names:
        if (not fnmatch.fnmatchcase(name, pattern) or name in skip
                or (skip_worker_msg and name.endswith(".worker_last_message.json"))):
            continue
        try:
            ts.append(os.stat(os.path.join(d, name)).st_mtime)
        except FileNotFoundError:
            pass
    return ts


def newest_mtime(d, pattern="*.json"):
    ts = _mtimes(d, pattern, skip_worker_msg=True)
    return max(ts) if ts else None


# Old names each pass stats again, in turn (design/specs/2026-11-22-sense-families-cheap/boundary.md). It guards a
# progress file rewritten in place under an old name, which no listing shows; a miss can only read a moving queue as
# stalled (loud). At 4000 the queues family re-statted ~6900 names a pass on drvfs: 8.4 s of the 15 s sense limit.
PROGRESS_RESTAT = 250


def newest_progress_mtime(d, cache, now, pattern="*.json", checkpoint=None):
    """newest_mtime for a progress dir (done/, failed/), which gains files by a finish moving one in and grows to
    tens of thousands on drvfs (artpipe/done 19k: 16 s of stat a run, over the metronome's 15 s sense limit). `cache`
    (a dict, kept by the caller between runs) holds per dir the names already stat'd, their newest mtime and a rolling
    cursor: a pass stats every name new since, plus the next PROGRESS_RESTAT names it has seen, so a file rewritten in
    place under an old name is seen within len/PROGRESS_RESTAT passes. A vanished newest name costs one whole re-stat.
    An absent dir holds nothing; one that cannot be listed raises (as _mtimes). `now` is unused: kept for callers."""
    key = str(d)
    try:
        names = os.listdir(d)
    except FileNotFoundError:
        cache.pop(key, None)
        return None
    names = sorted(n for n in names if fnmatch.fnmatchcase(n, pattern) and not n.endswith(".worker_last_message.json"))
    c = cache.get(key)
    ok = (isinstance(c, dict) and isinstance(c.get("names"), list) and all(isinstance(n, str) for n in c["names"])
          and isinstance(c.get("cur"), int) and (c.get("newest") is None or isinstance(c.get("newest"), (int, float)))
          and (c.get("top") is None or isinstance(c.get("top"), str)))
    if not ok or (c["top"] is not None and c["top"] not in set(names)):
        c = {"names": [], "newest": None, "top": None, "cur": 0}
    seen = set(c["names"])
    old = [n for n in names if n in seen]
    cur = c["cur"] % len(old) if old else 0
    again = set(old[cur:cur + PROGRESS_RESTAT] + old[:max(0, cur + PROGRESS_RESTAT - len(old))])
    newest, top = c["newest"], c["top"]
    done = 0
    for name in names:
        if name in seen and name not in again:
            continue
        try:
            t = os.stat(os.path.join(d, name)).st_mtime
        except FileNotFoundError:
            continue
        seen.add(name)
        if newest is None or t > newest:
            newest, top = t, name
        done += 1
        if checkpoint and done % 2000 == 0:      # a cold pass killed at its limit still leaves its progress
            cache[key] = {"names": sorted(seen), "newest": newest, "top": top, "cur": c["cur"]}
            checkpoint()
    keep = set(names)
    cache[key] = {"names": names, "newest": newest if top in keep else None,
                  "top": top if top in keep else None, "cur": (cur + PROGRESS_RESTAT) if old else 0}
    return cache[key]["newest"]


def _load_json_dict(p):
    try:
        with open(p, encoding="utf-8") as fh:
            v = json.load(fh)
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_json(p, v):
    tmp = str(p) + ".tmp"     # one fixed name: a writer killed mid-dump leaves one file, overwritten next time
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(v, fh, separators=(",", ":"))
        os.replace(tmp, p)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def _q_dirs(q, now, pcache, cpath):
    """The directory form (artpipe, testq): pending/*.json waits, active/*.json is claimed (its mtime the heartbeat),
    each progress dir gains a file on a finish."""
    pend, act = Path(q["pending"]), Path(q["active"])
    if not pend.is_dir() or not act.is_dir():
        raise OSError('queue dir missing: %s' % (pend if not pend.is_dir() else act))
    plist = _mtimes(pend, "*.json")  # a job claimed between the glob and the stat is movement, not blindness
    alist = _mtimes(act, "*.json", skip_worker_msg=True)
    marks = [newest_mtime(act)] + [newest_progress_mtime(Path(x), pcache, now, checkpoint=lambda: _save_json(cpath, pcache))
                                   for x in q.get("progress", [])]
    return plist, alist, marks


QUEUE_READERS = {"dirs": _q_dirs}


ART_BEAT_MAX_S = 600.0      # a heartbeat older than this is a daemon that stopped, and its last answer excuses nothing


def codex_art_hold(q, now):
    """-> why no codex picture job may start now, or "". The daemon's two questions, either one holds: the plan's line
    (artpiped.LeaveLine), from the last timed pass's meter reading, and the daemon's own meter gate (artpiped.Detector:
    weekly refuse or stop, five-hour sleep), as its heartbeat beside the queue says it. An answer that could not look
    holds nothing, as at the daemon; a throttle (hard_stop) is a fault and holds nothing."""
    import codex_advice
    a = codex_advice.advice(slow=False, kind="art", door="image")
    if a["state"] in ("LINE", "STOP"):
        return a["why"]
    try:
        beat = json.loads((Path(q["pending"]).parent / "status" / "heartbeat.json").read_text(encoding="utf-8"))
        c = beat["codex"]
        fresh = now - float(beat["updated_at"]) <= ART_BEAT_MAX_S
        gated = c.get("refuse_new") or c.get("stop_all") or (c.get("sleep_until") or 0) > now
        if fresh and c.get("admission_blocked") and gated and not c.get("hard_stop"):
            return "the art daemon's meter gate: %s" % (c.get("reason") or "five-hour window")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return ""


QUEUE_HOLDS = {"codex_art": codex_art_hold}


def vanilla_held(pend):
    """-> (the wait-start times of the pending jobs that may be drawn, why the others may not or ""): a picture that repaints the base game's
    art waits for the user's word while art:vanilla is held (artpipe/vanilla_hold.py)."""
    if str(HERE / "artpipe") not in sys.path:
        sys.path.append(str(HERE / "artpipe"))
    import vanilla_hold
    jobs = list(Path(pend).glob("*.json"))
    free = vanilla_hold.drawable(jobs)
    out = []
    for p in free:
        with contextlib.suppress(FileNotFoundError):
            out.append(p.stat().st_mtime)
    return out, (vanilla_hold.why() or "") if len(free) < len(jobs) else ""


def _not_codex(pend):
    """Wait-start times of the pending jobs that a Codex hold does not cover (a job file names its channel; no channel
    or an unreadable file is codex, as artpiped._channel_of reads it)."""
    out = []
    for p in Path(pend).glob("*.json"):
        try:
            ch = json.loads(p.read_text(encoding="utf-8")).get("channel") or "codex"
            if ch != "codex":
                out.append(p.stat().st_mtime)
        except (OSError, ValueError, AttributeError):
            continue
    return out


def c_queues(now, rules, ctx):
    """queues.<name>.stalled_min (QUEUE_ORPHAN_WEDGE_1): the class 'a claimed or leased job is orphaned and the queue
    sits calmly idle'. For each work queue in rules["queues"], its reader (QUEUE_READERS; `reader`, default "dirs")
    gives the pending jobs' wait-start times, the claimed (active) files, and the movement marks (a newer
    claim, finish, heartbeat or watcher tick). stalled_min = minutes since max(newest mark, oldest pending start); 0
    when nothing is pending. An active job counts as in flight only through its mtime, so an orphan nobody
    heartbeats stops counting after its lease. A queue paused on purpose (paused_file present) or not switched on
    (armed_file absent) reads 0. `hold` names a QUEUE_HOLDS question: while the plan or the daemon's meter gate holds its Codex jobs,
    only its other jobs can stall, and the held span is no stall afterwards (queue_hold_seen.json keeps its last pass).
    A picture that art:vanilla holds is no stall either (vanilla_held).
    A queue its reader cannot see reads UNMEASURED and counts in queues.blind, never 0.
    A new claim/lease queue is wired by a rules entry (and, if its shape is new, one reader), never a new family."""
    out = {}
    qs = rules.get("queues")
    if not isinstance(qs, list) or not qs:
        return {"queues.blind": U("ops_watch_rules.json has no queues list")}
    blind = []
    cpath = ops_dir() / "queue_progress_cache.json"
    pcache = _load_json_dict(cpath)
    hpath = ops_dir() / "queue_hold_seen.json"
    hseen = _load_json_dict(hpath)
    for q in qs:
        n = q.get("name", "?")
        k = "queues.%s." % n
        try:
            reader = QUEUE_READERS[q.get("reader", "dirs")]
            off = bool((q.get("paused_file") and Path(q["paused_file"]).exists())
                       or (q.get("armed_file") and not Path(q["armed_file"]).exists()))
            try:
                plist, alist, marks = reader(q, now, pcache, cpath)
            except Exception:  # noqa: BLE001 - a queue switched off is not watched, so it cannot be blind
                if not off:
                    raise
                out[k + "stalled_min"] = M(0.0, "min pending > 0 with no claim, finish or heartbeat", why="switched off")
                continue
            marks = [m for m in marks if m is not None]
            with contextlib.suppress(OSError):      # the end of a pause: the time before it was not a stall
                if q.get("resumed_file"):
                    marks.append(Path(q["resumed_file"]).stat().st_mtime)
            held = ""
            if q.get("hold") and plist and not off:
                with contextlib.suppress(Exception):     # a hold that cannot be read excuses nothing
                    held = QUEUE_HOLDS[q["hold"]](q, now)
            waits, kept, kn = plist, "", n + " vanilla"
            if q.get("hold") == "codex_art" and plist and not off:
                waits, kept = vanilla_held(q["pending"])
            if kept:
                hseen[kn] = now
                _save_json(hpath, hseen)
            elif isinstance(hseen.get(kn), (int, float)):
                marks.append(hseen[kn])
            if held:
                waits = _not_codex(q["pending"])
                hseen[n] = now
                _save_json(hpath, hseen)
            elif isinstance(hseen.get(n), (int, float)):
                marks.append(hseen[n])
            if off or not waits:
                stalled = 0.0
            else:
                ref = max(marks + [min(waits)])
                stalled = max(0.0, (now - ref) / 60.0)
            out[k + "pending"] = M(len(plist), "jobs waiting")
            out[k + "active"] = M(len(alist), "files in active")
            out[k + "stalled_min"] = M(round(stalled, 1), "min pending > 0 with no claim, finish or heartbeat",
                                       **({"held": held or kept} if held or kept else {}))
        except Exception as e:  # noqa: BLE001 - a reader that cannot see is blind, never a calm 0
            blind.append(n)
            out[k + "stalled_min"] = U("%s: %s" % (type(e).__name__, str(e)), "min")
    wanted = {str(Path(x)) for q in qs if isinstance(q, dict) for x in (q.get("progress") or [])}
    for k_ in [k_ for k_ in pcache if k_ not in wanted]:      # a dir dropped from the rules leaves the cache
        pcache.pop(k_)
    _save_json(cpath, pcache)
    out["queues.blind"] = M(len(blind), "queues not seen", names=",".join(blind))
    out.update(artpipe_signin_reading())
    return out


def artpipe_signin_reading(home=None, log_dir=None):
    """queues.artpipe.signins_bad: 1 when the one Codex sign-in is gone, torn or dead on the last call that could tell,
    else 0 (artpipe/signin_health.py: the folder and the door's call log, no network, no token in the point). A log or
    folder that cannot be read is UNMEASURED, never 0. Page:
    design/specs/2026-11-24-art-daemon-over-the-one-door/boundary.md."""
    k = "queues.artpipe.signins_bad"
    try:
        ap = str(HERE / "artpipe")
        if ap not in sys.path:
            sys.path.insert(0, ap)
        import signin_health as SH
        if home is None:
            home, log_dir = SH.defaults()
        v, facts = SH.check(Path(home), Path(log_dir))
    except Exception as e:  # noqa: BLE001 - an unreadable log or a failed import is blind, never a calm 0
        return {k: U("the Codex sign-in was not read: %s: %s" % (type(e).__name__, str(e)), "sign-ins")}
    bad = {str(home): v} if v in SH.BAD else {}
    return {k: M(len(bad), "the one Codex sign-in, gone, torn or dead", homes=1, bad=bad, **facts)}


def c_wrapup(now, rules, ctx):
    """AGENT_WRAPUP_ENFORCE_ASKING_NEVER_WORKED: what agents left at their end that is STILL there (rimflow/wrapup.py
    re-measures every filed row), and how many wrap-ups ran in 24 h: a wrap-up that never runs reads 0 there, so a 0
    standing is believed only beside a live record count. No state dir: UNMEASURED, never 0."""
    rf = str(HERE.parent / "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    out = {}
    try:
        import wrapup
        d = wrapup.state_dir()
        if not os.path.isdir(d):
            raise OSError("no wrap-up state dir %s" % d)
        rows = [(os.path.basename(f), r) for f, _, rs in wrapup.standing() for r in rs]
        out["wrapup.debris_standing"] = M(len(rows), "filed wrap-up rows still standing",
                                          first=["%s %s %s" % (f[:-5], r.get("kind"), r.get("what")) for f, r in rows[:6]])
        n, cut = 0, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - DAY))
        try:
            with open(os.path.join(d, "runs.jsonl"), encoding="utf-8") as f:
                for line in f:
                    try:
                        n += str(json.loads(line).get("at") or "") >= cut
                    except (ValueError, AttributeError):
                        continue
        except FileNotFoundError:
            pass
        out["wrapup.records_24h"] = M(n, "wrap-ups recorded in 24 h")
    except Exception as e:  # noqa: BLE001
        out["wrapup.debris_standing"] = U("%s: %s" % (type(e).__name__, str(e)))
        out["wrapup.records_24h"] = U("%s: %s" % (type(e).__name__, str(e)))
    return out


# budget: danger=a hung lock or unit query holds the sense pass; evidence=game_lock.py query all --json, a python start,
# budget: took 0.134 s at load 4 on SteveDesktop (2026-12-14) and passed 0.25 s under run_selftests.py's six workers,
# budget: so the visit read UNMEASURED; longest=0.134s, about 20x; beat_deadline still caps it inside a sense beat
INGAME_LOCK_QUERY_S = 3.0


PLACEHOLDER_KEY = "maturation.placeholder_switches"
PLACEHOLDER_WHYS = {"", "test", "testing", "tmp", "temp", "x", "xx", "xxx", "foo", "bar", "debug", "todo", "wip", "asdf"}


def placeholder_switches(now, rows=None, reader=None):
    """PLACEHOLDER_KEY: live control switches whose reason is a placeholder word or empty. Its alarm
    OPS_CONTROL_PLACEHOLDER_SWITCH fires past 0. Danger: a test act leaked into the live store holds a live scope unseen
    (ct_000769, why 'test', held codex_lane:mod_builds_only two days until the Conductor's hand undo ct_000845,
    2026-12-09). A store that cannot be read is UNMEASURED, never 0."""
    if rows is None:
        try:
            if reader is None:
                rf = str(HERE.parent / "rimflow")
                if rf not in sys.path:
                    sys.path.insert(0, rf)
                import control as C
                reader = C.switches
            rows = reader()
        except Exception as e:  # noqa: BLE001  one point's fault never stops the family
            return U("control switches unreadable: %s: %s" % (type(e).__name__, e), "switches")
    bad = [r for r in rows if re.sub(r"[^a-z]", "", str(r.get("why") or "").lower()) in PLACEHOLDER_WHYS]
    if not bad:
        return M(0, "switches")
    return M(len(bad), "switches", acts=",".join(str(r.get("act")) for r in bad[:6]),
             said="; ".join("%s on %s by %s (why %r)" % (r.get("act"), r.get("scope"), r.get("who"), r.get("why"))
                            for r in bad[:4]))


# budget: danger=a dead metronome leaves an old "level" reading standing; ends no work: the alarm reads UNMEASURED
UPKEEP_READING_MAX_AGE_S = 30 * 60


def dispatch_clone_behind(now):
    """The minutes that the dispatch clone, which every timer runs from, has been behind origin/main: upkeep.py's
    reading (the metronome's chores phase). It has its own reading so that no pipeline part can blind it."""
    try:
        import upkeep
        p = os.path.join(upkeep.udir(), "reading.json")
        with open(p, encoding="utf-8") as f:
            rd = json.load(f)
        age = now - float(rd.get("at") or 0)
        if age > UPKEEP_READING_MAX_AGE_S:
            raise ValueError("reading %s is %d min old (the metronome's chores phase does not run)" % (p, age / 60))
        c = rd.get("clone") or {}
        if not c.get("measured"):
            return U("the dispatch clone: %s" % (c.get("why") or "no clone reading in %s" % p))
        return M(c["behind_min"], "min", behind=c.get("behind"), ahead=c.get("ahead"), level=c.get("level_pac"),
                 sync=str(rd.get("clone_sync") or ""))
    except Exception as e:  # noqa: BLE001  one point's fault never stops the family
        return U("%s: %s" % (type(e).__name__, e))


def c_maturation(now, rules, ctx):
    """The clone that every timer runs from, and the switches of the control store. Each reading stands alone: a fault
    of one never blanks the other."""
    return {"maturation.clone_behind_min": dispatch_clone_behind(now), PLACEHOLDER_KEY: placeholder_switches(now)}


def c_pager(now, rules, ctx):
    """pager.*: a page to his phone that could not leave, refused callers, pages sent (ops_watch_pager.py; item
    RIMMANDRAKE_DESIGN_PUSHOVER_ALERTS_CRITICAL_ONLY_TWO_SENDERS). A pager dir that cannot be named is UNMEASURED."""
    import datetime as _dt
    try:
        import pager
        import ops_watch_pager
        return ops_watch_pager.points(pager.pager_dir(), _dt.datetime.fromtimestamp(now, _dt.timezone.utc))
    except Exception as e:  # noqa: BLE001  one family's fault never stops the pass
        why = "%s: %s" % (type(e).__name__, e)
        return {"pager.could_not_send": U(why, "faults whose page has not left"),
                "pager.refused_24h": U(why, "refused send attempts, 24 h"),
                "pager.sent_7d": U(why, "pages accepted by Pushover, 7 d")}


COLLECTORS = {"accounts": c_accounts, "codex": c_codex, "steve": c_steve_all, "flow": c_flow, "testing": c_testing,
              "disk": c_disk, "timers": c_timers, "tps": c_tps, "production": c_production,
              "companion": c_companion,
              "seats": c_seats,
              "queues": c_queues, "wrapup": c_wrapup, "maturation": c_maturation, "pager": c_pager}
ORDER = ("accounts", "codex", "steve", "flow", "testing", "disk", "timers", "tps", "production",
         "companion", "seats", "queues", "wrapup", "maturation", "pager")


# ==================================================================================================== storage
def series_path(fam) -> Path:
    return ops_dir() / "series" / ("%s.jsonl" % fam)


SERIES_FAULTS = {}      # family -> why its series could not be read on its last read_series: could not look, not "no record"


def read_series(fam, since, max_bytes=32 << 20):
    """-> the family's records since `since`. A missing file is the empty set (no record); any other read error also
    returns [] but is kept in SERIES_FAULTS[fam] until the next good read, so a caller can tell "could not look" from
    "none" (2026-11-24: ENOMEM on the 9p read of /mnt/d read 5 fresh families as blind). A read refused with ENOMEM
    is tried again (deploy_index._read_retry): one such read of disk.jsonl opened SCRATCH_OUTSIDE_BLIND on
    2026-11-28T05:52:18Z and read clean a moment later (OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC)."""
    from deploy_index import _read_retry
    p = series_path(fam)
    out = []
    try:
        with open(p, "rb", buffering=0) as f:      # unbuffered: a refused read moves nothing, so it can be read again
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            parts = []
            while True:
                part = _read_retry(f)
                if not part:
                    break
                parts.append(part)
            data = b"".join(parts)
    except FileNotFoundError:
        SERIES_FAULTS.pop(fam, None)
        return out
    except OSError as e:
        SERIES_FAULTS[fam] = "could not read %s: %s: %s" % (p, type(e).__name__, e)
        return out
    SERIES_FAULTS.pop(fam, None)
    lines = data.split(b"\n")
    if size > max_bytes:
        lines = lines[1:]
    for ln in lines:
        if not ln.strip():
            continue
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(r, dict) or epoch(r.get("t")) is None or isinstance(r.get("t"), str) \
                or not isinstance(r.get("points"), dict):
            continue        # a torn or foreign line is skipped, never fatal to the pass
        if r["t"] >= since:
            out.append(r)
    return out


def append(fam, rec):
    p = series_path(fam)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True, default=str) + "\n")


# a file is rewritten when its oldest row is this far past the kept window, so about once a day: telemetry's tailer
# reads a rewritten file again from its start (telemetry/ingest.py), and ops_memory folds the repeated rows
SERIES_TRIM_SLACK_S = DAY


def _row_t(line):
    try:
        t = json.loads(line).get("t")
    except (ValueError, AttributeError):
        return None
    return t if is_num(t) else None


def trim_series(fam, keep_from):
    """Drop from `fam`'s series the rows older than `keep_from` (and any torn row), once its oldest row is
    SERIES_TRIM_SLACK_S older still. Every pass parses the whole file, and nothing reads past series_days.
    -> None, or why the file could not be trimmed; it is then as it was."""
    p = series_path(fam)
    tmp = p.with_name(p.name + ".tmp")      # not *.jsonl: no reader of the series takes it up
    try:
        with open(p, "rb") as f:
            t = _row_t(f.readline())
            if t is not None and t >= keep_from - SERIES_TRIM_SLACK_S:
                return None
            f.seek(0)
            with open(tmp, "wb") as out:
                for ln in f:
                    t = _row_t(ln)
                    if t is not None and t >= keep_from:
                        out.write(ln)
        os.replace(tmp, p)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        return "%s: %s" % (type(e).__name__, e)
    return None


def atomic_json(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str), encoding="utf-8")
    os.replace(tmp, p)


# ===================================================================================================== Andon
def matches(key, pats):
    return any(fnmatch.fnmatchcase(key, p) for p in ([pats] if isinstance(pats, str) else pats))    # a bare string is one key


def num(p):
    v = p.get("v") if isinstance(p, dict) else None
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and finite(v) else None


def history(recs):
    """key -> [(t, value)] of MEASURED numeric points, oldest first."""
    h = {}
    for r in recs:
        for k, p in (r.get("points") or {}).items():
            v = num(p)
            if isinstance(p, dict) and p.get("m") == "MEASURED" and v is not None:
                h.setdefault(k, []).append((r["t"], v))
    return h


OPS = ("<", "<=", ">", ">=")


def _cmp(v, op, x):
    return {"<": v < x, "<=": v <= x, ">": v > x, ">=": v >= x}[op]


def step_problem(step):
    """-> what is wrong with a target's stated worsening step, or None: exactly one of {"factor": >1} or {"add": >0}."""
    if not isinstance(step, dict) or len(step) != 1 or not {"factor", "add"} >= set(step):
        return 'not one of {"factor": n} or {"add": n}'
    k, v = next(iter(step.items()))
    if not is_num(v) or not (1 if k == "factor" else 0) < v < 1e300:
        return "%s must be a number above %d" % (k, 1 if k == "factor" else 0)
    return None


def target_problem(tg):
    """-> what is wrong with one rules["targets"] row, or None. A bad row costs only itself and is said aloud as a
    bad_target flag: an alarm id is `tag:key`, parsed back at the first colon, so a tag may hold no colon."""
    if not isinstance(tg, dict):
        return "not an object: %r" % (tg,)
    if not isinstance(tg.get("key"), str) or not tg["key"]:
        return "no key: %r" % (tg.get("key"),)
    if tg.get("op") not in OPS:
        return "bad op %r on %s" % (tg.get("op"), tg["key"])
    v = tg.get("value")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not -1e300 < v < 1e300:     # NaN fails the range too
        return "bad value %s on %s" % (str(v)[:40], tg["key"])
    if not isinstance(tg.get("tag"), str) or not tg["tag"] or ":" in tg["tag"]:
        return "bad tag %r on %s" % (tg.get("tag"), tg["key"])
    if tg.get("marks") is not None and not (isinstance(tg["marks"], list) and tg["marks"] and all(
            m in ("MEASURED", "ESTIMATE") for m in tg["marks"])):
        return "bad marks %r on %s" % (tg["marks"], tg["key"])
    if tg.get("worse") is not None and step_problem(tg["worse"]):
        return "bad worse %s on %s: %s" % (str(tg["worse"])[:40], tg["key"], step_problem(tg["worse"]))
    if "expedite_field" in tg:      # the Relentless expedite route it fed retired with the tick (2026-11-13)
        return "expedite_field on %s is retired: nothing expedites any more" % tg["key"]
    return None


def good_targets(rules):
    rows = rules.get("targets")
    return [t for t in rows if not target_problem(t)] if isinstance(rows, list) else []


def target_retired(aid, rules):
    """True when aid is TAG:key, some target row carries TAG, and no row with TAG has a key pattern matching key."""
    tag, sep, key = aid.partition(":")
    rows = [t for t in (rules.get("targets") or []) if isinstance(t, dict)] if isinstance(rules, dict) else []
    if not sep or not key or not any(t.get("tag") == tag for t in rows):
        return False
    return not any(t.get("tag") == tag and isinstance(t.get("key"), str) and fnmatch.fnmatchcase(key, t["key"])
                   for t in rows)


def judged_elsewhere(p, points):
    """A week runway of a lent account stays a reading (account_pick and role_launch use it) but raises no alarm, for as
    long as its loan_runway point exists. loan_runway rings nothing either: the drain to the leave line is the plan's
    own work, and the pool running dry is accounts.fleet_unserved_pts and accounts.fleet_stop_h
    (RIMMANDRAKE_REAIM_LOAN_RUNWAY_ALARM_WAKES_OPS_AT_EVERY_RESET)."""
    return p.get("judged_by") in points


def andon(points, hist, last_measured, rules, now):
    """-> [flag]. points: this pass's key -> point; hist: key -> [(t, v)] MEASURED before this pass;
    last_measured: key -> t of its last MEASURED point before this pass."""
    flags = []
    b, rn, sl = (rules.get(x) for x in ("band", "run", "silent"))
    off = {x for x, sec in (("band", b), ("run", rn), ("silent", sl)) if not isinstance(sec, dict)}
    off |= {"run"} if "band" in off else set()      # the run rule reads the band's baseline
    flags += [{"rule": "bad_rule", "key": "rules." + x, "value": None, "window": "now",
               "detail": "rule section %s missing or not an object: that rule is off, the others run" % x} for x in sorted(off)]
    gone = {k: U("no longer reported by its collector") for k in last_measured if k not in points}
    # a removed collector's keys, in the history or still written, are its removal, not a blind instrument
    gone = {k: p for k, p in gone.items() if not removed_key(k)}
    points = {k: p for k, p in points.items() if not removed_key(k)}
    def one(k, p):
        v = num(p)
        meas = p.get("m") == "MEASURED" and v is not None
        hs = hist.get(k, [])
        def band():
            if meas and matches(k, b["keys"]) and not matches(k, b["skip"]):
                base = [x for t, x in hs if now - b["baseline_days"] * DAY <= t <= now - b["exclude_recent_h"] * HOUR]
                if len(base) >= b["min_points"]:
                    mu = statistics.fmean(base)
                    sd = statistics.pstdev(base)
                    sig = max(sd, b["sigma_floor_rel"] * abs(mu), b["sigma_floor_abs"])
                    if abs(v - mu) > b["k_sigma"] * sig:
                        flags.append({"rule": "band", "key": k, "value": v, "window": "%dd baseline, %d pts" % (
                            b["baseline_days"], len(base)), "detail": "%.4g outside %.4g +/- %.1f x %.3g" % (
                            v, mu, b["k_sigma"], sig)})
        def run_rule():
            if meas and matches(k, rn["keys"]):
                seq = [x for t, x in hs if t >= now - b["baseline_days"] * DAY] + [v]
                dd = []
                for x in seq:
                    if not dd or x != dd[-1]:
                        dd.append(x)
                n = rn["n"]
                if len(dd) >= n + 1:
                    tail = dd[-(n + 1):]
                    diffs = [tail[i + 1] - tail[i] for i in range(n)]
                    if all(d > 0 for d in diffs) or all(d < 0 for d in diffs):
                        flags.append({"rule": "run", "key": k, "value": v, "window": "last %d changes" % n,
                                      "detail": "%s %d in a row: %.4g -> %.4g" % (
                                          "rising" if diffs[0] > 0 else "falling", n, tail[0], tail[-1])})
        def silent():
            # silence is "no MEASURED reading", the same test last_measured keeps: a MEASURED state string is not silent
            if (not counts_as_measured(p) and matches(k, sl["keys"]) and not matches(k, sl["skip"])
                    and not judged_elsewhere(p, points)):
                lm = last_measured.get(k)
                lim = next((h for pat, h in sl["per_key"].items() if fnmatch.fnmatchcase(k, pat)), sl["default_h"])
                if lm is not None and now - lm > lim * HOUR:
                    flags.append({"rule": "silent", "key": k, "value": None, "window": "silent %.1f h (limit %g h)" % (
                        (now - lm) / HOUR, lim), "detail": "last MEASURED %s; now %s: %s" % (
                        iso(lm), p.get("m"), (p.get("why") or ""))})
        for name, check in (("band", band), ("run", run_rule), ("silent", silent)):
            try:
                if name not in off:
                    check()
            except Exception as e:  # noqa: BLE001  a bad rule costs that rule on this reading, not the others
                flags.append({"rule": "bad_rule", "key": k, "tag": name, "value": None, "window": "now",
                              "detail": "%s rule failed: %s: %s" % (name, type(e).__name__, str(e))})
    for k, p in sorted({**gone, **points}.items()):
        one(k, p)
    rows = rules.get("targets")
    if not isinstance(rows, list):
        rows = []
        flags.append({"rule": "bad_rule", "key": "rules.targets", "value": None, "window": "now",
                      "detail": "rule section targets missing or not a list: no target alarm can fire"})
    for i, tg in enumerate(rows):
        why = target_problem(tg)
        if why:
            flags.append({"rule": "bad_target", "key": "rules.targets[%d]" % i, "value": None, "window": "now",
                          "detail": "this rule is OFF until ops_watch_rules.json is fixed: " + why})
    for tg in good_targets(rules):
        marks = tg.get("marks") or ["MEASURED"]
        for k, p in sorted(points.items()):
            if not fnmatch.fnmatchcase(k, tg["key"]):
                continue
            v = num(p)
            if v is None or p.get("m") not in marks or judged_elsewhere(p, points) or p.get("na"):
                continue    # na: the reading says its targets do not apply now (c_process); the digest row says why
            if _cmp(v, tg["op"], tg["value"]):
                flags.append({"rule": "target", "key": k, "value": v, "window": "now", "tag": tg["tag"],
                              "alarm": bool(tg.get("alarm")), "mark": p.get("m"),
                              "detail": "%.4g %s %g%s: %s" % (v, tg["op"], tg["value"],
                                                             "" if p.get("m") == "MEASURED" else " (%s)" % p.get("m"),
                                                             tg.get("why", ""))})
    return flags


def flag_id(f):
    return "%s|%s|%s" % (f["rule"], f.get("tag") or "", f["key"])


def target_state(points, rules):
    """alarm id -> True (crossed) / False (clear) / None (UNMEASURED: hold) for every alarm target."""
    st = {}
    for tg in good_targets(rules):
        if not tg.get("alarm"):
            continue
        marks = tg.get("marks") or ["MEASURED"]
        for k, p in points.items():
            if not fnmatch.fnmatchcase(k, tg["key"]):
                continue
            aid = "%s:%s" % (tg["tag"], k)
            v = num(p)
            new = False if (judged_elsewhere(p, points) or p.get("na")) else (
                None if (v is None or p.get("m") not in marks) else bool(_cmp(v, tg["op"], tg["value"])))
            # two targets on one id: a crossing wins, then a hold; the later row never hides an earlier crossing
            old = st.get(aid, False)
            st[aid] = True if True in (old, new) else None if (old is None or new is None) else False
    return st


# ===================================================================================================== alarms
# Filing writes alarms.json first, on purpose: a name saved before the filing is what stops a repeat. On a full state
# disk that write raises, no alarm files, and the pass dies with the unit failed. DISK_LOW fires at 210 GB, well before.
def alarm_conf(rules):
    # a missing setting costs filing only: the filer's raise leaves each alarm PENDING with the error on its entry
    a = rules.get("alarm")
    a = dict(a) if isinstance(a, dict) else {}
    a["clone"] = os.environ.get("RM_OPS_ALARM_CLONE", a.get("clone"))
    a["parent"] = os.environ.get("RM_OPS_ALARM_PARENT", a.get("parent"))
    return a


def mint_name(tag, known, prefix):
    """A name for a new ledger item. A prefix that already is a whole name (it ends on a twist, as alarm_prefix makes
    it) is used as it stands, and is the same on every call (OPS_ALARMS_FIX_FIXED_ITEM_ID): a repeat of an alarm
    reopens one item through `rimflow live` and is counted. A bare prefix gets a random twist, as before."""
    import secrets
    import ops_ledger as pc
    model = pc._model()
    if prefix in known or not model.mint_problems(prefix, known):
        return prefix
    for _ in range(20):
        name = "%s_%s" % (prefix, secrets.token_hex(2).upper())
        if not model.mint_problems(name, known):
            return name
    raise RuntimeError("no mintable alarm name for " + tag)


def alarm_twist(base):
    """A twist that is the same on every call for one alarm base: four letters from the name itself (a name's last
    word needs a letter, so hex digits alone would not do)."""
    import zlib
    n = zlib.crc32(base.encode())
    return "".join(chr(65 + (n // 26 ** i) % 26) for i in range(4))


def alarm_prefix(tg, tag, key, state, aid, pt=None):
    """One fixed name per alarm. A rule's own name serves a rule with one key; a wildcard key, an unnamed rule, or a
    name another alarm already holds gets the tag or the key's tail so two alarms never share an item. A wildcard
    rule with `subject_field` names its item by what the reading says it is about (owner 2026-11-04: random group
    keys like NIGHTLY_COP_FIX_RED_CIXTEN_JSWD told him nothing), the key's tail only on a clash."""
    base = tg.get("name") or "OPS_ALARM_DIAGNOSE_" + re.sub(r"\W+", "_", tag).upper()
    held = {a.get("name") for k, a in state.items() if k != aid and isinstance(a, dict)}
    subject = ((pt or {}).get("x") or {}).get(tg.get("subject_field") or "") if "*" in tg.get("key", "") else None
    if isinstance(subject, str) and re.fullmatch(r"[A-Z][A-Z0-9_]*", subject):
        base = "%s_%s" % (tg.get("subject_prefix") or "OPS_FIX", subject)
        if "%s_%s" % (base, alarm_twist(base)) not in held:
            return "%s_%s" % (base, alarm_twist(base))
    if "*" in tg.get("key", "") or "%s_%s" % (base, alarm_twist(base)) in held:     # held names carry their twist
        long_base = "%s_%s" % (base, re.sub(r"\W+", "_", key.split(".", 1)[-1]).upper())
        name = "%s_%s" % (long_base, alarm_twist(long_base))
        import ops_ledger as pc
        if not pc._model().mint_problems(name, set()):
            return name
        # the key's tail made it too long or too many words for the namecheck, and mint_name would fail on it 20
        # times (OPS_FILER_FIX_ALARM_NAME_FAILS_GRAMMAR): the rule's own base, with a twist the key makes its own
        return "%s_%s" % (base, alarm_twist(base + "|" + key))
    return "%s_%s" % (base, alarm_twist(base))


def alarm_receiver_problem(conf, tag=None):
    """T2: -> why nobody would pick up an alarm filed with this conf's `for`/`needs`, or None. Asks rimflow
    incident.receiver_problem in the filing clone, the tree whose ledger and relentless rules the item lands under
    (this tree's when that clone has none). A tree that cannot answer is a problem too: an alarm filed blind may rot
    unread."""
    try:
        path = Path(conf["clone"]) / "src/RimMandrake/rimflow/incident.py"
        if not path.is_file():
            path = Path(__file__).resolve().parents[1] / "rimflow/incident.py"
        spec = importlib.util.spec_from_file_location("ops_watch_incident", str(path))
        inc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(inc)
        # `tag`: a drainer may take only some alarms (red_dispatch: the build cop's NIGHTLY_RED items). A filing clone
        # whose incident.py predates the drainer table fails CLOSED: its answer trusts the retired Relentless pool
        if "tag" not in inspect.signature(inc.receiver_problem).parameters:
            return ("receiver check failed: %s predates the drainer table (it would trust a drainer that no longer runs); "
                    "sync that clone" % path)
        return inc.receiver_problem(conf.get("for"), conf.get("needs"), tag=tag)
    except Exception as e:     # noqa: BLE001 -- any failure to answer is reported, never swallowed
        return "receiver check failed: %s: %s" % (type(e).__name__, e)


def nobody_of(cache, conf, a):
    """-> alarm_receiver_problem for this alarm's tag (the head of its aid), asked once per tag per pass."""
    tag = (a.get("aid") or "").split(":", 1)[0]
    if tag not in cache:
        cache[tag] = alarm_receiver_problem(conf, tag or None)
    return cache[tag]


RAISE_REASON = "alarm: first in the BENCH queue"


def already_filed(out, name):
    """Did rimflow refuse a spawn only because `name` is already an item? (_mint_or_die's 'NAME already exists')"""
    return isinstance(out, str) and ("%s already exists" % name) in out


def refusal_text(out, cap=300):
    """A refusal kept for alarms.json: its head names the reason (rimflow prints the problem first and its help text
    after), its tail ends a traceback, so a long one keeps both. Keeping only the tail once hid 'already exists' behind
    the naming help (OPS_FILER_FIX_ALARM_NAME_FAILS_GRAMMAR)."""
    out = (out or "").strip()
    if len(out) <= cap:
        return out
    half = (cap - 5) // 2
    return out[:half] + " ... " + out[-half:]


FILING_DEFERRED = "deferred: this beat's filing time is spent; the next pass files it"
FILING_PUBLISH_RESERVE_S = 4.0     # left for the publish and the rest of the pass when a metronome beat bounds it
FILING_FIRST_GUESS_S = 3.0         # one spawn + raise before any is measured


def beat_deadline():
    """The metronome's kill time for this pass (METRONOME_DEADLINE, epoch), or None outside a beat."""
    try:
        t = float(os.environ.get("METRONOME_DEADLINE") or "nan")
    except ValueError:
        return None
    return t if math.isfinite(t) else None


def ledger_publisher(clone):
    """ledger_publish.py of the clone that files (its ledger and shard, not this checkout's)."""
    spec = importlib.util.spec_from_file_location("filer_ledger_publish",
                                                  str(Path(clone) / "src/RimMandrake/Utils/ledger_publish.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def real_filer(todo, conf):
    """todo: [{"name", "title"}] -> {name: None | error}, plus "_publish". Spawns as RUNNER from the dispatch clone
    under QHOME/ingest.lock and publishes its RUNNER shard (ledger_publish.py does both). Nothing is filed for a
    receiver nobody picks up (alarm_receiver_problem), and every alarm it files or reopens is raised (first in the
    BENCH queue)."""
    import fcntl
    ing = ledger_publisher(conf["clone"])
    nobodies = {}       # per alarm tag: only a NEW item needs it, a note or a reopen goes to one already filed
    res = {}
    # inside a metronome beat (OPS_METRONOME_MIGRATE_CLOCKS_FENCED) the pass is killed at the deadline: a filing is
    # started only when it and the publish still fit, the rest stay PENDING (FILING_DEFERRED, no try counted) and the
    # publish always runs. A kill mid-spawn or mid-push is what this avoids; 13 pending filings overran beat 1749.
    deadline = beat_deadline()
    lock_wait = conf["lock_wait_s"] if deadline is None else max(
        0.0, min(conf["lock_wait_s"], deadline - time.time() - FILING_PUBLISH_RESERVE_S - FILING_FIRST_GUESS_S))
    if deadline is not None and time.time() + FILING_FIRST_GUESS_S + FILING_PUBLISH_RESERVE_S > deadline:
        return {a["name"]: FILING_DEFERRED for a in todo}
    with open(qhome() / "ingest.lock", "w") as lk:
        t0 = time.time()
        while True:
            try:
                fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.time() - t0 > lock_wait:
                    if deadline is not None:    # a busy lock inside a beat is time spent, not a failed try
                        return {a["name"]: FILING_DEFERRED for a in todo}
                    return {a["name"]: "ingest.lock busy for %d s" % lock_wait for a in todo}
                time.sleep(min(2, max(0.2, lock_wait / 4)))
        n = 0
        per = FILING_FIRST_GUESS_S
        for a in todo:
            if deadline is not None and time.time() + per + FILING_PUBLISH_RESERVE_S > deadline:
                res[a["name"]] = FILING_DEFERRED
                continue
            began = time.time()
            try:    # one alarm the spawn cannot carry (a NUL in an argument) costs itself, not the alarms behind it
                if a.get("note_only"):
                    rc, out = ing.rimflow("note", a["item"], "--text", a["text"])
                elif a.get("block_only"):   # a duplicate waits on its cause's repair; the block lifts when it closes (WP-04)
                    rc, out = ing.rimflow("block", a["item"], "--kind", "item", "--on", a["on"], "--until", "done",
                                          "--reason", a["reason"])
                elif a.get("reopen"):     # a repeat: the same item goes back to work and the outage is counted
                    rc, out = ing.rimflow("live", a["name"], "--result", "broken", "--detail", a["title"])
                    if rc != 0 and "retired item holds no promise" in (out or ""):
                        # the fixed item was dropped or superseded: a retired item cannot be reopened, so the alarm
                        # files a successor and keeps that name from here on (OPS_WATCH_FIX_RETIRED_ALARM_ITEM)
                        for k in range(1, 6):
                            w = a["name"].split("_")      # a name has 3-7 words: a 7-word base gives up its last one
                            new = "%s_%s" % ("_".join(w[:6]), alarm_twist("%s#%d" % (a["name"], k)))
                            rc, out = ing.rimflow("spawn", "--from", conf["parent"], "--for", conf["for"], "--needs", conf["needs"],
                                                  "--name", new, "--title", a["title"],
                                                  "--why", "ops_watch alarm (deterministic, no AI): %s; %s was retired" % (a["aid"], a["name"]))
                            if rc != 0 and already_filed(out, new):
                                # an earlier pass spawned this twist and died before saving it (the arena fan-out,
                                # 2026-11-06 05:01-05:06Z: 5 successors, one per killed beat). It is this alarm's
                                # successor: adopt it, and take the next twist only when it is retired too
                                rc, out = ing.rimflow("live", new, "--result", "broken", "--detail", a["title"])
                                if rc != 0 and "retired item holds no promise" in (out or ""):
                                    rc, out = 1, "%s already filed" % new
                                    continue
                            break
                        if rc != 0 and already_filed(out, new):
                            # all five twists exist: the last was filed by an earlier pass whose ledger read lags, so the
                            # alarm adopts it instead of failing forever (stuck 11-05 23:09Z on ..._AT_END_HPCK)
                            rc = 0
                        if rc == 0:
                            res.setdefault("_renamed", {})[a["name"]] = new
                            a["name"] = new
                elif nobody_of(nobodies, conf, a):     # stays PENDING with the reason on its entry, retried every pass
                    rc, out = 1, "no receiver: " + nobodies[a.get("aid", "").split(":", 1)[0]]
                else:
                    rc, out = ing.rimflow("spawn", "--from", conf["parent"], "--for", conf["for"], "--needs", conf["needs"],
                                          "--name", a["name"], "--title", a["title"],
                                          "--why", "ops_watch alarm (deterministic, no AI): " + a["aid"])
                    if rc != 0 and already_filed(out, a["name"]):
                        # the filing clone's ledger holds it: an earlier pass filed it and this tree's ledger read lags
                        # (OPS_FILER_FIX_ALARM_NAME_FAILS_GRAMMAR). Filed, not failed; it was raised when it was filed
                        res[a["name"]] = None
                        res.setdefault("_already", []).append(a["name"])
                        continue
                if rc == 0 and not a.get("note_only"):
                    rrc, rout = ing.rimflow("raise", a["name"], "--reason", RAISE_REASON)
                    if rrc != 0:    # filed but not first: the alarm stands (a retry would re-spawn), the miss is logged
                        res.setdefault("_raise", {})[a["name"]] = rout
            except (ValueError, OSError) as e:
                rc, out = 1, "%s: %s" % (type(e).__name__, e)
            res[a["name"]] = None if rc == 0 else refusal_text(out)
            n += rc == 0
            per = max(per, time.time() - began)
        if n and deadline is not None and time.time() + FILING_PUBLISH_RESERVE_S / 2 > deadline:
            # no room left to push before the kill: the lines stay in the clone and the next publish carries them
            res["_publish"] = "deferred: no time left in this beat; the next publish carries it"
            return res
        res["_publish"] = ing.publish(n, message="ledger: ops_watch alarm(s) %s" % ", ".join(
            a["name"] for a in todo if res.get(a["name"]) is None and a["name"] not in res.get("_already", []))) if n else "nothing to publish"
    return res


def is_token_key(key):
    """Is this KPI key a token, runway, quota or burn reading (Operations' alone)?"""
    return str(key).split(".", 1)[0] in TOKEN_FAMILIES


def token_alarm_title(aid):
    """An Operations-only alarm's title: its tag and family, never a key's account, value or line (review V, V2)."""
    tag, key = (aid.split(":", 1) + [""])[:2]
    return "Ops alarm for Operations: %s on %s; the reading is in digest.md" % (tag, key.split(".", 1)[0])


def worse_count(cur):
    """How many times this alarm has been re-raised for getting worse; a bad saved count restarts it."""
    n = cur.get("worse_n", 0)
    return n if isinstance(n, int) and not isinstance(n, bool) else 0


def tell_conductor(path, line, aid, now, log, cur=None):
    """One line on the Conductor log, when this rule owes one. A log that cannot be written is said in the log and, given
    the alarm's state `cur`, the line is kept owed on it (conductor_owed) for retry_conductor_lines to retry each pass:
    the alarm is OPEN by then and signal_watch skips OPEN, so a dropped line would never reach the Conductor
    (OPS_ALARM_FIX_LOG_LINE_NEVER_RETRIED). True when the line was written."""
    if not path:
        return True
    try:
        conductor_guard().refuse_if_test(path)
        rimflow_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow"))
        if rimflow_dir not in sys.path:
            sys.path.insert(0, rimflow_dir)
        import handoff_record as HR
        first = re.sub(r"^-\s+\S+\s+", "", line.strip())
        kind = "Ops alarm worse" if first.startswith("ops_watch WORSE") else "Ops alarm opened"
        m_item = re.search(r"\b((?:[A-Z][A-Z0-9]*_){2,}[A-Z0-9]+)\b", first)
        rec, _ = HR.shadow_write({"writer": "ops_watch", "ticket": m_item.group(1) if m_item else "none",
                                  "about": "run:ops_watch", "kind": kind, "outcome": "alarm", "reason": "-",
                                  "evidence": aid or "ops_watch", "text": first}, now=now)
        if HR.old_line_owed(rec):     # a live writer whose record a program takes writes no line (§7 step 3)
            conductor_guard().append(path, "\n" + line)
        return True
    except OSError as e:
        log.append({"ts": iso(now), "event": "conductor_log_failed", "aid": aid, "error": str(e)})
        if isinstance(cur, dict):
            owed = cur.get("conductor_owed")
            owed = owed if isinstance(owed, list) else []
            cur["conductor_owed"] = owed + [{"path": str(path), "line": line}]
        return False


def retry_conductor_lines(state, now, log):
    """Retry every Conductor line still owed on an alarm; a delivered one is owed no more, a malformed one is dropped aloud."""
    for aid, cur in state.items():
        if not isinstance(cur, dict) or "conductor_owed" not in cur:
            continue
        owed = cur.pop("conductor_owed")
        if not isinstance(owed, list):
            log.append({"ts": iso(now), "event": "conductor_owed_unreadable", "aid": aid})
            continue
        for o in owed:
            if not (isinstance(o, dict) and isinstance(o.get("path"), str) and isinstance(o.get("line"), str)):
                log.append({"ts": iso(now), "event": "conductor_owed_unreadable", "aid": aid})
            elif tell_conductor(o["path"], o["line"], aid, now, log, cur):
                log.append({"ts": iso(now), "event": "conductor_log_retried", "aid": aid})


def _tries(cur):
    """A saved retry count, or 0 for one that cannot be counted from: never a raise after the filing succeeded."""
    n = cur.get("tries", 0)
    return n if isinstance(n, int) and not isinstance(n, bool) else 0


def fresh_news(cur, aid, points, rules):
    """The names in a note_field target's reading that this alarm has not told anyone yet, and all of them. A count can
    stand still across a line while what it counts changes: a new red on an open alarm must not vanish into it."""
    key = aid.split(":", 1)[1]
    tg = next((t for t in good_targets(rules) if t.get("alarm") and t.get("note_field") and t["tag"] == aid.split(":", 1)[0]
               and fnmatch.fnmatchcase(key, t["key"])), None)
    names = ((points.get(key) or {}).get("x") or {}).get(tg["note_field"]) if tg else None
    if not isinstance(names, list):
        return [], []
    told = cur.get("noted")
    told = told if isinstance(told, list) else []
    return [n for n in names if n not in told], names


def titled_names(title, pt, tg):
    """The note_field names a filing's title already shows: each name, or the short form its collector gave in x.titled
    ({name: text}), found in the title as cut. Those count as told; a name the cut dropped is said by the first note."""
    x = (pt or {}).get("x") or {}
    names = x.get(tg.get("note_field")) if tg.get("note_field") else None
    short = x.get("titled") if isinstance(x.get("titled"), dict) else {}
    if not isinstance(names, list):
        return []
    return [n for n in names if isinstance(n, str) and (n in title or (isinstance(short.get(n), str) and short[n]
                                                                        and short[n] in title))]


def severity_of(p):
    """A reading's severity: the class the ranges block stamped on it, else the class its collector judged (x.state)."""
    for s in (p.get("class"), (p.get("x") or {}).get("state")):
        if s in SEVERITY:
            return s
    return None


def step_crossed(told, v, op, step):
    """Has v moved a whole stated step past the value last told, the way this target's op calls worse? A factor cannot
    step from zero or below (nothing doubles from there), so such a reading breaks nothing."""
    if not step or not is_num(told) or not is_num(v):
        return False
    up = op in (">", ">=")
    if "add" in step:
        return v >= told + step["add"] if up else v <= told - step["add"]
    return told > 0 and (v >= told * step["factor"] if up else v <= told / step["factor"])


def worse_news(cur, aid, points, rules):
    """A crossed alarm that has already told someone: (what got worse, what to remember once that is told), or None.
    `told` is a ratchet, the worst reading told so far, so a value that wobbles back and returns says nothing twice. An
    alarm filed before it was kept takes today's reading as its baseline: a deploy re-raises nothing."""
    tag, key = aid.split(":", 1)
    p = points[key]
    v, sev = num(p), severity_of(p)
    told = cur.get("told")
    if not isinstance(told, dict):
        cur["told"] = {"v": v, "class": sev}
        return None
    rows = [t for t in good_targets(rules) if t.get("alarm") and t["tag"] == tag and fnmatch.fnmatchcase(key, t["key"])]
    tg = next((t for t in rows if v is not None and _cmp(v, t["op"], t["value"])), rows[0] if rows else {})
    # a class never told (no class at the filing): a crossed alarm is at least distressed, so only emergency rises from it
    was = told.get("class") if told.get("class") in SEVERITY else "distressed"
    said, keep = [], dict(told)
    if sev is not None and SEVERITY.index(sev) > SEVERITY.index(was):
        said.append("severity %s -> %s" % (was, sev))
        keep["class"] = sev
    if step_crossed(told.get("v"), v, tg.get("op"), tg.get("worse")):
        said.append("%s -> %s %s, the rule's step is %s" % (fmt(told.get("v")), fmt(v), p.get("unit") or "", json.dumps(tg["worse"])))
        keep["v"] = v
    return ("; ".join(said), keep, tg.get("conductor_log")) if said else None


def stale_for_close(point, closes):
    """True when a reading's `night` is no later than the item's last close: what it measured ran before the fix that
    closed it, so it is no evidence the fix died. False when either time is missing or unreadable. Pure."""
    night = ((point or {}).get("x") or {}).get("night") if isinstance(point, dict) else None
    try:
        last = max(float(c) for c in closes) if closes else None
    except (TypeError, ValueError):
        return False
    t = epoch(night) if isinstance(night, str) else None
    return bool(t and last and t <= last)


def code_holds(root, sha):
    """-> True when commit `sha` is in the history of the code running in `root` (`verified_pointer.running_code_ref`,
    the overlay pointer in a runner clone, else HEAD), False when the clone knows the commit and the running code
    lacks it, None when it cannot say (no sha, no repo, unreadable runner overlay, a commit this clone does not know,
    git failing). OPS_STEVE_SEATS_RESTORE_QTWK_NZXC: only False holds a reopen; None judges as before."""
    if not sha or not isinstance(sha, str):
        return None
    import verified_pointer as VP
    ref_ans = VP.running_code_ref(str(root))
    if not ref_ans.ok:
        return None
    ref = ref_ans.value
    try:
        r = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", sha, ref], capture_output=True,
                           text=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return True if r.returncode == 0 else False if r.returncode == 1 else None


def fix_deployed_from(closed_fixes, root=None):
    """-> fix_deployed(item) for run_alarms: does the code running this pass hold the commit the item closed at?
    closed_fixes is ctx["closed_fixes"] ({item: closed sha}); root defaults to the repo this file runs from."""
    root = root or HERE.parents[2]
    fixes = closed_fixes if isinstance(closed_fixes, dict) else {}
    return lambda item: code_holds(root, fixes.get(item))


def _book_locked(fn):
    """The cause book's writer lock (cause_book.locked) from the pass's load of causes.json to its save, the filing
    between them included: role_launch's cause attach (RELENTLESS_ROLE_LAUNCH_HARDEN_CAUSE_BOOK) waits a few seconds
    for it and retries next tick, so its reading is never erased by this pass's save of an older load."""
    def wrap(*a, **k):
        with cause_mods()[0].locked(ops_dir() / "causes.json"):
            return fn(*a, **k)
    wrap.__name__ = fn.__name__
    wrap.__doc__ = fn.__doc__
    return wrap


@_book_locked
def run_alarms(points, rules, now, known_ids, filer, open_ids=None, closed_at=None, cause_tree=None, fix_deployed=None):
    """Edge-triggered: file once on a NEW crossing, keep it while it holds, re-arm when it clears. A target with note_field
    also says what is new while it stays crossed: a note on its open item, or, the item closed (open_ids), a reopen. So
    does an alarm that got worse (ALARM_REPEAT_FIX_BREAK_ON_WORSE: its severity rose, or its value passed the target's
    stated `worse` step), which also gives the Conductor a line and, through worse_n, Operations a fresh alarm run.
    closed_at ({item: [close epoch, ...]}, the flow collector's ctx["closes"]): a closed item is not reopened on a
    reading whose `night` predates its last close (NIGHTLY_COP_FIX_RED_ENVEHB_GOEW): that night ran before the fix.
    fix_deployed (item -> True/False/None, fix_deployed_from): nor on a reading made by code that lacks the commit the
    item closed at (False; OPS_STEVE_SEATS_RESTORE_QTWK_NZXC): that pass ran without the fix. None judges as before.
    cause_tree: the clone whose committed tree says which test paths are gone (jam_classes.cause_key), or that
    exists(path) callable itself (a replay's recorded tree); None judges
    none gone, and every alarm is its own cause (its id), as before the cause book."""
    p = ops_dir() / "alarms.json"
    state = read_json(p) if p.exists() else {}
    if not isinstance(state, dict):
        # the dedup state is there but unreadable: filing now could file every open alarm a second time. Hold all
        # filing (and leave the file for a human) until it reads again.
        return {"_alarm_state": {"state": "UNREADABLE", "error": "%s exists but is not a readable JSON object: alarm "
                                 "filing held this pass" % p}}
    log = []
    # an alarm of a removed family or key has no target left that could clear it: it leaves with its reading
    for aid in [a for a in state if removed_key(a.split(":", 1)[-1])]:
        was = state.pop(aid)
        log.append({"ts": iso(now), "event": "family_removed", "aid": aid,
                    "item": was.get("item") if isinstance(was, dict) else None})
    # an alarm whose target row was retired gets no reading again (crossed None holds it OPEN for good): it leaves with
    # its row (RIMMANDRAKE_REAIM_LOAN_RUNWAY_ALARM_WAKES_OPS_AT_EVERY_RESET). Only an id whose tag another row still
    # carries: an id of any other shape is not a target's, and a malformed row still holds what it matches
    for aid in [a for a in state if target_retired(a, rules)]:
        was = state.pop(aid)
        log.append({"ts": iso(now), "event": "target_removed", "aid": aid,
                    "item": was.get("item") if isinstance(was, dict) else None})
    # before any step: a line owed from an earlier pass is retried even when this pass clears its alarm
    retry_conductor_lines(state, now, log)
    ts = target_state(points, rules)
    conf = alarm_conf(rules)
    todo = []
    said_causes = set()     # this pass's Conductor lines, one per cause (conductor_line_owed)
    # OPSWATCH_BUILD_ALARMS_KEYED_BY_CAUSE: one repair item per cause. The book is read before any step; a book that
    # cannot be read holds no alarm (each files on its own id, as before the book) and is said aloud
    cb, jc = cause_mods()
    exists = (cause_tree if callable(cause_tree) else jc.tree_exists(cause_tree)) if cause_tree else None
    bp = ops_dir() / "causes.json"
    try:
        book = cb.load(bp)
    except (ValueError, OSError) as e:
        book = None
        log.append({"ts": iso(now), "event": "cause_book_unreadable", "error": str(e)})
    if book is not None:
        for r in cb.reconcile(book, known_ids, open_ids, state, now):
            log.append(dict(r, ts=iso(now)))
        # alarms already OPEN on items of their own, filed before the book knew their cause: the first holds the
        # cause, the others are blocked on it (cause_book dependents), and their notes go on as before
        for aid in sorted(state, key=lambda a: str((state[a] or {}).get("filed") or "") if isinstance(state[a], dict) else ""):
            cur = state[aid]
            if not (isinstance(cur, dict) and cur.get("state") == "OPEN" and isinstance(cur.get("item"), str)
                    and ts.get(aid) and open_ids is not None and cur["item"] in open_ids
                    and not is_token_key(aid.split(":", 1)[-1])):
                continue
            ck = cur.get("cause") or jc.cause_key(aid, points.get(aid.split(":", 1)[1]), exists)
            cur["cause"] = ck
            rec = cb.live(book, ck)
            if rec is None:
                cb.begin(book, ck, aid, cur["item"], now)
                cb.filed(book, ck, cur["item"], now)
            elif rec["item"] != cur["item"] and cb.attach(book, ck, aid, cur.get("title"), now, own_item=cur["item"], open_ids=open_ids):
                log.append({"ts": iso(now), "event": "cause_duplicate", "aid": aid, "item": cur["item"], "cause": ck,
                            "repair": rec["item"]})
    try:
        clear_passes = max(1, int(conf.get("clear_passes", 1)))
    except (TypeError, ValueError, OverflowError):     # a bad value reads as the safest: never an alarm cleared early, never a dead pass
        clear_passes = 4
        log.append({"ts": iso(now), "event": "bad_clear_passes", "value": str(conf.get("clear_passes"))[:40]})
    def one(aid):
        """One alarm's step. A malformed entry or a failure here costs that alarm only, and is said aloud."""
        crossed = ts.get(aid)          # True crossed / False clear / None UNMEASURED or no reading: hold
        cur = state.get(aid)
        if aid in state and not isinstance(cur, dict):
            # unreadable dedup state for this alarm alone: hold it (filing could repeat it) until it clears
            cur = state[aid] = {"state": "UNREADABLE", "since": iso(now),
                                "error": "alarms.json entry was not an object: filing held for this alarm"}
            log.append({"ts": iso(now), "event": "bad_state_entry", "aid": aid})
        if cur and not isinstance(cur.get("name", ""), str):
            cur.pop("name")     # a saved name of the wrong type cannot be retried: mint a fresh one
            log.append({"ts": iso(now), "event": "bad_saved_name", "aid": aid})
        if cur and is_token_key(aid.split(":", 1)[-1]) and (cur.get("item") or cur.get("state") == "PENDING"):
            # filed on a seat queue before review V (V2): from now on it is Operations' alone. The old ledger item is
            # kept as legacy_item (never noted again: a clear note would carry the reading onto a blind-read item)
            if cur.get("item"):
                cur["legacy_item"] = cur["item"]
            cur.update(state="OPEN", item=None, error=None, title=token_alarm_title(aid), **{"for": "Operations"})
            cur.pop("name", None)
            log.append({"ts": iso(now), "event": "moved_to_operations", "aid": aid, "legacy_item": cur.get("legacy_item")})
        if cur and cur.get("state") == "PENDING" and cur.get("name") in known_ids and not cur.get("reopen"):
            if open_ids is not None and cur["name"] not in open_ids and (not crossed or stale_for_close(
                    points.get(aid.split(":", 1)[1]), (closed_at or {}).get(cur["name"]))):
                # SELFTEST_FIX_LIVE_QUEUE_QBHV: closed since, but the only reading's night ran before that close, so it
                # is no evidence the fix died. SELFTEST_FIX_EXTRA_ART_COMMISSION_UBZM: nor is no crossed reading this
                # pass (a compose pass drops a carried reading: crossed None), which marked it a reopen that a later
                # filing then filed on the pre-close night. Acknowledged on its item; the OPEN route's checks judge the next one
                cur.update(state="OPEN", item=cur["name"], error=None)
                log.append({"ts": iso(now), "event": "found_closed_stale_night" if crossed else "found_closed_not_crossed",
                            "aid": aid, "item": cur["name"]})
            elif open_ids is not None and cur["name"] not in open_ids:
                # on the ledger but closed since: acknowledging it would tell nobody. Keep it PENDING as a reopen
                cur["reopen"] = True
                log.append({"ts": iso(now), "event": "found_closed", "aid": aid, "item": cur["name"]})
            else:
                # filed by a pass that died before saving its state: the ledger has it, never file it twice
                cur.update(state="OPEN", item=cur["name"], error=None, filed=cur.get("filed") or iso(now))
                log.append({"ts": iso(now), "event": "found_filed", "aid": aid, "item": cur["name"]})
                # that pass may have died before its Conductor line too: the told ledger says whether it is still owed
                if cur.get("conductor_log") and conductor_line_owed(aid.split(":", 1)[1], said_causes):
                    tell_conductor(cur["conductor_log"], "- %s ops_watch ALARM %s: %s\n" % (
                        iso(now), cur["name"], cur.get("title") or aid), aid, now, log, cur)
        if crossed is False and cur:
            # An unfiled PENDING clears here too, logged cleared_unfiled, on purpose: filing a condition that has gone
            # would send a seat after nothing. A filing outage with the condition standing keeps retrying.
            # hysteresis: clear only after clear_passes clear readings in a row, so a reading that wobbles across
            # the line does not file a fresh item on every wobble
            seen = cur.get("clear_seen", 0)     # a bad saved count restarts the count; raising here would never clear
            cur["clear_seen"] = (seen if isinstance(seen, int) and not isinstance(seen, bool) else 0) + 1
            if cur["clear_seen"] >= clear_passes:
                log.append({"ts": iso(now), "event": "cleared" if cur.get("state") == "OPEN" else "cleared_unfiled",
                            "aid": aid, "item": cur.get("item")})
                if cur.get("item") and filer:
                    key = aid.split(":", 1)[1]
                    todo.append({"note_only": True, "item": cur["item"], "name": "note:" + aid,
                                 "text": "ops_watch: cleared at %s (%s now %s)" % (
                                     iso(now), key, (points.get(key) or {}).get("v"))})
                if cur.get("conductor_owed"):   # a raise line never delivered is stale now; dropped aloud, not silently
                    log.append({"ts": iso(now), "event": "conductor_owed_dropped", "aid": aid,
                                "lines": len(cur["conductor_owed"]) if isinstance(cur["conductor_owed"], list) else None})
                state.pop(aid, None)
                return
        if crossed and cur:
            cur["clear_seen"] = 0
        if cur and cur.get("state") == "UNREADABLE":
            return
        if cur and cur.get("state") == "OPEN" and not is_token_key(aid.split(":", 1)[-1]) \
                and not (cur.get("item") and isinstance(cur["item"], str) and (cur["item"] in known_ids or not known_ids or not crossed)):
            # OPEN on no item the ledger knows told nobody: file it, or a corrupt entry acknowledges the alarm for good.
            # known_ids is every item ever filed, closed ones too; empty means the ledger was not read, so nothing is judged
            cur.update(state="PENDING", item=None)
            log.append({"ts": iso(now), "event": "open_without_item", "aid": aid})
        if cur and cur.get("state") == "OPEN":
            if crossed:
                cur["last_seen"] = iso(now)
            fresh, names = fresh_news(cur, aid, points, rules) if crossed else ([], [])
            worse = worse_news(cur, aid, points, rules) if crossed else None
            if worse and is_token_key(aid.split(":", 1)[-1]):
                # Operations' alone, no item to note: worse_n is what it sees, as a new alarm key. No value in the log line
                cur.update(told=worse[1], worse_n=worse_count(cur) + 1)
                log.append({"ts": iso(now), "event": "worse", "aid": aid})
                return
            # OPS_ALARM_FIX_CLOSED_TICKET_SILENCES_FAULT: its item closed while the reading still stands crossed. Closing
            # the ticket is not fixing the fault: with nothing new to say this returned and the alarm stayed silent for
            # good, so it reopens here even with no news. open_ids None means the ledger was not read: nothing judged
            closed = bool(crossed and open_ids is not None and cur.get("item") and cur["item"] not in open_ids)
            if closed and stale_for_close(points.get(aid.split(":", 1)[1]), (closed_at or {}).get(cur["item"])):
                return      # NIGHTLY_COP_FIX_RED_ENVEHB_GOEW: the only reading is from before the close; the next one judges
            if closed and fix_deployed is not None and fix_deployed(cur["item"]) is False:
                return      # OPS_STEVE_SEATS_RESTORE_QTWK_NZXC: this pass's code lacks the close's commit; a pass with it judges
            if not fresh and not worse and not closed:
                return
            if open_ids is None or cur.get("item") in open_ids:
                shown, used = [], 0     # whole names up to 600 chars; one that does not fit stays unnoted, said next pass
                for n in fresh:
                    add = len(str(n)) + (2 if shown else 0)
                    if shown and used + add > 600:
                        break
                    shown.append(n)
                    used += add
                left = fresh[len(shown):]
                names = [n for n in names if n not in left]
                lines = (["new at %s: %s%s" % (iso(now), "; ".join(map(str, shown)),
                                               " (+%d more next pass)" % len(left) if left else "")] if fresh else []) + (
                    ["WORSE at %s: %s" % (iso(now), worse[0])] if worse else [])
                key = aid.split(":", 1)[1]
                tg = next((t for t in good_targets(rules) if t.get("alarm") and t["tag"] == aid.split(":", 1)[0]
                           and fnmatch.fnmatchcase(key, t["key"])), {})
                todo.append({"note_only": True, "item": cur["item"], "name": "note:" + aid, "aid": aid,
                             "noted": names if fresh else None, "told": worse[1] if worse else None,
                             "worse": worse[0] if worse else None, "conductor_log": worse[2] if worse else None,
                             "text": "ops_watch: " + "; ".join(lines)})
                return
            if worse:
                cur["worse_n"] = worse_count(cur) + 1
            cur.update(state="PENDING", item=None, name=cur.get("item"), reopen=True, tries=0)
            log.append({"ts": iso(now), "event": "reopen_for_news" if fresh else "reopen_for_worse" if worse
                        else "reopen_closed_still_crossed", "aid": aid, "item": cur["name"]})
        if not crossed:
            if cur and cur.get("name") and cur.get("title"):
                # PENDING, not crossed now (UNMEASURED, or clear but not for clear_passes yet): the crossing was
                # real, so keep retrying the filing under the name and title it got when it crossed
                todo.append({"aid": aid, "name": cur["name"], "title": cur["title"], "reopen": bool(cur.get("reopen")),
                             "conductor_log": cur.get("conductor_log"), "key": aid.split(":", 1)[1],
                             "cause": cur.get("cause")})
            return
        key = aid.split(":", 1)[1]
        tag = aid.split(":", 1)[0]
        pt = points[key]
        rows = [t for t in good_targets(rules) if t.get("alarm") and t["tag"] == tag and fnmatch.fnmatchcase(key, t["key"])]
        tg = next((t for t in rows if num(pt) is not None and _cmp(num(pt), t["op"], t["value"])), rows[0])
        if not cur:
            cur = {"state": "PENDING", "since": iso(now), "tries": 0}
            state[aid] = cur
            log.append({"ts": iso(now), "event": "crossed", "aid": aid, "v": pt.get("v"), "m": pt.get("m")})
        cur["told"] = {"v": num(pt), "class": severity_of(pt)}      # what this filing says; worse_news measures from it
        if is_token_key(key):
            # an account/runway/burn alarm is Operations' alone: never a ledger item (`rimflow queue` is read by the
            # token-blind roles), so nothing is filed; Operations' alarm runs read alarms.json and digest.md (V2)
            cur.update(state="OPEN", item=None, error=None, filed=iso(now), title=token_alarm_title(aid),
                       **{"for": "Operations"})
            log.append({"ts": iso(now), "event": "opened_for_operations", "aid": aid})
            return
        ck = None
        if book is not None:
            ck = jc.cause_key(aid, pt, exists)
            rec = cb.live(book, ck)
            if rec is not None and (rec.get("aids") or [None])[0] != aid:
                # another alarm of this cause holds its repair item: this one attaches to it and files nothing
                own = cur.get("item") or cur.get("name")
                said = (pt.get("x") or {}).get("said") or pt.get("v")
                cb.attach(book, ck, aid, said, now, own_item=own, open_ids=open_ids)
                cur.update(state="OPEN", item=rec["item"], name=rec["item"], cause=ck, error=None, reopen=False,
                           filed=cur.get("filed") or iso(now), title=cur.get("title") or "attached to %s" % rec["item"])
                log.append({"ts": iso(now), "event": "attached", "aid": aid, "item": rec["item"], "cause": ck,
                            "record": rec["state"]})
                if rec["state"] == "open":
                    todo.append({"note_only": True, "item": rec["item"], "name": "note:" + aid, "aid": aid,
                                 "text": "ops_watch: %s attached at %s (same cause %s): %s" % (
                                     aid, iso(now), ck, str(said))})
                return
        if not cur.get("name"):  # mint once; a retry keeps the saved name
            taken = set(known_ids) | {a["name"] for a in state.values() if isinstance(a, dict) and isinstance(a.get("name"), str)}
            try:
                cur["name"] = mint_name(tag, taken, alarm_prefix(tg, tag, key, state, aid, pt))
                # the name is already on the ledger: a repeat of an alarm that filed before. It reopens that item.
                cur["reopen"] = cur["name"] in known_ids
            except Exception as e:  # noqa: BLE001  one unnameable alarm stays PENDING and counted (signal_watch tells); the pass goes on
                cur.update(error=str(e), tries=_tries(cur) + 1)
                log.append({"ts": iso(now), "event": "mint_failed", "aid": aid})
                return
        if ck is not None:
            if cb.live(book, ck) is None:
                cb.begin(book, ck, aid, cur["name"], now)     # saved with alarms.json before the spawn
            cur["cause"] = ck
        title = "Ops alarm %s: %s = %s %s(%s), line %s %g" % (tag, key, pt.get("v"), (pt.get("unit") or "") + " ",
                                                            pt.get("m"), tg["op"], tg["value"])
        said = (pt.get("x") or {}).get(tg["title_field"]) if tg.get("title_field") else None   # what crossed, first
        said = said[0] if isinstance(said, list) and said else said
        if isinstance(said, str) and said:
            title = "Ops alarm %s: %s -- %s" % (tag, said, title.split(": ", 1)[1])
        cur["title"] = title[:160]  # cut-ok: an item title (one line); a name the title cut is told in the first note (titled_names)
        cur["noted"] = titled_names(cur["title"], pt, tg)   # what the title shows is told; a name it cut, the first note says
        cur["conductor_log"] = tg.get("conductor_log")     # a retry that files later still owes the Conductor its line
        todo.append({"aid": aid, "name": cur["name"], "title": cur["title"], "conductor_log": tg.get("conductor_log"),
                     "key": key, "reopen": bool(cur.get("reopen")), "cause": cur.get("cause")})
    for aid in sorted(set(ts) | set(state)):
        try:
            one(aid)
        except Exception as e:  # noqa: BLE001  stays PENDING and counted, with the reason, and the pass goes on
            why = "alarm step raised %s: %s" % (type(e).__name__, str(e))
            cur = state.get(aid)
            cur = cur if isinstance(cur, dict) else state.setdefault(aid, {"state": "PENDING", "since": iso(now), "tries": 0})
            cur["error"] = why
            log.append({"ts": iso(now), "event": "step_failed", "aid": aid, "error": why})
    if book is not None:
        todo.extend(cause_block_todo(k, d, r) for k, d, r in cb.queued_blocks(book))
    if todo and filer and beat_deadline() is not None:
        # a beat files what fits and defers the rest: the longest-untried go first, so no alarm starves behind a slow one
        todo.sort(key=lambda a: str((state.get(a.get("aid")) or {}).get("last_try") or ""))
    if todo and filer:
        atomic_json(p, state)   # the name is on disk before the spawn: a pass that dies mid-filing retries it, not a new one
        if book is not None:
            cb.save(bp, book)   # and its cause record: a restart completes it (cause_book.reconcile), never a second
    if todo:
        if filer:
            try:
                res = filer(todo, conf)
            except Fenced:      # a lost generation is not a failed try: run() stops the pass
                raise
            except Exception as e:  # noqa: BLE001  a filing that raises stays PENDING; the pass still reports
                res = {a["name"]: "filer raised %s: %s" % (type(e).__name__, str(e)) for a in todo}
        else:
            res = {a["name"]: "filing off (run without --file-alarms)" for a in todo}
        settle_filing(state, todo, res, filer, now, log, said_causes, book)
    atomic_json(p, state)
    if book is not None:
        cb.save(bp, book)
    if log:
        with open(ops_dir() / "alarms_log.jsonl", "a", encoding="utf-8") as f:
            for r in log:
                f.write(json.dumps(r, sort_keys=True) + "\n")
    return state


def settle_filing(state, todo, res, filer, now, log, said_causes, book=None):
    """Each todo alarm's filing result into its alarms.json entry and the alarm log: OPEN on its item, the error kept,
    or a deferral counted (no try: the alarm pass files it again)."""
    cb = cause_mods()[0] if book is not None else None
    for a in todo:
        if a.get("block_only"):     # a duplicate's item blocked on its cause's repair; a failure stays queued, retried
            err = res.get(a["name"])
            if err is None and cb:
                cb.blocked(book, a["cause"], a["item"])
                log.append({"ts": iso(now), "event": "cause_blocked", "item": a["item"], "repair": a["on"], "cause": a["cause"]})
            elif filer and err != FILING_DEFERRED:
                log.append({"ts": iso(now), "event": "cause_block_failed", "item": a["item"], "error": str(err)})
            continue
        if a.get("note_only"):
            cur = state.get(a.get("aid"))
            if res.get(a["name"]) is None and isinstance(cur, dict):    # unsaid on a failed note: the next pass says it again
                if a.get("noted"):
                    cur["noted"] = a["noted"]
                if a.get("told"):
                    cur.update(told=a["told"], worse_n=worse_count(cur) + 1)
                    log.append({"ts": iso(now), "event": "worse", "aid": a["aid"], "item": a["item"], "said": a["worse"]})
                    # not conductor_line_owed: an open incident of this cause holds that line, and telling past it is the point
                    tell_conductor(a.get("conductor_log"), "- %s ops_watch WORSE %s: %s\n" % (iso(now), a["item"], a["worse"]), a["aid"], now, log, cur)
            continue
        try:
            cur = state[a["aid"]]
            err = res.get(a["name"])
            if filer and err == FILING_DEFERRED:     # not a try: last_try and the last real error stand
                cur["deferred_n"] = int(cur.get("deferred_n") or 0) + 1
                log.append({"ts": iso(now), "event": "file_deferred", "aid": a["aid"], "n": cur["deferred_n"]})
                continue
            cur["tries"] = _tries(cur) + (1 if filer else 0)
            cur["last_try"] = iso(now)
            if err is None:
                cur.update(state="OPEN", item=a["name"], name=a["name"], error=None, filed=iso(now))   # name: a successor stays the alarm's item
                if cb and a.get("cause"):
                    old = cb.filed(book, a["cause"], a["name"], now)
                    for other in (book.get(a["cause"]) or {}).get("aids") or ():   # attached under the old name
                        o = state.get(other)
                        if other != a["aid"] and isinstance(o, dict) and o.get("item") == old and old != a["name"]:
                            o.update(item=a["name"], name=a["name"])
                # the item is in the RUNNER shard whatever _publish says: a publish that failed is retried by the
                # next publish (ledger_publish.py keeps the lines), so OPEN is right either way
                log.append({"ts": iso(now), "event": "found_filed" if a["name"] in (res.get("_already") or []) else "filed",
                            "aid": a["aid"], "item": a["name"], "publish": res.get("_publish")})
                if (res.get("_raise") or {}).get(a["name"]):
                    log.append({"ts": iso(now), "event": "raise_failed", "aid": a["aid"], "item": a["name"],
                                "error": res["_raise"][a["name"]]})
                # a rule that also owes the Conductor a line (rules key conductor_log), one per cause: an outage is one ring
                if a.get("conductor_log") and conductor_line_owed(a.get("key"), said_causes):
                    tell_conductor(a["conductor_log"], "- %s ops_watch ALARM %s: %s\n" % (iso(now), a["name"], a["title"]), a["aid"], now, log, cur)
            else:
                cur["error"] = err
                if filer:
                    log.append({"ts": iso(now), "event": "file_failed", "aid": a["aid"], "error": err})
        except Exception as e:  # noqa: BLE001  a corrupt counter costs this alarm's bookkeeping; found_filed recovers it
            log.append({"ts": iso(now), "event": "step_failed", "aid": a["aid"], "error": str(e)})


def cause_mods():
    """(cause_book, jam_classes): the alarm cause book and its key (OPSWATCH_BUILD_ALARMS_KEYED_BY_CAUSE)."""
    rf = str(Path(__file__).resolve().parent.parent / "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import cause_book
    import jam_classes
    return cause_book, jam_classes


def cause_block_todo(key, dep, repair):
    return {"block_only": True, "name": "block:" + dep, "item": dep, "on": repair, "cause": key,
            "reason": "ops_watch: one repair per cause (%s): %s is a duplicate of %s" % (key, dep, repair)}


def conductor_guard():
    rf = str(Path(__file__).resolve().parent.parent / "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import conductor_log_guard
    return conductor_log_guard


def conductor_line_owed(key, said):
    """incident.line_owed on this pass's told ledger. A ledger that cannot answer owes the line: telling twice is the
    cheap failure."""
    rf = str(Path(__file__).resolve().parent.parent / "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    try:
        import incident as IN
        return IN.line_owed(key, said, str(ops_dir() / "told.jsonl"))
    except Exception:  # noqa: BLE001
        return True


# ===================================================================================================== digest
def trend(hs, now, back):
    """value change vs the MEASURED point nearest to now-back (within 25% of back), or None."""
    if not hs:
        return None
    tgt = now - back
    cand = [(abs(t - tgt), x) for t, x in hs if abs(t - tgt) <= 0.25 * back]
    return None if not cand else min(cand)[1]


def fmt(v):
    if v is None:
        return "-"
    if isinstance(v, float):
        return ("%.2f" % v).rstrip("0").rstrip(".") if abs(v) < 100 else "%.0f" % v
    return str(v)


def st_headline(g):
    cause = g("seats.cause").strip()
    return "seats idle with work %s min, tick %s s, blind %s%s" % (
        g("seats.idle_with_work_min").strip(), g("seats.tick_age_s").strip(), g("seats.blind").strip(),
        "" if cause == "none" else ": " + cause)


def headline(points, flags, alarms):
    def g(k):
        p = points.get(k) or {}
        return "%s %s" % (fmt(p.get("v")), "" if p.get("m") == "MEASURED" else "(%s)" % (p.get("m") or "absent"))
    accs = sorted({k.split(".")[1] for k in points if k.startswith("accounts.") and k.count(".") == 2
                   and not k.endswith("_collector")})
    parts = ["runway " + ", ".join("%s %s%s%s" % (a, g("accounts.%s.runway" % a).strip(), (
        " (loan %s)" % g("accounts.%s.loan_runway" % a).strip() if "accounts.%s.loan_runway" % a in points else ""), (
        " (fleet moved here %s)" % g("accounts.%s.moved_runway" % a).strip() if "accounts.%s.moved_runway" % a in points
        else ""))
        for a in accs)
             + ", codex " + g("codex.runway").strip()]
    if "accounts.fleet_stop_h" in points:
        # a reading with no stop_at is the horizon cap ("no stop inside N h"), not a stop at N h
        capped = str((points["accounts.fleet_stop_h"].get("x") or {}).get("why") or "").startswith("no stop inside")
        parts.append("%s %s h at %s %%/h" % ("no fleet stop inside" if capped else "fleet stop in",
                                             g("accounts.fleet_stop_h").strip(),
                                             g("accounts.fleet_burn_pct_h").strip()))
    parts.append("disk free / %s GB, C: %s GB, D: %s GB, scratch %s GB, pool %s clones %s GB oldest %s h" % (
        g("disk.root_free_gb").strip(), g("disk.c_free_gb").strip(), g("disk.d_free_gb").strip(),
        g("disk.scratch_total_gb").strip(), g("disk.pool_clones").strip(), g("disk.pool_gb").strip(),
        g("disk.pool_oldest_h").strip()))
    parts.append(st_headline(g))
    opened = [a for a in alarms.values() if a.get("state") == "OPEN"]
    pend = [a for a in alarms.values() if a.get("state") == "PENDING"]
    parts.append("%d flag(s), %d alarm(s) open, %d pending" % (len(flags), len(opened), len(pend)))
    return " | ".join(parts)


def build_digest(points, hist, flags, alarms, now, run_s):
    by = {}
    for f in flags:
        by.setdefault(f["key"], []).append("%s%s: %s" % (f["rule"], "/" + f["tag"] if f.get("tag") else "", f["detail"]))
    kpis = {}
    for k, p in sorted(points.items()):
        hs = hist.get(k, [])
        v = num(p)
        d24 = trend(hs, now, DAY)
        d7 = trend(hs, now, 7 * DAY)
        kpis[k] = {"v": p.get("v"), "m": p.get("m"), "unit": p.get("unit"), "why": p.get("why"),
                   "d24": None if (v is None or d24 is None) else round(v - d24, 3),
                   "d7": None if (v is None or d7 is None) else round(v - d7, 3),
                   "n7": len([1 for t, _ in hs if t >= now - 7 * DAY]),
                   "flags": by.get(k, []) + (["target not applicable: " + str(p["na"])] if p.get("na") else [])}
        if "class" in p:
            kpis[k].update({f: p.get(f) for f in ("class", "owner", "ack_within_min", "max_age_min")})
    return {"schema": SCHEMA, "at": iso(now), "t": now, "run_s": run_s, "headline": headline(points, flags, alarms),
            "alarms": alarms, "flags": flags, "kpis": kpis}


def digest_md(dg):
    import pages_index as PX  # the line that links the other kept pages
    L = ["# Ops watch %s (pass %.1f s)" % (dg["at"], dg["run_s"] or 0), "", dg["headline"], "", PX.crossref_md("ops"), ""]
    al = {k: a for k, a in dg["alarms"].items()}
    if al:
        L.append("## Alarms")
        for k, a in sorted(al.items()):
            L.append("- %s %s since %s%s%s" % (a.get("state"), k, a.get("since"), " item %s" % a["item"] if a.get("item")
                                               else "", " error: " + str(a["error"]) if a.get("error") else ""))
        L.append("")
    if dg["flags"]:
        L.append("## Open flags")
        for f in dg["flags"]:
            L.append("- %s %s [%s] %s (open since %s)" % (f["rule"] + ("/" + f["tag"] if f.get("tag") else ""), f["key"],
                                                          f["window"], f["detail"], f.get("since", "now")))
        L.append("")
    fam = None
    for k, r in dg["kpis"].items():
        f = k.split(".", 1)[0]
        if f != fam:
            fam = f
            L += ["## " + f, "key | now | class | mark | d24h | d7d | n7d | flags", "---|---|---|---|---|---|---|---"]
        L.append("%s | %s | %s | %s | %s | %s | %d | %s" % (
            k.split(".", 1)[1], fmt(r["v"]) + (" " + r["unit"] if r.get("unit") and len(r["unit"]) < 40 else ""),
            r.get("class") or "", r["m"] if r["m"] == "MEASURED" else "%s: %s" % (r["m"], (r.get("why") or "")[:90]),
            fmt(r["d24"]), fmt(r["d7"]), r["n7"], "; ".join(x[:80] for x in r["flags"]) or ""))
    return "\n".join(L) + "\n"


# The families whose every point is a token, runway, quota or burn reading: Operations' alone (owner 2026-10-27:
# every role but it and the Conductor is token-blind; the Conductor reads anything, owner 2026-10-31).
# Used for the alarm routing (run_alarms); the blind digest does NOT rely on it: that is an allow-list (BLIND_KEYS).
TOKEN_FAMILIES = ("accounts", "codex")

# digest_blind.md is an ALLOW-LIST (review V, V1): a token-blind role sees exactly these series
# and nothing else. Machine health (steve, timers, tps), disk, stalls, flow and production output counts. Every key
# not named here is withheld by default, so a new collector, or a quota reading phrased without a token word
# (production.B, "% of the week used"), can never reach them. Adding a key is a decision: name it here, with care.
# Deliberately absent: every accounts.*, codex.* key, production.B (the week used), and anything new.
# companion.grant_test is machine health: a grant that reads campaign stalls every live seat, so the blind roles see it.
BLIND_KEYS = frozenset("""
companion.grant_test companion.grant_visible
disk.c_free_gb disk.c_used_gb disk.d_free_gb disk.d_used_gb disk.root_free_gb disk.root_used_gb
disk.scratch_dirty_end disk.scratch_dirty_start disk.scratch_ok_age_h disk.scratch_outside_blind disk.scratch_outside_cap
disk.scratch_outside_distressed disk.scratch_refused_gb disk.scratch_total_gb
disk.pool_breach disk.pool_clones disk.pool_gb disk.pool_oldest_h disk.seat_dirt
disk.whea_blind disk.whea_corrected_24h disk.whea_severe_24h disk.rimworld_version_off
disk.load_over_line disk.load5_here disk.load5_stevedesktop
flow.closes_24h flow.lapsed_leases flow.verify_pass_24h
production.A1 production.A2 production.A3 production.A4 production.A5
production.D1 production.D2 production.D3 production.D4
production.G1 production.G2 production.G3 production.G4 production.G5 production.G6 production.G7 production.G8
production.G9
production.O1 production.O2 production.O3 production.O4
production.P1 production.P2 production.P3 production.P4
production.V0 production.W1 production.W2 production.W3 production.W4 production.record_age_min
seats.blind seats.cause seats.distressed seats.idle_with_work_min seats.paused seats.tick_age_s
steve.seats_absent_min
timers.failed_units timers.overdue_timers timers.cost_over_line timers.promises_broken
tps.driven_fps_min tps.health_age_h tps.health_breaches tps.health_sessions tps.ratio_median tps.stall_max_s tps.stalls
""".split())
# the fields of an allowed point a blind role may see: value, mark, unit, the why of a non-MEASURED mark, the 24 h /
# 7 d change. Never d24/d7 of a withheld key, never the full digest's headline (it names runway).
BLIND_FIELDS = ("v", "m", "unit", "why", "d24", "d7", "class")


def blind_keep(key, p, rx):
    """May a token-blind role see this point? Only a BLIND_KEYS key; and, as a second net, none of its key, unit or
    why holds a token_talk term."""
    if key not in BLIND_KEYS:
        return False
    p = p if isinstance(p, dict) else {}
    return not rx.search(" ".join(str(x) for x in (key, p.get("unit") or "", p.get("why") or "")))


def blind_digest_md(dg, rules):
    """digest_blind.md: the digest for the token-blind roles (review U N2/F6, review V V1).
    Built only from allow-listed parts: the BLIND_KEYS points (BLIND_FIELDS of each), a headline computed from them,
    and the alarms and flags whose key is one of them. Nothing else of the digest is read, so nothing else can leak.
    Every line is then checked against the token_talk word list as a second net; the count withheld is printed,
    never the lines."""
    rx = tt_regex(rules)
    kp = {k: {f: (r or {}).get(f) for f in BLIND_FIELDS} for k, r in (dg.get("kpis") or {}).items()
          if blind_keep(k, r, rx)}
    al = {k: a for k, a in (dg.get("alarms") or {}).items()
          if isinstance(a, dict) and ":" in str(k) and str(k).split(":", 1)[1] in kp}
    fl = [f for f in dg.get("flags") or [] if isinstance(f, dict) and f.get("key") in kp]

    def g(k):
        r = kp.get(k) or {}
        return "%s%s" % (fmt(r.get("v")), "" if r.get("m") == "MEASURED" else " (%s)" % (r.get("m") or "absent"))
    opened = [a for a in al.values() if a.get("state") == "OPEN"]
    hl = ["disk free / %s GB, C: %s GB, D: %s GB, scratch %s GB, pool %s clones %s GB oldest %s h" % (
              g("disk.root_free_gb"), g("disk.c_free_gb"), g("disk.d_free_gb"), g("disk.scratch_total_gb"),
              g("disk.pool_clones"), g("disk.pool_gb"), g("disk.pool_oldest_h")),
          "load here %s (5 min), machines over their load line %s" % (g("disk.load5_here"), g(LOAD_KEY)),
          st_headline(g),
          "%d flag(s), %d alarm(s) open, %d pending" % (
              len(fl), len(opened), len([a for a in al.values() if a.get("state") == "PENDING"]))]
    L = ["# Ops watch, health digest %s (an allow-list of health series; account readings are Operations')"
         % dg.get("at"), "", " | ".join(hl), ""]
    body = []
    if al:
        body.append("## Alarms")
        for k, a in sorted(al.items()):
            body.append("- %s %s since %s%s" % (a.get("state"), k, a.get("since"),
                                                " item %s" % a["item"] if a.get("item") else ""))
        body.append("")
    if fl:
        body.append("## Open flags")
        for f in fl:
            body.append("- %s %s [%s] %s (open since %s)" % (f.get("rule", "?") + ("/" + f["tag"] if f.get("tag") else ""),
                                                             f["key"], f.get("window"), str(f.get("detail")),
                                                             f.get("since", "now")))
        body.append("")
    fam = None
    for k in sorted(kp):
        r = kp[k]
        f = k.split(".", 1)[0]
        if f != fam:
            fam = f
            body += ["## " + f, "key | now | class | mark | d24h | d7d", "---|---|---|---|---|---"]
        body.append("%s | %s | %s | %s | %s | %s" % (
            k.split(".", 1)[1], fmt(r["v"]) + (" " + r["unit"] if r.get("unit") and len(r["unit"]) < 40 else ""),
            r.get("class") or "",
            r["m"] if r["m"] == "MEASURED" else "%s: %s" % (r["m"], (r.get("why") or "")[:90]),
            fmt(r["d24"]), fmt(r["d7"])))
    out = [x for x in L + body if not rx.search(x)]
    withheld = len(L) + len(body) - len(out)
    if withheld:
        out.append("(%d line(s) withheld: they named an account reading)" % withheld)
    return "\n".join(out) + "\n"


def write_text_atomic(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# ======================================================================================================= run
class Busy(RuntimeError):
    pass


def _locked(fn):
    """One pass at a time (the timer and a hand run): two passes would append the series twice and could file one
    alarm twice. A second pass does not wait; it says so and exits clean (a failed unit would alarm on itself)."""
    def wrap(*a, **k):
        import fcntl
        ops_dir().mkdir(parents=True, exist_ok=True)
        with open(ops_dir() / "run.lock", "w") as lk:
            try:
                fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Busy("another ops_watch pass holds %s" % (ops_dir() / "run.lock"))
            return fn(*a, **k)
    wrap.__name__ = fn.__name__
    wrap.__doc__ = fn.__doc__
    return wrap


LAST_MEASURED_RETIRE_DAYS = 365     # a key unmeasured this long is retired from last_measured.json (never "gone" forever)


def _obj(x):
    """A state file's body, or {} when it is torn or the wrong shape."""
    return x if isinstance(x, dict) else {}


def dead_targets(rules, points):
    """-> a bad_rule flag per target whose alarm cannot fire, read on a full pass. A literal key no reading carries (its
    collector ran) is dead. A wildcard counts instances (disk.load5_<machine>): none this pass is not a
    dead rule, so only a wildcard on a family no collector reports is."""
    out = []
    for t in good_targets(rules):
        fam = t["key"].split(".")[0]
        if any(c in t["key"] for c in "*?["):
            if fam not in COLLECTORS and not any(k.split(".")[0] == fam for k in points):
                out.append({"rule": "bad_rule", "key": "rules.target." + t["key"], "value": None, "window": "now",
                            "detail": "target %s names a family no collector reports: its alarm cannot fire" % t["key"]})
        elif fam + "._collector" not in points and not any(fnmatch.fnmatchcase(k, t["key"]) for k in points):
            out.append({"rule": "bad_rule", "key": "rules.target." + t["key"], "value": None, "window": "now",
                        "detail": "target %s matches no reading: its alarm cannot fire" % t["key"]})
    return out


def counts_as_measured(p):
    """A MEASURED point with a value. NaN is not one: no rule can read it, so it must not refresh a key's last reading."""
    return isinstance(p, dict) and p.get("m") == "MEASURED" and p.get("v") is not None and p.get("v") == p.get("v")


def carry_last_measured(lastm, saved, points, now):
    """-> (lastm for andon, saved for disk). `lastm` is read from the loaded series (series_days), so a key
    UNMEASURED longer than that loses its last MEASURED and its 'silent' flag. `saved` (last_measured.json) outlives the
    series: it fills the gap for keys this pass still reports (a key not reported stays the 'gone' rule's, from the
    series only, so a retired key is not 'gone' forever) and drops keys older than LAST_MEASURED_RETIRE_DAYS."""
    saved = {k: t for k, t in (saved if isinstance(saved, dict) else {}).items()
             if isinstance(t, (int, float)) and finite(t) and t <= now + 300}
    merged = dict(lastm)
    for k in points:
        if k not in merged and k in saved:
            merged[k] = saved[k]
    keep = dict(saved)
    keep.update(lastm)
    for k, p in points.items():
        if counts_as_measured(p):      # a state string too, as run() reads the series
            keep[k] = now
    keep = {k: t for k, t in keep.items() if now - t <= LAST_MEASURED_RETIRE_DAYS * DAY}
    return merged, keep


OLD_TIMER = "rm-ops-watch.timer"     # the clock the metronome's sense phase replaces (metronome_phases.json owns)
SENSE_PHASE = "sense"
EXIT_FENCED = 3
COMPOSE_MAX_AGE_S = 1000.0   # the FLOOR of the carry bound; compose_max_age_s() derives the real one from the round robin
METRONOME_PHASES = HERE / "systemd" / "metronome_phases.json"
METRONOME_TIMER = HERE / "systemd" / "rm-metronome.timer"
METRONOME_SENSE_TIMER = HERE / "systemd" / "rm-metronome-sense.timer"     # runs the sense phase when it is apart
COMPOSE_NEEDS_FLOW = ("testing",)   # collectors that read the flow collector's ctx (closes, open_ids): flow joins them
COMPOSE_ALARM_FAMILY = "flow"  # a compose pass files alarms only when it measures this family (its ctx: the ledger ids)


def compose_round_bound_s(phases=None, timer=None, n_families=None, sense_timer=None):
    """-> (seconds, why): the longest a healthy family can wait between its own sense passes while the metronome's
    round robin keeps turning, from the phase table and the timer, never a typed number. A pass whose families overrun
    is followed by one retry beat per family (metronome fam_retry) before the round moves on, so the worst turn of
    per_beat families costs 1 + per_beat beats; a beat starts the timer's OnUnitInactiveSec (+ AccuracySec) after the
    last one ENDED, and a beat lasts at most budget_s. A typed 1000 s (~1.5 rounds at 60 s beats, no retries) was
    under the measured round: plan read 18:38:14Z then 19:00:35Z (1341 s, 5 overruns in 16 beats), so plan.blind read
    1 on a healthy source three times in a day (RELAPSE_PLAN_FIX_DIED_TWICE). A beat that defers sense outright is not
    counted: that is a stalled phase, the metronome's own critical max_ok_age_s. (None, why) when either file does not read."""
    try:
        tab = json.loads(Path(phases or METRONOME_PHASES).read_text(encoding="utf-8"))
        sense = tab["phases"][SENSE_PHASE]
        per = int(sense["per_beat"])
        apart = bool(sense.get("apart"))
        # apart (its own unit): the gap is its own timer's, and a kill is no longer a normal turn (the limit is a hang
        # guard), so no retry beats are counted. pass_s is the longest real pass: the hang guard is 10 times that, and a
        # healthy round read off the hang guard would carry a dead family for 4 h
        budget = float(sense.get("pass_s") or sense["limit_s"]) + float(sense["cleanup_s"]) if apart else float(tab["budget_s"])
        timer = (sense_timer or METRONOME_SENSE_TIMER) if apart else timer
        unit = {"ms": 0.001, "s": 1, "sec": 1, "min": 60, "m": 60, "h": 3600}
        tmr = {}
        for line in Path(timer or METRONOME_TIMER).read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(ms|sec|s|min|m|h)?\s*", v)
            if m:
                tmr[k.strip()] = float(m.group(1)) * unit[m.group(2) or "s"]
        gap = tmr["OnUnitInactiveSec"] + tmr.get("AccuracySec", 0.0)
        n = int(n_families if n_families is not None else len(FAMILIES))
        if per < 1 or n < 1 or not (gap > 0 and budget > 0):
            raise ValueError("per_beat %s, families %s, gap %s, budget %s" % (per, n, gap, budget))
    except (OSError, ValueError, KeyError, TypeError) as e:
        return None, "the round robin's bound does not read: %s: %s" % (type(e).__name__, str(e))
    if apart:
        beats = math.ceil(n / per)
        return beats * (gap + budget), "%d sense passes (%d families, %d a pass, apart) x %.0f s" % (
            beats, n, per, gap + budget)
    beats = math.ceil(n / per) * (1 + per)
    return beats * (gap + budget), "%d beats (%d families, %d a beat, each turn overrun and retried) x %.0f s" % (
        beats, n, per, gap + budget)


def compose_max_age_s(rules):
    """-> (seconds, sick flag or None): how old a carried family may be before it reads UNMEASURED, and so before its
    .blind target alarms. Never under the round robin's worst round (compose_round_bound_s): a rule may raise it, not
    lower it. A bound that does not read falls to COMPOSE_MAX_AGE_S, said aloud as a flag."""
    try:
        ruled = float(rules.get("compose_max_age_s", COMPOSE_MAX_AGE_S))
    except (TypeError, ValueError):
        ruled = COMPOSE_MAX_AGE_S
    bound, why = compose_round_bound_s()
    if bound is None:
        return ruled, {"rule": "compose_bound", "key": "compose.max_age_s", "value": None, "window": "now",
                       "detail": "carried families age out at %.0f s, maybe inside one round: %s" % (ruled, why)}
    return max(ruled, bound), None


class Fenced(RuntimeError):
    """The metronome generation this pass acts for is no longer the live one: it publishes nothing more."""


def observed_at(p):
    """The epoch a carried point was observed at (compose passes), or None for this pass's own reading."""
    o = (p.get("x") or {}).get("observed_at") if isinstance(p, dict) and isinstance(p.get("x"), dict) else None
    if not o:
        return None
    try:
        t = epoch(o)
    except (TypeError, ValueError, OverflowError):
        return None
    return t if is_num(t) else None


def carry_family(fam, recs, now, max_age, cause=None):
    """The points of family `fam`'s last series record, for a compose pass that did not measure it this beat: each
    carries observed_at (its record's time). None recorded, or older than max_age, reads UNMEASURED, never as now;
    `cause` (blind_families' kill note) is then said in each point's why."""
    recs = [r for r in recs if isinstance(r, dict) and is_num(r.get("t")) and r["t"] <= now + 300
            and isinstance(r.get("points"), dict)]
    last = recs[-1] if recs else None
    if last and now - last["t"] <= max_age:
        out = {}
        for k, p in last["points"].items():
            if isinstance(p, dict):
                p = dict(p)
                p["x"] = dict(p.get("x") or {}, observed_at=last.get("at") or iso(last["t"]))
            out[k] = p
        return out
    why = ("last measured %s, %.0f min ago: older than the round robin allows (%d min)" % (
        last.get("at") or iso(last["t"]), (now - last["t"]) / 60, max_age / 60) if last else
        "not measured yet: the round robin has not reached it")
    if cause:
        why += "; " + cause
    out = {k: U(why, p.get("unit") if isinstance(p, dict) else None) for k, p in (last or {}).get("points", {}).items()
           if not k.endswith("._collector")}
    out["%s._collector" % fam] = U(why)
    return out


SENSE_KILLS = "sense_kills.jsonl"     # one line per sense pass killed at its limit (on_sense_term)
BLIND_KEY = "sense.families_blind"
_STAGE = {"stage": "start", "t0": None, "families": []}     # what a killed pass was doing (on_sense_term)


def sense_stage(what):
    _STAGE["stage"] = what


def on_sense_term(signum, frame):
    """SIGTERM from the metronome at the sense limit: say which families and which stage it cut, then exit 143. Before
    this a killed pass left nothing (its log was empty), so 87 of 136 kills in 3 h could not be told apart."""
    t0 = _STAGE.get("t0") or time.time()
    try:
        with open(ops_dir() / SENSE_KILLS, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "at": iso(time.time()), "families": _STAGE.get("families") or [],
                                "stage": _STAGE.get("stage"), "seconds": round(time.time() - t0, 2),
                                "gen": os.environ.get("METRONOME_GEN")}, sort_keys=True) + "\n")
    except OSError:
        pass        # the age of the family's series still makes it blind; only the stage is lost
    os._exit(143)


def sense_kills():
    """-> the recent kill lines (oldest first); [] when none was ever written. An unreadable tail reads as none: the
    blind count stands on the series' ages alone, and only its cause loses the kills."""
    p = ops_dir() / SENSE_KILLS
    try:
        return tail_json_lines(p, chunk=1 << 18)
    except OSError:
        return []


def blind_families(prev, now, max_age, kills, measured=(), unreadable=()):
    """-> {family: cause} for each family (ORDER) whose newest series record is older than max_age, or which has none in
    the series window; a family measured by this pass is never blind, nor one whose series could not be read
    (`unreadable`: its age is unknown, blind_point says so). The cause names its age and the sense passes on it
    killed since it last read (sense_kills), with the stage of the last one."""
    out = {}
    for fam in ORDER:
        if fam in measured or fam in unreadable:
            continue
        ts = [r["t"] for r in prev.get(fam) or [] if isinstance(r, dict) and is_num(r.get("t")) and r["t"] <= now + 300]
        last = max(ts) if ts else None
        if last is not None and now - last <= max_age:
            continue
        ks = [k for k in kills if isinstance(k, dict) and fam in (k.get("families") or [])
              and is_num(k.get("t")) and (last is None or k["t"] > last)]
        age = ("unread %.0f min" % ((now - last) / 60)) if last is not None else "no record in the series window"
        kill = ("; %d sense pass%s on it killed at the limit since, the last in %s after %s s" % (
            len(ks), "" if len(ks) == 1 else "es", ks[-1].get("stage"), ks[-1].get("seconds"))) if ks else \
            "; no kill recorded since (the round robin has not reached it, or its pass died without SIGTERM)"
        out[fam] = age + kill
    return out


def blind_point(blind, max_age, unreadable=None):
    """The count of blind families; UNMEASURED when a family's series could not be read (`unreadable` {family: why}):
    that family's age is unknown, so no count of the rest is the whole answer."""
    cause = "; ".join("%s %s" % (f, c) for f, c in sorted(blind.items()))
    if unreadable:
        return U("the series of %d famil%s could not be read, so its age is unknown: %s; among the rest, %d blind%s" % (
            len(unreadable), "y" if len(unreadable) == 1 else "ies",
            "; ".join("%s %s" % (f, w) for f, w in sorted(unreadable.items())), len(blind),
            (" (%s)" % cause) if cause else ""), "families unread past the round robin's bound")
    return M(len(blind), "families unread past the round robin's bound", names=",".join(sorted(blind)) or None,
             cause=cause or None, bound_s=round(max_age))


@_locked
def run(now=None, rules=None, filer=None, families=None, compose=False, still_owner=None):
    """One pass. `families` limits it to those collectors. With `compose` (the metronome's sense phase, a family or two
    a beat, round robin) every other family's last series record is carried in (carry_family), so the status, health
    verdict, digest and flags are a whole pass's; the alarms run, over that composite, only on the pass that measures
    COMPOSE_ALARM_FAMILY, about once a round, and files them in that pass; every other compose pass decides and files nothing.
    `still_owner(what)` (the metronome's ownership fence) is asked before the
    series are written, before the alarms and before the status: False raises Fenced."""
    def fence(what):
        if still_owner is not None and not still_owner(what):
            raise Fenced("fenced before %s" % what)
    compose = bool(compose and families)
    _STAGE.update(t0=time.time(), families=list(families or []), stage="start")
    if families and not compose:     # a sample, never the live reading: refused before anything is written or filed
        if filer is not None and filer is real_filer:
            raise PartialPass("a --family pass without --compose files no alarms: its readings are not a whole pass's")
        if live_store():
            raise PartialPass("a --family pass without --compose writes nothing into the live store %s (status.json, "
                              "series, alarms): set RM_OPS_WATCH_DIR to a scratch dir" % ops_dir())
    now = now or time.time()
    rules = rules or load_rules()
    if compose and COMPOSE_ALARM_FAMILY not in families and any(f in families for f in COMPOSE_NEEDS_FLOW):
        families = [COMPOSE_ALARM_FAMILY] + list(families)
    if compose and COMPOSE_ALARM_FAMILY not in families:
        # the alarm family unread past the bound: no alarm (the blind one included) could run, so this pass reads it
        fl = [r["t"] for r in read_series(COMPOSE_ALARM_FAMILY, now - rules.get("series_days", 8) * DAY)
              if is_num(r.get("t")) and r["t"] <= now + 300]
        if not fl or now - max(fl) > compose_max_age_s(rules)[0]:
            families = [COMPOSE_ALARM_FAMILY] + list(families)
    whole = not families or compose
    t0 = time.time()
    ctx = {}
    points = {}
    since = now - rules.get("series_days", 8) * DAY
    prev = {}
    sick = []
    unfit = []
    for fam in ORDER:
        if families and fam not in families:
            continue
        old = read_series(fam, since)
        prev[fam] = old
        ctx["last_record"] = old[-1] if old else {}
        sense_stage("collector %s" % fam)
        c0 = time.time()
        try:
            pts = COLLECTORS[fam](now, rules, ctx)
        except Exception as e:  # noqa: BLE001  an instrument that errors is UNMEASURED, never 0
            why = "collector error: %s: %s" % (type(e).__name__, str(e))
            last = old[-1]["points"] if old else {}
            pts = {k: U(why, p.get("unit") if isinstance(p, dict) else None) for k, p in last.items()
                   if not k.endswith("._collector")}
            if fam == "flow":      # these ledger points are known even before the first successful read
                for k in ("flow.closes_24h", "flow.verify_pass_24h", "flow.lapsed_leases"):
                    pts.setdefault(k, U(why))
            pts["%s._collector" % fam] = U(why)
        unfit += stamp_ranges(pts, rules)
        rec = {"schema": SCHEMA, "t": now, "at": iso(now), "family": fam, "points": pts,
               "collector_s": round(time.time() - c0, 2)}
        if fam == "production" and ctx.get("production_src_t"):
            rec["src_t"] = ctx["production_src_t"]
        dup = fam == "production" and old and old[-1].get("src_t") and old[-1].get("src_t") == rec.get("src_t")
        if not dup:
            fence("writing the %s series" % fam)
            try:
                append(fam, rec)
            except Exception as e:  # noqa: BLE001  the pass and the alarms outlive a series that cannot be written
                sick.append({"rule": "series_write", "key": "%s._series" % fam, "value": None, "window": "now",
                             "detail": "this pass's %s points were not kept: %s: %s" % (fam, type(e).__name__, str(e))})
            else:
                why = trim_series(fam, since - DAY)
                if why:     # the readings are kept; the next pass tries the trim again
                    print("ops_watch: the %s series was not trimmed: %s" % (fam, why), file=sys.stderr)
        points.update(pts)
    if compose:
        sense_stage("carry")
        max_age, bound_flag = compose_max_age_s(rules)
        if bound_flag:
            sick.append(bound_flag)
        unreadable = {}
        for fam in ORDER:
            if fam not in families:
                prev[fam] = read_series(fam, since)
                if fam in SERIES_FAULTS:
                    unreadable[fam] = SERIES_FAULTS[fam]
        blind = blind_families(prev, now, max_age, sense_kills(), measured=families, unreadable=unreadable)
        carried = {}
        for fam in ORDER:
            if fam in families:
                continue
            if fam in unreadable:       # could not look: never "not measured yet" nor "no record"
                carried.update({"%s._collector" % fam: U(unreadable[fam])})
                continue
            carried.update(carry_family(fam, prev[fam], now, max_age, cause=blind.get(fam)))
        points = dict(carried, **points)        # this pass's own readings win
        points[BLIND_KEY] = blind_point(blind, max_age, unreadable)
    elif whole:     # a whole pass measures every family: none is blind, and the target still has its reading
        points[BLIND_KEY] = blind_point({}, compose_max_age_s(rules)[0])
    for fam, key in (("seats", "seats.blind"), ("disk", "disk.scratch_outside_blind")):
        if (whole or fam in families) and not counts_as_measured(points.get(key)):
            # a carried family whose series could not be read: could not look, never a measured "not seen" that alarms
            # (OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC); the alarm opens only on a reading that was read
            unread = compose and fam not in families and SERIES_FAULTS.get(fam)
            points[key] = U(unread, "sources not seen") if unread else st_suppressed(points, fam)
            stamp_ranges(points, rules)
    hist, lastm = {}, {}
    for fam, recs in prev.items():
        recs = [r for r in recs if r["t"] <= now + 300]     # a future row would read as just measured, and hide silence
        hist.update(history(recs))
        for r in recs:      # any MEASURED point, a state string too: only the band and run rules need a number
            for k, p in (r.get("points") or {}).items():
                if counts_as_measured(p):
                    lastm[k] = max(r["t"], lastm.get(k, r["t"]))
    lm_path = ops_dir() / "last_measured.json"
    lm_saved = _obj(read_json(lm_path)).get("t")
    lm_bad = lm_path.exists() and not (isinstance(lm_saved, dict)
                                       and all(is_num(v) and finite(v) for v in lm_saved.values()))
    fresh = {k: p for k, p in points.items() if not observed_at(p)}     # carried points were measured when observed
    lastm, saved_lm = carry_last_measured(lastm, lm_saved, fresh, now)
    try:
        flags = andon(points, hist, lastm, rules, now) + sick
    except Exception as e:  # noqa: BLE001  no flags this pass, said aloud; the alarms still run
        flags = sick + [{"rule": "bad_rule", "key": "rules", "value": None, "window": "now",
                         "detail": "andon failed: %s: %s" % (type(e).__name__, str(e))}]
    if rules.get("_load_error"):
        flags.append({"rule": "bad_rule", "key": "rules.file", "value": None, "window": "now",
                      "detail": "the rules file cannot be read, last good copy in use: %s" % rules["_load_error"]})
    # a collector down longer than the series window has no old keys left to go silent: this flag is what still says so
    flags += [{"rule": "collector", "key": k, "value": None, "window": "now", "detail": str(p.get("why"))}
              for k, p in sorted(points.items()) if k.endswith("._collector") and isinstance(p, dict)
              and p.get("m") == "UNMEASURED"]
    flags += [{"rule": "bad_rule", "key": "rules.range." + k, "value": points[k].get("v"), "window": "now",
               "detail": "%s reads %s, which fits no class of the ranges block" % (k, fmt(points[k].get("v")))} for k in unfit]
    if whole:    # a key no collector reports would keep its alarm silent for good; a limited pass cannot tell
        for k in sorted(ranges_of(rules)):
            if k.split(".")[0] + "._collector" not in points and k not in points:
                flags.append({"rule": "bad_rule", "key": "rules.range." + k, "value": None, "window": "now",
                              "detail": "range %s matches no reading: it can report no class" % k})
        flags += dead_targets(rules, points)
    if lm_bad:      # not overwritten: the flag repeats until someone repairs or removes it, and silence flags are at stake
        flags.append({"rule": "bad_rule", "key": "last_measured", "value": None, "window": "now",
                      "detail": "last_measured.json is unreadable: long-silent keys may read as not silent; repair or delete it"})
    try:
        if not lm_bad:
            fence("last_measured")
            atomic_json(lm_path, {"t": saved_lm})
    except OSError as e:    # a full disk is what the alarms below are for: never let it stop them
        flags.append({"rule": "bad_rule", "key": "last_measured", "value": None, "window": "now",
                      "detail": "last_measured.json not written: %s" % str(e)})
    sense_stage("alarms")
    try:
        if compose and COMPOSE_ALARM_FAMILY not in families:
            # this pass is not the alarm pass: it reads the alarms the last one left, and files nothing
            alarms = _obj(read_json(ops_dir() / "alarms.json"))
        else:
            fence("the alarms")
            apts, afiler = points, filer
            if compose:
                ap = ops_dir() / "compose_alarm_pass.json"
                last_t = _obj(read_json(ap)).get("t")
                last_t = last_t if is_num(last_t) and last_t <= now else None
                # a carried reading counts once: one already seen by an earlier alarm pass holds (no clear, no file)
                apts = {k: p for k, p in points.items() if not observed_at(p) or last_t is None
                        or observed_at(p) > last_t}
                if filer:
                    def afiler(todo, conf, _f=filer):
                        fence("filing")
                        return _f(todo, conf)
            alarms = run_alarms(apts, rules, now, ctx.get("known_ids") or set(), afiler, ctx.get("open_ids"),
                                ctx.get("closes"), cause_tree=alarm_conf(rules).get("clone") if afiler else None,
                                fix_deployed=fix_deployed_from(ctx.get("closed_fixes")))
            if compose:
                atomic_json(ap, {"t": now, "at": iso(now)})
    except Fenced:
        raise
    except Exception as e:  # noqa: BLE001  the digest still goes out, and says the alarms did not run
        alarms = _obj(read_json(ops_dir() / "alarms.json"))
        flags.append({"rule": "bad_rule", "key": "alarms", "value": None, "window": "now",
                      "detail": "NO ALARM RAN this pass: %s: %s" % (type(e).__name__, str(e))})
    _conf = alarm_conf(rules)
    if not (_conf.get("clone") and _conf.get("parent")):
        flags.append({"rule": "bad_rule", "key": "rules.alarm", "value": None, "window": "now",
                      "detail": "NO ALARM CAN BE FILED: the rules name no alarm.clone or alarm.parent"})
    flags += [{"rule": "alarm_state", "key": aid, "value": None, "window": "now", "detail": a.get("error") or "unreadable"}
              for aid, a in sorted(alarms.items()) if isinstance(a, dict) and a.get("state") == "UNREADABLE"]
    old = _obj(read_json(ops_dir() / "flags.json")).get("flags")
    old_flags = {flag_id(f): f for f in (old if isinstance(old, list) else [])
                 if isinstance(f, dict) and "rule" in f and "key" in f}
    for f in flags:
        f["since"] = (old_flags.get(flag_id(f)) or {}).get("since") or iso(now)
    run_s = round(time.time() - t0, 1)
    sense_stage("status")
    fence("the status")
    atomic_json(ops_dir() / "flags.json", {"at": iso(now), "flags": flags})
    st = {"schema": SCHEMA, "at": iso(now), "t": now, "run_s": run_s, "points": points, "flags": flags, "alarms": alarms}
    if compose:     # `at` is this beat's; what each family's readings are as of is here
        obs = {}
        for k, p in points.items():
            o = observed_at(p)
            fam = k.split(".")[0]
            if o and (fam not in obs or (obs[fam] or 0) > o):
                obs[fam] = o
        st["measured"] = sorted(families)
        st["observed"] = {f: iso(t) for f, t in sorted(obs.items())}
        st["oldest_observed_at"] = iso(min(obs.values())) if obs else iso(now)
    atomic_json(ops_dir() / "status.json", st)
    # every key of this pass too, not only those with history: a new key's first sample counts (review night r1)
    hist_all = {k: hist.get(k, []) + ([(now, num(points[k]))] if points.get(k, {}).get("m") == "MEASURED"
                                      and not observed_at(points[k])
                                      and num(points[k]) is not None else []) for k in set(hist) | set(points)}
    dg = build_digest(points, hist_all, flags, alarms, now, run_s)
    atomic_json(ops_dir() / "digest.json", dg)
    try:
        full = digest_md(dg)
    except Exception as e:  # noqa: BLE001  the headline survives a row that cannot be rendered
        full = "# ops_watch digest failed to render\n\n%s: %s\n\n%s\n" % (type(e).__name__, str(e), dg.get("headline"))
    write_text_atomic(ops_dir() / "digest.md", full)
    try:
        blind = blind_digest_md(dg, rules)
    except Exception as e:  # noqa: BLE001  fail closed and aloud: never a stale digest, never an unfiltered one
        blind = "# ops_watch blind digest unavailable\n\n%s at %s: check token_talk in ops_watch_rules.json\n" % (
            type(e).__name__, iso(now))
    write_text_atomic(ops_dir() / "digest_blind.md", blind)
    return dg


@_locked
def backfill_production(now=None, rules=None):
    """Seed series/production.jsonl from rm-streams-collect' own history so the KPI bands have a baseline on day one.
    Only into an empty production series (never rewrites what is there); each record keeps its source time."""
    now = now or time.time()
    rules = rules or load_rules()
    if read_series("production", 0):
        return 0
    since = now - rules.get("series_days", 8) * DAY
    n = 0
    with open(streams_series(), encoding="utf-8") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            t = rec.get("t") if isinstance(rec, dict) else None
            if not isinstance(t, (int, float)) or epoch(t) is None or t < since:
                continue
            pts = {}
            for k, p in sorted((rec.get("measures") or {}).items()):
                if not isinstance(p, dict):
                    continue
                if p.get("m") == "MEASURED":
                    pts["production." + k] = {"v": p.get("v"), "m": "MEASURED"}
                else:
                    pts["production." + k] = soft_point(p)
            append("production", {"schema": SCHEMA, "t": t, "at": iso(t), "family": "production", "points": pts,
                                  "src_t": t, "backfill": "rm-streams-collect series.jsonl"})
            n += 1
    return n


def share_ledger_state():
    """Every read and fold of the ledger in this program (c_flow, c_roles, wrapup, incident_unowned) is answered from
    the machine's kept current state of that ledger, equal to a whole read and fold (ledger_index.current;
    design/specs/2026-12-12-ledger-current-state/boundary.md). RM_LEDGER_STATE=off reads as before."""
    import ops_ledger as pc
    pc.share_ledger_state()


def main(argv=None):
    share_ledger_state()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--file-alarms", action="store_true", help="file NEW alarm crossings as rimflow items")
    r.add_argument("--family", action="append", help="only these families (testing, and the metronome's sense phase)")
    r.add_argument("--compose", action="store_true",
                   help="with --family: carry every other family's last reading in, so the status is a whole pass's")
    r.add_argument("--metronome-gen", type=int, help="the metronome's ownership generation (its sense phase)")
    d = sub.add_parser("digest")
    d.add_argument("--blind", action="store_true", help="print digest_blind.md (the token-blind roles' digest)")
    sub.add_parser("backfill", help="seed an empty production series from rm-streams-collect' history")
    sub.add_parser("census", help="read the pool, stranded-clone and seat-dirt censuses into census.json (rm-ops-census.timer)")
    wq = sub.add_parser("whea-quiet", help="exit 0 when no drive WHEA event in --hours, 1 when one, 2 when blind")
    wq.add_argument("--hours", type=int, default=WHEA_QUIET_HOURS)
    ln = sub.add_parser("lint", help="refuse a ranges block with a metric short of owner, class, age, ack or why")
    ln.add_argument("--rules", help="the rules file, default the shipped one")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        if a.family and not a.compose and a.file_alarms:
            print("ops_watch: REFUSED: --family without --compose files no alarms (STATUS_FIX_HALF_PASS_ATE_THE_SLOT)")
            return 2
        import metronome
        if a.metronome_gen is None and a.file_alarms:
            owner = metronome.owner_of(OLD_TIMER)
            if owner:
                print("ops_watch: the metronome's %s phase owns %s; a run without --metronome-gen files nothing: "
                      "run it without --file-alarms" % (owner, OLD_TIMER))
                return 0
        still_owner = None
        if a.metronome_gen is not None:
            mdir = metronome.state_dir(os.environ.get("METRONOME_DIR"))

            def still_owner(what):
                ok, why = metronome.may_act(mdir, SENSE_PHASE, a.metronome_gen)
                if not ok:
                    print("ops_watch: fenced before %s: %s" % (what, why))
                return ok
            if not still_owner("the pass"):
                return EXIT_FENCED
        old_term = signal.signal(signal.SIGTERM, on_sense_term) if a.compose else None
        try:
            dg = run(filer=real_filer if a.file_alarms else None, families=a.family, compose=a.compose,
                     still_owner=still_owner)
        except Busy as e:
            print("skipped: %s" % e)
            return 0
        except Fenced as e:
            print("ops_watch: %s" % e)
            return EXIT_FENCED
        except PartialPass as e:
            print("ops_watch: REFUSED: %s" % e)
            return 2
        finally:
            if old_term is not None:
                signal.signal(signal.SIGTERM, old_term)     # an in-process caller (a selftest) gets its own back
        print(dg["headline"])
        return 0
    if a.cmd == "whea-quiet":
        rc, line = whea_quiet(time.time(), a.hours)
        print(line)
        return rc
    if a.cmd == "lint":
        problems = ranges_problems(json.loads(Path(a.rules or rules_path()).read_text(encoding="utf-8")))
        print("\n".join("REFUSED: " + p for p in problems) or "ranges clean")
        return 1 if problems else 0
    if a.cmd == "census":
        rec = run_census()
        print("census: %d part(s) read in %s s%s" % (len([k for k in CENSUS_PARTS if k in rec]), rec["took_s"],
                                                      ("; failed: " + "; ".join("%s %s" % kv for kv in sorted(rec["errors"].items())))
                                                      if rec["errors"] else ""))
        return 0
    if a.cmd == "backfill":
        print("production records backfilled: %d" % backfill_production())
        return 0
    if a.cmd == "digest":
        p = ops_dir() / ("digest_blind.md" if a.blind else "digest.md")
        print(p.read_text(encoding="utf-8") if p.exists() else "no digest yet: run ops_watch.py run")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
