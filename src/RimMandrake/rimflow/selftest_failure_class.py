#!/usr/bin/env python3
"""selftest_failure_class.py -- one test per promise of design/specs/2026-11-23-one-failure-classifier/boundary.md that
is the function's own, then the mutants (a fault planted in the function must turn a test red)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import failure_class as FC  # noqa: E402
import live_kinds as LK  # noqa: E402


def t_only_the_works_own_outcome_counts(F):
    assert {w for w in F.WORDS if F.read(w).counts} == {"MOD FAILURE", "ENDED", "BAD REQUEST"}
    assert set(LK.OUTCOMES) <= set(F.WORDS), "the outcomes are live_kinds' own"
    assert len(F.WORDS) == len(set(F.WORDS)) == 16
    assert not F.read(LK.TO_HIS_EYE).counts and F.read("to_his_eye").classed, "a question for his walk is no failure"
    assert F.read("mod_failure").counts, "any letter case and _ for a space"
    no_look = F.read("could-not look")
    assert (no_look.word, no_look.classed, no_look.counts) == ("COULD NOT LOOK", True, False), no_look


def t_an_outcome_nobody_can_class_does_not_count_and_is_named(F):
    for w in ("EXPLODED", "", None, 3, [], {}):
        r = F.read(w)
        assert not r.counts and not r.classed and r.word == F.UNCLASSED and repr(w if isinstance(w, str) else w) in r.why, r
    for r in (F.of_artpipe(None), F.of_artpipe({"worker_status": "new word"})):
        assert not r.counts and not r.classed, r


def t_an_art_render_reads_its_manifest(F):
    for man, word, counts in (({"worker_status": "ok"}, LK.SUCCESS, False), ({"timed_out": True}, "TIMED OUT", False),
                              ({"worker_status": "worker_error"}, LK.APPARATUS, False),
                              ({"worker_status": "failed_canon"}, "ENDED", True),
                              ({"worker_status": "bad_job_file"}, "BAD REQUEST", True)):
        r = F.of_artpipe(man)
        assert (r.word, r.counts) == (word, counts), (man, r)


def t_the_count_names_what_it_left_out(F):
    n, left = F.count([F.read(w) for w in ("MOD FAILURE", "KILLED", "KILLED", "SUCCESS", "odd", "ENDED")])
    assert (n, left) == (2, {"KILLED": 2, "UNCLASSED": 1}), (n, left)
    assert F.named(left) == "2 KILLED, 1 UNCLASSED" and F.named({}) == "" and F.count([]) == (0, {})


MUTANTS = (("COUNTS = (LK.MOD_FAILURE, ENDED, BAD_REQUEST)", "COUNTS = (LK.MOD_FAILURE, ENDED, BAD_REQUEST, KILLED)"),
           ("COUNTS = (LK.MOD_FAILURE, ENDED, BAD_REQUEST)", "COUNTS = (LK.MOD_FAILURE, ENDED)"),
           ("return Reading(False, UNCLASSED,", "return Reading(True, UNCLASSED,"),
           ("elif r.word != LK.SUCCESS", "else"))


def run(F, tests):
    bad = []
    for t in tests:
        try:
            t(F)
        except Exception as e:  # noqa: BLE001
            bad.append("%s: %s: %s" % (t.__name__, type(e).__name__, str(e)[:200]))
    return bad


def main():
    tests = (t_only_the_works_own_outcome_counts, t_an_outcome_nobody_can_class_does_not_count_and_is_named,
             t_an_art_render_reads_its_manifest, t_the_count_names_what_it_left_out)
    bad = run(FC, tests)
    for b in bad:
        print("FAIL " + b)
    src = open(os.path.join(HERE, "failure_class.py"), encoding="utf-8").read()
    for a, b in MUTANTS:
        if src.count(a) < 1:
            bad.append("mutant not planted")
            print("FAIL the mutant's text is gone: %s" % a)
            continue
        import types
        m = types.ModuleType("fc_mutant")
        m.__file__ = os.path.join(HERE, "failure_class.py")
        exec(compile(src.replace(a, b, 1), "fc_mutant", "exec"), m.__dict__)
        if not run(m, tests):
            bad.append("survived")
            print("FAIL a planted fault is not caught: %s -> %s" % (a, b))
    print("selftest_failure_class: %d tests, %d mutants, %s" % (len(tests), len(MUTANTS), "FAIL %d" % len(bad) if bad else "OK"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
