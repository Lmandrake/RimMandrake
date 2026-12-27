#!/usr/bin/env python3
"""The publish door's small lane, its independent trees and its timing record.

Item RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH. Page:
design/specs/2026-12-01-publish-door-delta/boundary.md (promises small_publish_passes_held_slots,
independent_trees_never_shared, door_keeps_a_timing_record). The measurement:
design/specs/2026-12-02-publish-wait-measured/measurement.md.

    python3 selftest_publish_small_lane.py            the promises
    python3 selftest_publish_small_lane.py --mutants  also plant one fault per promise and see each go red
"""
import contextlib
import errno
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish as P                                 # noqa: E402
import selftest_publish_tree_checks as fixtures     # noqa: E402
import treecheck_slots as slots                     # noqa: E402
import time_budget                                  # noqa: E402

QUIET = {slots.HELD_ENV: "", P.TEXT_IN_SLOT_ENV: "", "RM_PUBLISH_SKIP_PIPELINE_CHECKS": "", "PUBLISH_TEXT_TREES": "",
         P.SMALL_LANE_ENV: ""}


def pipeline_repo(tmp, name):
    """-> (work clone, marker, paths): a landing fixture whose change selects one pipeline test (an any_change row)."""
    work, _up = fixtures.landing_repo(tmp, name)
    marker = Path(tmp) / (name + "-pipeline-ran")
    script = "pipeline_probe.py"
    row = f"{P.PIPELINE_TESTS}/tests/pipeline_probe.json"
    fixtures.script(work, script, f"from pathlib import Path\nPath({str(marker)!r}).touch()\nprint('probe green')\n")
    (Path(work) / row).parent.mkdir(parents=True)
    fixtures.script(work, row, json.dumps({"test": script, "any_change": True, "inputs": ["src/other.txt"]}))
    return work, marker, ["src/other.txt", script, row]


def asked_wide():
    """-> (patch, asked): Gate.take patched so the tree-check gate raises (both slots held, forever); asked lists each ask."""
    real, asked = slots.Gate.take, []

    def take(gate, *a, **k):
        if gate.root.endswith(P.TREECHECK_GATE):
            asked.append(gate.root)
            raise AssertionError("the publish asked for a held tree-check slot")
        return real(gate, *a, **k)
    return patch.object(slots.Gate, "take", take), asked


def publish_past_held_slots(work, paths):
    """A publish under asked_wide(): its ask for a held slot ends it (the held gate raises)."""
    try:
        return fixtures.publish_call(work, paths)
    except AssertionError as e:
        return str(e), ""


def t_small_publish_passes_held_slots():
    """A publish with one pipeline test lands while every tree-check slot is held; each selected check runs, waits for a
    check slot, and a red pipeline check still refuses."""
    env = dict(QUIET, **{slots.CHECK_HELD_ENV: "", slots.LOAD_GATE_ENV: "0"})
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, env):
        work, marker, paths = pipeline_repo(tmp, "small")
        real_take = slots.Gate.take
        asked_wide_slots, check_slots = [], []

        def watch_take(gate, *a, **k):
            if gate.root.endswith(P.TREECHECK_GATE):
                asked_wide_slots.append(gate.root)
                raise AssertionError("the publish asked for a held tree-check slot")
            if gate.root.endswith(P.CHECK_GATE):
                check_slots.append(gate.root)
            return real_take(gate, *a, **k)

        with patch.object(slots.Gate, "take", watch_take):
            error, log = fixtures.publish_call(work, paths)
        assert not asked_wide_slots, "a small publish asked for a tree-check slot: %s" % log
        assert not error and "PUBLISHED " in log, (error, log)
        assert marker.exists() and "pipeline checks: 1 green" in log, "the selected pipeline test did not run: " + log
        assert len(check_slots) >= 2, "small-lane checks did not wait for check slots: %s" % check_slots
        assert "independent tree lane" in log, log

        red_work, _red_marker, red_paths = pipeline_repo(tmp, "small_red")
        fixtures.script(red_work, "pipeline_probe.py", "raise SystemExit('FAIL small lane pipeline red')\n")
        plant, red_asked = asked_wide()
        with plant:
            red_error, red_log = fixtures.publish_call(red_work, red_paths)
        assert not red_asked, "a red small publish asked for a tree-check slot: %s" % red_log
        assert red_error and "small lane pipeline red" in red_error, (red_error, red_log)


def t_many_tests_take_the_wide_slot():
    """At SMALL_LANE_MAX selected tests the publish waits for a tree-check slot, as before."""
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, QUIET), patch.object(P, "SMALL_LANE_MAX", 1):
        work, marker, paths = pipeline_repo(tmp, "wide")
        plant, asked = asked_wide()
        with plant:
            publish_past_held_slots(work, paths)
        assert asked and not marker.exists(), "a publish at SMALL_LANE_MAX tests passed the tree-check slot"


def t_one_tree_machine_keeps_the_wide_slot():
    """With PUBLISH_TEXT_IN_SLOT (a machine that keeps one tree) a publish with any pipeline test takes the wide slot."""
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, dict(QUIET, **{P.TEXT_IN_SLOT_ENV: "1"})):
        work, marker, paths = pipeline_repo(tmp, "onetree")
        plant, asked = asked_wide()
        with plant:
            publish_past_held_slots(work, paths)
        assert asked and not marker.exists(), "a one-tree machine ran pipeline tests outside the wide slot"


