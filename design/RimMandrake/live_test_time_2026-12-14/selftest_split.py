"""Offline regressions for the two live-time reports."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

from time_split import live_split


class SplitTests(unittest.TestCase):
    def test_empty_log(self):
        script = Path(__file__).with_name("call_split.py")
        report = subprocess.check_output([sys.executable, script, os.devnull], text=True)
        self.assertIn("0 processes", report)
        self.assertNotIn("%", report)

    def test_rounded_categories_share_the_credited_wall(self):
        line = ("[bridge split] 10.0 s wall: load 3.3 / ticks 3.3 / reads 3.3 / other 0 / outside calls 0")
        for seconds in (10, 5):
            buckets = live_split(seconds, line)
            self.assertAlmostEqual(sum(buckets.values()), seconds)
            for name in ("game load inside a scene", "clock advance", "bridge reads"):
                self.assertAlmostEqual(buckets[name], seconds / 3)

    def test_all_categories_round_to_zero(self):
        line = "[bridge split] 0.1 s wall: load 0 / ticks 0 / reads 0 / other 0 / outside calls 0"
        self.assertEqual(live_split(0.1, line)["live, no split printed"], 0.1)


if __name__ == "__main__":
    unittest.main()
