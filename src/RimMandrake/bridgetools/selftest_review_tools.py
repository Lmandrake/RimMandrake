#!/usr/bin/env python3
"""Offline wiring checks for bridge settings, relations and diagnostics."""
import unittest

from selftest_review_companion import section, source


class ToolWrites(unittest.TestCase):
    def test_batch_checks_driver_and_profile_and_journals_settings(self):
        batch = source('ModSettingsFieldsBatchTools')
        self.assertIn('JawaBenchHands.SettingsDriver(driver)', batch)
        self.assertIn('SettingsWriteRefusal(settingsType, typeName, fi, null', batch)
        self.assertIn('JawaBenchDeviations.ApplySettings(driver', batch)
        self.assertIn('TestSettingsWriteRefusal(', batch)
        self.assertIn('JawaBenchDeviations.Record.WriteRefusal(', batch)

    def test_player_relation_uses_the_engine_path_for_its_pair(self):
        rel = section('TerrainTools', 'public static async Task<object> SetFactionRelation(', '\n        [Tool(')
        self.assertIn('SetFactionKind(target, player,', rel)
        self.assertIn('player.RelationKindWith(target)', rel)
        self.assertIn('player.GoodwillWith(target)', rel)

    def test_random_trace_arm_is_not_a_read(self):
        safety = source('SafetyCore')
        self.assertIn('["jawa/rand_trace"] = FTestOnly', safety)
        self.assertIn('case "jawa/rand_trace": return operation == "" || operation == "read" || operation == "off";', safety)
        self.assertIn('{ "jawa/rand_trace", new[] { "read" } }', source('RunLockCore'))
        description = section('RandTrace', '"jawa/rand_trace",', 'ResultDescription')
        self.assertNotIn('"READ ONLY', description)

    def test_partially_loadable_settings_assembly_keeps_its_loaded_types(self):
        safety = source('SafetyCore')
        self.assertIn('catch (ReflectionTypeLoadException e) { types = e.Types; }', safety)
        self.assertIn('types.Any(t => t != null && settingsBase.IsAssignableFrom(t))', safety)
        self.assertIn('bool modAsm = !derivesSettings &&', source('ModSettingsFieldTools'))


class ToolReadings(unittest.TestCase):
    def test_tick_wait_accounts_for_slow_dispatches(self):
        wait = source('Wait')
        self.assertIn('var deadlineClock = clock ?? wall;', wait)
        self.assertIn('budgetMs - deadlineClock.ElapsedMilliseconds', wait)
        self.assertIn('wall.ElapsedMilliseconds', wait)
        self.assertNotIn('elapsedMs += pollMs', wait)

    def test_stall_probe_uses_native_counters(self):
        probe = source('LoadStallProbe')
        self.assertIn('JawaBenchStallDump.NativeThreads()', probe)
        self.assertNotIn('Process.GetCurrentProcess().Threads', probe)

    def test_journals_read_only_the_current_games_epoch(self):
        situational = source('SituationalTools')
        scope = section('SituationalTools', 'private static void ScopeToGame()', 'internal static bool DamageInstalled')
        self.assertIn('JawaBenchCompanionSafety.Epochs.For(Current.Game)', scope)
        for method, ring in [('DamageLog', 'Damage'), ('ThingLineage', 'Lineage')]:
            body = situational.split(f'public static async Task<object> {method}(', 1)[1].split('[Tool(', 1)[0]
            with self.subTest(tool=method):
                self.assertIn(f'_{ring.lower()}.Clear();', scope)
                self.assertIn(f'{ring} {{ get {{ ScopeToGame(); return _{ring.lower()}; }} }}', situational)
                self.assertIn(f'var ring = JawaBenchEventRecorder.{ring};', body)
                self.assertIn('gameEpoch = JawaBenchEventRecorder.GameEpoch', body)

    def test_drain_log_snapshots_under_the_writers_lock(self):
        drain = section('TerrainTools', 'public static async Task<object> DrainLog(', '\n        [Tool(')
        self.assertIn('JawaBenchSessionHealth.LogGate', drain)
        self.assertIn('if (!Monitor.TryEnter(', drain)
        self.assertIn('finally { Monitor.Exit(gate); }', drain)


if __name__ == '__main__':
    unittest.main()
