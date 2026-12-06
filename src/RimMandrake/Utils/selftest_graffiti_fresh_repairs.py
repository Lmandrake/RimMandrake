#!/usr/bin/env python3
"""Offline regressions for the Graffiti fresh-reader repairs.

The Verse-dependent cases check the production source wiring. The site
preflight case runs the real Python entry point with a stub bridge.
"""
import importlib.util
import re
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from graffiti_src_read import find_method, strip_comments

MOD = Path(__file__).resolve().parent.parent / "Graffiti"
SOURCE = MOD / "Source"
SPEC = importlib.util.spec_from_file_location("graffiti_northstar_site", MOD / "northstar_site.py")
SITE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SITE)


def method(file, name):
    sources = {file: strip_comments((SOURCE / file).read_text(encoding="utf-8-sig"))}
    return find_method(sources, name)[0][2]


class FreshRepairTests(unittest.TestCase):
    def test_same_def_repaint_restarts_weather(self):
        make = method("Filth_Mark.cs", "MakeMark")
        self.assertIn("if (repaint) mark.MadeAfresh();", make)
        fresh = method("Filth_Mark.cs", "MadeAfresh")
        self.assertIn("placedTick = Find.TickManager.TicksGame;", fresh)
        self.assertIn("weatherStep = WeatherStepNow(out _);", fresh)
        self.assertLess(make.index("mark.MadeAfresh()"), make.index("MapMeshDirty"))

    def test_crossed_out_mark_is_rejected_before_mess_cooldown(self):
        reads = method("GraffitiSocial.cs", "Reads")
        gate = re.search(r"if \(!RM_GraffitiKernel\.StillSpeaks\(m\.defaced, own\)\) return false;", reads)
        self.assertIsNotNone(gate)
        self.assertLess(gate.start(), reads.index("MessDue"))
        self.assertLess(gate.start(), reads.index("GraffitiTemperament.Give"))

    def test_temperament_cache_clears_across_games(self):
        file = "GraffitiTemperament.cs"
        self.assertIn("cache.Clear();", method(file, "ResetCache"))
        for hook in ("StartedNewGame", "LoadedGame"):
            with self.subTest(hook=hook):
                self.assertIn("GraffitiTemperament.ResetCache();", method(file, hook))

    def test_confrontation_continuously_checks_painters_current_cell(self):
        file = "JobDrivers_AnswerMark.cs"
        source = (SOURCE / file).read_text(encoding="utf-8-sig")
        confront = source.split("class JobDriver_ConfrontPainter", 1)[1]
        self.assertRegex(confront, r"this\.FailOn\(\(\) => [^;]*!Painter\.Position\.InAllowedArea\(pawn\)")
        self.assertLess(confront.index("!Painter.Position.InAllowedArea(pawn)"),
                        confront.index("GotoInteractablePosition"))

    def test_map_timeout_does_not_skip_remaining_preflight_checks(self):
        bridge = Mock()
        bridge.call.side_effect = TimeoutError("map read timed out")
        with patch.object(SITE, "site") as site:
            site.dlc_status.side_effect = ValueError("DLC unavailable")
            site.read_settings.return_value = {"socialEnabled": False}
            site.weather_lock.side_effect = ValueError("weather unavailable")
            bad = SITE.preflight(bridge)
        self.assertEqual([line.split(":", 1)[0] for line in bad],
                         ["map_size", "dlc_status", "settings_defaults", "weather"])
        self.assertIn("map read timed out", bad[0])


if __name__ == "__main__":
    unittest.main()
