#!/usr/bin/env python3
"""selftest_gemini_worker_slots.py - Offline acceptance tests for multi-slot Work Desktop Gemini worker.

Item: RIMMANDRAKE_RUN_GEMINI_WORKER_SLOTS_SIDE_BY_SIDE_ONE_TICKET_AT_A_TIME_TODAY
Page: design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md
Code: src/RimMandrake/rimflow/gemini_worker.py

Tests with a fake session runner and a local bare git origin:
- 3 slots and 5 marked tickets end with each ticket landed once and no ticket taken twice;
- never more sessions alive than slots (and >1 actually run concurrently);
- two tickets that name the same file (in ticket prose/title/effect or hands_off.txt) never run at the same time;
- a wedged slot ends by its hang guard without blocking the other slots;
- landings serialize through ./publish and retry cleanly when origin/main moved;
- STATUS.md shows each slot and its ticket.
"""
import atexit
import json
import os
import signal
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import gemini_worker as GW  # noqa: E402

TMP = tempfile.mkdtemp(prefix="st_gemini_worker_slots_")
atexit.register(shutil.rmtree, TMP, True)

NOW = 1796176800.0  # 2026-12-01 18:00 PST


def _ev_file(tid, title="Do offline fix", provider="gemini", needs="offline",
             effect="path-has:out.txt::DONE", ts="2026-12-02T01:00:00Z"):
    ev = {
        "event": "file",
        "id": tid,
        "title": title,
        "kind": "task",
        "target": "v1",
        "for": "BUILD",
        "seat": "OWNER",
        "ts": ts,
    }
    if provider is not None:
        ev["provider"] = provider
    if needs is not None:
        ev["needs"] = needs
    if effect is not None:
        ev["effect"] = effect
    return ev


def _git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise RuntimeError("git %s failed (%d): %s" % (" ".join(args), r.returncode, (r.stderr or r.stdout).strip()))
    return r.stdout


def _make_git_fixture(name, hands_off_text="# empty\n"):
    base = Path(TMP) / name
    upstream = base / "origin.git"
    coord = base / "coord"
    state = base / "state"
    base.mkdir(parents=True, exist_ok=True)
    _git(base, "init", "--bare", "-b", "main", str(upstream))
    coord.mkdir(parents=True, exist_ok=True)
    _git(coord, "init", "-b", "main")
    _git(coord, "config", "user.name", "Fixture")
    _git(coord, "config", "user.email", "fixture@example.invalid")
    _git(coord, "remote", "add", "origin", str(upstream))

    (coord / "infrastructure" / "agents" / "gemini_worker").mkdir(parents=True, exist_ok=True)
    (coord / "infrastructure" / "state" / "gemini_worker").mkdir(parents=True, exist_ok=True)
    (coord / "infrastructure" / "state" / "items").mkdir(parents=True, exist_ok=True)
    (coord / "src" / "RimMandrake" / "rimflow").mkdir(parents=True, exist_ok=True)

    (coord / GW.HANDS_OFF_REL).write_text(hands_off_text, encoding="utf-8")
    (coord / GW.CLAIMS_REL).write_text("", encoding="utf-8")
    (coord / GW.LOG_REL).write_text("# Outside Reviewer Log\n", encoding="utf-8")
    (coord / GW.STATUS_REL).write_text("# Status\n", encoding="utf-8")
    (coord / GW.HELD_MODS_REL).write_text('{"holds": []}\n', encoding="utf-8")

    _git(coord, "add", "--all")
    _git(coord, "commit", "-m", "fixture base")
    _git(coord, "push", "-u", "origin", "main")
    return upstream, coord, state


def _make_git_sync_and_publish(upstream, publish_trace=None, publish_delay=0.0):
    """Real git sync & push against a local bare origin (fails push if origin moved without rebase)."""
    active_publishes = {"n": 0, "max": 0}
    pub_mu = threading.Lock()

    def sync_repo(repo_path):
        _git(repo_path, "fetch", "--quiet", "origin", "main")
        _git(repo_path, "reset", "--keep", "origin/main")
        return True, "SYNCED"

    def publish_repo(repo_path, message, paths):
        with pub_mu:
            active_publishes["n"] += 1
            active_publishes["max"] = max(active_publishes["max"], active_publishes["n"])
        try:
            if publish_delay:
                time.sleep(publish_delay)
            if publish_trace is not None:
                publish_trace.append((str(repo_path), message, list(paths)))
            _git(repo_path, "add", "--all", "--", *paths)
            r_diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=str(repo_path))
            if r_diff.returncode == 0:
                sha = _git(repo_path, "rev-parse", "HEAD").strip()
                return True, "PUBLISHED " + sha, sha
            _git(repo_path, "commit", "-m", message, "--", *paths)
            r_push = subprocess.run(
                ["git", "push", "origin", "HEAD:main"],
                cwd=str(repo_path), capture_output=True, text=True,
            )
            if r_push.returncode != 0:
                # Simulate ./publish push refusal when origin/main moved (undo local commit)
                _git(repo_path, "reset", "--soft", "HEAD~1")
                _git(repo_path, "reset", "-q", "HEAD", "--", *paths)
                return False, "non-fast-forward: origin/main moved: " + (r_push.stderr or r_push.stdout), None
            sha = _git(repo_path, "rev-parse", "HEAD").strip()
            return True, "PUBLISHED " + sha, sha
        finally:
            with pub_mu:
                active_publishes["n"] -= 1

    return sync_repo, publish_repo, active_publishes


