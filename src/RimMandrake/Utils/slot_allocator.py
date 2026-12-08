#!/usr/bin/env python3
"""slot_allocator.py: how many helpers each seat may run now, from the measured token pace (SLOT_ALLOCATOR_BUILD_RULES_FILE).

Owner, 2026-10-26 ~13:30 PDT: "We should make this a semi-automated process going forward, so I don't have to stare at
it and guess." 13:05 (relayed): "If you already built the capability, please use it to determine the number of Foundry
and Bench agents yourself. My 5 was a guess."

Design: design/RimMandrake/operating_modes_2026-10-26.md §1.1-1.5 (three dials, hysteresis) and §9 (the measured fit).
Every number is in slot_rules.json beside this file; this code holds none of them.

  slot_allocator.py now [--json] [--write] [--seat S]   one line: mode, N per seat, why (--write: allocation.json)
  slot_allocator.py set --n N [--seat S] [--mode M] (--owner-said "<his words>" | --per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM
      --why "<the Conductor's instruction>") [--hours H]
                                                         his word holds until the burn account's weekly reset
  slot_allocator.py clear                               drop his word

HOW N IS SET, in order (each step can only lower what the previous one allowed, except his word):
  1. Token mode from P, the pace ratio of the account these seats burn (`burn_account`, default the account this
     machine's own login uses): P = % of the week left / (days to reset x 100/7). DARK / ALMOST_OUT / CRUISE / BURN /
     SWEEP with the entry and leave lines of §1.1. Stepping DOWN is immediate; stepping UP needs the line held
     cross_hold_h and the mode at least min_mode_min old. A weekly reset ends ALMOST_OUT at once.
  2. Total fit (R8): mean helpers running over the last window_h x sustainable %/h / measured %/h. The measured %/h is
     the slope of account_usage's series when it has slope_min_points over slope_min_span_h; otherwise messages sent from
     THIS machine over the window / msgs_per_pct (the 13:05 hand calibration). Raised by at most raise_step per check.
  3. Split: Maturation gets the machine total in v3. The legacy share rule gives Maturation floor(total x share),
     BENCH the rest. No lower N applies because he is present (owner, 2026-10-26:
     "No, just adjust later to make up for any additional spend I incur").
  4. Overage: helper-hours run above that N (his `set` word, or interactive work) are recorded as owed in the state.
     Once his word has lapsed and he is not in a window, the allocator lowers N by ceil(owed / hours left before the
     burn account's reset, less finish_margin_h), BENCH never below bench_floor, and credits every helper-hour left unused
     until the debt is 0. A weekly reset forgives what is left.
  5. His word (`set --owner-said`) replaces any of that. The 5-hour brake (session over 90% used) is 0 for everyone,
     even over his word: the account would refuse the calls anyway.
A rule never fires on an UNMEASURED input: a blind meter holds the previous mode, or 2 helpers if there is none.
Spare accounts are named as a recommendation; this file never switches an account.

SESSION CAP (Conductor session mode, `session_week_pct_cap` in rimflow/dispatcher_schedule.json, role Conductor): the
BENCH sitting is stamped by this allocator, in allocation.json state["sitting"] = {start, start_left, last_active,
reset_at}. A sitting starts at his first typed message in the BENCH window after >= sitting_idle_h (2 h) with none (the
newest such message is read each check, so the stamp lands within one 15-min check of it); start_left is the burn
account's week_pct_left as the allocator reads it then. A change of burn account or a weekly reset mid-sitting re-bases the stamp (stamp carries account, reset_at, carried
drop, last_left): the drop already spent is banked, never a difference across two meters; unmeasured = hold. While the sitting is live
(his last BENCH message < 2 h ago) and start_left - week_pct_left >= the cap, BENCH helper allocation is 0 ("session cap
reached: X% of the week this sitting"). An unmeasured reading never allows more: BENCH holds the last measured BENCH count
(never above the computed one) and the why says UNMEASURED. His `set --owner-said` word stands over it. The Conductor
never measures tokens itself; the spawn hook reading allocation.json is what refuses.

Files (program-read, so scratch): $RM_STREAMS_DIR (default D:\\ClaudeWork\\rimmandrake\\streams) allocation.json
(the latest decision and its hysteresis state) and slot_override.json (his word). The 15-min writer is
ops_core/streams.py collect (rm-streams-collect.timer); the spawn hook is .claude/hooks/block_agent_over_slots.py.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import glob
import json
import math
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

_SETTINGS_MODULE = str(Path(__file__).resolve().parents[1] / "rimflow")
if _SETTINGS_MODULE not in sys.path:
    sys.path.insert(0, _SETTINGS_MODULE)
from settings_source import settings_path  # noqa: E402

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

RULES = Path(os.environ.get("RM_SLOT_RULES", HERE / "slot_rules.json"))
_DEFAULT_RULES = (HERE / "slot_rules.json").resolve()
_SLOT_SOURCE = "src/RimMandrake/Utils/slot_rules.json"
TZ = ZoneInfo("America/Los_Angeles")
HOUR = 3600.0
# The Maturation Pipeline's machine-wide share. Its helpers run in their own sessions under role_runs.
BUILDER = "MATURATION"
SEAT_PROJECT = {"BENCH": "-home-mandrake-rm-bench"}
CHUNK = 1 << 20


def streams_dir() -> Path:
    return Path(os.environ.get("RM_STREAMS_DIR", "/mnt/d/ClaudeWork/rimmandrake/streams"))


def projects_dir() -> Path:
    return Path(os.environ.get("RM_SLOT_PROJECTS", os.path.expanduser("~/.claude/projects")))


def owner_ledger() -> Path:
    data = Path(os.environ.get("RM_STREAMS_BENCH", "/home/mandrake/rm/bench"))
    return Path(os.environ.get("RM_SLOT_OWNER_LEDGER", data / "infrastructure/state/ledger/events/OWNER.jsonl"))


def load_rules(path=None) -> dict:
    env_rules = os.environ.get("RM_SLOT_RULES")
    p = Path(path) if path is not None else (Path(env_rules) if env_rules else Path(RULES))
    raw = json.loads(Path(settings_path(p)).read_text(encoding="utf-8"))
    if p.resolve() == _DEFAULT_RULES:
        import control_settings as S
        raw = S.overlay_step("slot-allocator", raw, source=_SLOT_SOURCE)
    return raw


def iso_z(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def iso_local(t: float) -> str:
    return datetime.fromtimestamp(t, TZ).isoformat(timespec="seconds")


def epoch(s):
    if s is None or s == "":
        return None
    if isinstance(s, (int, float)):
        return float(s)
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


# ------------------------------------------------------------------------------------------------ transcript readers
def _records_backward(path, stop_before=None, max_bytes=64 * CHUNK):
    """Yield parsed records from the END of a jsonl, newest first; stop once a record is older than stop_before."""
    try:
        f = open(path, "rb")
    except OSError:
        return
    with f:
        f.seek(0, 2)
        pos, buf, read = f.tell(), b"", 0
        while pos > 0 and read < max_bytes:
            step = min(CHUNK, pos)
            pos -= step
            f.seek(pos)
            buf = f.read(step) + buf
            read += step
            lines = buf.split(b"\n")
            buf = lines[0] if pos > 0 else b""
            for raw in reversed(lines[1:] if pos > 0 else lines):
                if not raw.strip():
                    continue
                try:
                    rec = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(rec, dict):
                    continue
                yield rec
                t = epoch(rec.get("timestamp"))
                if stop_before is not None and t is not None and t < stop_before:
                    return


def helper_state(path, now, rules):
    """(running?, reason) for one subagent transcript. The stale_agents.py test (Lodestar): FINISHED = the last
    assistant record ends end_turn with no tool_use pending and nothing user-side after it: finished at once, no quiet
    wait. Anything ambiguous is running until the live window passes."""
    h = rules["helpers"]
    try:
        age = now - os.path.getmtime(path)
    except OSError:
        return False, "gone"
    if age > h["live_window_s"]:
        return False, f"silent {age / 60:.0f} min (past the 600 s kill)"
    stop, user_after, pending_tool = None, False, False
    for rec in _records_backward(path, max_bytes=2 * CHUNK):
        msg = rec.get("message")
        if isinstance(msg, dict) and msg.get("role") == "assistant" and rec.get("type") == "assistant":
            stop = msg.get("stop_reason") or "none"
            c = msg.get("content")
            pending_tool = isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_use" for x in c)
            break
        a = rec.get("attachment") if rec.get("type") == "attachment" else None
        if rec.get("type") == "user" or (isinstance(a, dict) and a.get("type") == "queued_command"):
            # a follow-up delivered after its end exists only as a queued_command attachment, and it runs on it
            user_after = True
    if stop is None:
        return True, "no assistant record yet"
    if user_after:
        return True, "work resumed after its last answer"
    if stop == "end_turn" and not pending_tool:
        return False, "ended"
    return True, f"last record {stop}" + (" with a tool call pending" if pending_tool else "")


def running_helpers(project_paths, now, rules):
    out = []
    for proj in project_paths:
        for p in glob.glob(os.path.join(str(proj), "*", "subagents", "agent-*.jsonl")):
            try:
                if now - os.path.getmtime(p) > rules["helpers"]["live_window_s"]:
                    continue
            except OSError:
                continue
            run, why = helper_state(p, now, rules)
            if run:
                out.append({"id": os.path.basename(p)[len("agent-"):-len(".jsonl")], "why": why, "path": p})
    return out


def _first_ts(path):
    try:
        with open(path, "rb") as f:
            for _ in range(50):
                raw = f.readline()
                if not raw:
                    break
                try:
                    t = epoch(json.loads(raw).get("timestamp"))
                except (ValueError, AttributeError):
                    continue
                if t:
                    return t
    except OSError:
        pass
    return None


def mean_helpers(project_paths, now, window_s, gap_s=600.0, rules=None):
    """Mean subagents running over [now-window, now], integrated over helper_spans: a resumed transcript's idle gap is
    not running time (first record to last write read one helper writing at each end of 6 h as 1.0;
    MEAN_HELPERS_COUNTS_IDLE_GAPS_AS_RUNNING)."""
    lo = now - window_s
    spans = helper_spans(project_paths, now, window_s, gap_s, rules)
    return sum(max(0.0, min(b, now) - max(a, lo)) for a, b in spans) / window_s


def helper_spans(project_paths, now, window_s, gap_s=600.0, rules=None):
    """[[start, end], ...]: when each subagent was actually writing in the last window_s. A transcript is cut into runs
    at every silence longer than gap_s (a resumed transcript's idle gap is not running time); the last run ends at the
    last write when that is within gap_s of its last record; a helper running right now (rules given) runs to `now`,
    so the tail between its last write and this check is not lost to the next interval."""
    lo, out = now - window_s, []
    for proj in project_paths:
        for p in glob.glob(os.path.join(str(proj), "*", "subagents", "agent-*.jsonl")):
            try:
                end = os.path.getmtime(p)
            except OSError:
                continue
            if end < lo:
                continue
            ts = sorted(t for t in (epoch(r.get("timestamp")) for r in _records_backward(p, stop_before=lo - gap_s)) if t)
            if not ts:
                out.append([_first_ts(p) or end, end])
                continue
            runs = [[ts[0], ts[0]]]
            for t in ts[1:]:
                if t - runs[-1][1] > gap_s:
                    runs.append([t, t])
                else:
                    runs[-1][1] = t
            if 0 <= end - runs[-1][1] <= gap_s:
                runs[-1][1] = end
                if rules is not None and helper_state(p, now, rules)[0]:
                    runs[-1][1] = max(end, now)
            out.extend(r for r in runs if r[1] >= lo)
    return out


def span_segments(spans, lo, hi, allowed):
    """[(length_h, helper-h above `allowed`, helper-h below it), ...] in time order over [lo, hi]."""
    cuts = sorted({lo, hi} | {t for a, b in spans for t in (a, b) if lo < t < hi})
    out = []
    for x, y in zip(cuts, cuts[1:]):
        n = sum(1 for a, b in spans if a <= x and b >= y)
        out.append(((y - x) / HOUR, max(0, n - allowed) * (y - x) / HOUR, max(0, allowed - n) * (y - x) / HOUR))
    return out


def span_excess_h(spans, lo, hi, allowed):
    """(helper-h above `allowed`, helper-h below it) integrated over [lo, hi] from the spans' start/stop edges."""
    seg = span_segments(spans, lo, hi, allowed)
    return sum(g[1] for g in seg), sum(g[2] for g in seg)


def messages_in_window(root, now, window_s):
    """API messages (distinct assistant message ids) written by any Claude session on this machine in the window."""
    lo, ids = now - window_s, set()
    files = glob.glob(os.path.join(str(root), "*", "*.jsonl")) + glob.glob(os.path.join(str(root), "*", "*", "subagents", "*.jsonl"))
    for p in files:
        try:
            if os.path.getmtime(p) < lo:
                continue
        except OSError:
            continue
        for rec in _records_backward(p, stop_before=lo):
            msg = rec.get("message")
            if rec.get("type") != "assistant" or not isinstance(msg, dict):
                continue
            t = epoch(rec.get("timestamp"))
            if t is not None and t >= lo and msg.get("id"):
                ids.add(msg["id"])
    return len(ids)


def _queued_prompt(rec):
    """A message he typed WHILE a turn ran lands ONLY as {type: attachment, attachment: {type: queued_command,
    commandMode: prompt, origin, prompt}} (440 of 444 never echoed as a user record, MEASURED 2026-10-29; lesson
    20261029T205957Z): -> a user-shaped record, or None. Mirrors seat_restart._queued_as_user (this module stays
    import-free of rimflow)."""
    a = rec.get("attachment") if rec.get("type") == "attachment" else None
    if not isinstance(a, dict) or a.get("type") != "queued_command" or a.get("commandMode") != "prompt":
        return None
    pr = a.get("prompt")
    out = {"type": "user", "timestamp": rec.get("timestamp") or a.get("timestamp"), "isSidechain": rec.get("isSidechain"),
           "message": {"role": "user", "content": pr if isinstance(pr, (str, list)) else ""}, "queued_command": True}
    if isinstance(a.get("origin"), dict):
        out["origin"] = a["origin"]
    return out


def _is_owner_text(rec):
    rec = _queued_prompt(rec) or rec
    if rec.get("type") != "user" or rec.get("isSidechain") or rec.get("isMeta"):
        return False
    origin = rec.get("origin")
    if isinstance(origin, dict) and origin.get("kind"):
        return origin.get("kind") == "human"
    c = (rec.get("message") or {}).get("content")
    if isinstance(c, list):
        if any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
            return False
        c = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    txt = str(c or "").strip()
    return bool(txt) and not txt.startswith("<") and not txt.startswith("Caveat")


def owner_last_window(project_paths, now, horizon_s=6 * HOUR):
    """Epoch of his newest typed message in any seat window (top-level transcripts only), or None in the horizon."""
    best, lo = None, now - horizon_s
    for proj in project_paths:
        for p in glob.glob(os.path.join(str(proj), "*.jsonl")):
            try:
                if os.path.getmtime(p) < lo:
                    continue
            except OSError:
                continue
            for rec in _records_backward(p, stop_before=lo):
                if _is_owner_text(rec):
                    t = epoch(rec.get("timestamp"))
                    if t and t >= lo:
                        best = t if best is None else max(best, t)
                    break
    return best


def owner_window_times(project_paths, now, horizon_s=6 * HOUR):
    """Epochs of EVERY typed message of his in the horizon (top-level transcripts), oldest first. The sitting needs
    them all: two messages between checks can bridge what the newest alone shows as an idle gap (review night S8)."""
    out, lo = [], now - horizon_s
    for proj in project_paths:
        for p in glob.glob(os.path.join(str(proj), "*.jsonl")):
            try:
                if os.path.getmtime(p) < lo:
                    continue
            except OSError:
                continue
            for rec in _records_backward(p, stop_before=lo):
                if _is_owner_text(rec):
                    t = epoch(rec.get("timestamp"))
                    if t and t >= lo:
                        out.append(t)
    return sorted(out)


def owner_last_card(path, now):
    best = None
    for rec in _records_backward(path, max_bytes=CHUNK):
        if rec.get("byCard"):
            t = epoch(rec.get("ts"))
            if t:
                best = t if best is None else max(best, t)
                break
    return best


# ------------------------------------------------------------------------------------------------ meter readers
def _au_dir():
    return Path(os.environ.get("RM_ACCOUNT_USAGE_DIR", "/mnt/d/ClaudeWork/rimmandrake/account_usage"))


def meter_now(now):
    import account_usage as AU
    return AU.read_now(now)


def machine():
    if os.environ.get("RM_SLOT_MACHINE"):
        return os.environ["RM_SLOT_MACHINE"]
    import account_usage as AU
    return AU.machine_name()


def live_login_name():
    """The account this machine is logged into now (account_live, the one reader); None when it cannot be read."""
    import account_live as AL
    return AL.name_of(AL.read())


_ASK = object()


def pick_burn_account(accounts, rules, here, login=_ASK):
    """login = claude-account's live login for this machine (None: unreadable); asked here when not passed."""
    want = rules.get("burn_account") or "auto"
    if want != "auto":
        return want, "pinned in slot_rules.json"
    live = [a for a in accounts.values() if (a.get("machine") or "").lower() == here.lower()
            and a.get("source") == "MEASURED"]
    if live:
        name = live_login_name() if login is _ASK else login
        for a in live:
            if name and a.get("account") == name:
                return name, f"this machine's ({here}) live login (claude-account says {name})"
        if name:
            # claude-account answered, and its login has no MEASURED reading here yet (right after a switch): UNKNOWN,
            # never paced on the previous account's quota (RIMMANDRAKE_FIX_SLOT_ALLOCATOR_OVERRIDE_AND_BURN_PICK
            # finding 1, the Conductor's option (b), 2026-11-18); the blind-meter hold applies until it is read
            return None, (f"this machine's ({here}) live login {name} (claude-account says so) has no MEASURED "
                          f"reading here yet: UNKNOWN until the meter reads it")
        # claude-account unreadable: newest reading, an exact tie is not a
        # reason to prefer the first key, so a 'live login' method wins it, then the dict order is the last resort
        a = max(live, key=lambda r: (epoch(r.get("measured_at")) or 0, "live login" in str(r.get("method") or "")))
        return a["account"], f"this machine's ({here}) newest reading (claude-account live login unavailable)"
    return None, f"no MEASURED reading from this machine ({here})"


def same_reset(a, b):
    """Two reset_at readings name the same weekly reset: within RESET_TOL_S (review U F9: account_usage's series
    carries 16:00 and 15:59, 15:00 and 15:00:00 for one week). None is not comparable -> False."""
    a, b = epoch(a), epoch(b)
    return a is not None and b is not None and abs(a - b) <= RESET_TOL_S


GRANT_DROP_PCT = 2.0  # a fall in week_pct_used larger than this (points) is a quota grant, not meter wobble


def slope(account, resets_at, now, rules):
    """(%/h, points, span_h) from account_usage's series for this account and week, or (None, n, span)."""
    fit = rules["fit"]
    lo = now - fit["window_h"] * HOUR
    pts = {}
    for rec in _records_backward(_au_dir() / "series.jsonl", max_bytes=4 * CHUNK):
        t = epoch(rec.get("ts"))
        if t is not None and t < lo - HOUR:
            break
        if rec.get("account") != account or rec.get("source") != "MEASURED" or rec.get("week_pct_used") is None:
            continue
        if resets_at and not same_reset(rec.get("week_resets_at"), resets_at):
            continue
        m = epoch(rec.get("measured_at"))
        if m is not None and m >= lo:
            pts[m] = float(rec["week_pct_used"])
    # used only rises within a week: a drop past the meter's wobble is a mid-week grant (2026-11-17: 99 -> 73), and a
    # fit across it reads negative, clamped to a false 0. Fit only the readings after the last drop.
    xs = sorted(pts)
    cut = max((i for i in range(1, len(xs)) if pts[xs[i]] < pts[xs[i - 1]] - GRANT_DROP_PCT), default=0)
    pts = {x: pts[x] for x in xs[cut:]}
    n = len(pts)
    if n < 2:
        return None, n, 0.0
    xs = sorted(pts)
    span = (xs[-1] - xs[0]) / HOUR
    if n < fit["slope_min_points"] or span < fit["slope_min_span_h"]:
        return None, n, span
    mx = sum(xs) / n
    my = sum(pts.values()) / n
    den = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (pts[x] - my) for x in xs) / den if den else 0.0
    return max(b * HOUR, 0.0), n, span


