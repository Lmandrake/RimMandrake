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
from scene_range import RangeFault, layout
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
        if tool == "jawa/static_call":
            self.static_calls = getattr(self, "static_calls", []) + [(len(self.stages), args)]
            return {"success": True, "result": "1"}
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
    def test_mech_cast_wait_is_measured_when_pen_pin_skips_it(self):
        from unittest.mock import Mock, call

        for started, x in ((True, 10), (False, 10), (True, 11)):
            with self.subTest(started=started, x=x):
                session = Mock()
                session._aliases = {"mech": "Mech1"}
                responses = {
                    "jawa/pen_pin": {"success": True, "pawns": [],
                                     "skipped": [{"pawn": "Mech1", "reason": "not an animal"}]},
                    "jawa/ordered_job": {"success": True, "afterJobDef": "Wait",
                                         "nowRunningRequested": started},
                    "jawa/list_pawns": {"success": True, "pawns": [{"id": "Mech1", "x": x, "z": 20}]},
                }
                session._look.side_effect = lambda tool, **args: responses[tool]
                cast = [{"alias": "mech", "cell": [10, 20]}]

                if not started:
                    with self.assertRaisesRegex(RangeFault, "did not take Wait: Mech1"):
                        adapter._pin(session, cast)
                elif x != 10:
                    with self.assertRaisesRegex(RangeFault, "did not wait at the saved stations"):
                        adapter._pin(session, cast)
                else:
                    adapter._pin(session, cast)
                orders = [request for request in session._look.call_args_list
                          if request.args[0] == "jawa/ordered_job"]
                self.assertEqual(orders, [call("jawa/ordered_job", pawnId="Mech1", jobDef="Wait", waitTicks=0)])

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

    def test_every_bay_clears_undestroyables_before_its_first_station(self):
        # a plant staged on a SteamGeyser's cell is dropped when the saved range loads (UNKNOWN_THING, 2026-12-14)
        spec = range_live.config(ROOT, "Ignition")
        for bay in layout(spec["scenes"]):
            with self.subTest(bay=bay["name"]):
                session = FakeSession()
                state = adapter.stage(session, bay)
                self.assertEqual([(0, dict(type="RimMandrake.Ignition.RM_CompAirFixture",
                                           method="DespawnUndestroyablesForStage", args="current"))],
                                 session.static_calls)
                self.assertEqual(1, state["undestroyables_cleared"])

    def test_cold_bay_loads_only_its_scenario_and_members(self):
        # An import failure outside the bay's fingerprint must not abort its visit.
        import importlib.util
        from unittest.mock import patch

        spec = importlib.util.spec_from_file_location("cold_adapter", adapter.__file__)
        cold = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cold)
        with patch.object(cold, "_load", wraps=cold._load) as load:
            cold.bay_size("dn_ash_storm")
        self.assertEqual({call.args[0] for call in load.call_args_list}, {"dn_ash_storm", "sc_ash_storm"})

    def test_each_bay_fingerprint_reads_only_its_own_scenes(self):
        # one module for every bay restaged all 13 when any one scene changed (2026-12-15); a bay reads its own files only
        import scene
        spec = range_live.config(ROOT, "Ignition")
        scene_files = lambda paths: {Path(p).stem for p in paths if Path(p).stem.startswith(("sc_", "dn_"))}  # noqa: E731
        for row in spec["scenes"]:
            with self.subTest(bay=row["name"]):
                read, _, unread = scene.scene_imports(str(ROOT / row["module"]), str(ROOT))
                self.assertEqual([], unread)
                own = set(adapter.members_of(row["name"]) and [m.SCENE for m in adapter.members_of(row["name"])])
                if row["name"] != "sc_settings":
                    own.add(row["name"])
                self.assertEqual(own, scene_files(read))
                module = range_live.importlib.util.module_from_spec(
                    range_live.importlib.util.spec_from_file_location("bay_probe_" + row["name"], ROOT / row["module"]))
                module.__spec__.loader.exec_module(module)
                self.assertIs(adapter.stage, module.stage)
                self.assertIs(adapter.read, module.read)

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


