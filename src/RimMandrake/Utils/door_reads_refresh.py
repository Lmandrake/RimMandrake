#!/usr/bin/env python3
"""Keep the door's read records fresh on origin/main, so a wide publish runs only the tests that its change touches.

Item RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH, part 3. A read record (door_reads.py) decides
only while every .py file that its test read has the same blob as the change's base. A landing that changes a hub
module makes the records of most tests stale, and then the next wide publish runs them all: about 144 of its about 220
tests on 2026-12-02 (design/specs/2026-12-02-publish-wait-measured/measurement.md). This run, on a timer, runs each
pipeline test whose records cannot decide at origin/main, on a full checkout of origin/main, through the door's own
check runner (publish._run_tree_checks: the same hook, the same environment, the same record), so its green run leaves
a fresh record. A stale record never decides at the door: this run does not change that rule.

    door_reads_refresh.py run [--top DIR]    one refresh (the timer rm-door-reads-refresh runs it in the ops deploy)
    door_reads_refresh.py show               print the last reading

It takes no tree-check slot. It starts a batch of BATCH tests only while the machine's load is under its line
(treecheck_slots.load_over: machine_load_per_core in list_dispatch.json); over the line, or with the load unreadable,
it stops and says why, and the next run goes on. Each test also waits for a check slot (treecheck_slots.check_slot),
as every door check does. A test red in its batch and red again alone raises the publish incident
(publish.tree_red_alarm, `publish:tree_red:<test>`) with the commit range of origin/main since the last finished
refresh, and keeps no record. Reading: <RM_ROOT>/door-reads-refresh/reading.json.
Exit: 0 finished (or another refresh holds the lock), 1 a red raised the alarm, 3 could not look (the fetch, the
checkout or the test list failed), 4 stopped at the load line.
Page: design/specs/2026-12-01-publish-door-delta/boundary.md (refresh_keeps_records_fresh,
refresh_red_raises_the_door_alarm).
"""
import argparse
from contextlib import ExitStack
import datetime
import fcntl
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import door_reads as DR          # noqa: E402
import publish as P              # noqa: E402
import treecheck_slots           # noqa: E402

STATE = "door-reads-refresh"     # under RM_ROOT: reading.json, state.json, refresh.lock
# budget: danger=a refresh that goes on after the load crosses the line adds its checks to a busy machine; the line is
# budget: read before each batch; 6 is the door's own pool (_run_tree_checks), so a batch is one pass of it
BATCH = 6
# a peer's fetch or push in the same clone won the ref update (the ops deploy is shared by many timers; rm-door-reads-
# refresh exit 3 on 2026-12-03 14:13 PST). As land.sh: three losses in a row are a real fetch fault.
FETCH_RACE_WORDS = ("incorrect old value provided", "cannot lock ref")
FETCH_TRIES = 3


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _write_json(path, doc):
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), None
    except FileNotFoundError:
        return {}, "none yet"
    except (OSError, ValueError) as e:
        return {}, "unreadable: %s" % e


def _load_stop():
    """-> None while the machine is under its load line, else why the refresh stops now."""
    over, why = treecheck_slots.load_over()
    if over is False:
        return None
    return ("the load is at or over its line: %s" % why) if over else ("the load could not be read: %s" % why)


def _fetch(top):
    """git fetch, tried again only when a peer in the same clone won the ref update. -> the last result."""
    for n in range(1, FETCH_TRIES + 1):
        r = P.run(top, "fetch", "-q", P.REMOTE, check=False)
        if not (r.returncode and n < FETCH_TRIES and any(w in (r.stderr or "") for w in FETCH_RACE_WORDS)):
            return r
        time.sleep(n)   # a pause, not a limit: lets the other writer finish its ref update


def _states(store, tests, blobs):
    return {c["test"]: DR.freshness(store, c["test"], blobs)[0] for c in tests}


def _run(tree, checks, timeout_s):
    """-> ({test: output} of the red tests, or {}): one pass of the door's runner over `checks`."""
    try:
        P._run_tree_checks(tree, {"checks": checks, "timeout_s": timeout_s}, what="pipeline check", base=None,
                           committed=True)
        return {}
    except P.Refuse as e:
        return {t: e.outputs.get(t, str(e)) for t in (e.reds or [c["test"] for c in checks])}


