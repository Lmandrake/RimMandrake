#!/usr/bin/env python3
"""One store clock changes owner holds, bridge staleness and slot presence."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "Utils"))
from rimflow import cli, owner_interaction as OI
import control as C
import control_settings as S
import slot_allocator as SA


class SteeringPresence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="steering-presence-")
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, RM_UNDER_SELFTEST="1", RM_CONTROL_DB=str(Path(self.tmp.name) / "control.db"))
        self.env.start()
        self.addCleanup(self.env.stop)
        C.init(os.environ["RM_CONTROL_DB"])

    def set(self, value):
        S.set_values({"slot_allocator.presence.afk_min": value}, "selftest changes the shared away clock")

    def test_owner_hold_reads_store(self):
        for limit, allowed in ((10, True), (20, False)):
            self.set(limit)
            takeable, _ = OI.verdict({"chat prompt": 10000 - 15 * 60}, [], now=10000)
            self.assertEqual(takeable, allowed)

    def test_slot_presence_reads_store(self):
        for limit, expected in ((10, "AFK"), (20, "BENCH")):
            self.set(limit)
            actual, _ = SA._presence({"owner_window_min": 15, "owner_card_min": 15}, SA.load_rules())
            self.assertEqual(actual, expected)

    def test_foreign_bridge_staleness_reads_store(self):
        for limit, allowed in ((10, True), (20, False)):
            self.set(limit)
            _why, refusal = cli._take_decision("BUILDER", "BENCH", 15 * 60, False, "test a check")
            self.assertEqual(refusal is None, allowed)


if __name__ == "__main__":
    unittest.main()