class SceneEvidenceTests(unittest.TestCase):
    def test_fan_generator_fits_its_corridor_after_reload(self):
        import sc_fan

        things = sc_fan._things()
        walls = {tuple(spec['at']) for spec in things.values() if spec['thing'] == 'Wall'}
        for name, (_, _, _, powered, _, _) in sc_fan.CORR.items():
            if not powered:
                self.assertNotIn(name + '_cell', things)
                continue
            x, z = things[name + '_cell']['at']
            # A two-cell generator must fit either way around the center cell.
            # Overlap with a divider displaced the generator when the game loaded the saved map.
            self.assertTrue(all((x, row) not in walls for row in (z - 1, z, z + 1)), name)
            footprint = {(x, row) for row in (z - 1, z, z + 1)}
            self.assertNotIn(tuple(things[name + '_fan']['at']), footprint, name)

    def test_fan_detects_gas_immediately_outside_a_sealed_outlet(self):
        from selftest_ignition_scenes import FakeSession, ORIGIN, S, _V
        import common as K
        import sc_fan

        corridor = "tox_on_sealed"
        leak_cell = (ORIGIN[0] + sc_fan.EAST + 1, ORIGIN[1] + sc_fan._mid(corridor))

        class SealedLeak(FakeSession):
            def run(self, until=None, limit=None, **kwargs):
                self.tick += until
                return super().run(until=until, limit=limit, **kwargs)

            def _answer(self, target, path):
                value = super()._answer(target, path)
                if target == "map" and self.tick == self.leak_tick and path == S.mp("gasToxGas", leak_cell):
                    return _V(1)
                return value

        for tick in (600, 1800):
            with self.subTest(tick=tick):
                session = SealedLeak()
                session.tick, session.leak_tick = 0, tick
                reader = K.Reader(session)
                sc_fan.collect(session, reader)
                measured = {key: value for key, value in reader.r.items() if key.startswith(corridor + ".")
                            and (".out" in key)}
                observations = dict(sc_fan.GOOD, **measured)
                self.assert_row(sc_fan, observations, "sealed_no_transfer_tox", "FAIL")

    def test_fire_duty_observes_no_job_then_eating_while_fire_is_live(self):
        import common as K
        import sc_fire_sense as fire_sense
        from types import SimpleNamespace
        from unittest.mock import Mock

        session = Mock()
        def read(_pawn, path):
            poll = session.run.call_count
            if path == 'CurJobDef':
                return SimpleNamespace(state='ok', v='Ingest' if poll == 1 else None, detail='')
            if path == 'needs.food.CurLevelPercentage':
                return SimpleNamespace(state='ok', v=[0.08, 0.08, 0.32, 0.35][min(poll, 3)], detail='')
            return SimpleNamespace(state='error', v=None, detail="null at 'curJob'")

        session.read.side_effect = read
        rd = K.Reader(session)
        rd.map_field = Mock(return_value=K.ok(True))
        fire_sense._watch_fire_duty(session, rd, K.ok(0.08))
        self.assertEqual(rd.r['hungry.ate_before_duty'], K.ok(True))
        rd.map_field.assert_called_once_with('diag.hungry.home_fire', 'fireNow', fire_sense.HOME_FIRE)
        self.assertGreater(rd.r['S1.food']['v'], 0.23)

    def assert_row(self, scene, readings, row_id, expected):
        row = next(row for row in scene.decide(readings) if row["id"] == row_id)
        self.assertEqual(row["verdict"], expected, row["text"])

    def test_storm_reads_unsampled_roof_corner(self):
        from selftest_ignition_scenes import FakeSession, ORIGIN, S, _V
        import common as K
        import sc_ash_storm as storm

        class RoofLeak(FakeSession):
            def _answer(self, target, path):
                if path == S.mp("ashDepth", (ORIGIN[0] + 8, ORIGIN[1] + 9)):
                    return _V(0.4)
                return super()._answer(target, path)

        session = RoofLeak()
        reader = K.Reader(session)
        storm.collect(session, reader)
        self.assert_row(storm, dict(storm.GOOD, **{"S2.roof": reader.r["S2.roof"]}), "roof_clear", "FAIL")

    def test_blast_checks_animal_soot_before_the_blast(self):
        from selftest_ignition_scenes import FakeSession, ORIGIN, S, _V
        import common as K
        import sc_blast as blast

        class DirtyAnimal(FakeSession):
            def _answer(self, target, path):
                cell = tuple(a + b for a, b in zip(ORIGIN, blast.ANIMAL))
                if path == S.mp("pawnSoot", cell):
                    return _V(80000)
                return super()._answer(target, path)

        session = DirtyAnimal()
        reader = K.Reader(session)
        blast.collect(session, reader)
        observations = dict(blast.GOOD, **{"pre.animal.soot": reader.r["pre.animal.soot"]})
        self.assert_row(blast, observations, "staged_soot_clean", "INVALID")

    def test_only_landing_cannot_follow_ember_ignition(self):
        import sc_embers as embers

        ticks = list(embers.GOOD["dry.landtick"])
        ticks[3] = 5100
        self.assert_row(embers, dict(embers.GOOD, **{"dry.landtick": ticks}), "ember_lit_needs_landing", "FAIL")
        counts = list(embers.GOOD["dry.land"])
        counts[3] = 2
        self.assert_row(embers, dict(embers.GOOD, **{"dry.landtick": ticks, "dry.land": counts}),
                        "ember_lit_needs_landing", "PASS")

    def test_water_after_both_fires_are_out_does_not_explain_suppression(self):
        import sc_fire_orders as orders

        observations = dict(orders.GOOD, **{"w2.wa": 0, "w3.wa": 1})
        self.assert_row(orders, observations, "grass_water_suppresses", "FAIL")

    def test_meal_after_fire_duty_does_not_pass(self):
        from selftest_ignition_scenes import FakeSession, S, _V
        import common as K
        import sc_fire_sense as sense

        class MealOrder(FakeSession):
            tick = 0

            def run(self, until=None, **kwargs):
                self.tick += until
                return super().run(until=until, **kwargs)

            def _answer(self, target, path):
                if path == sense.FOOD:
                    return _V(0.85 if self.tick >= 91 else 0.08)
                if path == sense.JOB:
                    if self.tick < 31:
                        return _V("BeatFire" if self.duty_first else "Wait")
                    return _V("Ingest" if self.tick < 106 else "BeatFire")
                if target == "map" and path.startswith(S.mp("fireNow")):
                    return _V(True)
                return super()._answer(target, path)

        for duty_first, expected in ((True, "FAIL"), (False, "PASS")):
            with self.subTest(duty_first=duty_first):
                session = MealOrder()
                session.duty_first = duty_first
                reader = K.Reader(session)
                sense.collect(session, reader)
                keys = ("hungry.ate_before_duty", "t0.food", "S1.food")
                observations = dict(sense.GOOD, **{key: reader.r[key] for key in keys})
                self.assert_row(sense, observations, "ate_before_fire_duty", expected)

    def test_displaced_fire_start_mark_is_not_read(self):
        from selftest_ignition_scenes import FakeSession, _V
        import common as K
        import sc_fire_start_mark as marks

        class DisplacedMark(FakeSession):
            def read_many(self, **kwargs):
                x, z, w, h = kwargs["rect"]
                mx, mz = reader.at((5, 6))
                if x <= mx < x + w and z <= mz < z + h:
                    marker = _V("RM_FireStartMark")
                    marker.of = "thing:RM_FireStartMark101"
                    return [marker]
                return []

            def read(self, target, path):
                return _V("Lit by lightning")

        session = DisplacedMark()
        reader = K.Reader(session)
        marks.stage_trial(session, reader)
        marks._read_mark(session, reader, "L", marks.PATCHES["L"])
        self.assert_row(marks, dict(marks.GOOD, **reader.r), "mark_lightning", "FAIL")

    def test_column_over_offset_station_passes(self):
        from selftest_ignition_scenes import FakeSession, ORIGIN, S, _V
        import common as K
        import sc_fire_weather as weather

        class Column(FakeSession):
            def _answer(self, target, path):
                for field, coordinate in (("columnX", 112.5), ("columnZ", 104.25)):
                    if path == S.mp(field):
                        return _V(coordinate)
                return super()._answer(target, path)

        session = Column()
        reader = K.Reader(session)
        reader.origin = ORIGIN
        weather._sample(session, reader, "hot1", False)
        observations = dict(weather.GOOD, **{key: reader.r[key] for key in ("hot1.colx", "hot1.colz")})
        self.assert_row(weather, observations, "column_coherent", "PASS")

    def test_foam_needs_arrival_and_return_on_the_ordered_cells(self):
        import sc_foam_path_through_fire as foam

        observations = dict(foam.GOOD, **{"S1.pos": (13, 2), "S2.pos": (5, 2)})
        self.assert_row(foam, observations, "reached_and_returned", "FAIL")

    def test_incoming_coordinates_must_name_the_probe_edge_cell(self):
        import sc_incoming_fire_upwind as incoming

        observations = dict(incoming.GOOD, **{"S1.litZ": 94, "S1.warnZ": 94})
        self.assert_row(incoming, observations, "upwind_east_wind", "FAIL")

    def test_waiting_incoming_fire_must_leave_inner_downwind_fuel_unlit(self):
        from selftest_ignition_scenes import FakeSession, ORIGIN, S, _V
        import common as K
        import sc_incoming_fire_upwind as incoming

        class DownwindFire(FakeSession):
            def _answer(self, target, path):
                return _V(310 if path == S.mp("litTick", (ORIGIN[0] + 25, ORIGIN[1] + 10)) else -1)

        session = DownwindFire()
        reader = K.Reader(session)
        incoming.collect(session, reader)
        observations = dict(incoming.GOOD, **{"S1.B.east": reader.r["S1.B.east"]})
        self.assert_row(incoming, observations, "blocked_upwind_waits", "FAIL")

    def test_indoor_idle_shimmer_is_detected(self):
        from selftest_ignition_scenes import FakeSession, ORIGIN, S, _V
        import common as K
        import sc_shimmer as shimmer

        class IdleShimmer(FakeSession):
            def _answer(self, target, path):
                for app in ("idle_stove", "idle_smelter"):
                    x, z = shimmer.CELLS[app]
                    roof_at = (x - 1, z - 1)
                    has_roof = any(spec.get("thing") == "RM_IgnitionFixture_RoofFiveSquare"
                                   and spec.get("at") == roof_at for _, spec in self.specs.values())
                    if path == S.mp("shimmer", (ORIGIN[0] + x, ORIGIN[1] + z)):
                        return _V(0.3 if has_roof else 0.0)
                return super()._answer(target, path)

        session = IdleShimmer()
        reader = K.Reader(session)
        shimmer.collect(session, reader)
        for app in ("idle_stove", "idle_smelter"):
            key = "hot.%s.shimmer" % app
            self.assert_row(shimmer, dict(shimmer.GOOD, **{key: reader.r[key]}), app + "_sharp", "FAIL")

    def test_held_calm_cannot_keep_gust_lean_and_rotate(self):
        import common as K
        import sc_turning_wind as wind

        observations = dict(wind.GOOD, **{"hold_calm.vane.lean": 0.9, "hold_calm.vane.facing": 220.0})
        self.assertEqual(K.verdict_of(wind.decide(observations)), "FAIL")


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
