#!/usr/bin/env python3
"""A failed status or partial archive read cannot pass as a disk trial."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import disk_trial


class CloneTrial(unittest.TestCase):
    def trial(self, failed_command):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "clones" / "trial" / "src" / "tier" / "Mod" / "Textures").mkdir(parents=True)
            scratch = root / "scratch_clone.py"
            scratch.touch()
            for cmd in ("git", "tar"):
                stub = root / cmd
                stub.write_text("#!/bin/sh\n" + (
                    "echo partial; echo 'trial command failed' >&2; exit 2\n"
                    if cmd == failed_command else "exit 0\n"))
                stub.chmod(0o755)
            output = io.StringIO()
            with patch.object(disk_trial, "SCRATCH_CLONE", str(scratch)), \
                    patch.dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"]), \
                    contextlib.redirect_stdout(output):
                rc = disk_trial.main(["clone", td, "full", "--name", "trial"])
            return rc, json.loads(output.getvalue())

    def test_failed_git_status(self):
        rc, result = self.trial("git")
        self.assertEqual(rc, 1, result)
        self.assertIn("trial command failed", result["error"])

    def test_failed_tar_with_successful_wc(self):
        rc, result = self.trial("tar")
        self.assertEqual(rc, 1, result)
        self.assertIn("trial command failed", result["error"])

    def test_successful_file_work(self):
        rc, result = self.trial(None)
        self.assertEqual(rc, 0, result)
        self.assertIn("mod_read_s", result)


if __name__ == "__main__":
    unittest.main()