def take_in_thread(top, gitdir, got):
    def run():
        got.append(P._take_lane(top, gitdir, P.TEXT_LANE))
    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t


def t_independent_trees_never_shared():
    """Two small publishes at once get two trees; when all text_n() trees are held, the next one waits for a free one
    and then gets the freed tree, never a held one."""
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, dict(QUIET, PUBLISH_TEXT_TREES="2")):
        top = Path(tmp) / "clone"
        fixtures.g("init", "-q", str(top), cwd=tmp)
        gitdir = str(top / ".git")
        first = P._take_lane(str(top), gitdir, P.TEXT_LANE)
        assert first[1] is not None, first
        got2 = []
        t2 = take_in_thread(str(top), gitdir, got2)
        t2.join(10)
        assert not t2.is_alive() and got2, "a second small publish waited while the lane had a free tree"
        assert got2[0][0] != first[0], "two publishes were given one tree: %s" % first[0]
        got3 = []
        t3 = take_in_thread(str(top), gitdir, got3)
        t3.join(1.5)
        assert t3.is_alive() and not got3, "a third publish took a tree while both were held: %s" % got3
        os.close(first[1])
        t3.join(10)
        assert got3 and got3[0][0] == first[0], "the waiting publish did not get the freed tree: %s" % got3
        for fd in (got2[0][1], got3[0][1]):
            os.close(fd)


def t_small_publishes_check_in_distinct_trees():
    """Two publish calls sharing a kept-tree directory can enter their pipeline checks at once."""
    with tempfile.TemporaryDirectory() as tmp:
        # The door serializes publishes from one clone. Use separate clones on the same simulated machine.
        first, first_marker, first_paths = pipeline_repo(tmp, "first")
        second, second_marker, second_paths = pipeline_repo(tmp, "second")
        entered = Queue()
        release = threading.Event()
        run_pipeline = P.run_selected_pipeline

        def pause_at_pipeline(tree, *args, **kwargs):
            entered.put(Path(tree).resolve())
            assert release.wait(45), "the pipeline checks were not released"
            return run_pipeline(tree, *args, **kwargs)

        env = dict(QUIET, PUBLISH_TEXT_TREES="2", **{P.KEPT_ROOT_ENV: str(Path(tmp) / "kept")})
        with patch.dict(os.environ, env), patch.object(P, "run_selected_pipeline", pause_at_pipeline), \
                ThreadPoolExecutor(max_workers=2) as pool:
            try:
                one = pool.submit(P.publish, first, first_paths, "first fixture change")
                first_tree = entered.get(timeout=time_budget.CALL_S)
                two = pool.submit(P.publish, second, second_paths, "second fixture change")
                second_tree = entered.get(timeout=time_budget.CALL_S)
                assert first_tree != second_tree, f"overlapping publishes checked in {first_tree}"
            finally:
                release.set()
            assert one.result() and two.result(), "both fixture publishes must land"
        assert first_marker.exists() and second_marker.exists(), "both pipeline probes must run"


def t_extra_independent_trees_are_removed():
    """A tree past text_n() goes when no publish holds it; a held one stays."""
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, dict(QUIET, PUBLISH_TEXT_TREES="2")):
        names = [P.text_lane_name(i) for i in range(4)]
        for n in names:
            (Path(tmp) / n).mkdir()
        held = os.open(str(Path(tmp) / (names[3] + ".lock")), os.O_CREAT | os.O_RDWR)
        import fcntl
        fcntl.flock(held, fcntl.LOCK_EX)
        P._drop_extra_kept(tmp)
        os.close(held)
        have = sorted(n for n in os.listdir(tmp) if not n.endswith(".lock"))
        assert have == sorted([names[0], names[1], names[3]]), have


def t_a_kept_tree_that_no_lane_uses_is_removed():
    """Guardian ran the tip check until 2026-12-15; its 7.1 GB tree stood until ~/rmbig read 0 MB free on 2026-12-27."""
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, dict(QUIET, PUBLISH_TEXT_TREES="1")):
        def tree(name, days, git=True):
            d = Path(tmp) / (P.CHECKTREE_PREFIX + name)
            (d / ".git" if git else d).mkdir(parents=True)
            if git:
                os.utime(d / ".git", (time.time() - days * 86400,) * 2)
        for name, days in (("tip", 12), ("refresh", 6), ("kept-0", 0), ("recovery", 12)):
            tree(name, days)
        tree("half", 0, git=False)              # being made: no .git yet, so its last use is not known
        (Path(tmp) / "other").mkdir()
        held = os.open(str(Path(tmp) / (P.RECOVERY_LANE + ".lock")), os.O_CREAT | os.O_RDWR)
        import fcntl
        fcntl.flock(held, fcntl.LOCK_EX)
        P._drop_extra_kept(tmp)
        os.close(held)
        have = sorted(n for n in os.listdir(tmp) if not n.endswith(".lock"))
        assert have == sorted(["other"] + [P.CHECKTREE_PREFIX + n for n in ("refresh", "kept-0", "recovery", "half")]), have


def read_record(path):
    return [json.loads(ln) for ln in Path(path).read_text().splitlines() if ln.strip()]


