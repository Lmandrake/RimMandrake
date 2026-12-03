#!/usr/bin/env python3
"""Offline fixtures and refusal replay for the publish selection boundary."""
import json
import os
from pathlib import Path
import tempfile
import sys
from unittest.mock import patch

import door_reads as DR
import publish as P
import selftest_publish_tree_checks as fixtures
import treecheck_slots as slots

ROOT = Path(__file__).resolve().parents[3]
PAGE = ROOT / "design/specs/2026-12-01-publish-door-delta"


def t_tree_checks_follow_their_inputs():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "check.py").write_text("import helper\n")
        (root / "helper.py").write_text("value = 1\n")
        cfg = {"checks": [{"test": "check.py", "inputs": ["mod/*.xml"]},
                          {"test": "always.py"},
                          {"test": "unknown.py", "inputs": ["read.py", 1]}]}
        for path, selected in (
            ("mod/value.xml", True), ("check.py", True), ("helper.py", True), ("mod/texture.png", False),
        ):
            expected = (["check.py"] if selected else []) + ["always.py", "unknown.py"]
            assert [c["test"] for c in P.tree_selection(tmp, [path], cfg)] == expected, path
        fixtures.g("init", "-q", cwd=tmp)
        fixtures.g("add", "--", "check.py", "helper.py", cwd=tmp)
        fixtures.g("commit", "-qm", "base", cwd=tmp)
        fixtures.g("update-ref", "refs/remotes/origin/main", "HEAD", cwd=tmp)
        fixtures.g("mv", "helper.py", "renamed.py", cwd=tmp)
        fixtures.g("commit", "-qm", "rename", cwd=tmp)
        changed = P._changed_since_origin(tmp)
        assert sorted(changed) == ["helper.py", "renamed.py"]
        assert P.tree_selection(tmp, changed, cfg, missing={"helper.py"})[0]["test"] == "check.py"
        (root / "broken.py").write_text("def invalid syntax")
        unreadable = {"test": "broken.py", "inputs": ["mod/*.xml"]}
        assert P.tree_selection(tmp, ["helper.py"], {"checks": [unreadable]}) == [unreadable]


def t_historical_catches_keep_their_check():
    cfg = json.loads((ROOT / P.TREE_CHECKS).read_text())
    cases = json.loads((PAGE / "refusal_paths.json").read_text())
    assert len(cases) == 8
    for case in cases:
        selected = P.tree_selection(str(ROOT), case["paths"], cfg)
        assert case["test"] in {Path(c["test"]).name for c in selected}, case


def t_unrelated_existing_red_warns_once():
    with tempfile.TemporaryDirectory() as tmp:
        work, up = fixtures.landing_repo(tmp, "same_red", origin_repairs=False)
        with patch.object(P, "tree_red_alarm") as alarm:
            error, log = fixtures.publish_call(work, ["src/other.txt"])
            alarm.assert_called_once()
            assert alarm.call_args.args[1:] == ("ledger_check.py", "FAIL STALE_TOKEN line2 deleted from data/ledger.txt")
        assert error is None and log.count("WARNING: PRE-EXISTING RED") == 1, (error, log)
        assert "data/ledger.txt" in log and fixtures.head_of(work) != up, log
        (Path(work) / "data/ledger.txt").write_text("changed, still missing the second line\n")
        error, _ = fixtures.publish_call(work, ["data/ledger.txt"])
        assert error and "data/ledger.txt" in error, error
        (Path(work) / "src/other.txt").write_text("BAD\n")
        # With line2 restored in this candidate, the different red must refuse.
        (Path(work) / "data/ledger.txt").write_text("line1\nline2\n")
        error, _ = fixtures.publish_call(work, ["src/other.txt", "data/ledger.txt"])
        assert error and "planted fault in src/other.txt" in error, error
    with tempfile.TemporaryDirectory() as tmp:
        work, _ = fixtures.landing_repo(tmp, "ref_red", commit_body="BAD\n")
        checker = Path(work) / "ledger_check.py"
        red = fixtures.LEDGER_CHECK.replace(
            'if os.path.isfile(other) and "BAD" in open(other).read():',
            'import subprocess\n'
            'landing = subprocess.check_output(["git", "rev-parse", "HEAD", "origin/main"]).split()\n'
            'if landing[0] == landing[1] and os.path.isfile(other) and "BAD" in open(other).read():',
        )
        checker.write_text(red)
        error, log = fixtures.publish_call(work, ["ledger_check.py", "src/other.txt"])
        assert error and "planted fault in src/other.txt" in error, (error, log)
    for origin_repairs in (True, False):
        with tempfile.TemporaryDirectory() as tmp:
            marker = str(Path(tmp) / "first-run")
            initial_red = (
                "from pathlib import Path\n"
                f"marker = Path({marker!r})\n"
                "if Path('src/other.txt').is_file() and not marker.exists():\n"
                "    marker.touch()\n"
                "    print('FAIL first reading was red')\n"
                "    raise SystemExit(1)\n"
            )
            work, _ = fixtures.landing_repo(tmp, "unproved_red", origin_repairs=origin_repairs,
                                             checker_source=initial_red + fixtures.LEDGER_CHECK)
            error, log = fixtures.publish_call(work, ["src/other.txt"])
            assert error and "first reading was red" in error, (error, log)