def t_slots_run_multiple_tickets_in_isolated_checkouts_within_cap():
    upstream, coord, state = _make_git_fixture("slots_3x5")
    sync_repo, publish_repo, active_pub = _make_git_sync_and_publish(upstream, publish_delay=0.02)

    tickets = ["RM_SLOT_%d" % i for i in range(1, 6)]
    events = [
        _ev_file(tid, title="Create doc_%s.txt" % tid, effect="path-has:docs/%s.txt::DONE_%s" % (tid, tid))
        for tid in tickets
    ]

    mu = threading.Lock()
    live = {"count": 0, "max": 0}
    saw_parallel = threading.Event()
    seen_cwds = {}
    session_calls = []

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        tid = next(t for t in tickets if t in prompt)
        with mu:
            live["count"] += 1
            live["max"] = max(live["max"], live["count"])
            if live["count"] >= 2:
                saw_parallel.set()
            seen_cwds[tid] = os.path.realpath(cwd)
            session_calls.append(tid)
        try:
            # Hold briefly until at least two slots overlap (or timeout), proving true concurrency
            saw_parallel.wait(timeout=2.0)
            time.sleep(0.05)
            out_file = Path(cwd) / "docs" / ("%s.txt" % tid)
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text("DONE_%s\n" % tid, encoding="utf-8")
            return {"rc": 0, "answer": "done " + tid}
        finally:
            with mu:
                live["count"] -= 1

    res = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=3,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: events,
        slot_publisher=publish_repo,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        review_status_runner=lambda act, rel: (True, "OK"),
    )

    assert res["action"] == "slots_done", res
    assert live["max"] <= 3, "exceeded slot cap 3: max=%d" % live["max"]
    assert live["max"] >= 2, "expected concurrent execution across slots, got max=%d" % live["max"]
    assert active_pub["max"] == 1, "publishes must serialize, saw max=%d" % active_pub["max"]
    assert sorted(session_calls) == sorted(tickets), "each ticket must run once: %r" % (session_calls,)
    # Every slot checkout must be isolated outside coord repo
    coord_real = os.path.realpath(coord)
    for tid, cwd in seen_cwds.items():
        assert cwd != coord_real and not cwd.startswith(coord_real + os.sep), (tid, cwd)
    assert len(set(seen_cwds.values())) <= 3 and len(set(seen_cwds.values())) >= 2, seen_cwds

    # Verify all 5 files landed on origin/main and each ticket was claimed once & landed once
    sync_repo(coord)
    for tid in tickets:
        p = coord / "docs" / ("%s.txt" % tid)
        assert p.is_file() and ("DONE_%s" % tid) in p.read_text(encoding="utf-8"), tid
    claims = GW.read_claims(str(coord / GW.CLAIMS_REL))
    takes = [r["ticket"] for r in claims if r.get("event") == "take"]
    landed = [r["ticket"] for r in claims if r.get("event") == "end" and r.get("outcome") == "landed"]
    assert sorted(takes) == sorted(tickets), "no ticket taken twice: %r" % (takes,)
    assert sorted(landed) == sorted(tickets), "each ticket landed once: %r" % (landed,)


def t_slots_never_overlap_tickets_naming_same_file():
    hands_off = (
        "# The Gemini worker on the Work Desktop (RIMMANDRAKE_SHARED_B)\n"
        "src/RimMandrake/rimflow/shared_target.py\n"
    )
    upstream, coord, state = _make_git_fixture("slots_file_conflict", hands_off_text=hands_off)
    sync_repo, publish_repo, _ = _make_git_sync_and_publish(upstream)

    # Ticket A names shared_target.py in its title; Ticket B owns it via hands_off.txt; Ticket C is independent
    events = [
        _ev_file("RIMMANDRAKE_SHARED_A", title="Update src/RimMandrake/rimflow/shared_target.py for A",
                 effect="path-has:docs/shared_a.txt::OK_A"),
        _ev_file("RIMMANDRAKE_SHARED_B", title="Follow-up on shared target for B",
                 effect="path-has:docs/shared_b.txt::OK_B"),
        _ev_file("RIMMANDRAKE_INDEP_C", title="Independent doc update docs/indep_c.txt",
                 effect="path-has:docs/indep_c.txt::OK_C"),
    ]

    # Direct unit check of conflict detection
    files_a = GW.ticket_named_files(GW.replay_events(events).items["RIMMANDRAKE_SHARED_A"], "", hands_off.splitlines())
    files_b = GW.ticket_named_files(GW.replay_events(events).items["RIMMANDRAKE_SHARED_B"], "", hands_off.splitlines())
    files_c = GW.ticket_named_files(GW.replay_events(events).items["RIMMANDRAKE_INDEP_C"], "", hands_off.splitlines())
    assert GW.tickets_conflict_on_files(files_a, files_b), (files_a, files_b)
    assert not GW.tickets_conflict_on_files(files_a, files_c), (files_a, files_c)

    mu = threading.Lock()
    active = set()
    overlaps = []
    indep_overlapped_with_shared = False
    indep_started = threading.Event()

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        nonlocal indep_overlapped_with_shared
        tid = next(t for t in ("RIMMANDRAKE_SHARED_A", "RIMMANDRAKE_SHARED_B", "RIMMANDRAKE_INDEP_C") if t in prompt)
        with mu:
            active.add(tid)
            if "RIMMANDRAKE_SHARED_A" in active and "RIMMANDRAKE_SHARED_B" in active:
                overlaps.append(set(active))
            if "RIMMANDRAKE_INDEP_C" in active and ("RIMMANDRAKE_SHARED_A" in active or "RIMMANDRAKE_SHARED_B" in active):
                indep_overlapped_with_shared = True
            if tid == "RIMMANDRAKE_INDEP_C":
                indep_started.set()
        try:
            if tid == "RIMMANDRAKE_SHARED_A":
                indep_started.wait(timeout=2.5)
            time.sleep(0.05)
            tag = {"RIMMANDRAKE_SHARED_A": ("docs/shared_a.txt", "OK_A"),
                   "RIMMANDRAKE_SHARED_B": ("docs/shared_b.txt", "OK_B"),
                   "RIMMANDRAKE_INDEP_C": ("docs/indep_c.txt", "OK_C")}[tid]
            p = Path(cwd) / tag[0]
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(tag[1] + "\n", encoding="utf-8")
            return {"rc": 0, "answer": "done"}
        finally:
            with mu:
                active.discard(tid)

    res = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=3,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: events,
        slot_publisher=publish_repo,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
    )
    assert res["action"] == "slots_done", res
    assert not overlaps, "conflicting tickets ran simultaneously: %r" % (overlaps,)
    assert indep_overlapped_with_shared, "independent ticket should still run concurrently with shared ticket"
    sync_repo(coord)
    for rel in ("docs/shared_a.txt", "docs/shared_b.txt", "docs/indep_c.txt"):
        assert (coord / rel).is_file(), rel


