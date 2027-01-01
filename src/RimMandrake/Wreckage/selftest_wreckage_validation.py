#!/usr/bin/env python3
"""Offline regression selftest for Wreckage/validation.py's _shift mirror of RM_WreckageKernel.ShiftTier.

    python3 src/RimMandrake/Wreckage/selftest_wreckage_validation.py
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.normpath(os.path.join(HERE, "..", "Utils"))
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)

spec = importlib.util.spec_from_file_location("wreckage_validation", os.path.join(HERE, "validation.py"))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

import lint_wreckage_defs as lint  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("%-5s %s%s" % ("ok" if ok else "FAIL", name, "" if ok else ": %s" % detail))
    if not ok:
        FAILS.append(name)


def expected_shift(tier, shift):
    """Independent statement of RM_WreckageKernel.ShiftTier: Scrap(0) < Hull/Tank/Carapace(1) < Sealed(2)."""
    rank = 0 if tier == "Scrap" else 2 if tier == "Sealed" else 1
    to = max(0, min(2, rank + shift))
    if to == rank:
        return tier
    if to == 0:
        return "Scrap"
    if to == 2:
        return "Sealed"
    return "Hull"


def main():
    check("Sealed shifted down 1 lands on Hull", v._shift("Sealed", -1) == "Hull", repr(v._shift("Sealed", -1)))
    check("Sealed shifted down 2 lands on Scrap", v._shift("Sealed", -2) == "Scrap", repr(v._shift("Sealed", -2)))
    for tier in v.TIERS:
        for shift in range(-3, 4):
            got = v._shift(tier, shift)
            want = expected_shift(tier, shift)
            check("_shift(%r, %d) == %r" % (tier, shift, want), got == want, "got %r" % (got,))
            check("_shift(%r, %d) matches lint.shift_tier" % (tier, shift), got == lint.shift_tier(tier, shift),
                  "validation=%r lint=%r" % (got, lint.shift_tier(tier, shift)))
    print("%d FAILED" % len(FAILS) if FAILS else "all ok")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
