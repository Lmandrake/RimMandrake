"""Exercise screenshot copying without opening a game or contacting the bridge."""
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


class ScreenshotCopy(unittest.TestCase):
    def test_game_path_on_windows_and_wsl(self):
        script = Path(__file__).with_name("ds_observer.py")
        game_path = r"D:\RimWorld\Screenshots\sitting.png"
        session = SimpleNamespace(_look=lambda *args, **kwargs: {})

        def rehearse(args):
            scene.read_chain(None, session, {"chain": "scene_test"})
            return 0

        client = SimpleNamespace(WSL=False)
        modules = {
            "rimbridge_client": client,
            "range_live": SimpleNamespace(main=rehearse),
            "shotsettle": SimpleNamespace(settled_shot=lambda *args: {"path": game_path}),
        }
        for wsl, expected in [(False, game_path), (True, "/mnt/d/RimWorld/Screenshots/sitting.png")]:
            with self.subTest(wsl=wsl), tempfile.TemporaryDirectory() as out:
                client.WSL = wsl
                scene = Mock()
                scene.read_chain.return_value = {}
                modules["scene_modcheck"] = scene
                with patch.dict(sys.modules, modules), patch.object(sys, "path", sys.path.copy()), \
                        patch.object(sys, "argv", [str(script), "test", "1", out]), \
                        patch("shutil.copy") as copy, self.assertRaises(SystemExit) as exit_info:
                    runpy.run_path(str(script))
                self.assertEqual(exit_info.exception.code, 0)
                copy.assert_called_once_with(expected, Path(out) / "scene_test_END_STATE_play_zoom.png")


    def test_keeper_waits_until_the_cast_stands_on_the_current_map(self):
        script = Path(__file__).with_name("ds_observer.py")
        pawns = {"rows": []}
        saved = []

        def look(tool, **kw):
            if tool == "jawa/list_pawns":
                return {"pawns": pawns["rows"]}
            if tool == "rimworld/save_game":
                saved.append((kw["saveName"], len(pawns["rows"])))
            return {}
        bridge = SimpleNamespace(s=SimpleNamespace(_look=look))
        scene = Mock()
        scene.RangeBridge.advance.return_value = {"executed": 10}

        def chain(*args, **kwargs):
            scene.RangeBridge._route(bridge, "jawa/set_terrain_batch", {"ops": "5,5"})
            scene.RangeBridge.advance(bridge, 10)          # terrain only: no colonist yet, nothing is saved
            scene.RangeBridge.advance(bridge, 10)          # no placing call since: not even asked again
            pawns["rows"] = [{"def": "Human", "isPlayer": True}]
            scene.RangeBridge._route(bridge, "jawa/spawn_pawn", {"x": 5, "z": 5})
            scene.RangeBridge.advance(bridge, 10)          # the cast stands: the keeper is taken
            return {}
        scene.read_chain.side_effect = chain

        def rehearse(args):
            scene.read_chain(None, bridge.s, {"chain": "scene_test"})
            return 0
        modules = {"rimbridge_client": SimpleNamespace(WSL=False, READ_ONLY_PREFIXES=("get_", "list_"),
                                                       READ_ONLY_TOOLS=()),
                   "range_live": SimpleNamespace(main=rehearse), "scene_modcheck": scene,
                   "shotsettle": SimpleNamespace(settled_shot=lambda *args: {"path": "x.png"})}
        with tempfile.TemporaryDirectory() as out, patch.dict(sys.modules, modules), \
                patch.object(sys, "path", sys.path.copy()), patch.object(sys, "argv", [str(script), "ds_x", "1", out]), \
                patch("shutil.copy"), self.assertRaises(SystemExit):
            runpy.run_path(str(script))
        self.assertEqual(saved, [("SITTING_DirectSun_1_ds_x_test", 1)])   # saved once, with its cast on the map


if __name__ == "__main__":
    unittest.main()