def t_door_keeps_a_timing_record():
    with tempfile.TemporaryDirectory() as tmp:
        log_file = Path(tmp) / "timing" / "door.jsonl"
        with patch.dict(os.environ, dict(QUIET, PUBLISH_TIMING_LOG=str(log_file), RM_ROLE_UNIT="rm-detached-probe")):
            work, _marker, paths = pipeline_repo(tmp, "timed")
            base = fixtures.head_of(str(Path(tmp) / "timed.git"), "main")
            error, log = fixtures.publish_call(work, paths)
        assert not error, (error, log)
        recs = read_record(log_file)
        assert len(recs) == 1, recs
        r = recs[0]
        for key in ("start", "run", "lane", "slot_wait_s", "tree_wait_s", "checks", "pipeline_selected", "result",
                    "total_s"):
            assert key in r, "the record lacks %s: %s" % (key, r)
        assert r["run"].startswith("rm-detached-probe"), r["run"]
        assert r["lane"] == "independent", r
        assert r.get("base") == base, r
        assert r.get("changed_paths") == sorted(paths), r
        candidate = r.get("candidate")
        assert candidate and fixtures.head_of(work, candidate) == candidate, r
        assert fixtures.head_of(work, candidate + "^") == base, r
        assert fixtures.head_of(work, candidate + "^{tree}") == fixtures.head_of(work, "HEAD^{tree}"), r
        assert r["result"].startswith("PUBLISHED "), r["result"]
        kinds = {(c["kind"], c["test"]) for c in r["checks"]}
        assert ("pipeline check", "pipeline_probe.py") in kinds and ("tree check", "ledger_check.py") in kinds, kinds
        assert all(isinstance(c["s"], (int, float)) and "wait_s" in c and "rc" in c for c in r["checks"]), r["checks"]
        why = r["pipeline_selected"].get("pipeline_probe.py")
        assert why and isinstance(why, str), r["pipeline_selected"]


def t_a_refused_publish_is_recorded():
    with tempfile.TemporaryDirectory() as tmp:
        log_file = Path(tmp) / "door.jsonl"
        with patch.dict(os.environ, dict(QUIET, PUBLISH_TIMING_LOG=str(log_file))):
            work, _marker, paths = pipeline_repo(tmp, "refused")
            fixtures.script(work, "src/other.txt", "BAD\n")
            error, log = fixtures.publish_call(work, paths)
        assert error, log
        r = read_record(log_file)[-1]
        assert r["result"].startswith("REFUSED"), r


def t_record_failure_never_stops_a_publish():
    with tempfile.TemporaryDirectory() as tmp:
        blocker = Path(tmp) / "a-file"
        blocker.write_text("not a folder\n")
        with patch.dict(os.environ, dict(QUIET, PUBLISH_TIMING_LOG=str(blocker / "door.jsonl"))):
            work, _marker, paths = pipeline_repo(tmp, "unwritable")
            error, log = fixtures.publish_call(work, paths)
        assert not error and "PUBLISHED " in log, (error, log)
        assert "WARNING: the door's timing record" in log, log


def t_record_warning_failure_never_escapes():
    import door_timing

    with tempfile.TemporaryDirectory() as tmp:
        blocker = Path(tmp, "a-file")
        blocker.touch()
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        def warn(message, *, flush):
            os.write(write_fd, (message + "\n").encode())

        try:
            with patch.dict(os.environ, {"PUBLISH_TIMING_LOG": str(blocker / "door.jsonl")}), \
                    patch.object(door_timing, "print", warn, create=True):
                path, reason = door_timing.finish(door_timing.begin(tmp), "PUBLISHED probe")
        finally:
            os.close(write_fd)
        assert path is None and reason.startswith("unwritten:"), (path, reason)


def t_no_record_from_a_fixture_by_default():
    """A fixture repo (no door code in it) writes no line to the machine's record unless a test names one."""
    import door_timing
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"PUBLISH_TIMING_LOG": ""}):
        os.environ.pop("RM_UNDER_SELFTEST", None)       # restored by patch.dict: the fixture rule alone must hold
        assert door_timing.log_path(tmp) is None, "a fixture repo would write the machine's timing record"


def t_the_storage_root_is_read_once_per_process():
    """log_path starts the agent-storage helper once per process: a run's return asks for it six times (run_speed)."""
    import door_timing
    calls = []

    def helper(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "/probe-root\n", "")
    with patch.dict(os.environ, {"PUBLISH_TIMING_LOG": ""}), patch.object(door_timing, "_holds_the_door", lambda top: True), \
            patch.object(door_timing.subprocess, "run", helper), patch.object(door_timing, "_ROOT", [], create=True):
        os.environ.pop("RM_UNDER_SELFTEST", None)
        got = [door_timing.log_path("/x") for _ in range(6)]
    assert got == [os.path.join("/probe-root", door_timing.LOG_REL)] * 6, got
    assert len(calls) == 1, "the storage helper ran %d times for 6 asks" % len(calls)


# ---- part 3: the read-record refresh (door_reads_refresh.py) ---------------------------------------------------

READS_A = "import lib_a\nprint('A green')\n"
READS_B = "import lib_b\nprint('B green')\n"