def t_directory_open_does_not_read_descendants():
    from selftest_door_reads import repo, write, commit, hooked

    with tempfile.TemporaryDirectory() as tmp:
        root = repo(tmp)
        write(root, "src/existing.txt", "source")
        write(root, "second/existing.txt", "source")
        write(root, "probe.py", "import os\nfd = os.open('src', os.O_RDONLY)\nos.close(fd)\n")
        write(root, "listing.py", "import os\nos.listdir('src')\n")
        write(root, "subtree.py", "import subprocess\nsubprocess.run(['git','grep','source','HEAD','--','src'], check=True, timeout=120)\n")
        write(root, "fds.py", "import os\nfor d in ('src', 'second'):\n fd = os.open(d, os.O_RDONLY)\n os.listdir(fd)\n os.close(fd)\n")
        commit(root, "inputs")
        blobs = DR.tree_blobs(lambda *a: P.run(root, *a, check=False), "HEAD")
        for test, expected in (("probe.py", "not touched"), ("listing.py", "not touched"), ("subtree.py", "touched")):
            rec = os.path.join(tmp, test + ".rec")
            result = hooked(root, test, rec)
            assert result.returncode == 0, result.stderr
            DR.keep(tmp, test, rec, blobs)
            assert DR.relation(tmp, test, {"src/existing.txt"}, blobs, listed=set())[0] == expected, test
        assert "src" not in DR.parse(os.path.join(tmp, "probe.py.rec"))["files"]
        legacy = Path(tmp) / "legacy.rec"
        legacy.write_text("R src\n")
        DR.keep(tmp, "legacy.py", legacy, blobs)
        assert DR.relation(tmp, "legacy.py", {"src/existing.txt"}, blobs, listed=set())[0] == "not touched"
        legacy_doc = Path(DR.records(tmp, "legacy.py")[0])
        parsed = json.loads(legacy_doc.read_text())
        parsed.pop("git_paths")
        parsed["format"] = 3
        legacy_doc.write_text(json.dumps(parsed))
        assert DR.relation(tmp, "legacy.py", {"src/existing.txt"}, blobs, listed=set())[0] == "unknown"
        assert DR.relation(tmp, "listing.py", {"src/new.txt"}, blobs, listed={"src/new.txt"})[0] == "touched"
        fds = os.path.join(tmp, "fds.rec")
        assert hooked(root, "fds.py", fds).returncode == 0
        assert {"src", "second"} <= DR.parse(fds)["dirs"]


