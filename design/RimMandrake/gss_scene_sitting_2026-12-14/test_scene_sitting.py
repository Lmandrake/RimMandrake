"""Offline regressions for the scene sitting tools."""
import io
import json
from pathlib import Path
import runpy
import sys
import subprocess
import tempfile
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

    def _drive(self, extra, calls):
        """Run stage_keeper.main over a driver that makes `calls` [(tool, kwargs)] on a RimBridge; -> the events list."""
        events = []

        class Bridge:
            def ticks(self, n):
                events.append("tick")

            def call(self, tool, **kw):
                events.append("%s %s" % (tool, kw.get("cmd", "")))

        def driver():
            bridge = Bridge()
            for tool, kw in calls:
                bridge.call(tool, **kw)
            return 0

        core = SimpleNamespace(_BridgeBase=Bridge, SuiteBridge=Bridge, Bridge=Bridge)
        client = SimpleNamespace(RimBridge=Bridge)
        args = ["keeper", "--name", "scene"] + extra + ["--", "driver.py"]
        with patch.dict(sys.modules, validation_core=core, rimbridge_client=client), patch.object(sys, "argv", args):
            import stage_keeper
            with patch.object(stage_keeper, "_load", return_value=SimpleNamespace(main=driver)), \
                    patch.object(stage_keeper, "keep", side_effect=lambda b, tag, name, rect: events.append(tag)):
                stage_keeper.STATE.update(started=False, done=[])
                self.assertEqual(stage_keeper.main(), 0)
        return events

    def test_start_when_waits_for_the_nth_call_that_holds_the_text(self):
        probe = "jawa/mod_settings_fields"
        calls = [(probe, {"cmd": "link:1,2"}), (probe, {"cmd": "cut:1,2"}), (probe, {"cmd": "link:3,1"}), (probe, {"cmd": "link:3,2"})]
        events = self._drive(["--start-when", probe + "|link:|2"], calls)
        self.assertEqual(events, [probe + " link:1,2", probe + " cut:1,2", "START", probe + " link:3,1", probe + " link:3,2", "AFTER"])
        # planted: a call of another tool, or a command without the text, never counts
        events = self._drive(["--start-when", probe + "|link:|1"], [("other/tool", {"cmd": "link:1"}), (probe, {"cmd": "cut:1"}),
                                                                     (probe, {"cmd": "link:2"})])
        self.assertEqual(events.index("START"), 2)

    def test_trace_prints_calls_and_keeps_nothing(self):
        probe = "jawa/mod_settings_fields"
        events = self._drive(["--trace", probe], [(probe, {"cmd": "link:1,2"}), (probe, {"cmd": "cut:1,2"})])
        self.assertNotIn("START", events)
        self.assertNotIn("AFTER", events)
        traces = [line for line in self.output.getvalue().splitlines() if line.startswith("TRACE ")]
        self.assertEqual(len(traces), 2)
        self.assertRegex(traces[0], r"^TRACE 1 .*link:1,2")
        self.assertRegex(traces[1], r"^TRACE 2 .*cut:1,2")

    def test_the_camera_is_framed_on_the_scene_rect_before_the_keeper_is_saved(self):
        """The save keeps the camera of the moment it is written; a frame after the save leaves the saved camera where the
        driver left it, so a contract's rect read it EMPTY (Steve1, 2026-12-15: camera (121, 115), rect [12, 163, 66, 40])."""
        with tempfile.TemporaryDirectory() as d:
            sk = self._keeper_module(d)
            for rect, contract, want in (([1, 2, 3, 4], None, {"x": 1, "z": 2, "width": 3, "height": 4}),
                                         (None, {"rect": [12, 163, 66, 40]}, {"x": 12, "z": 163, "width": 66, "height": 40})):
                B, calls = self._keeper_bridge(d, [{"def": "Human", "isPlayer": True}], "")
                framed = []
                orig = B.call

                def call(tool, _o=orig, **kw):
                    if tool == "rimworld/frame_cell_rect":
                        framed.append({k: kw[k] for k in ("x", "z", "width", "height")})
                    return _o(tool, **kw)
                B.call = call
                with patch.object(sk.KC, "contract_for", return_value=("lamp", contract)), \
                        patch.object(sk, "time", SimpleNamespace(time=__import__("time").time, sleep=lambda s: None)):
                    sk.keep(B, "START", "GSS_SITTING_9_yard_lamp", rect)
                self.assertIn("rimworld/frame_cell_rect", calls)
                self.assertLess(calls.index("rimworld/frame_cell_rect"), calls.index("rimworld/save_game"), calls)
                self.assertEqual(framed[0], want)

    def _keeper_bridge(self, saves_dir, pawns, save_text):
        calls = []

        class B:
            def call(self, tool, **kw):
                calls.append(tool)
                if tool == "jawa/list_pawns":
                    return {"pawns": pawns}
                if tool == "rimworld/save_game":
                    Path(saves_dir, kw["saveName"] + ".rws").write_text(save_text, encoding="utf-8")
                    return {"success": True}
                return {"success": True}
        return B(), calls

    def _keeper_module(self, saves_dir):
        sys.path.insert(0, str(HERE.parents[2] / "src" / "RimMandrake" / "Utils"))
        import keeper_check
        core = SimpleNamespace(_BridgeBase=object, SuiteBridge=object, Bridge=object, SAVES=saves_dir,
                               _wait_saved=lambda name: True)
        with patch.dict(sys.modules, validation_core=core):
            sys.modules.pop("stage_keeper", None)
            import stage_keeper
        stage_keeper.VC = core
        self.enterContext(patch.object(stage_keeper, "_shot", return_value="shot"))
        self.enterContext(patch.object(keeper_check, "wait_written", return_value=True))
        return stage_keeper

    def test_start_keeper_waits_until_the_scene_has_placed_its_cast(self):
        with tempfile.TemporaryDirectory() as d:
            sk = self._keeper_module(d)
            B, calls = self._keeper_bridge(d, [], "")
            self.assertIs(sk.keep(B, "START", "GSS_SITTING_9_yard_lamp", None), False)
            self.assertNotIn("rimworld/save_game", calls)
            self.assertIn("KEEPER_WAIT", self.output.getvalue())

    def test_a_dirty_start_keeper_is_renamed_aside_and_not_retried(self):
        insect = ('<thing Class="Pawn"><def>Megaspider</def><id>S1</id><pos>(5, 0, 5)</pos><faction>Faction_2</faction>'
                  '<healthTracker><healthState>Mobile</healthState></healthTracker></thing>')
        colonist = ('<thing Class="Pawn"><def>Human</def><id>H1</id><pos>(50, 0, 50)</pos><faction>Faction_1</faction>'
                    '<healthTracker><healthState>Mobile</healthState></healthTracker></thing>')
        text = ('<savegame><game><currentMapIndex>0</currentMapIndex><world><factionManager><allFactions>'
                '<li><def>PlayerColony</def><loadID>1</loadID></li><li><def>Insect</def><loadID>2</loadID><relations>'
                '<li><other>Faction_1</other><kind>Hostile</kind></li></relations></li></allFactions></factionManager>'
                '</world><maps><li><uniqueID>0</uniqueID><mapInfo><size>(120, 1, 120)</size></mapInfo>'
                '<rememberedCameraPos><rootPos>(50.5, 26, 50.5)</rootPos><rootSize>18</rootSize></rememberedCameraPos>'
                '<things>%s</things></li></maps></game></savegame>' % (colonist + insect))
        with tempfile.TemporaryDirectory() as d:
            sk = self._keeper_module(d)
            B, calls = self._keeper_bridge(d, [{"def": "Human", "isPlayer": True}], text)
            self.assertIsNone(sk.keep(B, "START", "GSS_SITTING_9_yard_lamp", None))
            self.assertFalse(Path(d, "GSS_SITTING_9_yard_lamp.rws").exists())
            self.assertTrue(Path(d, "REFUSED_DIRTY_GSS_SITTING_9_yard_lamp.rws").exists())
            self.assertEqual(sk.STATE["done"][-1]["check"], "DIRTY")
            self.assertNotIn("shot", sk.STATE["done"][-1])

    def test_timeout_records_the_verb_and_continues_with_next_save(self):
        import sweep_saves as sweep
        loaded = (0, "SECONDS: load 1 total 1 s", 1)
        paused = (0, "RESULT first: PASS in 1 s\nSTOPPED PAUSED after step 1 of 2", 1)
        done = (0, "RESULT last: PASS in 1 s\nALL STEPS DONE", 1)
        for verb, before in (("load", []), ("run", [loaded]), ("next", [loaded, paused])):
            with self.subTest(verb=verb), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "rows"
                replies = before + [subprocess.TimeoutExpired([verb], 7200), loaded, done]
                with patch.object(sweep, "sh", side_effect=replies):
                    sweep.main(["--game", "fake", "--out", str(path), "slow", "good"])
                slow, good = map(json.loads, path.read_text().splitlines())
                self.assertIn(verb, slow["failure"])
                self.assertIn("7200", slow["failure"])
                self.assertEqual(len(slow["steps"]), int(verb == "next"))
                self.assertEqual(good["save"], "good")
                self.assertIsNone(good["failure"])

    def test_census_requires_a_thing_in_either_station_rect(self):
        import walk_rect_census as census
        with tempfile.TemporaryDirectory() as tmp, patch.object(census, "VER", tmp), \
                patch.object(census, "brief_key", return_value={"bay": (20, 20, 1, 1)}):
            station = {"name": "bay", "rect": [10, 10, 1, 1]}
            (Path(tmp) / "walk_stage.json").write_text(json.dumps({"stations": [station]}))
            save = Path(tmp) / "map.rws"
            for cell, expected in ((30, 2), (10, 0), (20, 0)):
                save.write_text(f"<def>Rock</def><id>1</id><map>0</map><pos>({cell}, 0, {cell})</pos>")
                self.assertEqual(census.main([save]), expected)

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
