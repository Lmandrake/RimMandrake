"""Offline checks for the quiet staging and production timelines of Ignition."""
import json
from pathlib import Path
import sys
import threading
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE / "scenes"), str(HERE.parent / "Utils"), str(HERE.parent / "rimflow")]

import live_plan
import range_live
import range_scenes as adapter
from scene_range import layout
from scene_names import _plan_stage


class FakeSession:
    def __init__(self):
        self._aliases = {}
        self.stages = []
        self.tick = 0
        self.pawns = {}
        self.hostiles = set()

    def stage(self, station=None, cast=None, things=None, terrain=None):
        plan = _plan_stage(self, cast, things, terrain, station)
        self.stages.append((station, plan))
        for kind, alias, many, cells, _ in plan:
            if kind == "pawn":
                self._aliases[alias] = alias
                self.pawns[alias] = cells[0]
        return {}

    def _look(self, tool, **args):
        if tool == "jawa/pen_pin":
            return {"success": True, "pawns": [
                {"pawn": alias, "x": cells[0][0], "z": cells[0][1], "job": "Wait"}
                for _, plan in self.stages for kind, alias, _, cells, _ in plan if kind == "pawn"]}
        if tool == "jawa/map_commit":
            return {"success": True}
        if tool == "jawa/stop_job":
            self.assert_known_pawn(args["pawnId"])
            return {"success": True, "beforeJob": "Wait", "afterJob": None}
        if tool == "jawa/list_factions":
            return {"success": True, "factions": [
                {"defName": "Insect", "hostile": True}, {"defName": "Pirate", "hostile": True}]}
        if tool == "jawa/get_defs":
            return {"success": True, "defs": [
                {"defName": "Insect", "fields": {"humanlikeFaction": False}},
                {"defName": "Pirate", "fields": {"humanlikeFaction": True}}]}
        if tool == "jawa/set_pawn_faction":
            self.assert_known_pawn(args["pawn"])
            if args["faction"] != "Pirate":
                raise AssertionError(args)
            self.hostiles.add(args["pawn"])
            return {"success": True}
        if tool == "jawa/list_pawns":
            return {"success": True, "pawns": [{"id": pawn} for pawn in self.hostiles]}
        raise AssertionError(tool)

    def assert_known_pawn(self, alias):
        if alias not in self.pawns:
            raise AssertionError(alias)

    def read(self, alias, path):
        from types import SimpleNamespace
        if path != "positionInt":
            raise AssertionError(path)
        return SimpleNamespace(state="ok", v=self.pawns[alias])

    def run(self, until, limit):
        self.tick += until


class RangeTests(unittest.TestCase):
    def test_manifest_covers_plan(self):
        spec = range_live.config(ROOT, "Ignition")
        plan = live_plan.parse((ROOT / "design/concepts/Ignition/version/live_plan.md").read_text())
        self.assertEqual({s["name"]: s["bars"] for s in plan["scenarios"]},
                         {s["name"]: s["bars"] for s in spec["scenes"]})

    def test_every_staged_member_fits_and_defers_active_sources(self):
        spec = range_live.config(ROOT, "Ignition")
        for bay in layout(spec["scenes"]):
            with self.subTest(bay=bay["name"]):
                session = FakeSession()
                state = json.loads(json.dumps(adapter.stage(session, bay)))
                self.assertEqual(0, session.tick)
                x, z, w, h = bay["rect"]
                self.assertEqual(len(state["members"]), len(session.stages))
                for station, plan in session.stages:
                    a, b, c, d = station
                    self.assertTrue(x < a and z < b and a + c < x + w and b + d < z + h)
                    for kind, alias, many, cells, data in plan:
                        if kind == "thing":
                            self.assertFalse(adapter.starts_activity(data["thing"]), alias)
                        if kind == "pawn":
                            self.assertNotEqual("hostile", data.get("faction"), alias)
                if bay["name"] in {"dn_fire_edge", "dn_steady_front", "dn_steady_works", "dn_red_sun"}:
                    self.assertTrue(any(m["acts"] for m in state["members"].values()))

    def test_ignitions_and_cover_hostility_are_acts_on_the_saved_cast(self):
        for name in (*adapter.SCENARIOS, "sc_settings"):
            with self.subTest(scene=name):
                session = FakeSession()
                staged = adapter.stage(session, {"name": name, "rect": [5, 5, *adapter.bay_size(name)]})
                staged = json.loads(json.dumps(staged, sort_keys=True))
                saved_pawns = dict(session.pawns)
                self.assertFalse(session.hostiles)
                count = len(session.stages)
                adapter._activate(session, adapter.members_of(name), staged["members"])
                self.assertEqual(saved_pawns, session.pawns)
                self.assertEqual(0, session.tick)
                self.assertEqual(
                    {pawn["alias"] for m in staged["members"].values() for pawn in m["pawns"] if pawn["hostile"]},
                    session.hostiles)
                for station, plan in session.stages[count:]:
                    self.assertIsNone(station)
                    self.assertTrue(all(kind == "thing" and adapter.starts_activity(data["thing"])
                                        for kind, _, _, _, data in plan))
                if name == "dn_fire_edge":
                    origin = staged["members"]["fire_edge"]["origin"]
                    fires = [(alias, cells) for _, plan in session.stages[count:]
                             for _, alias, _, cells, data in plan if data["thing"] == "Fire"]
                    self.assertEqual([("fire_edge_spentfire", [(origin[0]+32, origin[1]+14),
                                                               (origin[0]+32, origin[1]+15)]),
                                      ("fire_edge_freefire", [(origin[0]+4, origin[1]+36)])], fires)

    def test_missing_blast_capture_and_invalid_opportunity_are_unmeasured(self):
        rows = [{"id": "r", "verdict": "PASS", "text": "the measured smoke drifted"}]
        capture = "shot.smoke_show"
        result = adapter._reading(rows, {capture: {"state": "unread", "v": None, "detail": "camera timed out"}},
                                  capture=capture)
        self.assertEqual("UNMEASURED", result["value"])
        self.assertIn("camera timed out", result["evidence"]["cause"])
        bad = adapter._reading([dict(rows[0], verdict="INVALID")], {})
        self.assertEqual("UNMEASURED", bad["value"])
        self.assertEqual([rows[0]["text"]], bad["evidence"]["cause"])

    def test_replay_uses_saved_origins_and_a_shared_clock(self):
        from types import SimpleNamespace
        import common as K

        calls = []
        lock = threading.Lock()

        def member(name, waits):
            def read(s, rd):
                for advance in waits:
                    K.play(s, advance)
                    with lock:
                        calls.append((name, s.real.tick, rd.at((1, 2))))
            return SimpleNamespace(SCENE="sc_" + name, read_trial=read)

        first, second = member("first", (3, 4)), member("second", (2, 6))
        state = {"first": {"origin": [5, 6], "aliases": [], "acts": []},
                 "second": {"origin": [50, 60], "aliases": [], "acts": []}}
        session = FakeSession()
        got, _ = adapter.play_members(session, [first, second], state)
        self.assertEqual([], session.stages)
        self.assertEqual([None, None], [result[2] for result in got.values()])
        self.assertEqual([("second", 2, (51, 62)), ("first", 3, (6, 8)),
                          ("first", 7, (6, 8)), ("second", 8, (51, 62))], calls)


