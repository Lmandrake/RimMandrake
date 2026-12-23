#!/usr/bin/env python3
"""Refresh stale, missing and blind pipeline read records on a full checkout of origin/main.

The timed job uses the door's check runner and records each completed attempt at the exact tip. A green run
updates the test's observed reads. The next tip rechecks outstanding reds. With
PUBLISH_LEGACY_PIPELINE_SELECTION=1 the refresh skips blind records as before.

    door_reads_refresh.py run [--top DIR]    one refresh (the timer rm-door-reads-refresh runs it in the ops deploy)
    door_reads_refresh.py show               print the last reading

It takes no tree-check slot. It starts a batch of BATCH tests only while the machine's load is under its line
(treecheck_slots.load_over: machine_load_per_core in list_dispatch.json); over the line, or with the load unreadable,
it stops and says why, and the next run goes on. With RM_REFRESH_BOUNDED=1 (the unit runs it in rm-door-reads-refresh.slice,
whose CPUQuota and MemoryMax bound it) the load line does not stop it. It shares rm-verifier.slice's one verifier lock
with the tip check; before each batch, when a tip check waits for that lock, the run gives it the lock and goes on when
the tip check is done (give_way), so the pointer never waits more than one batch for a refresh.

A pass is one tip's todo run to its end. A run stays on the tip of an unfinished pass while that tip is still on
origin/main, so churn on main cannot keep a pass from finishing; a finished pass moves the next run to the newest tip.
The reading names the last finished pass (last_pass) and the age of the oldest landing on origin/main that no finished
pass covered (oldest_uncovered_s, oldest_uncovered); with no finished pass yet, the time since the first run. Each test also waits for a check slot (treecheck_slots.check_slot),
as every door check does. A test red in its batch and red again alone raises the publish incident
(publish.tree_red_alarm, `publish:tree_red:<test>`) with the commit range of origin/main since the last finished
refresh, and keeps no record. Reading: <RM_ROOT>/door-reads-refresh/reading.json.
Exit: 0 finished, with or without a red (the red has its own incident), or another refresh holds the lock; 1 a red
whose incident could not be recorded; 3 could not look (the fetch, the checkout or the test list failed), 4 stopped at
the load line.
Page: design/specs/2026-12-01-publish-door-delta/boundary.md (refresh_keeps_records_fresh,
refresh_red_raises_the_door_alarm, refresh_red_is_not_a_failed_unit).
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
_RIMFLOW = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow"))
if _RIMFLOW not in sys.path:
    sys.path.insert(0, _RIMFLOW)
import door_reads as DR          # noqa: E402
import monitor_read as MR        # noqa: E402
import publish as P              # noqa: E402
import test_budget as TB         # noqa: E402
import treecheck_slots           # noqa: E402

STATE = os.path.dirname(P.DOOR_REFRESH_STATE)
# budget: danger=a refresh that goes on after the load crosses the line adds its checks to a busy machine; the line is
# budget: read before each batch; 6 is the door's own pool (_run_tree_checks), so a batch is one pass of it
BATCH = 6
VERIFIER_LOCK = "verifier.lock"      # shared with tip_check.py under RM_ROOT: at most one verifier runs in rm-verifier.slice
# Held (LOCK_EX) by a tip check while it waits for the verifier lock. Between its batches the refresh reads it; while a tip
# check holds it the refresh gives the verifier lock away, waits for the tip check to end, takes the lock back and goes
# on in the same run (give_way). A kernel lock, so a tip check that dies stops waiting with it: no stale file.
TIP_WAIT_LOCK_REL = os.path.join("tip-check", "wait.lock")
# The longest a tip check waits for a held verifier lock. Its own number since 2026-12-11 (it was TIP_BUDGET_S, which
# grew to hold a whole selection; this wait did not change). Past it the tip check exits 0 and its next run waits again.
# budget: danger=a refresh batch that hangs keeps a waiting tip check and its unit up until the unit's timeout kills it; longest=61s (one refresh batch on average: 1588 s for 26 batches, 2026-12-07 05:52-06:19 PST)
TIP_WAIT_S = 610
# budget: danger=12 concurrent selftests (6 in tip_check + 6 in refresh, both bypassing check_slot via rm-verifier.slice)
# budget: inside CPUQuota=400% / MemoryMax=8G throttled rm-verifier.slice 85.5% while overlapping (47.0% lifetime, 258,402 s
# budget: throttled, 4.27M MemoryMax hits) and parked 8-14 throttled runnable tasks in /proc/loadavg, holding hand launches
# budget: while 18-55% of CPU was idle (design/specs/2026-12-06-archmagi-load/measurement.md); evidence=each selftest spawns
# budget: ~1-1.5 runnable tasks, so 3 concurrent checks fill 4 cores without CFS throttling or 8 GiB memory thrash
VERIFIER_MAX_WORKERS = 3
# Seconds between two runs of the blind tests on this machine; absent or 0: after every landing on the pipeline. A blind
# test makes no record that the door can use; the machine whose refresh runs them each time is Archmagi, and Guardian's
# unit sets 21600 (systemd/stevedesktop/rm-door-reads-refresh.service.d).
BLIND_EVERY_ENV = "RM_REFRESH_BLIND_EVERY_S"
BOUNDED_ENV = "RM_REFRESH_BOUNDED"   # "1": the unit's slice bounds this run; the load line does not stop it
# a peer's fetch or push in the same clone won the ref update (the ops deploy is shared by many timers; rm-door-reads-
# refresh exit 3 on 2026-12-03 14:13 PST). As land.sh: three losses in a row are a real fetch fault.
FETCH_RACE_WORDS = ("incorrect old value provided", "cannot lock ref")
FETCH_TRIES = 3


def tests_of(cfg):
    """-> the rows the refresh runs: every pipeline test but the live_excluded, the door's background rows included."""
    live = set(cfg.get("live_excluded", {}))
    return [c for c in cfg.get("tests", ()) if c["test"] not in live]


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _write_json(path, doc):
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def _beat(state_path):
    """A batch ended: restart the age of reading.json, the unit's live reading. A pass of hundreds of tests runs for
    hours and writes the reading only at its end; on 2026-12-08 the live check (max_age 2h) read that healthy run as
    broken. The content stays the last finished reading; only its age says "a refresh is alive". Absent: nothing to age."""
    try:
        os.utime(os.path.join(os.path.dirname(state_path), "reading.json"))
    except OSError:
        pass