def latest_streams(now):
    rec = None
    for rec in _records_backward(streams_dir() / "series.jsonl", max_bytes=4 * CHUNK):
        break
    if not rec or now - (rec.get("t") or 0) > 2 * HOUR:
        return None, None
    ms = rec.get("measures") or {}
    v = lambda k: (ms.get(k) or {}).get("v") if (ms.get(k) or {}).get("m") == "MEASURED" else None  # noqa: E731
    return v("A1"), v("D1")


SITTING_IDLE_H = 2.0
# review U F9: one account's reset_at jitters by about a minute between readings (series.jsonl: 16:00 x70 vs 15:59
# x5, 13:00 vs 12:59); a weekly reset moves it by days. Within this many seconds it is the same reset.
RESET_TOL_S = 600


def session_cap_pct():
    """The Conductor's session_week_pct_cap from dispatcher_schedule.json (RM_DISPATCHER_SCHEDULE overrides the path)."""
    p = settings_path(Path(os.environ.get("RM_DISPATCHER_SCHEDULE") or HERE.parent / "rimflow" / "dispatcher_schedule.json"))
    try:
        for r in json.loads(p.read_text(encoding="utf-8")).get("roles") or []:
            if r.get("name") == "Conductor" and isinstance(r.get("session_week_pct_cap"), (int, float)):
                return float(r["session_week_pct_cap"])
    except (OSError, ValueError):
        pass
    return None


