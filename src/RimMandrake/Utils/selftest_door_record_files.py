#!/usr/bin/env python3
"""A commit that changes only record files (ledger shards, conversation records, the control store's snapshot and acts,
code review records) selects only the pipeline checks that declare a reason to read them.

Page: design/specs/2026-12-01-publish-door-delta/boundary.md (§Record files). Item
RIMMANDRAKE_MEASURE_TIP_CHECK_LOAD_TWO_CORES_NEARLY_NONSTOP. Measured 2026-12-07: the 17 record-only commits
db420133d8..94e761d455 selected 118 checks, 80 of them because the check's run opened ledger/events/RUNNER.jsonl (a
`rimflow` child that reads the checkout's whole ledger while the check asserts on fixtures of its own).
"""
import itertools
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
RECORDS = (RUNNER, BENCH, CONV, SNAP, ACTS, REVIEW, FLAGS, CLAIMS)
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
                            "R " + CLAIMS, "R " + CODE])
    keep(tmp, "lister.py", ['C {"cwd": null, "argv": ["git", "ls-files"]}', "R " + CODE])
    keep(tmp, "doc.py", ["R " + DOC])
    keep(tmp, "declared.py", ["R " + RUNNER, "R " + ACTS])
    keep(tmp, "gitreader.py", ['C {"cwd": null, "argv": ["git", "grep", "x", "HEAD", "--", "infrastructure/state/ledger/events"]}'])
    return [{"test": "reader.py"}, {"test": "lister.py"}, {"test": "doc.py"},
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
        assert set(selected(tmp, tests, list(RECORDS))) == {"declared.py"}


def t_a_check_that_declares_a_record_keeps_it():
    with tempfile.TemporaryDirectory() as tmp:
        tests = fixture(tmp)
        got = selected(tmp, tests, [BENCH])
        assert set(got) == {"declared.py"} and "inputs glob" in got["declared.py"], got
        got = selected(tmp, tests, [ACTS])
        assert set(got) == {"declared.py"}, got
        assert set(selected(tmp, tests, [CONV])) == set()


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
                    assert set(both) - set(plain) <= {"declared.py"}, (sub, extra, both, plain)
                    assert set(plain) <= set(both), (sub, extra, both, plain)


def main():
    for test in (t_a_record_only_commit_selects_no_incidental_reader, t_a_check_that_declares_a_record_keeps_it,
                 t_a_record_beside_code_selects_by_the_code, t_a_new_record_file_selects_no_lister,
                 t_a_change_with_no_record_selects_as_before, t_a_record_never_changes_what_a_non_record_selects):
        test()
        print("PASS", test.__name__, flush=True)
    print("ALL PASS")


if __name__ == "__main__":
    main()
