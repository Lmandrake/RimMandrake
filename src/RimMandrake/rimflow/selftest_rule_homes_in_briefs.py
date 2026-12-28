#!/usr/bin/env python3
"""selftest: the rules moved out of CLAUDE.md (item RIMMANDRAKE_MOVE_BIOME_FEATURE_JUDGE_RULES_OUT_POINTERS_STAY) still
reach their readers. Boundary page: design/specs/2026-11-19-rule-homes-in-briefs/boundary.md; one test per promise.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import detached_helper as DH  # noqa: E402

BIOME = "design/RimMandrake/biome_rulings.md"
RULINGS = "design/RimMandrake/standing_rulings.md"
SPEND = re.compile(r"\b(spend|budget|usd|dollars?|cost|cap)\b|\$\d", re.I)
fails = []


def check(ok, what):
    if not ok:
        fails.append(what)


def read(rel, root=ROOT):
    with open(os.path.join(root, rel), encoding="utf-8") as fh:
        return fh.read()


def flat(text):
    return " ".join(text.split())


def t_the_footer_names_each_rule_home():
    foot = flat(DH.FOOTER.format(clone="/c", item="SOME_ITEM_X", seat="BENCH", bound_text="no wall-time bound"))
    for want in (BIOME, RULINGS, "§The judge refuses flaws, not polish", "§A refusal carries its path to pass"):
        check(want in foot, "the-footer-names-each-rule-home: the footer does not name %s" % want)
    line = flat(getattr(DH, "RULE_HOMES", ""))
    check(line and line in foot, "the-footer-names-each-rule-home: DH.RULE_HOMES is missing or not in the footer")
    check(not SPEND.search(foot), "the-footer-names-each-rule-home: the footer names a spend word")


def main():
    for t in (t_the_footer_names_each_rule_home,):
        t()
    if fails:
        print("FAIL selftest_rule_homes_in_briefs: %d" % len(fails))
        for f in fails:
            print("  - " + f)
        return 1
    print("PASS selftest_rule_homes_in_briefs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
