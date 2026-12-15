"""An unmeasured ember probe must exit 2 so callers can distinguish it from a measured failure."""
import io
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

import selftest_ember_moves_smoothly as probe


class EmberProbeExit(unittest.TestCase):
    def check_unmeasured(self, reason, plant=False):
        kernel = Path(probe.HERE) / "Source" / "Kernel"
        diagnostic = io.StringIO()
        with redirect_stderr(diagnostic), self.assertRaises(SystemExit) as caught:
            probe.run_probe(str(kernel), 1, 144, 300, 24, plant)
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("UNMEASURED: " + reason, diagnostic.getvalue())

    def test_build_or_run_failed(self):
        with patch.object(probe.selftest_game_methods, "run", return_value=False):
            self.check_unmeasured("the probe did not build or run")

    def test_no_embers(self):
        with patch.object(probe.selftest_game_methods, "run", return_value=True):
            self.check_unmeasured("the probe drew no ember")

    def test_plant_does_not_apply(self):
        with patch.object(probe, "PLANT", [("missing plant target", "")]):
            self.check_unmeasured("the plant does not apply", plant=True)


if __name__ == "__main__":
    unittest.main()