def t_wedged_slot_ends_by_hang_guard_without_blocking_other_slots():
    upstream, coord, state = _make_git_fixture("slots_wedged")
    sync_repo, publish_repo, _ = _make_git_sync_and_publish(upstream)

    events = [
        _ev_file("RM_WEDGE_1", title="Wedged ticket", effect="path-has:docs/wedge.txt::WEDGE"),
        _ev_file("RM_FAST_2", title="Fast ticket 2", effect="path-has:docs/fast2.txt::FAST2"),
        _ev_file("RM_FAST_3", title="Fast ticket 3", effect="path-has:docs/fast3.txt::FAST3"),
    ]

    fast_finished_at = {}
    both_fast_done = threading.Event()
    fast_mu = threading.Lock()
    wedge_ended_at = {"t": None}

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        if "RM_WEDGE_1" in prompt:
            assert timeout == 0.35, timeout
            # Stay wedged until both fast tickets finish (or guard timeout), proving it never blocks other slots
            both_fast_done.wait(timeout=5.0)
            time.sleep(0.05)
            wedge_ended_at["t"] = time.monotonic()
            raise subprocess.TimeoutExpired(cmd=["agy"], timeout=timeout or 0.35)
        tid = "RM_FAST_2" if "RM_FAST_2" in prompt else "RM_FAST_3"
        time.sleep(0.05)
        fname = "docs/fast2.txt" if tid == "RM_FAST_2" else "docs/fast3.txt"
        val = "FAST2" if tid == "RM_FAST_2" else "FAST3"
        p = Path(cwd) / fname
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(val + "\n", encoding="utf-8")
        with fast_mu:
            fast_finished_at[tid] = time.monotonic()
            if len(fast_finished_at) == 2:
                both_fast_done.set()
        return {"rc": 0, "answer": "done"}

    res = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=3,
        session_timeout=0.35,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: events,
        slot_publisher=publish_repo,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
    )
    assert res["action"] == "slots_done", res
    assert wedge_ended_at["t"] is not None
    assert sorted(fast_finished_at) == ["RM_FAST_2", "RM_FAST_3"], fast_finished_at
    # Both fast tickets finished well BEFORE the wedged slot hit its hang guard
    for tid, t_done in fast_finished_at.items():
        assert t_done < wedge_ended_at["t"], (tid, t_done, wedge_ended_at["t"])

    sync_repo(coord)
    claims = GW.read_claims(str(coord / GW.CLAIMS_REL))
    by_ticket = {r["ticket"]: r for r in claims if r.get("event") == "end"}
    assert by_ticket["RM_FAST_2"]["outcome"] == "landed", by_ticket
    assert by_ticket["RM_FAST_3"]["outcome"] == "landed", by_ticket
    assert by_ticket["RM_WEDGE_1"]["outcome"] == "left" and "hang guard" in by_ticket["RM_WEDGE_1"]["reason"].lower(), by_ticket


