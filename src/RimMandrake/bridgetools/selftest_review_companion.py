#!/usr/bin/env python3
"""Offline checks for the companion's engine-facing bridge wiring. No game is needed."""
import os
from pathlib import Path
import unittest


SOURCE = Path(os.environ.get('RM_COMPANION_TEST_SOURCE', Path(__file__).with_name('JawaBench.BridgeTools')))


def source(name):
    return (SOURCE / f'JawaBench{name}.cs').read_text(encoding='utf-8-sig')


def section(name, start, end):
    return source(name).split(start, 1)[1].split(end, 1)[0]


class SceneOwnership(unittest.TestCase):
    def test_take_moves_the_settings_journal_before_changing_driver(self):
        take = section('HandsCore', 'public Dictionary<string, object> Take(', 'public Dictionary<string, object> ')
        self.assertRegex(take, r'_transferDeviations\?\.Invoke\(old, driver\);\s*Cur\.Driver = driver;')
        self.assertIn('Record.Transfer(oldDriver, newDriver)', source('Hands'))

    def test_an_advance_fault_survives_a_full_tick_count(self):
        short = section('SceneRunnerCore', 'public static List<Row> ShortAdvance(', 'public static string Overall(')
        self.assertRegex(short, r'stepped >= wanted && string\.IsNullOrEmpty\(why\)\) return rows;')

    def test_unnamed_vitals_arms_do_not_renew(self):
        self.assertIn('V.RenewsRow(Armed, Row, row)', source('Vitals'))
        self.assertRegex(source('VitalsCore'), r'!string\.IsNullOrWhiteSpace\(requestedRow\) && currentRow == requestedRow')

    def test_advance_reply_keeps_the_run_created_in_its_dispatch(self):
        advance = source('VitalsTools').split('public static async Task<object> SafeAdvance(', 1)[1]
        self.assertRegex(advance, r'SA\.Run run = null;[\s\S]+?InvokeAsync[\s\S]+?run = new SA\.Run')
        self.assertNotIn('var run = SA.Cur', advance)
        self.assertIn('timeoutMs == 0 ? DefaultSafeAdvanceWaitMs : timeoutMs', advance)

    def test_epoch_end_cannot_sample_the_replacement(self):
        settle = source('SceneTickCore').split('public void Settle()', 1)[1]
        self.assertIn('replaced ? _endTick : _h.Tick()', settle)
        self.assertLess(settle.index('if (replaced) return;'), settle.index('Sample(tick, "last"'))


class StepExclusion(unittest.TestCase):
    def test_both_steppers_check_the_clock_before_the_optional_condition(self):
        advance = source('VitalsTools').split('public static async Task<object> SafeAdvance(', 1)[1]
        suite = source('SceneRunnerTools').split('public static async Task<object> RunScenes(', 1)[1]
        for name, text, optional in [('advance', advance, 'if (!string.IsNullOrWhiteSpace(until))'),
                                     ('suite', suite, 'if (stopWhen.Trim().Length > 0)')]:
            with self.subTest(tool=name):
                self.assertIn('RefuseStep()', text.split(optional, 1)[0])
        guard = section('SceneTick', 'internal static string RefuseStep(', 'internal static string Refuse(')
        self.assertIn('JawaBenchHands.Busy', guard)
        self.assertIn('ClockOwnerRefusal(caller)', guard)

    def test_suite_keeps_the_clock_through_teardown(self):
        suite = source('SceneRunnerTools').split('public static async Task<object> RunScenes(', 1)[1]
        self.assertLess(suite.index('run.end.Invoke'), suite.index('StepOwner = null'))
        self.assertIn('ticksGame = TicksGameSafe();', suite.split('StepOwner = null', 1)[0])
        self.assertNotIn('ticksGame = TicksGameSafe()', suite.split('private static object SceneResult(', 1)[1])

    def test_cancel_ends_the_wait_for_a_blocked_dispatch(self):
        dispatch = section('SceneRunnerTools', 'private static async Task<object> SceneDispatch(',
                           'private static async Task RunOneScene(')
        self.assertIn('Task.Delay(wait, cancellationToken)', dispatch)


if __name__ == '__main__':
    unittest.main()
