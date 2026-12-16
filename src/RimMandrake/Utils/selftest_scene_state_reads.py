#!/usr/bin/env python3
"""Scene state shares its own status reading; fake recorded replies only, no live game."""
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


class StateReads(unittest.TestCase):
    def session(self, stamps=()):
        world = scene_fake.FakeWorld()
        session = scene.Session(world, "ArchSmall", "archmagi.b", "b")
        session.bridge = world.connect("b")
        session.pid = world.game.pid
        world.game.env[scene.GAME_STATE] = json.dumps(
            {"pid": session.pid, "stamps": stamps, "session": {"id": session.id}})
        return world, session

    def test_scene_state_reads_status_once(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, RM_SITE_WATCH_DIR=tmp):
            for paused in (True, False):
                stamps = [scene.EXPLORED] if paused else []
                world, session = self.session(stamps)
                world.game.status.update(paused=paused, tick=17)
                state = session.state
                self.assertEqual((state.paused, state.tick, state.last_run, state.open_act, state.stamps,
                                  state.trace, state.live_run), (paused, 17, None, None, stamps, None, None))
                self.assertEqual(state.receipt.game["tick_before"], 17)
                self.assertEqual(state.receipt.game["tick_after"], 17)
                calls = [tool for tool, _ in world.game.log if tool == "rimbridge/get_bridge_status"]
                self.assertEqual(len(calls), 1)
                self.assertEqual(state.receipt.hands["rimbridge/get_bridge_status"], 1)

    def test_scene_state_is_fresh_on_each_request(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, RM_SITE_WATCH_DIR=tmp):
            world, session = self.session()
            world.game.status.update(paused=True, tick=17)
            first = session.state
            world.game.status.update(paused=False, tick=91)
            second = session.state
            self.assertEqual((first.paused, first.tick, second.paused, second.tick), (True, 17, False, 91))


def t_scene_state_reads_status_once():
    StateReads().test_scene_state_reads_status_once()


def t_scene_state_is_fresh_on_each_request():
    StateReads().test_scene_state_is_fresh_on_each_request()


def main():
    suite = unittest.TestSuite(unittest.FunctionTestCase(test) for test in
                               (t_scene_state_reads_status_once, t_scene_state_is_fresh_on_each_request))
    return not unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(main())