def sitting_step(inp, state, now):
    """Pure: (sitting stamp or None, live?, drop %-points or None, measured?) from inputs and the previous stamp.
    A reset_at within RESET_TOL_S of the stamp's is the same reset (jitter, review U F9). Across a real weekly reset
    the drop already measured is carried into the new week: conservative, it over-counts the sitting (review U N8)."""
    sit = dict(state.get("sitting") or {}) or None
    w = inp.get("owner_window_t")
    measured = inp.get("source") == "MEASURED" and isinstance(inp.get("week_pct_left"), (int, float))
    left = inp.get("week_pct_left") if measured else None
    reset = epoch(inp.get("week_resets_at"))
    acct = inp.get("account")
    # every message of his since the stamp, oldest first: one between checks can bridge what the newest alone
    # shows as an idle gap (review night S8); without the list, the newest message is all there is
    ws = sorted(t for t in (inp.get("owner_window_ts") or []) if isinstance(t, (int, float)))
    if w is not None and (not ws or w > ws[-1]):
        ws.append(w)
    for t in ws:
        if sit is not None and t <= (sit.get("last_active") or 0):
            continue
        if sit is None or t - (sit.get("last_active") or 0) > SITTING_IDLE_H * HOUR:
            sit = {"start": t, "start_left": left, "last_active": t, "reset_at": inp.get("week_resets_at"),
                   "account": acct, "carried": 0.0, "last_left": left}
        else:
            sit["last_active"] = t
    if sit is None:
        return None, False, None, measured
    # F9: a different burn account or a new weekly reset mid-sitting makes start_left a reading of another meter.
    # Re-base: bank the drop already spent on the old meter, start counting from the new one. Only on a measured
    # reading; until then the drop is unknown (hold), never zero.
    sit.setdefault("carried", 0.0)
    old_acct, old_reset = sit.get("account"), epoch(sit.get("reset_at"))
    changed = bool((acct and old_acct and acct != old_acct)
                   or (reset and old_reset and not same_reset(reset, old_reset)))
    if not changed and sit.get("start_left") is None and left is not None:
        # first reading of the SAME meter the sitting began on: the base. On another meter it is not (the old
        # meter's spend was never measured), so it is left for the re-base below to hold as unknown.
        sit["start_left"] = left
        sit.setdefault("last_left", left)
    if changed and left is not None:
        if sit.get("start_left") is None or sit.get("carried") is None:
            sit["carried"] = None  # the old meter's spend was never measured: unknown, held
        elif sit.get("last_left") is not None:
            sit["carried"] = float(sit["carried"]) + max(0.0, sit["start_left"] - sit["last_left"])
        # else: a legacy stamp with no last_left: a fresh base, carried as it was (review U F9, LOW)
        sit["start_left"], sit["account"], sit["reset_at"] = left, acct, inp.get("week_resets_at")
    elif not changed:
        if acct and not old_acct:
            sit["account"] = acct
        if reset and not old_reset:
            sit["reset_at"] = inp.get("week_resets_at")
    if left is not None:
        sit["last_left"] = left
    live = now - (sit.get("last_active") or 0) <= SITTING_IDLE_H * HOUR
    if changed and left is None:
        drop = None
    elif left is None or sit.get("start_left") is None or sit.get("carried", 0.0) is None:
        drop = None
    else:
        drop = sit.get("carried", 0.0) + sit["start_left"] - left
    return sit, live, drop, measured


def read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def ops_dir() -> Path:
    return Path(os.environ.get("RM_OPS_WATCH_DIR", "/mnt/d/ClaudeWork/rimmandrake/ops_watch"))


def _finite(v):
    """A real finite number as float, else None (bools, strings, NaN, inf and ints too big for a float all fail)."""
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (OverflowError, ValueError):
        return None
    return f if math.isfinite(f) else None


def ops_inputs(now, rules):
    """The ops watch's last pass (ops_watch.py status.json), cut to what the allocator acts on. A point counts only
    when MEASURED; a status older than ops.stale_min is reported and ignored (no brake from an old reading)."""
    o = rules.get("ops") or {}
    st = read_json(ops_dir() / "status.json")
    t = st.get("t") if isinstance(st, dict) else None
    t = _finite(t)
    if t is None:
        return {"ok": False, "why": f"no ops watch status with a time ({ops_dir() / 'status.json'})"}
    age = (now - t) / 60.0
    if age < -5:
        return {"ok": False, "why": f"ops watch status is stamped {-age:.0f} min in the future (clock skew?)",
                "age_min": round(age, 1)}
    if not age <= o.get("stale_min", 45):
        return {"ok": False, "why": f"ops watch status is {age:.0f} min old (the metronome's sense phase stopped?)",
                "age_min": round(age, 1)}
    pts = st.get("points") or {}

    pts = pts if isinstance(pts, dict) else {}

    def mv(k, marks=("MEASURED",), numeric=True):
        # a malformed point is ignored, never a crash in decide() and never a brake
        p = pts.get(k)
        if not isinstance(p, dict) or p.get("m") not in marks:
            return None
        v = p.get("v")
        if not numeric:
            return v if isinstance(v, str) else None
        return _finite(v)
    return {"ok": True, "age_min": round(age, 1), "root_free_gb": mv("disk.root_free_gb"),
            "codex_runway": mv("codex.runway", ("MEASURED", "ESTIMATE")), "codex_used_pct": mv("codex.week_used_pct"),
            "steve_state": mv("steve.state", numeric=False),
            "steve_unowned_stall_min": mv("steve.unowned_stall_min"), "steve_invalid_streak": mv("steve.invalid_streak"),
            "alarms_open": sorted(k for k, a in (st.get("alarms") if isinstance(st.get("alarms"), dict) else {}).items()
                                  if isinstance(a, dict) and a.get("state") in ("OPEN", "PENDING"))}


def codex_use(now):
    """-> (OK | LINE | UNMEASURED, the plan's one line): may our work send Codex a job, by the account plan's answer on
    its last timed reading (`./acct can-use codex`). One rule, two readers: this allocator's advice line and
    codex_advice's gate."""
    try:
        import account_plan as AP
        rc, line = AP.meter_answer("codex", now)
    except Exception as e:  # noqa: BLE001
        return "UNMEASURED", "COULD NOT LOOK: %s: %s" % (type(e).__name__, e)
    return {AP.OK: "OK", AP.NO: "LINE"}.get(rc, "UNMEASURED"), line


def _ops(inp, rules, total, why):
    """-> (total, advice). The disk brake caps the total (applied before the owner's word, which still wins);
    Codex and the Steve lane are advice lines only: this allocator places Claude helpers, not Codex or testq work."""
    o = rules.get("ops") or {}
    ops = inp.get("ops")
    adv = {"disk": "UNMEASURED", "codex": "UNMEASURED", "steve_lane": "UNMEASURED"}
    if not ops:
        return total, adv
    if not ops.get("ok"):
        why.append("ops watch: " + ops.get("why", "unreadable") + " -- no disk brake, no Codex/Steve advice")
        return total, adv
    free = ops.get("root_free_gb")
    if free is not None:
        adv["disk"] = "OK"
        if free < o["disk_brake_free_gb"]:
            adv["disk"] = "BRAKE"
            if total > o["disk_brake_total"]:
                why.append(f"disk brake: {free:.0f} GB free on / (< {o['disk_brake_free_gb']} GB, the DISK_LOW line) "
                           f"-> total {total} capped at {o['disk_brake_total']}")
                total = o["disk_brake_total"]
            else:
                why.append(f"disk brake: {free:.0f} GB free on / (< {o['disk_brake_free_gb']} GB); total already "
                           f"{total}")
    cu = inp.get("codex_use")
    if isinstance(cu, (list, tuple)) and len(cu) == 2 and cu[0] in ("OK", "LINE"):
        adv["codex"] = cu[0]
        if cu[0] == "LINE":
            why.append(f"Codex is at its leave line: no GPT/Codex job is sent ({cu[1]})")
    stall, inv = ops.get("steve_unowned_stall_min"), ops.get("steve_invalid_streak")
    if stall is not None or inv is not None:
        adv["steve_lane"] = "OK"
        if (stall or 0) > o["steve_stall_min"]:
            adv["steve_lane"] = "STALLED"
        elif (inv or 0) >= o["steve_invalid_streak"]:
            adv["steve_lane"] = "INVALID_STREAK"
        if adv["steve_lane"] != "OK":
            why.append(f"Steve lane {adv['steve_lane']} (stall {stall} min, INVALID streak {inv}): do not start a "
                       f"helper whose item waits on a testq run")
    return total, adv


