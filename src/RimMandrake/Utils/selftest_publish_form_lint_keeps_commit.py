#!/usr/bin/env python3
"""selftest_publish_form_lint_keeps_commit.py -- a fault of form at the door keeps the commit; a mechanical one is
repaired by the door, and the landing goes on.

Item RIMMANDRAKE_KEEP_COMMIT_ON_FORM_LINT_REPAIR_MECHANICAL_ONES. Evidence: form lints, untested promises and stale
generated files were 164 of at least 337 refusals in 7 days, and 169 refusals took the run's commit off HEAD
(design/specs/2026-11-29-one-control-store/census.md table 4). CLAUDE.md §A fault of form is repaired where it is found.
Runs against a throwaway bare repo and two clones (selftest_publish.world).
"""
import os
import shutil
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish as P  # noqa: E402
import selftest_publish as SP  # noqa: E402  (its import points the push lock at a temp root)

FAILS_IF = "import os, sys\nsys.exit(1 if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), %r)) else 0)\n"


def door(a, test, fails_if, fix):
    """Commit a tree-check list with one check named `test`, red while `fails_if` exists."""
    os.makedirs(os.path.join(a, os.path.dirname(P.TREE_CHECKS)), exist_ok=True)
    with open(os.path.join(a, P.TREE_CHECKS), "w") as f:
        f.write('{"budget_s": 30, "timeout_s": 20, "checks": [{"test": "%s", "fix": "%s"}]}' % (test, fix))
    SP.write(a, test, FAILS_IF % fails_if)
    SP.quiet(P.publish, a, [P.TREE_CHECKS, test], "the door's list and its check")


def t_a_form_red_keeps_the_commit(a, b):
    door(a, "could_not_look_lint.py", "bad.txt", "remove bad.txt")
    before = SP.sh(a, "rev-parse", "HEAD")
    SP.write(a, "good.txt", "good\n")
    SP.write(a, "bad.txt", "bad\n")
    why = SP.refused(P.publish, a, ["good.txt", "bad.txt"], "mine")
    assert why and "could_not_look_lint.py" in why and "fault of form" in why and "stays on HEAD" in why, why
    assert "remove bad.txt" in why, why
    head = SP.sh(a, "rev-parse", "HEAD")
    assert head != before and SP.sh(a, "rev-parse", "HEAD~1") == before, "the form-red commit was taken off HEAD"
    assert "bad.txt" in SP.sh(a, "show", "--name-only", "--format=", "HEAD").split()
    os.remove(os.path.join(a, "bad.txt"))                   # the repair, then the same paths again
    sha, log = SP.quiet(P.publish, a, ["good.txt", "bad.txt"], "remove bad.txt")
    assert "PUBLISHED %s" % sha in log, log
    names = SP.sh(a, "ls-tree", "-r", "--name-only", "origin/main").split()
    assert "good.txt" in names and "bad.txt" not in names, names


def t_a_behaviour_red_still_undoes_the_commit(a, b):
    door(a, "selftest_some_behaviour.py", "bad.txt", "fix the behaviour")
    before = SP.sh(a, "rev-parse", "HEAD")
    SP.write(a, "bad.txt", "bad\n")
    why = SP.refused(P.publish, a, ["bad.txt"], "mine")
    assert why and "selftest_some_behaviour.py" in why and "fault of form" not in why, why
    assert SP.sh(a, "rev-parse", "HEAD") == before, "a behaviour red kept the commit"


def t_a_mechanical_form_red_is_repaired_and_lands(a, b):
    """A stale generated file: the door's repair rebuilds it, commits it as a form repair, checks again and lands."""
    door(a, "selftest_gen_current.py", "stale.flag", "regenerate gen.txt")
    SP.write(a, "src.txt", "two\n")
    SP.write(a, "stale.flag", "")                 # the source moved; gen.txt has not followed it

    def regenerate(top, output):
        SP.write(top, "gen.txt", open(os.path.join(top, "src.txt")).read().upper())
        os.remove(os.path.join(top, "stale.flag"))
        return ["gen.txt", "stale.flag"]

    with patch.dict(P.MECHANICAL, {"selftest_gen_current.py": regenerate}):
        sha, log = SP.quiet(P.publish, a, ["src.txt", "stale.flag"], "a new source")
    assert "PUBLISHED %s" % sha in log and "FORM REPAIRED" in log, log
    assert SP.show(a, "gen.txt") == "TWO\n" and SP.show(a, "src.txt") == "two\n"
    assert "form repair" in SP.sh(a, "log", "-1", "--format=%s", "origin/main")


def t_a_repair_that_does_not_clear_the_red_keeps_the_commit(a, b):
    door(a, "selftest_gen_current.py", "stale.flag", "regenerate gen.txt")
    before = SP.sh(a, "rev-parse", "HEAD")
    SP.write(a, "stale.flag", "")
    with patch.dict(P.MECHANICAL, {"selftest_gen_current.py": lambda top, output: []}):
        why = SP.refused(P.publish, a, ["stale.flag"], "mine")
    assert why and "fault of form" in why and SP.sh(a, "rev-parse", "HEAD~1") == before, why


def t_the_ledger_view_repair_reads_only_stale_or_missing_views(a, b):
    out = ("FAIL  VIEW_STALE src/x/ledger/views/state.md:0 built from shards a (reducer 1), the ledger is now b "
           "(reducer 2): modledger.py views --mod Graffiti\n"
           "FAIL  VIEW_MISSING src/y/ledger/views/history.md:0 regenerate: modledger.py views --mod FlowWorks\n"
           "FAIL  VIEW_EDITED src/z/ledger/views/state.md:0 the view was edited by hand; a view is printed from the "
           "ledger, never written. Append the fact as an event, then: modledger.py views --mod Pyrelands\n")
    assert P.stale_view_mods(out) == ["FlowWorks", "Graffiti"], P.stale_view_mods(out)
    assert P.stale_view_mods("FAIL  STALE_TOKEN x:1 why\n") == []


def t_every_form_check_is_on_a_door_list(a, b):
    """A name in FORM_CHECKS that no door list runs would never keep a commit: a typo hides a class."""
    import json
    top = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    listed = set()
    for rel in (P.TREE_CHECKS, "src/RimMandrake/Utils/pipeline_tests.json"):
        d = json.load(open(os.path.join(top, rel), encoding="utf-8"))
        listed |= {os.path.basename(c["test"] if isinstance(c, dict) else c) for c in d.get("checks", d.get("tests", []))}
    missing = sorted(set(P.FORM_CHECKS) - listed - {P.POLISH_DOOR})
    assert not missing, missing


def main():
    tests = (t_a_form_red_keeps_the_commit, t_a_behaviour_red_still_undoes_the_commit,
             t_a_mechanical_form_red_is_repaired_and_lands, t_a_repair_that_does_not_clear_the_red_keeps_the_commit,
             t_the_ledger_view_repair_reads_only_stale_or_missing_views, t_every_form_check_is_on_a_door_list)
    ok = 0
    for t in tests:
        d, a, b = SP.world()
        try:
            t(a, b)
            ok += 1
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, e))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print("%d/%d passed" % (ok, len(tests)))
    return 0 if ok == len(tests) else 1


if __name__ == "__main__":
    sys.exit(main())
