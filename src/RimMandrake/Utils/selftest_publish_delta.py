#!/usr/bin/env python3
"""Offline fixtures and refusal replay for the publish selection boundary."""
import fnmatch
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
    assert len(cases) == 6
    # one import closure per check for all six cases: the tree does not change between them, and the closure of each
    # check, built again for each case, was 21 s of a 35 s run (item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)
    memo, real = {}, P.door_inputs

    def door_inputs(top, test, missing=(), *, strict=False):
        key = (top, test, tuple(missing), strict)
        if key not in memo:
            memo[key] = real(top, test, missing, strict=strict)
        return memo[key]
    # a row read on the change by a style-door reader (style_door.LINTS: whole names the row, scope holds the paths)
    # keeps its catch at the door without being selected (design/specs/2026-12-11-tests-earn-their-place/boundary.md);
    # every historical catch stays at the door, selected or read: none is left to the nightly
    import style_door as SD
    readers = {Path(row).name: lint.scope for lint in SD.LINTS if not lint.rows for row in lint.whole}
    with patch.object(P, "door_inputs", door_inputs):
        for case in cases:
            selected = P.tree_selection(str(ROOT), case["paths"], cfg)
            read = all(any(fnmatch.fnmatchcase(p, g) for g in readers.get(case["test"], ())) for p in case["paths"])
            assert case["test"] in {Path(c["test"]).name for c in selected} or read, case


def t_retired_name_paths_select_their_guard():
    """The retired-word row is selected by its own files only (the style door reads a changed path with the same scanner,
    selftest_tests_earn_their_place.py t_name_rules_judge_the_changed_files); a path that says the word is still caught."""
    import style_door
    cfg = json.loads((ROOT / P.TREE_CHECKS).read_text())
    guard = "src/RimMandrake/rimflow/selftest_retired_word_gone.py"
    for path, expected in (
        ("infrastructure/systemd/rm-relentless.service", True),
        ("infrastructure/systemd/rm-ReLeNtLeSs.png", True),
        ("infrastructure/bundles/rm-relentless.service", False),
        ("src/fixture/archive/testdata/rm-relentless.service", False),
    ):
        picked = P.tree_selection(str(ROOT), [path], cfg, modes={path})
        assert not any(row["test"] == guard for row in picked), (path, picked)
        assert bool(style_door.retired_word(str(ROOT), [path])) == expected, path
    own = P.tree_selection(str(ROOT), [guard], cfg)
    assert any(row["test"] == guard for row in own), own


def t_test_declaration_guard_selected():
    cfg = json.loads((ROOT / P.TREE_CHECKS).read_text())
    changed = ["design/concepts/Fixture/version/test_table.json"]
    selected = P.tree_selection(str(ROOT), changed, cfg)
    guard = "src/RimMandrake/rimflow/tests_name_their_part.py"
    assert [row.get("args") for row in selected if row["test"] == guard] == [["check"]]


def t_test_declaration_selftest_selects_ticket_scope_inputs():
    test = "src/RimMandrake/rimflow/selftest_tests_name_their_part.py"
    row = ROOT / P.PIPELINE_TESTS / "tests/rimflow.selftest_tests_name_their_part.py.json"
    cfg = json.loads(row.read_text())
    with tempfile.TemporaryDirectory() as empty_store:
        for module in ("cli.py", "model.py", "item_packet.py"):
            changed = ["src/RimMandrake/rimflow/" + module]
            selected = P.pipeline_delta(empty_store, [cfg], changed, set())
            assert [check["test"] for check, _ in selected] == [test], module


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


def t_a_record_only_commit_selects_no_incidental_reader():
    """The promise of the page's §record files; its cases live in selftest_door_record_files.py (also a row of its own)."""
    import selftest_door_record_files as records

    records.t_a_record_only_commit_selects_no_incidental_reader()
    records.t_a_check_that_declares_a_record_keeps_it()
    records.t_a_record_beside_code_selects_by_the_code()
    records.t_a_new_record_file_selects_no_lister()
    records.t_a_change_with_no_record_selects_as_before()
    records.t_a_record_never_changes_what_a_non_record_selects()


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
        store = os.path.join(tmp, P.DOOR_READS)
        legacy = Path(tmp) / "legacy.rec"
        legacy.write_text("R src\n")
        DR.keep(store, "legacy.py", legacy, blobs)
        assert DR.relation(store, "legacy.py", {"src/existing.txt"}, blobs, listed=set())[0] == "not touched"
        legacy_doc = Path(DR.records(store, "legacy.py")[0])
        parsed = json.loads(legacy_doc.read_text())
        parsed.pop("git_paths")
        parsed["format"] = 3
        legacy_doc.write_text(json.dumps(parsed))
        assert DR.relation(store, "legacy.py", {"src/existing.txt"}, blobs, listed=set())[0] == "unknown"
        assert DR.observed_input(store, "legacy.py", {"src/existing.txt"}, set()) is None
        assert DR.freshness(store, "legacy.py", blobs)[0] == "blind"
        # Legacy narrowing keeps a check selected by the import closure when its read record cannot decide.
        check = {"test": "legacy.py"}
        base = P.out(root, "rev-parse", "HEAD"), None
        with patch.object(P, "RM_ROOT", tmp):
            assert P.narrow_by_reads(root, [check], ["src/existing.txt"], base, {}) == [check]
        assert DR.relation(tmp, "listing.py", {"src/new.txt"}, blobs, listed={"src/new.txt"})[0] == "touched"
        fds = os.path.join(tmp, "fds.rec")
        assert hooked(root, "fds.py", fds).returncode == 0
        assert {"src", "second"} <= DR.parse(fds)["dirs"]