def gather(now=None, rules=None, model=None):
    """model = the model the helpers being allocated run (alias or id), or None: the account's level is then the LOWER
    of its all-models weekly limit and that model's own (account_usage.week_left_for; `week_limit` names which).
    None reads the all-models limit only, as before. Every per-model limit is carried as LEFT in `model_weeks_left`."""
    import account_usage as AU
    now = now or time.time()
    rules = rules or load_rules()
    root = projects_dir()
    seat_paths = {s: root / SEAT_PROJECT[s] for s in rules["seats"] if s in SEAT_PROJECT}
    inp = {"source": "UNMEASURED", "account": None, "week_pct_left": None, "week_pct_used": None,
           "hours_to_week_reset": None, "week_resets_at": None, "session_pct_used": None, "spare": []}
    try:
        meter = meter_now(now).get("accounts") or {}
        here = machine()
        login = live_login_name() if (rules.get("burn_account") or "auto") == "auto" else None
        acc, how = pick_burn_account(meter, rules, here, login)
        inp["account_how"], inp["live_login"] = how, login
        inp.update(plan_inputs(meter, acc, now))
        inp["burn_mode"] = burn_mode_input()
        inp["codex_use"] = codex_use(now)
        a = meter.get(acc) if acc else None
        if a:
            inp.update(account=acc, source=a.get("source") if not a.get("stale") else "STALE",
                       week_pct_left=a.get("week_pct_left"), week_pct_used=a.get("week_pct_used"),
                       hours_to_week_reset=a.get("hours_to_week_reset"), week_resets_at=a.get("week_resets_at"),
                       session_pct_used=a.get("session_pct_used") if a.get("session_pct_left") is not None else None,
                       measured_at=a.get("measured_at"))
            inp["model_weeks_left"] = {k: w.get("pct_left") for k, w in (a.get("model_weeks") or {}).items()}
            lv, lim, lh = AU.week_left_for(a, model)
            inp["week_limit"] = lim
            if lim != "all models":
                inp.update(week_pct_left=lv, week_pct_used=round(100 - lv, 1), hours_to_week_reset=lh,
                           week_resets_at=(a.get("model_weeks") or {})[lim].get("resets_at"))
        for name, o in meter.items():
            if (name == acc or o.get("week_pct_left") is None or o.get("stale")
                    or o.get("source") not in ("MEASURED", "ESTIMATE")):
                continue  # a stale poll (account_usage keeps source MEASURED, flags stale) offers nothing
            ol, olim, oh = AU.week_left_for(o, model)
            inp["spare"].append({"account": name, "pct_left": ol, "pct_used": round(100 - ol, 1) if olim != "all models"
                                 else o.get("week_pct_used"), "limit": olim,
                                 "hours_to_reset": oh, "resets_at": o.get("week_resets_at") if olim == "all models"
                                 else (o.get("model_weeks") or {})[olim].get("resets_at"),
                                 "source": o.get("source")})
    except Exception as e:  # noqa: BLE001
        inp["meter_error"] = f"{type(e).__name__}: {e}"
    fit = rules["fit"]
    win = fit["window_h"] * HOUR
    inp["rate_pct_per_h"], inp["rate_src"] = None, None
    if inp["account"] and inp["source"] == "MEASURED":
        r, n, span = slope(inp["account"], inp["week_resets_at"], now, rules)
        if r is not None:
            inp["rate_pct_per_h"], inp["rate_src"] = round(r, 3), f"meter slope, {n} readings over {span:.1f} h"
        else:
            msgs = messages_in_window(root, now, win)
            inp["msgs_window"] = msgs
            if msgs:
                inp["rate_pct_per_h"] = round(msgs / fit["msgs_per_pct"] / fit["window_h"], 3)
                inp["rate_src"] = (f"{msgs} messages from this machine in {fit['window_h']} h / {fit['msgs_per_pct']} per % "
                                   f"(meter has {n} readings over {span:.1f} h, too few for a slope)")
    inp["mean_helpers"] = round(mean_helpers(list(seat_paths.values()), now, win, rules["helpers"]["live_window_s"], rules), 2)
    # an unreadable transcript directory is "unavailable" (None), never a measured zero helpers
    inp["helper_spans"] = {s: (helper_spans([p], now, rules["overage"]["max_accrual_dt_h"] * HOUR,
                                           rules["helpers"]["live_window_s"], rules)
                               if os.path.isdir(p) and os.access(p, os.R_OK | os.X_OK) else None) for s, p in seat_paths.items()}
    inp["helpers_running"] = {s: (len(running_helpers([p], now, rules)) if os.path.isdir(p) and os.access(p, os.R_OK | os.X_OK)
                                  else None) for s, p in seat_paths.items()}
    w = owner_last_window(list(seat_paths.values()), now)
    inp["owner_window_min"] = None if w is None else round((now - w) / 60, 1)
    bw = owner_last_window([seat_paths["BENCH"]], now, SITTING_IDLE_H * HOUR * 3) if "BENCH" in seat_paths else None
    inp["owner_window_t"] = bw
    inp["owner_window_ts"] = (owner_window_times([seat_paths["BENCH"]], now, SITTING_IDLE_H * HOUR * 3)
                              if "BENCH" in seat_paths else [])
    inp["session_cap_pct"] = session_cap_pct()
    c = owner_last_card(owner_ledger(), now)
    inp["owner_card_min"] = None if c is None else round((now - c) / 60, 1)
    inp["A1"], inp["D1"] = latest_streams(now)
    ov = read_json(streams_dir() / "slot_override.json")
    inp["override"] = ov if isinstance(ov, dict) else None
    try:
        inp["ops"] = ops_inputs(now, rules)
    except Exception as e:  # noqa: BLE001
        inp["ops"] = {"ok": False, "why": f"{type(e).__name__}: {e}"}
    return inp


# ------------------------------------------------------------------------------------------------ the rules
def pace(inp):
    left, h = inp.get("week_pct_left"), inp.get("hours_to_week_reset")
    if left is None or h is None:
        return None
    rate = _pool_rate(inp)
    if rate is not None:
        # the account plan paces the whole pool (card 2026-10-28: "Pace the whole pool BECAUSE it spreads
        # out the human review time"): P is the rate the plan still needs, in the same units (1.0 = 100% per 7 d)
        return rate * 168 / 100
    days = max(h, 1.0) / 24
    return left / (days * 100 / 7)


def _pool_rate(inp):
    pl = inp.get("pool")
    r = pl.get("rate_pct_h") if isinstance(pl, dict) else None
    return float(r) if isinstance(r, (int, float)) and math.isfinite(r) and r >= 0 else None


PLAN_NOTICE_FRESH_S = 20 * 60  # the account plan's pass writes every 5 min: an older notice means its timer stopped


def _plan_notice_live(pn, now):
    if not isinstance(pn, dict) or pn.get("state") not in ("soft", "stop"):
        return None
    at = epoch(pn.get("at"))
    # a brake fails safe: a notice up to 5 min in the future (a clock step) still brakes
    return pn if at is not None and -300 <= now - at <= PLAN_NOTICE_FRESH_S else None


# budget: danger=a Burn Mode record that outlived its pass (the plan's timer stopped) raises the pace for a reset that
# budget: has passed; evidence=the pass writes it every 5 min, so 20 min is four missed passes; ends no work: an old
# budget: record raises nothing
BURN_MODE_FRESH_S = 20 * 60


def burn_mode_input(path=None):
    """-> the account plan's published Burn Mode (account_plan.publish_state writes burn_mode.json each pass;
    `./acct burn-mode` prints it), or None when there is none or it cannot be read. None is could not look: it raises
    nothing."""
    try:
        import account_plan as AP
        d = read_json(Path(path) if path else AP.plan_dir() / "burn_mode.json")
    except Exception:  # noqa: BLE001  an unreadable plan folder never stops the allocator
        return None
    return d if isinstance(d, dict) else None


def burn_target(inp, now):
    """-> (the target burn in points of a week an hour, None) while Burn Mode is on for the burn account and a raise
    is allowed, else (None, why not; '' when Burn Mode is not on for it). The record must be under BURN_MODE_FRESH_S
    old. The pace is raised TO this figure, never past it (decide's fit)."""
    bm = inp.get("burn_mode")
    if not isinstance(bm, dict):
        return None, ""
    row = (bm.get("accounts") or {}).get(inp.get("account")) if isinstance(bm.get("accounts"), dict) else None
    if not isinstance(row, dict) or row.get("state") != "on":
        return None, ""
    at = epoch(bm.get("at"))
    if at is None or not -300 <= now - at <= BURN_MODE_FRESH_S:
        return None, "Burn Mode record is %s old: no raise" % ("of no known time" if at is None else
                                                              "%.0f min" % ((now - at) / 60))
    t = row.get("target_burn_pct_h")
    if not (isinstance(t, (int, float)) and not isinstance(t, bool) and math.isfinite(t) and t > 0):
        return None, "Burn Mode names no target burn: no raise"
    if bm.get("raise_ok") is not True:
        return None, "Burn Mode is on for %s, but no raise is allowed (%s)" % (
            inp.get("account"), bm.get("load_why") or "raise_ok is not true")
    return float(t), None


def plan_inputs(meter, live, now):
    """-> {pool, plan_notice} from the account plan (./acct; account_plan.pool_pace on the rules of its timed pass,
    plan_in_force; the pass writes the notice), both None while a HOLD file is present (the actuator is paused: the
    allocator paces as before) or when the plan is unreadable. A notice older than PLAN_NOTICE_FRESH_S (the timer
    stopped) is ignored by _plan_notice_live. live: unused (the pool is the whole fleet's)."""
    out = {"pool": None, "plan_notice": None}
    try:
        import account_plan as AP
        d = AP.notice_dir()
        if (d / "HOLD").exists():
            return out
        plan, why = AP.plan_in_force()
        if plan is None:
            raise LookupError(why)
        out["plan_source"] = "the account plan, rev %s" % plan.get("rev") + ("" if why is None else " (%s)" % why)
        out["pool"] = AP.pool_pace(plan, {"now": now, "rows": meter, "switches": None})
        pn = read_json(d / "notice.json")
        out["plan_notice"] = pn if isinstance(pn, dict) else None
    except Exception as e:  # noqa: BLE001  a broken plan never stops the allocator: it paces as before
        out["plan_error"] = f"{type(e).__name__}: {e}"
    return out


