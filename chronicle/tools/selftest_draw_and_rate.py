"""Offline regressions for an empty draw and reuse of saved ratings."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import draw_sample
import rate_records


class DrawAndRateTest(unittest.TestCase):
    def test_empty_pool_reports_why_no_sample_can_be_drawn(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "draw.json"
            run = subprocess.run(
                [sys.executable, draw_sample.__file__, "--repo", directory,
                 "--size", "1", "--seed", "1", "--out", str(output)],
                capture_output=True, text=True,
            )
            self.assertEqual(run.returncode, 1)
            self.assertEqual(run.stderr.strip(), "No eligible conversation records found.")
            self.assertFalse(output.exists())

    def test_saved_rating_is_reused_only_for_the_same_inputs(self):
        record = {"id": "session", "path": "conversations/session.md"}
        answer = (0, '{"moods": {}}', "stub-model", "")
        for change in ("reader", "prompt", "path"):
            with self.subTest(change=change), TemporaryDirectory() as directory:
                prompt = Path(directory) / "session.txt"
                prompt.write_text("Original prompt", encoding="utf-8")
                sonnet, gemini = Mock(return_value=answer), Mock(return_value=answer)
                with patch.dict(rate_records.CALLS, sonnet=sonnet, gemini=gemini):
                    self.assertEqual(
                        rate_records.rate_one("sonnet", record, directory, directory, directory),
                        ("session", "rated"),
                    )
                    self.assertEqual(
                        rate_records.rate_one("sonnet", record, directory, directory, directory),
                        ("session", "kept"),
                    )
                    sonnet.assert_called_once()
                    reader = "gemini" if change == "reader" else "sonnet"
                    current = dict(record)
                    if change == "prompt":
                        prompt.write_text("Regenerated prompt", encoding="utf-8")
                    if change == "path":
                        current["path"] = "other/session.md"
                    self.assertEqual(
                        rate_records.rate_one(reader, current, directory, directory, directory),
                        ("session", "rated"),
                    )
                    selected = gemini if reader == "gemini" else sonnet
                    selected.assert_called_with(prompt.read_text(encoding="utf-8"), "session", directory)
                    self.assertEqual(selected.call_count, 1 if reader == "gemini" else 2)
                    saved = json.loads((Path(directory) / "session.json").read_text(encoding="utf-8"))
                    self.assertEqual(saved["reader"], reader)
                    self.assertEqual(saved["record_path"], current["path"])


if __name__ == "__main__":
    unittest.main()
