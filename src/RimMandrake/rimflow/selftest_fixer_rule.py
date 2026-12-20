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


def t_the_program_briefs_cite_the_constant():
    expected = (
        "your verdict must stay independent of the work",
        "you lack the tools or the access",
        "the fix is not known after a real attempt: name what you tried",
        "it needs one of the owner's acts, or it changes a north-star bar (a looser bar is the Conductor's act)",
        "another live run holds the files",
    )
    chk(F.EVIDENCE == expected, "all five test-2 reasons are present")
    import detached_helper as DH
    import maturation as M
    import maturation_autonomy as MA
    with patch.object(DH, "item_history", return_value=""), patch.object(DH, "card_footer", return_value=""):
        foot = DH.brief_message("Fix the fault.", "RIMMANDRAKE_X_Y_Z", "BENCH", DH.REPO)
    chk(F.text() in flat(foot), "detached footer carries the fixer statement")
    chk(F.text() in flat(M.SELF_FIX_RULE), "maturation.SELF_FIX_RULE carries fixer_rule.text()")
    briefs = {k: MA.fixer_brief("RIMMANDRAKE_X_Y_Z", "Mod", 5, fix_for=k) for k in ("walk", "blocked", "version", None)}
    for k, b in briefs.items():
        chk(F.text() in flat(b), "fixer brief %s carries the statement and the list" % k)
        chk(not stale(b), "fixer brief %s keeps no stale reason (%s)" % (k, stale(b)))
    chk(not stale(foot), "detached footer keeps no stale reason (%s)" % stale(foot))


def t_the_check_sees_a_planted_drift():
    good = F.STATEMENT + " " + F.evidence_line()
    chk(not lacks(good), "a clean copy passes")
    chk(lacks(good.replace(F.EVIDENCE[2], "the fix is unknown")) != [], "a copy that drops a list item is red")
    chk(stale(good + " - your assigned work would not finish.") != [], "a copy with the old reason is red")


def main():
    t_the_program_briefs_cite_the_constant()
    t_the_check_sees_a_planted_drift()
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