def _token(inp, state, rules, now, P):
    tk = rules["token"]
    prev, since = state.get("token_mode"), state.get("since") or now
    pending = state.get("pending") or None
    measured = inp.get("source") == "MEASURED"
    h, used = inp.get("hours_to_week_reset"), inp.get("week_pct_used")
    reset_changed = bool(state.get("reset_at") and inp.get("week_resets_at")
                         and not same_reset(epoch(state["reset_at"]), epoch(inp["week_resets_at"])))  # jitter: same reset
    # the dial's hysteresis belongs to one burn account: another account's meter starts it fresh (review night S9)
    acct_changed = bool(state.get("account") and inp.get("account") and state["account"] != inp["account"])
    if reset_changed or acct_changed:
        prev, pending = None, None
    if used is not None and used >= tk["DARK"]["enter_pct_used_ge"]:
        return "DARK", None, since if prev == "DARK" else now
    burn_line = (measured and P > tk["BURN"]["enter_p_gt"] and h is not None and h < tk["BURN"]["enter_reset_h_lt"]
                 and h >= tk["BURN"]["leave_reset_h_lt"])  # never enter BURN already inside its own exit window
    age = now - since

    def hold(to, hold_h):
        p = pending if pending and pending.get("to") == to else {"to": to, "since": now}
        if now - p["since"] >= hold_h * HOUR and age >= tk["min_mode_min"] * 60:
            return to, None, now
        return prev, p, since

    if prev in (None, "DARK"):
        return ("ALMOST_OUT" if P < tk["ALMOST_OUT"]["enter_p_lt"] else "CRUISE"), ({"to": "BURN", "since": now} if burn_line else None), now
    if prev == "ALMOST_OUT":
        if P > tk["ALMOST_OUT"]["leave_p_gt"]:
            return hold("CRUISE", tk["ALMOST_OUT"]["leave_hold_h"])
        return prev, None, since
    if prev == "CRUISE":
        if P < tk["ALMOST_OUT"]["enter_p_lt"]:
            return "ALMOST_OUT", None, now
        if burn_line:
            return hold("BURN", tk["cross_hold_h"])
        return prev, None, since
    if prev == "BURN":
        if P < tk["ALMOST_OUT"]["enter_p_lt"]:
            return "ALMOST_OUT", None, now
        if P < tk["BURN"]["leave_p_lt"] or (h is not None and h < tk["BURN"]["leave_reset_h_lt"]):
            return "SWEEP", None, now
        return prev, None, since
    if prev == "SWEEP":
        if P < tk["ALMOST_OUT"]["enter_p_lt"]:
            return "ALMOST_OUT", None, now
        if age >= tk["SWEEP"]["hold_h"] * HOUR:
            return "CRUISE", None, now
        return prev, None, since
    return "CRUISE", None, now


def _queue(inp, state, rules):
    a1, d1 = inp.get("A1"), inp.get("D1")
    q = rules["queue"]
    if a1 is None and d1 is None:
        if state.get("queue_mode") == "PAYDOWN":
            return "PAYDOWN", "queues unmeasured (no streams record in 2 h): holding PAYDOWN, no leave line observed"
        return "UNMEASURED", "queues unmeasured (no streams record in 2 h)"
    enter = (a1 is not None and a1 > q["paydown_enter"]["A1_gt"]) or (d1 is not None and d1 >= q["paydown_enter"]["D1_ge"])
    if enter:
        return "PAYDOWN", f"A1 {a1}, D1 {d1} over 3 d"
    if state.get("queue_mode") == "PAYDOWN":
        # leaving PAYDOWN needs both counts seen under their lines: an unmeasured count holds it
        leave = (a1 is not None and a1 < q["paydown_leave"]["A1_lt"]) and (d1 is not None and d1 < q["paydown_leave"]["D1_lt"])
        if not leave:
            return "PAYDOWN", f"A1 {a1}, D1 {d1}: not yet under the leave lines"
    return "CLEAR", f"A1 {a1}, D1 {d1}"


def _presence(inp, rules):
    pr = rules["presence"]
    w, c = inp.get("owner_window_min"), inp.get("owner_card_min")
    if w is not None and w < pr["afk_min"]:
        return "BENCH", f"he wrote in a window {w:.0f} min ago"
    near = [x for x in (w, c) if x is not None]
    if not near or min(near) >= pr["afk_min"]:
        return "AFK", "No response for %d mins, assuming AFK" % pr["afk_min"]
    return "PHONE", (f"last window message {w:.0f} min ago" if w is not None else "no window message") + \
        (f", last card {c:.0f} min ago" if c is not None else "")


def _num(v, default):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


def _count(v, default):
    """A non-negative whole seat count from a hand-editable file, else `default`."""
    n = _num(v, None)
    return default if n is None else max(0, int(n))


def _override_live(ov, now):
    if not isinstance(ov, dict) or not ov.get("ownerSaid"):
        return None
    until = epoch(ov.get("until"))
    if until is not None and until <= now:
        return None
    su = ov.get("seat_until")
    if isinstance(su, dict) and isinstance(ov.get("seats"), dict):
        # each seat's word lapses at its own time (SLOT_SET_WORDS_KEEP_OWN_SEAT_TIME); the file's until is the latest
        live = {k: v for k, v in ov["seats"].items() if epoch(su.get(k)) is None or epoch(su.get(k)) > now}
        if not live and ov.get("n") is None and not ov.get("mode"):
            return None
        if live != ov["seats"]:
            ov = dict(ov, seats=live)
            ssa = ov.get("seat_set_at") if isinstance(ov.get("seat_set_at"), dict) else {}
            at = [ssa.get(k) for k in live if epoch(ssa.get(k)) is not None]
            if at and len(at) == len(live):
                ov["set_at"] = max(at, key=epoch)   # the kept words' own time, not the lapsed one's
    return ov


def _overage(inp, state, rules, now, base, per, ov, presence, why, blind=False):
    """Record helper-hours run above the computed N (base) as owed; once his word has lapsed and he has left, lower `per`
    in place so the debt is repaid before the burn account's reset. Returns the record shown on the Pacing tile."""
    cfg = rules["overage"]
    owed = float(state.get("overage_h") or 0.0)
    last = state.get("overage_t")
    dt = 0.0 if last is None else max(0.0, min(now - float(last), cfg["max_accrual_dt_h"] * HOUR)) / HOUR
    forgiven = 0.0
    # a blind (STALE/UNMEASURED) reading's reset is not evidence of a rollover: decide() does not adopt it either (S16)
    prev_reset, new_reset = epoch(state.get("reset_at")), (None if blind else epoch(inp.get("week_resets_at")))
    # the meter names a later week and the persisted reset is due, within the meter's own jitter (S15: 15:59 vs 16:00)
    reset_seen = (prev_reset is not None and prev_reset <= now + RESET_TOL_S and new_reset is not None
                  and new_reset > prev_reset and not same_reset(prev_reset, new_reset))
    # the part of `owed` accrued after prev_reset passed while the meter could not yet name the new reset (S14): it is
    # the new week's debt and survives the forgiveness
    post = float(state.get("overage_post_h") or 0.0)
    post_dt = 0.0
    if last is not None and prev_reset is not None and prev_reset <= now:
        post_dt = min(dt, max(0.0, now - max(float(last), prev_reset)) / HOUR)
    if reset_seen and last is not None and float(last) < prev_reset:
        dt = post_dt  # the old week's part is the old week's debt, forgiven below (S13)
    if owed > 0 and reset_seen:
        keep = min(owed, post)
        forgiven, owed = owed - keep, keep
        if forgiven > 0:
            why.append(f"weekly reset: {forgiven:.1f} helper-h of overage forgiven")
    run = inp.get("helpers_running")
    run = run if isinstance(run, dict) else {}
    blind = sorted(s for s, v in run.items() if v is None)
    if blind:
        why.append(f"helper count unavailable for {', '.join(blind)}: no overage credited this check")
    # the elapsed interval ran under the allowance published at its start, not the one computed now (review night
    # S11: a mode drop must not charge helpers that complied with the previous N)
    allowed = state.get("overage_base") if isinstance(state.get("overage_base"), dict) else base
    over = sum(max(0, run[s] - allowed.get(s, 0)) for s in run if run[s] is not None)
    under = sum(max(0, allowed.get(s, 0) - run.get(s, 0)) for s in allowed) if run and not blind else 0
    # measured helper-hours over the elapsed interval (start/stop edges of every subagent), not one snapshot scaled by dt
    sp = inp.get("helper_spans")
    segs = [(dt, over * dt, under * dt)]  # the snapshot is one segment
    post_over = None  # over-allowance helper-h that fell after the persisted reset passed (None -> pro rata)
    spanned = [s for s in run if isinstance(sp, dict) and isinstance(sp.get(s), list)] if run and not blind else []
    if spanned and dt > 0:
        lo = now - dt * HOUR
        # a seat whose spans are unreadable keeps its snapshot count for the whole interval; the others are integrated
        flat = [s for s in run if s not in spanned]
        flat_o = sum(max(0, run[s] - allowed.get(s, 0)) for s in flat)
        flat_u = sum(max(0, allowed.get(s, 0) - run[s]) for s in flat)
        extra = sum(allowed[s] for s in allowed if s not in run)
        # every seat's spans cut the interval differently: integrate on the union of the cuts
        cuts = sorted({lo, now} | {t for s in spanned for a, b in sp[s] for t in (a, b) if lo < t < now})
        segs, post_over = [], 0.0
        for x, y in zip(cuts, cuts[1:]):
            o, u = float(flat_o), float(flat_u)
            for s in spanned:
                n = sum(1 for a, b in sp[s] if a <= x and b >= y)
                o += max(0, n - allowed.get(s, 0))
                u += max(0, allowed.get(s, 0) - n)
            u += extra
            segs.append(((y - x) / HOUR, o * (y - x) / HOUR, u * (y - x) / HOUR))
            if prev_reset is not None and y > prev_reset:
                post_over += o * (y - max(x, prev_reset)) / HOUR
    over_h = sum(g[1] for g in segs)
    under_h = sum(g[2] for g in segs)
    paying_now = ov is None and presence != "BENCH"
    # payback only for time that was payback time at BOTH ends of the interval: his word or his presence may have
    # changed part-way, and the check cannot see when (legacy state without the flag: the present reading)
    prev_paying = state.get("overage_paying")
    credit_ok = paying_now and (True if prev_paying is None else bool(prev_paying))
    credited = 0.0
    for _len, o, u in segs:  # in time order: idle earlier cannot cancel excess that came later
        owed += o
        if credit_ok and owed > 0:
            c = min(owed, u)
            credited += c
            owed -= c
    owed = round(max(0.0, owed), 4)
    if post_over is None:
        post_over = over_h * post_dt / dt if dt > 0 else 0.0
    post = 0.0 if reset_seen else min(owed, post + post_over)
    rec = {"owed_h": owed, "post_reset_h": round(post, 4),"paying": bool(paying_now and owed > 0), "cut": 0, "accrued_h": round(over_h, 4),
           "credited_h": round(credited, 4), "forgiven_h": round(forgiven, 4), "deadline_h": None, "eta_h": None, "plan": ""}
    if owed <= 0:
        return rec
    h = inp.get("hours_to_week_reset")
    window = max((h - cfg["finish_margin_h"]) if h is not None else cfg["default_window_h"], cfg["min_window_h"])
    rec["deadline_h"] = round(window, 2)
    if not paying_now:
        rec["plan"] = (f"owes {owed:.1f} helper-h; payback starts when " + ("his word lapses" if ov else "he leaves the window")
                       + f", to finish within {window:.0f} h (before the reset)")
        why.append(rec["plan"])
        return rec
    want = int(math.ceil(owed / window))
    cut = 0
    for seat, floor in (("BENCH", cfg["bench_floor"]), (BUILDER, 0)):
        if seat in per and cut < want:
            take = min(want - cut, max(0, per[seat] - floor))
            per[seat] -= take
            cut += take
    rec["cut"] = cut
    rec["eta_h"] = round(owed / cut, 1) if cut else None
    short = cut < want
    rec["plan"] = (f"owes {owed:.1f} helper-h: N lowered by {cut} (wanted {want}) for about "
                   + (f"{rec['eta_h']:.0f} h" if cut else "?") + f", due within {window:.0f} h"
                   + ("; the floor stops it short, the rest is forgiven at the reset" if short else ""))
    why.append(rec["plan"])
    return rec


