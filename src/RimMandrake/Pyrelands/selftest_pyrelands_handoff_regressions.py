#!/usr/bin/env python3
"""Offline regression checks for the Ignition handoff repair."""
from pathlib import Path
import unittest

import ignition_handoff_live as live

SRC = Path(__file__).resolve().parent / "Source"


class HandoffRegressions(unittest.TestCase):
    def test_polluted_probe_uses_the_live_fertility_cap(self):
        source = (SRC / "PyrelandsAshField.cs").read_text()
        probe = source.split("public static string ProbeCell", 1)[1].split("public static string ProbeRect", 1)[0]
        self.assertIn("EffectiveFertilityCap(m, c)", probe)
        self.assertIn("EffectiveFertilityCap(___map, loc)", source)

    def test_quickgrass_upwind_survives_ember_grass_downwind(self):
        source = (SRC / "PyrelandsFireFront.cs").read_text()
        candidates = source.split("private List<IntVec3> CollectUpwindEdgeCandidates()", 1)[1].split("private bool TryRunRite", 1)[0]
        self.assertIn("candidates.Add(c);", candidates)
        self.assertNotIn("return ember.Count > 0", candidates)

    def test_foreign_map_with_forced_sand_keeps_its_grid(self):
        source = (SRC / "PyrelandsIgnitionBridge.cs").read_text()
        migrate = source.split("public static int MigrateSavedSandGridAsh", 1)[1].split("foreach (IntVec3", 1)[0]
        self.assertIn('if (map.Biome?.defName != "RM_Pyrelands") return 0;', migrate)

    def test_smoke_switch_describes_normal_weather_rolls(self):
        source = (SRC / "RM_PyrelandsMod.cs").read_text()
        self.assertIn("Off: choking smoke is removed from the Pyrelands' normal weather rolls.", source)

    def test_scheduled_front_requires_correct_letter_and_new_downwind_fire(self):
        cell = (5, 20)
        fires = [(5, 20), (6, 20)]
        self.assertTrue(live.front_evidence(cell, cell, 0, fires))
        self.assertFalse(live.front_evidence(cell, None, 0, fires))
        self.assertFalse(live.front_evidence(cell, (7, 20), 0, fires))
        self.assertFalse(live.front_evidence(cell, cell, 0, [cell]))
        self.assertFalse(live.front_evidence(cell, cell, 0, [cell, (4, 20)]))

    def test_weather_smoke_requires_outdoor_harm_and_spares_shelter(self):
        smoke = live.IGN_SMOKE_HEDIFF
        self.assertTrue(live.smoke_evidence({smoke}, set()))
        self.assertFalse(live.smoke_evidence({smoke}, {smoke}))
        self.assertFalse(live.smoke_evidence(set(), {smoke}))
        self.assertFalse(live.smoke_evidence({smoke, live.RETIRED_SMOKE_HEDIFF}, set()))


if __name__ == "__main__":
    unittest.main()
