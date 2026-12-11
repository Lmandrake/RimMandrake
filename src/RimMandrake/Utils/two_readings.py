#!/usr/bin/env python3
"""two_readings.py - a check that reads a quantity decides PASS or FAIL only when the reading stands clearly on one side.

The owner, 7:27 PM PST 2026-12-10, after Pyrelands 0.3.0 visit 1 passed sc_burn_line_walks at a burned share of 0.473
against a limit of 0.50: "I don't like 0.5 limit vs 0.473 measure... bars shouldn't be defined by simple numbers like
that, so 0.51 should never fail a 0.5-oriented limit, because the impact is roughly the same." (Line
RIMMANDRAKE_FIX_CHECKS_DECIDE_ON_BARE_NUMBER_HAIRLINE_PASSES; ruling: design/RimMandrake/standing_rulings.md §A passing
bar is an experience, never a tuning number; census of the checks that still decide on one number:
design/RimMandrake/bare_number_checks_2026-12-10.md.)

RULE_TEXT is the rule; `decide` applies it. A check states the two readings it must tell apart: `works` (what the
quantity reads when the player sees the thing work) and `fails` (what it reads when the player sees it fail). The check
takes both from its own controls or planted fault where it has them (a control's reading is measured in the same run,
on the same seed). The reading decides only when it stands clearly nearer one of the two; a reading in the band between
them is UNDECIDED, never a PASS or a FAIL, and the check names the look (captures and a fresh judge) that decides it.

Pure: no file, no game. Tests: src/RimMandrake/Utils/selftest_two_readings.py.
"""

PASS, FAIL, UNDECIDED = "PASS", "FAIL", "UNDECIDED"

# The share of the way from `works` to `fails` that still reads clearly as `works` (and, from the other end, as `fails`).
# Danger it guards: a verdict that flips on a reading whose effect on the player is about the same on either side of
# one number (the owner's words above: "0.51 should never fail a 0.5-oriented limit"). Evidence: sc_burn_line_walks,
# Pyrelands 0.3.0 visit 1, PASS at 0.473 against 0.50 while its own wind-off control read 0.86 and its start 0.19: the
# reading stood 42% of the way to the flood, and only a judge's look at the captures could say it was a moving fire.
# With a third, a reading decides only when it stands at least twice as far from the other reading as from its own.
CLEAR_SIDE = 1.0 / 3

_EDGE = 1e-9   # float rounding only: a reading exactly on a third of the way (0.6666666666666666 vs 1 - 1/3) is on it

RULE_TEXT = (
    "A check that reads a quantity states the two readings it must tell apart: what the quantity reads when the player "
    "sees the thing work, and what it reads when the player sees it fail. It takes both from its own controls or its "
    "planted fault where it has them. It gives PASS or FAIL only when the reading stands clearly on one side: within "
    "the third of the way nearest one of the two readings. A reading in the band between them is neither: the check "
    "reads UNDECIDED and names the look (captures and a fresh judge) that decides it. One bare number never decides "
    "by itself: a reading of 0.51 against a number of 0.50 can never be a FAIL by itself (owner, 2026-12-10).")


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v) if v == v and v not in (float("inf"), float("-inf")) else None


def place(reading, works, fails):
    """-> how far the reading stands on the way from `works` (0.0) to `fails` (1.0): below 0 is past `works`, above 1
    past `fails`. None when a reading is missing or not a finite number, or when `works` and `fails` are the same
    reading (the check cannot tell them apart)."""
    r, w, f = _num(reading), _num(works), _num(fails)
    if r is None or w is None or f is None or f == w:
        return None
    return (r - w) / (f - w)


def decide(reading, works, fails, look, what="the reading"):
    """-> (PASS | FAIL | UNDECIDED | None, why). `look` names the look that decides an UNDECIDED reading (the captures
    and the fresh judge); a check that reads a quantity must name it, so an empty `look` raises ValueError.
    None: a reading is missing, or `works` and `fails` coincide (no verdict; the why says which)."""
    if not str(look or "").strip():
        raise ValueError("two_readings.decide: name the look that decides an UNDECIDED reading (captures and a judge)")
    p = place(reading, works, fails)
    if p is None:
        if _num(reading) is None or _num(works) is None or _num(fails) is None:
            return None, "%s not read: reading %r, works %r, fails %r" % (what, reading, works, fails)
        return None, ("%s cannot be told apart: the reading when it works (%r) equals the reading when it fails"
                      % (what, works))
    at = "%s %.3f stands %.0f%% of the way from the reading when it works (%.3f) to the reading when it fails (%.3f)" % (
        what, float(reading), 100 * p, float(works), float(fails))
    if p <= CLEAR_SIDE + _EDGE:
        return PASS, at + ": clearly on the side where it works"
    if p >= 1 - CLEAR_SIDE - _EDGE:
        return FAIL, at + ": clearly on the side where it fails"
    return UNDECIDED, "UNDECIDED: %s: neither a PASS nor a FAIL by itself; the look that decides it: %s" % (at, look)