def t_slot_landings_serialize_and_retry_when_main_moves():
    upstream, coord, state = _make_git_fixture("slots_main_moved")
    sync_repo, publish_repo, active_pub = _make_git_sync_and_publish(upstream)

    events = [
        _ev_file("RM_MOVE_1", title="Land docs/move1.txt", effect="path-has:docs/move1.txt::M1"),
        _ev_file("RM_MOVE_2", title="Land docs/move2.txt", effect="path-has:docs/move2.txt::M2"),
    ]

    # Track how many publish calls failed once due to moved origin/main and retried cleanly
    retry_inject = {"done": False, "attempts": 0}
    external_clone = Path(TMP) / "slots_main_moved" / "external"
    _git(Path(TMP) / "slots_main_moved", "clone", "--quiet", str(upstream), str(external_clone))
    _git(external_clone, "config", "user.name", "External")
    _git(external_clone, "config", "user.email", "ext@example.invalid")

    def moving_publisher(repo_path, message, paths):
        if any(p.startswith("docs/move") for p in paths):
            retry_inject["attempts"] += 1
            if not retry_inject["done"]:
                retry_inject["done"] = True
                # Advance origin/main from an external clone right before this slot pushes!
                _git(external_clone, "fetch", "--quiet", "origin", "main")
                _git(external_clone, "reset", "--keep", "origin/main")
                (external_clone / "external_touch.txt").write_text("concurrent push\n", encoding="utf-8")
                _git(external_clone, "add", "external_touch.txt")
                _git(external_clone, "commit", "-m", "external move on main")
                _git(external_clone, "push", "origin", "HEAD:main")
        return publish_repo(repo_path, message, paths)

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        tid = "RM_MOVE_1" if "RM_MOVE_1" in prompt else "RM_MOVE_2"
        fname = "docs/move1.txt" if tid == "RM_MOVE_1" else "docs/move2.txt"
        val = "M1" if tid == "RM_MOVE_1" else "M2"
        p = Path(cwd) / fname
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(val + "\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    res = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: events,
        slot_publisher=moving_publisher,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
    )
    assert res["action"] == "slots_done", res
    assert active_pub["max"] == 1, active_pub
    assert retry_inject["attempts"] >= 3, "expected at least one retry after origin/main moved: %r" % (retry_inject,)
    sync_repo(coord)
    assert (coord / "external_touch.txt").is_file()
    assert (coord / "docs/move1.txt").is_file()
    assert (coord / "docs/move2.txt").is_file()


def t_status_file_shows_each_slot_and_its_ticket():
    md = GW.render_status(
        last_pass_epoch=NOW,
        ticket_in_hand="RM_A, RM_B",
        claims_records=[],
        slots={"slot-1": "RM_A", "slot-2": "RM_B", "slot-3": None},
    )
    assert "## Slots" in md, md
    assert "`slot-1`" in md and "`RM_A`" in md, md
    assert "`slot-2`" in md and "`RM_B`" in md, md
    assert "`slot-3`" in md and "idle" in md, md

    # Also verify resolve_slots default and override
    assert GW.DEFAULT_SLOTS >= 2 and GW.resolve_slots(env={}) == GW.DEFAULT_SLOTS
    assert GW.resolve_slots(slots=3) == 3
    assert GW.resolve_slots(env={"GEMINI_WORKER_SLOTS": "2"}) == 2


def t_hang_guard_ends_the_session_process_group():
    base = Path(TMP) / "session_group"
    base.mkdir()
    pid_file = base / "child.pid"
    exe = base / "fake-agy"
    exe.write_text(
        "#!/usr/bin/env python3\n"
        "import subprocess\n"
        "from pathlib import Path\n"
        "child = subprocess.Popen(['sleep', '60'])\n"
        f"Path({str(pid_file)!r}).write_text(str(child.pid))\n"
        "child.wait()\n",
        encoding="utf-8",
    )
    exe.chmod(0o755)
    result = GW.invoke_agy_session("work", "gemini-4-neon-high", str(base), str(base / "session"),
                                   agy_bin=str(exe), timeout=2)
    assert result["rc"] == 124 and pid_file.exists(), result
    pid = int(pid_file.read_text())
    try:
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            process = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True,
                                     timeout=GW.time_budget.CALL_S)
            if process.returncode or process.stdout.strip().startswith("Z"):
                return
            time.sleep(0.05)
        raise AssertionError("a child process still runs after the slot hang guard")
    finally:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def t_a_slot_clones_and_catches_up_from_the_coordinator_on_this_disk():
    """RIMMANDRAKE_FIND_WHY_ROUTER_SENDS_WORK_DESKTOP_NOTHING: from 2026-12-06 09:43 PST every Work Desktop slot job
    ended 'slot sync failed': `git fetch -q origin` in slot-1/3/4 timed out at 300 s (once 1800 s), and slot-2 never
    took a job. origin/main grows about 15 MiB of new objects an hour (157 MiB a day, measured on Archmagi 2026-12-07);
    a slot idle for hours had to pull that from GitHub over the Work Desktop's link, and each cut fetch started over.
    The coordinator clone syncs every pass and stays current: a slot takes its objects from it on this disk first."""
    upstream, coord, state = _make_git_fixture("slot_catch_up")
    sync_repo, publish_repo, _ = _make_git_sync_and_publish(upstream)
    # 1. a new slot clones from the coordinator on this disk: the origin it then fetches is never asked for history
    #    (an origin that cannot be reached at clone time still yields a slot, pointed at the real origin)
    _git(coord, "remote", "set-url", "origin", str(Path(TMP) / "slot_catch_up" / "unreachable.git"))
    slot9 = GW.ensure_slot_checkout(str(coord), str(state), "slot-9")
    assert _git(slot9, "remote", "get-url", "origin").strip().endswith("unreachable.git"), slot9
    assert _git(slot9, "rev-parse", "HEAD").strip() == _git(coord, "rev-parse", "HEAD").strip()
    _git(coord, "remote", "set-url", "origin", str(upstream))
    # 2. an existing slot falls behind while the coordinator stays current
    slot = GW.ensure_slot_checkout(str(coord), str(state), "slot-1")
    _git(slot, "remote", "set-url", "origin", str(upstream))
    other = Path(TMP) / "slot_catch_up" / "other"
    _git(Path(TMP) / "slot_catch_up", "clone", "-q", str(upstream), str(other))
    _git(other, "config", "user.name", "Fixture")
    _git(other, "config", "user.email", "fixture@example.invalid")
    for i in range(3):
        (other / ("moved_%d.txt" % i)).write_text("x%d\n" % i, encoding="utf-8")
        _git(other, "add", "--all")
        _git(other, "commit", "-q", "-m", "upstream moves %d" % i)
    _git(other, "push", "-q", "origin", "HEAD:main")
    sync_repo(coord)
    tip = _git(coord, "rev-parse", "refs/remotes/origin/main").strip()
    held = {}

    def slot_sync(repo_path):
        r = subprocess.run(["git", "cat-file", "-e", tip + "^{commit}"], cwd=str(repo_path), capture_output=True)
        held[os.path.basename(os.path.dirname(str(repo_path)))] = r.returncode == 0
        return sync_repo(repo_path)

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        (Path(cwd) / "docs").mkdir(parents=True, exist_ok=True)
        (Path(cwd) / "docs" / "RM_CATCH.txt").write_text("DONE_RM_CATCH\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    res = GW.run_slots_pass(
        repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=1, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: sync_repo(coord), slot_syncer=slot_sync,
        events_reader=lambda: [_ev_file("RM_CATCH", effect="path-has:docs/RM_CATCH.txt::DONE_RM_CATCH")],
        slot_publisher=publish_repo, session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        review_status_runner=lambda act, rel: (True, "OK"),
    )
    assert res["action"] == "slots_done", res
    assert held == {"slot-1": True}, "the slot must hold the coordinator's origin/main before its sync: %r" % held


