#!/usr/bin/env python3
"""selftest_overmeasure_brief_commit.py: the one case brief-judged-at-its-own-commit of selftest_overmeasure.py, alone:
the outcome check of item RIMMANDRAKE_FIX_STAGE_SIX_BRIEF_LISTING_UNTOUCHED_CHECKS (its recorded split runs this file).
The test and its fixture live in selftest_overmeasure.py, the tests file of design/specs/2026-11-30-overmeasure/boundary.md.
Exit 0 pass, 1 the promise is broken."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selftest_overmeasure as S      # noqa: E402


if __name__ == "__main__":
    S.t_brief_judged_at_its_own_commit()
    print("%d FAILED: %s" % (len(S.FAILS), ", ".join(S.FAILS)) if S.FAILS else "all passed")
    sys.exit(1 if S.FAILS else 0)