def _lent_view(sp):
    used = sp.get("pct_used")
    if used is None and sp.get("pct_left") is not None:
        used = 100.0 - sp["pct_left"]
    return used, sp.get("pct_left"), sp.get("hours_to_reset"), sp.get("resets_at")


def _plan_exception(name, now, h, plan=None):
    """(step name, until, leave line) when a temporary rule of the account plan sets this account's line now, else
    None. One source: the plan (./acct plan; plan_in_force, or `plan`, a seam), where a temporary rule is a step with
    a life in front of the account's standing step (account_plan.temporary_line). Unreadable plan -> None: the
    standing lent rule (the stricter one) applies."""
    try:
        import account_plan as AP
        if plan is None:
            plan, _why = AP.plan_in_force()
        return AP.temporary_line(plan, name, now, h) if plan is not None else None
    except Exception:  # noqa: BLE001
        return None


def lent_allowance(sp, rules, now, plan=None):
    """(max % of his week we may still draw now, why) for an account under lent_accounts, or (None, '') if none.
    The owner's rule for a lent account (2026-10-27): only in the first prefer_start_of_week_h after his weekly reset,
    at most max_used_by_us_pct of the week used (all of it counted as ours), never under the floor; 0 otherwise;
    off-limits through off_limits_through. A temporary step of the account plan that sets his line (owner 2026-11-17,
    steven until his reset: `./acct line A N --until-reset`) replaces the window and the cap with that line; the floor
    and off_limits_through still bind. plan: the account plan to read (a seam; default plan_in_force)."""
    pol = (rules.get("lent_accounts") or {}).get(sp.get("account"))
    if not pol:
        return None, ""
    used, left, h, _ = _lent_view(sp)
    name = sp["account"]
    if left is None or used is None or h is None or sp.get("source", "MEASURED") not in ("MEASURED", "ESTIMATE"):
        return 0.0, f"{name}: lent account unmeasured, left alone"
    off = epoch(pol.get("off_limits_through"))
    if off is not None and now < off:
        return 0.0, f"{name}: off-limits until {pol['off_limits_through']} (his rule: this week's share is already used)"
    by_floor = left - pol["floor_pct_left"]
    ex = _plan_exception(name, now, h, plan)
    if ex is not None:
        eid, until, line = ex
        return max(0.0, min(by_floor, left - line)), (f"{name}: by the account plan's temporary step {eid} until {until}: "
                                                      f"down to {line}% left, floor {pol['floor_pct_left']}%")
    if h < 168 - pol["prefer_start_of_week_h"]:
        return 0.0, (f"{name}: {h:.0f} h to his reset, outside the {pol['prefer_start_of_week_h']} h after it "
                     "(owner 2026-10-27: his account only right after a fresh reset)")
    cap = min(by_floor, pol["max_used_by_us_pct"] - used)
    where = (f"fresh reset (first {pol['prefer_start_of_week_h']} h): up to {pol['max_used_by_us_pct']}% of his week used "
             f"(counting all {used:.0f}% as ours), floor {pol['floor_pct_left']}%")
    return max(0.0, cap), f"{name}: {where}"


def check_plan(sp, draw_pct, rules, now):
    """(ok, why) for a plan to draw draw_pct of an account's week. Refuses anything the lent rule forbids."""
    cap, why = lent_allowance(sp, rules, now)
    if cap is None:
        return True, f"{sp.get('account')}: no lent rule"
    if draw_pct > cap + 1e-9:
        return False, f"refused: draw {draw_pct:.0f}% > {cap:.0f}% allowed ({why})"
    return True, f"ok: draw {draw_pct:.0f}% <= {cap:.0f}% allowed ({why})"


def spare_line(sp, rules, now):
    """A recommendation line for an account the seats do not burn, or None. Never switches anything."""
    tail = (f", resets in {sp['hours_to_reset']:.0f} h" if sp.get("hours_to_reset") is not None else "") + \
        " (switching is a seat's call; never automatic)"
    cap, why = lent_allowance(sp, rules, now)
    if cap is not None:
        if cap < 1:
            return None
        pol = rules["lent_accounts"][sp["account"]]
        h = sp.get("hours_to_reset")
        return f"spare: {sp['account']} may lend {cap:.0f}% of his week (fresh reset)" + \
            f" [{why}]" + tail
    if sp["pct_left"] >= rules["spare"]["min_pct_left"]:
        return f"spare: {sp['account']} has {sp['pct_left']:.0f}% unused" + tail
    return None


def decide(inp, state, rules, now):
    """Pure: inputs + the previous state -> the decision (mode, total, per-seat N, why) and the next state.

    Token pacing is ADVISORY (owner, 2026-11-02: "Please make token limits advisory at this time everywhere. Nothing
    gets killed or stopped for that, but it might call attention from another agent (Conductor, Operations) to
    investigate and THAT agent may determine it needs to be killed for evidence-based reasons."). With
    rules["advisory"]["enabled"] the placed seats come from a token-free pass: the pace fit may raise the total but
    never cut it below advisory.n_total, DARK does not zero the Conductor, and the payback cut, the switching-plan
    notice, the 5-hour session brake and the session cap are computed and reported, never applied. The paced pass is
    kept whole in dec["advice"] (helper_budget raises it to the Conductor log when it would place fewer helpers) and
    its state is the next state, so the pace and debt accounting run on as before. His word (slot_override.json) and
    the disk brake still bind: neither is a token limit."""
    paced = _decide_core(inp, state, rules, now, advisory=False)
    if (rules.get("advisory") or {}).get("enabled") is not True:
        return paced
    free = _decide_core(inp, state, rules, now, advisory=True)
    free["state"], free["overage"] = paced["state"], paced["overage"]
    advice = {"paced_seats": dict(paced["seats"]), "paced_total": paced["n_total"], "token_mode": paced["token_mode"],
              "paced_mode": paced["mode"], "why": paced["why"]}
    if paced["seats"] != free["seats"]:
        short = {s: free["seats"][s] - paced["seats"].get(s, 0) for s in free["seats"]
                 if free["seats"][s] != paced["seats"].get(s, 0)}
        advice["short"] = short
        free["why"] = ("ADVISORY (owner 2026-11-02, token limits never stop work): token pacing would place "
                       + ", ".join(f"{seat_label(s)} {paced['seats'].get(s, 0)}" for s in sorted(free["seats"]))
                       + "; placed " + ", ".join(f"{seat_label(s)} {free['seats'][s]}" for s in sorted(free["seats"]))
                       + "; " + free["why"])
    free["advice"] = advice
    return free