def t_no_pipeline_checks_need_no_wide_slot():
    with tempfile.TemporaryDirectory() as tmp:
        work, _ = fixtures.landing_repo(tmp, "small")
        real = slots.Gate.take
        with patch.object(slots.Gate, "take", autospec=True) as take:
            # Only the tree-check gate is blocked. Per-check machine pacing remains active.
            def block_wide(gate, *args, **kwargs):
                if gate.root.endswith(P.TREECHECK_GATE):
                    raise AssertionError("small publish asked for a held wide slot")
                return real(gate, *args, **kwargs)
            take.side_effect = block_wide
            error, log = fixtures.publish_call(work, ["src/other.txt"])
            assert not error and "1 green" in log and "PUBLISHED " in log, (error, log)


def t_wide_publish_waits_for_a_tree_check_slot():
    with tempfile.TemporaryDirectory() as tmp:
        work, up = fixtures.landing_repo(tmp, "wide")
        marker = Path(tmp) / "pipeline-ran"
        script = "pipeline_probe.py"
        row = f"{P.PIPELINE_TESTS}/tests/pipeline_probe.json"
        paths = ["src/other.txt", script, row]
        fixtures.script(work, script, f"from pathlib import Path\nPath({str(marker)!r}).touch()\n")
        (Path(work) / row).parent.mkdir(parents=True)
        fixtures.script(work, row, json.dumps(
            {"test": script, "any_change": True, "inputs": ["src/other.txt"]}))

        root = os.path.join(P.RM_ROOT, P.TREECHECK_GATE)
        bare = str(Path(tmp) / "wide.git")
        say = slots.Gate.say
        waited = False
        with slots.Gate(root, n=1, held_env=None) as holder:
            holder.take()
            assert holder.fd is not None

            def release_at_wait(gate, message):
                nonlocal waited
                if gate.root == root and message.startswith("waiting "):
                    assert not marker.exists(), "the pipeline check ran while the slot was held"
                    assert fixtures.head_of(bare, "main") == up, "the publish pushed while the slot was held"
                    waited = True
                    holder.drop()
                    gate.poll_s = 0
                return say(gate, message)

            # one selected test is a small publish since SMALL_LANE_MAX (selftest_publish_small_lane.py): line it at 1
            with patch.object(slots, "slots_n", return_value=1), patch.object(slots.Gate, "say", release_at_wait), \
                 patch.object(P, "SMALL_LANE_MAX", 1), \
                 patch.dict(os.environ, {slots.HELD_ENV: "", P.TEXT_IN_SLOT_ENV: "", P.SMALL_LANE_ENV: "",
                                         "RM_PUBLISH_SKIP_PIPELINE_CHECKS": ""}):
                error, log = fixtures.publish_call(work, paths)
            assert not error and "PUBLISHED " in log and marker.exists(), (error, log)
            assert waited, "the selected pipeline check ran and pushed without waiting for the held slot"


def t_a_fixture_red_stays_off_the_alarm_ledger():
    # 2026-12-02 and 12-03: the planted codeonly.py of selftest_treecheck_slots.py --mutants opened a real incident
    with tempfile.TemporaryDirectory() as tmp:
        fixture, real, ops = (Path(tmp) / n for n in ("fixture", "real", "ops"))
        for folder in (fixture, real / "src/RimMandrake/Utils", ops):
            folder.mkdir(parents=True)
        (real / "src/RimMandrake/Utils/publish.py").write_text("")
        # the overrides a publish fixture sets: they make its temp repo look like one of the machine's clones
        with patch.dict(os.environ, {"RM_OPS_WATCH_DIR": str(ops), P.KEPT_ROOT_ENV: str(Path(tmp) / "kept")}):
            os.environ.pop("RM_UNDER_SELFTEST", None)
            P.tree_red_alarm(str(fixture), "codeonly.py", "FAIL the code-only check ran")
            assert not (ops / "told.jsonl").exists(), (ops / "told.jsonl").read_text()
            P.tree_red_alarm(str(real), "ledger_check.py", "FAIL a real red")
            assert "publish:tree_red:ledger_check.py" in (ops / "told.jsonl").read_text()