def refresh_origin(tmp):
    """-> (bare origin, seed clone, work clone): origin/main holds two pipeline tests, each reading its own module."""
    import shared_lists
    bare, seed, work = (os.path.join(tmp, n) for n in ("origin.git", "seed", "work"))
    fixtures.g("init", "-q", "--bare", bare, cwd=tmp)
    fixtures.g("clone", "-q", bare, seed, cwd=tmp)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        fixtures.g("config", k, v, cwd=seed)
    for rel, text in (("t_a.py", READS_A), ("t_b.py", READS_B), ("lib_a.py", "A = 1\n"), ("lib_b.py", "B = 1\n")):
        fixtures.script(seed, rel, text)
    shared_lists.write_pipeline_tests(seed, {"timeout_s": 120, "pipeline_files": ["*.py"], "tests": [
        {"test": "t_a.py", "seconds": 1}, {"test": "t_b.py", "seconds": 1}]})
    fixtures.g("add", "-A", cwd=seed)
    fixtures.g("commit", "-q", "-m", "two tests", cwd=seed)
    fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
    fixtures.g("clone", "-q", bare, work, cwd=tmp)
    return bare, seed, work


def push_change(seed, rel, text, msg):
    fixtures.script(seed, rel, text)
    fixtures.g("commit", "-q", "-am", msg, cwd=seed)
    fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
    return fixtures.head_of(seed)


def refresh_env(tmp):
    return patch.dict(os.environ, dict(QUIET, PUBLISH_RM_ROOT=tmp, RM_PUBLISH_LOAD_GATE="0"))


def run_refresh(tmp, work, **kw):
    import door_reads_refresh as RR
    alarms = []
    with refresh_env(tmp), patch.object(P, "RM_ROOT", tmp):
        reading = RR.refresh(work,
                             alarm=lambda top, test, reason: alarms.append((test, reason)), **kw)
    return reading, alarms


def fresh_states(tmp, work):
    import door_reads as DR
    import door_reads_refresh as RR
    blobs = DR.tree_blobs(lambda *a: P.run(work, *a, check=False), "refs/remotes/origin/main")
    store = os.path.join(tmp, P.DOOR_READS)
    return {t: DR.freshness(store, t, blobs)[0] for t in ("t_a.py", "t_b.py")}, RR


def t_refresh_makes_stale_records_fresh():
    """A first run records both tests; after origin changes lib_a.py only t_a.py is stale, the refresh runs only it,
    and then every record decides at origin/main."""
    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        first, _ = run_refresh(tmp, work)
        assert sorted(first["ran"]) == ["t_a.py", "t_b.py"] and first["made_fresh"] == 2, first
        push_change(seed, "lib_a.py", "A = 2\n", "change lib_a")
        reading, alarms = run_refresh(tmp, work)
        assert reading["stale_before"] == 1 and reading["ran"] == ["t_a.py"], reading
        assert reading["made_fresh"] == 1 and not alarms, (reading, alarms)
        fixtures.g("fetch", "-q", "origin", cwd=work)
        states, RR = fresh_states(tmp, work)
        assert states == {"t_a.py": "fresh", "t_b.py": "fresh"}, states
        assert json.loads(Path(tmp, RR.STATE, "reading.json").read_text())["sha"] == fixtures.head_of(seed)


def t_refresh_red_raises_the_alarm_with_its_range():
    """A test red twice in the refresh (once in its batch, once alone) raises the door's alarm, with the test and the
    commit range, and keeps no record (the next door still runs it). A test red in its batch but green alone is flaky:
    no alarm is raised and its fresh record is kept."""
    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        run_refresh(tmp, work)
        before = fixtures.head_of(seed)
        counter = Path(tmp) / "red_runs.txt"
        after = push_change(
            seed, "lib_a.py",
            f"from pathlib import Path\np = Path({str(counter)!r})\n"
            "n = int(p.read_text()) + 1 if p.exists() else 1\np.write_text(str(n))\n"
            "raise SystemExit('FAIL lib_a is broken')\n",
            "break lib_a",
        )
        reading, alarms = run_refresh(tmp, work)
        assert int(counter.read_text()) == 2, "a real red must run twice (batch + alone), got %s" % counter.read_text()
        assert [a[0] for a in alarms] == ["t_a.py"], alarms
        assert before[:12] in alarms[0][1] and after[:12] in alarms[0][1], alarms
        assert reading["red"] == ["t_a.py"] and reading["made_fresh"] == 0, reading
        fixtures.g("fetch", "-q", "origin", cwd=work)
        states, _ = fresh_states(tmp, work)
        assert states["t_a.py"] == "stale", states

        flaky_counter = Path(tmp) / "flaky_runs.txt"
        push_change(
            seed, "lib_a.py",
            f"from pathlib import Path\np = Path({str(flaky_counter)!r})\n"
            "n = int(p.read_text()) + 1 if p.exists() else 1\np.write_text(str(n))\n"
            "if n == 1: raise SystemExit('FAIL transient batch flake')\n",
            "flaky once in batch, green alone",
        )
        flaky_reading, flaky_alarms = run_refresh(tmp, work)
        assert int(flaky_counter.read_text()) == 2, "a flaky test must run twice (batch + alone)"
        assert flaky_reading["flaky"] == ["t_a.py"] and not flaky_reading["red"] and not flaky_alarms, (
            flaky_reading, flaky_alarms)
        assert flaky_reading["made_fresh"] == 1, flaky_reading
        fixtures.g("fetch", "-q", "origin", cwd=work)
        flaky_states, _ = fresh_states(tmp, work)
        assert flaky_states["t_a.py"] == "fresh", flaky_states


