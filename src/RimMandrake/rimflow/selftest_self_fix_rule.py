#!/usr/bin/env python3
"""selftest: the owner's self-fixing ruling (2026-11-15, item RIMMANDRAKE_HARDEN_PIPELINE_WHERE_HANDS_CLEANED_UP)
reaches every run the pipeline launches, and is written once.

- standing_rulings.md holds the section the pointers name; the spec points at it.
- maturation.SELF_FIX_RULE is the one line every launched brief carries: the builder, blind-judge and in-game briefs
  (maturation.py), the steward and fixer briefs (maturation_autonomy.py).
- every role that runs inside the pipeline points at the section.
"""
import inspect
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import maturation as M  # noqa: E402
import maturation_autonomy as MA  # noqa: E402

HEAD = "The pipeline fixes its own defects"
fails = []


def check(ok, what):
    if not ok:
        fails.append(what)


def _in_ledger(words):
    """True when owner_rulings.py finds the user's words in the ledger (the quote's home since the slim)."""
    import subprocess
    out = subprocess.run([sys.executable, os.path.join(HERE, "owner_rulings.py"), "--grep", re.escape(words), "--last", "0"],
                         capture_output=True, text=True, timeout=600).stdout
    return bool(out.strip())


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


rulings = read("design/RimMandrake/standing_rulings.md")
# since 2026-11-21 the section is a "###" case under the principle "A stop that the work did not cause"
# The heading keeps its subject text; the dated attribution and the user's words left this file for the ledger
# (the slim of standing_rulings.md, 2026-12-07, on the user's pick "Slim it in place").
check(re.search(r"\n#{2,3} %s(?: — owner, 2026-11-15)?\n" % re.escape(HEAD), rulings) is not None,
      "standing_rulings.md has no section '%s'" % HEAD)
check(_in_ledger("ticket to file then do yourself"), "the ledger lacks the user's words for this rule")
spec = read("design/specs/2026-11-13-maturation-pipeline.md")
check(("\n### %s\n" % HEAD) in spec, "spec has no section-5 heading '%s'" % HEAD)
check("ticket to file then do yourself" in spec, "spec section 1 lacks his words")
rule = getattr(M, "SELF_FIX_RULE", "")
check(HEAD in rule and "standing_rulings.md" in rule, "maturation.SELF_FIX_RULE missing or not a pointer")
for fn in (M.brief_text, M.blind_brief_text, M.ingame_brief_text):
    check("SELF_FIX_RULE" in inspect.getsource(fn), "%s does not carry SELF_FIX_RULE" % fn.__name__)
check(rule and rule in MA.STEWARD_RULES, "steward brief rules do not carry SELF_FIX_RULE")
check(rule and rule in MA.fixer_brief("RIMMANDRAKE_X_Y_Z", "Mod", 5), "fixer brief does not carry SELF_FIX_RULE")

for role in ("conductor_cards/brief.md", "designer.md"):   # the Conductor's brief card; designer.md is in every Designer packet
    check(HEAD in read("src/RimMandrake/rimflow/roles/" + role), "role %s does not point at the rule" % role)

if fails:
    print("FAIL selftest_self_fix_rule: %d" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("PASS selftest_self_fix_rule")
