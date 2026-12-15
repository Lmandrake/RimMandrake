"""Regression tests for the DirectSun geometry study, clean baseline and Release patch inclusion."""
import contextlib
import io
import math
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

import selftest_directsun_band_and_length_decide as band
import selftest_planet_fixed_sun as planet

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "design/concepts/DirectSun/version/evidence/drawn_shade_geometry.py"


class DirectSunOffline(unittest.TestCase):
    def test_pinned_sweep(self):
        study = runpy.run_path(str(STUDY))
        # At 14 degrees the pin must be about four cells long. Comparing the
        # unit grid direction with itself would still give zero angular error.
        with patch.dict(study["pinned_sweep"].__globals__, angle_between=lambda v, d: math.hypot(*v)):
            measured, _ = study["pinned_sweep"]()[14, 0]
        self.assertAlmostEqual(measured, 4.01, places=2)
        readings = study["pinned_sweep"]()
        self.assertEqual(len(readings), 89 * 72)
        for elevation in range(1, 90):
            length = min(15, max(0.25, 1 / math.tan(math.radians(elevation))))
            for bearing in range(0, 360, 5):
                angle, measured = readings[elevation, bearing]
                self.assertAlmostEqual(measured, length)
                self.assertAlmostEqual(angle, 0, places=5)

    def test_failed_length_baseline_stops_before_plants(self):
        for rc, message in [(1, "Traceback: child crashed"), (0, "FAIL shipped case")]:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as tmp:
                output = io.StringIO()
                runs = [(rc, message, False)] + [(1, "FAIL C_no_condition_lengthens", False)] * len(band.LENGTH_PLANTS)
                with patch.object(band, "_copy_root", return_value=tmp), patch.object(band, "_copy"), \
                        patch.object(band, "_read", return_value=band.ANCHOR), patch.object(band, "_write"), \
                        patch.object(band, "_run", side_effect=runs), \
                        patch.object(band, "_apply") as plant, contextlib.redirect_stdout(output):
                    result = band.main(["--only", "length"])
                self.assertEqual(result, 1)
                plant.assert_not_called()
                self.assertIn(message, output.getvalue())
                self.assertNotIn("PASS clean copy", output.getvalue())

    def test_release_glow_patch(self):
        project = Path(planet.CSPROJ)
        entry = '<Compile Include="RM_TidalSunGlowPatch.cs" />'
        source = project.read_text(encoding="utf-8")
        self.assertIn(entry, source)
        with tempfile.TemporaryDirectory() as tmp:
            staged = Path(tmp) / project.name
            for value in ("0", "1"):
                group = f"""</ItemGroup><ItemGroup Condition="'1' == '{value}'">{entry}</ItemGroup><ItemGroup>"""
                staged.write_text(source.replace(entry, group, 1), encoding="utf-8")
                with patch.object(planet, "CSPROJ", str(staged)):
                    failures = planet.check(planet.load())
                if value == "0":
                    self.assertTrue(any("4 csproj" in f and "RM_TidalSunGlowPatch.cs" in f for f in failures), failures)
                else:
                    self.assertEqual(failures, [])


if __name__ == "__main__":
    unittest.main()
