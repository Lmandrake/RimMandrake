"""Offline regressions for the scene sitting tools."""
import io
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent


class SceneSittingTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(sys, "path", sys.path.copy()))
        self.output = self.enterContext(patch("sys.stdout", new_callable=io.StringIO))

    def test_explicit_start_waits_for_second_destroy_after_setup_tick(self):
        events = []

        class Bridge:
            def ticks(self, n):
                events.append("tick")

            def call(self, tool):
                events.append(tool)

        def driver():
            bridge = Bridge()
            bridge.call("destroy")
            bridge.ticks(1)
            events.append("built")
            bridge.call("destroy")
            return 0

        core = SimpleNamespace(_BridgeBase=Bridge, SuiteBridge=Bridge, Bridge=Bridge)
        client = SimpleNamespace(RimBridge=Bridge)
        args = ["keeper", "--name", "pump", "--start-before", "destroy:2", "--", "driver.py"]
        with patch.dict(sys.modules, validation_core=core, rimbridge_client=client), patch.object(sys, "argv", args):
            import stage_keeper
            with patch.object(stage_keeper, "_load", return_value=SimpleNamespace(main=driver)), \
                    patch.object(stage_keeper, "keep", side_effect=lambda b, tag, name, rect: events.append(tag)):
                self.assertEqual(stage_keeper.main(), 0)
        self.assertEqual(events, ["destroy", "tick", "built", "START", "destroy", "AFTER"])

    def test_failed_load_stops_before_reading_previous_map(self):
        bridge = Mock()
        bridge.call.return_value = {"success": False, "message": "missing save"}
        core = SimpleNamespace(Bridge=lambda: bridge)
        keeper = Mock()
        with patch.dict(sys.modules, validation_core=core, stage_keeper=keeper), \
                patch.object(sys, "argv", ["walk", "missing", "--shots"]), \
                patch("builtins.open", return_value=io.StringIO('{"stations":[{"name":"old","rect":[]}]}')):
            with self.assertRaises(SystemExit) as failed:
                runpy.run_path(str(HERE / "walk_check.py"), run_name="__main__")
        self.assertNotIn(failed.exception.code, (None, 0))
        bridge.call.assert_called_once_with("rimworld/load_game_ready", saveName="missing")
        keeper._shot.assert_not_called()

    def test_fractional_shares_account_for_all_assigned_tokens(self):
        at = "2026-12-14T12:00:00"
        run = dict(at=at, wall_s=60, stage="in_game", tokens=101)
        rows = [dict(at=at, test=name, verdict="PASS") for name in ("sc_a", "sc_b")]

        def ledger(path):
            if path.endswith("run_spend.jsonl"):
                return io.StringIO(json.dumps(run))
            if path.endswith("visit_1/rows.jsonl"):
                return io.StringIO("\n".join(map(json.dumps, rows)))
            return io.StringIO()

        with patch("builtins.open", side_effect=ledger):
            runpy.run_path(str(HERE / "spend_by_scene.py"))
        report = json.loads(self.output.getvalue())
        shares = [scene["attributed_tokens"] for scene in report["scenes"].values()]
        self.assertEqual(shares, [50.5, 50.5])
        self.assertEqual(sum(shares), report["assigned"])


if __name__ == "__main__":
    unittest.main()
