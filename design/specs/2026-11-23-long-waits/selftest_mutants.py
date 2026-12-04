#!/usr/bin/env python3
"""Check that the mutation runner rejects a filter that matches nothing."""
from pathlib import Path
import subprocess
import sys
import unittest


class MutationRunnerTest(unittest.TestCase):
    def test_unmatched_filter_fails(self):
        filter_text = "typo-no-such-mutant"
        runner = Path(__file__).with_name("mutants.py")
        result = subprocess.run(
            [sys.executable, str(runner), filter_text],
            capture_output=True, text=True, timeout=5,
        )

        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(filter_text, result.stderr)


if __name__ == "__main__":
    unittest.main()
