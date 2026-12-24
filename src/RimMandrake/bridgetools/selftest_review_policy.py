#!/usr/bin/env python3
"""Offline wiring checks for policy and calm-profile changes at game boundaries."""
import unittest

from selftest_review_companion import section, source


class SaveBoundary(unittest.TestCase):
    def test_telemetry_does_not_retain_an_old_game_or_map(self):
        for name, field in [('ReviewLabels', '_mapAtLoad'), ('ReviewLabels', '_game'),
                            ('AwarenessCore', '_gameKey'), ('TpsLifecycle', 'Game')]:
            with self.subTest(file=name, field=field):
                self.assertRegex(source(name), rf'\bWeakReference<\w+> {field}\b')
        self.assertNotRegex(source('TpsSampler'), r'\bstatic Game _game\b')

    def test_profile_cache_cannot_publish_the_previous_games_policy(self):
        self.assertIn("PolicySnapshot", source("CompanionSafety"))
        check = section('CompanionSafety', 'internal static S.Policy CurrentPolicy', 'internal static string ProfilePath')
        self.assertIn('Matches(Current.Game)', check)
        self.assertIn('S.CampaignPolicy', check)
        effective = section('CompanionSafety', 'internal static string Effective(', 'internal static string LoadedSave(')
        self.assertIn('LoadedSave(game,', effective)
        self.assertIn('!snapshot.Matches(game)', effective)
        self.assertIn('snapshot.Save != save', effective)
        frame = section('TpsSampler', 'var ev = Life.OnFrame(', 'if (ev == JawaBenchTpsLifecycle.Event.Menu)')
        self.assertIn('JawaBenchCompanionSafety.PolicyNow()', frame)

    def test_calm_puts_back_before_waiting_for_the_new_save(self):
        self.assertIn('private static void PrepareKeeps(', source('CalmProfile'))
        rearm = section('CalmProfile', 'private static void Rearm()', 'private static void PrepareKeeps(')
        self.assertIn("S.SuspendForLoad();", rearm)
        self.assertLess(rearm.index('S.SuspendForLoad();'), rearm.index('LoadedSave('))
        suspend = section('CalmProfileCore', 'internal void SuspendForLoad()', 'internal string Rearm(')
        self.assertIn('R.PutBackAll(', suspend)
        self.assertIn('Armed = false;', suspend)

    def test_each_clear_uses_its_own_keep_sets(self):
        self.assertIn('private static void PrepareKeeps(', source('CalmProfile'))
        for name, start in [('arm', 'internal static string Arm('), ('rearm', 'private static void Rearm()')]:
            arm = source('CalmProfile').split(start, 1)[1]
            with self.subTest(operation=name):
                self.assertLess(arm.index('PrepareKeeps(p);'), arm.index(f'S.{name.capitalize()}('))
        keeps = section('CalmProfile', 'private static void PrepareKeeps(', 'private static void Watch(')
        self.assertIn('_weatherWant = null;', keeps)
        self.assertIn('p.KeepDefs', keeps)
        self.assertIn('p.KeepIds', keeps)


class DiagnosticBoundaries(unittest.TestCase):
    def test_a_test_load_is_counted_when_its_identity_becomes_known(self):
        frame = section('TpsSampler', 'var ev = Life.OnFrame(', 'if (ev == JawaBenchTpsLifecycle.Event.Menu)')
        self.assertIn('JawaBenchNullTextureProbe.OnPlaying(game);', frame)
        self.assertLess(frame.index('JawaBenchCompanionSafety.PolicyNow()'),
                        frame.index('JawaBenchNullTextureProbe.OnPlaying(game);'))
        probe = source('NullTextureProbe')
        self.assertIn('private static void WorldLoaded(Game __instance)', probe)
        self.assertIn('_pendingLoad.TryGetTarget(out var pending)', probe)

    def test_null_texture_flood_is_counted_without_walking_each_stack(self):
        listener = section('NullTextureProbe', 'private static void OnLog(', 'internal static object Selftest(')
        self.assertIn('else if (Active) Record();', listener)
        self.assertIn('CurrentPolicy.DenyCampaignFamilies', source('NullTextureProbe'))
        record = section('NullTextureProbe', 'private static void Record()', 'internal static object Snapshot(')
        self.assertIn('if (now < _nextStackAt)', record)
        self.assertRegex(record, r'if \(now < _nextStackAt\)[^;]*;\s*return;')
        self.assertLess(record.index('Interlocked.Increment(ref NullCalls)'), record.index('if (now < _nextStackAt)'))
        self.assertLess(record.index('if (now < _nextStackAt)'), record.index('_nextStackAt = now + StackIntervalS;'))
        self.assertLess(record.index('_nextStackAt = now + StackIntervalS;'), record.index('WalkStack('))

    def test_raid_execution_carries_its_bridge_origin_even_when_it_throws(self):
        raid = source('EventTools').split('public static async Task<object> FireRaid(', 1)[1]
        self.assertIn('JawaBenchAwareness.BridgeBegin("jawa/fire_raid")', raid)
        self.assertRegex(raid, r'BridgeBegin\("jawa/fire_raid"\)[\s\S]+?TryExecute\(parms\)[\s\S]+?finally \{ JawaBenchAwareness.BridgeEnd\(awareness\); \}')


if __name__ == '__main__':
    unittest.main()
