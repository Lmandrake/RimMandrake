#!/usr/bin/env python3
"""selftest_two_readings.py - two_readings.decide gives PASS or FAIL only on a reading that stands clearly on one side
of the two readings a check must tell apart; a reading between them is UNDECIDED and names its look.
Owner 2026-12-10: "0.51 should never fail a 0.5-oriented limit, because the impact is roughly the same."
python3 src/RimMandrake/Utils/selftest_two_readings.py   (exit 0 green, 1 red)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import two_readings as T  # noqa: E402

LOOK = "the captures to a fresh judge"


def cases():
    out = []
    # the owner's case: a number of 0.50 between a works reading and a fails reading on either side of it
    for w, f in ((0.0, 1.0), (0.19, 0.86), (0.01, 0.81)):
        out.append(("0.51 against 0.50 is never a FAIL by itself (works %.2f, fails %.2f)" % (w, f),
                    T.decide(0.51, w, f, LOOK)[0] != T.FAIL))
        out.append(("0.49 against 0.50 is never a PASS by itself (works %.2f, fails %.2f)" % (w, f),
                    T.decide(0.49, w, f, LOOK)[0] != T.PASS))
    # the reading of record: Pyrelands 0.3.0 visit 1, burn_line_c3: start 0.19, worst 0.473, wind-off control 0.86
    v, why = T.decide(0.473, 0.19, 0.86, LOOK, what="the burned share")
    out.append(("burn_line_c3's 0.473 (start 0.19, control 0.86) reads UNDECIDED", v == T.UNDECIDED))
    out.append(("an UNDECIDED why starts with UNDECIDED and names its look", why.startswith("UNDECIDED") and LOOK in why))
    # clear sides, in both directions of the quantity
    out.append(("clearly near works passes", T.decide(0.05, 0.0, 1.0, LOOK)[0] == T.PASS))
    out.append(("clearly near fails fails", T.decide(0.9, 0.0, 1.0, LOOK)[0] == T.FAIL))
    out.append(("past fails fails", T.decide(1.3, 0.0, 1.0, LOOK)[0] == T.FAIL))
    out.append(("past works passes", T.decide(-0.2, 0.0, 1.0, LOOK)[0] == T.PASS))
    out.append(("a quantity that works high: near works passes", T.decide(9.0, 10.0, 0.0, LOOK)[0] == T.PASS))
    out.append(("a quantity that works high: near fails fails", T.decide(1.0, 10.0, 0.0, LOOK)[0] == T.FAIL))
    out.append(("a quantity that works high: the middle is UNDECIDED", T.decide(5.0, 10.0, 0.0, LOOK)[0] == T.UNDECIDED))
    # the band's edges: a third of the way decides, a hair inside does not
    out.append(("exactly a third of the way still passes", T.decide(1.0, 0.0, 3.0, LOOK)[0] == T.PASS))
    out.append(("a hair past a third is UNDECIDED", T.decide(1.0001, 0.0, 3.0, LOOK)[0] == T.UNDECIDED))
    out.append(("exactly two thirds of the way fails", T.decide(2.0, 0.0, 3.0, LOOK)[0] == T.FAIL))
    out.append(("0.65 is still UNDECIDED", T.decide(0.65, 0.0, 1.0, LOOK)[0] == T.UNDECIDED))
    out.append(("a reading more than rounding past the first third is UNDECIDED",
                T.decide(0.333333334, 0.0, 1.0, LOOK)[0] == T.UNDECIDED))
    # no reading, no verdict
    out.append(("a missing reading has no verdict", T.decide(None, 0.0, 1.0, LOOK)[0] is None))
    out.append(("a missing control has no verdict", T.decide(0.5, 0.0, None, LOOK)[0] is None))
    out.append(("NaN has no verdict", T.decide(float("nan"), 0.0, 1.0, LOOK)[0] is None))
    out.append(("a bool is not a reading", T.decide(True, 0.0, 1.0, LOOK)[0] is None))
    out.append(("works equal to fails cannot be told apart", T.decide(0.5, 0.5, 0.5, LOOK)[0] is None))
    try:
        T.decide(0.5, 0.0, 1.0, "")
        named = False
    except ValueError:
        named = True
    out.append(("a check with no look named is refused", named))
    out.append(("the rule text says 0.51 against 0.50 is never a FAIL by itself", "0.51" in T.RULE_TEXT
                and "UNDECIDED" in T.RULE_TEXT))
    return out


def main():
    bad = 0
    for name, ok in cases():
        print("%s  %s" % ("ok  " if ok else "FAIL", name))
        bad += not ok
    print("selftest_two_readings: %s" % ("GREEN" if not bad else "RED (%d)" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