def t_no_pipeline_checks_need_no_wide_slot():
    with tempfile.TemporaryDirectory() as tmp:
        work, _ = fixtures.landing_repo(tmp, "small")
        real = slots.Gate.take
        with patch.object(slots.Gate, "take", autospec=True) as take, \
             patch.object(P, "full_head_tree", wraps=P.full_head_tree) as checkout:
            # Only the tree-check gate is blocked. Per-check machine pacing remains active.
            def block_wide(gate, *args, **kwargs):
                if gate.root.endswith(P.TREECHECK_GATE):
                    raise AssertionError("small publish asked for a held wide slot")
                return real(gate, *args, **kwargs)
            take.side_effect = block_wide
            error, log = fixtures.publish_call(work, ["src/other.txt"])
            assert not error and "1 green" in log and "PUBLISHED " in log, (error, log)
            assert "independent tree lane" in log, log
            assert checkout.call_args.kwargs.get("lane") == P.TEXT_LANE, checkout.call_args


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
    SL.t_refresh_red_opens_the_publish_incident()


def t_refresh_finishes_a_pass_on_one_tip():
    import selftest_publish_small_lane as SL
    SL.t_refresh_finishes_a_pass_on_one_tip()


def t_refresh_yields_to_a_waiting_tip_check():
    import selftest_publish_small_lane as SL
    SL.t_refresh_yields_to_a_waiting_tip_check()


def t_refresh_reads_its_oldest_uncovered_landing():
    import selftest_publish_small_lane as SL
    SL.t_refresh_reads_its_oldest_uncovered_landing()


def t_a_bounded_refresh_runs_past_the_load_line():
    import selftest_publish_small_lane as SL
    real_take = slots.Gate.take
    asked = []

    def watch_check_slot(gate, *args, **kwargs):
        if os.path.basename(gate.root) == P.CHECK_GATE:
            asked.append(gate.root)
            return
        return real_take(gate, *args, **kwargs)

    # Use the unit's environment so the tests exercise the same check-slot bypass.
    with patch.dict(os.environ, {"RM_PUBLISH_CHECK_SLOT_HELD": "rm-verifier.slice"}), \
            patch.object(slots.Gate, "take", watch_check_slot):
        SL.t_a_bounded_refresh_runs_past_the_load_line()
        SL.t_a_bounded_run_keeps_its_flag_from_its_tests()
    assert not asked, f"bounded refresh asked for publish check slots: {asked}"


def t_publish_charges_its_own_delta():
    from selftest_door_reads import repo, write, commit

    with tempfile.TemporaryDirectory() as tmp, patch.object(P, "RM_ROOT", tmp):
        tree = repo(tmp)
        for path in ("data/X.txt", "data/declared.txt", "side.py", "lib.py"):
            write(tree, path, "initial\n")
        commit(tree, "old inputs")
        git = lambda *a: P.run(tree, *a, check=False)
        old = DR.tree_blobs(git, "HEAD")
        write(tree, "lib.py", "an earlier landing\n")
        commit(tree, "earlier landing")
        base = P.out(tree, "rev-parse", "HEAD")
        fresh = DR.tree_blobs(git, base)
        tests = [
            ("fresh.py", fresh, ["R data/X.txt"], []),
            ("stale.py", old, ["R data/X.txt", "R lib.py"], []),
            ("stale_unrelated.py", old, ["R lib.py"], []),
            ("blind.py", fresh, ['C {"argv":["cat","opaque"],"cwd":"."}'], []),
            ("blind_declared.py", fresh, ['C {"argv":["cat","opaque"],"cwd":"."}'], ["data/declared.txt"]),
            ("blind_seen.py", old, ["R data/X.txt", "R lib.py", 'C {"argv":["cat","opaque"],"cwd":"."}'], []),
            ("importer.py", old, ["R lib.py", "R side.py"], []),
        ]
        cfg = {"pipeline_files": ["*.py"], "tests": []}
        store = os.path.join(tmp, P.DOOR_READS)
        trace = Path(tmp, "trace")
        for test, blobs, reads, inputs in tests:
            trace.write_text("\n".join(reads) + "\n")
            DR.keep(store, test, trace, blobs)
            cfg["tests"].append({"test": test, "inputs": inputs})
        changed = ["data/X.txt", "data/declared.txt", "side.py", "blind.py"]
        for path in changed:
            write(tree, path, "this publish\n")
        commit(tree, "change X, a recorded import, a declaration and a check")
        selected = P.selected_pipeline(tree, changed, cfg, (base, None))
        expected = {"fresh.py", "stale.py", "blind.py", "blind_declared.py", "blind_seen.py", "importer.py"}
        assert {c["test"] for c in selected} == expected, selected