def refresh(top, *, state_dir=None, alarm=None, fetch=True, batch=BATCH, say=print):
    """One refresh of the read records of `top`'s origin/main. -> the reading (also written to reading.json)."""
    state_dir = state_dir or os.path.join(P.RM_ROOT, STATE)
    os.makedirs(state_dir, exist_ok=True)
    alarm = alarm or P.tree_red_alarm
    t0 = time.monotonic()
    reading = {"at": _now(), "sha": None, "prev_sha": None, "tests": 0, "fresh_before": 0, "stale_before": 0,
               "none_before": 0, "blind": 0, "ran": [], "made_fresh": 0, "red": [], "flaky": [], "stopped": None,
               "could_not_look": None}
    lock = os.open(os.path.join(state_dir, "refresh.lock"), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            reading["stopped"] = "another refresh holds the lock"
            say("door_reads_refresh: another refresh holds the lock; nothing done")
            return reading
        state, _why = _read_json(os.path.join(state_dir, "state.json"))
        reading["prev_sha"] = state.get("sha")
        stop = _load_stop()
        if stop:
            reading["stopped"] = stop
        else:
            _refresh_tree(top, reading, alarm, fetch, batch, say)
        if reading["sha"] and not reading["stopped"] and not reading["could_not_look"]:
            _write_json(os.path.join(state_dir, "state.json"), {"sha": reading["sha"], "at": reading["at"]})
        reading["seconds"] = round(time.monotonic() - t0, 1)
        _write_json(os.path.join(state_dir, "reading.json"), reading)
        say("door_reads_refresh: %d tests at origin/main %s: %d fresh, %d stale, %d with no record, %d blind before; "
            "ran %d, made %d fresh, %d red, %d flaky%s in %.0f s"
            % (reading["tests"], (reading["sha"] or "?")[:12], reading["fresh_before"], reading["stale_before"]
               - reading["none_before"], reading["none_before"], reading["blind"], len(reading["ran"]),
               reading["made_fresh"], len(reading["red"]), len(reading["flaky"]),
               "; STOPPED: %s" % reading["stopped"] if reading["stopped"] else
               "; COULD NOT LOOK: %s" % reading["could_not_look"] if reading["could_not_look"] else "",
               reading["seconds"]))
        return reading
    finally:
        os.close(lock)


def _refresh_tree(top, reading, alarm, fetch, batch, say):
    if fetch:
        r = _fetch(top)
        if r.returncode:
            reading["could_not_look"] = "git fetch: %s" % (r.stderr or "").strip()
            return
    r = P.run(top, "rev-parse", "--verify", "refs/remotes/%s/%s" % (P.REMOTE, P.BRANCH), check=False)
    sha = (r.stdout or "").strip()
    if r.returncode or not sha:
        reading["could_not_look"] = "no %s/%s in %s" % (P.REMOTE, P.BRANCH, top)
        return
    reading["sha"] = sha
    store = os.path.join(P.RM_ROOT, P.DOOR_READS)
    with ExitStack() as checkout:
        try:
            tree = checkout.enter_context(
                P.full_head_tree(top, rev=sha, what="origin/main", lands=True, lane=P.REFRESH_LANE)
            )
        except (P.Refuse, OSError) as e:
            reading["could_not_look"] = "origin/main checkout: %s" % e
            return
        cfg = P.pipeline_cfg(tree)
        if not cfg:
            reading["could_not_look"] = "origin/main %s holds no pipeline test list" % sha[:12]
            return
        live = set(cfg.get("live_excluded", {}))
        tests = [c for c in cfg.get("tests", ()) if c["test"] not in live]
        blobs = DR.tree_blobs(lambda *a: P.run(tree, *a, check=False), "HEAD")
        before = _states(store, tests, blobs)
        todo = [c for c in tests if before[c["test"]] in ("stale", "none")]
        reading.update(tests=len(tests), fresh_before=sum(v == "fresh" for v in before.values()),
                       stale_before=len(todo), none_before=sum(v == "none" for v in before.values()),
                       blind=sum(v == "blind" for v in before.values()))
        timeout_s = cfg.get("timeout_s", P.CHECK_CAP_S)
        prev = reading["prev_sha"]
        span = ("origin/main %s..%s" % (prev[:12], sha[:12])) if prev else \
            "origin/main up to %s (no earlier finished refresh)" % sha[:12]
        for i in range(0, len(todo), batch):
            stop = _load_stop()
            if stop:
                reading["stopped"] = stop
                break
            part = todo[i:i + batch]
            reading["ran"] += [c["test"] for c in part]
            for test, _out in sorted(_run(tree, part, timeout_s).items()):
                c = next(x for x in part if x["test"] == test)
                again = _run(tree, [c], timeout_s)
                if not again:
                    reading["flaky"].append(test)
                    say("door_reads_refresh: FLAKY %s: red in its batch, green alone (no alarm; its record is kept)"
                        % test)
                    continue
                reading["red"].append(test)
                fails = P.red_reading(again.get(test, "")) or ["no FAIL line"]
                alarm(top, test, "red in the read-record refresh on %s: %s" % (span, " | ".join(fails)))
        after = _states(store, todo, blobs)
        reading["made_fresh"] = sum(after[c["test"]] == "fresh" for c in todo)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--top", default=None, help="the clone whose origin/main is refreshed (default: this repo)")
    sub.add_parser("show")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(line_buffering=True)
    if a.cmd == "show":
        doc, why = _read_json(os.path.join(P.RM_ROOT, STATE, "reading.json"))
        print(json.dumps(doc, indent=1, sort_keys=True) if doc else "no reading: %s" % why)
        return 0 if doc else 3
    P.install_term_handlers()
    top = a.top or P.toplevel(os.path.dirname(os.path.abspath(__file__)))
    try:
        reading = refresh(top)
    except (P.Refuse, OSError) as e:
        print("door_reads_refresh: COULD NOT LOOK: %s" % e)
        return 3
    if reading["red"]:
        return 1
    if reading["could_not_look"]:
        return 3
    if reading["stopped"] and reading["stopped"] != "another refresh holds the lock":
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
