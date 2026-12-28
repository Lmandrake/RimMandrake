#!/usr/bin/env python3
"""selftest_to_his_eye: the form of a TO HIS EYE grant."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import to_his_eye as TE  # noqa: E402

GRANT = dict(category="taste", question="Do the wall lamps look right?", measured="all four facings point out",
             leaning="yes, the bases sit on the wall", reason="Only the visual balance remains to decide", runs=2, hours=0.5,
             look_seconds=30, pictures=["evidence/lamps.png"], check="c1", mod_sha="65926ef481",
             built_by=["scene-maker", "check-maker"], granted_by="judge-session", role="judge",
             program_readings=[dict(id="facing", verdict="PASS", evidence="evidence/facing.json")], open_errors=[],
             cause_known=True)
FAULTS = (("granted_by", "scene-maker", "granting run built"), ("role", "builder", "only a judge"),
          ("program_readings", [], "none recorded"),
          ("program_readings", [dict(id="facing", verdict="FAIL", evidence="x")], "expected PASS"),
          ("open_errors", ["a red line"], "explicit empty list"), ("cause_known", False, "cause is unknown"),
          ("category", "debugging", "never debugging"), ("question", "Is it right? Or not?", "one yes-or-no question"),
          ("look_seconds", 90, "less than 60"), ("pictures", [], "pictures must retain"))


def row(**kw):
    return dict({"test": "c1", "verdict": TE.WORD, "to_his_eye": copy.deepcopy(GRANT)}, **{k: GRANT[k] for k in TE.SOURCE_FIELDS}, **kw)


def main():
    bad = []

    def check(ok, what, got=""):
        print("%s %s" % ("PASS" if ok else "FAIL", what), "" if ok else got)
        bad.extend([] if ok else [what])
    check(TE.validate(GRANT) == [], "a whole grant has no fault", TE.validate(GRANT))
    check(bool(TE.validate(None)), "a missing grant is a fault")
    for key, value, words in FAULTS:
        got = TE.validate(dict(GRANT, **{key: value}))
        check(len(got) == 1 and words in got[0], "%s=%r is refused by name" % (key, value), got)
    check(TE.row_errors(row()) == [], "a row that carries its grant has no fault", TE.row_errors(row()))
    for kw, words in ((dict(test="c2"), "does not match the row"), (dict(verdict="PASS"), "needs verdict"),
                      (dict(mod_sha="other"), "mod_sha differs"), (dict(forbidden=["a fire"]), "forbidden effects")):
        r = dict(row(), **kw)
        check(any(words in e for e in TE.row_errors(r)), "a row with %s is refused" % kw, TE.row_errors(r))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
