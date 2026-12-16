#!/usr/bin/env python3
"""route_journal.py - one journal line for every start and its completed outcome, plus a card of counts.

    python3 src/RimMandrake/rimflow/route_journal.py card [--days N] [--journal PATH] [--json]

Design: design/specs/2026-12-07-one-decider/design.md section 8, and tickets.md
(RIMMANDRAKE_JOURNAL_EVERY_START_WITH_ITS_OUTCOME).
Boundary: design/specs/2026-12-07-one-decider/route_journal_boundary.md.

The route journal is a record only. No program refuses, holds or routes on it. A write failure is noted on stderr
and never stops a start or an end.
"""
import argparse
from collections import defaultdict
import contextlib
import datetime as dt
import fcntl
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE_JOURNAL = "/mnt/d/ClaudeWork/rimmandrake/dispatcher/route_journal.jsonl"
ENV_JOURNAL = "RM_ROUTE_JOURNAL"
UNMEASURED = "UNMEASURED"
CNL = "COULD NOT LOOK"

# Limit: cells with fewer than 20 model-ended jobs show counts only and no rate.
# Danger guarded: reporting a percentage on a small sample misleads ladder and model-ban calls with noise.
MIN_ENDED_FOR_RATE = 20

OUTCOME_LANDED_FIRST = "landed at first start"
OUTCOME_LANDED_CLIMB = "landed after a climb"
OUTCOME_FAILED = "failed"
OUTCOME_KILLED_SYSTEM = "killed by the system"
OUTCOME_LEFT_OPEN = "left open"
OUTCOME_UNKNOWN = "unknown"
OUTCOMES = (
    OUTCOME_LANDED_FIRST,
    OUTCOME_LANDED_CLIMB,
    OUTCOME_FAILED,
    OUTCOME_KILLED_SYSTEM,
    OUTCOME_LEFT_OPEN,
    OUTCOME_UNKNOWN,
)

_SHA_RE = re.compile(r"\b([0-9a-f]{7,40})\b")
_CLOSED_STATES = frozenset(("done", "dropped", "superseded"))
_SYSTEM_KILL_HINTS = (
    "killed", "timeout", "hang guard", "oom", "signal/", "machine restart",
    "not found", "no scratch clone", "canary", "pipe stop", "spend stop",
    "quota", "rate limit", "leave line", "refused before",
)


class TestWroteLiveJournal(OSError):
    """A test process tried to write the live route journal."""


# ---- time ------------------------------------------------------------------------------------------------------------

def utcnow():
    return dt.datetime.now(dt.timezone.utc)


