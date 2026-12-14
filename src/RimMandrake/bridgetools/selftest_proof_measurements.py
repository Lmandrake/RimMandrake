#!/usr/bin/env python3
"""Offline regression checks for proof measurements and instrument failures."""
import contextlib
import importlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch
import types
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Utils"))


class OfflineProofs(unittest.TestCase):
    def script(self, name, args, replies, log, clock=None):
        bridge = types.SimpleNamespace(connect=lambda: None, call=lambda tool, params: replies(tool, params))
        rb = types.SimpleNamespace(resolve_endpoint=lambda: ("fake", 1, "token"), RimBridge=lambda **kw: bridge)
        lifecycle = types.SimpleNamespace(await_lifecycle=lambda *a, **kw: types.SimpleNamespace(ok=True))
        modules = {"rimbridge_client": rb, "game_paths": types.SimpleNamespace(PLAYER_LOG=log),
                   "await_lifecycle": lifecycle}
        output = io.StringIO()
        output.reconfigure = lambda **kw: None
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.dict(sys.modules, modules))
            stack.enter_context(patch.object(sys, "argv", [name, *args]))
            stack.enter_context(contextlib.redirect_stdout(output))
            stack.enter_context(patch("time.sleep"))
            if clock is not None:
                stack.enter_context(patch("time.time", side_effect=clock))
            try:
                runpy.run_path(str(HERE / name), run_name="__main__")
            except SystemExit as exc:
                return exc.code
        return 0

    def test_latency_excludes_tool_refusals(self):
        import bridge_latency as bench

        def call(tool, params):
            if tool == "rimworld/get_cell_info":
                return {"content": [{"text": '{"success": false, "message": "no map"}'}]}
            return {}

        bridge = types.SimpleNamespace(call=call, list_tools=lambda: [])
        result = bench.run(bridge, 1, False, False)
        cell = next(row for row in result["classes"] if row["name"] == "read: get_cell_info")
        self.assertIn("failure", cell)

    def test_quicktest_rejects_failed_tile_updates(self):
        for refused in ("jawa/world_tile_set", "jawa/world_commit"):
            with self.subTest(tool=refused), tempfile.TemporaryDirectory() as tmp:
                output, log = Path(tmp) / "out.json", Path(tmp) / "Player.log"
                log.touch()
                calls = []

                def reply(tool, params):
                    calls.append(tool)
                    if tool == "jawa/map_info":
                        return {"tile": 1, "mapId": 10 + calls.count(tool), "mapBiome": "TemperateForest"}
                    if tool == "jawa/health":
                        return {"log": {"state": "emitting"}}
                    return {"success": tool != refused}

                rc = self.script("prove_biome_quicktest.py", [str(output), "TemperateForest@20"], reply, log)
                self.assertNotEqual(rc, 0)
                self.assertNotIn("rimworld/execute_debug_action", calls)

    def test_terrain_delta_includes_terrain_that_disappears(self):
        for name in ("prove_biome_timelapse.py", "prove_forge_cycle_ticks.py"):
            with self.subTest(script=name), tempfile.TemporaryDirectory() as tmp:
                output, log = Path(tmp) / "out.json", Path(tmp) / "Player.log"
                log.touch()
                map_id = 1
                census = 0

                def reply(tool, params):
                    nonlocal map_id, census
                    if tool == "jawa/map_info":
                        return {"tile": 1, "mapId": map_id, "mapBiome": "RM_TheForge", "sizeX": 2, "sizeZ": 1}
                    if tool == "rimworld/execute_debug_action":
                        map_id += 1
                    if tool == "jawa/get_terrain_batch":
                        census += 1
                        return {"ops": "Sand:0,0;Soil:1,0" if census == 1 else "Soil:0,0,2,1",
                                "ticksGame": 500002}
                    if tool == "jawa/weather_get":
                        return {"ticksGame": 1}
                    if tool == "jawa/list_pawns":
                        return {"pawns": []}
                    if tool == "jawa/health":
                        return {"log": {"state": "emitting"}}
                    return {"success": True}

                args = [str(output), "RM_TheForge", "30", "400000"] if "timelapse" in name else [str(output), "30"]
                self.assertEqual(self.script(name, args, reply, log, [0, 0, 20]), 0)
                self.assertEqual(json.loads(output.read_text())["samples"][0]["terrainDelta"], {"Sand": -1, "Soil": 1})

    def test_burn_refuses_a_stalled_game(self):
        for window in (True, False):
            with self.subTest(force_pause=window), tempfile.TemporaryDirectory() as tmp:
                output, log = Path(tmp) / "out.json", Path(tmp) / "Player.log"
                log.touch()

                def reply(tool, params):
                    return {
                        "jawa/map_info": {"mapId": 1, "mapBiome": "RM_Contagion"},
                        "rimworld/get_ui_state": {"windowsForcePause": window},
                        "jawa/weather_get": {"ticksGame": 1500},
                        "jawa/list_pawns": {"pawns": []},
                        "jawa/health": {"log": {"state": "emitting"}},
                    }.get(tool, {"success": True})

                rc = self.script("prove_contagion_burn.py", [str(output)], reply, log, [0, 0, 20, 421])
                self.assertNotEqual(rc, 0)

    def test_no_drain_restore_failure_blocks_pass(self):
        import prove_level_nodrain as proof

        def call(tool, params):
            if tool == "jawa/mod_settings_field":
                if params["action"] == "get":
                    return {"value": True}
                return {"success": params["value"] == "False"}
            if tool == "jawa/static_call":
                if params["method"] == "ProofDrainGate":
                    return {"result": next(gates)}
                return {"result": "LEVELPERF calls=20 msAvg=1 msMax=2 msPerTick=0.01"
                                  " allocKBAvg=5 allocCalls=20 gcs=0 links=100 moves=20"}
            return {}

        gates = iter(["DRAINGATE gate=True setting=True drainEdge=False sunk=0",
                      "DRAINGATE gate=False setting=False drainEdge=False sunk=0",
                      "DRAINGATE gate=False setting=False drainEdge=False sunk=0"])
        with patch.object(proof, "_map_size", return_value=(325, 325)), patch.object(proof, "put_back_length"):
            rc, line = proof.run(types.SimpleNamespace(call=call))
        self.assertNotEqual(rc, 0, line)


if __name__ == "__main__":
    unittest.main()
