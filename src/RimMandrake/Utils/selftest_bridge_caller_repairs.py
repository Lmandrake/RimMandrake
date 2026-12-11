#!/usr/bin/env python3
"""Offline regressions for the blind read of the bridge timeout callers."""
import argparse
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "modcheck"))
sys.path.insert(0, str(HERE / "perf"))

import rimbridge_client as rc
import game_paths


class Repairs(unittest.TestCase):
    def setUp(self):
        output = io.StringIO()
        output.reconfigure = lambda **kw: None
        self.enterContext(contextlib.redirect_stdout(output))

    def bridge(self, call):
        self.enterContext(patch.object(rc, "resolve_endpoint", return_value=("host", 1, "token")))
        self.enterContext(patch.object(rc, "RimBridge", return_value=contextlib.nullcontext(SimpleNamespace(call=call))))

    def test_flyers(self):
        from art import flyer_tier_three_state_read as m
        cleanup = []

        def call(tool, p, **kw):
            if tool == "rimbridge/get_bridge_status":
                return {"state": {"paused": True}}
            if tool == "rimworld/get_game_info":
                return {"ticksGame": 10}
            if tool == "jawa/map_info":
                return {"sizeX": 100, "sizeZ": 100}
            if tool == "jawa/spawn_pawn":
                return {"success": True, "pawns": [{"id": p["kindDef"] + "1"}]}
            if tool == "jawa/pawn_flight":
                raise TimeoutError("read lost")
            cleanup.append((tool, p))
            return {"success": True, "destroyedAfter": True}

        self.bridge(call)
        self.assertEqual(m.main([]), 2)
        self.assertEqual(cleanup, [("jawa/pawn_force_incapacitate", {"pawn": m.KINDS[0] + "1", "action": "vanish"})])

    def test_ikee(self):
        import ikee_swap as m
        calls = []

        def call(tool, params, **kw):
            calls.append(tool)
            if params.get("pawn") == m.OLD:
                raise TimeoutError("lookup lost")
            return {"state": "Playing", "packageIds": ["core"], "pawns": [{"id": m.YEKU}]}

        with tempfile.TemporaryDirectory() as d:
            Path(d, "input.rws").write_text("save")
            swap = m.Swap(True, SimpleNamespace(call=call), save="input", saves_dir=d, backups=d)
            with self.assertRaises(m.Stop):
                swap.run()
        self.assertNotIn("jawa/spawn_pawn", calls)

    def test_live_site(self):
        import live_site as m
        calls = []

        def call(tool, p):
            calls.append(tool)
            return {"mapBiome": "A", "tile": 1} if tool == "jawa/map_info" else {"success": False}

        with patch.object(m, "connect", return_value=contextlib.nullcontext(SimpleNamespace(call=call))), patch.object(m, "wait_ready", return_value=False):
            self.assertEqual(m.biome_site(argparse.Namespace(biome="B", not_biome=[], max_ticks=120000,
                                                             temperature=None, budget=1)), 2)
        self.assertEqual(calls, ["jawa/map_info", "jawa/time_clock"])

    def test_pipe(self):
        from northstar_driver import pipecheck as m
        reply = [{"cell": 1}, {"cell": 2}]
        serial = SimpleNamespace(rb=SimpleNamespace(looks_read_only=lambda _: True), call_many=lambda _: reply)
        pipe = SimpleNamespace(call_many=lambda _: reply[:1])
        self.assertEqual(m.check(serial, pipe, [("get", {}), ("get", {})])["status"], "FAIL")

    def test_pretick(self):
        import mappretick_window as m

        def call(tool, p, **kw):
            if tool == "jawa/running_mods":
                return {"count": 350, "packageIds": list(m.DLCS)}
            if tool == "rimworld/get_game_info":
                return next(clock_reads)
            if tool == "jawa/set_current_map":
                return {"loadedMaps": [{"mapId": 1}]}
            if tool == "jawa/map_info":
                return {"mapId": 1, "sizeX": 325, "sizeZ": 325, "tile": m.TILE, "mapBiome": m.BIOME}
            if tool == "jawa/health_profile":
                return {"success": True, "profile": {"methods": [{"method": m.PRETICK, "calls": 2, "maxUs": 1000}]}}
            return {}

        clock_reads = iter([{"mapCount": 1}, {}, {"ticksGame": 120000}])
        self.bridge(call)
        self.enterContext(patch.object(m.time, "sleep"))
        self.enterContext(patch.object(m, "quiet_stage", return_value=SimpleNamespace(receipt=lambda: {"controls": []}, restore=lambda: None)))
        self.assertEqual(m.main([]), 1)

    def test_deluge(self):
        import sheetrain_deluge_window as m
        methods = [{"method": name, "calls": 3, "maxUs": 1000} for name in m.JUDGED[:-1]]
        methods.append({"method": m.K + ":PocketRain", "calls": 3})
        self.assertEqual(m.verdict({"methods": methods}, 2000, m.DLCS + (m.FLOWWORKS,), 325, 0, 1)[:2], (1, "BLIND"))

    def test_spore(self):
        import spore_emitter_window as m
        self.bridge(lambda *a, **kw: {})
        self.enterContext(patch.object(m, "count", side_effect=[{m.EMITTERS[0]: 0}, {m.EMITTERS[0]: 3}]))
        self.enterContext(patch.object(m, "place", return_value=3))
        window = self.enterContext(patch.object(m, "window", return_value={"verdict": [0, "REFUTED", ""]}))
        self.assertEqual(m.main(["--place", "5"]), 1)
        window.assert_not_called()

    def test_vitals(self):
        import test_vitals_tier_makeup as m
        with patch.object(m, "_live_ids", side_effect=ConnectionRefusedError):
            self.assertEqual(m.main([]), 2)

    def test_preflight(self):
        import preflight_bridge as m
        with patch.object(m, "intended", return_value=(["full"], "requested")), patch.object(m, "active_ids", return_value=["minimal"]):
            self.assertEqual(m.c_modsconfig({"live": True}).status, "NOTE")
            self.assertEqual(m.c_modsconfig({"live": False}).status, "FAIL")

    def test_repaint(self):
        from remake import repaint_stamp as m
        from modcheck import reviewmap
        save_keeper = reviewmap.save_keeper
        self.enterContext(patch.object(reviewmap, "save_keeper",
                                       side_effect=lambda *a, **kw: save_keeper(*a, **kw, wait_s=0, sleep=lambda _: None)))
        with tempfile.TemporaryDirectory() as d, patch.object(game_paths, "SAVES", d):
            current = Path(d, "copy.rws")
            current.write_text("original")

            def call(tool, params):
                if tool == "rimworld/save_game":
                    current.write_text("wrong slot written")
                    return {"success": True}
                return dict(success=True, tilesCount=m.EXPECT_TILES, biomeSkipped=0, applied=m.EXPECT_TILES,
                            mismatched=0, checkedRows=m.EXPECT_TILES, offenderCount=0, count=m.EXPECT_LABELS)

            with self.assertRaises(m.Stop):
                m.run(SimpleNamespace(call=call), True, {"stamp": "stamp", "scald": "scald"}, [], "copy")

    def test_scene(self):
        from scenes import scenelib as m
        scene = m.Scene("test")
        scene.debt = "owed"
        scene.clear = lambda: {"success": True}
        scene.things = lambda: {"success": False}
        with patch.object(m.wrapup_debt, "paid") as paid:
            scene.teardown()
            paid.assert_not_called()
        self.assertEqual(scene.debt, "owed")

    def test_archmagi(self):
        from testq import archmagi_phases as m
        with patch.dict(sys.modules, {"game_instance": None}), patch.dict(os.environ, {}, clear=True), patch.object(
                m.subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=1)):
            self.assertEqual(m.cmd_status(), 2)

    def test_stage6(self):
        from testq import stage6_site as m
        self.bridge(lambda tool, p: {"mapBiome": "X"} if tool == "jawa/map_info" else {"success": False})
        self.assertEqual(m.main(["--biome", "X"]), 2)

    def test_tickburst(self):
        import tickburst_bench as m
        state = {"runs": [{"config": "lines", "arm": "R", "trial": 0, "complete": True, "unmeasured": "timeout"}]}
        self.assertEqual(m.owed_trials(state, ["lines"], ["R"], 1), [("lines", "R", 0)])


if __name__ == "__main__":
    unittest.main()
