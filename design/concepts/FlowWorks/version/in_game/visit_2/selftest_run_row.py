#!/usr/bin/env python3
"""Offline regression for a scene verdict printed before a command timeout."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import run_row


class SceneVerdictTest(unittest.TestCase):
    def test_scene_verdict_requires_completion(self):
        command = [sys.executable, "scene.py", "accept", "scene_ladder_weight.py"]
        output = b"Verdict(outcome='SUCCESS')\n"

        for timed_out, expected in (
            (True, ("UNMEASURED", "COULD NOT LOOK")),
            (False, ("PASS", "SUCCESS")),
        ):
            with self.subTest(timed_out=timed_out), tempfile.TemporaryDirectory() as here:
                rows = []

                def run(args, **kwargs):
                    if args == command:
                        if timed_out:
                            raise subprocess.TimeoutExpired(args, kwargs["timeout"], output=output)
                        return subprocess.CompletedProcess(args, 0, stdout=output, stderr=b"")
                    if "visit-row" in args:
                        rows.append(json.loads(Path(args[args.index("--row") + 1]).read_text()))
                    return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

                with (
                    patch.object(run_row, "HERE", here),
                    patch.object(run_row, "env", return_value=([], None, "")),
                    patch.object(run_row.subprocess, "run", side_effect=run),
                    patch.dict(run_row.os.environ, {"RUN_ROW_CARRY": "0"}),
                ):
                    run_row.main(["sc_ladder_weight", "--", *command])

                row, = rows
                self.assertEqual(Path(run_row.ROOT, row["log"]).read_bytes(), output)
                self.assertEqual((row["verdict"], row["outcome"]), expected)


if __name__ == "__main__":
    unittest.main()
