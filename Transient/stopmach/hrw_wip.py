#!/usr/bin/env python3
"""selftest_handoff_record_writers.py - verify §7 shadow writers match measure.py + census() with zero gaps.

Design: design/specs/2026-12-06-pipeline-integration/design.md §7 and §9.
Item: RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY.
Every test writes only temporary Conductor logs and temporary hand-off journals (never live files).
Exit 0 all pass; 1 a test failed (named).
"""
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import handoff_record as HR  # noqa: E402

os.environ["RM_UNDER_SELFTEST"] = "1"
T0 = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
TS = T0.timestamp()
FAILS = []
TMP = tempfile.mkdtemp(prefix="selftest_handoff_writers_")
_MEASURE = None
LIVE = False      # the second pass: every writer live in the writer state file beside the test journal (§7, 0.1.1)
os.environ.pop("RM_HANDOFF_WRITERS", None)


def _env_ctx(tag):
    """Prepare isolated temp log + temp handoff journal + temp dispatcher state for one writer test."""
    d = os.path.join(TMP, tag + ("_live" if LIVE else ""))
    os.makedirs(d, exist_ok=True)
    log_p = os.path.join(d, "conductor_log.md")
    j_p = os.path.join(d, "handoffs.jsonl")
    open(log_p, "w", encoding="utf-8").close()
    # each pass pins every writer's state beside the test journal, so a cutover in the table's start states (work_bundle
    # went live in the table on 2026-12-14) leaves the shadow pass testing the shadow branch
    t = HR.load_routes()
    state = "live" if LIVE else "shadow"
    with open(os.path.join(d, HR.WRITERS_FILE), "w", encoding="utf-8") as f:
        json.dump({"writers": {w: {"state": state, "since": HR.iso(T0 - dt.timedelta(hours=1)), "why": "test",
                                   "by": "selftest"} for w in t["writers"]}, "last": {}}, f)
    return d, log_p, j_p


def _with_env(env_updates, fn):
    saved = {k: os.environ.get(k) for k in env_updates}
    try:
        for k, v in env_updates.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return fn()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def run(fn):
    name = fn.__name__[2:] + ("_live" if LIVE else "")
    try:
        fn()
        print("PASS %s" % name)
    except Exception as e:  # noqa: BLE001
        FAILS.append(name)
        print("FAIL %s: %s: %s" % (name, type(e).__name__, e))


def t_relay_ends_reads_the_journal_for_a_run_end_with_no_old_line():
    """A live launcher writes no DETACHED RUN ENDED line for a record that a program takes, so the relay of another
    host's run ends must read the journal too, or it writes the same end (and its wake) at every beat."""
    import run_host as RH
    d, log_p, j_p = _env_ctx("relay")
    ended = {"unit": "rm-detached-steve-killed-1", "item": "RIMMANDRAKE_FAKE_RELAY", "ended": TS - 60,
             "state": "killed", "result": "exit-code"}
    calls = []

    def go():
        orig = (RH.door, RH.host_ends, RH._class_relayed, RH.wakes_here)
        RH.door = lambda h: True
        RH.host_ends = lambda h, since, runner: [dict(ended)]
        RH._class_relayed = lambda x, now: calls.append(x["unit"])
        RH.wakes_here = lambda x: False
        try:
            RH.relay_ends("stevedesktop", now=TS, log_path=log_p)
            RH.relay_ends("stevedesktop", now=TS + 300, log_path=log_p)
        finally:
            RH.door, RH.host_ends, RH._class_relayed, RH.wakes_here = orig

    _with_env({"RM_CONDUCTOR_LOG": log_p, "RM_HANDOFF_JOURNAL": j_p, "RM_DISPATCHER_STATE": d}, go)
    assert calls == ["rm-detached-steve-killed-1"], "the relay wrote the run end %d times: %r" % (len(calls), calls)


def t_host_ends_script_carries_the_hosts_end_record():
    """run_host._ENDS_PY, run as the host runs it, gives each finished run its own hand-off record (END_FIELDS)."""
    import subprocess
    import run_host as RH
    d, log_p, j_p = _env_ctx("ends_script")
    unit = "rm-detached-steve-ends-1"
    os.makedirs(os.path.join(d, "detached"), exist_ok=True)
    with open(os.path.join(d, "detached", unit + ".json"), "w", encoding="utf-8") as f:
        json.dump({"unit": unit, "item": "RIMMANDRAKE_FAKE_ENDS", "seat": "BENCH", "status": "finished",
                   "ended": TS - 30, "result": "killed: success", "conductor_text": "x"}, f)
    _with_env({"RM_HANDOFF_JOURNAL": j_p}, lambda: HR.shadow_write(
        {"writer": "detached_helper", "kind": "direct line run ended", "outcome": "info", "reason": "-",
         "ticket": "none", "ticket_state": "none", "about": "run:" + unit, "evidence": "run:" + unit,
         "text": "DETACHED RUN ENDED: run:" + unit}, now=TS - 30))
    env = dict(os.environ, RM_DISPATCHER_STATE=d, RM_HANDOFF_JOURNAL=j_p)
    out = subprocess.run([sys.executable, "-c", RH._ENDS_PY % float(TS - 3600)], cwd=REPO, env=env,
                         capture_output=True, text=True, timeout=120)  # budget: class=python-start (hang guard)
    assert out.returncode == 0, out.stderr[-800:]
    ends = json.loads(out.stdout.strip().splitlines()[-1])
    mine = [x for x in ends if x.get("unit") == unit]
    assert len(mine) == 1 and (mine[0].get("end_record") or {}).get("kind") == "direct line run ended", ends
    assert set(mine[0]["end_record"]) == set(RH.END_FIELDS), mine[0]["end_record"]


def t_a_live_writer_writes_no_old_line_off_the_conductor():
    """Every §7 writer site, each writer live (LIVE): its record first, its old line only for a record to the Conductor
    or the user (handoff_record.old_line_owed)."""
    assert LIVE, "runs in the live pass"
    shadow_write = HR.shadow_write
    early_lines = []

    def check_record_order(record, *args, **kwargs):
        # Read before the real write. The fixtures use distinct texts in each log.
        with open(os.environ["RM_CONDUCTOR_LOG"], encoding="utf-8") as f:
            before = " ".join(f.read().split())
        rec, result = shadow_write(record, *args, **kwargs)
        if rec is not None and rec["to"] in HR.KEEPS_OLD_LINE:
            text = " ".join(record["text"].split())
            if text and text in before:
                early_lines.append((rec["writer"], text))
        return rec, result

    for fn in (t_work_bundle_other_lines_shadow_and_match_census):
        try:
            with patch.object(HR, "shadow_write", side_effect=check_record_order):
                fn()
            assert not early_lines, "old line appeared before its handoff record: %r" % (early_lines,)
        except AssertionError as e:
            raise AssertionError("%s: %s" % (fn.__name__[2:], e))


def main():
    global LIVE
    for fn in (
            ):
        run(fn)
    LIVE = True       # the same writers, each live: the old line only beside a record to the Conductor or the user
    for fn in (
            t_a_live_writer_writes_no_old_line_off_the_conductor,
            t_relay_ends_reads_the_journal_for_a_run_end_with_no_old_line,
            t_host_ends_script_carries_the_hosts_end_record,
    ):
        run(fn)
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED: %s" % ", ".join(FAILS))
        return 1
    print("ALL PASS (%s)" % os.path.basename(__file__))
    return 0


if __name__ == "__main__":
    sys.exit(main())
