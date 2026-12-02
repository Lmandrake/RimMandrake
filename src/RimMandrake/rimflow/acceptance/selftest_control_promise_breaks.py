#!/usr/bin/env python3
"""Regression checks for the control promise acceptance runner."""
import subprocess
import sys
import unittest
from pathlib import Path

RUNNER = Path(__file__).with_name("control_promise_breaks_accept.py")


def run_only(promise):
    return subprocess.run([sys.executable, str(RUNNER), "--only", promise],
                          capture_output=True, text=True, timeout=90)


class ControlPromiseBreaksTest(unittest.TestCase):
    def test_permit_breaks_are_rejected_independently(self):
        result = run_only("permit-never-ghosts")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rejected = [line for line in result.stdout.splitlines() if line.startswith("REJECTED")]
        self.assertEqual(len(rejected), 2, result.stdout)
        for entry_point in ("switch()", "launch_unit()"):
            self.assertEqual(sum(entry_point in line for line in rejected), 1, result.stdout)

    def test_unknown_promise_is_rejected(self):
        result = run_only("permit-never-ghost")
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn("permit-never-ghost", result.stdout)
        self.assertNotIn("PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
