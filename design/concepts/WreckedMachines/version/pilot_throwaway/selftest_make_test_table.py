#!/usr/bin/env python3
"""A refused remake preserves the offline run logs, even with no reusable results."""
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir, redirect_stdout
from pathlib import Path
from unittest.mock import patch


class RefusedRemakeTest(unittest.TestCase):
    def test_no_run_refusal_preserves_logs(self):
        maker = Path(__file__).resolve().with_name("make_test_table.py")
        table = maker.parents[1] / "test_table.json"
        read_text = Path.read_text
        old = json.loads(read_text(table))
        for row in old["tests"].values():
            row.pop("runs_today", None)

        def read_unstamped_table(path, *args, **kwargs):
            if path == table:
                return json.dumps(old)
            return read_text(path, *args, **kwargs)

        write_text = Path.write_text

        def write_run_log(path, *args, **kwargs):
            self.assertNotIn(path, (table, table.with_suffix(".md")))
            return write_text(path, *args, **kwargs)

        run = subprocess.run
        offline_commands = []
        with tempfile.TemporaryDirectory() as storage:
            def fake_run(command, **kwargs):
                if kwargs.get("shell"):
                    offline_commands.append(command)
                    return subprocess.CompletedProcess(command, 0, "PASS\n", "")
                if command[0] == "python3" and command[1].endswith("/agent_storage.py"):
                    return subprocess.CompletedProcess(command, 0, storage, "")
                return run(command, **kwargs)

            log = (Path(storage) / "rimmandrake/scratch/wreckedmachines_preflight/runs"
                   / "T_KERNEL_FUZZ.txt")
            log.parent.mkdir(parents=True)
            log.write_text("existing evidence\n")
            output = io.StringIO()
            with (
                chdir(Path.cwd()),
                patch.object(sys, "argv", [str(maker), "--no-run"]),
                patch.object(sys, "path", sys.path.copy()),
                patch.object(Path, "read_text", read_unstamped_table),
                patch.object(Path, "write_text", write_run_log),
                patch.object(subprocess, "run", fake_run),
                redirect_stdout(output),
                self.assertRaises(SystemExit) as refused,
            ):
                runpy.run_path(str(maker), run_name="__main__")
            self.assertEqual(refused.exception.code, 2, output.getvalue())
            self.assertIn("T_TAKE_APART_NO_COMPONENT: the test is not made", output.getvalue())
            self.assertEqual(log.read_text(), "existing evidence\n")
            self.assertEqual(offline_commands, [])


if __name__ == "__main__":
    unittest.main()