def iso(t=None):
    if t is None:
        d = utcnow()
    elif isinstance(t, (int, float)):
        d = dt.datetime.fromtimestamp(float(t), dt.timezone.utc)
    elif isinstance(t, dt.datetime):
        d = t.astimezone(dt.timezone.utc) if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    else:
        parsed = parse_iso(t)
        d = parsed if parsed is not None else utcnow()
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso_reading(s):
    """Return probe_result Answer: value(datetime), empty() for None, or could_not_look(cause) for invalid timestamp."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import probe_result as PR
    if s is None:
        return PR.empty()
    if isinstance(s, (int, float)) and not isinstance(s, bool) and math.isfinite(s):
        return PR.value(dt.datetime.fromtimestamp(float(s), dt.timezone.utc))
    try:
        t = dt.datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        return PR.could_not_look("invalid timestamp %r: %s" % (s, exc))
    return PR.value(t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc))


def parse_iso(s):
    ans = parse_iso_reading(s)
    return ans.value if ans.kind == "value" else None


def _epoch(v):
    d = parse_iso(v)
    return d.timestamp() if d is not None else None


# ---- normalisation ---------------------------------------------------------------------------------------------------

def _clean_text(v, default=None):
    if v is None:
        return default
    s = " ".join(str(v).split()).strip()
    return s if s else default


def normalize_harness(harness=None, provider=None):
    raw = str(harness or "").strip().lower()
    if not raw and provider:
        raw = str(provider).strip().lower()
    if raw in ("gemini", "agy"):
        return "agy"
    if raw in ("codex", "claude"):
        return raw
    return raw or "unknown"


def normalize_provider(provider=None, harness=None, model=None):
    raw = str(provider or "").strip().lower()
    if raw in ("gemini", "agy"):
        return "gemini"
    if raw in ("codex", "claude"):
        return raw
    h = normalize_harness(harness)
    if h == "agy":
        return "gemini"
    if h in ("codex", "claude"):
        return h
    m = str(model or "").strip().lower()
    if m.startswith("gemini"):
        return "gemini"
    if m.startswith("gpt"):
        return "codex"
    if any(t in m for t in ("claude", "sonnet", "opus", "fable")):
        return "claude"
    return "unknown"


def normalize_climb_step(climb_step):
    if climb_step is None or climb_step is False:
        return 0
    if isinstance(climb_step, bool):
        return 1
    if isinstance(climb_step, int):
        return max(0, climb_step)
    if isinstance(climb_step, dict):
        return normalize_climb_step(climb_step.get("step") or 1)
    if isinstance(climb_step, (list, tuple)):
        return len(climb_step)
    s = str(climb_step).strip()
    if not s or s.lower() in ("0", "none", "first", "false", "-"):
        return 0
    if s.isdigit():
        return int(s)
    return s


def is_climbed(climb_step):
    norm = normalize_climb_step(climb_step)
    if isinstance(norm, int):
        return norm > 0
    return bool(norm)


def normalize_sha(sha):
    s = _clean_text(sha)
    if not s:
        return None
    low = s.lower()
    if low in ("none", "could not look", "unmeasured", "-") or low.startswith(("not read:", "could not look")):
        return None
    m = _SHA_RE.search(low)
    return m.group(1) if m else None


def _pos_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


def normalize_usage(usage):
    """Return measured usage (positive number or dict with measured positive tokens) or literal 'UNMEASURED'."""
    if usage is None or usage is False:
        return UNMEASURED
    if isinstance(usage, (int, float)) and not isinstance(usage, bool):
        return usage if (math.isfinite(usage) and usage > 0) else UNMEASURED
    if isinstance(usage, str):
        s = usage.strip()
        low = s.lower()
        if not s or low in ("0", "0.0", "none", "unmeasured", "could not look") or low.startswith(("unmeasured", "could not look", "not read:")):
            return UNMEASURED
        return s
    if isinstance(usage, dict):
        if not usage:
            return UNMEASURED
        tokens = None
        for key in ("tokens", "weighted_tokens", "total_tokens"):
            if _pos_num(usage.get(key)):
                tokens = usage[key]
                break
        if tokens is None:
            inp = usage.get("input_tokens") or usage.get("inputTokens")
            out = usage.get("output_tokens") or usage.get("outputTokens")
            if _pos_num(inp) or _pos_num(out):
                tokens = (inp if _pos_num(inp) else 0) + (out if _pos_num(out) else 0)
        if tokens is None:
            nested = usage.get("usage")
            if isinstance(nested, dict):
                return normalize_usage(nested)
            return UNMEASURED
        cleaned = {k: v for k, v in usage.items() if v is not None}
        cleaned["tokens"] = tokens
        return cleaned
    return UNMEASURED


def read_job_usage(job_dir):
    """Read token usage from a job folder's spend/usage record; returns literal 'UNMEASURED' if absent or unreadable."""
    if not job_dir or not os.path.isdir(str(job_dir)):
        return UNMEASURED
    for name in ("spend.json", "usage.json", "done.json", "result.json"):
        p = os.path.join(str(job_dir), name)
        if not os.path.isfile(p):
            continue
        try:
            with open(p, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        got = normalize_usage(data)
        if got != UNMEASURED:
            return got
    return UNMEASURED


def normalize_outcome(outcome, climbed=False):
    raw = _clean_text(outcome, "")
    low = raw.lower()
    if low in (OUTCOME_LANDED_FIRST, "landed_at_first_start", "landed_first"):
        return OUTCOME_LANDED_FIRST
    if low in (OUTCOME_LANDED_CLIMB, "landed_after_climb", "landed_climb"):
        return OUTCOME_LANDED_CLIMB
    if low in ("landed", "done", "success"):
        return OUTCOME_LANDED_CLIMB if climbed else OUTCOME_LANDED_FIRST
    if low in (OUTCOME_FAILED, "fails", "error", "stalled", "refused"):
        return OUTCOME_FAILED
    if low in (OUTCOME_KILLED_SYSTEM, "killed_by_system", "system_kill", "killed", "void_system",
               "hang guard", "timeout", "capped"):
        return OUTCOME_KILLED_SYSTEM
    if low in (OUTCOME_LEFT_OPEN, "left_open"):
        return OUTCOME_LEFT_OPEN
    if low in (OUTCOME_UNKNOWN, "", "none"):
        return OUTCOME_UNKNOWN
    return OUTCOME_UNKNOWN


def _infer_effort(provider, model, effort=None):
    e = _clean_text(effort)
    if e:
        return e
    try:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import effort as EF
        if provider == "gemini" and model:
            for lvl in reversed(EF.LEVELS):
                if str(model).lower().endswith("-" + lvl):
                    return lvl
        if provider == "claude":
            return EF.level(model)
        if provider == "codex":
            return EF.RUNGS[1]["codex"]["start"]
    except Exception:  # noqa: BLE001
        pass
    return "unknown"


# ---- storage and locking ---------------------------------------------------------------------------------------------

def journal_path(path=None):
    return path or os.environ.get(ENV_JOURNAL) or LIVE_JOURNAL


def _under_test():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    from test_process import under_test
    return under_test()


def _skip_live_in_test(path):
    return path is None and not os.environ.get(ENV_JOURNAL) and _under_test()


def _guard(path):
    if _under_test() and os.path.realpath(path) == os.path.realpath(LIVE_JOURNAL):
        raise TestWroteLiveJournal(
            "a test process may not write the live route journal: set %s to a temp path: %s"
            % (ENV_JOURNAL, path)
        )


@contextlib.contextmanager
def _locked(path):
    parent = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(parent, exist_ok=True)
    with open(path + ".lock", "a", encoding="utf-8") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def _read_raw_lines(path):
    """-> [(raw_line_without_nl, parsed_dict_or_None)]. Absent file returns []."""
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            raw = line.rstrip("\r\n")
            if not raw.strip():
                continue
            try:
                obj = json.loads(raw)
                out.append((raw, obj if isinstance(obj, dict) else None))
            except ValueError:
                out.append((raw, None))
    return out


def _write_atomic(path, lines):
    tmp = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        for line in lines:
            fh.write(line + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def read_entries(path=None, *, unreadable=None):
    """Read all valid journal entries from `path`. Absent file returns []."""
    p = journal_path(path)
    if not os.path.exists(p):
        return []
    entries = []
    for raw, obj in _read_raw_lines(p):
        if obj is None:
            if unreadable is not None:
                unreadable.append(raw)
            continue
        entries.append(obj)
    return entries


# ---- start and end writers -------------------------------------------------------------------------------------------

def record_start(*, job, kind="unknown", machine=None, harness=None, provider=None, model=None,
                 effort=None, account=None, unit=None, why_chosen="", climb_step=0,
                 level=None, reach=None, launch_source=None, now=None, path=None):
    """Write one line in the route journal for a start. Idempotent per unit."""
    p = journal_path(path)
    _guard(p)
    prov = normalize_provider(provider, harness=harness, model=model)
    harn = normalize_harness(harness, provider=prov)
    entry = {
        "job": _clean_text(job, CNL),
        "kind": _clean_text(kind, "unknown"),
        "level": level,
        "reach": _clean_text(reach),
        "machine": _clean_text(machine, "Archmagi"),
        "harness": harn,
        "provider": prov,
        "model": _clean_text(model, CNL),
        "effort": _infer_effort(prov, model, effort),
        "account": _clean_text(account, CNL),
        "unit": _clean_text(unit),
        "why_chosen": _clean_text(why_chosen, ""),
        "climb_step": normalize_climb_step(climb_step),
        "launch_source": _clean_text(launch_source),
        "started_at": iso(now),
        "ended_at": None,
        "outcome": None,
        "cause": None,
        "landed_sha": None,
        "usage": None,
        "missing_start": False,
    }
    with _locked(p):
        rows = _read_raw_lines(p)
        if entry["unit"]:
            for _raw, obj in rows:
                if obj is not None and obj.get("unit") == entry["unit"]:
                    return obj
        lines = [raw for raw, _obj in rows]
        lines.append(json.dumps(entry, ensure_ascii=False, allow_nan=False))
        _write_atomic(p, lines)
    try:
        import waiting_starts as WS
        WS.started(job, unit, machine)
    except (OSError, ValueError) as exc:
        print("waiting-start receipt: " + str(exc), file=sys.stderr)
    return entry


def record_end(*, unit=None, job=None, outcome=None, cause="", landed_sha=None, usage=None,
               kind=None, machine=None, harness=None, provider=None, model=None, effort=None,
               account=None, why_chosen=None, climb_step=None, level=None, reach=None,
               launch_source=None, now=None, path=None):
    """Complete the start line matching `unit` in place; if no start line exists, append one marked missing_start=True."""
    p = journal_path(path)
    _guard(p)
    unit_s = _clean_text(unit)
    ended_iso = iso(now)
    sha_norm = normalize_sha(landed_sha)
    usage_norm = normalize_usage(usage)
    cause_s = _clean_text(cause, "")
    try:
        import waiting_starts as WS
        if WS.policy().get("enabled"):
            ended_at = float(now) if isinstance(now, (int, float)) else _epoch(now if now is not None else ended_iso)
            frozen = WS.freeze_cause(unit_s or "", ended_at=ended_at)
            success = normalize_outcome(outcome) in (OUTCOME_LANDED_FIRST, OUTCOME_LANDED_CLIMB)
            if frozen and not success:
                outcome, cause_s = OUTCOME_KILLED_SYSTEM, frozen
            WS.journal_end(unit_s, success, ended_at=ended_at)
    except (OSError, ValueError) as exc:
        print("waiting-start end receipt: " + str(exc), file=sys.stderr)

    with _locked(p):
        rows = _read_raw_lines(p)
        match_idx = None
        if unit_s:
            for idx in range(len(rows) - 1, -1, -1):
                obj = rows[idx][1]
                if obj is not None and obj.get("unit") == unit_s:
                    match_idx = idx
                    break
        if match_idx is not None:
            entry = dict(rows[match_idx][1])
            climbed = is_climbed(entry.get("climb_step")) or is_climbed(climb_step)
            if climb_step is not None and not is_climbed(entry.get("climb_step")):
                entry["climb_step"] = normalize_climb_step(climb_step)
            # Fill any start fields that were absent or unreadable without overwriting recorded start facts.
            for field, val in (
                ("job", _clean_text(job)),
                ("kind", _clean_text(kind)),
                ("machine", _clean_text(machine)),
                ("model", _clean_text(model)),
                ("account", _clean_text(account)),
            ):
                if val and entry.get(field) in (None, "", CNL, "unknown"):
                    entry[field] = val
            if provider or harness:
                if entry.get("provider") in (None, "", "unknown"):
                    entry["provider"] = normalize_provider(provider, harness=harness, model=entry.get("model"))
                if entry.get("harness") in (None, "", "unknown"):
                    entry["harness"] = normalize_harness(harness, provider=entry.get("provider"))
            if effort and entry.get("effort") in (None, "", "unknown"):
                entry["effort"] = _clean_text(effort)
            entry["outcome"] = normalize_outcome(outcome, climbed=climbed)
            entry["cause"] = cause_s
            entry["landed_sha"] = sha_norm or entry.get("landed_sha")
            entry["usage"] = usage_norm
            entry["ended_at"] = ended_iso
            lines = [raw for raw, _obj in rows]
            lines[match_idx] = json.dumps(entry, ensure_ascii=False, allow_nan=False)
            _write_atomic(p, lines)
            return entry

        # End without a prior start line: keep it and mark missing_start=True.
        prov = normalize_provider(provider, harness=harness, model=model)
        harn = normalize_harness(harness, provider=prov)
        step_norm = normalize_climb_step(climb_step)
        climbed = is_climbed(step_norm)
        entry = {
            "job": _clean_text(job, CNL),
            "kind": _clean_text(kind, "unknown"),
            "level": level,
            "reach": _clean_text(reach),
            "machine": _clean_text(machine, "Archmagi"),
            "harness": harn,
            "provider": prov,
            "model": _clean_text(model, CNL),
            "effort": _infer_effort(prov, model, effort),
            "account": _clean_text(account, CNL),
            "unit": unit_s,
            "why_chosen": _clean_text(why_chosen, "end recorded without a start line"),
            "climb_step": step_norm,
            "launch_source": _clean_text(launch_source),
            "started_at": None,
            "ended_at": ended_iso,
            "outcome": normalize_outcome(outcome, climbed=climbed),
            "cause": cause_s,
            "landed_sha": sha_norm,
            "usage": usage_norm,
            "missing_start": True,
        }
        lines = [raw for raw, _obj in rows]
        lines.append(json.dumps(entry, ensure_ascii=False, allow_nan=False))
        _write_atomic(p, lines)
        return entry


def safe_record_start(**kwargs):
    """Non-raising wrapper for callers. Returns entry dict, None if skipped under test, or probe_result.could_not_look."""
    if _skip_live_in_test(kwargs.get("path")):
        return None
    try:
        return record_start(**kwargs)
    except Exception as exc:  # noqa: BLE001 - a journal write failure never stops a start
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import probe_result as PR
        label = kwargs.get("unit") or kwargs.get("job") or "unknown"
        msg = "route_journal: could not record start for %s: %s" % (label, exc)
        print(msg, file=sys.stderr)
        return PR.could_not_look(msg)


def safe_record_end(**kwargs):
    """Non-raising wrapper for callers. Returns entry dict, None if skipped under test, or probe_result.could_not_look."""
    if _skip_live_in_test(kwargs.get("path")):
        return None
    try:
        return record_end(**kwargs)
    except Exception as exc:  # noqa: BLE001 - a journal write failure never stops an end
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import probe_result as PR
        label = kwargs.get("unit") or kwargs.get("job") or "unknown"
        msg = "route_journal: could not record end for %s: %s" % (label, exc)
        print(msg, file=sys.stderr)
        return PR.could_not_look(msg)


# ---- end classifiers for detached_helper, whole_jobs and codex_lane --------------------------------------------------

def classify_detached_end(rec, st, got, refused, left_open, capped, restart, owed="", result_fields=None):
    """Map detached_helper.finish facts to (outcome, cause, landed_sha)."""
    s = str(st or "")
    climbed = is_climbed((rec or {}).get("climb_step") or (1 if (rec or {}).get("continued_from") else 0))
    rf = result_fields if isinstance(result_fields, dict) else {}
    sha = normalize_sha(((got or {}).get("rest") or {}).get("sha") if isinstance(got, dict) else None)
    if not sha:
        sha = normalize_sha(rf.get("LANDED"))

    if restart:
        return OUTCOME_KILLED_SYSTEM, "machine restart: %s" % restart, sha
    if capped:
        return OUTCOME_KILLED_SYSTEM, "spend stop (%s)" % s, sha
    if "killed by pipe stop" in s or s.startswith(("killed", "timeout", "signal")):
        return OUTCOME_KILLED_SYSTEM, s, sha
    if s.startswith("unknown"):
        return OUTCOME_UNKNOWN, s, sha
    if not s.startswith("success"):
        return OUTCOME_FAILED, s, sha
    if refused:
        return OUTCOME_FAILED, "filing refusal left unanswered: " + "; ".join(str(x) for x in refused), sha
    if isinstance(got, dict) and got.get("state") in _CLOSED_STATES:
        return (OUTCOME_LANDED_CLIMB if climbed else OUTCOME_LANDED_FIRST), "closed (%s)" % got["state"], sha
    if left_open or str(rf.get("STATUS") or "").strip().upper() == "LEFT OPEN":
        return OUTCOME_LEFT_OPEN, "work set down (LEFT OPEN)", sha
    if not isinstance(got, dict) or got.get("state") is None:
        return OUTCOME_UNKNOWN, "item state unreadable", sha
    if owed:
        return OUTCOME_FAILED, "owed close: %s" % owed, sha
    return OUTCOME_LEFT_OPEN, "item still %s" % got.get("state"), sha


def classify_whole_end(rec, result, end, check=None, ticket_state=None, result_fields=None):
    """Map whole_jobs.record_end facts to (outcome, cause, landed_sha)."""
    res = result if isinstance(result, dict) else {}
    end_d = end if isinstance(end, dict) else {}
    rf = result_fields if isinstance(result_fields, dict) else {}
    rec_d = rec if isinstance(rec, dict) else {}
    climbed = is_climbed(rec_d.get("climb") or rec_d.get("routes_tried"))

    status = str(res.get("outcome") or "").strip().lower()
    raw = str(end_d.get("result") or "")
    why = _clean_text(res.get("why") or end_d.get("why") or raw, "")
    verdict, detail = check if (isinstance(check, (list, tuple)) and len(check) >= 2) else (None, "")
    verdict_s = str(verdict or "").strip().lower()
    sha = normalize_sha(rf.get("LANDED") or res.get("sha"))

    if (status in ("killed", "hang guard") or end_d.get("state") == "killed"
            or raw.startswith(("signal/", "timeout/")) or "/killed/" in raw):
        return OUTCOME_KILLED_SYSTEM, why or raw or status, sha
    if res.get("state") == "void" and (res.get("never_started") or res.get("route_down")
                                       or res.get("quota_refusal") or res.get("refused")):
        return OUTCOME_KILLED_SYSTEM, why or "voided before model work", sha
    if verdict_s == "fails":
        return OUTCOME_FAILED, _clean_text(detail) or why or "outcome check failed", sha
    if status in ("error", "stalled", "failed", "fails"):
        return OUTCOME_FAILED, why or status, sha
    if str(rf.get("STATUS") or "").strip().upper() == "LEFT OPEN":
        return OUTCOME_LEFT_OPEN, why or "LEFT OPEN", sha
    if res.get("state") == "void" or status == "void":
        low_why = why.lower()
        if any(h in low_why for h in _SYSTEM_KILL_HINTS) or not status:
            return OUTCOME_KILLED_SYSTEM, why or raw or "voided by system", sha
        return OUTCOME_UNKNOWN, why or "void", sha
    if status == "done" or res.get("state") == "whole_returned":
        if verdict_s == "holds" or ticket_state in _CLOSED_STATES or sha:
            return (OUTCOME_LANDED_CLIMB if climbed else OUTCOME_LANDED_FIRST), _clean_text(detail) or why or "done", sha
        if verdict_s == "unmeasured":
            return OUTCOME_UNKNOWN, _clean_text(detail) or why or "check unmeasured", sha
        return OUTCOME_LEFT_OPEN, why or "returned without closing", sha
    return OUTCOME_UNKNOWN, why or raw or "ended without a readable result", sha


def classify_lane_end(job, state, why, more=None, result_fields=None):
    """Map codex_lane non-direct work() / plan() end states to (outcome, cause, landed_sha)."""
    extra = more if isinstance(more, dict) else {}
    rf = result_fields if isinstance(result_fields, dict) else {}
    job_d = job if isinstance(job, dict) else {}
    climbed = is_climbed(job_d.get("climb") or job_d.get("routes_tried") or job_d.get("climb_step"))
    sha = normalize_sha(rf.get("LANDED") or extra.get("sha"))
    st = str(state or "").strip().lower()
    oc = str(extra.get("outcome") or "").strip().lower()
    why_s = _clean_text(why, "")

    if st == "void":
        return OUTCOME_KILLED_SYSTEM, why_s or "voided by system", sha
    if st == "failed" or oc == "fails":
        return OUTCOME_FAILED, why_s or "failed", sha
    if st == "built":
        return (OUTCOME_LANDED_CLIMB if climbed else OUTCOME_LANDED_FIRST), why_s or "built", sha
    if st == "whole_returned":
        if oc == "holds" or sha:
            return (OUTCOME_LANDED_CLIMB if climbed else OUTCOME_LANDED_FIRST), why_s or "whole_returned", sha
        if oc == "could_not_look":
            return OUTCOME_UNKNOWN, why_s or "check could not look", sha
        if str(rf.get("STATUS") or "").strip().upper() == "LEFT OPEN":
            return OUTCOME_LEFT_OPEN, why_s or "LEFT OPEN", sha
        return OUTCOME_UNKNOWN, why_s or "whole_returned", sha
    return OUTCOME_UNKNOWN, why_s or st or "unknown", sha


# ---- card aggregation and rendering ----------------------------------------------------------------------------------

def build_card(entries, *, days=None, now=None):
    """Aggregate journal entries by (kind, provider, model) for the daily card."""
    now_ts = time.time() if now is None else float(now)
    cutoff = (now_ts - float(days) * 86400.0) if days is not None else None

    filtered = []
    for e in entries:
        if not isinstance(e, dict):
            continue
        if cutoff is not None:
            ts = _epoch(e.get("ended_at")) or _epoch(e.get("started_at"))
            if ts is None or ts < cutoff:
                continue
        filtered.append(e)

    buckets = defaultdict(lambda: {
        "started": 0,
        "landed_first": 0,
        "landed_climb": 0,
        "failed": 0,
        "killed_by_system": 0,
        "waiting": 0,
        "in_progress": 0,
        "left_open": 0,
        "unknown": 0,
        "missing_start": 0,
    })
    kinds_by_provider = defaultdict(set)

    for e in filtered:
        kind = _clean_text(e.get("kind"), "unknown")
        provider = normalize_provider(e.get("provider"), harness=e.get("harness"), model=e.get("model"))
        model = _clean_text(e.get("model"), CNL)
        b = buckets[(kind, provider, model)]
        b["started"] += 1
        if e.get("missing_start"):
            b["missing_start"] += 1
        kinds_by_provider[provider].add(kind)

        oc = e.get("outcome")
        if oc is None:
            b["waiting"] += 1
            b["in_progress"] += 1
        elif oc == OUTCOME_LANDED_FIRST:
            b["landed_first"] += 1
        elif oc == OUTCOME_LANDED_CLIMB:
            b["landed_climb"] += 1
        elif oc == OUTCOME_FAILED:
            b["failed"] += 1
        elif oc == OUTCOME_KILLED_SYSTEM:
            b["killed_by_system"] += 1
        elif oc == OUTCOME_LEFT_OPEN:
            b["waiting"] += 1
            b["left_open"] += 1
        else:
            b["waiting"] += 1
            b["unknown"] += 1

    cells = []
    totals = {
        "started": 0, "landed_first": 0, "landed_climb": 0,
        "failed": 0, "killed_by_system": 0, "waiting": 0, "ended": 0,
    }
    for (kind, provider, model) in sorted(buckets):
        b = buckets[(kind, provider, model)]
        # System kills are never counted against a model (excluded from ended denominator).
        ended = b["landed_first"] + b["landed_climb"] + b["failed"]
        rate = ((b["landed_first"] + b["landed_climb"]) / ended) if ended >= MIN_ENDED_FOR_RATE else None
        first_rate = (b["landed_first"] / ended) if ended >= MIN_ENDED_FOR_RATE else None
        cell = {
            "kind": kind,
            "provider": provider,
            "model": model,
            **b,
            "ended": ended,
            "rate": rate,
            "first_start_rate": first_rate,
        }
        cells.append(cell)
        for k in totals:
            totals[k] += cell[k]

    providers = sorted(kinds_by_provider)
    kind_sets = {p: sorted(kinds_by_provider[p]) for p in providers}
    if len(providers) < 2:
        comparison = {
            "comparable": False,
            "different_kinds": False,
            "better_provider": "unknown",
            "kinds_by_provider": kind_sets,
            "reason": "fewer than two providers in window",
        }
    else:
        unique_sets = {tuple(kind_sets[p]) for p in providers}
        if len(unique_sets) > 1:
            detail = ", ".join("%s=[%s]" % (p, ", ".join(kind_sets[p])) for p in providers)
            comparison = {
                "comparable": False,
                "different_kinds": True,
                "better_provider": "unknown",
                "kinds_by_provider": kind_sets,
                "reason": "providers received different kinds of work (%s)" % detail,
            }
        else:
            # Same kinds across providers: only comparable if at least two providers reach MIN_ENDED_FOR_RATE on a kind.
            prov_stats = defaultdict(lambda: [0, 0])  # provider -> [landed, ended]
            for c in cells:
                prov_stats[c["provider"]][0] += c["landed_first"] + c["landed_climb"]
                prov_stats[c["provider"]][1] += c["ended"]
            thick = [p for p in providers if prov_stats[p][1] >= MIN_ENDED_FOR_RATE]
            if len(thick) < 2:
                comparison = {
                    "comparable": False,
                    "different_kinds": False,
                    "better_provider": "unknown",
                    "kinds_by_provider": kind_sets,
                    "reason": "fewer than %d ended jobs per provider" % MIN_ENDED_FOR_RATE,
                }
            else:
                ranked = sorted(thick, key=lambda p: prov_stats[p][0] / prov_stats[p][1], reverse=True)
                top_rate = prov_stats[ranked[0]][0] / prov_stats[ranked[0]][1]
                sec_rate = prov_stats[ranked[1]][0] / prov_stats[ranked[1]][1]
                better = ranked[0] if abs(top_rate - sec_rate) > 1e-9 else "tied"
                comparison = {
                    "comparable": True,
                    "different_kinds": False,
                    "better_provider": better,
                    "kinds_by_provider": kind_sets,
                    "reason": "same kinds of work with at least %d ended jobs per provider" % MIN_ENDED_FOR_RATE,
                }

    return {
        "days": days,
        "total_starts": len(filtered),
        "min_ended_for_rate": MIN_ENDED_FOR_RATE,
        "cells": cells,
        "totals": totals,
        "comparison": comparison,
    }


def format_card(card):
    """Render build_card() output as a human-readable text table."""
    days = card.get("days")
    window = "last %s days" % days if days is not None else "all time"
    lines = [
        "Route journal card (%s): %d starts" % (window, card.get("total_starts", 0)),
        "kind | provider | model | started | landed at first start | landed after a climb | failed | killed by the system | waiting | rate",
        "-" * 124,
    ]
    cells = card.get("cells") or []
    if not cells:
        lines.append("(no starts recorded)")
    else:
        for c in cells:
            if c["rate"] is None:
                rate_s = "counts only (n=%d, under %d)" % (c["ended"], MIN_ENDED_FOR_RATE)
            else:
                rate_s = "%.1f%% (%d/%d)" % (c["rate"] * 100.0, c["landed_first"] + c["landed_climb"], c["ended"])
            lines.append(
                "%s | %s | %s | %d | %d | %d | %d | %d | %d | %s"
                % (c["kind"], c["provider"], c["model"], c["started"], c["landed_first"],
                   c["landed_climb"], c["failed"], c["killed_by_system"], c["waiting"], rate_s)
            )
    comp = card.get("comparison") or {}
    if comp.get("different_kinds"):
        lines.append("Provider comparison: better provider is unknown (%s)." % comp.get("reason", "different kinds of work"))
    elif comp.get("better_provider") == "unknown":
        lines.append("Provider comparison: better provider is unknown (%s)." % comp.get("reason", "insufficient data"))
    elif comp.get("better_provider") == "tied":
        lines.append("Provider comparison: providers are tied (%s)." % comp.get("reason", ""))
    else:
        lines.append("Provider comparison: %s leads on shared kinds (%s)." % (comp.get("better_provider"), comp.get("reason", "")))
    return "\n".join(lines)


# ---- CLI -------------------------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description="Route journal of starts, outcomes and daily counts.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    card_p = sub.add_parser("card", help="print counts by kind, provider and model")
    card_p.add_argument("--days", type=float, default=None, help="only include entries within the last N days")
    card_p.add_argument("--journal", default=None, help="path to route_journal.jsonl (default: RM_ROUTE_JOURNAL or live)")
    card_p.add_argument("--json", action="store_true", dest="as_json", help="print the card as JSON")
    args = ap.parse_args(argv)

    p = journal_path(args.journal)
    if args.cmd == "card":
        unreadable = []
        try:
            entries = read_entries(p, unreadable=unreadable)
        except OSError as exc:
            print("%s: route journal %s could not be read: %s" % (CNL, p, exc), file=sys.stderr)
            return 3
        card = build_card(entries, days=args.days)
        if unreadable:
            card["unreadable_lines"] = len(unreadable)
        if args.as_json:
            print(json.dumps(card, indent=2, allow_nan=False))
        else:
            print(format_card(card))
            if unreadable:
                print("Note: skipped %d unreadable journal line(s)." % len(unreadable), file=sys.stderr)
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
