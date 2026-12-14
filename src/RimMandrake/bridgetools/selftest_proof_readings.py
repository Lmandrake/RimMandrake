"""Offline regression checks for the live proofs' readings and exit verdicts."""
import contextlib
from tempfile import TemporaryDirectory
import io
import json
import os
import subprocess
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Utils"))
import proof_exit
import rimbridge_client as rb
import await_lifecycle


def disconnect(*_args, **_kwargs):
    raise rb.RimBridgeTransportError("offline test: peer closed the socket")


class Readings(unittest.TestCase):
    def run_proof(self, name, reply, args=()):
        bridge = SimpleNamespace(call=lambda tool, params, **kw: reply(tool, params))
        output = io.StringIO()
        with patch.object(sys, "argv", [name, *args]), patch.object(proof_exit, "connect", return_value=bridge), \
                patch.object(await_lifecycle, "await_lifecycle", return_value=SimpleNamespace(ok=True, last={})), \
                contextlib.redirect_stdout(output):
            try:
                runpy.run_path(str(HERE / (name + ".py")), run_name="__main__")
            except SystemExit as ex:
                return ex.code, output.getvalue()
        self.fail("the proof did not return an exit verdict")

    def assert_unmeasured(self, result):
        code, output = result
        self.assertEqual(code, 2, output)
        self.assertIn("UNMEASURED", output)

    def test_live_disconnect(self):
        def reply(tool, _):
            if tool == "jawa/map_info":
                return {"success": True}
            if tool == "jawa/companion_handshake":
                return {"game": {"programState": "Entry"}}
            if tool == "rimworld/start_debug_game_ready":
                return {"success": True}
            if tool == "jawa/time_clock":
                return {"paused": True}
            disconnect()
        for suffix in ("firstcoat", "floor", "god_deltas", "proxy_storage", "status_thoughts", "worn_glow"):
            with self.subTest(proof=suffix):
                self.assert_unmeasured(self.run_proof("prove_deepfire_" + suffix, reply))
        with TemporaryDirectory() as scratch:
            for name, args in (("prove_thing_tick_timing", ()),
                               ("prove_three_tools", ("--only", "receipt", "--out", scratch)),
                               ("prove_true_tool_outcomes", ()), ("prove_wreck_reads", ())):
                with self.subTest(proof=name):
                    self.assert_unmeasured(self.run_proof(name, reply, args))

    def test_child_disconnect_after_connect(self):
        script = """
import runpy
import sys
from types import SimpleNamespace
sys.path[:0] = sys.argv[1:3]
import await_lifecycle
import proof_exit
import rimbridge_client as rb

def disconnect(tool, params):
    assert tool == "jawa/health", tool
    raise rb.RimBridgeTransportError("offline test: connected peer closed the socket")

proof_exit.connect = lambda **kw: SimpleNamespace(call=disconnect)
await_lifecycle.await_lifecycle = lambda *a, **kw: SimpleNamespace(ok=True, last={})
path = sys.argv[3]
sys.argv = [path]
runpy.run_path(path, run_name="__main__")
"""
        command = [sys.executable, "-c", script, str(HERE), str(HERE.parent / "Utils"),
                   str(HERE / "prove_deepfire_floor.py")]
        with TemporaryDirectory() as scratch:
            result = subprocess.run(command, cwd=scratch, capture_output=True, text=True, timeout=30,
                                    env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assert_unmeasured((result.returncode, result.stdout + result.stderr))

    def test_firstcoat_missing_wall_report(self):
        labels = ["spawn art normal", "coat thing", "destroy thing", "spawn art legendary", "spawn wall",
                  "remove coats"]
        def reply(tool, params):
            if tool == "jawa/health":
                return {"log": {"state": "emitting"}}
            if tool == "jawa/drain_log":
                return {"totalInBuffer": 0, "messages": []}
            if tool == "rimworld/list_debug_action_children":
                return {"children": [{"label": "FirstCoat: " + label, "path": label} for label in labels]}
            self.assertEqual(tool, "rimworld/execute_debug_action")
            if params["path"] == "spawn wall":
                return {"effects": {"logs": []}}
            return {"effects": {"logs": [{"message": "[DeepfireFirstCoat] " + json.dumps({"quality": "Normal"})}]}}
        self.assert_unmeasured(self.run_proof("prove_deepfire_firstcoat", reply))

    def test_scene_missing_baseline_tick(self):
        def reply(tool, _):
            if tool == "jawa/pawn_get":
                return {"pawns": [{"faction": "PlayerColony", "kindDef": "Colonist", "thingId": "Human1"}]}
            if tool == "jawa/map_info":
                disconnect()
            if tool == "jawa/scene_slice":
                return {"success": False, "refused": "bind"}
            return {"success": True}
        with patch("time.sleep"), patch("os.makedirs"):
            self.assert_unmeasured(self.run_proof("prove_scene_tick_wiring", reply))

    def test_nulltex_unread_installation(self):
        import nulltex_probe as probe
        bridge = SimpleNamespace(connect=lambda: None, call=lambda tool, _: (
            {"mapBiome": "TemperateForest"} if tool == "jawa/map_info" else {"error": "probe reply unavailable"}))
        with patch.object(rb, "RimBridge", return_value=bridge), patch.object(rb, "resolve_endpoint", return_value=("host", 1, "token")), \
                patch.object(Path, "write_text"):
            for clause in ("A1", "A2", "world", "selftest"):
                with self.subTest(clause=clause):
                    self.assertEqual(probe.live(clause), 2)

    def test_sea_settings_restored_on_second_set_refusal(self):
        writes = []
        def reply(tool, params):
            if tool == "jawa/map_info":
                return {"mapId": 1, "tile": 100, "mapBiome": "TemperateForest"}
            if tool in ("jawa/set_current_map", "jawa/world_tile_set", "jawa/world_commit"):
                return {"success": True}
            self.assertEqual(tool, "jawa/mod_settings_field")
            if params["action"] == "get":
                return {"success": True, "value": params["field"] == "requireGravEngine"}
            change = (params["field"], params["value"].lower())
            writes.append(change)
            return {"success": change != ("seaFloorBandsEnabled", "true")}
        self.assert_unmeasured(self.run_proof("prove_sea_dive_floor", reply))
        self.assertIn(("requireGravEngine", "true"), writes)

    def test_stage_pawns_inside_ring(self):
        from prove_stage_ops import plan
        _, _, pawns = plan(10, 20)
        self.assertEqual(len(set(pawns)), 10)
        self.assertTrue(all(10 < x < 29 and 20 < z < 39 for x, z in pawns), pawns)

    def test_overlay_reads_each_cell(self):
        from prove_terrain_overlays_cleared import judge_pair
        control = {"cellsFailedVerify": 3, "errors": [{"temp": "ShallowFloodwater"}, {"temp": "ThinIce"},
                                                      {"foundation": "Substructure"}]}
        fixed = {"success": True, "cellsFailedVerify": 0}
        self.assertEqual(judge_pair(control, fixed, "Soil:7,4,1,1;Gravel:8,4,2,1", (7, 4))[0], 1)
        self.assertEqual(judge_pair(control, fixed, "Soil:7,4,1,1", (7, 4))[0], 2)
        self.assertEqual(judge_pair(control, fixed, "Soil:7,4,3,1", (7, 4))[0], 0)

    def test_calm_muffalo_calibration(self):
        for planted in (False, True):
            def reply(tool, params):
                if tool == "jawa/map_info":
                    return {"sizeX": 60, "sizeZ": 50}
                if tool == "jawa/spawn_pawn":
                    return {"success": True, "pawns": [{"id": "Muffalo1"}]}
                if tool == "jawa/pawn_mental":
                    calm.update(hostile=True, mentalState="Manhunter")
                    return {"started": True}
                if tool == "jawa/list_pawns":
                    return {"pawns": [dict(calm)]}
                return {"success": True}
            calm = {"id": "Muffalo1", "hostile": False, "factionHostile": False}
            if planted:
                calm["mentalState"] = "Wander_Sad"
            code, output = self.run_proof("prove_list_pawns_hostile_mad", reply)
            self.assertEqual(code, int(planted), output)

    def test_colony_hold_does_not_include_station(self):
        from selftest_stage_colony_holds import Game
        import colony_holds as C
        for planted in (False, True):
            game = Game([{"id": "c1"}])
            def reply(tool, params):
                if tool == "jawa/map_info":
                    return {"sizeX": 60, "sizeZ": 50}
                if tool in ("rimworld/load_game_ready", "rimworld/spawn_thing"):
                    return {"success": True}
                if tool == C.PAINT and params.get("clearAreaFirst") and planted:
                    params = dict(params, ops="0,0,60,50")
                result = game(tool, **params)
                if tool == C.PAINT:
                    result["trueCountNow"] = len(game.areas[params["area"]])
                    result["setCount"] = result["requested"] = sum(
                        w * h for _, _, w, h in (map(int, r.split(",")) for r in params["ops"].split(";")))
                return result
            code, output = self.run_proof("prove_colony_holds", reply)
            self.assertEqual(code, int(planted), output)

    def test_tap_certificate_identity_change(self):
        import prove_tap_certificate as tap
        session = SimpleNamespace(DRIVER="offline", open_session=lambda **kw: None, end_session=lambda _: None)
        world = SimpleNamespace(call=lambda tool, **kw: {
            "effectiveProfile": "test", "game": {"programState": "Playing"}, "success": True})
        before = {"companion": "A", "modlist": "fixed", "inventory": {}}
        after = dict(before, companion="B")
        r5 = {"row": "R5", "verdict": "PASS", "detail": "observed"}
        with TemporaryDirectory() as directory, contextlib.ExitStack() as stack:
            result = Path(directory) / "result.json"
            stack.enter_context(patch.dict(sys.modules, prove_run_until=session,
                                           canonical_saves=SimpleNamespace(read=lambda _: ([], []))))
            for attr, replacement in {
                "connect": lambda _: world, "plan_check": lambda _: [], "fixtures": lambda _: [],
                "make_stage": lambda *_: {}, "reference": lambda *_: ({}, r5, set()),
                "four_rows": lambda *_: [], "source_sha": lambda: None
            }.items():
                stack.enter_context(patch.object(tap, attr, replacement))
            stack.enter_context(patch.object(tap, "LOG", str(Path(directory) / "log.txt")))
            for attr, replacement in {"RESULT": str(result), "key_of": lambda i: i["companion"],
                                      "make": lambda *_a, **_kw: {}, "audit": lambda _: (0, "ok")}.items():
                stack.enter_context(patch.object(tap.K, attr, replacement))
            stack.enter_context(patch.object(tap.K, "read_identity", side_effect=[before, before, after]))
            self.assertEqual(tap.main([]), 2)
            self.assertFalse(result.exists())

    def test_rescue_refusal_requires_reason(self):
        import prove_ordered_rescue as rescue
        for planted in (False, True):
            def call(tool, **args):
                if tool == "jawa/companion_handshake":
                    return {"effectiveProfile": "test", "game": {"programState": "Playing"}}
                if tool == "jawa/map_info":
                    return {"sizeX": 60, "sizeZ": 50}
                if tool == "jawa/list_things":
                    return {"things": [{"id": "Bed1", "x": 20, "z": 25}]}
                if tool == "jawa/pawn_force_incapacitate":
                    return {"downedAfter": True}
                if tool == "jawa/read_paths":
                    return {"values": [{"v": "LayDown"}]}
                if tool == "jawa/order":
                    return {"success": True, "given": False,
                            "reason": None if planted and args["target"] == "rC" else "refused by giver"}
                if tool == "jawa/session":
                    return {"force": {"Human1": {"entries": [{"used": n} for n in (3, 3, 4)]}}}
                if tool == "jawa/spawn_pawn":
                    return {"id": "Hostile1"}
                if tool == "jawa/motive":
                    return {"success": False, "refused": "NO_LORD"}
                return {"success": True}

            tend = {"success": True, "given": True, "started": True, "job": "TendPatient#1",
                    "via": "WorkGiverDef:" + rescue.GIVER, "levelUsed": 3}
            node = dict(tend, job="Wait#2", via=rescue.NODE)
            raw = dict(tend, job="Goto#3", via="raw", levelUsed=4)

            def trace(st, _):
                replies = [tend] if st["run"] == 1 else [node, raw]
                rows = [{"rec": "job_start", "alias": "rA", "job": r["job"],
                         "giver": r["via"] if r["via"] != "raw" else "ThinkNode_QueuedJob"} for r in replies]
                return rows + [{"rec": "job_end", "alias": "rA", "job": tend["job"], "cond": "Succeeded"}]

            replies = iter([{"run": 1, "acts": [{"reply": tend}]},
                            {"run": 2, "acts": [{"reply": node}, {"reply": raw}]}])
            runner = SimpleNamespace(DRIVER="offline", open_session=lambda **kw: None, end_session=lambda _: None,
                                     tick=lambda: 1, read=lambda _: [{"state": "ok", "v": 12}],
                                     req=lambda x: x, at_tick=lambda x: x, run=lambda *a, **kw: next(replies))
            world = SimpleNamespace(call=call, read_trace=trace)
            cols = [("Human1", 20, 20), ("Human2", 21, 20), ("Human3", 24, 20)]
            with patch.object(rescue, "colonists", return_value=cols), contextlib.redirect_stdout(io.StringIO()) as out:
                code = rescue.run(world, runner, SimpleNamespace(read=lambda _: ([], [])))
            self.assertEqual(code, int(planted), out.getvalue())

    def test_flowworks_unread_setting_never_written(self):
        def reply(tool, params):
            if tool == "jawa/flowworks_engine_state":
                return {"success": True}
            if tool == "jawa/map_info":
                return {"sizeX": 250, "sizeZ": 250}
            if tool == "jawa/flowworks_excavation_rect":
                return {"success": True, "cellsScanned": 900, "rows": [
                    {"x": x, "z": z, "d": 0, "dl": 0, "isSource": False}
                    for x in range(110, 140) for z in range(110, 140)]}
            if tool == "jawa/mod_settings_field":
                self.assertEqual(params["action"], "get", "the proof wrote a setting it could not restore")
                return {"success": False, "error": "unreadable"}
            return {"success": False}
        self.assert_unmeasured(self.run_proof("prove_flowworks_pulse", reply))


if __name__ == "__main__":
    unittest.main()