def t_a_platform_row_waits_for_the_tip_on_another_machine():
    """2026-12-02 and 2026-12-08: selftest_detached_reap.py (it reads /proc) refused the Work Desktop's (darwin) publish of
    3 finished jobs. A row marked `platform: linux` is left out on darwin, said by name, and still runs on Linux."""
    import contextlib
    import io

    rows = [{"test": "reap.py", "platform": "linux"}, {"test": "plain.py"}]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        kept = P.on_this_platform(rows, platform="darwin")
    assert [c["test"] for c in kept] == ["plain.py"], kept
    assert "reap.py" in out.getvalue() and "tip check" in out.getvalue(), out.getvalue()
    assert [c["test"] for c in P.on_this_platform(rows, platform="linux")] == ["reap.py", "plain.py"]
    with patch.object(P, "_selected_pipeline", return_value=rows), patch.object(P.sys, "platform", "darwin"):
        assert [c["test"] for c in P.selected_pipeline("", [], {}, (None, None))] == ["plain.py"]
    import shared_lists
    row = shared_lists.read_pipeline_tests(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
    reap = [c for c in row["tests"] if c["test"].endswith("selftest_detached_reap.py")]
    assert reap and reap[0].get("platform") == "linux", reap


def t_a_background_row_leaves_the_door():
    """A row with `background` is not selected by its reads or inputs globs; an edit of the test or of its row, and a
    refresh red on a touched path, still select it. The refresh runs it like any other row."""
    from selftest_door_reads import repo, write, commit
    import selftest_publish_small_lane as SL
    import shared_lists

    with tempfile.TemporaryDirectory() as tmp, patch.object(P, "RM_ROOT", tmp):
        tree = repo(tmp)
        for path in ("data/X.txt", "bg.py", "fg.py"):
            write(tree, path, "initial\n")
        commit(tree, "inputs")
        base = P.out(tree, "rev-parse", "HEAD")
        blobs = DR.tree_blobs(lambda *a: P.run(tree, *a, check=False), base)
        store = os.path.join(tmp, P.DOOR_READS)
        trace = Path(tmp, "trace")
        trace.write_text("R data/X.txt\n")
        why = "a slow guard of a rare harm; a red at the tip is cheap"
        cfg = {"pipeline_files": ["*.py"], "tests": [{"test": "bg.py", "inputs": ["data/*"], "background": why},
                                                     {"test": "fg.py", "inputs": []}]}
        for test in ("bg.py", "fg.py"):
            DR.keep(store, test, trace, blobs)
        write(tree, "data/X.txt", "this publish\n")
        commit(tree, "change X")
        picked = {c["test"] for c in P.selected_pipeline(tree, ["data/X.txt"], cfg, (base, None))}
        assert picked == {"fg.py"}, picked
        picked = {c["test"] for c in P.selected_pipeline(tree, ["data/X.txt", "bg.py"], cfg, (base, None))}
        assert picked == {"fg.py", "bg.py"}, picked
        with patch.object(P, "refresh_reds", return_value={"bg.py": "FAIL data/X.txt"}):
            picked = {c["test"] for c in P.selected_pipeline(tree, ["data/X.txt"], cfg, (base, None))}
            assert picked == {"fg.py", "bg.py"}, picked
            picked = {c["test"] for c in P.selected_pipeline(tree, ["fg.py"], cfg, (base, None))}
            assert "bg.py" not in picked, picked
        shared_lists.write_pipeline_tests(tree, cfg)
        row = f"{P.PIPELINE_TESTS}/tests/{shared_lists.row_name('bg.py')}"
        assert Path(tree, row).is_file()
        selected = P.pipeline_delta(store, P.pipeline_selection(tree, None, P.pipeline_cfg(tree)), [row], set(), {}, tree)
        assert [c["test"] for c, _ in selected] == ["bg.py"]
    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = SL.refresh_origin(tmp)
        failure = "FAIL planted background red"
        fixtures.script(seed, "bg.py", f"raise SystemExit({failure!r})\n")
        shared_lists.write_pipeline_tests(seed, {"pipeline_files": ["*.py"], "tests": [
            {"test": "bg.py", "background": why},
        ]})
        fixtures.g("add", "--", "bg.py", P.PIPELINE_TESTS, cwd=seed)
        fixtures.g("commit", "-qm", "plant a background red on origin", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        reading, alarms = SL.run_refresh(tmp, work)
        assert "bg.py" in reading["ran"] and reading["red"] == ["bg.py"], reading
        assert len(alarms) == 1 and alarms[0][0] == "bg.py" and failure in alarms[0][1], alarms


def t_legacy_pipeline_selection_can_be_restored():
    from selftest_door_reads import repo, write, commit

    with tempfile.TemporaryDirectory() as tmp, patch.object(P, "RM_ROOT", tmp):
        tree = repo(tmp)
        write(tree, "check.py", "import helper\n")
        write(tree, "helper.py", "x = 1\n")
        commit(tree, "base")
        base = P.out(tree, "rev-parse", "HEAD"), None
        write(tree, "helper.py", "x = 2\n")
        commit(tree, "edit an import without a read record")
        cfg = {"pipeline_files": ["*.py"], "tests": [{"test": "check.py"}]}
        with patch.dict(os.environ, {"PUBLISH_LEGACY_PIPELINE_SELECTION": ""}):
            assert P.selected_pipeline(tree, ["helper.py"], cfg, base) == []
            assert P.selected_pipeline(tree, None, cfg, base) == cfg["tests"]
        with patch.dict(os.environ, {"PUBLISH_LEGACY_PIPELINE_SELECTION": "1"}):
            assert P.selected_pipeline(tree, ["helper.py"], cfg, base) == cfg["tests"]


def t_refresh_resumes_each_tip_once():
    import selftest_publish_small_lane as SL
    import door_reads_refresh as RR

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = SL.refresh_origin(tmp)
        first, _ = SL.run_refresh(tmp, work)
        SL.push_change(seed, "t_a.py", "import subprocess\nsubprocess.run(['cat','lib_a.py'], check=True)\n"
                       "raise SystemExit('FAIL lib_a.py broken')\n", "blind red")
        tip = SL.push_change(seed, "t_b.py", "import subprocess\nsubprocess.run(['cat','lib_b.py'], check=True)\n",
                             "blind green")
        with patch.object(RR, "_load_stop", side_effect=[None, None, "planted stop"]):
            interrupted, alarms = SL.run_refresh(tmp, work, batch=1)
        assert interrupted["sha"] == tip and interrupted["ran"] == ["t_a.py"] and len(alarms) == 1, interrupted
        assert first["sha"][:12] in alarms[0][1] and tip[:12] in alarms[0][1], alarms
        resumed, alarms = SL.run_refresh(tmp, work)
        assert resumed["ran"] == ["t_b.py"] and not alarms, (resumed, alarms)
        repeated, alarms = SL.run_refresh(tmp, work)
        assert not repeated["ran"] and not alarms, (repeated, alarms)
        SL.push_change(seed, "lib_b.py", "B = 2\n", "advance with the blind green record")
        advanced, alarms = SL.run_refresh(tmp, work)
        assert advanced["ran"] == ["t_a.py", "t_b.py"] and len(alarms) == 1, (advanced, alarms)


def t_refresh_skips_blind_tests_on_non_pipeline_changes():
    import selftest_publish_small_lane as SL
    import shared_lists

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = SL.refresh_origin(tmp)
        os.makedirs(os.path.join(seed, "notes"), exist_ok=True)
        fixtures.script(seed, "notes/ledger.jsonl", '{"ev":"base"}\n')
        fixtures.script(seed, "t_a.py", "open('notes/ledger.jsonl').read()\n")
        fixtures.script(seed, "t_b.py", "import subprocess\nsubprocess.run(['cat','lib_b.py'], check=True)\n")
        fixtures.script(seed, "t_none.py", "print('none green')\n")
        fixtures.script(seed, "t_red.py",
                        "import subprocess\n"
                        "out = subprocess.check_output(['cat','lib_a.py'])\n"
                        "if b'FAIL' in out: raise SystemExit('FAIL lib_a red')\n")
        shared_lists.write_pipeline_tests(seed, {"timeout_s": 120, "pipeline_files": ["*.py"], "tests": [
            {"test": t, "seconds": 1} for t in ("t_a.py", "t_b.py", "t_none.py", "t_red.py")]})
        fixtures.g("add", "--", "notes/ledger.jsonl", "t_a.py", "t_b.py", "t_none.py", "t_red.py", P.PIPELINE_TESTS,
                   cwd=seed)
        fixtures.g("commit", "-q", "-m", "four tests: stale, blind, none, blind-red", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        first, alarms = SL.run_refresh(tmp, work)
        assert sorted(first["ran"]) == ["t_a.py", "t_b.py", "t_none.py", "t_red.py"] and not alarms, (first, alarms)
        # Turn t_red.py red via opaque read while keeping its prior blind record (not stale, not none).
        SL.push_change(seed, "lib_a.py", "A = 'FAIL'\n", "break blind t_red")
        broke, alarms = SL.run_refresh(tmp, work)
        assert sorted(broke["ran"]) == ["t_b.py", "t_red.py"] and broke["red"] == ["t_red.py"] and len(alarms) == 1, (
            broke, alarms)
        # Make t_a.py stale (older .py blob in its record) and t_none.py have no record (before == "none").
        store = os.path.join(tmp, P.DOOR_READS)
        a_recs = DR.records(store, "t_a.py")
        assert a_recs, "t_a.py had no record to stale"
        a_doc = json.loads(Path(a_recs[0]).read_text())
        a_doc["files"]["t_a.py"] = "0" * 40
        Path(a_recs[0]).write_text(json.dumps(a_doc))
        none_recs = DR.records(store, "t_none.py")
        assert none_recs, "t_none.py had no record to drop"
        for rec in none_recs:
            os.unlink(rec)
        fixtures.script(seed, "notes/ledger.jsonl", '{"ev":"note"}\n')
        fixtures.g("add", "--", "notes/ledger.jsonl", cwd=seed)
        fixtures.g("commit", "-q", "-m", "ledger-only change", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        # Non-pipeline change: blind green t_b.py is skipped; stale (t_a), none (t_none), and red (t_red) still run.
        non_pipe, alarms = SL.run_refresh(tmp, work)
        assert non_pipe["stale_before"] == 2 and non_pipe["none_before"] == 1 and non_pipe["blind"] == 2, non_pipe
        assert sorted(non_pipe["ran"]) == ["t_a.py", "t_none.py", "t_red.py"] and non_pipe["red"] == ["t_red.py"], (
            non_pipe, alarms)
        assert non_pipe["last_pass"]["sha"] == fixtures.head_of(seed) and len(alarms) == 1, (non_pipe, alarms)
        # Pipeline change (*.py): blind green t_b.py IS re-run (alongside outstanding red t_red.py).
        SL.push_change(seed, "lib_b.py", "B = 2\n", "pipeline file change")
        pipe, alarms = SL.run_refresh(tmp, work)
        assert sorted(pipe["ran"]) == ["t_b.py", "t_red.py"] and len(alarms) == 1, (pipe, alarms)


def t_refresh_runs_blind_tests_no_oftener_than_its_setting():
    """Guardian, 2026-12-22 14:24 PST: a pass ran 121 tests in 46 processor-minutes, 112 of them blind, and made 5 records.
    With blind_every_s a blind green test waits; the change it waited out is not forgotten, and stale, missing and red tests run."""
    import selftest_publish_small_lane as SL
    import shared_lists

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = SL.refresh_origin(tmp)
        os.makedirs(os.path.join(seed, "notes"), exist_ok=True)
        fixtures.script(seed, "notes/ledger.jsonl", '{"ev":"base"}\n')
        fixtures.script(seed, "t_a.py", "open('notes/ledger.jsonl').read()\n")
        fixtures.script(seed, "t_b.py", "import subprocess\nsubprocess.run(['cat','lib_b.py'], check=True)\n")
        fixtures.script(seed, "t_none.py", "print('none green')\n")
        fixtures.script(seed, "t_red.py",
                        "import subprocess\n"
                        "out = subprocess.check_output(['cat','lib_a.py'])\n"
                        "if b'FAIL' in out: raise SystemExit('FAIL lib_a red')\n")
        shared_lists.write_pipeline_tests(seed, {"timeout_s": 120, "pipeline_files": ["*.py"], "tests": [
            {"test": t, "seconds": 1} for t in ("t_a.py", "t_b.py", "t_none.py", "t_red.py")]})
        fixtures.g("add", "--", "notes/ledger.jsonl", "t_a.py", "t_b.py", "t_none.py", "t_red.py", P.PIPELINE_TESTS,
                   cwd=seed)
        fixtures.g("commit", "-q", "-m", "four tests: stale, blind, none, blind-red", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        first, alarms = SL.run_refresh(tmp, work)
        assert sorted(first["ran"]) == ["t_a.py", "t_b.py", "t_none.py", "t_red.py"] and not alarms, (first, alarms)
        SL.push_change(seed, "lib_a.py", "A = 'FAIL'\n", "break blind t_red")
        broke, alarms = SL.run_refresh(tmp, work, blind_every_s=0)
        assert sorted(broke["ran"]) == ["t_b.py", "t_red.py"] and broke["red"] == ["t_red.py"] and len(alarms) == 1, (
            broke, alarms)
        store = os.path.join(tmp, P.DOOR_READS)
        a_recs = DR.records(store, "t_a.py")
        assert a_recs, "t_a.py had no record to stale"
        a_doc = json.loads(Path(a_recs[0]).read_text())
        a_doc["files"]["t_a.py"] = "0" * 40
        Path(a_recs[0]).write_text(json.dumps(a_doc))
        none_recs = DR.records(store, "t_none.py")
        assert none_recs, "t_none.py had no record to drop"
        for rec in none_recs:
            os.unlink(rec)
        SL.push_change(seed, "lib_b.py", "B = 2\n", "pipeline file change")
        waits, alarms = SL.run_refresh(tmp, work, blind_every_s=3600)
        assert waits["blind_waits"] is True and waits["last_pass"]["sha"] == fixtures.head_of(seed), waits
        assert sorted(waits["ran"]) == ["t_a.py", "t_none.py", "t_red.py"] and waits["red"] == ["t_red.py"], (
            "stale, missing and red tests never wait while blind green tests wait", waits, alarms)
        import door_reads_refresh as RR
        interval = 3600
        state = Path(tmp, P.DOOR_REFRESH_STATE)
        blind_at = json.loads(state.read_text())["blind_at"]
        with patch.object(RR.time, "time", return_value=blind_at + interval - 1):
            early, _ = SL.run_refresh(tmp, work, blind_every_s=interval)
        assert early["blind_waits"] and "t_b.py" not in early["ran"], early
        fixtures.script(seed, "notes/ledger.jsonl", '{"ev":"note"}\n')
        fixtures.g("add", "--", "notes/ledger.jsonl", cwd=seed)
        fixtures.g("commit", "-q", "-m", "ledger-only change", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        with patch.object(RR.time, "time", return_value=blind_at + interval):
            due, _ = SL.run_refresh(tmp, work, blind_every_s=interval)
        assert sorted(due["ran"]) == ["t_b.py", "t_red.py"] and due["blind_waits"] is False, (
            "the pipeline change that the blind test waited out is still owed after a ledger-only landing", due)


def t_publish_refuses_a_known_red_on_its_cause():
    import selftest_publish_small_lane as SL

    with tempfile.TemporaryDirectory() as tmp:
        _bare, seed, work = SL.refresh_origin(tmp)
        SL.push_change(seed, "t_a.py", "import subprocess\n"
                       "value = subprocess.check_output(['cat','lib_a.py'])\n"
                       "if b'A = 1' not in value: raise SystemExit('FAIL lib_a.py has a bad value')\n", "blind read")
        SL.run_refresh(tmp, work)
        SL.push_change(seed, "lib_a.py", "A = 2\n", "land a blind failure")
        reading, alarms = SL.run_refresh(tmp, work)
        assert reading["red"] == ["t_a.py"] and len(alarms) == 1, (reading, alarms)
        with SL.refresh_env(tmp), patch.object(P, "RM_ROOT", tmp):
            fixtures.script(seed, "lib_b.py", "B = 3\n")
            error, log = fixtures.publish_call(seed, ["lib_b.py"])
            assert error is None and "PUBLISHED " in log, (error, log)
            fixtures.script(seed, "lib_a.py", "A = 3\n")
            error, log = fixtures.publish_call(seed, ["lib_a.py"])
            assert error and "lib_a.py has a bad value" in error, (error, log)
            fixtures.script(seed, "lib_a.py", "A = 1\n")
            error, log = fixtures.publish_call(seed, ["lib_a.py"])
            assert error is None and "PUBLISHED " in log, (error, log)
            state = Path(tmp, P.DOOR_REFRESH_STATE)
            state.write_text("{")
            fixtures.script(seed, "lib_b.py", "B = 4\n")
            error, log = fixtures.publish_call(seed, ["lib_b.py"])
            assert error and str(state) in error and "rerun" in error, (error, log)


def t_refresh_retries_a_lost_fetch_race():
    import selftest_publish_small_lane as SL
    SL.t_refresh_retries_a_lost_fetch_race()


def t_refresh_red_is_not_a_failed_unit():
    import selftest_publish_small_lane as SL
    SL.t_refresh_red_is_not_a_failed_unit()


def t_refresh_runs_under_the_door_bypass():
    import selftest_publish_small_lane as SL
    SL.t_refresh_runs_under_the_door_bypass()


def t_footer_lands_pipeline_code_once():
    import selftest_publish_small_lane as SL
    SL.t_footer_lands_pipeline_code_once()


def t_a_form_red_the_commit_caused_is_handed_back():
    form_red_handback({"form": True})
    form_red_handback({"form_diagnostic": r"^NEW src/"}, clean_origin_only=True)
    form_red_handback({"form": True}, mechanical=True)


def form_red_handback(form_fields, *, clean_origin_only=False, mechanical=False):
    form_lint = (
        "from pathlib import Path\n"
        "import sys\n"
        "top = Path(__file__).resolve().parent\n"
        "hits = []\n"
        "for p in sorted((top / 'src').glob('*.py')):\n"
        "    for i, ln in enumerate(p.read_text().splitlines(), 1):\n"
        "        if 'BAD_FORM' in ln:\n"
        "            hits.append(f'NEW src/{p.name}:{i} planted form fault')\n"
        "for h in hits:\n"
        "    print(h)\n"
        "if hits:\n"
        "    print(f'RESULT: RED; {len(hits)} beyond the allowlist')\n"
        "    sys.exit(1)\n"
        "print('RESULT: GREEN')\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        bare = str(Path(tmp) / "form.git")
        seed = str(Path(tmp) / "form_seed")
        work = str(Path(tmp) / "form_work")
        fixtures.g("init", "-q", "--bare", bare, cwd=tmp)
        fixtures.g("clone", "-q", bare, seed, cwd=tmp)
        (Path(seed) / P.TREE_CHECKS).parent.mkdir(parents=True)
        (Path(seed) / P.TREE_CHECKS).write_text(json.dumps({
            "timeout_s": 30,
            "skip_when_only": [],
            "checks": [{"test": "form_lint.py", "fix": "fix the form fault", "inputs": ["src/*.py"], **form_fields}],
        }))
        fixtures.script(seed, "form_lint.py", form_lint)
        fixtures.script(seed, "src/clean.py", "OK = 1\n")
        fixtures.g("add", "-A", cwd=seed)
        fixtures.g("commit", "-q", "-m", "base", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        fixtures.g("clone", "-q", bare, work, cwd=tmp)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
            fixtures.g("config", k, v, cwd=work)

        # 1. Clean origin: a commit that makes the form lint newly red is handed back with its commit kept on HEAD.
        up = fixtures.head_of(bare, "main")
        before = fixtures.head_of(work)
        fixtures.script(work, "src/bad.py", "BAD_FORM = 1\n")
        if mechanical:
            def regenerate(tree, _output):
                fixtures.script(tree, "src/bad.py", "GOOD = 1\n")
                return ["src/bad.py"]

            with patch.dict(P.MECHANICAL, {"form_lint.py": regenerate}):
                error, log = fixtures.publish_call(work, ["src/bad.py"])
            assert error is None and "PUBLISHED " in log and "FORM REPAIRED:" in log, (error, log)
            assert fixtures.head_of(bare, "main") != up, log
            assert P.out(bare, "show", "main:src/bad.py") == "GOOD = 1", log
            return

        error, log = fixtures.publish_call(work, ["src/bad.py"])
        assert error and "form_lint.py" in error and "NEW src/bad.py:1 planted form fault" in error, (error, log)
        assert "fix the form fault" in error and "a fault of form" in error, (error, log)
        assert fixtures.head_of(work) != before, "a form-fault refusal must keep the commit on HEAD"
        assert fixtures.head_of(bare, "main") == up, "a commit with a new form red must not land"

        if clean_origin_only:
            return

        # Repairing in the same run and publishing the repaired path lands cleanly.
        fixtures.script(work, "src/bad.py", "GOOD = 1\n")
        error, log = fixtures.publish_call(work, ["src/bad.py"])
        assert error is None and "PUBLISHED " in log, (error, log)
        assert fixtures.head_of(bare, "main") != up, log

        # 2. Pre-existing form red on origin: an unrelated commit lands with its FORM line as today.
        fixtures.g("pull", "-q", "--rebase", cwd=seed)
        fixtures.script(seed, "src/old.py", "BAD_FORM = 1\n")
        fixtures.g("add", "src/old.py", cwd=seed)
        fixtures.g("commit", "-q", "-m", "pre-existing form red on main", cwd=seed)
        fixtures.g("push", "-q", "origin", "HEAD:main", cwd=seed)
        up_red = fixtures.head_of(bare, "main")
        fixtures.g("pull", "-q", "--rebase", cwd=work)
        fixtures.script(work, "src/other.py", "OTHER = 1\n")
        error, log = fixtures.publish_call(work, ["src/other.py"])
        assert error is None and "PUBLISHED " in log, (error, log)
        notes = [ln for ln in log.splitlines() if ln.startswith("FORM:")]
        assert len(notes) == 1 and "form_lint.py" in notes[0] and "fix the form fault" in notes[0], log
        assert fixtures.head_of(bare, "main") != up_red, log

        # 3. Already red on origin, and this commit adds a new form red on its own changed path: handed back.
        up_before = fixtures.head_of(bare, "main")
        head_before = fixtures.head_of(work)
        fixtures.script(work, "src/second.py", "BAD_FORM = 2\n")
        error, log = fixtures.publish_call(work, ["src/second.py"])
        assert error and "NEW src/second.py:1 planted form fault" in error and "a fault of form" in error, (error, log)
        assert "fix the form fault" in error and "new in this change:" in error, (error, log)
        assert "src/old.py" not in error.split("new in this change:", 1)[1], (error, log)
        assert fixtures.head_of(work) != head_before, "a form-fault refusal must keep the commit on HEAD"
        assert fixtures.head_of(bare, "main") == up_before, "a commit adding a new form red must not land"

        # A second finding in the same file is new even though that path already has a form red.
        fixtures.g("reset", "-q", "--hard", up_before, cwd=work)
        fixtures.script(work, "src/old.py", "BAD_FORM = 1\nBAD_FORM = 2\n")
        error, log = fixtures.publish_call(work, ["src/old.py"])
        assert error and "a fault of form" in error and "new in this change:" in error, (error, log)
        new = error.split("new in this change:", 1)[1]
        assert "NEW src/old.py:2 planted form fault" in new and "NEW src/old.py:1" not in new, error
        assert P.out(work, "show", "HEAD:src/old.py").splitlines() == ["BAD_FORM = 1", "BAD_FORM = 2"]
        assert fixtures.head_of(bare, "main") == up_before



def mutants():
    import door_reads_refresh as RR
    relation, tree_selection, records = DR.relation, P.tree_selection, DR.records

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
            P, pipeline_cfg=lambda *a: {"tests": []}, takes_wide_slot=lambda *a: True)),
        (t_wide_publish_waits_for_a_tree_check_slot, patch.object(P, "takes_wide_slot", return_value=False)),
        (t_a_fixture_red_stays_off_the_alarm_ledger, patch.object(P, "holds_the_door", return_value=True)),
        (t_publish_charges_its_own_delta, patch.object(DR, "records", side_effect=lambda store, test:
            [] if test == "stale.py" else records(store, test))),
        (t_a_background_row_leaves_the_door, patch.object(P, "BACKGROUND", "no-such-key")),
        (t_a_platform_row_waits_for_the_tip_on_another_machine, patch.object(P, "PLATFORM", "no-such-key")),
        (t_refresh_finishes_a_pass_on_one_tip, patch.object(RR, "_pass_tip", side_effect=lambda t, s, newest, l: newest)),
        (t_refresh_yields_to_a_waiting_tip_check, patch.object(RR, "tip_waiting", return_value=False)),
        (t_refresh_reads_its_oldest_uncovered_landing, patch.object(RR, "_coverage", side_effect=lambda *a: None)),
        (t_a_bounded_refresh_runs_past_the_load_line, patch.object(RR, "bounded", return_value=False)),
        (t_refresh_skips_blind_tests_on_non_pipeline_changes, patch.object(P, "pipeline_scope", return_value=True)),
        (t_a_form_red_the_commit_caused_is_handed_back, patch.object(P, "split_pre_existing",
             side_effect=lambda t, b, red, *args, **kwargs: ([], [(c, o, "pre") for c, o, _ in red]))),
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
        t_retired_name_paths_select_their_guard, t_test_declaration_guard_selected,
        t_test_declaration_selftest_selects_ticket_scope_inputs,
        t_unrelated_existing_red_warns_once, t_a_record_only_commit_selects_no_incidental_reader,
        t_directory_open_does_not_read_descendants,
        t_no_pipeline_checks_need_no_wide_slot, t_wide_publish_waits_for_a_tree_check_slot,
        t_a_fixture_red_stays_off_the_alarm_ledger, t_small_publish_passes_held_slots,
        t_independent_trees_never_shared, t_door_keeps_a_timing_record, t_refresh_keeps_records_fresh,
        t_refresh_red_raises_the_door_alarm, t_refresh_retries_a_lost_fetch_race, t_footer_lands_pipeline_code_once,
        t_publish_charges_its_own_delta, t_a_background_row_leaves_the_door, t_legacy_pipeline_selection_can_be_restored,
        t_refresh_resumes_each_tip_once, t_refresh_skips_blind_tests_on_non_pipeline_changes,
        t_refresh_runs_blind_tests_no_oftener_than_its_setting,
        t_publish_refuses_a_known_red_on_its_cause,
        t_refresh_finishes_a_pass_on_one_tip, t_refresh_yields_to_a_waiting_tip_check,
        t_refresh_reads_its_oldest_uncovered_landing, t_a_bounded_refresh_runs_past_the_load_line,
        t_refresh_red_is_not_a_failed_unit, t_refresh_runs_under_the_door_bypass,
        t_a_form_red_the_commit_caused_is_handed_back, t_a_platform_row_waits_for_the_tip_on_another_machine,
    ):
        test()
        print("PASS", test.__name__, flush=True)


if __name__ == "__main__":
    main()
    if "--mutants" in sys.argv:
        mutants()