def _read_json(path):
    ans = MR.read_json(path, retries=1, missing="empty", expect=dict)
    if ans.kind == "value":
        return ans.value, None
    if ans.kind == "empty":
        return {}, "none yet"
    return {}, str(ans)


def bounded():
    """True when the unit's slice bounds this run (BOUNDED_ENV)."""
    return os.environ.get(BOUNDED_ENV, "").strip() not in ("", "0")


def take_bounded():
    """-> bounded(), and BOUNDED_ENV taken out of this process's environment: the flag bounds this run, not the tests it
    runs (a refresh fixture under the unit read a bounded run, SteveDesktop 2026-12-03 8:37 PM PST)."""
    b = bounded()
    os.environ.pop(BOUNDED_ENV, None)
    return b


def take_blind_every():
    """-> BLIND_EVERY_ENV in seconds, and the variable taken out of the environment of the tests, as take_bounded does."""
    v = os.environ.pop(BLIND_EVERY_ENV, "").strip()
    return float(v) if v else 0.0


def _load_stop(bounded_run=None):
    """-> None while the machine is under its load line or the run is bounded, else why the refresh stops now.
    bounded_run: the run's flag (take_bounded); None reads the environment."""
    if bounded() if bounded_run is None else bounded_run:
        return None
    over, why = treecheck_slots.load_over()
    if over is False:
        return None
    return ("the load is at or over its line: %s" % why) if over else ("the load could not be read: %s" % why)


def tip_waiting(root):
    """-> True while a tip check waits for the verifier lock (it holds TIP_WAIT_LOCK_REL)."""
    path = os.path.join(root, TIP_WAIT_LOCK_REL)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)                    # closing drops the shared lock taken to look


def give_way(vlock, root):
    """Give the held verifier lock `vlock` (an fd) to the waiting tip check and take it back when the tip check is done.
    -> the seconds given. The tip check lets TIP_WAIT_LOCK_REL go once it holds the verifier lock (or gives up its wait),
    so the refresh cannot take the lock back before the tip check has it."""
    t = time.monotonic()
    fcntl.flock(vlock, fcntl.LOCK_UN)
    fd = os.open(os.path.join(root, TIP_WAIT_LOCK_REL), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH)      # returns when the tip check holds the verifier lock or stopped waiting
    finally:
        os.close(fd)
    fcntl.flock(vlock, fcntl.LOCK_EX)       # returns when the tip check is done
    return time.monotonic() - t


