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
