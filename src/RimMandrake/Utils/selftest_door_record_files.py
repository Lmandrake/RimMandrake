#!/usr/bin/env python3
"""A commit that changes only record files (ledger shards, conversation records, the control store's snapshot and acts,
code review records) selects only the pipeline checks that declare a reason to read them.

Page: design/specs/2026-12-01-publish-door-delta/boundary.md (§Record files). Item
RIMMANDRAKE_MEASURE_TIP_CHECK_LOAD_TWO_CORES_NEARLY_NONSTOP. Measured 2026-12-07: the 17 record-only commits
db420133d8..94e761d455 selected 118 checks, 80 of them because the check's run opened ledger/events/RUNNER.jsonl (a
`rimflow` child that reads the checkout's whole ledger while the check asserts on fixtures of its own).
"""
import itertools
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import door_reads as DR   # noqa: E402
import publish as P       # noqa: E402

RUNNER = "infrastructure/state/ledger/events/RUNNER.jsonl"
BENCH = "infrastructure/state/ledger/events/BENCH.jsonl"
CONV = "conversations/2026-12-07-1649-4a2fe74e.md"
SNAP = "infrastructure/state/control/snapshot.json"
ACTS = "infrastructure/state/control/acts.jsonl"
REVIEW = "infrastructure/state/code_review/BENCH.jsonl"
FLAGS = "infrastructure/state/code_review/flags/BENCH.jsonl"
CLAIMS = "infrastructure/state/gemini_worker/claims.jsonl"
TABLE = "design/concepts/FlowWorks/version/test_table.json"
VERDICTS = "design/concepts/Ignition/version/judge_looks/verdicts.jsonl"
RECORDS = (RUNNER, BENCH, CONV, SNAP, ACTS, REVIEW, FLAGS, CLAIMS, TABLE, VERDICTS)
CODE = "src/RimMandrake/rimflow/model.py"
DOC = "design/specs/2026-12-07-one-decider/codex_review.md"