def t_refresh_red_is_not_a_failed_unit():
    """A finished pass that found a red did its work: the red has its own incident, so main() exits 0 and the unit does
    not read as a dead timer. A red whose incident could not be recorded has no other voice: it exits 1."""
    import door_reads_refresh as RR

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        run_refresh(tmp, work)
        push_change(seed, "lib_a.py", "raise SystemExit('FAIL lib_a.py broken')\n", "plant a red")
        for unrecorded, want in ((None, 0), ("planted: no store", 1)):
            alarms = []

            def alarm(top, test, reason):
                alarms.append(test)
                return unrecorded

            state = os.path.join(tmp, RR.STATE)
            if os.path.isfile(os.path.join(state, "state.json")):
                doc, _why = RR._read_json(os.path.join(state, "state.json"))
                doc.pop("done", None)
                doc.pop("tip", None)
                RR._write_json(os.path.join(state, "state.json"), doc)
            with refresh_env(tmp), patch.object(P, "RM_ROOT", tmp), patch.object(P, "tree_red_alarm", alarm), \
                    patch.object(P, "install_term_handlers", lambda: None):
                code = RR.main(["run", "--top", work])
            assert alarms == ["t_a.py"] and code == want, (unrecorded, alarms, code)


def t_refresh_runs_only_under_the_load_line():
    with tempfile.TemporaryDirectory() as tmp:
        _bare, _seed, work = refresh_origin(tmp)
        with patch.object(slots, "load_over", lambda read=None: (True, "planted: the load is over its line")):
            reading, _ = run_refresh(tmp, work)
        assert reading["ran"] == [] and "load" in (reading["stopped"] or ""), reading
        with patch.object(slots, "load_over", lambda read=None: (None, "planted: the load cannot be read")):
            reading, _ = run_refresh(tmp, work)
        assert reading["ran"] == [] and reading["stopped"], reading


def t_refresh_runs_under_the_door_bypass():
    import door_reads_refresh as RR
    seen = {}

    def spy(top, **kwargs):
        seen.update({k: os.environ.get(k) for k in P.SKIP_VARS})
        return {"unrecorded": [], "could_not_look": None, "stopped": None}

    with patch.dict(os.environ, {k: "the owner's bypass" for k in P.SKIP_VARS}), \
            patch.object(RR, "refresh", spy), patch.object(P, "install_term_handlers", lambda: None), \
            patch.object(sys.stdout, "reconfigure", lambda **kwargs: None, create=True):
        assert RR.main(["run", "--top", "unused"]) == 0
    assert seen == {k: None for k in P.SKIP_VARS}, "the refresh's tests read the door's bypass: %s" % seen


