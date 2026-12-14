"""A failed crossed scene must give the live settings back before disconnecting."""
import runpy
import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


class PlantedCleanupTest(unittest.TestCase):
    def test_failed_crossed_scene_reverts_settings(self):
        shipped = {"shadeHopEnabled": True, "sunPathingEnabled": True}
        settings = shipped.copy()
        session = object()
        failure = RuntimeError("scene failed after switching off shade hop")

        def write(context, **values):
            settings.update(values)

        def scene(context):
            scenes.set_rows(context, shadeHopEnabled=False)
            self.assertEqual(settings, dict.fromkeys(shipped, False))
            raise failure

        def call(active_session, endpoint, **params):
            self.assertIs(active_session, session)
            self.assertEqual((endpoint, params), ("jawa/mod_settings_field", {"action": "revert"}))
            settings.update(shipped)

        scenes = SimpleNamespace(
            suite=SimpleNamespace(chains=[("scene_settings_each_off", scene)]),
            bind=lambda context: None,
            map_tiles=lambda active_session: [(0, 10), (1, 20)],
            set_rows=write,
            call=call,
        )
        modules = {
            "live_direct_sun_scenes": scenes,
            "modcheck": SimpleNamespace(TestContext=lambda active_session: object()),
            "northstar_driver.session": SimpleNamespace(
                FastSession=lambda **kwargs: nullcontext(session)
            ),
        }
        with patch.dict(sys.modules, modules), patch.object(sys, "path", sys.path[:]):
            main = runpy.run_path(str(Path(__file__).with_name("planted.py")))["main"]
            with self.assertRaises(RuntimeError) as raised:
                main(["planted.py", "scene_settings_each_off",
                      "cross:shadeHopEnabled+sunPathingEnabled"])

        self.assertIs(raised.exception, failure)
        self.assertIs(scenes.set_rows, write)
        self.assertEqual(settings, shipped)


if __name__ == "__main__":
    unittest.main()
