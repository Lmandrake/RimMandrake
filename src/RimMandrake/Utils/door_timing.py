#!/usr/bin/env python3
"""The publish door's own timing record: one JSON line per publish, appended to a file outside the repo.

Item RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH, part 2. The measurement of 2026-12-02
(design/specs/2026-12-02-publish-wait-measured/measurement.md) had to read agent transcripts, because the door wrote no
record. Page: design/specs/2026-12-01-publish-door-delta/boundary.md, door_keeps_a_timing_record.

    rec = begin(top)                 publish.publish() opens one record
    note(lane=..., slot_wait_s=...)  any part of the door adds a field
    add(key, seconds)                adds seconds to a field (several waits of one publish)
    check(kind, test, s, wait_s, rc) one door check ran
    selected(test, why)              why the door selected a pipeline test
    finish(rec, result)              appends the line; never raises

The line: start (UTC ISO), run (the helper's unit, else the seat), clone, lane ("independent", "wide" or "none"),
candidate, base and changed_paths (the plan checked by the door, when available),
slot_wait_s (the wait for a tree-check slot), tree_wait_s (the wait for an independent tree), checks ([{kind, test, s,
wait_s, rc}]: s the check's own seconds, wait_s its wait for a check slot), pipeline_selected ({test: why}), result
("PUBLISHED <sha>", "REFUSED: <first line>" or "ERROR: <type>"), total_s.

Where: PUBLISH_TIMING_LOG names the file (tests set it; empty means unset). Else, for a clone that holds the door's code
and outside a selftest, <agent storage root>/logs/rimmandrake/publish_door.jsonl (the root from
~/dev/Lodestar/bin/lib/agent_storage.py). A fixture repo writes nothing. A record that cannot be written prints one
WARNING line; the publish goes on.
"""
import datetime
import json
import os
import subprocess
import sys
import threading
import time

LOG_ENV = "PUBLISH_TIMING_LOG"
LOG_REL = os.path.join("logs", "rimmandrake", "publish_door.jsonl")
STORAGE_HELPER = os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")
# budget: danger=a hung helper (its home is on D:, a slow drvfs mount) holds the publish; longest=0.3 s (2026-12-02); 100x
STORAGE_TIMEOUT_S = 30
SWALLOW = (OSError, ValueError, TypeError, subprocess.SubprocessError)   # what a record failure may raise: printed, never raised

_STACK = []
_LOCK = threading.Lock()
_ROOT = []      # the storage root once read: one helper start per process (a run's return asks for the path six times)


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _run_name():
    for k in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT"):
        if os.environ.get(k, "").strip():
            return os.environ[k].strip()
    seat = os.environ.get("RIMFLOW_SEAT", "").strip()
    return ("seat:" + seat) if seat else "unknown"


def begin(top):
    rec = {"start": _now_iso(), "run": _run_name(), "clone": os.path.basename(os.path.realpath(top)),
           "top": top, "lane": "none", "slot_wait_s": 0.0, "tree_wait_s": 0.0, "checks": [],
           "pipeline_selected": {}, "result": None, "_t0": time.monotonic()}
    _STACK.append(rec)
    return rec


def current():
    return _STACK[-1] if _STACK else None


def note(**kw):
    rec = current()
    if rec is not None:
        with _LOCK:
            rec.update(kw)


def add(key, seconds):
    rec = current()
    if rec is not None:
        with _LOCK:
            rec[key] = round(rec.get(key, 0.0) + float(seconds), 2)


def check(kind, test, seconds, wait_s, rc):
    rec = current()
    if rec is not None:
        with _LOCK:
            rec["checks"].append({"kind": kind, "test": test, "s": round(float(seconds), 2),
                                  "wait_s": round(float(wait_s), 2), "rc": rc})


def selected(test, why):
    rec = current()
    if rec is not None:
        with _LOCK:
            rec["pipeline_selected"][test] = why


def result_of_refusal(e):
    return "REFUSED: " + ((str(e).strip().splitlines() or [""])[0])[:300]   # cut-ok: a label; the door prints the whole refusal


def _holds_the_door(top):
    return os.path.isfile(os.path.join(top, "src", "RimMandrake", "Utils", "publish.py"))


def log_path(top):
    """-> the file this publish appends to, or None (a fixture repo or a selftest with no file named)."""
    named = os.environ.get(LOG_ENV, "").strip()
    if named:
        return named
    if os.environ.get("RM_UNDER_SELFTEST") or not _holds_the_door(top):
        return None
    if not _ROOT:
        r = subprocess.run([sys.executable, STORAGE_HELPER], capture_output=True, text=True, timeout=STORAGE_TIMEOUT_S)
        root = r.stdout.strip()
        if r.returncode or not root:
            raise OSError("the agent storage root could not be read (%s exit %d: %s)"
                          % (STORAGE_HELPER, r.returncode, (r.stderr or "").strip()[:200]))   # cut-ok: a warning's cause
        _ROOT.append(root)
    return os.path.join(_ROOT[0], LOG_REL)


def _append(path, line):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:       # one write of one line under PIPE_BUF-free append: whole lines
        f.write(line)


def finish(rec, result):
    """Close `rec` with `result` and append its line. Never raises for a record that cannot be written. -> (path, None)
    when the line was written, (None, "not asked: ...") when no record is kept here, (None, "unwritten: ...") when it
    could not be written (one WARNING line said so)."""
    if rec in _STACK:
        _STACK.remove(rec)
    try:
        rec["result"] = result
        rec["total_s"] = round(time.monotonic() - rec.pop("_t0", time.monotonic()), 2)
        path = log_path(rec.pop("top", "."))
        if path is None:
            return None, "not asked: a fixture repo or a selftest with no %s" % LOG_ENV
        _append(path, json.dumps(rec, sort_keys=True) + "\n")
        return path, None
    except SWALLOW as e:
        try:
            print("WARNING: the door's timing record was not written (%s); the publish goes on" % e, flush=True)
        except (OSError, ValueError):
            pass  # The warning stream itself can be unavailable.
        return None, "unwritten: %s" % e