def t_refresh_finishes_a_pass_on_one_tip():
    """GPT's counterexample to the verifier (02-gpt.md, B1 verifier): continuous churn while an older verification is
    unfinished. A pass stopped part way stays on its tip when origin/main moves; the next run finishes that tip, and only
    then does a run take the newest tip."""
    import door_reads_refresh as RR

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        run_refresh(tmp, work)
        fixtures.script(seed, "lib_a.py", "A = 2\n")
        fixtures.script(seed, "lib_b.py", "B = 2\n")
        fixtures.g("commit", "-q", "-am", "both stale", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        pinned = fixtures.head_of(seed)
        with patch.object(RR, "_load_stop", side_effect=[None, None, "planted stop"]):
            part, _ = run_refresh(tmp, work, batch=1)
        assert part["sha"] == pinned and part["ran"] == ["t_a.py"] and part["stopped"], part
        newest = push_change(seed, "lib_a.py", "A = 3\n", "origin moves on")
        rest, _ = run_refresh(tmp, work)
        assert rest["sha"] == pinned and rest["ran"] == ["t_b.py"] and rest["newest"] == newest, rest
        assert rest["last_pass"]["sha"] == pinned, rest
        nxt, _ = run_refresh(tmp, work)
        assert nxt["sha"] == newest and nxt["ran"] == ["t_a.py"] and nxt["last_pass"]["sha"] == newest, nxt


def t_refresh_reads_its_oldest_uncovered_landing():
    """The reading names the last finished pass and the age of the oldest landing on origin/main that no finished pass
    covered: 0 when the last pass is at the tip; the landing's age while it waits; the time since the first run while no
    pass has finished."""
    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        with patch.object(slots, "load_over", lambda read=None: (True, "planted: over the line")):
            blind, _ = run_refresh(tmp, work)
        assert blind["last_pass"] is None and blind["oldest_uncovered_s"] is not None \
            and "no finished pass" in blind["oldest_uncovered"], blind
        done, _ = run_refresh(tmp, work)
        assert done["last_pass"]["sha"] == done["sha"] and done["oldest_uncovered_s"] == 0, done
        hour_ago = "%d +0000" % (time.time() - 3600)
        with patch.dict(os.environ, {"GIT_COMMITTER_DATE": hour_ago, "GIT_AUTHOR_DATE": hour_ago}):
            first = push_change(seed, "lib_a.py", "A = 2\n", "an hour old")
        push_change(seed, "lib_b.py", "B = 2\n", "new")
        with patch.object(slots, "load_over", lambda read=None: (True, "planted: over the line")):
            waiting, _ = run_refresh(tmp, work)
        assert waiting["stopped"] and waiting["oldest_uncovered"].startswith(first[:12]) \
            and 3500 <= waiting["oldest_uncovered_s"] <= 4000, waiting


def t_a_bounded_refresh_runs_past_the_load_line():
    """In the unit, the slice bounds the refresh (CPUQuota, MemoryMax) and RM_REFRESH_BOUNDED=1 says so: the load line
    stops it no more (on 2026-12-03 the load line stopped it on most runs on both machines, with processors idle)."""
    with tempfile.TemporaryDirectory() as tmp:
        _bare, _seed, work = refresh_origin(tmp)
        with patch.object(slots, "load_over", lambda read=None: (True, "planted: the load is over its line")), \
                patch.dict(os.environ, {"RM_REFRESH_BOUNDED": "1"}):
            reading, _ = run_refresh(tmp, work)
        assert sorted(reading["ran"]) == ["t_a.py", "t_b.py"] and not reading["stopped"] and reading["bounded"], reading


def t_refresh_red_opens_the_publish_incident():
    """A red at the tip opens the publish incident through the real route (publish.tree_red_alarm, incident.signal):
    a planted red in a repo that holds the door, under the machine's RM_ROOT, writes publish:tree_red:<test>."""
    import door_reads_refresh as RR

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        fixtures.script(seed, "src/RimMandrake/Utils/publish.py", "")
        fixtures.g("add", "-A", cwd=seed)
        fixtures.g("commit", "-q", "-m", "holds the door", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        fixtures.g("pull", "-q", cwd=work)
        ops = Path(tmp, "ops")
        ops.mkdir()
        run_refresh(tmp, work)
        push_change(seed, "lib_a.py", "raise SystemExit('FAIL lib_a is broken')\n", "plant a red")
        with refresh_env(tmp), patch.object(P, "RM_ROOT", tmp), \
                patch.dict(os.environ, {"RM_OPS_WATCH_DIR": str(ops)}):
            os.environ.pop("RM_UNDER_SELFTEST", None)
            reading = RR.refresh(work)
        told = (ops / "told.jsonl").read_text() if (ops / "told.jsonl").exists() else ""
        assert reading["red"] == ["t_a.py"] and "publish:tree_red:t_a.py" in told, (reading, told)


def t_a_bounded_run_keeps_its_flag_from_its_tests():
    """The unit's RM_REFRESH_BOUNDED=1 bounds the refresh, not the tests it runs: on SteveDesktop 2026-12-03 8:37 PM PST
    the flag reached selftest_publish_small_lane and selftest_publish_delta under the refresh, their load-line cases read
    a bounded run, and the refresh raised two false publish incidents."""
    import door_reads_refresh as RR

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        push_change(seed, "t_a.py", "import os, sys\nimport lib_a\n"
                    "sys.exit('FAIL the refresh flag reached the test' if os.environ.get('RM_REFRESH_BOUNDED') else 0)\n",
                    "a test that reads the flag")
        with refresh_env(tmp), patch.object(P, "RM_ROOT", tmp), \
                patch.object(slots, "load_over", lambda read=None: (True, "planted: over the line")), \
                patch.dict(os.environ, {"RM_REFRESH_BOUNDED": "1"}), patch.object(P, "install_term_handlers", lambda: None):
            rc = RR.main(["run", "--top", work])
            left = os.environ.get("RM_REFRESH_BOUNDED")
        reading = json.loads(Path(tmp, RR.STATE, "reading.json").read_text())
        assert rc == 0 and reading["bounded"] and not reading["red"] and sorted(reading["ran"]) == ["t_a.py", "t_b.py"], \
            (rc, reading)
        assert left is None, left


def t_refresh_rechecks_load_between_batches():
    import door_reads_refresh as RR

    with tempfile.TemporaryDirectory() as tmp:
        _bare, _seed, work = refresh_origin(tmp)
        batches = []
        real_run = RR._run

        def run_batch(tree, checks, timeout_s):
            batches.append([c["test"] for c in checks])
            return real_run(tree, checks, timeout_s)

        def load_over(read=None):
            if read is not None:
                return False, "check slots are available"
            return bool(batches), "load rose after the first batch"

        with patch.object(RR, "_run", run_batch), patch.object(slots, "load_over", load_over):
            reading, _ = run_refresh(tmp, work, batch=1)
        assert len(batches) == 1 and len(reading["ran"]) == 1, (batches, reading)
        assert "load rose after the first batch" in (reading["stopped"] or ""), reading


def t_a_long_refresh_pass_keeps_its_reading_alive():
    """A refresh pass of hundreds of tests runs for hours and writes reading.json only at its end. On 2026-12-08 the live
    check of rm-door-reads-refresh.timer (reading max_age=2h) read the healthy, still-running refresh as broken: the
    reading was 8976 s old. Each batch is a sign of life, so the reading's age must restart at every batch."""
    import door_reads_refresh as RR

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        run_refresh(tmp, work)
        reading_path = Path(tmp, RR.STATE, "reading.json")
        push_change(seed, "lib_a.py", "A = 2\n", "change lib_a")
        push_change(seed, "lib_b.py", "B = 2\n", "change lib_b")
        long_ago = time.time() - 3 * 3600
        os.utime(reading_path, (long_ago, long_ago))
        ages, real_run = [], RR._run

        def run_batch(tree, checks, timeout_s):
            ages.append(time.time() - reading_path.stat().st_mtime)
            return real_run(tree, checks, timeout_s)

        with patch.object(RR, "_run", run_batch):
            reading, _ = run_refresh(tmp, work, batch=1)
        assert sorted(reading["ran"]) == ["t_a.py", "t_b.py"] and len(ages) == 2, (reading, ages)
        assert ages[1] < 600, "the reading was %d s old while the refresh was still running its second batch" % ages[1]


def t_refresh_records_checkout_failure():
    import door_reads_refresh as RR

    @contextlib.contextmanager
    def no_space(*args, **kwargs):
        raise OSError(errno.ENOSPC, "no space for the refresh checkout")
        yield

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        first, _ = run_refresh(tmp, work)
        sha = push_change(seed, "lib_a.py", "A = 2\n", "change lib_a")
        with patch.object(RR.P, "full_head_tree", no_space):
            reading, alarms = run_refresh(tmp, work)
        assert reading["sha"] == sha and not reading["ran"] and not alarms, (reading, alarms)
        assert "no space for the refresh checkout" in reading["could_not_look"], reading
        state = Path(tmp, RR.STATE)
        assert json.loads((state / "reading.json").read_text()) == reading
        assert json.loads((state / "state.json").read_text())["sha"] == first["sha"]


def t_refresh_takes_no_tree_check_slot():
    with tempfile.TemporaryDirectory() as tmp:
        _bare, _seed, work = refresh_origin(tmp)
        plant, asked = asked_wide()
        with plant:
            reading, _ = run_refresh(tmp, work)
        assert not asked and reading["made_fresh"] == 2, (asked, reading)


def t_refresh_retries_a_lost_fetch_race():
    """A peer's fetch in the same clone wins the ref update: the refresh fetches again and goes on. Three losses in a
    row, or any other fetch fault (tried once), read could_not_look."""
    import door_reads_refresh as RR
    real_run = P.run

    def lossy(words, losses, seen):
        def run(top, *args, **kw):
            if args[:1] == ("fetch",):
                seen.append(args)
                if len(seen) <= losses:
                    return subprocess.CompletedProcess(args, 1, "", words)
            return real_run(top, *args, **kw)
        return run

    race = "error: fetching ref refs/remotes/origin/main failed: incorrect old value provided"
    with tempfile.TemporaryDirectory() as tmp:
        _bare, _seed, work = refresh_origin(tmp)
        for words, losses, tries, looked in (
                (race, 1, 2, True), ("error: cannot lock ref 'refs/remotes/origin/main'", 2, 3, True),
                (race, 3, 3, False), ("fatal: Could not read from remote repository.", 1, 1, False)):
            seen = []
            with patch.object(RR.P, "run", lossy(words, losses, seen)), patch.object(RR.time, "sleep", lambda s: None):
                reading, _ = run_refresh(tmp, work)
            assert len(seen) == tries, (words, losses, len(seen), reading)
            assert (reading["could_not_look"] is None and bool(reading["sha"])) == looked, (words, losses, reading)


def t_footer_lands_pipeline_code_once():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow"))
    import detached_helper as DH
    assert "Land pipeline code once in a run" in DH.FOOTER, "the run footer lacks the land-code-once line"


def t_refresh_yields_to_a_waiting_tip_check():
    """refresh_yields_to_a_waiting_tip_check: a tip check that starts while a refresh holds the shared verifier lock waits
    for it; before its next batch the refresh gives it the lock, takes the lock back when the tip check is done, and
    finishes its pass in the same run. The tip check waits one batch, not a pass. (2026-12-07 04:33-06:51 PST: refresh
    passes held the lock 1258-1607 s each while the tip check was refused 41 times in 3 hours, and the pointer stood.)"""
    import door_reads_refresh as RR

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = refresh_origin(tmp)
        run_refresh(tmp, work)
        fixtures.script(seed, "lib_a.py", "A = 2\n")
        fixtures.script(seed, "lib_b.py", "B = 2\n")
        fixtures.g("commit", "-q", "-am", "both stale", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        pinned = fixtures.head_of(seed)
        events, tip = [], {}
        real_run = RR._run

        def a_tip_check():
            """What tip_check.check does when it finds the lock held: wait for it, run, let it go."""
            vlock = os.open(os.path.join(tmp, RR.VERIFIER_LOCK), os.O_CREAT | os.O_RDWR, 0o644)
            try:
                took, _waited = RR.wait_for_verifier(vlock, tmp, wait_s=20, poll_s=0.05)  # budget: fixture
                tip["took"] = took
                if took:
                    events.append("tip check runs")
                    time.sleep(0.3)
                    events.append("tip check done")
            except Exception as e:      # an older refresh has no way to wait: the tip check gets nothing
                tip["took"], tip["error"] = False, repr(e)
            finally:
                os.close(vlock)

        def run_and_start_a_tip_check(tree, checks, timeout_s, *a):
            events.append("batch " + checks[0]["test"])
            out = real_run(tree, checks, timeout_s, *a)
            if "thread" not in tip:
                tip["thread"] = threading.Thread(target=a_tip_check, daemon=True)
                tip["thread"].start()
                end = time.monotonic() + 20
                while not getattr(RR, "tip_waiting", lambda r: False)(tmp) and "took" not in tip and time.monotonic() < end:
                    time.sleep(0.02)    # the tip check is waiting before the refresh's next batch
            return out

        with patch.object(RR, "_run", run_and_start_a_tip_check):
            reading, _ = run_refresh(tmp, work, batch=1)
        tip["thread"].join(30)
        assert tip.get("took"), "the waiting tip check got nothing while the refresh ran: %s, events %s" % (tip, events)
        assert events == ["batch t_a.py", "tip check runs", "tip check done", "batch t_b.py"], events
        assert reading["sha"] == pinned and reading["ran"] == ["t_a.py", "t_b.py"] and not reading["stopped"], reading
        assert reading["gave_way"] == 1, reading
        assert not RR.tip_waiting(tmp), "no tip check waits once it is done"

TESTS = (t_small_publish_passes_held_slots, t_many_tests_take_the_wide_slot, t_one_tree_machine_keeps_the_wide_slot,
         t_independent_trees_never_shared, t_small_publishes_check_in_distinct_trees,
         t_extra_independent_trees_are_removed, t_a_kept_tree_that_no_lane_uses_is_removed, t_door_keeps_a_timing_record,
         t_a_refused_publish_is_recorded, t_record_failure_never_stops_a_publish, t_no_record_from_a_fixture_by_default, t_record_warning_failure_never_escapes,
         t_the_storage_root_is_read_once_per_process,
         t_refresh_makes_stale_records_fresh, t_refresh_red_raises_the_alarm_with_its_range,
         t_refresh_red_opens_the_publish_incident, t_refresh_red_is_not_a_failed_unit, t_refresh_runs_only_under_the_load_line, t_refresh_rechecks_load_between_batches,
         t_refresh_records_checkout_failure, t_a_long_refresh_pass_keeps_its_reading_alive, t_refresh_takes_no_tree_check_slot, t_refresh_retries_a_lost_fetch_race,
         t_refresh_runs_under_the_door_bypass, t_refresh_finishes_a_pass_on_one_tip, t_refresh_yields_to_a_waiting_tip_check,
         t_refresh_reads_its_oldest_uncovered_landing, t_a_bounded_refresh_runs_past_the_load_line,
         t_a_bounded_run_keeps_its_flag_from_its_tests, t_footer_lands_pipeline_code_once)


def mutants():
    import door_timing

    def lock_ignored(lock):
        fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o644)
        return fd, None

    import door_reads_refresh as RR
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow"))
    import detached_helper as DH
    real_tree = P.full_head_tree

    @contextlib.contextmanager
    def tree_in_a_slot(top, *a, **k):
        with slots.Gate(os.path.join(P.RM_ROOT, P.TREECHECK_GATE)) as gate:
            gate.take("planted: the refresh takes a tree-check slot")
            with real_tree(top, *a, **k) as tree:
                yield tree

    for test, plant in (
        (t_small_publish_passes_held_slots, patch.object(P, "takes_wide_slot", lambda n, is_text: n > 0)),
        (t_many_tests_take_the_wide_slot, patch.object(P, "takes_wide_slot", lambda n, is_text: P.text_in_slot())),
        (t_one_tree_machine_keeps_the_wide_slot, patch.object(P, "text_in_slot", lambda: False)),
        (t_independent_trees_never_shared, patch.object(P, "_take_kept_lock", lock_ignored)),
        (t_extra_independent_trees_are_removed, patch.object(P, "text_n", lambda: 4)),
        (t_a_kept_tree_that_no_lane_uses_is_removed, patch.object(P, "_kept_idle", lambda tree: False)),
        (t_door_keeps_a_timing_record, patch.object(door_timing, "_append", lambda path, line: None)),
        (t_a_refused_publish_is_recorded, patch.object(door_timing, "result_of_refusal", lambda e: "PUBLISHED ?")),
        (t_record_failure_never_stops_a_publish, patch.object(door_timing, "SWALLOW", ())),
        (t_no_record_from_a_fixture_by_default, patch.object(door_timing, "_holds_the_door", lambda top: True)),
        (t_refresh_makes_stale_records_fresh, patch.object(RR.DR, "freshness", lambda *a: ("fresh", None))),
        (t_refresh_red_raises_the_alarm_with_its_range, patch.object(RR, "_run", lambda *a: ({}, set()))),
        (t_refresh_runs_only_under_the_load_line, patch.object(RR, "_load_stop", lambda bounded_run=None: None)),
        (t_a_long_refresh_pass_keeps_its_reading_alive, patch.object(RR, "_beat", lambda state_path: None)),
        (t_refresh_takes_no_tree_check_slot, patch.object(RR.P, "full_head_tree", tree_in_a_slot)),
        (t_refresh_retries_a_lost_fetch_race, patch.object(RR, "FETCH_TRIES", 1)),
        (t_footer_lands_pipeline_code_once, patch.object(DH, "FOOTER", DH.FOOTER.replace("Land pipeline code once",
                                                                                         "Land code"))),
    ):
        with plant:
            try:
                test()
            except (AssertionError, OSError, P.Refuse) as e:
                print("RED planted fault %s: %s" % (test.__name__, str(e).splitlines()[0][:160] if str(e) else ""))
            else:
                raise AssertionError("plant survived: " + test.__name__)


def main():
    failed = 0
    for test in TESTS:
        try:
            test()
            print("PASS", test.__name__, flush=True)
        except Exception as e:      # noqa: BLE001 - each promise reports its own red
            failed += 1
            print("FAIL %s: %s" % (test.__name__, (str(e).splitlines() or [type(e).__name__])[0][:300]), flush=True)
    if failed:
        print("FAIL: %d check(s) failed" % failed)
        return 1
    if "--mutants" in sys.argv:
        mutants()
    print("selftest_publish_small_lane: all green")
    return 0


if __name__ == "__main__":
    sys.exit(main())
