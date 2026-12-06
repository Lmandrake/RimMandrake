"""Check the replay summary without running git or ColdStorage tests."""

import io
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import mock_open, patch

import replay_coldstorage as replay


class ReplaySummaryTest(unittest.TestCase):
    def test_even_sample_averages_the_middle_counts(self):
        output = io.StringIO()
        git_results = [
            SimpleNamespace(stdout=value)
            for value in ("first\nsecond\n", "parent1", "First fix", "parent2", "Second fix")
        ]
        touched_by_commit = {
            "first": {"T_SELFTEST_COLDSTORAGE", "A1_chill"},
            "second": {"A1_chill", "A2_stasis", "A3_sealed", "A4_aging"},
        }

        def relation(_root, _mod, _tests, *, new, old_tests):
            def touches(check, _parent):
                return ("touched" if check in touched_by_commit[new] else "untouched",)

            return SimpleNamespace(touches=touches)

        with (
            patch.object(replay.subprocess, "run", side_effect=git_results),
            patch.object(replay.RR, "Relation", side_effect=relation),
            patch("replay_coldstorage.open", mock_open(), create=True),
            redirect_stdout(output),
        ):
            replay.main(2)

        summary = output.getvalue().splitlines()[-1]
        self.assertRegex(summary, r"median checks sent back: 3(?:\.0)? of 7")
        self.assertIn("median live clauses: 2.5 of 6", summary)


if __name__ == "__main__":
    unittest.main()
