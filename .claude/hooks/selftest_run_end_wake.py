#!/usr/bin/env python3
"""Isolated subprocess checks for the Stop-hook wrapper; never import live wake state."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).with_name("run_end_wake.py")
BODY = "BEGIN wake\n" + "x" * 60000 + "\nSTATE end\n"


class HookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="run_end_wake_hook_")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.hook = self.root / ".claude/hooks/run_end_wake.py"
        self.hook.parent.mkdir(parents=True)
        shutil.copyfile(HOOK, self.hook)
        self.logic = self.root / "src/RimMandrake/rimflow/run_end_wake.py"
        self.logic.parent.mkdir(parents=True)
        self.logic.write_text("import sys\ndef hook_main():\n    sys.stderr.write(%r)\n    return 2\n" % BODY)
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("CLAUDE_PROJECT_DIR", "AGENT_SEAT", "PYTHONPATH")}
        self.env["AGENT_SEAT"] = "BENCH"
        self.env["PYTHONDONTWRITEBYTECODE"] = "1"

    def run_hook(self, cwd=None, deleted=False):
        argv = [sys.executable, str(self.hook)]
        if deleted:
            # Delete cwd after Python startup so this checks the hook, not Python's getpath.
            code = ("import os, runpy, sys; os.chdir(sys.argv[1]); os.rmdir(sys.argv[1]); "
                    "sys.path[0] = os.path.dirname(sys.argv[2]); runpy.run_path(sys.argv[2], run_name='__main__')")
            argv = [sys.executable, "-c", code, str(cwd), str(self.hook)]
            cwd = self.root
        return subprocess.run(argv, cwd=cwd or self.root, env=self.env, input="{}",
                              capture_output=True, text=True, timeout=10)

    def assert_wake(self, result):
        self.assertEqual((result.returncode, result.stdout, result.stderr), (2, "", BODY))

    def test_hook_finds_its_repo_without_project_dir(self):
        """An absent project variable keeps the whole wake from root, nested and deleted cwd."""
        nested = self.root / "nested"
        nested.mkdir()
        for cwd in (self.root, nested):
            with self.subTest(cwd=cwd):
                self.assert_wake(self.run_hook(cwd))
        deleted = self.root / "deleted"
        deleted.mkdir()
        self.assert_wake(self.run_hook(deleted, deleted=True))

    def test_non_bench_is_silent_from_deleted_cwd(self):
        for seat in ("FOUNDRY", None):
            with self.subTest(seat=seat):
                if seat is None:
                    del self.env["AGENT_SEAT"]
                else:
                    self.env["AGENT_SEAT"] = seat
                deleted = self.root / "deleted"
                deleted.mkdir()
                result = self.run_hook(deleted, deleted=True)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_project_dir_override_keeps_whole_wake(self):
        override = self.root / "override"
        target = override / "src/RimMandrake/rimflow/run_end_wake.py"
        target.parent.mkdir(parents=True)
        shutil.move(self.logic, target)
        self.env["CLAUDE_PROJECT_DIR"] = str(override)
        self.env["AGENT_SEAT"] = " bench "
        self.assert_wake(self.run_hook())

    def test_import_and_hook_failures_do_not_break_window(self):
        self.env["CLAUDE_PROJECT_DIR"] = str(self.root)
        for source in (None, "def hook_main():\n    raise OSError('fixture failure')\n"):
            with self.subTest(source=source):
                if source is None:
                    self.logic.unlink()
                else:
                    self.logic.write_text(source)
                result = self.run_hook()
                self.assertEqual((result.returncode, result.stdout), (0, ""))
                self.assertTrue(result.stderr.startswith("run_end_wake: "), result.stderr)
                self.assertNotIn("partially initialized", result.stderr)
                self.assertNotIn("has no attribute", result.stderr)


def main():
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(HookTests))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
