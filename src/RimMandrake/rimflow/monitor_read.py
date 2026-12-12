#!/usr/bin/env python3
"""monitor_read.py - shared reading helper for alarm monitors (Class 1 clean-up).

Page: design/specs/2026-12-11-shared-reading-helper/boundary.md
Tests: src/RimMandrake/rimflow/selftest_monitor_read.py
Item: RIMMANDRAKE_CLEAN_SHARED_READING_HELPER_FOR_ALARM_MONITORS

Provides one shared read-and-alarm layer built on probe_result.py:
  1. Retries once on transient read errors (OSError / ENOMEM / TimeoutExpired / transient command output).
  2. Keeps the four answers apart: value(x) (including 0), empty(), could_not_look(cause), failed(cause).
  3. Builds each alarm reason from the live state and newest refusal, never from an oldest superseded refusal
     or a closed ticket.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import probe_result as PR  # noqa: E402
from probe_result import Answer, KINDS, NotAnswered, could_not_look, empty, failed, value  # noqa: E402,F401

# budget: danger=a single transient 9p ENOMEM or git ref-lock race rings a false outage alarm (78 kernel ENOMEM
# budget: lines in 24 h on 2026-12-02; 1 of 64 rm-door-reads-refresh runs lost a ref race on 2026-12-03); one
# budget: 0.2 s retry rides out a passing hiccup without stalling any tick.
RETRY_DELAY_S = 0.2
# budget: danger=a hung git inspection inside a wake/monitor check stalls the wake; local git rev-list/status on a
# budget: single clone normally takes <1 s.
GIT_CALL_S = 30
CLOSED_STATES = frozenset(("done", "dropped", "superseded"))

_VERDICT_PHRASES = {
    "holds": "holds, but `rimflow close` refused it (the stop is the close, not the check)",
    "fails": "still fails",
    "unmeasured": "is unmeasured",
    "could_not_look": "could not look",
    "failed": "failed to run",
}


def _delay(delay_s):
    return RETRY_DELAY_S if delay_s is None else float(delay_s)


def _cause(label, err):
    msg = "%s: %s" % (type(err).__name__, err) if not isinstance(err, str) else err
    return ("%s: %s" % (label, msg)) if label else msg


def _wrap_value(raw, *, empty_if_empty_seq=False):
    """Wrap a looked result without ever confusing 0/False with empty()."""
    if isinstance(raw, Answer):
        return raw
    if empty_if_empty_seq and isinstance(raw, (list, tuple, set, frozenset)) and len(raw) == 0:
        return empty()
    return value(raw)


def read_with_retry(fn, *, retries=1, delay_s=None, retry_on=None, empty_if_empty_seq=False, sleep=time.sleep,
                    label=None):
    """Call `fn()` with at most `retries` retries (default 1) on transient read errors -> probe_result.Answer.

    OSError and subprocess.TimeoutExpired classify as `could_not_look` and retry once.
    ValueError / LookupError / TypeError / other exceptions classify as `failed` (retried only if retry_on says so).
    A returned Answer passes through; a `could_not_look` Answer (or one matching retry_on) is retried.
    """
    wait_s = _delay(delay_s)
    tries = max(1, 1 + int(retries))
    last = None
    for attempt in range(tries):
        try:
            ans = _wrap_value(fn(), empty_if_empty_seq=empty_if_empty_seq)
        except (OSError, subprocess.TimeoutExpired) as err:
            ans = could_not_look(_cause(label, err))
        except Exception as err:  # noqa: BLE001
            ans = failed(_cause(label, err))
        if ans.ok:
            return ans
        last = ans
        should_retry = (ans.kind == "could_not_look") if retry_on is None else bool(retry_on(ans))
        if attempt + 1 < tries and should_retry:
            if wait_s > 0:
                sleep(wait_s)
            continue
        return ans
    return last


def read_text(path, *, retries=1, delay_s=None, missing="could_not_look", encoding="utf-8", errors="strict",
              sleep=time.sleep):
    """Read a text file with one retry -> Answer(value=str | empty | could_not_look | failed)."""
    p = str(path)
    wait_s = _delay(delay_s)
    tries = max(1, 1 + int(retries))
    for attempt in range(tries):
        try:
            with open(p, encoding=encoding, errors=errors) as fh:
                return value(fh.read())
        except FileNotFoundError as err:
            if missing == "empty":
                return empty()
            ans = could_not_look("%s: %s" % (p, err))
            retryable = True
        except UnicodeDecodeError as err:
            ans = failed("%s: %s" % (p, err))
            retryable = True
        except OSError as err:
            ans = could_not_look("%s: %s" % (p, err))
            retryable = True
        if attempt + 1 < tries and retryable:
            if wait_s > 0:
                sleep(wait_s)
            continue
        return ans
    return could_not_look("%s: unread" % p)


def read_json(path, *, retries=1, delay_s=None, missing="could_not_look", expect=None, encoding="utf-8",
              sleep=time.sleep):
    """Read and parse a JSON file with one retry -> Answer(value=doc | empty | could_not_look | failed).

    `missing="empty"` returns empty() on FileNotFoundError; `missing="could_not_look"` retries once then returns
    could_not_look. Invalid JSON or a type failing `expect` returns failed() (after one retry for torn writes).
    """
    p = str(path)
    wait_s = _delay(delay_s)
    tries = max(1, 1 + int(retries))
    for attempt in range(tries):
        try:
            with open(p, encoding=encoding) as fh:
                doc = json.load(fh)
        except FileNotFoundError as err:
            if missing == "empty":
                return empty()
            ans = could_not_look("%s: %s" % (p, err))
            retryable = True
        except OSError as err:
            ans = could_not_look("%s: %s" % (p, err))
            retryable = True
        except ValueError as err:
            ans = failed("%s: %s" % (p, err))
            retryable = True
        else:
            if expect is not None and not isinstance(doc, expect):
                return failed("%s: expected %s, got %s" % (p, getattr(expect, "__name__", expect), type(doc).__name__))
            return value(doc)
        if attempt + 1 < tries and retryable:
            if wait_s > 0:
                sleep(wait_s)
            continue
        return ans
    return could_not_look("%s: unread" % p)


def read_cmd(run_fn, *, retries=1, delay_s=None, transient_words=(), sleep=time.sleep, label="command"):
    """Run a command callable returning a CompletedProcess-like object, retrying transient errors -> Answer.

    returncode == 0 -> value(proc).
    OSError, TimeoutExpired, or non-zero matching transient_words -> retried, then could_not_look(cause).
    Other non-zero returncode -> failed(cause).
    """
    wait_s = _delay(delay_s)
    tries = max(1, 1 + int(retries))
    words = tuple(w.lower() for w in transient_words if w)
    for attempt in range(tries):
        try:
            res = run_fn()
        except (OSError, subprocess.TimeoutExpired) as err:
            ans = could_not_look(_cause(label, err))
            retryable = True
        else:
            if res.returncode == 0:
                return value(res)
            err_txt = (getattr(res, "stderr", "") or getattr(res, "stdout", "") or "").strip()
            low = err_txt.lower()
            is_transient = bool(words and any(w in low for w in words))
            detail = "%s (rc=%s): %s" % (label, res.returncode, err_txt or "no output")
            ans = could_not_look(detail) if is_transient else failed(detail)
            retryable = is_transient
        if attempt + 1 < tries and retryable:
            if wait_s > 0:
                sleep(wait_s)
            continue
        return ans
    return could_not_look("%s: unread" % label)


def _entry_ts(entry):
    if not isinstance(entry, dict):
        return None
    for key in ("at", "ts", "time"):
        raw = entry.get(key)
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            return float(raw)
    return None


def newest_refusal(entries, *, after=None):
    """Pick the newest applicable refusal from `entries` by timestamp, never the oldest.

    Each entry is a dict with optional `at` (numeric epoch), `outcome` (defaults to `"refused"`), and `why`.
    If a newer non-refusal entry has a timestamp >= the newest refusal's timestamp, or if `after` is strictly
    greater than the newest refusal's timestamp, returns None (work moved on).
    """
    ordered = []
    for idx, entry in enumerate(entries or ()):
        if not isinstance(entry, dict):
            continue
        ts = _entry_ts(entry)
        key_id = str(entry.get("id") or "")
        ordered.append((ts if ts is not None else -1.0, idx, key_id, entry))
    if not ordered:
        return None
    ordered.sort(key=lambda item: (item[0], item[2], item[1]))
    newest_ts, _, _, newest = ordered[-1]
    outcome = newest.get("outcome", "refused")
    if outcome != "refused":
        return None
    if after is not None and isinstance(after, (int, float)) and newest_ts >= 0.0 and float(after) > newest_ts:
        return None
    return newest


def is_still_open(state, closed_states=CLOSED_STATES):
    """True when `state` is not in `closed_states` (done / dropped / superseded)."""
    if state is None:
        return True
    return str(state).strip().lower() not in closed_states


def live_verdict_phrase(verdict, *, default_missing="still fails"):
    """Render a live verdict or probe_result.Answer into alarm prose without collapsing blind/failed into 'still fails'."""
    if isinstance(verdict, Answer):
        if verdict.kind == "could_not_look":
            return "could not look (%s)" % verdict.cause
        if verdict.kind == "failed":
            return "failed (%s)" % verdict.cause
        if verdict.kind == "empty":
            return "empty set (looked)"
        return str(verdict.value)
    if verdict is None:
        return default_missing
    key = str(verdict).strip().lower()
    if key in _VERDICT_PHRASES:
        return _VERDICT_PHRASES[key]
    return default_missing


def build_alarm_reason(subject, live_reading, *, refusals=(), after=None, state=None, closed_states=CLOSED_STATES,
                       why=None, smallest=None):
    """Build a structured alarm reason from live state, never from a closed ticket or superseded old refusal.

    Returns None when `state` is closed. Otherwise returns a dict with `subject`, `kind`, `reason`, `refusal`,
    `smallest`.
    """
    if not is_still_open(state, closed_states=closed_states):
        return None
    active_refusal = newest_refusal(refusals, after=after) if refusals else None
    if isinstance(live_reading, Answer):
        kind = live_reading.kind
        if kind == "could_not_look":
            body = "COULD NOT LOOK: %s" % live_reading.cause
        elif kind == "failed":
            body = "FAILED: %s" % live_reading.cause
        elif kind == "empty":
            body = "empty set (looked)"
        else:
            body = "value=%r" % (live_reading.value,)
    else:
        kind = str(live_reading) if live_reading is not None else "unknown"
        body = live_verdict_phrase(live_reading, default_missing="not read")
    parts = [body]
    if active_refusal is not None and active_refusal.get("why"):
        parts.append("newest refusal (%s): %s" % (active_refusal.get("id") or "?", active_refusal["why"]))
    elif why:
        parts.append(str(why))
    return {
        "subject": subject,
        "kind": kind,
        "reason": "; ".join(parts),
        "refusal": active_refusal,
        "smallest": smallest,
    }


def _git_local(path, *args):
    return subprocess.run(["git", "-C", str(path)] + list(args), capture_output=True, text=True, timeout=GIT_CALL_S,
                          stdin=subprocess.DEVNULL)


def _dirty_paths_from_porcelain(stdout):
    recs = stdout.split("\0")
    paths, i = [], 0
    while i < len(recs):
        entry = recs[i]
        i += 1
        if len(entry) >= 4:
            if entry[0] in "RC":
                i += 1
            rel = entry[3:]
            if not rel.endswith((".dll", ".dll.srchash")):
                paths.append(rel)
    return paths


def check_clone_live(path, *, check_fn=None, retries=1, delay_s=None, sleep=time.sleep):
    """Live-check whether a git clone on disk holds unlanded commits or dirty files -> Answer.

    Returns:
      empty()               - clone is clean and all commits are on origin/main (or mirror)
      value(risks: list)    - real unlanded commits or uncommitted files remain
      could_not_look(cause) - git or scratch_clone could not read the clone after retry
      failed(cause)         - unexpected failure while inspecting the clone
    """
    p = Path(path)
    if check_fn is not None:
        ans = read_with_retry(lambda: check_fn(p), retries=retries, delay_s=delay_s, sleep=sleep, label=str(p))
        if not ans.ok:
            return ans
        raw = ans.value
        risks = raw[0] if isinstance(raw, tuple) and len(raw) == 2 and isinstance(raw[0], list) else raw
        if isinstance(risks, list):
            if any(str(r).startswith("unreadable") for r in risks):
                return could_not_look("; ".join(str(r) for r in risks))
            return empty() if not risks else value(risks)
        return failed("%s: unexpected clone check result %r" % (p, risks))

    # First check local git status and ancestry against this clone's origin/main (handles detached HEAD on origin/main).
    st = read_cmd(lambda: _git_local(p, "status", "--porcelain=v1", "-z", "--untracked-files=normal"),
                  retries=retries, delay_s=delay_s, sleep=sleep, label="git status %s" % p)
    if not st.ok:
        return st
    dirty = _dirty_paths_from_porcelain(st.value.stdout)
    ref = read_cmd(lambda: _git_local(p, "rev-parse", "--verify", "refs/remotes/origin/main"),
                   retries=retries, delay_s=delay_s, sleep=sleep, label="git rev-parse origin/main %s" % p)
    local_ahead = None
    if ref.ok:
        rev = read_cmd(
            lambda: _git_local(p, "rev-list", "--exclude=refs/remotes/*", "--exclude=refs/tags/*",
                               "--exclude=refs/heads/backup/*", "--all", "--not", "refs/remotes/origin/main"),
            retries=retries, delay_s=delay_s, sleep=sleep, label="git rev-list %s" % p)
        if not rev.ok:
            return rev
        local_ahead = [ln for ln in rev.value.stdout.splitlines() if ln.strip()]
        if not local_ahead and not dirty:
            return empty()

    # If local origin/main is behind HEAD or missing, consult scratch_clone.clone_unlanded (checks mirror + GitHub tip).
    utils_dir = os.path.join(os.path.dirname(HERE), "Utils")
    if utils_dir not in sys.path:
        sys.path.insert(0, utils_dir)
    try:
        import scratch_clone as SC
        sc_ans = read_with_retry(lambda: SC.clone_unlanded(p)[0], retries=retries, delay_s=delay_s, sleep=sleep,
                                 label="clone_unlanded %s" % p)
        if sc_ans.ok:
            risks = list(sc_ans.value)
            if any(str(r).startswith("unreadable") for r in risks):
                return could_not_look("; ".join(str(r) for r in risks))
            return empty() if not risks else value(risks)
    except Exception:  # noqa: BLE001 - fall back to local git reading below when no mirror exists
        pass

    risks = []
    if local_ahead:
        risks.append("%d commit(s) on no remote" % len(local_ahead))
    if dirty:
        risks.append("%d uncommitted file(s)" % len(dirty))
    if risks:
        return value(risks)
    if local_ahead is None:
        return could_not_look("%s: no origin/main or mirror to judge commits against" % p)
    return empty()
