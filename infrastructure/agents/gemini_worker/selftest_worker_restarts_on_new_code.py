#!/usr/bin/env python3
"""selftest_worker_restarts_on_new_code.py - Acceptance test for worker self-restart on code change.

Item: RIMMANDRAKE_RESTART_GEMINI_WORKER_ITSELF_WHEN_ITS_CODE_CHANGES
Page: design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md
Code: src/RimMandrake/rimflow/gemini_worker.py

Checks:
- changed code with no job in flight gives one re-exec (both gemini_worker.py and imported repo modules);
- changed code with a slot job in flight gives zero re-execs until the job ends, then gives one re-exec;
- unchanged code gives zero re-execs;
- default_reexec flushes output and calls os.execv with the Python interpreter and absolute script path.
"""
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (RIMFLOW, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import gemini_worker as GW  # noqa: E402
import selftest_gemini_worker_slots as S  # noqa: E402

TMP = tempfile.mkdtemp(prefix="st_worker_restarts_on_new_code_")
atexit.register(shutil.rmtree, TMP, True)

NOW = 1796649600.0  # 2026-12-07 05:20 PST
WORKER_REL = "src/RimMandrake/rimflow/gemini_worker.py"
HELPER_REL = "src/RimMandrake/rimflow/gemini_lane.py"


def _git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise RuntimeError("git %s failed (%d): %s" % (" ".join(args), r.returncode, (r.stderr or r.stdout).strip()))
    return r.stdout


def _make_fixture(name):
    base = Path(TMP) / name
    upstream = base / "origin.git"
    coord = base / "coord"
    pusher = base / "pusher"
    state = base / "state"
    base.mkdir(parents=True, exist_ok=True)
    _git(base, "init", "--bare", "-b", "main", str(upstream))
    coord.mkdir(parents=True, exist_ok=True)
    _git(coord, "init", "-b", "main")
    _git(coord, "config", "user.name", "Fixture")
    _git(coord, "config", "user.email", "fixture@example.invalid")
    _git(coord, "remote", "add", "origin", str(upstream))

    for rel in (
        "infrastructure/agents/gemini_worker",
        "infrastructure/state/gemini_worker",
        "infrastructure/state/items",
        "src/RimMandrake/rimflow",
    ):
        (coord / rel).mkdir(parents=True, exist_ok=True)

    (coord / GW.HANDS_OFF_REL).write_text("# empty\n", encoding="utf-8")
    (coord / GW.CLAIMS_REL).write_text("", encoding="utf-8")
    (coord / GW.LOG_REL).write_text("# Outside Reviewer Log\n", encoding="utf-8")
    (coord / GW.STATUS_REL).write_text("# Status\n", encoding="utf-8")
    (coord / GW.HELD_MODS_REL).write_text('{"holds": []}\n', encoding="utf-8")
    (coord / WORKER_REL).write_text("# worker v1\n", encoding="utf-8")
    (coord / HELPER_REL).write_text("# helper v1\n", encoding="utf-8")

    _git(coord, "add", "--all")
    _git(coord, "commit", "-m", "fixture base")
    _git(coord, "push", "-u", "origin", "main")

    _git(base, "clone", "--quiet", str(upstream), str(pusher))
    _git(pusher, "config", "user.name", "Pusher")
    _git(pusher, "config", "user.email", "pusher@example.invalid")
    return upstream, coord, pusher, state


def _push_code_edit(pusher, rel_path, content, message="update worker code"):
    _git(pusher, "fetch", "--quiet", "origin", "main")
    _git(pusher, "reset", "--hard", "origin/main")
    target = pusher / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    _git(pusher, "add", "--", rel_path)
    _git(pusher, "commit", "-m", message)
    _git(pusher, "push", "--quiet", "origin", "main")


def t_unchanged_code_gives_no_reexec():
    upstream, coord, _pusher, state = _make_fixture("unchanged")
    sync_repo, publish_repo, _ = S._make_git_sync_and_publish(upstream)
    exec_calls = []

    rc = GW.run_loop(
        repo=str(coord),
        poll_minutes=0.01,
        max_passes=2,
        sleeper=lambda _s: None,
        slots=2,
        state_dir=str(state),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: [],
        slot_publisher=publish_repo,
        modset_reader=lambda: {"FlowWorks"},
        exec_fn=lambda: exec_calls.append("reexec"),
        printer=lambda _line: None,
    )
    assert rc == 0, rc
    assert exec_calls == [], "unchanged code must not re-exec: %r" % (exec_calls,)


def t_changed_code_with_no_job_in_flight_gives_one_reexec():
    # Case 1: gemini_worker.py changes before sync in slots loop (no job in flight).
    upstream, coord, pusher, state = _make_fixture("changed_idle_worker")
    sync_repo, publish_repo, _ = S._make_git_sync_and_publish(upstream)
    startup = GW.snapshot_worker_code(str(coord))
    _push_code_edit(pusher, WORKER_REL, "# worker v2\n", "land worker fix")

    exec_calls = []
    sessions_started = []
    events = [S._ev_file("RM_AFTER_RESTART", title="Should wait for new code", effect="path-has:docs/x.txt::OK")]

    rc = GW.run_loop(
        repo=str(coord),
        poll_minutes=0.01,
        max_passes=3,
        sleeper=lambda _s: None,
        slots=2,
        state_dir=str(state),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: events,
        slot_publisher=publish_repo,
        session_runner=lambda *a, **kw: sessions_started.append(a) or {"rc": 0, "answer": "ok"},
        modset_reader=lambda: {"FlowWorks"},
        startup_code=startup,
        exec_fn=lambda: exec_calls.append("reexec"),
        printer=lambda _line: None,
    )
    assert rc == 0, rc
    assert len(exec_calls) == 1, "expected exactly 1 re-exec, got %r" % (exec_calls,)
    assert sessions_started == [], "stale worker must not start a session after code changed: %r" % (sessions_started,)

    # Case 2: an imported sibling module changes (gemini_lane.py) with no job in flight.
    upstream2, coord2, pusher2, state2 = _make_fixture("changed_idle_helper")
    sync_repo2, publish_repo2, _ = S._make_git_sync_and_publish(upstream2)
    startup2 = GW.snapshot_worker_code(str(coord2))
    _push_code_edit(pusher2, HELPER_REL, "# helper v2\n", "land helper fix")

    exec_calls2 = []
    rc2 = GW.run_loop(
        repo=str(coord2),
        poll_minutes=0.01,
        max_passes=2,
        sleeper=lambda _s: None,
        slots=None,
        state_dir=str(state2),
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo2(coord2),
        events_reader=lambda: [],
        publisher=lambda m, p: publish_repo2(coord2, m, p),
        startup_code=startup2,
        exec_fn=lambda: exec_calls2.append("reexec"),
        printer=lambda _line: None,
    )
    assert rc2 == 0, rc2
    assert len(exec_calls2) == 1, "changed imported module must trigger exactly 1 re-exec: %r" % (exec_calls2,)


def t_changed_code_with_job_in_flight_waits_until_job_ends():
    upstream, coord, pusher, state = _make_fixture("changed_in_flight")
    sync_repo, publish_repo, _ = S._make_git_sync_and_publish(upstream)
    startup = GW.snapshot_worker_code(str(coord))

    events = [
        S._ev_file("RM_IN_FLIGHT_ONE", title="First job docs/one.txt", effect="path-has:docs/one.txt::DONE1",
                   ts="2026-12-07T01:00:00Z"),
        S._ev_file("RM_QUEUED_TWO", title="Second job docs/two.txt", effect="path-has:docs/two.txt::DONE2",
                   ts="2026-12-07T02:00:00Z"),
    ]

    job1_started = threading.Event()
    code_pushed = threading.Event()
    second_sync_saw_change = threading.Event()
    release_job1 = threading.Event()

    exec_calls = []
    exec_while_in_flight = []
    landed_at_exec = []
    in_flight = {"count": 0}
    mu = threading.Lock()
    started_tickets = []
    sync_count = {"n": 0}

    def coord_sync():
        ok, out = sync_repo(coord)
        with mu:
            sync_count["n"] += 1
            n = sync_count["n"]
        # After slot-1 claims RM_IN_FLIGHT_ONE (sync #1 = pass start, #2 = slot-1 acquire),
        # wait until job 1 is live in flight and new code is pushed before slot-2's acquire sync returns.
        if n == 3:
            assert job1_started.wait(timeout=15), "job1 never started"
            assert code_pushed.wait(timeout=15), "new code never pushed"
            ok, out = sync_repo(coord)
            second_sync_saw_change.set()
        return ok, out

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        tid = "RM_IN_FLIGHT_ONE" if "RM_IN_FLIGHT_ONE" in prompt else "RM_QUEUED_TWO"
        with mu:
            started_tickets.append(tid)
            in_flight["count"] += 1
        try:
            if tid == "RM_IN_FLIGHT_ONE":
                job1_started.set()
                assert release_job1.wait(timeout=20), "job1 was never released"
                out_file = Path(cwd) / "docs" / "one.txt"
                out_file.parent.mkdir(parents=True, exist_ok=True)
                out_file.write_text("DONE1\n", encoding="utf-8")
            else:
                out_file = Path(cwd) / "docs" / "two.txt"
                out_file.parent.mkdir(parents=True, exist_ok=True)
                out_file.write_text("DONE2\n", encoding="utf-8")
            return {"rc": 0, "answer": "done"}
        finally:
            with mu:
                in_flight["count"] -= 1

    def spy_exec():
        landed = subprocess.run(
            ["git", "show", "refs/heads/main:docs/one.txt"], cwd=upstream,
            capture_output=True, text=True, check=False,
        )
        with mu:
            landed_at_exec.append(landed.returncode == 0 and landed.stdout.strip() == "DONE1")
            exec_calls.append(time.monotonic())
            if in_flight["count"] > 0:
                exec_while_in_flight.append(in_flight["count"])

    loop_result = {}

    def run_worker():
        loop_result["out"] = GW.run_slots_pass(
            repo=str(coord),
            state_dir=str(state),
            machine="WorkDesktop",
            slots=2,
            now_fn=lambda: NOW,
            signin_check=lambda: (True, "ok"),
            syncer=coord_sync,
            slot_syncer=sync_repo,
            events_reader=lambda: events,
            slot_publisher=publish_repo,
            session_runner=fake_session,
            fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
            modset_reader=lambda: {"FlowWorks"},
            startup_code=startup,
            exec_fn=spy_exec,
            printer=lambda _line: None,
        )

    t = threading.Thread(target=run_worker, daemon=True)
    t.start()

    assert job1_started.wait(timeout=15), "slot-1 did not start job1"
    _push_code_edit(pusher, WORKER_REL, "# worker v2 during in-flight job\n", "land fix mid-job")
    code_pushed.set()

    assert second_sync_saw_change.wait(timeout=15), "slot-2 sync did not pull the changed code"
    # Give slot-2 time to finish its post-sync check while slot-1 is still in flight.
    time.sleep(0.25)
    with mu:
        assert exec_calls == [], "re-exec fired while slot job was still in flight: %r" % (exec_calls,)
        assert started_tickets == ["RM_IN_FLIGHT_ONE"], "stale worker claimed second ticket after code change: %r" % (
            started_tickets,
        )

    release_job1.set()
    t.join(timeout=30)
    assert not t.is_alive(), "worker thread did not exit after job1 finished"

    out = loop_result.get("out") or {}
    assert out.get("action") == "restarted", out
    assert WORKER_REL in (out.get("changed_files") or []), out
    assert len(exec_calls) == 1, "expected exactly 1 re-exec after in-flight job ended, got %r" % (exec_calls,)
    assert exec_while_in_flight == [], "re-exec ran with job(s) in flight: %r" % (exec_while_in_flight,)
    assert started_tickets == ["RM_IN_FLIGHT_ONE"], "second ticket must wait for restarted worker: %r" % (started_tickets,)

    assert landed_at_exec == [True], "job 1 fix was absent on origin/main at re-exec: %r" % (landed_at_exec,)


def t_default_reexec_invokes_os_execv():
    calls = []
    orig_execv = os.execv
    os.execv = lambda exe, argv: calls.append((exe, list(argv)))
    try:
        GW.default_reexec(argv=[WORKER_REL, "run", "--repo", REPO, "--poll-minutes", "5"], executable="/usr/bin/python3")
    finally:
        os.execv = orig_execv
    assert len(calls) == 1, calls
    exe, argv = calls[0]
    assert exe == "/usr/bin/python3", calls
    assert argv[0] == "/usr/bin/python3", calls
    assert os.path.isabs(argv[1]) and argv[1].endswith("gemini_worker.py"), calls
    assert argv[2:] == ["run", "--repo", REPO, "--poll-minutes", "5"], calls


def t_worker_restarts_itself_when_its_code_changes_and_no_slot_job_is_in_flight():
    t_unchanged_code_gives_no_reexec()
    t_changed_code_with_no_job_in_flight_gives_one_reexec()
    t_changed_code_with_job_in_flight_waits_until_job_ends()
    t_default_reexec_invokes_os_execv()


def main():
    tests = (
        t_unchanged_code_gives_no_reexec,
        t_changed_code_with_no_job_in_flight_gives_one_reexec,
        t_changed_code_with_job_in_flight_waits_until_job_ends,
        t_default_reexec_invokes_os_execv,
    )
    bad = 0
    for fn in tests:
        try:
            fn()
            print("PASS %s" % fn.__name__)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("%d of %d pass" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
