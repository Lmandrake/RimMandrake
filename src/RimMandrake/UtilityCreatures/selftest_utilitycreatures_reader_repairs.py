#!/usr/bin/env python3
"""Offline regressions for felling reservations, per-cell readout and the season scene's handler."""
import re
import unittest
from pathlib import Path
from unittest.mock import patch

import validation

SOURCE = Path(__file__).resolve().parent / "Source"


class ReaderRepairs(unittest.TestCase):
    def test_reserved_nearer_tree_does_not_end_search(self):
        text = (SOURCE / "RM_JobGivers.cs").read_text()
        clearing = text.split("if (rec.Kind == RM_CommandKind.ClearTrees)", 1)[1].split(
            "if (rec.Kind == RM_CommandKind.DigPit)", 1
        )[0]
        blocked = re.search(r"if \(!pawn.CanReserve\(tree\)\)\s*\{([^}]+)\}", clearing)
        self.assertIsNotNone(blocked)
        self.assertIn("continue;", blocked[1], "a reserved oak must leave the farther oak eligible")
        self.assertNotIn("return null;", blocked[1])
        self.assertIn("NotifyInterrupted(RM_GiveUpReason.TreesReserved)", clearing)

    def test_readout_appends_only_when_drawing(self):
        text = (SOURCE / "UtilityCreaturesMod.cs").read_text()
        readout = text.split("class RM_Patch_MouseoverCellSign", 1)[1]
        self.assertNotIn("CachedTerrainString(__instance) =", readout,
                         "the second soil cell can inherit the first cell's sign through the cache")
        self.assertIn("instruction.LoadsField(CachedTerrainString)", readout)
        self.assertIn("OpCodes.Call, AppendCellSignMethod", readout)
        self.assertIn('line + " · " + sign', readout)

    def test_whole_season_stages_undrafted_handler(self):
        drafted, handling = set(), set()
        colonists = [{"id": "HomeColonist"}]
        trained = set()

        def call(_bridge, tool, **kwargs):
            if tool == "jawa/set_draft" and kwargs["drafted"]:
                drafted.add(kwargs["pawnId"])
            elif tool == "jawa/set_work_priority" and kwargs["workType"] == "Handling" and kwargs["priority"] > 0:
                handling.add(kwargs["pawnId"])
            return {}

        def spawn(_bridge, kind, _x, _z):
            return {"sid": kind}

        def capable(_bridge, _x, _z, skill):
            self.assertEqual(skill, "Animals")
            trained.add("YardHandler")
            colonists.append({"id": "YardHandler"})
            return {"sid": "YardHandler"}

        class Staged(Exception):
            pass

        def advance(_bridge, _ticks):
            self.assertEqual(drafted, {"HomeColonist"})
            self.assertEqual((handling & trained) - drafted, {"YardHandler"})
            raise Staged

        with patch.multiple(validation, _call=call, _spawn=spawn, _capable_colonist=capable,
                            _colonists=lambda _: colonists, _advance=advance, _map_centre=lambda _: (40, 40, "Soil"),
                            _clear_site=lambda *_: {}, _trees=lambda *_: None, _settings_reset=lambda *_: None):
            with self.assertRaises(Staged):
                validation.sc_whole_season(validation.Scene("sc_whole_season", object()))


if __name__ == "__main__":
    unittest.main()
