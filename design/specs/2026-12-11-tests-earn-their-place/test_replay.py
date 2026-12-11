"""Regression cases for cutoff reports and kept-red attribution (2026-12-11 fresh read)."""

import gzip
import json
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import replay


TEST = "src/RimMandrake/Utils/test_example.py"
MOD_FILE = "src/RimMandrake/Example/changed.txt"
PIPELINE_FILE = "src/RimMandrake/Utils/pipeline.txt"


class ReplayTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "src/RimMandrake/Example").mkdir(parents=True)
        (self.root / "record.jsonl").touch()
        (self.root / "passes.jsonl").touch()
        (self.root / "door_refused_reds.jsonl").touch()
        (self.root / "door_tests.json").write_text(json.dumps({
            "tests": {}, "publishes": 0, "unparsed_lines": 0,
        }))
        (self.root / "nightly.json").write_text(json.dumps({
            "tests": {}, "records": 0, "full_sweeps": 0, "fails": [],
        }))
        with gzip.open(self.root / "reads.json.gz", "wt") as f:
            json.dump({"reads": {TEST: ["unrelated.txt"]}, "shared": []}, f)
        self.changes = {}
        self.args = SimpleNamespace(
            repo=str(self.root), record=str(self.root / "record.jsonl"),
            inputs=str(self.root), until="2026-12-11T01:00:00+00:00",
        )

    def add_landing(self, hour, path, rc):
        at = f"2026-12-11T{hour:02d}:00:00+00:00"
        tip = str(hour).zfill(40)
        self.changes[tip] = path
        with (self.root / "record.jsonl").open("a") as f:
            f.write(json.dumps({
                "at": at, "tip": tip, "checks": [{"test": TEST, "s": 2, "rc": rc}],
                "new_reds": [TEST] if rc else [],
            }) + "\n")
        with (self.root / "passes.jsonl").open("a") as f:
            f.write(json.dumps({
                "tip": tip, "pointer": "0" * 12, "moved": False, "selected": 1,
                "secs": 2, "new_red": int(bool(rc)),
            }) + "\n")

    def report(self):
        def changed_paths(repo, *args):
            return CompletedProcess(args, 0, stdout=self.changes[args[-1]] + "\0")

        with patch.object(replay, "git", side_effect=changed_paths), patch.object(
            replay, "load_rows", return_value=({}, [PIPELINE_FILE]),
        ):
            result = replay.replay(self.args)
        return replay.build(result, self.args.repo, self.root, self.args)

    def test_cutoff_before_first_pipeline_landing(self):
        self.add_landing(1, MOD_FILE, 0)
        self.add_landing(2, PIPELINE_FILE, 0)
        row = next(line for line in self.report().splitlines()
                   if line.startswith("| selected at a pipeline landing"))
        self.assertIn("| n/a |", row)
        self.assertIn("worst landing is n/a", row)

    def test_first_red_kept_by_cheap_run_is_attributed_to_cheap(self):
        self.add_landing(1, PIPELINE_FILE, 0)
        self.add_landing(2, MOD_FILE, 1)
        self.args.until = "2026-12-11T02:00:00+00:00"
        row = next(line for line in self.report().splitlines()
                   if line.startswith("| EVER RED OR CHEAP |") and "| 1 of 1 |" in line)
        self.assertTrue(row.endswith("| cheap 1 |"), row)


if __name__ == "__main__":
    unittest.main()
