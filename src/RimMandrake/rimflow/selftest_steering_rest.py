#!/usr/bin/env python3
"""Operational policy values reach their launch inputs without a publication."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import control as C
import control_settings as S
import testing_policy as TP
import list_dispatch as LD
import dispatcher as D
from rimflow import owner_interaction as OI
import kind_bundles as KB
import maturation_autonomy as A
import pipeline_control as PC
from types import SimpleNamespace


class SteeringRest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(prefix="steering-rest-")
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, RM_CONTROL_DB=str(Path(self.tmp.name) / "control.db"),
                              RM_UNDER_SELFTEST="1", RM_CONTROL_UNSEEDED="0")
        self.env.start()
        self.addCleanup(self.env.stop)
        C.init()

    def set(self, name, value):
        S.set_values({name: value}, "selftest changes operational policy")

    def test_presence_aliases_have_one_stored_value(self):
        import control_snapshot as SNAP
        name = "slot_allocator.presence.afk_min"
        self.set(name, 11)
        for alias, (source, factor) in S.SETTING_ALIASES.items():
            self.assertEqual(S.setting(alias), 11 * factor)
            values, rev = S.read_snapshot([alias], with_rev=True)
            self.assertEqual(values[alias], 11 * factor)
            self.assertGreater(rev, 0)
        snap = SNAP.build()
        self.assertEqual(snap["settings"]["role_schedule.seat_restart.bench.backstop_human_idle_s"], 660)
        self.set("role_schedule.seat_restart.bench.backstop_human_idle_s", 720)
        self.assertEqual(S.setting(name), 12)
        with C.read() as db:
            rows = {row[0] for row in db.execute("SELECT name FROM settings")}
        self.assertFalse(rows.intersection(S.SETTING_ALIASES))
        self.assertIn("-> " + name, "\n".join(S.settings("slot_allocator.presence.bench_min")))
        with self.assertRaises(C.Refused):
            S.set_values({name: 10, "slot_allocator.presence.bench_min": 12}, "conflicting aliases")

    def test_owner_away_reads_store(self):
        times = {"chat": 1000}
        self.set("slot_allocator.presence.afk_min", 10)
        self.assertTrue(OI.verdict(times, [], now=1900)[0])
        self.set("slot_allocator.presence.afk_min", 20)
        self.assertFalse(OI.verdict(times, [], now=1900)[0])

    def test_bundles_read_store(self):
        for name in ("N_INSTALL", "N_MECH", "heavy", "N_T2", "N_T3", "hold_hours"):
            with self.subTest(setting=name):
                setting = "ticket_lane.kind_bundles." + name
                for value in (1, 7):
                    self.set(setting, value)
                    config = LD.load_cfg()["kind_bundles"]
                    self.assertEqual(KB.threshold(config, name), value)

    def test_load_alarm_reads_store(self):
        import machine_line as ML
        for value in (1.5, 2.5):
            self.set("ticket_lane.alarm_load_per_core", value)
            self.assertEqual(ML.alarm_line_of(10)[0], 10 * value)

    def test_restart_reads_store(self):
        for name in ("backstop_quiet_tokens", "backstop_quiet_idle_s"):
            key = "role_schedule.seat_restart.bench." + name
            for value in (500, 1000):
                self.set(key, value)
                self.assertEqual(D.load_schedule()["seat_restart"]["seats"]["BENCH"][name], value)


    def cycle_route(self):
        row = {"mod": "Sample", "stage": "blind_challenge", "decision": "exit_not_met", "cycle": 1,
               "why": "one problem remains"}
        # The prior-card and road-back fixtures contain no work; the real cycle route decides what happens next.
        with patch.object(A, "_road_back", return_value=False), \
                patch.object(A, "_redo_earlier_card", return_value=False):
            A._route(self.tmp.name, {}, {}, {"total": 1}, row, "0.1.0", lambda mod: {},
                     lambda mod: True, lambda ids: [], now=1000)
        return row

    def test_route_reads_store(self):
        self.set("mod_pipeline.blind_cycles_per_version", 1)
        self.assertEqual(self.cycle_route()["decision"], "cycle_limit")
        self.set("mod_pipeline.blind_cycles_per_version", 2)
        self.assertEqual(self.cycle_route()["decision"], "steward")
        self.set("mod_pipeline.blind_cycles_per_version", 1)
        self.assertEqual(self.cycle_route()["decision"], "cycle_limit")

    def test_route_keeps_explicit_control_limit(self):
        self.set("mod_pipeline.blind_cycles_per_version", 1)
        C.set_limit("Sample", "blind_cycles_total", 3, "grant a distinct per-mod cycle limit")
        self.assertEqual(self.cycle_route()["decision"], "steward")
        self.set("mod_pipeline.blind_cycles_per_version", 2)
        C.set_limit("Sample", "blind_cycles_total", 1, "hold this mod at its explicit cycle limit")
        self.assertEqual(self.cycle_route()["decision"], "cycle_limit")

    def test_census_reads_store(self):
        ctx = SimpleNamespace(facts=lambda mod, kind: {"total": 1}, stage=lambda mod: "blind_challenge", _imp=lambda: None)
        self.set("mod_pipeline.blind_cycles_per_version", 1)
        self.assertEqual(PC.m_blind_total(ctx, "Sample"), (1, 1))
        self.set("mod_pipeline.blind_cycles_per_version", 2)
        self.assertEqual(PC.m_blind_total(ctx, "Sample"), (1, 2))
        ctx.stage = lambda mod: "in_game"
        self.assertEqual(PC.m_blind_total(ctx, "Sample"), (None, None))

    def test_version_rounds_are_independent_of_visit_attempts(self):
        self.set("mod_pipeline.blind_auto_cycles_per_visit", 0)
        ctx = SimpleNamespace(facts=lambda mod, kind: {"total": 1}, stage=lambda mod: "blind_challenge",
                              _imp=lambda: None, mstate=lambda mod: {},
                              cfg=lambda: {"blind_auto_cycles_per_visit": S.setting("mod_pipeline.blind_auto_cycles_per_visit")})
        self.set("mod_pipeline.blind_cycles_per_version", 1)
        self.assertEqual(self.cycle_route()["decision"], "cycle_limit")
        self.assertEqual(PC.m_blind_total(ctx, "Sample"), (1, 1))
        self.assertEqual(PC.m_blind_visit(ctx, "Sample"), (0, 0))
        self.set("mod_pipeline.blind_cycles_per_version", 2)
        self.assertEqual(self.cycle_route()["decision"], "steward")
        self.assertEqual(PC.m_blind_total(ctx, "Sample"), (1, 2))
        self.assertEqual(PC.m_blind_visit(ctx, "Sample"), (0, 0))


def policy_test(name):
    def test(self):
        for value in (5, 8):
            self.set(name, value)
            self.assertEqual(TP.param(name.removeprefix("testing.")), value)
    return test


for setting in S.DECLARATIONS:
    if setting.startswith("testing."):
        setattr(SteeringRest, "test_" + setting.replace(".", "_"), policy_test(setting))


if __name__ == "__main__":
    unittest.main()
