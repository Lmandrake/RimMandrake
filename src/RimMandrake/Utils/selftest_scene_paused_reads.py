#!/usr/bin/env python3
"""Each paused scene operation shares its begin status; fake game only."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scene
import scene_fake


class PausedReads(unittest.TestCase):
    def session(self):
        world = scene_fake.FakeWorld()
        session = scene.Session(world, "ArchSmall", "archmagi.b", "b")
        session.bridge = world.connect("b")
        session.pid = world.game.pid
        world.game.status.update(paused=True, tick=17)
        world.game.env[scene.GAME_STATE] = json.dumps(
            {"pid": session.pid, "stamps": [], "session": {"id": session.id}})
        return world, session

    def test_paused_operations_share_begin_status(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, RM_SITE_WATCH_DIR=tmp):
            for operation in ("stage", "act", "shot"):
                with self.subTest(operation=operation):
                    world, session = self.session()
                    if operation == "stage":
                        result = session.stage(terrain={"ground": {"terrain": "Sand", "rect": (0, 0, 1, 1)}})
                        self.assertEqual(result["ground"].kind, "Sand")
                    elif operation == "act":
                        result = session.act.fire("start", (0, 0, 1, 1))
                        self.assertTrue(result.accepted)
                    else:
                        result = session.shot((0, 0, 1, 1), "fixture")
                        self.assertTrue(result.fresh)
                        self.assertTrue(result.path.endswith("/fixture.png"))
                    status = "rimbridge/get_bridge_status"
                    calls = [tool for tool, _ in world.game.log]
                    if operation == "stage":
                        self.assertEqual(calls.count(status), 1)
                    else:
                        write = "jawa/map_fire" if operation == "act" else "jawa/artboard_capture"
                        observed = [tool for tool in calls if tool in (status, write)]
                        self.assertEqual(observed, [status, write, status])

    def test_next_operation_still_refuses_an_unpaused_game(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, RM_SITE_WATCH_DIR=tmp):
            world, session = self.session()
            session.stage(terrain={"first": {"terrain": "Sand", "rect": (0, 0, 1, 1)}})
            world.game.status["paused"] = False
            before = len(world.game.log)
            with self.assertRaises(scene.Refused) as refused:
                session.stage(terrain={"second": {"terrain": "Sand", "rect": (1, 0, 1, 1)}})
            self.assertEqual(refused.exception.name, "GAME_RUNNING")
            self.assertNotIn("jawa/set_terrain_batch", [tool for tool, _ in world.game.log[before:]])


def t_paused_operations_share_begin_status():
    PausedReads().test_paused_operations_share_begin_status()


def t_next_operation_still_refuses_an_unpaused_game():
    PausedReads().test_next_operation_still_refuses_an_unpaused_game()


def main():
    suite = unittest.TestSuite(unittest.FunctionTestCase(test) for test in
                               (t_paused_operations_share_begin_status, t_next_operation_still_refuses_an_unpaused_game))
    return not unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(main())