def t_waiting_for_conductor_drops_a_publish_failure_whose_ticket_is_closed():
    """2026-12-07: STATUS.md listed RIMMANDRAKE_RUN_GEMINI_WORKER_SLOTS_SIDE_BY_SIDE_ONE_TICKET_AT_A_TIME_TODAY and
    RIMMANDRAKE_WIDEN_GEMINI_WORKER_TO_WHOLE_JOBS_AND_UNMARKED_CHECKED_TICKETS under Waiting for Conductor five days
    after both closed (2026-12-02): a publish failure left the list only by a later landed end of the worker's own."""
    def failed(tid):
        return {"event": "end", "ticket": tid, "outcome": "publish_failed", "claim_id": None, "reason": "push refused",
                "patch_path": "/p", "log_path": "/l", "branch": "outside-review/x", "time": "2026-12-02T01:00:00Z"}
    claims = [failed("RM_DONE"), failed("RM_OPEN"), failed("whole_job:RM_JOB-0123abcd")]
    md = GW.render_status(NOW, None, claims, closed={"RM_DONE", "RM_JOB"})
    waiting = md.split("## Waiting for Conductor", 1)[1]
    assert "RM_OPEN" in waiting, md
    assert "RM_DONE" not in waiting and "RM_JOB" not in waiting, md
    # no reading of the ledger (closed None): every failure stays listed, as before
    md = GW.render_status(NOW, None, claims)
    assert "RM_DONE" in md.split("## Waiting for Conductor", 1)[1], md
    # write_status reads the ledger of its own repo
    base = Path(TMP) / "status_closed"
    ledger = base / "infrastructure" / "state" / "ledger" / "events.jsonl"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("\n".join(json.dumps(e) for e in (
        _ev_file("RM_DONE"), _ev_file("RM_OPEN"),
        {"event": "close", "id": "RM_DONE", "seat": "OWNER", "ts": "2026-12-02T02:00:00Z", "sha": "abc1234"})) + "\n",
        encoding="utf-8")
    GW.write_status(str(base), NOW, None, claims[:2])
    waiting = (base / GW.STATUS_REL).read_text(encoding="utf-8").split("## Waiting for Conductor", 1)[1]
    assert "RM_OPEN" in waiting and "RM_DONE" not in waiting, waiting


def t_an_unmarked_ticket_whose_whole_job_is_in_hand_is_not_taken_again():
    """The unmarked pass deduplicated by claim key only; a whole job is claimed as whole_job:<ITEM>-<hex>, so the same
    ticket could run twice on the Work Desktop. The tick now sends overflow list tickets there as whole jobs
    (RIMMANDRAKE_FIND_WHY_ROUTER_SENDS_WORK_DESKTOP_NOTHING)."""
    events = [_ev_file("RM_SENT", provider=None, effect="path-has:docs/a.txt::A", ts="2026-12-01T10:00:00Z"),
              _ev_file("RM_FREE", provider=None, effect="path-has:docs/b.txt::B", ts="2026-12-01T11:00:00Z")]
    claims = [{"event": "take", "ticket": "whole_job:RM_SENT-0123abcd", "claim_id": "gw-1", "machine": "W",
               "time": "2026-12-02T01:00:00Z"}]
    sel = GW.select_unmarked_checked_tickets(events, claims, modset=set(), now=NOW)
    assert [it.id for it in sel["eligible"]] == ["RM_FREE"], [it.id for it in sel["eligible"]]
    assert any(it.id == "RM_SENT" and "whole job" in why for it, why in sel["skipped"]), sel["skipped"]
    # once that whole job ends, the ticket is the unmarked pass's again
    claims.append({"event": "end", "ticket": "whole_job:RM_SENT-0123abcd", "claim_id": "gw-1", "machine": "W",
                   "outcome": "left", "reason": "x", "sha": None, "time": "2026-12-02T02:00:00Z"})
    sel = GW.select_unmarked_checked_tickets(events, claims, modset=set(), now=NOW)
    assert [it.id for it in sel["eligible"]] == ["RM_SENT", "RM_FREE"], [it.id for it in sel["eligible"]]


