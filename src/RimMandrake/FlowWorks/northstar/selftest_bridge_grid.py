#!/usr/bin/env python3
"""selftest_bridge_grid.py -- the offline promises of bridge_grid.py (the FlowWorks bridge and jetty grid save).

  * every deck or jetty def in the mod's Pits ThingDefs is shown by a row or excused with a reason (a new def goes red);
  * every square a span or jetty crosses is deep water and every end stands on ground, in every row (a bridge laid with an
    end in water, or a square over dry ground, would not show what the row claims);
  * no two cells' things overlap and the grid fits inside the no-build edge of a 250 x 250 map.
Exit 0 green, 1 red (each failure printed).
"""
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import patch
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bridge_grid as G  # noqa: E402

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)


def water_cells(row):
    out = set()
    for dx, dz, w, h in G.water_rects(row):
        out |= {(dx + i, dz + j) for i in range(w) for j in range(h)}
    return out


def line(a, b):
    if a[0] == b[0]:
        step = 1 if b[1] >= a[1] else -1
        return [(a[0], z) for z in range(a[1], b[1] + step, step)]
    step = 1 if b[0] >= a[0] else -1
    return [(x, a[1]) for x in range(a[0], b[0] + step, step)]


def main():
    check(G.plan_problems() == [], "plan problems: %s" % G.plan_problems())
    check(G.coverage_problems(G.defs_in_mod() + ["RM_SuspensionDeck_Glass"]) ==
          ["RM_SuspensionDeck_Glass: a bridge/jetty def no row of the grid shows and NOT_A_ROW does not excuse"],
          "coverage did not name a def no row shows")
    check("RM_SuspensionJetty_Steel" in G.defs_in_mod() and "RM_SuspensionDeck_Rope" in G.defs_in_mod(),
          "defs_in_mod did not read the Defs")
    for selection in ("steelgrate", "steel,steelgrate"):
        errors = StringIO()
        with patch.object(G, "capture") as capture, redirect_stderr(errors):
            try:
                G.main(["capture", "--only", selection])
            except SystemExit as exc:
                check(exc.code != 0 and "steelgrate" in errors.getvalue(), "missing unknown row error")
            else:
                check(False, "unknown row accepted in " + selection)
            check(not capture.called, "capture started with unknown row in " + selection)
    with patch.object(G, "capture") as capture:
        G.main(["capture", "--only", "steel,steelgrated"])
        check(capture.called and capture.call_args.args[0].only == ["steel", "steelgrated"], "valid rows lost")
    for row in G.ROWS:
        wet = water_cells(row)
        occupied = set()
        shared_anchors = set()

        def occupy(squares, way):
            overlap = occupied.intersection(squares)
            check(not overlap, "%s %s: overlapping squares %s" % (row["key"], way, sorted(overlap)))
            occupied.update(squares)

        for a, b, way in G.spans(row):
            sq = line(a, b)
            occupy(sq, way)
            if row["kind"] == "corner":
                shared_anchors.update((a, b))
            check(a not in wet and b not in wet, "%s %s: an end stands in water" % (row["key"], way))
            check(all(c in wet for c in sq[1:-1]), "%s %s: a span square is not over water" % (row["key"], way))
            if row["kind"] == "draw":
                beyond = (a[0] - (b[0] > a[0]), a[1] - (b[1] > a[1]))   # the winch square past end A
                check(beyond not in wet and 0 <= beyond[0] < G.CELL_W and 0 <= beyond[1] < G.CELL_H,
                      "%s %s: no ground square for the winch past end A" % (row["key"], way))
        for root, tip, way in G.jetties(row):
            sq = line(root, tip)
            # Each corner anchor can also be the root of one jetty.
            occupy(sq[1:] if root in shared_anchors else sq, way)
            shared_anchors.discard(root)
            check(root not in wet, "%s jetty %s: the root stands in water" % (row["key"], way))
            check(all(c in wet for c in sq[1:]), "%s jetty %s: a jetty square is not over water" % (row["key"], way))
        for c in wet:
            check(0 <= c[0] < G.CELL_W and 0 <= c[1] < G.CELL_H - 1, "%s: water at %s leaves the cell (or the label row)" % (row["key"], c))
    for f in FAILS:
        print("FAIL", f)
    print("selftest_bridge_grid: %s (%d rows x %d looks)" % ("RED" if FAILS else "GREEN", len(G.ROWS), len(G.LOOKS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
