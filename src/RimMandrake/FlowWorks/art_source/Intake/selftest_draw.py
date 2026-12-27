"""Check that the saved prompt tracks the last successful real draw."""
import runpy
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


class DrawPromptTest(unittest.TestCase):
    def test_prompt_record(self):
        source = Path(__file__).with_name("draw.py")
        for dry_run, returncode in ((True, 0), (False, 7), (False, 0)):
            with self.subTest(dry_run=dry_run, returncode=returncode), TemporaryDirectory() as folder:
                script = Path(folder) / source.name
                script.write_bytes(source.read_bytes())
                record = script.parent / "Modern" / "prompt.txt"
                record.parent.mkdir()
                previous = b"Prompt for the existing render\n"
                record.write_bytes(previous)
                options = ["--dry-run"] if dry_run else []
                argv = [str(script), "Modern", "raw.png", *options]
                with patch("sys.argv", argv), patch(
                    "subprocess.run", return_value=subprocess.CompletedProcess([], returncode)
                ) as run, self.assertRaises(SystemExit) as stopped:
                    runpy.run_path(str(script), run_name="__main__")
                self.assertEqual(stopped.exception.code, returncode)
                run.assert_called_once()
                command = run.call_args.args[0]
                self.assertEqual("--dry-run" in command, dry_run)
                if dry_run or returncode:
                    self.assertEqual(record.read_bytes(), previous)
                else:
                    sent = command[command.index("--prompt") + 1]
                    self.assertEqual(record.read_text(encoding="utf-8"), sent + "\n")


if __name__ == "__main__":
    unittest.main()
