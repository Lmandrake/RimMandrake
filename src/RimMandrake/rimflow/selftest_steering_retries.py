#!/usr/bin/env python3
"""Retry choices and launch inputs follow changed control settings without publishing."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import control as C
import control_settings as S
import codex_lane as CL
import maturation_dispatch as MD


class SteeringRetries(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(prefix="steering-retries-")
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {"RM_CONTROL_DB": str(Path(self.tmp.name) / "control.db"),
                                           "RM_UNDER_SELFTEST": "1"})
        self.env.start()
        self.addCleanup(self.env.stop)
        C.init(seed_settings=True)

    def value(self, name, value):
        S.set_values({name: value}, "exercise retry choice without publishing")

    def test_gemini_tries_reads_store(self):
        item = {"provider": "gemini", "needs": "offline"}
        record = {"state": "whole_returned", "kind": "gemini", "gemini_failed": 2}
        self.value("ticket_lane.gemini_tries", 3)
        self.assertTrue(CL.gemini_order_fit("RIMMANDRAKE_FIX_OFFLINE_CASE", item, record, 0))
        self.value("ticket_lane.gemini_tries", 1)
        self.assertFalse(CL.gemini_order_fit("RIMMANDRAKE_FIX_OFFLINE_CASE", item, record, 0))
        self.assertTrue(CL.gemini_order_fit("RIMMANDRAKE_FIX_OFFLINE_CASE", item, {}, 0))

    def test_whole_job_failures_read_store(self):
        # Reuse the existing full dispatch fixture and its fake launchers; no agent starts.
        import selftest_mod_build_provider as BP
        for limit, expected in ((1, "stopped"), (3, "launched")):
            with self.subTest(limit=limit):
                root, db, sd, clog, saved = BP.make_env()
                try:
                    S.set_values({"mod_pipeline.build_provider": "gemini",
                                  "mod_pipeline.whole_job_max_fails": limit}, "test failure stop", p=db)
                    _base, world, _fx, tick = BP.make_harness(root, sd, clog, autonomy=False)
                    tick(apply=True, at=0)
                    item = world["whole_sends"][0]["item"]
                    world["whole_lane"][item].update(state="whole_returned", outcome="error",
                                                     ended=BP.CLOCK + 30, why="worker exited 1")
                    reading = tick(apply=True, at=300)
                    self.assertEqual(reading["mods"]["FlowWorks"]["decision"], expected)
                    self.assertEqual(len(world["claude_launches"]), 0)
                finally:
                    BP.cleanup_env(root, saved)

    def test_calibration_tries_read_store(self):
        calibration = {"status": {family: "UNCALIBRATED" for family in MD.LOOK_CAL_FAMILIES},
                       "key": "brief", "book": {"key": "brief", "tries": 2}, "live": False}
        self.value("mod_pipeline.look_cal_tries", 3)
        self.assertEqual(MD.look_cal_said(calibration)[0], "look_cal")
        self.value("mod_pipeline.look_cal_tries", 1)
        self.assertEqual(MD.look_cal_said(calibration)[0], "stopped")

    def test_repair_launches_read_store(self):
        def step(limit):
            self.value("mod_pipeline.repair_launch_most", limit)
            state = {"mods": {"Sample": {"form_repairs": [{"state": "owed", "what": "restore missing brief",
                                                          "text": "missing brief", "repair_tries": 2}]}}}
            calls = []
            rows = [{"mod": "Sample", "decision": "launch", "why": "build owed"}]
            MD.form_repair_step(self.tmp.name, {}, state, rows, ["Sample"], 1000, True,
                                fx={"repair_launch": lambda *a, **k: calls.append(k) or (False, "refused", None)})
            return calls, rows[0]
        calls, row = step(1)
        self.assertFalse(calls)
        self.assertIn("Conductor", row["need"])
        calls, row = step(3)
        self.assertEqual(len(calls), 1)
        self.assertNotIn("need", row)

    def test_fault_repairs_read_store(self):
        def step(limit):
            self.value("mod_pipeline.fault_repairs_most", limit)
            state = {"mods": {"Sample": {"fault_repairs": [{"state": "done", "at": 10, "unit": "repair-one"},
                                                           {"state": "done", "at": 20, "unit": "repair-two"}]}}}
            calls = []
            rows = [{"mod": "Sample", "decision": "system_fault", "why": "fault recurred"}]
            MD.fault_repair_step(self.tmp.name, {}, state, rows, 1000, True,
                                 fx={"repair_launch": lambda *a, **k: calls.append(k) or (True, "started", "repair-new")})
            return calls, rows[0]
        calls, row = step(3)
        self.assertEqual(len(calls), 1)
        calls, row = step(1)
        self.assertFalse(calls)
        self.assertIn("Conductor", row["need"])

    def test_ingame_continuations_read_store(self):
        captured = []
        def launch(mod, cap, item, *, continue_on_cap=None, **kwargs):
            captured.append(continue_on_cap)
            return 0, "started", "in-game-fixture"
        fx = {"launch": launch, "known": set, "file": lambda *a, **k: (True, "filed"),
              "publish": lambda *a, **k: (True, "published")}
        with patch.object(MD.MM, "for_mod", side_effect=lambda cfg, mod: cfg), \
                patch.object(MD, "holder_launch", side_effect=lambda *a: (1000, {})), \
                patch.object(MD, "placed_kw", side_effect=lambda cfg, mod, kw, *a, **k: kw):
            for limit in (0, 3):
                self.value("mod_pipeline.ingame_continue_on_cap", limit)
                row = {"mod": "Sample", "stage": "in_game", "visit": 1, "visit_id": "visit-1", "cap": 1000}
                MD.execute(self.tmp.name, {}, {"mods": {"Sample": {}}}, [row], ["Sample"], 1000, fx=fx)
                self.assertEqual(row["decision"], "launched")
        self.assertEqual(captured, [0, 3])

    def test_gemini_arch_slots_read_store(self):
        import list_dispatch as LD
        from gemini_lane import WORK_DESKTOP
        from whole_jobs import STEVE
        cfg = {"codex_lane": {"gemini_max_live": 9}}
        state = {"items": {"held": {"state": "sent", "kind": "gemini", "host": None}}}
        fx = {"desktop_landed": lambda: {}}
        self.value("ticket_lane.gemini_max_live", 1)
        self.assertIn("full", LD.gemini_slots_full(state, "Archmagi", fx) or "")
        self.assertIsNone(LD.gemini_slots_full(
            {"items": {"g": {"state": "sent", "kind": "gemini", "host": STEVE},
                       "w": {"state": "sent", "kind": "gemini", "host": WORK_DESKTOP}}},
            "Archmagi", fx))
        self.value("ticket_lane.gemini_max_live", 2)
        self.assertIsNone(LD.gemini_slots_full(state, "Archmagi", fx))
        self.value("ticket_lane.gemini_max_live", 0)
        self.assertIn("full", LD.gemini_slots_full({"items": {}}, "Archmagi", fx))

    def test_gemini_guardian_slots_read_store(self):
        import list_dispatch as LD
        from whole_jobs import STEVE
        state = {"items": {"held": {"state": "sent", "kind": "gemini", "host": STEVE}}}
        fx = {"desktop_landed": lambda: {}}
        self.value("ticket_lane.gemini_guardian_max_live", 1)
        self.assertIn("full", LD.gemini_slots_full(state, STEVE, fx) or "")
        self.assertIsNone(LD.gemini_slots_full({"items": {"a": {"state": "sent", "kind": "gemini", "host": None},
                                                          "b": {"state": "sent", "kind": "build", "host": STEVE},
                                                          "c": {"state": "whole_returned", "kind": "gemini", "host": STEVE}}},
                                               STEVE, fx))
        self.value("ticket_lane.gemini_guardian_max_live", 2)
        self.assertIsNone(LD.gemini_slots_full(state, STEVE, fx))
        self.value("ticket_lane.gemini_guardian_max_live", 0)
        self.assertIn("full", LD.gemini_slots_full({"items": {}}, STEVE, fx))

    def test_gemini_desktop_slots_read_store(self):
        import list_dispatch as LD
        from gemini_lane import WORK_DESKTOP
        cfg = {"codex_lane": {"gemini_desktop_max_live": 9}}
        state = {"items": {"held": {"state": "sent", "kind": "gemini", "host": WORK_DESKTOP}}}
        fx = {"desktop_landed": lambda: {}}
        self.value("ticket_lane.gemini_desktop_max_live", 1)
        self.assertIn("full", LD.gemini_slots_full(state, WORK_DESKTOP, fx) or "")
        self.value("ticket_lane.gemini_desktop_max_live", 2)
        self.assertIsNone(LD.gemini_slots_full(state, WORK_DESKTOP, fx))
        self.value("ticket_lane.gemini_desktop_max_live", 0)
        self.assertIn("full", LD.gemini_slots_full({"items": {}}, WORK_DESKTOP, fx))


if __name__ == "__main__":
    unittest.main()
