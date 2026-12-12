#!/usr/bin/env python3
# selftest-timeout: 900   (the sweep and the twin checks took about 50 s on SteveDesktop, 2026-12-12)
"""The pit's joins (RIMMANDRAKE_FLOWWORKS_WALK_STATION_1_SOLVE_EVERY_PIT_EDGE): every corner and join kind on all four sides,
the rules of model/pitedges.py against the rules shipped before the walk of 2026-12-12.

His words (station 1, about 12:30 AM PST 2026-12-12): "Many, many strange corners, black outlines sometimes come together and
sometimes overextend. Even the white highlights ... are sometimes overlapping each other and add whiteness. Sometimes they
don't come together all the way leaving an empty notch."

Holds:
  NEW_RULES_PASS     the new rules pass every check of the sweep (lines meet with no gap or spur and one width, lip bands
                     meet with no overlap or notch and lie on the floor only, every face's foot meets its neighbour's)
  OLD_RULES_RED      the rules shipped before the walk fail the sweep on every join kind (the instrument sees what he saw)
  CS_GOLDEN_CURRENT  the C# join golden (Source/SelfTest/PitEdgeJoinChecks.cs) is this model's answer; the C# check
                     PitEdge_joins_match_the_model holds the C# to it (selftest_flowworks_stock.py --only 'PitEdge_*')
  PLAN_GOLDEN_CURRENT the stepped twin's plan golden (PitSteppedReliefChecks.cs, from pitrule.py over this model) is current

    python3 src/RimMandrake/FlowWorks/selftest_flowworks_pit_edge_joins.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "model"))
import pitedges as E  # noqa: E402
import pitedges_render as R  # noqa: E402

REPO = HERE.parents[2]
TWIN = REPO / "design" / "specs" / "2026-11-22-stepped-pit-inner-cliff"


def main() -> int:
    fails = []
    new, nread = E.sweep(E.plan_new)
    corner = [[1, 3, 2], [3, 2, 2], [2, 2, 2]]
    for grid in (corner, [row[::-1] for row in corner]):
        corner_failures, count = E.check_grid(grid, E.plan_new)
        nread += count
        for key, examples in corner_failures.items():
            if examples:
                previous, samples = new.get(key, (0, []))
                new[key] = (previous + len(examples), samples + examples[:1])
    size = 40 * R.SS
    north = R._lip_mask(E._rect(0, 0, 1, E.LIP), size)
    west = R._lip_mask(E._rect(0, E.LIP, E.LIP, 1), size)
    sample = (4, 11)
    if north.getpixel(sample) + west.getpixel(sample) != int(255 * R.LIP_A):
        fails.append("a shared lip boundary must paint its supersample once")
    overlap = R._lip_mask(E._rect(0, 0, E.LIP, 1), size)
    if north.getpixel((4, 4)) + overlap.getpixel((4, 4)) != 2 * int(255 * R.LIP_A):
        fails.append("genuinely overlapping lips must still paint twice")
    bad_new = {k: v for k, v in new.items() if v[0]}
    print("NEW_RULES_PASS: %d cases read, %d checks failing" % (nread, len(bad_new)))
    for k, (cnt, ex) in sorted(bad_new.items()):
        print("   %-22s %6d   %s" % (k, cnt, ex[0]))
    if nread < 20000:
        fails.append("NEW_RULES_PASS read only %d cases" % nread)
    if bad_new:
        fails.append("NEW_RULES_PASS")
    old = E.kind_failures(E.plan_old)
    names = list(E.kinds(*E.HEIGHT_SETS[0]))
    bad_old = sorted(set().union(*old.values())) if old else []
    print("OLD_RULES_RED: the old rules fail %s" % (", ".join(bad_old) or "nothing"))
    for k in names:
        print("   %-18s %s" % (k, ", ".join(sorted(old.get(k, ()))) or "NOTHING"))
    if len(bad_old) < 5 or any(k not in old for k in names):
        fails.append("OLD_RULES_RED (the instrument went blind: the old rules fail %d checks and %d of %d kinds; 10 checks and every "
                     "kind when written)" % (len(bad_old), sum(k in old for k in names), len(names)))
    if E.golden("check") != 0:
        fails.append("CS_GOLDEN_CURRENT")
    r = subprocess.run([sys.executable, str(TWIN / "gen_golden.py")], capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode != 0:
        fails.append("PLAN_GOLDEN_CURRENT")
    print("FAIL: " + "; ".join(fails) if fails else "PASS: every join kind holds; the old rules are red")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
