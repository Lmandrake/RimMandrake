#!/usr/bin/env python3
"""selftest_prove_beskar_claim.py - the reload proof of prove_beskar_claim.py, against a game that is a few lines of Python.

The harm it guards: a save or a load that does nothing leaves the running game as it was, and the reload rows read PASS.
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prove_beskar_claim as proof  # noqa: E402

CLOCK_ROW = "reload.the_same_clock_and_letter"


class FakeHands:
    """The running game and one save. A load is read as: `late` answers of the old game, `busy` unreadable ones, then the save."""

    def __init__(self, loads=True, late=0, busy=0):
        self.loads, self.late, self.busy = loads, late, busy
        self.deadline, self.saved, self.loading, self.loaded = "9000", None, False, False
        self.g = self

    def call(self, tool, **kw):
        if tool == "rimworld/save_game":
            self.saved = self.deadline
        elif tool == "rimworld/load_game":
            self.loading = self.loads
        return {}

    def status(self):
        if self.loading:
            if self.late:
                self.late -= 1
            elif self.busy:
                self.busy -= 1
                raise proof.NoReading("a save is still loading")
            else:
                self.deadline, self.loading, self.loaded = self.saved, False, True
        return {"phase": "Asking", "standing": "5", "held": "helmet"}

    def do(self, method, arg=None):
        if method == "Clock":
            return {"deadline": self.deadline, "standing": "5", "letter": "True"}
        if method == "RunOut":
            self.deadline = "120"
        return {}

    def until(self, test, looks=60, step=250):
        s = self.status()
        return s, bool(test(s))


class Reload(unittest.TestCase):
    def run_reload(self, h):
        """The rows by name, and whether the loaded game was the one up when the hand-over began."""
        handed = []
        with mock.patch.object(proof, "ROWS", []), mock.patch.object(proof.time, "sleep"), mock.patch("builtins.print"), \
                mock.patch.object(proof, "tell"), \
                mock.patch.object(proof, "hand_over", lambda h, name, s: handed.append(h.loaded)):
            proof.sc_reload(h)
            return {r["row"]: r["result"] for r in proof.ROWS}, handed

    def test_a_load_that_does_nothing_fails(self):
        rows, _ = self.run_reload(FakeHands(loads=False))
        self.assertEqual(rows[CLOCK_ROW], "FAIL")

    def test_a_load_passes(self):
        rows, handed = self.run_reload(FakeHands())
        self.assertEqual((rows[CLOCK_ROW], handed), ("PASS", [True]))

    def test_the_old_game_answering_before_the_load_is_not_read_as_the_loaded_one(self):
        rows, handed = self.run_reload(FakeHands(late=2, busy=3))
        self.assertEqual((rows[CLOCK_ROW], handed), ("PASS", [True]))

    def test_a_game_that_cannot_be_read_after_the_load_is_unmeasured_not_failed(self):
        with self.assertRaises(proof.NoReading):
            self.run_reload(FakeHands(late=2, busy=1000))


if __name__ == "__main__":
    unittest.main()
