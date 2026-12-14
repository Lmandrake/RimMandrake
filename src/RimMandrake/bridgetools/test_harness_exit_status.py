"""Regression coverage for the calm-profile and cast-tracks harness runners."""
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import selftest_calm_profile
import selftest_cast_tracks


class HarnessExitStatusTest(unittest.TestCase):
    def test_complete_output_with_nonzero_exit(self):
        for runner, count in ((selftest_calm_profile, 11), (selftest_cast_tracks, 9)):
            with self.subTest(runner=runner.__name__), tempfile.TemporaryDirectory() as root:
                rows = ["U check%d ok" % i for i in range(count)]
                result = subprocess.CompletedProcess([], 0, "\n".join(rows + ["U-count %d" % count]), "")
                build = SimpleNamespace(
                    BUILD_ROOT=root,
                    win=str,
                    stage_build=lambda *args, **kwargs: (0, None),
                    staged_win=lambda *args: root,
                    dotnet_exe=lambda: "dotnet.exe",
                    run_interop_captured=lambda *args, **kwargs: result,
                )
                with patch.dict(sys.modules, winbuild=build):
                    self.assertEqual(runner.units(""), {"check%d" % i: "ok" for i in range(count)})
                    result.returncode = 1
                    with self.assertRaisesRegex(runner.Unmeasured, "rc 1"):
                        runner.units("")
                    with self.assertRaisesRegex(runner.Unmeasured, "rc 1"):
                        runner.units("", planted=True)
                    rows[0] = "U check0 FAIL planted"
                    result.stdout = "\n".join(rows + ["U-count %d" % count])
                    with self.assertRaisesRegex(runner.Unmeasured, "rc 1"):
                        runner.units("")
                    self.assertEqual(runner.units("", planted=True)["check0"], "FAIL planted")


if __name__ == "__main__":
    unittest.main()
