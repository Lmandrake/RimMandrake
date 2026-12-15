"""Exercise retakes offline with a map already open."""
import json
import runpy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


class KeeperLoad(unittest.TestCase):
    def test_missing_keeper_stops_before_touching_open_map(self):
        script = Path(__file__).with_name("ls_retake.py")
        calls = []

        def bridge(command, **kwargs):
            tool = command[command.index("--call") + 1]
            calls.append(tool)
            reply = {"success": True, "mapId": 42}
            if tool == "rimworld/load_game_ready":
                reply = {"success": False, "message": "Save not found"}
            return SimpleNamespace(stdout=json.dumps(reply), stderr="", returncode=0)

        shot = Mock(return_value={"path": "open-map.png"})
        with patch.dict(sys.modules, {"shotsettle": SimpleNamespace(settled_shot=shot)}), \
                patch.object(sys, "path", sys.path.copy()), \
                patch.object(sys, "argv", [str(script), "missing", "retake.png"]), \
                patch("subprocess.run", side_effect=bridge), patch("shutil.copy") as copy, \
                self.assertRaises(SystemExit) as stopped:
            runpy.run_path(str(script))
        self.assertNotIn(stopped.exception.code, (None, 0))
        self.assertIn("Save not found", str(stopped.exception))
        self.assertEqual(calls, ["rimworld/load_game_ready"])
        shot.assert_not_called()
        copy.assert_not_called()


if __name__ == "__main__":
    unittest.main()
