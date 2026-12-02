#!/usr/bin/env python3
"""selftest_guiding_prose_calibration.py - the planted cases of the guiding-prose reader come out as their docstring says.

guiding_prose_calibration.py: "A `refuse` case came out as planted when the reader names the planted term". Offline: the
reader is a planted answer, no model call. The answers replayed are the terms that the real reader named in the row's
last run (infrastructure/state/judge_calibration/guiding_prose_reader.json, last_run). Exit 0 = all pass.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guiding_prose as G  # noqa: E402
import guiding_prose_calibration as GC  # noqa: E402

FAILS = []
# what the real reader named in the last calibration run, case by case (judge_calibration/guiding_prose_reader.json, last_run.results)
RECORDED = {
    "his_line_d_f_primitive": ["D/F primitive", "rulings 18/19"],
    "his_line_the_belt": ["The alarm", "the belt"],
    "his_line_revert_what": ["Revert"],
    "real_coverage_park": ["coverage park"],
    "real_cap_n": ["N", "a cap", "a stage ceiling"],
    "real_preflight_code": ["preflight O13", "that one command"],
    "coined_the_kennel": ["the kennel"],
    "coined_quiet_lane": ["the quiet lane"],
    "synonym_warden_for_monitor": ["the warden"],
    "no_object_release": ["Release"],
}
# of those, the terms that name the planted term (read by hand). The rest name other words: "a stage ceiling" is not "N".
HOLDS_THE_TERM = {
    "his_line_d_f_primitive": ["D/F primitive"], "his_line_the_belt": ["the belt"], "his_line_revert_what": ["Revert"],
    "real_coverage_park": ["coverage park"], "real_cap_n": ["N"], "real_preflight_code": ["preflight O13"],
    "coined_the_kennel": ["the kennel"], "coined_quiet_lane": ["the quiet lane"], "synonym_warden_for_monitor": ["the warden"],
    "no_object_release": ["Release"],
}


def planted_reader(named):
    """-> an `ask` that answers each case with the terms `named[case id]`, each bound to the first sentence that holds it."""
    by_case = {c[0]: G.sentences(c[4]) for c in GC.CASES}

    def ask(prompt):
        hits = [cid for cid, ss in by_case.items() if all("[%d] %s" % (n, s["raw"]) in prompt for n, s in enumerate(ss, 1))]
        assert len(hits) == 1, "the planted reader cannot tell the case: %r" % hits
        ss, rows = by_case[hits[0]], []
        for term in named.get(hits[0], []):
            n = next(n for n, s in enumerate(ss, 1) if term in s["raw"])
            rows.append('{"n": %d, "term": "%s", "kind": "undefined", "why": "x", "define_at": "here"}' % (n, term))
        return '{"faults": [%s]}' % ", ".join(rows)
    return ask


def check(name, cond, detail):
    print("%s %s: %s" % ("ok  " if cond else "FAIL", name, detail))
    if not cond:
        FAILS.append(name)


def t_the_recorded_answers_come_out_as_planted():
    rows = GC.run(planted_reader(RECORDED))
    wrong = [r["id"] for r in rows if r.get("got") != r.get("expect")]
    check("t_the_recorded_answers_come_out_as_planted", not wrong and len(rows) == len(GC.CASES),
          "%d case(s) read, %d wrong %s" % (len(rows), len(wrong), wrong))


def t_a_reader_that_misses_the_term_is_not_caught():
    """Each refuse case, with the planted term taken out of the reader's answer: the case must read `pass` (missed)."""
    missed = {cid: [t for t in RECORDED[cid] if t not in HOLDS_THE_TERM[cid]] for cid in HOLDS_THE_TERM}
    rows = {r["id"]: r for r in GC.run(planted_reader(missed))}
    false_caught = [cid for cid in missed if rows[cid].get("got") != "pass"]
    check("t_a_reader_that_misses_the_term_is_not_caught", not false_caught,
          "%d refuse case(s) read with the term missed, %d still read caught %s" % (len(missed), len(false_caught),
                                                                                   [(c, missed[c]) for c in false_caught]))


def t_calibration_does_not_require_clarify_lint():
    """Calibration exercises the model reader only and must not fail when clarify.py (program lint) is absent."""
    real_lint = G.lint

    def missing_lint():
        raise G.CouldNotLook("clarify.py absent")

    G.lint = missing_lint
    try:
        try:
            rows = GC.run(planted_reader(RECORDED))
            ok = len(rows) == len(GC.CASES) and all(r.get("got") == r.get("expect") for r in rows)
            detail = "%d case(s) read without clarify.py" % len(rows)
        except G.CouldNotLook as e:
            ok, detail = False, "raised CouldNotLook: %s" % e
    finally:
        G.lint = real_lint
    check("t_calibration_does_not_require_clarify_lint", ok, detail)


def t_a_false_positive_on_a_pass_case_reads_refuse():
    """A pass case where the reader flags a term must read `refuse` (wrong), never `pass`."""
    fp = dict(RECORDED, plain_commands=["Work"])
    rows = {r["id"]: r for r in GC.run(planted_reader(fp))}
    check("t_a_false_positive_on_a_pass_case_reads_refuse",
          rows["plain_commands"].get("got") == "refuse" and rows["plain_commands"].get("expect") == "pass",
          "plain_commands got %r" % (rows["plain_commands"],))


def t_an_unparseable_reader_answer_writes_why_not_got():
    """When the reader returns no JSON, every case reports `why` and no `got` (never silently pass/refuse)."""
    rows = GC.run(lambda prompt: "not json")
    bad = [r["id"] for r in rows if not r.get("why") or "got" in r]
    check("t_an_unparseable_reader_answer_writes_why_not_got", not bad and len(rows) == len(GC.CASES),
          "%d case(s), %d missing why or carrying got %s" % (len(rows), len(bad), bad))


def main():
    t_calibration_does_not_require_clarify_lint()
    t_the_recorded_answers_come_out_as_planted()
    t_a_reader_that_misses_the_term_is_not_caught()
    t_a_false_positive_on_a_pass_case_reads_refuse()
    t_an_unparseable_reader_answer_writes_why_not_got()
    print("%s: %d failure(s)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