def t_a_ticket_the_archmagi_lane_holds_is_not_taken():
    """2026-12-07: the Archmagi Gemini lane sent RIMMANDRAKE_ROUTE_WEEKLY_REMAINDER_REDS_TO_BUILD_COP at 00:57 PST and
    the worker's slot-2 took it again at 01:16. The worker reads the lane's holds through the door (`gemini-holds`)
    and takes none of them; a door that cannot be read leaves today's selection."""
    events = [_ev_file("RM_LANE", provider=None, effect="path-has:docs/a.txt::A", ts="2026-12-01T10:00:00Z"),
              _ev_file("RM_MARK", effect="path-has:docs/m.txt::M", ts="2026-12-01T10:30:00Z"),
              _ev_file("RM_FREE", provider=None, effect="path-has:docs/b.txt::B", ts="2026-12-01T11:00:00Z")]
    sel = GW.select_unmarked_checked_tickets(events, [], modset=set(), now=NOW, lane_holds={"RM_LANE"})
    assert [it.id for it in sel["eligible"]] == ["RM_FREE"], [it.id for it in sel["eligible"]]
    sel = GW.select_marked_tickets(events, [], now=NOW, lane_holds={"RM_MARK"})
    assert [it.id for it in sel["eligible"]] == [], [it.id for it in sel["eligible"]]
    # the door's answer, and a door that cannot be read
    fake = Path(TMP) / "fake_door.sh"
    fake.write_text('#!/bin/sh\n[ "$1" = gemini-holds ] && echo \'{"schema": 1, "at": 1, "holds": ["RM_LANE"]}\'\n',
                    encoding="utf-8")
    fake.chmod(0o755)
    assert GW.door_gemini_holds(door_cmd=[str(fake)]) == {"RM_LANE"}
    bad = Path(TMP) / "bad_door.sh"
    bad.write_text("#!/bin/sh\necho 'COULD NOT LOOK' >&2; exit 2\n", encoding="utf-8")
    bad.chmod(0o755)
    assert GW.door_gemini_holds(door_cmd=[str(bad)]) is None
    # a pass takes the lane's holds from the door: the held ticket is not taken
    upstream, coord, state = _make_git_fixture("lane_holds")
    sync_repo, publish_repo, _ = _make_git_sync_and_publish(upstream)
    ran = []

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        tid = "RM_FREE" if "RM_FREE" in prompt else "RM_LANE"
        ran.append(tid)
        rel = "docs/b.txt" if tid == "RM_FREE" else "docs/a.txt"
        (Path(cwd) / "docs").mkdir(parents=True, exist_ok=True)
        (Path(cwd) / rel).write_text(("B" if tid == "RM_FREE" else "A") + "\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    res = GW.run_slots_pass(
        repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=1, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: sync_repo(coord), slot_syncer=sync_repo,
        events_reader=lambda: events[:1] + events[2:], slot_publisher=publish_repo, session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        review_status_runner=lambda act, rel: (True, "OK"), modset_reader=lambda: set(), door_cmd=[str(fake)],
    )
    assert res["action"] == "slots_done", res
    assert ran == ["RM_FREE"], ran