def _decide_core(inp, state, rules, now, advisory=False):
    """decide()'s one pass. advisory=True is the token-free pass (see decide)."""
    state = dict(state or {})
    tk, fit, seats = rules["token"], rules["fit"], rules["seats"]
    P = pace(inp)
    blind = inp.get("source") not in ("MEASURED", "ESTIMATE") or P is None
    why = []
    if blind:
        mode = state.get("token_mode") or "CRUISE"
        pending, since = None, state.get("since") or now
        used = inp.get("week_pct_used")
        if inp.get("source") == "MEASURED" and isinstance(used, (int, float)) and used >= tk["DARK"]["enter_pct_used_ge"]:
            # no pace (reset time unknown), but a measured near-empty week is DARK whatever the pace
            mode, since = "DARK", (since if state.get("token_mode") == "DARK" else now)
        why.append(f"meter {inp.get('source') or 'UNMEASURED'} for {inp.get('account') or 'the burn account'}: holding "
                   f"{mode}" + ("" if state.get("token_mode") else " (no history)")
                   + ("" if inp.get("account") or not inp.get("account_how") else f" ({inp['account_how']})"))
    else:
        mode, pending, since = _token(inp, state, rules, now, P)
        h = inp["hours_to_week_reset"]
        lim = inp.get("week_limit")
        of = f" of its {lim} limit" if lim not in (None, "all models") else ""
        why.append(f"{inp['account']} {inp['week_pct_left']:.0f}% left{of}, {h / 24:.2f} d to reset -> P {P:.2f}"
                   + (" (ESTIMATE)" if inp.get("source") == "ESTIMATE" else ""))
        if pending:
            why.append(f"{pending['to']} line crossed {(now - pending['since']) / 60:.0f} min ago, needs {tk['cross_hold_h']} h")
    # total N
    ceiling = tk[mode]["n"]
    prev_total = state.get("total")
    if blind:
        # blind: hold the last total, but never above this mode's ceiling (a held total may come from an
        # owner override that has since expired)
        total = min(prev_total, ceiling) if (state.get("token_mode") and prev_total is not None) else min(2, ceiling)
    elif mode in ("DARK", "ALMOST_OUT"):
        total = ceiling
        why.append(f"{mode}: N {ceiling}")
    else:
        rate, mh = inp.get("rate_pct_per_h"), inp.get("mean_helpers")
        if rate and mh is not None and mh >= fit["min_mean_helpers"]:
            sust = _pool_rate(inp)
            if sust is None:
                sust = inp["week_pct_left"] / max(inp["hours_to_week_reset"], 1.0)
            else:
                why.append(f"pool pacing: the plan still spends {inp['pool'].get('pct')}% by its deadlines "
                           f"(binding {inp['pool'].get('deadline_h')} h)")
            target, no_raise = burn_target(inp, now)
            if target is not None and target > sust:
                why.append(f"Burn Mode: the pace rises from {sust:.2f} to the target burn {target:.2f}%/h, which uses "
                           f"what {inp['account']}'s reset would erase (./acct burn-mode)")
                sust = target
            elif no_raise:
                why.append(no_raise)
            raw = mh * sust / rate
            total = max(1, min(ceiling, int(math.floor(raw))))
            why.append(f"burning {rate:.2f}%/h with {mh:.1f} helpers on average; sustainable {sust:.2f}%/h "
                       f"({100 * sust / rate:.0f}% of the rate) -> fits {raw:.1f}" + (f", {mode} ceiling {ceiling}" if raw > ceiling else ""))
            if rate * inp["hours_to_week_reset"] > inp["week_pct_left"]:
                why.append(f"at this rate it runs out in {inp['week_pct_left'] / rate:.0f} h, before the reset (projected)")
            if inp.get("rate_src"):
                why.append(f"rate from {inp['rate_src']}")
        elif mode == "CRUISE":
            total = ceiling
            for lim, n in tk["CRUISE"].get("steps") or []:
                if P < lim:
                    total = n
                    break
            why.append(f"no burn rate measured: CRUISE step for P -> {total}")
        else:
            total = ceiling
            why.append(f"no burn rate measured: {mode} N {ceiling}")
        if prev_total is not None and total > prev_total + fit["raise_step"] and not state.get("_fresh_week"):
            why.append(f"raised one step from {prev_total} (at most {fit['raise_step']} per check)")
            total = prev_total + fit["raise_step"]
    if advisory:
        floor = _count((rules.get("advisory") or {}).get("n_total"), 0)
        if total < floor:
            why.append(f"advisory: token pacing fits {total}, placing the advisory floor {floor}")
            total = floor
    total = max(0, min(total, rules["total_max"]))
    total, ops_advice = _ops(inp, rules, total, why)
    # split per seat
    presence, pwhy = _presence(inp, rules)
    # v3: the Conductor's session is HIS window (the BENCH transcripts), not any window: the builder's tile, where the
    # Dispatcher's rings land, must never grant the Conductor helpers (review r2 #2). owner_window_t is the last
    # owner message in the BENCH window only; presence stays machine-wide for payback and the sitting.
    cpres = presence
    if rules["split"].get("rule") == "v3" and presence == "BENCH":
        bt = _num(inp.get("owner_window_t"), None)
        if bt is None or (now - bt) / 60 >= rules["presence"]["afk_min"]:
            cpres, pwhy = "ELSEWHERE", pwhy + ", not in the Conductor's window"
    smode = "CRUISE" if (advisory and mode == "DARK") else mode   # DARK is a token mode: advisory, it zeroes no seat
    split = lambda t, m=smode: split_seats(t, seats, rules, cpres, m)  # noqa: E731
    per = split(total)
    if rules["split"].get("rule") == "v3":
        why.append(f"v3: machine total {total} -> {BUILDER} {per.get(BUILDER, 0)}; CONDUCTOR "
                   + (f"{per['BENCH']} while he is in its window ({pwhy}; owed, paid back from {BUILDER} after he leaves)"
                      if cpres == "BENCH" else f"0 (session-only: he is not in its window; {pwhy})"))
    elif BUILDER in per:
        why.append(f"total {total} split BENCH {per['BENCH']} / {BUILDER} {per[BUILDER]} "
                   f"({BUILDER} {rules['split']['builder_share']:.0%}, rounded down)")
    queue_mode, qwhy = _queue(inp, state, rules)
    if queue_mode == "PAYDOWN":
        why.append(f"PAYDOWN ({qwhy}): no new art or owner-facing design, half the slots enact and close")
    label = mode
    base = dict(per)
    if rules["split"].get("rule") == "v3" and "BENCH" in base:
        base["BENCH"] = 0  # the machine budget is the builder's: every Conductor helper-hour is owed (his rule, presence._doc)
    ov = _override_live(inp.get("override"), now)
    if ov:
        if isinstance(ov.get("mode"), str) and isinstance(tk.get(ov["mode"]), dict) and "n" in tk[ov["mode"]]:
            label = ov["mode"]
            if ov.get("n") is None and ov.get("seats") is None:
                total = tk[ov["mode"]]["n"]
                # his mode stands for the split too: DARK lifted to CRUISE gives the Conductor its session helpers
                per = split(total, ov["mode"])
        if isinstance(ov.get("seats"), dict) and ov["seats"]:
            # a seat key we do not place (e.g. "bench", "CONDUCTOR") is folded to its seat, never added beside it
            per.update({seat_key(k): _count(v, per.get(seat_key(k), 0)) for k, v in ov["seats"].items()
                        if seat_key(k) in per})
        elif ov.get("n") is not None:
            per["BENCH"] = _count(ov["n"], per["BENCH"])
        label = f"{label}+OWNER"
        why.insert(0, f"his word: \"{ov['ownerSaid']}\"" + (f" until {ov['until']}" if ov.get("until") else ""))
        if ops_advice["disk"] == "BRAKE":
            why.append("his word stands over the disk brake")
    # the remembered machine total (the next check's raise_step base): under v3 the builder's share IS the machine fit; the
    # Conductor's session helpers are on top of it and owed, never part of it (review r1 #1)
    pre_cut_total = per.get(BUILDER, 0) if rules["split"].get("rule") == "v3" else sum(per.values())
    per_before = dict(per)
    try:
        overage = _overage(inp, state, rules, now, base, per, ov, presence, why, blind=blind)
    except Exception as e:  # noqa: BLE001  accounting garbage must never stop the (owner's) N being published
        per.clear()
        per.update(per_before)
        why.append(f"overage accounting failed ({type(e).__name__}: {e}): debt carried unchanged, no charge, no payback this check")
        overage = {"owed_h": max(0.0, _num(state.get("overage_h"), 0.0)),
                   "post_reset_h": max(0.0, _num(state.get("overage_post_h"), 0.0)), "paying": False, "cut": 0, "accrued_h": 0.0, "credited_h": 0.0,
                   "forgiven_h": 0.0, "deadline_h": None, "eta_h": None, "plan": ""}
    if advisory:
        per.clear()
        per.update(per_before)   # the payback cut is a token limit: owed and reported, not taken
    pn = _plan_notice_live(inp.get("plan_notice"), now)
    if advisory:
        pn = None                # the switching notice, the session brake and the session cap advise only
    if pn and not (ov and (epoch(ov.get("set_at")) or 0) > (epoch(pn.get("since")) or now)):
        # his word given after the notice stands over it; given before, the switch the plan is about to make wins
        per = {s: 0 for s in per}
        why.insert(0, f"{pn.get('message') or 'switch pending: publish and finish'} (account plan, "
                      f"{pn.get('account')}: {pn.get('why') or pn.get('state')})")
    sess = inp.get("session_pct_used")
    if sess is not None and inp.get("source") != "MEASURED":
        # a stale or estimated 5-hour reading may predate the window's reset: it brakes nothing
        why.append(f"5-hour window {sess:.0f}% used per a {inp.get('source') or 'UNMEASURED'} reading: not braking on it")
        sess = None
    if sess is not None and sess > tk["session_brake_pct_used_gt"] and not advisory:
        per = {s: 0 for s in per}
        why.insert(0, f"5-hour window {sess:.0f}% used: no new helpers until it resets")
    sit, live, drop, _m = sitting_step(inp, state, now)
    cap = inp.get("session_cap_pct")
    held_n = state.get("bench_n")
    # his word stands over the cap only where it speaks for BENCH: a builder-only override leaves BENCH's cap in force
    ov_bench = bool(ov) and not (isinstance(ov.get("seats"), dict) and ov["seats"]
                                 and "BENCH" not in {seat_key(k) for k in ov["seats"]})
    if cap is not None and live and "BENCH" in per and not ov_bench and not advisory:
        if drop is not None and drop >= cap:
            per["BENCH"] = 0
            why.insert(0, f"session cap reached: {drop:.1f}% of the week this sitting (cap {cap:g}%, started at "
                          f"{sit['start_left']:.1f}% left)")
        elif drop is None:
            if held_n is not None:
                per["BENCH"] = min(per["BENCH"], int(held_n))
            why.insert(0, f"session cap UNMEASURED: no usable week reading for this sitting (cap {cap:g}%); BENCH held at "
                          f"{per['BENCH']}")
        else:
            why.append(f"sitting used {max(drop, 0):.1f}% of the week (cap {cap:g}%)")
    for sp in inp.get("spare") or []:
        rec = spare_line(sp, rules, now)
        if rec:
            why.append(rec)
    new_state = {"token_mode": mode, "since": since, "pending": pending, "queue_mode": queue_mode,
                 # a blind reading's reset_at is not adopted: the reset it names was never applied to the dial
                 "reset_at": (None if blind else inp.get("week_resets_at")) or state.get("reset_at"),
                 "account": (None if blind else inp.get("account")) or state.get("account"),
                 "overage_h": overage["owed_h"], "overage_paying": bool(ov is None and presence != "BENCH"),
                 "overage_post_h": overage.get("post_reset_h", 0.0),
                 "overage_t": max(now, _num(state.get("overage_t"), now)), "overage_base": base, "sitting": sit,
                 "bench_n": (held_n if (cap is not None and live and drop is None and held_n is not None) else per.get("BENCH")),
                 "total": pre_cut_total
                 if not (sess is not None and sess > tk["session_brake_pct_used_gt"]) else total}
    inputs = {k: v for k, v in inp.items() if k != "override"}
    inputs["P"] = None if P is None else round(P, 3)
    return {"at": iso_local(now), "t": now, "mode": label, "token_mode": mode, "queue_mode": queue_mode,
            "presence": presence, "presence_why": pwhy, "n_total": sum(per.values()), "seats": per,
            "n": per.get(inp.get("seat") or "BENCH"), "why": "; ".join(why), "inputs": inputs,
            "overage": overage, "override": ov, "ops": ops_advice, "state": new_state}


SEAT_NAMES = {"BENCH": "CONDUCTOR", BUILDER: BUILDER}  # allocator key -> v3 seat name (HELPER_BUDGET_MIGRATE_INTO_DISPATCHER)


def seat_label(key):
    """The allocator's seat key -> its v3 name: "BENCH" is the owner's window, which v3 calls the Conductor."""
    return SEAT_NAMES.get(str(key).upper(), str(key).upper())


def seat_key(name):
    """A seat name as a person, a hook or an override file writes it (CONDUCTOR, BENCH, bench) -> the allocator key."""
    n = str(name).strip().upper()
    return {v: k for k, v in SEAT_NAMES.items()}.get(n, n)


