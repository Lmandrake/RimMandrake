"""Exercise the study scripts with local transcript and bridge records."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

STUDY = Path(__file__).resolve().parent


def output(script, *args):
    return subprocess.check_output([sys.executable, STUDY / script, *args], text=True)


class StudyScripts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="Study Runs ")
        self.addCleanup(folder.cleanup)
        self.log = Path(folder.name) / "run1.jsonl"
        self.manifest = self.log.with_name("manifest")
        self.manifest.write_text(f"FlowWorks run1 {self.log}\n")
        calls = [{"type": "tool_use", "id": key, "name": "Read",
                  "input": {"file_path": "Steve1/log"}} for key in ("a", "b")]
        results = [{"type": "tool_result", "tool_use_id": key, "content": "ok"}
                   for key in ("a", "b")]
        self.log.write_text(json.dumps({
            "timestamp": "2026-12-14T12:00:00Z", "type": "assistant",
            "message": {"role": "assistant", "content": [
                {"type": "text", "text": "Checking logs"}, *calls]},
        }) + "\n" + json.dumps({
            "timestamp": "2026-12-14T12:05:00Z", "type": "user",
            "message": {"role": "user", "content": results},
        }) + "\n")

    def test_windows_path_with_spaces(self):
        row = json.loads(output("call_windows.py", self.manifest))
        self.assertEqual(row["windows"], [["20261214T040000", "20261214T040500"]] * 2)

    def test_games_path_with_spaces(self):
        self.assertEqual(output("run_games.py", self.manifest).strip(),
                         "FlowWorks run1 {'Steve1': 2}")

    def test_texts_without_threshold(self):
        report = output("calls.py", self.log, "--texts")
        self.assertIn("TXT 04:00:00 'Checking logs'", report)
        self.assertIn("300.0 Read", report)

    def test_category_table(self):
        lines = output("tables.py", STUDY).splitlines()
        self.assertTrue(lines[0].startswith("| mod | checks | (a) | (b) | (c) | (d) |"))
        self.assertEqual(lines[1], "|---|---|---|---|---|---|---|")
        self.assertTrue(lines[2].startswith("| DirectSun |"))

    def test_parallel_phase_wall(self):
        report = output("timeline.py", self.log, "run1")
        self.assertRegex(report, r"04:00\s+300s in\s+2 calls\s+reading and editing files")

    def test_nested_call_does_not_shorten_visit(self):
        records = []
        for cid, second in (("a", 0), ("b", 10)):
            records.append({"ev": "start", "cid": cid, "run": "visit", "tool": "read",
                            "t": f"2026-12-14T12:00:{second:02d}Z"})
        for cid, ms in (("b", 1000), ("a", 90000)):
            records.append({"ev": "end", "cid": cid, "ms": ms})
        self.log.write_text("".join(json.dumps(row) + "\n" for row in records))
        report = output("visit_split.py", self.log)
        self.assertIn("04:00:00-04:01:30", report)
        self.assertIn("run=visit calls=2 wall=90s", report)


if __name__ == "__main__":
    unittest.main()
