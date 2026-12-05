#!/usr/bin/env python3
"""Check Ignition's generated live-test state and settings declarations."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import make_test_table as maker

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rimflow"))
from rerun_relation import covers, declarations


class LiveTestState(unittest.TestCase):
    def test_crashed_selftest_leaves_scene_unproven(self):
        scene = "sc_settings"
        crash = subprocess.CompletedProcess(
            [], 1, stdout="", stderr="Traceback (most recent call last):\nImportError: missing module\n"
        )
        table = {"tests": {scene: {"kind": "live_minimal"}}, "bars": [{"decides": [scene]}]}
        with patch.object(maker.subprocess, "run", return_value=crash):
            maker.make(table, *maker.scene_proofs())
        status = table["tests"][scene]["runs_today"]
        self.assertTrue(status["entry_exists"])
        self.assertEqual(status["offline_decision"], "FAIL")
        self.assertFalse(table["bars"][0]["every_decider_runnable_today"])

    def test_settings_declarations_exclude_save_code(self):
        paths = declarations(maker.REPO, "Ignition")["sc_settings"]
        prefix = maker.REL + "Source/Game/"
        self.assertTrue(any(covers(path, prefix + "RM_IgnitionMapComponent.cs") for path in paths))
        self.assertFalse(any(covers(path, prefix + "RM_IgnitionSave.cs") for path in paths))


if __name__ == "__main__":
    unittest.main()