def split_seats(total, seats, rules, presence, mode):
    """Total helpers -> per seat by rules["split"]["rule"].
    v3: Maturation gets the whole machine total; the Conductor ("BENCH") gets
    conductor_session_n, never above the total, only while he is in the window (presence BENCH), and nothing in DARK.
    share (v2, kept for rollback): BUILDER floor(total x builder_share), BENCH the rest."""
    sp = rules["split"]
    if sp.get("rule") != "v3":
        return split_total(total, seats, sp["builder_share"])
    per = {s: 0 for s in seats}
    if BUILDER in per:
        per[BUILDER] = total
    if "BENCH" in per and presence == "BENCH" and mode != "DARK":
        per["BENCH"] = max(0, min(_count(sp.get("conductor_session_n"), 0), total))
    return per


def split_total(total, seats, share):
    """Total helpers -> per seat: BUILDER gets floor(total * share), BENCH the rest."""
    per = {s: 0 for s in seats}
    if BUILDER in per:
        per[BUILDER] = int(math.floor(total * share))
    per["BENCH"] = total - sum(v for k, v in per.items() if k != "BENCH")
    return per


def override_until(hours, persisted_reset, meter_reset, now):
    """(until, error) for `set`: --hours, else the burn account's reset (persisted allocation, else the meter now).
    No reset known is an error, never a silent 24 h."""
    if hours:
        return iso_local(now + hours * HOUR), None
    for r in (meter_reset, persisted_reset):  # the meter names the CURRENT burn account's reset (review night S12)
        if r and (epoch(r) or 0) > now:
            return r, None
    return None, "the burn account's weekly reset is unavailable (no allocation record, meter gave none): pass --hours"


def line(dec):
    s = dec["seats"]
    seats = ", ".join(f"{k} {v}" for k, v in s.items() if k != "BENCH")
    return (f"{dec['mode']} {dec['queue_mode']} {dec['presence']} N={s.get('BENCH')} BENCH"
            + (f", {seats}" if seats else "") + f" (total {dec['n_total']}) | {dec['why']}")


def compute(now=None, rules=None, seat="BENCH", model=None):
    now = now or time.time()
    rules = rules or load_rules()
    inp = gather(now, rules, model)
    inp["seat"] = seat
    prev = read_json(streams_dir() / "allocation.json") or {}
    return decide(inp, prev.get("state") or {}, rules, now)


def write(dec):
    """Publish dec as allocation.json unless a decision computed later is already there (the 15-min tick and a
    manual `now --write` may overlap: the slower one gathered the older reading). False when skipped."""
    with _streams_lock("allocation.json"):
        return _write_locked(dec)


@contextlib.contextmanager
def _streams_lock(filename):
    d = streams_dir()
    d.mkdir(parents=True, exist_ok=True)
    with open(d / (filename + ".lock"), "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        yield


def _write_locked(dec):
    d = streams_dir()
    cur = read_json(d / "allocation.json") or {}
    if isinstance(cur.get("t"), (int, float)) and isinstance(dec.get("t"), (int, float)) and cur["t"] > dec["t"]:
        return False
    write_atomic(d / "allocation.json", json.dumps(dec, indent=1, sort_keys=True, default=str))
    return True


def publish(now=None, rules=None, seat="BENCH"):
    """Compute from the published state and publish, all under the allocation lock: two writers (the 15-min tick,
    a manual `now --write`) never both build on the same old state (review night S10)."""
    with _streams_lock("allocation.json"):
        dec = compute(now, rules, seat)
        _write_locked(dec)
    return dec


def write_atomic(path, text):
    """Publish text at path by replace: a reader never sees it empty or half-written. One temp file per writer:
    the scheduled tick and a manual `now --write` may overlap; a shared temp name let one publish the other's
    decision and the other crash on a vanished file."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_now(now=None):
    return publish(now)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("now")
    n.add_argument("--json", action="store_true")
    n.add_argument("--write", action="store_true")
    n.add_argument("--seat", default=os.environ.get("AGENT_SEAT") or "BENCH")
    n.add_argument("--model", help="the helpers' model: the level is the lower of all-models and its own weekly "
                   "limit (read-only: never with --write, which publishes the all-models allocation)")
    s = sub.add_parser("set")
    s.add_argument("--n", type=int)
    s.add_argument("--seat")
    s.add_argument("--mode")
    s.add_argument("--owner-said", required=False)
    s.add_argument("--per-ruling")
    s.add_argument("--why")
    s.add_argument("--hours", type=float)
    sub.add_parser("clear")
    pl = sub.add_parser("plan", help="check a plan to draw PCT of an account's week against its lent rule")
    pl.add_argument("--account", required=True)
    pl.add_argument("--draw", type=float, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        now = time.time()
        acc = (meter_now(now).get("accounts") or {}).get(a.account)
        if not acc:
            print(f"refused: no meter reading for {a.account}", file=sys.stderr)
            return 2
        sp = {"account": a.account, "pct_left": acc.get("week_pct_left"), "pct_used": acc.get("week_pct_used"),
              "hours_to_reset": acc.get("hours_to_week_reset"), "resets_at": acc.get("week_resets_at"),
              "source": "STALE" if acc.get("stale") else acc.get("source")}
        ok, why = check_plan(sp, a.draw, load_rules(), now)
        print(why, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 2
    if a.cmd == "now":
        if a.write and a.model:
            print("refused: --model is read-only; allocation.json is the all-models allocation", file=sys.stderr)
            return 2
        dec = publish(seat=seat_key(a.seat)) if a.write else compute(seat=seat_key(a.seat), model=a.model)
        print(json.dumps(dec, indent=1, sort_keys=True, default=str) if a.json else line(dec))
        return 0
    if a.cmd == "clear":
        with _streams_lock("slot_override.json"):
            (streams_dir() / "slot_override.json").unlink(missing_ok=True)
        print("cleared: the allocator decides again")
        return 0
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import conductor_authority    # here, not at the top: hooks load this module without Utils on the path
    conductor = conductor_authority.carried(a.per_ruling, a.why)
    if not ((a.owner_said or "").strip() or conductor):
        print("refused: set needs --owner-said with his exact words or a Conductor instruction ("
              + conductor_authority.ROUTE + "): only his word overrides the allocator", file=sys.stderr)
        return 2
    if a.n is None and not a.mode:
        print("refused: give --n or --mode", file=sys.stderr)
        return 2
    if a.seat and a.n is None:
        print("refused: --seat needs --n (a mode sets every seat; say the seat's count)", file=sys.stderr)
        return 2
    rules = load_rules()
    if a.mode and not (isinstance(rules["token"].get(a.mode), dict) and "n" in rules["token"][a.mode]):
        print(f"refused: mode must be one of {sorted(k for k in rules['token'] if k.isupper())}", file=sys.stderr)
        return 2
    now = time.time()
    if a.n is not None and a.n < 0:
        print("refused: --n must be 0 or more", file=sys.stderr)
        return 2
    if a.hours is not None and not (math.isfinite(a.hours) and a.hours >= 0):
        print("refused: --hours must be a finite number of hours, 0 or more", file=sys.stderr)
        return 2
    if a.hours is not None:      # --hours 0 is now, never "omitted" (it lasted to the weekly reset)
        until = iso_local(now + a.hours * HOUR)
    else:
        pst = (read_json(streams_dir() / "allocation.json") or {}).get("state") or {}
        g = gather(now, rules)
        mr = g.get("week_resets_at") if g.get("source") in ("MEASURED", "ESTIMATE") else None
        # the persisted reset is the fallback, and only for the account it was persisted for: a burn account UNKNOWN
        # because the named live login is not measured yet is judged by that login, never the previous account's reset
        acct = g.get("account") or g.get("live_login")
        cur = pst.get("reset_at") if (not acct or pst.get("account") in (None, acct)) else None
        until, err = override_until(None, cur, mr, now)
        if err:
            print("refused: " + err, file=sys.stderr)
            return 2
    # ownerSaid is this override's authority line for every reader; on a Conductor instruction it says so
    said = (a.owner_said or "").strip() or f"per {conductor_authority.RULING}: {a.why.strip()}"
    ov = {"ownerSaid": said, "set_at": iso_local(now), "until": until, "mode": a.mode}
    seat = seat_key(a.seat) if a.seat else None
    if seat is not None and seat not in rules["seats"]:
        print(f"refused: seat must be one of {rules['seats']}", file=sys.stderr)
        return 2
    with _streams_lock("slot_override.json"):
        path = streams_dir() / "slot_override.json"
        if seat is not None:
            prior = _override_live(read_json(path), now) or {}
            # CONDUCTOR is stored as its allocator key BENCH; a live word for the other seat is kept, not overwritten
            # keys folded to their seat (a legacy "CONDUCTOR" key is BENCH: replaced by a BENCH word, never revived)
            psu = prior.get("seat_until") if isinstance(prior.get("seat_until"), dict) else {}
            psa = prior.get("seat_set_at") if isinstance(prior.get("seat_set_at"), dict) else {}
            kept, k_until, k_set = {}, {}, {}
            for k, v in (prior.get("seats") or {}).items():
                kept[seat_key(k)] = v
                k_until[seat_key(k)] = psu.get(k) or prior.get("until")
                k_set[seat_key(k)] = psa.get(k) or prior.get("set_at")
            if prior.get("n") is not None and "BENCH" not in kept:
                # an unseated --n is BENCH's word: kept, not lost to `seats`
                kept["BENCH"], k_until["BENCH"], k_set["BENCH"] = prior["n"], prior.get("until"), prior.get("set_at")
            kept.pop(seat, None)
            # each kept seat keeps its own lapse time and its own set_at, never the new word's
            # (SLOT_SET_WORDS_KEEP_OWN_SEAT_TIME): set_at is what a switching notice is weighed against
            ov["seat_until"] = {**{k: k_until[k] for k in kept}, seat: until}
            ov["seat_set_at"] = {**{k: k_set[k] for k in kept}, seat: ov["set_at"]}
            ov["seats"] = {**kept, seat: a.n}
            ends = [epoch(u) for u in ov["seat_until"].values()]
            ov["until"] = None if None in ends else iso_local(max(ends))
        elif a.n is not None:
            ov["n"] = a.n
        write_atomic(path, json.dumps(ov, indent=1))  # a collector never reads it half-written
    print(f"set: his word holds until {until}: {json.dumps(ov)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
