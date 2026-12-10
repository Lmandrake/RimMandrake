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
    def test_all_recorded_fixes_get_reads(self):
        import visit_fix_reads as V
        extra = dict(F.MOD_FIX, commit='abc1234def', unit='earlier-fixer')
        rows = F.mod_fixed()
        rows[1]['mod_fixes'] = [extra, dict(F.MOD_FIX)]
        root = F.visit('visit_multiple_fixes', rows)
        with patch.object(V, 'changed_paths', return_value=['code.py']):
            jobs = V.offers(root, F.MOD, 1)
        self.assertEqual({j['fix'] for j in jobs}, {extra['commit'], F.MOD_FIX['commit']})
        self.assertEqual(len(jobs), 2)
        with patch.object(V, 'changed_paths', return_value=['code.py']), \
             patch.object(V, 'census_holds', return_value=True), patch('mod_built.read', return_value={'state':'BUILT'}):
            self.assertTrue(any(extra['commit'] in w for w in V.paperwork(root, F.MOD)))
            with patch.object(V, 'read_holds', return_value=True):
                self.assertFalse(V.complete(root, F.MOD, 1, extra['commit'], 'earlier-fixer')['ok'])
                self.assertTrue(V.complete(root, F.MOD, 1, extra['commit'], 'independent-reader')['ok'])
            self.assertFalse(any(extra['commit'] in w for w in V.paperwork(root, F.MOD)))
        queued = []
        with patch.object(V, 'enqueue', side_effect=lambda *a: queued.append(a) or []):
            M.record_visit_row(root, F.MOD, 1, F.row('c2', mod_fixes=[extra]))
        self.assertEqual(len(queued), 1)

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
        import visit_fix_reads as V
        root = F.visit('visit_pending', F.mod_fixed())
        ex = M.read_ingame_exit(root, F.MOD, 1)
        self.assertEqual(ex['state'], 'met', ex['why'])
        self.assertEqual(len(ex['fix_readers_owed']), 1)
        with patch.object(V, 'changed_paths', return_value=['code.py']):
            tagged = M.tag_pass(root, F.MOD, '0.1.0')
        self.assertEqual(tagged['untagged']['step'], 'paperwork', tagged)
        self.assertIn(F.MOD_FIX['commit'], tagged['untagged']['why'])

    def test_non_source_fix_owes_no_read(self):
        import visit_fix_reads as V
        import mod_built as MB
        root = F.visit('visit_readme_fix', F.mod_fixed())
        with patch.object(V, 'changed_paths', return_value=[]), \
             patch.object(MB, 'read', return_value=dict(state=MB.BUILT)):
            self.assertEqual(V.offers(root, F.MOD, 1), [])
            self.assertEqual(V.paperwork(root, F.MOD), [])

    def test_stale_census_holds_tag_after_sound_read(self):
        import visit_fix_reads as V
        import mod_built as MB
        root = F.visit('visit_stale_after_sound', F.mod_fixed(), reviews=F.review())
        stale = dict(state=MB.NOT_BUILT, why='the census predates the visit fix',
                     faults=[(MB.PAGE + ' (last changed in aaaaaaa) is older than the change bbbbbbb under Source',
                              'reread')])
        with patch.object(MB, 'read', return_value=stale), \
             patch.object(V, 'changed_paths', return_value=['code.py']):
            self.assertEqual(V.defer_census(root, F.MOD, stale, {'stage': 'pre_human'})['state'], MB.BUILT)
            self.assertEqual(M.read_ingame_exit(root, F.MOD, 1)['state'], 'met')
            tagged = M.tag_pass(root, F.MOD, '0.1.0')
        self.assertEqual(tagged['untagged']['step'], 'paperwork', tagged)
        self.assertEqual(tagged['untagged']['why'], MB.summary(stale, F.MOD))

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
        with patch.object(M, 'fix_reviews', return_value=[]):
            jobs = V.offers(str(V.ROOT), 'UtilityCreatures', 1)
        self.assertTrue(jobs)
        self.assertTrue(all(j['kind'] == 'fresh_reader' and 'provider_order' not in j for j in jobs))
        base = Path(M.mod_dir(str(V.ROOT), 'UtilityCreatures')) / M.INGAME_DIR / 'visit_1'
        rows = M._jsonl(str(base / 'rows.jsonl'))
        expected = {f['commit'] for row in rows for f in [row.get('mod_fix', {})] + row.get('mod_fixes', []) if f.get('commit')}
        # Frozen source records name every visit fix, including those superseded on the same check.
        with patch.object(M, 'fix_reviews', return_value=[]), patch.object(V, 'changed_paths', return_value=['code.py']):
            self.assertEqual({j['fix'] for j in V.offers(str(V.ROOT), 'UtilityCreatures', 1)}, expected)

    def test_router_replay_live_look_before_build_and_review(self):
        import selftest_waiting_starts as S
        import work_router as R
        jobs = [S.offer('build', 'A', 'build'), S.offer('review', 'E'), S.offer('look', 'A')]
        jobs[0]['first_at'] = jobs[1]['first_at'] = 1
        jobs[2]['first_at'] = 100
        planned = R.plan(S.snap(offers=jobs))
        self.assertEqual([r['item'] for r in planned], ['look', 'build', 'review'])
        self.assertIsNotNone(planned[0]['provider'])
        self.assertTrue(all(r['provider'] is None for r in planned[1:]))

    def test_recorded_utility_exit_and_tag(self):
        import visit_fix_reads as V
        # Use the recorded visit and its test table. Only the remote game/save identity is a stand-in;
        # this offline replay cannot decide whether Archmagi's deployed build and save are current.
        save = F.put(F.TMP, 'utility_walk.rws', '<?xml version="1.0"?><savegame><meta/></savegame>')
        native = M.native_to_here
        with patch.object(M, 'native_to_here', side_effect=lambda p: save if str(p).lower().endswith('.rws') else native(p)), \
             patch.object(M.BM, 'check_visit', return_value={'read':True,'rerun':[],'rows':{},'walk_why':[]}), \
             patch.object(M, 'fix_reviews', return_value=[]):
            ex = M.read_ingame_exit(str(V.ROOT), 'UtilityCreatures', 1)
            self.assertEqual(ex['state'], 'met', ex['why'])
            self.assertTrue(ex['fix_readers_owed'])
            with patch.object(M, '_not_own_repo', return_value=None):
                tag = M.tag_pass(str(V.ROOT), 'UtilityCreatures', '0.1.0')
            self.assertEqual(tag['untagged']['step'], 'paperwork', tag)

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
    VisitReads('test_recorded_utility_exit_and_tag').debug()
    VisitReads('test_non_source_fix_owes_no_read').debug()
    VisitReads('test_stale_census_holds_tag_after_sound_read').debug()


def t_completed_read_clears_debt():
    VisitReads('test_completed_read_clears_debt').debug()


def t_live_loop_first_after_emergency():
    VisitReads('test_live_loop_first_after_emergency').debug()
    VisitReads('test_router_replay_live_look_before_build_and_review').debug()


def t_all_recorded_fixes_get_reads():
    VisitReads('test_all_recorded_fixes_get_reads').debug()


def t_passing_visit_stays_green():
    VisitReads('test_passing_visit_stays_green').debug()


def main():
    tests = [t_visit_row_queues_independent_read, t_paperwork_holds_tag_not_visit,
             t_completed_read_clears_debt, t_live_loop_first_after_emergency, t_passing_visit_stays_green,
             t_all_recorded_fixes_get_reads]
    suite = unittest.TestSuite(unittest.FunctionTestCase(t) for t in tests)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
