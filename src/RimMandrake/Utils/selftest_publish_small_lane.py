#!/usr/bin/env python3
"""The publish door's small lane, its independent trees and its timing record.

Item RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH. Page:
design/specs/2026-12-01-publish-door-delta/boundary.md (promises small_publish_passes_held_slots,
independent_trees_never_shared, door_keeps_a_timing_record). The measurement:
design/specs/2026-12-02-publish-wait-measured/measurement.md.

    python3 selftest_publish_small_lane.py            the promises
    python3 selftest_publish_small_lane.py --mutants  also plant one fault per promise and see each go red
"""
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish as P                                 # noqa: E402
import selftest_publish_tree_checks as fixtures     # noqa: E402
import treecheck_slots as slots                     # noqa: E402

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
    """A publish with one pipeline test lands while every tree-check slot is held, and its test still runs."""
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, QUIET):
        work, marker, paths = pipeline_repo(tmp, "small")
        plant, asked = asked_wide()
        with plant:
            error, log = fixtures.publish_call(work, paths)
        assert not asked, "a small publish asked for a tree-check slot: %s" % log
        assert not error and "PUBLISHED " in log, (error, log)
        assert marker.exists() and "pipeline checks: 1 green" in log, "the selected pipeline test did not run: " + log
        assert "independent tree lane" in log, log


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


def read_record(path):
    return [json.loads(ln) for ln in Path(path).read_text().splitlines() if ln.strip()]


def t_door_keeps_a_timing_record():
    with tempfile.TemporaryDirectory() as tmp:
        log_file = Path(tmp) / "timing" / "door.jsonl"
        with patch.dict(os.environ, dict(QUIET, PUBLISH_TIMING_LOG=str(log_file), RM_ROLE_UNIT="rm-detached-probe")):
            work, _marker, paths = pipeline_repo(tmp, "timed")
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


def t_no_record_from_a_fixture_by_default():
    """A fixture repo (no door code in it) writes no line to the machine's record unless a test names one."""
    import door_timing
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"PUBLISH_TIMING_LOG": ""}):
        os.environ.pop("RM_UNDER_SELFTEST", None)       # restored by patch.dict: the fixture rule alone must hold
        assert door_timing.log_path(tmp) is None, "a fixture repo would write the machine's timing record"


TESTS = (t_small_publish_passes_held_slots, t_many_tests_take_the_wide_slot, t_one_tree_machine_keeps_the_wide_slot,
         t_independent_trees_never_shared, t_extra_independent_trees_are_removed, t_door_keeps_a_timing_record,
         t_a_refused_publish_is_recorded, t_record_failure_never_stops_a_publish, t_no_record_from_a_fixture_by_default)


def mutants():
    import door_timing

    def lock_ignored(lock):
        fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o644)
        return fd, None

    def write_raises(path, line):
        raise OSError("planted: the record write fails loudly")

    for test, plant in (
        (t_small_publish_passes_held_slots, patch.object(P, "takes_wide_slot", lambda n, is_text: n > 0)),
        (t_many_tests_take_the_wide_slot, patch.object(P, "takes_wide_slot", lambda n, is_text: P.text_in_slot())),
        (t_one_tree_machine_keeps_the_wide_slot, patch.object(P, "text_in_slot", lambda: False)),
        (t_independent_trees_never_shared, patch.object(P, "_take_kept_lock", lock_ignored)),
        (t_extra_independent_trees_are_removed, patch.object(P, "text_n", lambda: 4)),
        (t_door_keeps_a_timing_record, patch.object(door_timing, "_append", lambda path, line: None)),
        (t_a_refused_publish_is_recorded, patch.object(door_timing, "result_of_refusal", lambda e: "PUBLISHED ?")),
        (t_record_failure_never_stops_a_publish, patch.object(door_timing, "SWALLOW", ())),
        (t_no_record_from_a_fixture_by_default, patch.object(door_timing, "_holds_the_door", lambda top: True)),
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
