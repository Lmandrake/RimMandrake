"""A walk with a refused station sign must not be saved as a complete build."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import walk_build
import reviewmap


class WalkBridge:
    def __init__(self, placement):
        self.placement = placement
        self.flight = False
        self.wounds = []
        self.blasts = 0
        self.saved = False

    def ticks(self, count):
        if count == 5:
            self.flight = False
            self.wounds = [{"def": "Bruise", "severity": 3}]

    def call(self, tool, **args):
        if tool == "jawa/map_info":
            return {"mapBiome": "AridShrubland", "sizeX": 250, "sizeZ": 250}
        if tool == "rimworld/spawn_thing":
            return {"thingId": "Thing_shell"}
        if tool == "jawa/spawn_pawn":
            self.wounds = []
            return {"pawns": [{"id": "colonist"}]}
        if tool == "jawa/pawn_get":
            return {"pawns": [{"hediffs": self.wounds}]}
        if tool == "jawa/damage":
            self.blasts += 1
            self.flight = self.blasts > 2
        if tool == "jawa/list_things":
            if args.get("defName") == walk_build.FLYER and self.flight:
                return {"things": [{"id": "flyer"}]}
            if args.get("rect") in ("17,19,11,11", "36,12,25,25"):
                return {"things": [{"defName": walk_build.SCAR}]}
        if tool == "jawa/read_paths":
            return {"values": [{"state": "ok", "v": {"x": 88, "z": 24}}]}
        if tool == "jawa/review_sign" and args["action"] == "place":
            return self.placement
        if tool == "rimworld/save_game":
            self.saved = True
        return {"success": True}


class WalkBuildSignsTest(unittest.TestCase):
    def test_incomplete_placement_refuses_before_save_or_record(self):
        for placement in (
            {"success": False, "count": 6, "refused": ["SIGN T1 -> could not place"]},
            {"success": True, "count": 6, "refused": []},
            {"success": True, "count": 7, "refused": []},
        ):
            with self.subTest(placement=placement), tempfile.TemporaryDirectory() as out:
                bridge = WalkBridge(placement)
                labels = SimpleNamespace(label_cells=Mock(return_value={}), sign_name=lambda name, label: name,
                                         record=Mock(return_value={}))
                modules = {"look_changed_labels": labels, "stage_review": SimpleNamespace(daylight=Mock())}
                with patch.dict(sys.modules, modules), patch.object(reviewmap, "LiveBridge", return_value=bridge), \
                        patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "ready")), \
                        patch("builtins.print"):
                    result = walk_build.main([out])
                complete = placement["count"] == 7
                self.assertEqual(result, 0 if complete else 1)
                self.assertEqual(bridge.saved, complete)
                self.assertEqual(labels.record.called, complete)
                report = json.loads((Path(out) / "walk_build.json").read_text())
                self.assertEqual(len(report["stations"]), 7)
                self.assertIn({"signs": {key: placement[key] for key in ("count", "refused")}}, report["steps"])


if __name__ == "__main__":
    unittest.main()
