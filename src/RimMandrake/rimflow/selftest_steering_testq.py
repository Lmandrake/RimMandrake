#!/usr/bin/env python3
"""Store changes reach test-queue admission and filler choices without a publish."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'Utils' / 'testq'))
import control as C
import control_settings as S
import testq as T


class SteeringTestq(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(prefix='steering-testq-')
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {
            'RM_CONTROL_DB': str(Path(self.tmp.name) / 'control.db'),
            'RM_CONTROL_UNSEEDED': '1', 'RM_UNDER_SELFTEST': '1',
            'TESTQ_TIER_STAY_BONUS': '9999', 'TESTQ_FILL_CAP': '9999',
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        C.init(seed_settings=False)
        S.seed_fixture_store(os.environ['RM_CONTROL_DB'], steps=['steering-rest', 'steering-testing'])

    def set_value(self, key, value):
        S.set_values({key: value}, 'exercise testq decision without a publish')

    def test_tier_stay_bonus_reaches_admission(self):
        tier = dict(id='tier', priority=10, profile='tier:pilot', submitted='2030-01-01T00:00:00Z')
        other = dict(tier, id='other', profile='targeted', priority=20)
        self.set_value('testq.tier_stay_bonus', 5)
        self.assertEqual(min([tier, other], key=lambda j: T.admit_key(j, tier['profile']))['id'], 'other')
        self.set_value('testq.tier_stay_bonus', 15)
        self.assertEqual(min([tier, other], key=lambda j: T.admit_key(j, tier['profile']))['id'], 'tier')

    def test_estimate_default_reaches_empty_history(self):
        with patch.object(T, 'records', return_value=[]):
            self.set_value('testq.estimate_default_s', 600)
            self.assertEqual(T.est_lane_s(now=10000), 600)
            self.set_value('testq.estimate_default_s', 1200)
            self.assertEqual(T.est_lane_s(now=10000), 1200)
        done = dict(result=dict(started='2030-01-01T00:00:00Z', finished='2030-01-01T00:01:00Z'))
        with patch.object(T, 'records', return_value=[done]):
            self.assertEqual(T.est_lane_s(now=T.S.parse_ts('2030-01-01T01:00:00Z')), 60)

    def test_fill_dry_runs_reaches_classification(self):
        history = [(100, 'dry'), (200, 'dry')]
        self.set_value('testq.fill_dry_runs', 3)
        self.assertFalse(T.is_dry(history, 300))
        self.set_value('testq.fill_dry_runs', 2)
        self.assertTrue(T.is_dry(history, 300))
        self.assertFalse(T.is_dry([(100, 'void'), (200, 'void')], 300))

    def test_fill_dry_retry_reaches_classification(self):
        history = [(100, 'dry'), (200, 'dry')]
        self.set_value('testq.fill_dry_runs', 2)
        self.set_value('testq.fill_dry_retry_s', 50)
        self.assertFalse(T.is_dry(history, 300))
        self.set_value('testq.fill_dry_retry_s', 150)
        self.assertTrue(T.is_dry(history, 300))

    def test_fill_drop_rounds_reaches_ranking(self):
        def rank(_mod, _n, _now, _today, exclude=()):
            pick = next(c for c in ['removed_a', 'removed_b', 'real'] if c not in exclude)
            return dict(verdict='pick', pick=[pick], text=pick)
        def selection(_mod, select):
            c = select['chains'][0]
            return 'unknown chain(s) for Mock: %s; chains are: real' % c if c != 'real' else None
        with patch.object(T, 'fill_rank', side_effect=rank), patch.object(T, 'bad_selection', side_effect=selection):
            self.set_value('testq.fill_drop_rounds', 1)
            self.assertEqual(T.fill_rank_declared('Mock', 1, 300)['verdict'], 'exhausted')
            self.set_value('testq.fill_drop_rounds', 2)
            self.assertEqual(T.fill_rank_declared('Mock', 1, 300)['pick'], ['real'])

    def test_unreadable_policy_does_not_bypass_pause(self):
        with patch.object(T, 'ensure_dirs'), patch.object(T, 'switch_applies', return_value=False), \
                patch.object(T, 'pause_text_for', return_value='stale control snapshot'), \
                patch.object(T, 'fill_cap', side_effect=S.SettingUnreadable('stale control snapshot')):
            self.assertEqual(T.fill_plan('Mock', 1, now=300)['verdict'], 'game_paused')

    def test_fill_cap_reaches_filler_without_env_override(self):
        now = T.S.parse_ts('2030-01-01T12:00:00Z')
        jobs = [dict(id='one', submitted='2030-01-01T10:00:00Z'),
                dict(id='two', submitted='2030-01-01T11:00:00Z')]
        with patch.object(T, 'ensure_dirs'), patch.object(T, 'switch_applies', return_value=False), \
                patch.object(T, 'pause_text_for', return_value=None), patch.object(T, 'paused', return_value=False), \
                patch.object(T, 'q', side_effect=lambda *p: str(Path(self.tmp.name).joinpath(*p))), \
                patch.object(T, 'records', return_value=[]), patch.object(T, 'steve_running', return_value=[]), \
                patch.object(T, 'held_fill', return_value=None), patch.object(T, 'filler_jobs', return_value=jobs), \
                patch.object(T, 'fill_spent_s', return_value=0), patch.object(T, 'brake_tail', return_value=[]), \
                patch.object(T, 'companion_hold', return_value=None), patch.object(T, 'facts_hold', return_value=None), \
                patch.object(T, 'fill_rank_declared', return_value=dict(verdict='pick', pick=['real'], text='queue real')):
            self.set_value('testing.testq.fill_cap', 1)
            self.assertEqual(T.fill_plan('Mock', 1, now=now)['verdict'], 'cap')
            self.set_value('testing.testq.fill_cap', 3)
            self.assertEqual(T.fill_plan('Mock', 1, now=now)['verdict'], 'pick')


if __name__ == '__main__':
    unittest.main()
