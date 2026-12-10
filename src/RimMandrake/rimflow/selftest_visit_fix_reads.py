#!/usr/bin/env python3
"""Acceptance for independent visit paperwork; fixture state only."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import maturation as M
import waiting_starts as W
import selftest_wrong_check_fixed_in_sitting as F


class VisitReads(unittest.TestCase):
    def test_visit_row_queues_independent_read(self):
        import visit_fix_reads as V
        root = F.visit('visit_enqueue', F.mod_fixed())
        queued = []
        with patch.object(V, 'enqueue', side_effect=lambda *a, **k: queued.append(a) or []):
            M.record_visit_row(root, F.MOD, 1, F.mod_fixed()[1])
        self.assertEqual(len(queued), 1)
        with patch.object(V, 'changed_paths', return_value=['src/RimMandrake/WMod/Source/Fix.cs']):
            jobs = V.offers(root, F.MOD, 1)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]['kind'], 'fresh_reader')
        self.assertNotIn('provider', jobs[0])
        self.assertNotIn('provider_order', jobs[0])
        self.assertEqual(jobs[0]['fix'], F.MOD_FIX['commit'])
        self.assertFalse(jobs[0].get('impact', {}).get('live_holders'))

    def test_paperwork_holds_tag_not_visit(self):
        root = F.visit('visit_pending', F.mod_fixed())
        ex = M.read_ingame_exit(root, F.MOD, 1)
        self.assertEqual(ex['state'], 'met', ex['why'])
        self.assertEqual(len(ex['fix_readers_owed']), 1)
        with patch.object(M, '_not_own_repo', return_value=None):
            tagged = M.tag_pass(root, F.MOD, '0.1.0')
        self.assertEqual(tagged['untagged']['step'], 'paperwork', tagged)
        self.assertIn(F.MOD_FIX['commit'], tagged['untagged']['why'])

    def test_completed_read_clears_debt(self):
        import visit_fix_reads as V
        root = F.visit('visit_read', F.mod_fixed())
        with patch.object(V, 'changed_paths', return_value=['code.py']), patch.object(V, 'read_holds', return_value=False):
            self.assertFalse(V.complete(root, F.MOD, 1, F.MOD_FIX['commit'], 'independent-reader')['ok'])
        with patch.object(V, 'changed_paths', return_value=['code.py']), patch.object(V, 'read_holds', return_value=True), \
             patch.object(V, 'census_holds', return_value=False):
            self.assertFalse(V.complete(root, F.MOD, 1, F.MOD_FIX['commit'], 'independent-reader')['ok'])
        with patch.object(V, 'changed_paths', return_value=['code.py']), patch.object(V, 'read_holds', return_value=True), \
             patch.object(V, 'census_holds', return_value=True):
            self.assertTrue(V.complete(root, F.MOD, 1, F.MOD_FIX['commit'], 'independent-reader')['ok'])
        ex = M.read_ingame_exit(root, F.MOD, 1)
        self.assertEqual(ex['fix_readers_owed'], [])
        self.assertEqual(ex['state'], 'met', ex['why'])

    def test_live_loop_first_after_emergency(self):
        jobs = [dict(item='build', kind='build', impact={'live_holders':['builder']}),
                dict(item='read', kind='fresh_reader', impact={'live_holders':['builder']}, paperwork=True),
                dict(item='repair', kind='repair', impact={'live_holders':['builder']}, live_loop=True),
                dict(item='look', kind='judge', impact={'live_holders':['builder']}, live_loop=True),
                dict(item='emergency', kind='repair', impact={'blocked_mods':['Mod']}, emergency=True)]
        ranked = [dict(j, **W.rank(j, {})) for j in jobs]
        ordered = [r['item'] for r in sorted(ranked, key=W.key)]
        self.assertEqual(ordered[0], 'emergency')
        self.assertLess(ordered.index('repair'), ordered.index('build'))
        self.assertLess(ordered.index('look'), ordered.index('read'))
        projected = W.project(dict(item='retest', kind='build', mod='WMod', stage='in_game', needs='bridge'),
                              dict(readiness_blocks={}, runs=[dict(unit='visit-driver', mod='WMod', builder=True)]))
        self.assertEqual(W.rank(projected, {})['start_priority'], 1)

    def test_stale_census_deferred_only_after_visit_fix(self):
        import visit_fix_reads as V
        import mod_built as MB
        root = F.visit('visit_stale', F.mod_fixed())
        stale = dict(state=MB.NOT_BUILT, faults=[(MB.PAGE + ' (last changed in aaaaaaa) is older than the change bbbbbbb under Source', 'reread')])
        rec = {'stage':'in_game'}
        self.assertEqual(V.defer_census(root, F.MOD, stale, rec)['state'], MB.BUILT)
        broken = dict(stale, faults=stale['faults'] + [('DLL missing', 'build')])
        self.assertEqual(V.defer_census(root, F.MOD, broken, rec)['state'], MB.NOT_BUILT)
        self.assertEqual(V.defer_census(root, F.MOD, stale, {'stage':'build'})['state'], MB.NOT_BUILT)

    def test_recorded_utility_visit_offers_reads(self):
        import visit_fix_reads as V
        jobs = V.offers(str(V.ROOT), 'UtilityCreatures', 1)
        self.assertTrue(jobs)
        self.assertTrue(all(j['kind'] == 'fresh_reader' and 'provider_order' not in j for j in jobs))

    def test_filing_reuses_ticket_lane_without_provider(self):
        import visit_fix_reads as V
        from types import SimpleNamespace
        calls = []
        job = dict(item='RIMMANDRAKE_READ_VISIT_FIX_ABC1234_BESIDE_VISIT',title='reader',effect=V.EFFECT+'WMod 1 abc1234')
        def run(argv, **kw):
            calls.append(argv)
            return SimpleNamespace(returncode=0, stdout='PUBLISHED abc1234', stderr='')
        import model
        with patch.object(M, '_not_own_repo', return_value=None), patch.object(model, 'read', return_value=[]), \
             patch.object(model, 'replay', return_value=SimpleNamespace(items={})), patch.object(V, 'offers', return_value=[job]):
            self.assertEqual(V.enqueue('/fixture', 'WMod', 1, run=run), [job['item']])
        self.assertEqual(calls[0][-1], 'hook')
        self.assertNotIn('--provider', calls[1])
        self.assertIn('--publish', calls[1])
        with patch.object(M, '_not_own_repo', return_value=None), patch.object(model, 'read', return_value=[]), \
             patch.object(model, 'replay', return_value=SimpleNamespace(items={job['item']:object()})), patch.object(V, 'offers', return_value=[job]):
            self.assertEqual(V.enqueue('/fixture', 'WMod', 1, run=run), [])
        self.assertEqual(len(calls),2)

    def test_passing_visit_stays_green(self):
        self.assertEqual(F.ingame(F.ALL_PASS, name='unchanged_visit')['state'], 'met')


def t_visit_row_queues_independent_read():
    VisitReads('test_visit_row_queues_independent_read').debug()
    VisitReads('test_filing_reuses_ticket_lane_without_provider').debug()
    VisitReads('test_recorded_utility_visit_offers_reads').debug()


def t_paperwork_holds_tag_not_visit():
    VisitReads('test_paperwork_holds_tag_not_visit').debug()
    VisitReads('test_stale_census_deferred_only_after_visit_fix').debug()


def t_completed_read_clears_debt():
    VisitReads('test_completed_read_clears_debt').debug()


def t_live_loop_first_after_emergency():
    VisitReads('test_live_loop_first_after_emergency').debug()


def t_passing_visit_stays_green():
    VisitReads('test_passing_visit_stays_green').debug()


def main():
    tests = [t_visit_row_queues_independent_read, t_paperwork_holds_tag_not_visit,
             t_completed_read_clears_debt, t_live_loop_first_after_emergency, t_passing_visit_stays_green]
    suite = unittest.TestSuite(unittest.FunctionTestCase(t) for t in tests)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
