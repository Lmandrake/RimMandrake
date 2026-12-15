"""Offline regressions for the SteveDesktop trial instruments."""
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent


class TrialTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.publish = Mock(RM_ROOT=temp.name)
        modules = {"publish": self.publish, "tip_check": Mock(VERIFIER_LOCK="lock", VERIFIER_MAX_WORKERS=3),
                   "door_reads_refresh": Mock()}
        self.enterContext(patch.dict(sys.modules, modules))
        self.enterContext(patch.dict(os.environ))
        self.enterContext(patch.object(sys, "path", sys.path.copy()))

    def test_same_tip_once_per_set(self):
        plan = self.root / "plan.json"
        out = self.root / "out.jsonl"
        item = {"tip": "a" * 40, "tests": ["check"]}
        plan.write_text(json.dumps({"F": [item, item], "R": [item]}))
        main = runpy.run_path(str(HERE / "trial.py"))["main"]
        run = Mock(side_effect=lambda top, tip, tests, workers: {"tip": tip})
        with patch.dict(main.__globals__, one_tip=run), redirect_stdout(io.StringIO()):
            with patch.object(sys, "argv", ["trial.py", str(plan), str(out)]):
                main()
        self.assertEqual(run.call_count, 2)
        self.assertEqual([json.loads(line)["set"] for line in out.read_text().splitlines()], ["F", "R"])

    def test_fractional_window(self):
        record = self.root / "record.jsonl"
        times = ["12:00:00Z", "12:00:00.500Z", "12:00:01Z"]
        record.write_text("".join(json.dumps({"at": "2026-12-15T" + t, "checks": []}) + "\n" for t in times))
        argv = ["waste.py", str(self.root), str(record), "2026-12-15T12:00:00.500Z", "2026-12-15T12:00:01Z"]
        with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()) as output:
            runpy.run_path(str(HERE / "waste.py"), run_name="__main__")
        self.assertEqual(json.loads(output.getvalue())["runs"], 1)


if __name__ == "__main__":
    unittest.main()
