#!/usr/bin/env python3
"""Selftest of agreement.alpha against the worked example of Krippendorff, "Computing Krippendorff's Alpha-
Reliability" (2011): four coders, twelve units, published alpha nominal 0.743, ordinal 0.815, interval 0.849.
Also: perfect agreement gives 1, and the quote check tells a quote at its line from one elsewhere and one not found.
Run: python3 chronicle/tools/selftest_agreement.py   (exit 0 = pass)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agreement as ag  # noqa: E402

N = None
A = [1, 2, 3, 3, 2, 1, 4, 1, 2, N, N, N]
B = [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, N, 3]
C = [N, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, N]
D = [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, N]
units = [list(u) for u in zip(A, B, C, D)]
fails = []
for level, want in (("nominal", 0.743), ("ordinal", 0.815), ("interval", 0.849)):
    got = ag.alpha(units, level)
    if got is None or abs(got - want) > 0.0015:
        fails.append("%s alpha %r, published %s" % (level, got, want))
if ag.alpha([[1, 1, 1], [2, 2, 2], [0, 0, 0]], "ordinal") != 1.0:
    fails.append("perfect agreement is not 1")
lines = ["one", "two", "the quote is here", "four", "five", "six", "seven"]
if ag.quote_check(lines, "quote is here", 3) != "at_line":
    fails.append("quote at its line")
if ag.quote_check(lines, "quote is here", 7) != "elsewhere":
    fails.append("quote elsewhere")
if ag.quote_check(lines, "not in it", 3) != "not_found":
    fails.append("quote not found")
print("FAIL\n - " + "\n - ".join(fails) if fails else "PASS selftest_agreement")
sys.exit(1 if fails else 0)
