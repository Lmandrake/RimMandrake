#!/usr/bin/env python3
"""T_SPEED_READING, dig half: the skill-20 colonist's pit time is the time of its own digging, measured from the
section's own start with the order put back after every cut.

The harm guarded: the colonist's time counted from the animal's drag tick, while the colonist's one-cut order stood
done and idle through the scene's later sections (tens of thousands of ticks), so the colonist's time grew and the
animal/colonist ratio read under 0.5 for an animal that was not twice as fast (a false PASS of
inv_exceptional_at_task.dig_half). A cells-already-deep start read a negative time, also a PASS.

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_colonist_dig_time.py
"""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validation  # noqa: E402

CUT_TICKS = 3000


class FakeColony:
    """A game clock far past the scene's start and a colonist that digs one cut per standing order: a cut takes
    CUT_TICKS of advance and removes the order (a plain FlowWorks order is one cut)."""

    def __init__(self, start_tick, depths):
        self.tick, self.depth, self.order, self.work = start_tick, dict(depths), set(), {}

    def call(self, _bridge, tool, **kw):
        if tool != "jawa/designate_batch":
            raise AssertionError("unexpected tool " + tool)
        if kw["action"] == "query":
            return {"success": True, "total": len(self.order)}
        added = [c for c in self.depth if c not in self.order]
        self.order.update(added)
        return {"success": True, "added": len(added)}

    def advance(self, _bridge, ticks):
        for c in list(self.order):
            self.work[c] = self.work.get(c, 0) + ticks
            if self.work[c] >= CUT_TICKS:
                self.work[c] = 0
                self.depth[c] += 1
                self.order.discard(c)
        self.tick += ticks
        return self.tick

    def depth_at(self, _bridge, x, z):
        return self.depth[(x, z)]


def measure(colony, cap):
    cells = list(colony.depth)
    with patch.object(validation, "_call", colony.call), patch.object(validation, "_advance", colony.advance), \
            patch.object(validation, "_depth", colony.depth_at):
        return validation._colonist_dig_ticks(None, cells, "0,0,2,1", cap)


class ColonistDigTime(unittest.TestCase):
    def test_time_is_the_sections_own_digging(self):
        # Two cuts per cell to depth 2, clock at tick 250,000 (well past the animal's drag tick).
        ticks, depths = measure(FakeColony(250000, {(0, 0): 0, (1, 0): 0}), 2)
        self.assertEqual(depths, [2, 2])
        self.assertIsNotNone(ticks)
        self.assertGreaterEqual(ticks, 2 * CUT_TICKS)
        self.assertLessEqual(ticks, 2 * CUT_TICKS + 500, "idle time without an order counted as digging")

    def test_cells_already_deep_read_no_time(self):
        ticks, depths = measure(FakeColony(250000, {(0, 0): 2, (1, 0): 2}), 2)
        self.assertIsNone(ticks, "no digging was timed, so there is no colonist time (UNMEASURED), never 0 or less")


if __name__ == "__main__":
    unittest.main()