# The promises of the small lane, the independent trees and the timing record: their cases and planted faults live in
# selftest_publish_small_lane.py (the item's acceptance test); the page's tests file runs them under the promise names.
def t_small_publish_passes_held_slots():
    import selftest_publish_small_lane as SL
    SL.t_small_publish_passes_held_slots()
    SL.t_many_tests_take_the_wide_slot()
    SL.t_one_tree_machine_keeps_the_wide_slot()


def t_independent_trees_never_shared():
    import selftest_publish_small_lane as SL
    SL.t_independent_trees_never_shared()
    SL.t_extra_independent_trees_are_removed()


def t_door_keeps_a_timing_record():
    import selftest_publish_small_lane as SL
    SL.t_door_keeps_a_timing_record()
    SL.t_a_refused_publish_is_recorded()
    SL.t_record_failure_never_stops_a_publish()
    SL.t_no_record_from_a_fixture_by_default()


def t_refresh_keeps_records_fresh():
    import selftest_publish_small_lane as SL
    SL.t_refresh_makes_stale_records_fresh()
    SL.t_refresh_runs_only_under_the_load_line()
    SL.t_refresh_takes_no_tree_check_slot()


def t_refresh_red_raises_the_door_alarm():
    import selftest_publish_small_lane as SL
    SL.t_refresh_red_raises_the_alarm_with_its_range()


def t_refresh_retries_a_lost_fetch_race():
    import selftest_publish_small_lane as SL
    SL.t_refresh_retries_a_lost_fetch_race()


def t_footer_lands_pipeline_code_once():
    import selftest_publish_small_lane as SL
    SL.t_footer_lands_pipeline_code_once()


def mutants():
    relation, tree_selection = DR.relation, P.tree_selection

    def select_without_restore(*args, **kwargs):
        return [c for c in tree_selection(*args, **kwargs) if not c["test"].endswith("selftest_proof_restore_check.py")]

    def treat_directory_as_tree(store, test, changed, blobs, listed=None):
        if test == "probe.py" and "src/existing.txt" in changed:
            return "touched", "a directory open counted as a read of its contents"
        return relation(store, test, changed, blobs, listed)

    for test, plant in (
        (t_tree_checks_follow_their_inputs, patch.object(P, "tree_selection", side_effect=lambda t, p, cfg: cfg["checks"])),
        (t_historical_catches_keep_their_check, patch.object(P, "tree_selection", side_effect=select_without_restore)),
        (t_unrelated_existing_red_warns_once, patch.object(P, "split_pre_existing",
             side_effect=lambda t, b, red, *args, **kwargs: ([(c, o, "uncompared") for c, o, _ in red], []))),
        (t_directory_open_does_not_read_descendants, patch.object(DR, "relation", side_effect=treat_directory_as_tree)),
        (t_no_pipeline_checks_need_no_wide_slot, patch.multiple(
            P, pipeline_scope=lambda *a: True, selected_pipeline=lambda *a: [{"test": "ledger_check.py"}])),
        (t_wide_publish_waits_for_a_tree_check_slot, patch.object(P, "text_only", return_value=True)),
        (t_a_fixture_red_stays_off_the_alarm_ledger, patch.object(P, "holds_the_door", return_value=True)),
    ):
        with plant:
            try:
                test()
            except AssertionError:
                print("RED planted fault", test.__name__)
            else:
                raise AssertionError("plant survived: " + test.__name__)


def main():
    for test in (
        t_tree_checks_follow_their_inputs, t_historical_catches_keep_their_check,
        t_unrelated_existing_red_warns_once, t_directory_open_does_not_read_descendants,
        t_no_pipeline_checks_need_no_wide_slot, t_wide_publish_waits_for_a_tree_check_slot,
        t_a_fixture_red_stays_off_the_alarm_ledger, t_small_publish_passes_held_slots,
        t_independent_trees_never_shared, t_door_keeps_a_timing_record, t_refresh_keeps_records_fresh,
        t_refresh_red_raises_the_door_alarm, t_refresh_retries_a_lost_fetch_race, t_footer_lands_pipeline_code_once,
    ):
        test()
        print("PASS", test.__name__, flush=True)


if __name__ == "__main__":
    main()
    if "--mutants" in sys.argv:
        mutants()