class RetiredSmokeCounterTests(unittest.TestCase):
    ASSEMBLY = "RimMandrakeExplosiveKnockback"

    def setUp(self):
        import hashlib
        from types import SimpleNamespace
        from scene_world import RealWorld
        import common as K
        import sc_each_effect_once as effects

        self.scene = effects
        dll = HERE.parent / "ExplosiveKnockback/Assemblies" / (self.ASSEMBLY + ".dll")
        self.identity = {"mvid": "7a788885-4549-4662-bf0d-9d139cba775a",
                         "sha256": hashlib.sha256(dll.read_bytes()).hexdigest(), "file_holds_loaded": True}
        self.session = SimpleNamespace(_release=True, W=RealWorld(),
                                       build={"dlls": {self.ASSEMBLY: self.identity}})
        self.raw = K.unread(f"error: step 'smokeInWindow': no field 'smokeInWindow' on {effects.SHOW}; it has: lastShakeTick")
        self.reader = K.Reader(self.session)
        self.reader.put("t2.ek_smoke", self.raw)

    def observe(self):
        self.scene.observe_ek_smoke(self.reader, self.raw)
        observations = dict(self.scene.GOOD, **self.reader.r)
        rows = self.scene.decide(observations)
        self.assertEqual(self.reader.r["diag.t2.ek_smoke"], self.raw)
        return next(row for row in rows if row["id"] == "one_blast_smoke")["verdict"]

    def test_retired_counter_with_proven_loaded_provider(self):
        self.assertEqual(self.observe(), "PASS")
        self.assertIsNone(self.reader.r["t2.ek_smoke"]["v"])
        proof = self.reader.r["diag.t2.ek_smoke_proof"]["v"]
        self.assertEqual(proof["assembly"]["sha256"], self.identity["sha256"])
        self.assertTrue(proof["checks"]["G_CODE_GONE"]["pass"])
        self.assertTrue(proof["checks"]["G_PLANTED_VANILLA_SMOKE"]["pass"])
        self.assertTrue(proof["checks"]["G_DEFS_GONE"]["pass"])
        self.assertTrue(proof["checks"]["G_ART_GONE"]["pass"])

    def test_retired_counter_without_ek_identity(self):
        self.session.build["dlls"].clear()
        self.assertEqual(self.observe(), "UNMEASURED")
        self.assertIn(self.ASSEMBLY, self.reader.r["t2.ek_smoke"]["detail"])

    def test_retired_counter_with_the_wrong_loaded_dll_sha(self):
        self.identity["sha256"] = "f" * 64
        self.assertEqual(self.observe(), "UNMEASURED")
        self.assertIn("DLL SHA-256 does not match", self.reader.r["t2.ek_smoke"]["detail"])

    def test_retired_counter_proof_still_needs_live_ignition_smoke(self):
        self.reader.put("t2.material", {"state": "ok", "v": 0, "detail": ""})
        self.assertEqual(self.observe(), "FAIL")

    def test_retired_counter_with_a_planted_smoke_emitter(self):
        from unittest.mock import patch

        guard = self.scene._load_handoff_guard()
        sources = guard.show_source()
        original = sources["RM_KnockbackShow.cs"]
        sources["RM_KnockbackShow.cs"] = original + "\nFleckMaker.ThrowSmoke(pos, map, 1f);"
        with patch.object(guard, "show_source", return_value=sources):
            with patch.object(self.scene, "_load_handoff_guard", return_value=guard):
                self.assertEqual(self.observe(), "UNMEASURED")
        proof = self.reader.r["diag.t2.ek_smoke_proof"]["v"]
        self.assertFalse(proof["checks"]["G_CODE_GONE"]["pass"])
        self.assertIn("vanilla smoke emitter", proof["checks"]["G_CODE_GONE"]["observed"])


if __name__ == "__main__":
    unittest.main()