def wait_for_verifier(vlock, root, wait_s=None, poll_s=0.5):
    """The tip check's side: hold TIP_WAIT_LOCK_REL and take the verifier lock `vlock` (an fd) when the refresh gives it
    away after its batch. -> (took, seconds waited). wait_s: None is TIP_WAIT_S."""
    wait_s = TIP_WAIT_S if wait_s is None else wait_s
    t = time.monotonic()
    path = os.path.join(root, TIP_WAIT_LOCK_REL)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)      # one tip check at a time (tip.lock); a refresh only looks, for an instant
        while True:
            try:
                fcntl.flock(vlock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True, time.monotonic() - t
            except BlockingIOError:
                if time.monotonic() - t >= wait_s:
                    return False, time.monotonic() - t
                time.sleep(poll_s)          # a pause, not a limit: the refresh gives the lock away at its next batch
    finally:
        os.close(fd)


def _fetch(top):
    """git fetch, tried again through monitor_read when a peer in the same clone won the ref update. -> the last result."""
    last = []

    def once():
        r = P.run(top, "fetch", "-q", P.REMOTE, check=False)
        last[:] = [r]
        return r

    ans = MR.read_cmd(once, retries=max(0, FETCH_TRIES - 1), delay_s=1.0, transient_words=FETCH_RACE_WORDS,
                      sleep=time.sleep, label="git fetch")
    if ans.ok:
        return ans.value
    if last:
        return last[0]
    return type("_FetchErr", (), {"returncode": 1, "stdout": "", "stderr": str(ans)})()


def _states(store, tests, blobs):
    return {c["test"]: DR.freshness(store, c["test"], blobs)[0] for c in tests}


def _run(tree, checks, timeout_s, max_workers=6):
    """Return confirmed outputs from this pass and the tests that timed out."""
    unmeasured = set()
    try:
        P._run_tree_checks(tree, {"checks": checks, "timeout_s": timeout_s}, what="pipeline check", base=None,
                           committed=True, unmeasured=unmeasured, max_workers=max_workers)
        return {}, unmeasured
    except P.Refuse as e:
        if e.reds is None:
            raise
        return {t: e.outputs.get(t, str(e)) for t in e.reds}, unmeasured


def refresh(top, *, state_dir=None, alarm=None, fetch=True, batch=BATCH, say=print, bounded_run=None,
            blind_every_s=0.0):
    """One refresh of the read records of `top`'s origin/main. -> the reading (also written to reading.json).
    bounded_run: the run's flag from take_bounded (main); None reads the environment.
    blind_every_s: the least time between two runs of the blind tests (take_blind_every)."""
    if bounded_run is None:
        bounded_run = bounded()
    state_dir = state_dir or os.path.join(P.RM_ROOT, STATE)
    os.makedirs(state_dir, exist_ok=True)
    alarm = alarm or P.tree_red_alarm
    t0 = time.monotonic()
    reading = {"at": _now(), "sha": None, "prev_sha": None, "tests": 0, "fresh_before": 0, "stale_before": 0,
               "none_before": 0, "blind": 0, "ran": [], "blind_waits": False, "made_fresh": 0, "red": [], "flaky": [], "stopped": None,
               "unmeasured": [], "unrecorded": [], "could_not_look": None, "bounded": bounded_run, "newest": None, "last_pass": None,
               "oldest_uncovered_s": None, "oldest_uncovered": None, "gave_way": 0, "gave_way_s": 0.0}
    lock = os.open(os.path.join(state_dir, "refresh.lock"), os.O_CREAT | os.O_RDWR, 0o644)
    vlock = None
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            reading["stopped"] = "another refresh holds the lock"
            say("door_reads_refresh: another refresh holds the lock; nothing done")
            return reading
        vlock_path = os.path.join(os.path.dirname(os.path.abspath(state_dir)), VERIFIER_LOCK)
        vlock = os.open(vlock_path, os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(vlock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            reading["stopped"] = "another verifier holds the lock"
            say("door_reads_refresh: another verifier holds the lock; nothing done")
            return reading
        state_path = os.path.join(state_dir, "state.json")
        state, _why = _read_json(state_path)
        state.setdefault("since", reading["at"])
        reading["prev_sha"] = state.get("sha")
        stop = _load_stop(bounded_run)
        if stop:
            reading["stopped"] = stop
            if fetch and _fetch(top).returncode:      # the coverage reading reads origin/main as it is now
                reading["could_not_look"] = "git fetch failed: the oldest uncovered landing is read on the last fetch"
        else:
            root = os.path.dirname(os.path.abspath(state_dir))

            def gives_way():
                if not tip_waiting(root):
                    return
                say("door_reads_refresh: a tip check waits: the verifier lock goes to it, and this run goes on after it")
                reading["gave_way"] += 1
                reading["gave_way_s"] = round(reading["gave_way_s"] + give_way(vlock, root), 1)
            _refresh_tree(top, reading, alarm, fetch, batch, say, state, state_path, bounded_run, between=gives_way,
                          blind_every_s=blind_every_s)
        if reading["sha"] and not reading["stopped"] and not reading["could_not_look"]:
            state.update(sha=reading["sha"], at=reading["at"], finished=True,
                         last_pass={"sha": reading["sha"], "at": reading["at"]})
        _write_json(state_path, state)
        _coverage(top, state, reading)
        reading["seconds"] = round(time.monotonic() - t0, 1)
        _write_json(os.path.join(state_dir, "reading.json"), reading)
        say("door_reads_refresh: %d tests at origin/main %s: %d fresh, %d stale, %d with no record, %d blind before; "
            "ran %d, made %d fresh, %d red, %d flaky; gave the lock to a tip check %d time(s), %.0f s; oldest uncovered %s%s in %.0f s"
            % (reading["tests"], (reading["sha"] or "?")[:12], reading["fresh_before"], reading["stale_before"]
               - reading["none_before"], reading["none_before"], reading["blind"], len(reading["ran"]),
               reading["made_fresh"], len(reading["red"]), len(reading["flaky"]), reading["gave_way"],
               reading["gave_way_s"],
               "%s s (%s)" % (reading["oldest_uncovered_s"], reading["oldest_uncovered"]),
               "; STOPPED: %s" % reading["stopped"] if reading["stopped"] else
               "; COULD NOT LOOK: %s" % reading["could_not_look"] if reading["could_not_look"] else "",
               reading["seconds"]))
        return reading
    finally:
        if vlock is not None:
            os.close(vlock)
        os.close(lock)


def _coverage(top, state, reading):
    """Write the last finished pass and the age of the oldest landing no finished pass covered into the reading."""
    now = time.time()
    last = state.get("last_pass")
    reading["last_pass"] = last
    newest = reading["newest"]
    if not newest:
        r = P.run(top, "rev-parse", "--verify", "refs/remotes/%s/%s" % (P.REMOTE, P.BRANCH), check=False)
        newest = r.stdout.strip() if r.returncode == 0 and r.stdout else None
    if not last:
        since = state.get("since") or reading["at"]
        age = now - datetime.datetime.fromisoformat(since).timestamp()
        reading["oldest_uncovered_s"] = max(0, int(age))
        reading["oldest_uncovered"] = "no finished pass since the first run at %s" % since
        return
    if not newest:
        reading["oldest_uncovered"] = "could not look: no %s/%s" % (P.REMOTE, P.BRANCH)
        return
    r = P.run(top, "log", "--reverse", "--format=%H %ct", "%s..%s" % (last["sha"], newest), check=False)
    if r.returncode or r.stdout is None:
        reading["oldest_uncovered"] = "could not look: git log %s..%s: %s" % (last["sha"][:12], newest[:12],
                                                                             (r.stderr or "").strip())
        return
    first = next((ln.split() for ln in r.stdout.split("\n") if ln.strip()), None)
    if not first:
        reading["oldest_uncovered_s"] = 0
        reading["oldest_uncovered"] = "none: the last finished pass is at the tip %s" % newest[:12]
        return
    reading["oldest_uncovered_s"] = max(0, int(now - int(first[1])))
    reading["oldest_uncovered"] = "%s, the first landing after the last finished pass at %s" % (first[0][:12],
                                                                                              last["sha"][:12])


def _pass_tip(top, state, newest, legacy):
    """-> the tip this run works: an unfinished pass keeps its tip while that tip is still on origin/main (a pass on one
    fixed commit), else the newest."""
    pinned = state.get("tip")
    if pinned and pinned != newest and not state.get("finished", True) and state.get("legacy", False) == legacy and \
            P.run(top, "merge-base", "--is-ancestor", pinned, newest, check=False).returncode == 0:
        return pinned
    return newest


def _refresh_tree(top, reading, alarm, fetch, batch, say, state, state_path, bounded_run=None, between=None,
                  blind_every_s=0.0):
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
    reading["newest"] = sha
    legacy = P.legacy_pipeline_selection()
    sha = _pass_tip(top, state, sha, legacy)
    reading["sha"] = sha
    if state.get("tip") != sha or state.get("legacy", False) != legacy:
        state.update(tip=sha, done=[], legacy=legacy)
    state["finished"] = False
    done = set(state.get("done", ()))
    reds = state.setdefault("reds", {})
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
        tests = tests_of(cfg)
        blobs = DR.tree_blobs(lambda *a: P.run(tree, *a, check=False), "HEAD")
        before = _states(store, tests, blobs)
        stale = [c for c in tests if before[c["test"]] in ("stale", "none")]
        # When last_pass already verified blind records and last_pass..sha touches no pipeline_scope path (e.g.,
        # ledger-only or journal-only commits), do not re-run permanently blind tests (50-87 tests, 17-25 min every 5 min).
        run_blind = True
        last_pass = state.get("last_pass")
        # blind_sha: the tip the blind tests last ran at. A pass that let them wait is a last_pass that did not cover them.
        prev_pass = state.get("blind_sha") or (last_pass.get("sha") if isinstance(last_pass, dict) else None)
        if prev_pass and prev_pass != sha and \
                P.run(top, "merge-base", "--is-ancestor", prev_pass, sha, check=False).returncode == 0:
            idiff = P.run(top, "diff", "--name-only", "--no-renames", "-z", prev_pass, sha, check=False)
            if idiff.returncode == 0:
                inc_changed = [x for x in (idiff.stdout or "").split("\0") if x]
                run_blind = P.pipeline_scope(inc_changed, cfg)
        if run_blind and not legacy and state.get("tip_blind") != sha and \
                0 <= time.time() - state.get("blind_at", 0) < blind_every_s:
            run_blind, reading["blind_waits"] = False, True
        if run_blind:
            state["tip_blind"] = sha        # a pass that a stop cut goes on with its blind tests
        todo = [c for c in tests if c["test"] not in done and (
            before[c["test"]] in ("stale", "none") or
            (not legacy and ((run_blind and before[c["test"]] == "blind") or c["test"] in reds)))]
        for test in reds.keys() - before.keys():
            del reds[test]
        reading.update(tests=len(tests), fresh_before=sum(v == "fresh" for v in before.values()),
                       stale_before=len(stale), none_before=sum(v == "none" for v in before.values()),
                       blind=sum(v == "blind" for v in before.values()))
        timeout_s = cfg.get("timeout_s", P.CHECK_CAP_S)
        prev = reading["prev_sha"]
        span = ("origin/main %s..%s" % (prev[:12], sha[:12])) if prev else \
            "origin/main up to %s (no earlier finished refresh)" % sha[:12]
        run_workers = min(batch, VERIFIER_MAX_WORKERS) if bounded_run else None
        for i in range(0, len(todo), batch):
            if between:
                between()           # a waiting tip check takes the verifier lock between two batches
            stop = _load_stop(bounded_run)
            if stop:
                reading["stopped"] = stop
                break
            part = todo[i:i + batch]
            reading["ran"] += [c["test"] for c in part]
            failed, unmeasured = (_run(tree, part, timeout_s, run_workers)
                                  if run_workers is not None else _run(tree, part, timeout_s))
            for c in part:
                test = c["test"]
                if test in unmeasured:
                    reading["unmeasured"].append(test)
                    continue
                if test not in failed:
                    reds.pop(test, None)
                    continue
                again, unmeasured = _run(tree, [c], timeout_s)
                if test in unmeasured:
                    reading["unmeasured"].append(test)
                    continue
                if not again:
                    reds.pop(test, None)
                    reading["flaky"].append(test)
                    say("door_reads_refresh: FLAKY %s: red in its batch, green alone (no alarm; its record is kept)"
                        % test)
                    continue
                reading["red"].append(test)
                output = again[test].replace(tree.rstrip("/") + "/", "")
                reds[test] = output
                fails = P.red_reading(output) or ["no FAIL line"]
                if alarm(top, test, "red in the read-record refresh on %s: %s" % (span, " | ".join(fails))):
                    reading["unrecorded"].append(test)      # the alarm answered why it could not record
            done.update(c["test"] for c in part)
            state["done"] = sorted(done)
            _write_json(state_path, state)
            _beat(state_path)
        if run_blind and not reading["stopped"]:
            state.update(blind_sha=sha, blind_at=time.time())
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
    for k in P.SKIP_VARS:       # the door's bypass is the door's: a test of the door that reads it goes falsely red
        os.environ.pop(k, None)
    top = a.top or P.toplevel(os.path.dirname(os.path.abspath(__file__)))
    try:
        reading = refresh(top, bounded_run=take_bounded(), blind_every_s=take_blind_every())
    except (P.Refuse, OSError) as e:
        print("door_reads_refresh: COULD NOT LOOK: %s" % e)
        return 3
    if reading["unrecorded"]:
        return 1
    if reading["could_not_look"]:
        return 3
    if reading["stopped"] and reading["stopped"] not in ("another refresh holds the lock",
                                                         "another verifier holds the lock"):
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