def keep(store, test, lines):
    rec = os.path.join(store, "%s.rec" % os.path.basename(test))
    with open(rec, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    path, why = DR.keep(store, test, rec, ({}, {}))
    assert path, why


def selected(store, tests, changed, listed=None):
    return {c["test"]: why for c, why in P.pipeline_delta(store, tests, changed, listed, {}, "")}


def fixture(tmp):
    keep(tmp, "reader.py", ["R " + RUNNER, "R " + BENCH, "R " + CONV, "R " + SNAP, "R " + ACTS, "R " + REVIEW, "R " + FLAGS,
                            "R " + CLAIMS, "R " + TABLE, "R " + VERDICTS, "R " + CODE])
    keep(tmp, "lister.py", ['C {"cwd": null, "argv": ["git", "ls-files"]}', "R " + CODE])
    keep(tmp, "doc.py", ["R " + DOC])
    keep(tmp, "declared.py", ["R " + RUNNER, "R " + ACTS])
    keep(tmp, "gitreader.py", ['C {"cwd": null, "argv": ["git", "grep", "x", "HEAD", "--", "infrastructure/state/ledger/events"]}'])
    # the maturation selftests' write guard and pinned-sha fixture reads (selftest_maturation.py git_status, fixture)
    keep(tmp, "concepts_guard.py", ['C {"cwd": ".", "argv": ["git", "status", "--porcelain", "--", "design/concepts"]}',
                                    'C {"cwd": ".", "argv": ["git", "show", "f5d809fb03a59ccca0f72da4a509cfb15b01fd64:'
                                    + TABLE + '"]}', "D design/concepts/FlowWorks/version",
                                    "D design/concepts/Ignition/version/judge_looks"])
    keep(tmp, "table_census.py", ["R " + TABLE])
    return [{"test": "reader.py"}, {"test": "lister.py"}, {"test": "doc.py"}, {"test": "concepts_guard.py"},
            {"test": "table_census.py", "inputs": ["design/concepts/*/version/test_table.json"]},
            {"test": "declared.py", "inputs": ["infrastructure/state/ledger/events/*.jsonl",
                                               "infrastructure/state/control/acts.jsonl"]},
            {"test": "gitreader.py"}]


def t_a_record_only_commit_selects_no_incidental_reader():
    with tempfile.TemporaryDirectory() as tmp:
        tests = fixture(tmp)
        for rec in RECORDS:
            got = selected(tmp, tests, [rec])
            assert "reader.py" not in got, "an incidental reader was selected by %s: %s" % (rec, got)
            assert "gitreader.py" not in got, "a Git read of the ledger folder was selected by %s: %s" % (rec, got)
            assert "concepts_guard.py" not in got, "a Git read of design/concepts was selected by %s: %s" % (rec, got)
        assert set(selected(tmp, tests, list(RECORDS))) == {"declared.py", "table_census.py"}


def t_a_check_that_declares_a_record_keeps_it():
    with tempfile.TemporaryDirectory() as tmp:
        tests = fixture(tmp)
        got = selected(tmp, tests, [BENCH])
        assert set(got) == {"declared.py"} and "inputs glob" in got["declared.py"], got
        got = selected(tmp, tests, [ACTS])
        assert set(got) == {"declared.py"}, got
        assert set(selected(tmp, tests, [CONV])) == set()
        got = selected(tmp, tests, [TABLE])
        assert set(got) == {"table_census.py"} and "inputs glob" in got["table_census.py"], got


def t_a_mod_table_or_verdict_line_selects_no_hermetic_test():
    """A commit that changes only a mod's test table or judge-look verdicts (250 such publishes selected 41,706
    check-s of pipeline tests whose verdicts the live tables do not move, 2026-12-09..16) selects only declared rows;
    a new table in a mod's version folder selects no lister either."""
    with tempfile.TemporaryDirectory() as tmp:
        tests = fixture(tmp)
        for change in ([TABLE], [VERDICTS], [TABLE, VERDICTS]):
            want = {"table_census.py"} if TABLE in change else set()
            for listed in (None, set(), set(change)):
                got = selected(tmp, tests, change, listed)
                assert set(got) == want, (change, listed, got)
        assert DR.observed_input(tmp, "concepts_guard.py", {TABLE}, {TABLE}, records=True)
        assert DR.observed_input(tmp, "concepts_guard.py", {VERDICTS}, {VERDICTS}, records=True)
        assert "concepts_guard.py" in selected(tmp, tests, ["design/concepts/FlowWorks/version/VERSION.json"])
        assert "concepts_guard.py" in selected(tmp, tests, ["design/concepts/FlowWorks/version/VERSION.json"], listed=set())
        assert not DR.is_record("design/concepts/FlowWorks/version/test_table.md")
        assert not DR.is_record("design/concepts/FlowWorks/version/VERSION.json")
        assert not DR.is_record("src/RimMandrake/FlowWorks/test_table.json")


def t_a_record_beside_code_selects_by_the_code():
    with tempfile.TemporaryDirectory() as tmp:
        tests = fixture(tmp)
        keep(tmp, "code_gitreader.py", ['C {"cwd": null, "argv": ["git", "grep", "x", "HEAD", "--", "src/RimMandrake/rimflow"]}'])
        tests.append({"test": "code_gitreader.py"})
        got = selected(tmp, tests, [CODE], listed=set())
        assert "code_gitreader.py" in got, got
        got = selected(tmp, tests, [RUNNER, CODE])
        assert set(got) == {"reader.py", "lister.py", "declared.py", "code_gitreader.py"}, got
        assert CODE in got["reader.py"], got
        got = selected(tmp, tests, [CONV, DOC], listed=set())
        assert set(got) == {"doc.py"}, got


def t_a_new_record_file_selects_no_lister():
    with tempfile.TemporaryDirectory() as tmp:
        tests = fixture(tmp)
        assert selected(tmp, tests, [CONV], listed={CONV}) == {}, "a gained conversation record selected a lister"
        got = selected(tmp, tests, ["src/RimMandrake/rimflow/new_tool.py"], listed={"src/RimMandrake/rimflow/new_tool.py"})
        assert "lister.py" in got, got       # a gained code file still selects the check that lists the tree


def t_a_change_with_no_record_selects_as_before():
    """The same state, the old reading and the new: on a change with no record path they are equal."""
    with tempfile.TemporaryDirectory() as tmp:
        tests = fixture(tmp)
        pool = [CODE, DOC, "src/RimMandrake/rimflow/new_tool.py", "README.md"]
        for n in range(len(pool) + 1):
            for sub in itertools.combinations(pool, n):
                for listed in (None, set(sub)):
                    new = selected(tmp, tests, list(sub), listed)
                    old = {}
                    for c in tests:
                        why = DR.observed_input(tmp, c["test"], set(sub), set(listed if listed is not None else sub),
                                                records=True)
                        if why:
                            old[c["test"]] = why
                    assert {k for k in new if "inputs glob" not in new[k]} == set(old), (sub, listed, new, old)


def t_a_record_never_changes_what_a_non_record_selects():
    with tempfile.TemporaryDirectory() as tmp:
        tests = fixture(tmp)
        for n in range(len(RECORDS) + 1):
            for sub in itertools.combinations(RECORDS, n):
                for extra in ([], [CODE], [DOC], [CODE, DOC]):
                    both = selected(tmp, tests, list(sub) + extra)
                    plain = selected(tmp, tests, extra)
                    assert set(both) - set(plain) <= {"declared.py", "table_census.py"}, (sub, extra, both, plain)
                    assert set(plain) <= set(both), (sub, extra, both, plain)


# The checks whose verdict reads the live mod tables or verdicts on purpose (a census of live data, not a unit test),
# with a path each reads. Found 2026-12-15 by changing every live table (cut, torn, deleted, added) and every verdicts
# file in a clone of the tree and running the 65 + 43 tests that table-only and verdicts-only publishes had selected:
# only these changed verdict. Their rows declare what they read, so a record-only change still runs them.
LIVE_READERS = {
    "src/RimMandrake/rimflow/selftest_scene_size.py": "design/concepts/Pyrelands/version/test_table.json",
    "src/RimMandrake/Utils/testq/selftest_stage6_checks.py": "design/concepts/GimmeSomeSlack/version/test_table.json",
    "src/RimMandrake/WreckedMachines/selftest_wm_range.py": "design/concepts/WreckedMachines/version/test_table.json",
    "src/RimMandrake/rimflow/selftest_certificate_media_entry.py": "design/concepts/LeaningScrub/version/test_table.json",
    "src/RimMandrake/Utils/selftest_scene_empty_range.py": "design/concepts/LeaningScrub/version/test_table.json",
}


def t_a_live_table_census_stays_selected_by_its_row():
    from shared_lists import row_name
    rows = os.path.join(HERE, "..", "..", "..", P.PIPELINE_TESTS, "tests")
    with tempfile.TemporaryDirectory() as tmp:
        for test, path in LIVE_READERS.items():
            with open(os.path.join(rows, row_name(test)), encoding="utf-8") as f:
                row = json.load(f)
            tables = [g for g in row.get("inputs", ()) if g.startswith("design/concepts/")]
            assert tables, "%s reads live mod tables but its row declares none" % test
            assert DR.is_record(path), path
            got = selected(tmp, [row], [path])
            assert set(got) == {test} and "inputs glob" in got[test], (test, path, got)


def main():
    for test in (t_a_record_only_commit_selects_no_incidental_reader, t_a_check_that_declares_a_record_keeps_it,
                 t_a_mod_table_or_verdict_line_selects_no_hermetic_test, t_a_record_beside_code_selects_by_the_code, t_a_new_record_file_selects_no_lister,
                 t_a_change_with_no_record_selects_as_before, t_a_record_never_changes_what_a_non_record_selects,
                 t_a_live_table_census_stays_selected_by_its_row):
        test()
        print("PASS", test.__name__, flush=True)
    print("ALL PASS")


if __name__ == "__main__":
    main()
