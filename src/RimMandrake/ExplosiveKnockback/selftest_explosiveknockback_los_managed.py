#!/usr/bin/env python3
"""Check which explicit RimWorld install the line-of-sight witness accepts."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import selftest_explosiveknockback_los_real as witness


class ManagedOverrideTest(unittest.TestCase):
    def test_requires_the_project_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            install = Path(tmp)
            managed = install / "RimWorldWin64_Data" / "Managed"
            managed.mkdir(parents=True)
            (managed / "Assembly-CSharp.dll").touch()
            expected = install / "expected.txt"
            expected.write_text("1.6\n", encoding="utf-8")
            version = install / "Version.txt"
            with patch.dict(os.environ, {
                "RIMWORLD_MANAGED": str(managed),
                witness.game_version.FILE_ENV: str(expected),
            }):
                version.write_text("1.6.4871 rev590\n", encoding="utf-8")
                self.assertEqual(witness.managed_folder(), str(managed))
                with self.subTest("wrong version"):
                    version.write_text("1.5.4104\n", encoding="utf-8")
                    self.assertIsNone(witness.managed_folder())
                with self.subTest("unreadable version"):
                    version.unlink()
                    self.assertIsNone(witness.managed_folder())


if __name__ == "__main__":
    unittest.main()
