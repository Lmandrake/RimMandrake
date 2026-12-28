#!/usr/bin/env python3
"""Check that program-generated fixer briefs carry the runtime rule and current evidence list.

    python3 src/RimMandrake/rimflow/selftest_fixer_rule.py

"""
import os
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixer_rule as F  # noqa: E402

FAILS = []


def chk(ok, what):
    print("%s %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def flat(s):
    return " ".join(str(s).split())


def lacks(text):
    t = flat(text)
    want = [F.STATEMENT, F.NOT_EVIDENCE] + list(F.EVIDENCE)
    return [w for w in want if flat(w) not in t]


def stale(text):
    t = flat(text).lower()
    return [s for s in F.STALE if s in t]


def t_the_check_sees_a_planted_drift():
    good = F.STATEMENT + " " + F.evidence_line()
    chk(not lacks(good), "a clean copy passes")
    chk(lacks(good.replace(F.EVIDENCE[2], "the fix is unknown")) != [], "a copy that drops a list item is red")
    chk(stale(good + " - your assigned work would not finish.") != [], "a copy with the old reason is red")


def main():
    t_the_check_sees_a_planted_drift()
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
