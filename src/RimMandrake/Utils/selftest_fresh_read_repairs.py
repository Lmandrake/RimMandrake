"""Offline regressions for the sealed fresh-read repairs."""
import errno
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.extend(str(p) for p in (HERE, HERE.parent, HERE.parent / "rimflow", HERE.parent / "LeaningScrub"))
from modcheck import status
from contracts import jsonl
import launch_checks
import ledger_publish
import ledger_state
import pager_triggers
import plant_record
import prior_save_acquisition
import repeat_guard
import spend_watchdog


class Repairs(unittest.TestCase):
    def test_relative_import_parent_changes_manifest(self):
        with tempfile.TemporaryDirectory() as root:
            mod = Path(root) / "mod"
            pkg = mod / "pkg"
            tools = pkg / "tools"
            tools.mkdir(parents=True)
            script = Path(root) / "driver.py"
            script.write_text("import pkg.driver\n")
            (pkg / "__init__.py").touch()
            (pkg / "driver.py").write_text("from .tools.worker import check\n")
            (tools / "worker.py").write_text("check = True\n")
            init = tools / "__init__.py"
            init.write_text("enabled = True\n")
            before = status.run_manifest(mod.as_posix(), script)
            init.write_text("enabled = False\n")
            after = status.run_manifest(mod.as_posix(), script)
        self.assertFalse(before["unresolved"])
        self.assertFalse(after["unresolved"])
        self.assertNotEqual(before["test"], after["test"])

    def test_report_cannot_replace_save(self):
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / "CANONICAL_base.rws"
            source.write_bytes(b"original")
            alias = source.with_name("report.json")
            os.link(source, alias)
            destination = source.with_name("copy.rws")
            for command, output in ((["inspect", str(source)], source),
                                    (["inspect", str(source)], alias),
                                    (["acquire", str(source), str(destination)], destination)):
                with self.subTest(command=command, output=output):
                    self.assert_report_refused(command, output)
                    self.assertEqual(source.read_bytes(), b"original")
                    self.assertFalse(destination.exists())

    def assert_report_refused(self, command, output):
        with (
            patch.object(sys, "argv", ["prior_save_acquisition.py", *command, "--output", str(output)]),
            patch.object(prior_save_acquisition, "inspect_source", return_value={}) as inspect,
            patch.object(prior_save_acquisition, "acquire_disposable", return_value={}) as acquire,
            patch.object(sys, "stderr", io.StringIO()),
            self.assertRaises(SystemExit) as caught,
        ):
            prior_save_acquisition.main()
        self.assertEqual(caught.exception.code, 2)
        inspect.assert_not_called()
        acquire.assert_not_called()

    def test_replacement_index_lock_is_left_alone(self):
        with tempfile.TemporaryDirectory() as root:
            lock = Path(root) / "index.lock"
            lock.touch()
            os.utime(lock, (1, 1))
            replacement = lock.with_name("replacement")
            replacement.write_text("live git")

            def processes():
                replacement.replace(lock)
                return []

            result = ledger_publish.clear_leftovers(
                lambda *_: SimpleNamespace(stdout=root), now=1000, procs=processes
            )
            self.assertTrue(result.startswith("publish stopped"), result)
            self.assertEqual(lock.read_text(), "live git")

    def test_next_notes_with_same_stamp_follow_ledger_order(self):
        stamp = "2026-12-28T00:00:00Z"
        items = {str(n): SimpleNamespace(id=str(n), owner="BENCH", open=True, blocked=False)
                 for n in range(7)}
        events = [dict(id=str(n), event="note", text=f"NEXT: action {n}", ts=stamp, tsn=n)
                  for n in range(7)]
        with patch.object(ledger_state, "standing", return_value="doing"):
            result = ledger_state.next_lines(SimpleNamespace(items=items), events, "BENCH", 0)
        self.assertIn("    NEXT: action 6", result)
        self.assertNotIn("    NEXT: action 0", result)

    def test_nonfinite_disk_reading_is_unmeasured(self):
        now = pager_triggers.P.now_utc()
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "ops_watch"
            folder.mkdir()
            for value in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(value=value):
                    (folder / "status.json").write_text(json.dumps({
                        "at": now.isoformat(),
                        "points": {"disk.root_free_gb": {"m": "MEASURED", "v": value}},
                    }))
                    verdict, _, _ = pager_triggers.read("disk_root", root, now)
                    self.assertEqual(verdict, pager_triggers.COULD_NOT_LOOK)

    def test_watchdog_checks_usage_after_quick_exit(self):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(spend_watchdog, "over_cap", return_value=(True, 2.0, 500000, {})) as measure:
            result = spend_watchdog.run(
                [sys.executable, "-c", "print('child result')"], 1.0, poll_s=30, out=out, err=err
            )
        self.assertEqual(result, 1)
        measure.assert_called_once()
        self.assertEqual(json.loads(out.getvalue())["subtype"], "error_max_budget_usd")

    def test_unreadable_planted_file_keeps_record(self):
        with tempfile.TemporaryDirectory() as root:
            path = plant_record.write(root, "mod", "test", "patch", {"file.py": b"original"})
            with patch.object(plant_record, "_read", side_effect=PermissionError(
                errno.EACCES, "Permission denied", "file.py"
            )):
                result = plant_record.check(root)
            self.assertEqual(result["state"], plant_record.COULD_NOT_LOOK)
            self.assertEqual(result["files"], ["file.py"])
            self.assertIn(path, result["line"])
            self.assertTrue(Path(path).is_file())

    def test_binary_stream_error_after_complete_line(self):
        class BrokenStream(io.BytesIO):
            def read(self, size=-1):
                raise OSError("read failed")

            def readline(self):
                line = super().readline()
                if not line:
                    raise OSError("read failed")
                return line

        rows, faults = jsonl.scan_bytes(BrokenStream(b'{"id": 1}\n'), start=7)
        self.assertEqual([(row.n, row.value) for row in rows], [(7, {"id": 1})])
        self.assertEqual([(fault.n, fault.code) for fault in faults], [(8, jsonl.UNREADABLE_STREAM)])

    def test_guard_argparse_error_is_not_red_evidence(self):
        with tempfile.TemporaryDirectory() as root:
            script = Path(root) / "selftest_guard.py"
            script.write_text("import argparse\nargparse.ArgumentParser().parse_args()\n")
            rc, output = repeat_guard.run(root, script.name, "--misspelled")
        self.assertEqual(rc, 2)
        self.assertIsNotNone(repeat_guard.red_problem(rc, output))

    def test_launch_checks_end_at_level_one_heading(self):
        checks = launch_checks.parse("## launch-checks\nmust-pass: true\n# Notes\nmust-pass: false\n")
        self.assertTrue(launch_checks.run(checks, HERE)["ok"])


if __name__ == "__main__":
    unittest.main()
