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


if __name__ == "__main__":
    unittest.main()