def t_a_slot_whose_sync_fails_retries_and_a_sync_end_is_no_stalled_session():
    """RIMMANDRAKE_FIX_GEMINI_WORKER_TAKES_ENDING_WITHOUT_LANDED_WORK: 47 of 75 takes since 2026-12-02 ended `left`
    with "slot sync failed" (24 on 2026-12-07): the ticket was claimed, the slot's `git fetch` was cut, and the take was
    gone with no work done. Each such end counted as a stalled session (no sha, no log line), so two in a row handed
    the ticket back as stuck. A slot retries its sync; a take that never reached its session is no stalled session."""
    upstream, coord, state = _make_git_fixture("slot_sync_retry")
    sync_repo, publish_repo, _ = _make_git_sync_and_publish(upstream)
    tries = []

    def flaky_sync(repo_path):
        tries.append(1)
        if len(tries) <= 2:
            return False, "git fetch: Command '['git', 'fetch']' timed out after 300 seconds"
        return sync_repo(repo_path)

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        (Path(cwd) / "docs").mkdir(parents=True, exist_ok=True)
        (Path(cwd) / "docs" / "RM_RETRY.txt").write_text("DONE_RM_RETRY\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    waits = []
    res = GW.run_slots_pass(
        repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=1, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: sync_repo(coord), slot_syncer=flaky_sync,
        events_reader=lambda: [_ev_file("RM_RETRY", effect="path-has:docs/RM_RETRY.txt::DONE_RM_RETRY")],
        slot_publisher=publish_repo, session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        review_status_runner=lambda act, rel: (True, "OK"),
        sync_retry_wait_s=7, sleep_fn=waits.append,
    )
    assert res["action"] == "slots_done" and not res["errors"], res
    assert [r["action"] for r in res["results"]] == ["landed"], res["results"]
    assert len(tries) == 3 and waits == [7, 7], (tries, waits)
    upstream, coord, state = _make_git_fixture("slot_sync_exhausted")
    sync_repo, publish_repo, _ = _make_git_sync_and_publish(upstream)
    tries.clear()
    waits.clear()
    sessions = []

    def failed_sync(repo_path):
        tries.append(repo_path)
        assert len(tries) <= 3, "slot sync retried after exhausting three attempts"
        return False, "fixture sync failure"

    res = GW.run_slots_pass(
        repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=1, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: sync_repo(coord), slot_syncer=failed_sync,
        events_reader=lambda: [_ev_file("RM_EXHAUSTED")], slot_publisher=publish_repo,
        session_runner=lambda *args, **kwargs: sessions.append(args) or {"rc": 0},
        sync_retry_wait_s=7, sleep_fn=waits.append,
    )
    assert len(tries) == 3 and waits == [7, 7], (tries, waits)
    assert not sessions, sessions
    sync_repo(coord)
    claims = [r for r in GW.read_claims(coord / GW.CLAIMS_REL) if r["ticket"] == "RM_EXHAUSTED"]
    assert [r["event"] for r in claims] == ["take", "end"], (res, claims)
    take, end = claims
    assert end["claim_id"] == take["claim_id"] and end["outcome"] == "left", claims
    assert "slot sync failed: fixture sync failure" in end["reason"], end

    # a sync that never works ends the take as "left"; two such ends in a row hand nothing back
    sync_end = {"event": "end", "ticket": "RM_T", "outcome": "left", "sha": None, "log_lines_delta": 0,
                "reason": "slot could not finish: slot sync failed: git fetch: timed out after 300 seconds"}
    stuck = {"event": "end", "ticket": "RM_T", "outcome": "left", "sha": None, "log_lines_delta": 0,
             "reason": "outcome check fails (session rc 0): nothing"}
    assert GW.replay_claims([sync_end, dict(sync_end)])["stalled_streak"].get("RM_T", 0) == 0
    assert GW.replay_claims([stuck, dict(sync_end), dict(stuck)])["stalled_streak"]["RM_T"] == 2, "a sync end keeps the count"
    assert GW.replay_claims([stuck, dict(stuck)])["stalled_streak"]["RM_T"] == 2
    # a whole job whose slot never synced is a void attempt, never a failed try of the job
    assert GW.whole_job_receipt_state_for_end(sync_end["reason"]) == "void"
    assert GW.whole_job_receipt_state_for_end("slot could not finish: session crashed") == "error"


def t_a_take_with_no_end_and_no_live_job_is_released_at_pass_start():
    """2026-12-02 to 2026-12-08: 12 takes of the Work Desktop had no end (the process that took each one ended). The
    Archmagi lane read each as held by the worker and started the ticket nowhere; a whole job's receipt stayed
    `running` and held a Work Desktop slot. At a pass start no slot job is live: each open take of this machine ends."""
    upstream, coord, state = _make_git_fixture("orphan_takes")
    sync_repo, publish_repo, _ = _make_git_sync_and_publish(upstream)
    job = "ITEM_X-0123abcd"
    (coord / GW.JOBS_REL / job).mkdir(parents=True, exist_ok=True)
    (coord / GW.JOBS_REL / job / "receipt.json").write_text(
        json.dumps({"attempt": job, "state": "running", "started_at": NOW - 7200}) + "\n", encoding="utf-8")
    lines = [{"event": "take", "ticket": "RM_ORPHAN", "machine": "WorkDesktop", "claim_id": "gw-1",
              "time": "2026-12-01T10:00:00Z"},
             {"event": "take", "ticket": "whole_job:" + job, "machine": "WorkDesktop", "claim_id": "gw-2",
              "time": "2026-12-01T11:00:00Z"},
             {"event": "take", "ticket": "RM_ENDED", "machine": "WorkDesktop", "claim_id": "gw-3",
              "time": "2026-12-01T09:00:00Z"},
             {"event": "end", "ticket": "RM_ENDED", "machine": "WorkDesktop", "claim_id": "gw-3", "outcome": "landed",
              "reason": "x", "sha": "abc", "time": "2026-12-01T09:30:00Z"},
             {"event": "take", "ticket": "RM_OTHER_MACHINE", "machine": "Elsewhere", "claim_id": "gw-4",
              "time": "2026-12-01T10:00:00Z"}]
    (coord / GW.CLAIMS_REL).write_text("".join(json.dumps(r) + "\n" for r in lines), encoding="utf-8")
    _git(coord, "add", "--all")
    _git(coord, "commit", "-m", "orphan takes")
    _git(coord, "push", "origin", "main")
    res = GW.run_slots_pass(
        repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=1, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: sync_repo(coord), slot_syncer=sync_repo,
        events_reader=lambda: [], slot_publisher=publish_repo,
        session_runner=lambda *a, **k: {"rc": 0},
    )
    assert res["action"] in ("slots_done", "idle"), res
    sync_repo(coord)
    recs = GW.read_claims(coord / GW.CLAIMS_REL)
    ends = {r["ticket"]: r for r in recs if r["event"] == "end"}
    for t, cid in (("RM_ORPHAN", "gw-1"), ("whole_job:" + job, "gw-2")):
        assert t in ends and ends[t]["claim_id"] == cid and ends[t]["outcome"] == "left", (t, ends.get(t))
        assert ends[t]["reason"].startswith(GW.ORPHAN_END_PREFIX), ends[t]
    assert "RM_OTHER_MACHINE" not in ends, "a take of another machine was released: %s" % ends
    assert len([r for r in recs if r["event"] == "end" and r["ticket"] == "RM_ENDED"]) == 1, recs
    receipt = json.loads((coord / GW.JOBS_REL / job / "receipt.json").read_text(encoding="utf-8"))
    assert receipt["state"] == "void" and receipt.get("started_at") == NOW - 7200, receipt
    assert GW.replay_claims(recs)["stalled_streak"].get("RM_ORPHAN", 0) == 0, "a release counted as a stalled session"
    # the two hand releases of 2026-12-08 (one per take, from two windows) count as no stalled session either
    hand = [{"event": "end", "ticket": "RM_H", "claim_id": "gw-9", "outcome": "left", "sha": None,
             "reason": "released orphaned take: no active slot running on Work Desktop"},
            {"event": "end", "ticket": "RM_H", "claim_id": "gw-9", "outcome": "left", "sha": None,
             "reason": "taken back by the Conductor on Archmagi at the user's order of 6:35 AM"}]
    assert GW.replay_claims(hand)["stalled_streak"].get("RM_H", 0) == 0, GW.replay_claims(hand)["stalled_streak"]
    import codex_lane as CL
    assert CL.desktop_takes(str(coord / GW.CLAIMS_REL), now=NOW) == {"RM_OTHER_MACHINE"}, \
        CL.desktop_takes(str(coord / GW.CLAIMS_REL), now=NOW)
    # STAYS GREEN: a take that a live slot job holds is not released
    assert [t["ticket"] for t in GW.orphan_takes(lines[:2], "WorkDesktop", live_keys={"RM_ORPHAN"})] == [
        "whole_job:" + job]


def t_a_slot_repairs_its_faults_of_form_and_the_job_goes_on():
    """2026-12-03 and 2026-12-08: 'slot sync failed: REFUSED: 1 dirty file(s) really overlap upstream's change:
    infrastructure/agents/outside_reviewer_log.md' ended 5 takes; 2026-12-07 7:13 PM PST a stale slot-2
    .git/index.lock that no process held refused the publish of a finished fix. Each is a fault of form: the slot
    repairs it and the job goes on."""
    upstream, coord, state = _make_git_fixture("slot_form")
    sync_repo, publish_repo, _ = _make_git_sync_and_publish(upstream)
    state.mkdir(parents=True, exist_ok=True)
    slot = Path(GW.ensure_slot_checkout(str(coord), str(state), "slot-1"))
    # a session of an earlier job left the log dirty, and a killed git left the index lock
    (slot / GW.LOG_REL).write_text("# Outside Reviewer Log\nan entry that never landed\n", encoding="utf-8")
    old = time.time() - 4 * 3600
    lock = slot / ".git" / "index.lock"
    lock.write_text("", encoding="utf-8")
    os.utime(str(lock), (old, old))
    # upstream changes the same log line
    (coord / GW.LOG_REL).write_text("# Outside Reviewer Log\nupstream entry\n", encoding="utf-8")
    _git(coord, "commit", "-m", "upstream log", "--", GW.LOG_REL)
    _git(coord, "push", "origin", "main")

    def session(prompt, model, cwd, session_dir, timeout=None):
        (Path(cwd) / "docs").mkdir(parents=True, exist_ok=True)
        (Path(cwd) / "docs" / "RM_FORM.txt").write_text("DONE_RM_FORM\n", encoding="utf-8")
        stale = Path(cwd) / ".git" / "index.lock"       # a git the session ran was killed and left its lock
        stale.write_text("", encoding="utf-8")
        os.utime(str(stale), (old, old))
        return {"rc": 0, "answer": "done"}

    res = GW.run_slots_pass(
        repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=1, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: sync_repo(coord), slot_syncer=sync_repo,
        events_reader=lambda: [_ev_file("RM_FORM", effect="path-has:docs/RM_FORM.txt::DONE_RM_FORM")],
        slot_publisher=publish_repo, session_runner=session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        review_status_runner=lambda act, rel: (True, "OK"), sync_retry_wait_s=0, sleep_fn=lambda s: None,
    )
    assert [r["action"] for r in res["results"]] == ["landed"], res
    kept = list(Path(state, "slot_dirt", "slot-1").glob("*/*"))
    assert len(kept) == 1 and "never landed" in kept[0].read_text(encoding="utf-8"), kept


def main():
    tests = (
        t_slots_run_multiple_tickets_in_isolated_checkouts_within_cap,
        t_slots_never_overlap_tickets_naming_same_file,
        t_wedged_slot_ends_by_hang_guard_without_blocking_other_slots,
        t_slot_landings_serialize_and_retry_when_main_moves,
        t_status_file_shows_each_slot_and_its_ticket,
        t_hang_guard_ends_the_session_process_group,
        t_a_slot_clones_and_catches_up_from_the_coordinator_on_this_disk,
        t_waiting_for_conductor_drops_a_publish_failure_whose_ticket_is_closed,
        t_an_unmarked_ticket_whose_whole_job_is_in_hand_is_not_taken_again,
        t_a_ticket_the_archmagi_lane_holds_is_not_taken,
        t_a_slot_whose_sync_fails_retries_and_a_sync_end_is_no_stalled_session,
        t_a_take_with_no_end_and_no_live_job_is_released_at_pass_start,
        t_a_slot_repairs_its_faults_of_form_and_the_job_goes_on,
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
