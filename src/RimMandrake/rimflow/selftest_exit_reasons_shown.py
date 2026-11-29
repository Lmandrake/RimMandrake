#!/usr/bin/env python3
"""selftest_exit_reasons_shown.py -- the promises of design/specs/2026-11-29-exit-reasons-shown-whole/boundary.md, by name.

Item RIMMANDRAKE_COUNT_EXIT_REASONS_PAST_THE_FIRST_THREE. FlowWorks in-game visit 14 (2026-11-29): the exit held five
reasons, and every line a person or a steward read showed only the first three, with no word of the other two.

    python3 src/RimMandrake/rimflow/selftest_exit_reasons_shown.py      exit 0: every check passes
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import maturation as M      # noqa: E402

FAILS = []


def check(ok, what):
    print("%s  %s" % ("ok  " if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


# the visit-14 reading, as it stood before its fix readers wrote
VISIT14 = [
    "the driver's block says exit_met false",
    "in-game check sc_one_surface: the mod fix 1d19197cd432 made in the sitting owes one fresh reader",
    "in-game check sc_canal_fire: the mod fix cffdcdf2a843 made in the sitting owes one fresh reader",
    "in-game check sc_sluice: an earlier row reads FAIL (classed MOD, MOD); a later PASS does not hide it",
    "in-game check WATER_ONE_SURFACE_LIVE: an earlier row reads FAIL (classed MOD); a later PASS does not hide it",
]


def t_reasons_past_the_first_name_their_count():
    said = getattr(M, "reasons_said", None)
    if said is None:
        check(False, "reasons-past-the-first-name-their-count: maturation.reasons_said exists")
        return
    s = said(VISIT14, 3)
    check(all(r in s for r in VISIT14[:3]), "reasons-past-the-first-name-their-count: the first three stand whole")
    check("2 more" in s, "reasons-past-the-first-name-their-count: the count of the rest is said (%r)" % s[-200:])
    check("in-game check sc_sluice" in s and "in-game check WATER_ONE_SURFACE_LIVE" in s,
          "reasons-past-the-first-name-their-count: each further reason is named by its first words")
    check(said(VISIT14[:3], 3) == "; ".join(VISIT14[:3]), "reasons-past-the-first-name-their-count: three or fewer read as before")
    check(said([], 3) == "" and said(None, 3) == "", "reasons-past-the-first-name-their-count: no reasons read as empty")


CUT = re.compile(r"""(?:why"\]|get\("why"\)\s*or\s*\[\]\))\s*\[:3\]""")


def t_no_exit_line_cuts_its_reasons_silently():
    for f in ("maturation.py", "maturation_dispatch.py"):
        with open(os.path.join(HERE, f), encoding="utf-8") as fh:
            hits = [i + 1 for i, line in enumerate(fh) if CUT.search(line)]
        check(not hits, "no-exit-line-cuts-its-reasons-silently: %s joins no `why[:3]` (lines %s)" % (f, hits or "none"))


def main():
    t_reasons_past_the_first_name_their_count()
    t_no_exit_line_cuts_its_reasons_silently()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
