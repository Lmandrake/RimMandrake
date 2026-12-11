#!/usr/bin/env python3
"""Guard against a false green when the retired-class check loses the census entry for the old walk save."""

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

import selftest_retired_classes_load as check

CLASS = "RM_MapComponent_ThresholdSmokeColumn"
REFORMATTED_CENSUS = f'[(\n    "EnvironmentalHazards", "class {CLASS}", "Ignition")]'
SHIM = """
class RM_RetiredMapComponent : MapComponent {}
[HarmonyPatch(typeof(BackCompatibility), nameof(BackCompatibility.GetBackCompatibleType))]
{ "RimMandrake.Pyrelands.MapComponent_RM_FoamPath", typeof(RM_RetiredMapComponent) },
{ "RimMandrake.Pyrelands.MapComponent_RM_SmokeWeather", typeof(RM_RetiredMapComponent) },
"""


class RetiredClassesCensusTests(unittest.TestCase):
    def run_check(self, census, shim):
        output = io.StringIO()
        with patch.object(check, "CENSUS", Mock(**{"read_text.return_value": census})), \
             patch.object(check, "SHIM", Mock(**{"read_text.return_value": shim})), \
             redirect_stdout(output):
            return check.main(), output.getvalue()

    def test_reformatted_census_requires_mapping(self):
        code, output = self.run_check(REFORMATTED_CENSUS, SHIM)
        self.assertEqual(code, 1, output)
        self.assertIn(f"unmapped: ['RimMandrake.EnvironmentalHazards.{CLASS}']", output)

    def test_reformatted_census_passes_with_mapping(self):
        shim = SHIM + f'{{ "RimMandrake.EnvironmentalHazards.{CLASS}", typeof(RM_RetiredMapComponent) }},'
        code, output = self.run_check(REFORMATTED_CENSUS, shim)
        self.assertEqual(code, 0, output)

    def test_empty_census_is_unmeasured_even_with_outside_mappings(self):
        code, output = self.run_check("STANDS_DOWN = []", SHIM)
        self.assertEqual(code, 2, output)


if __name__ == "__main__":
    unittest.main()
