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
        with patch.object(V, 'start_enqueue', side_effect=lambda *a: queued.append(a) or []):
            M.record_visit_row(root, F.MOD, 1, F.row('c2', mod_fixes=[extra]))
        self.assertEqual(len(queued), 1)

    def test_visit_row_queues_independent_read(self):
        import visit_fix_reads as V
        root = F.visit('visit_enqueue', F.mod_fixed())
        queued = []
        with patch.object(V, 'start_enqueue', side_effect=lambda *a, **k: queued.append(a) or []):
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

    def test_recording_returns_while_filing_waits(self):
        import threading
        import visit_fix_reads as V
        root = F.visit('visit_async_filing', F.mod_fixed())
        released, returned = threading.Event(), threading.Event()
        def blocked(*args, **kwargs):
            released.wait(6)  # technical guard for the planted synchronous call; longer than the return deadline below
            return []
        def record():
            M.record_visit_row(root, F.MOD, 1, F.mod_fixed()[1])
            returned.set()
        from types import SimpleNamespace
        with patch.object(M, '_not_own_repo', return_value=None), \
             patch.object(V, 'enqueue', side_effect=blocked), \
             patch.object(V, 'launch_helper', return_value='rm-visit-read-queue-fixture') as launched:
            worker = threading.Thread(target=record)
            worker.start()
            try:
                # the row's own site gate reads the findings log (0.6 s at 883 findings); a planted synchronous filing would hold 6 s
                self.assertTrue(returned.wait(3), 'record_visit_row waited for blocked filing')
                self.assertEqual(launched.call_count, 1)
            finally:
                released.set()
                worker.join(3)

    def test_inflight_helper_coalesces_requests(self):
        import fcntl
        import visit_fix_reads as V
        root = F.visit('visit_coalesced_filing', F.mod_fixed())
        lock_path, pending, _log = V.queue_paths(root, F.MOD, 1)
        with lock_path.open('a+') as other:
            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with patch.object(V, 'enqueue') as filing:
                V.drain(root, F.MOD, 1)
                filing.assert_not_called()
        calls = []
        def enqueue(*args):
            calls.append(args)
            if len(calls) == 1:
                V.request_enqueue(root, F.MOD, 1)  # another producer recorded a fix while this helper filed
            return []
        V.request_enqueue(root, F.MOD, 1)
        with patch.object(V, 'enqueue', side_effect=enqueue):
            V.drain(root, F.MOD, 1)
        self.assertEqual(len(calls), 2, 'the active helper lost a newly recorded fix')
        self.assertFalse(pending.exists())

    def test_helper_survives_the_visit_service(self):
        import visit_fix_reads as V
        import control as C
        from types import SimpleNamespace
        root = F.visit('visit_service_lifetime', F.mod_fixed())
        captured = []
        def launch(args, spec, **kwargs):
            captured.append((args, spec))
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        with patch.object(M, '_not_own_repo', return_value=None), patch.object(C, 'launch_unit', side_effect=launch):
            result = V.start_enqueue(root, F.MOD, 1)
        args, spec = captured[0]
        self.assertEqual(spec['family'], 'visit_read_queue')
        self.assertIn(spec['family'], C.FAMILIES)
        self.assertEqual(result['started'], spec['unit'])
        self.assertIn('drain', args)
        self.assertNotIn('BindsTo=', ' '.join(args))
        self.assertNotIn('PartOf=', ' '.join(args))
        self.assertNotIn('--provider', args)
        self.assertNotIn('--wait', args)

    def test_failed_filing_keeps_durable_intent(self):
        import visit_fix_reads as V
        root = F.visit('visit_filing_retry', F.mod_fixed())
        V.request_enqueue(root, F.MOD, 1)
        with patch.object(V, 'enqueue', side_effect=OSError('publication blocked')):
            with self.assertRaises(OSError):
                V.drain(root, F.MOD, 1)
        self.assertTrue(V.queue_paths(root, F.MOD, 1)[1].exists())
        with patch.object(V, 'enqueue', return_value=['read-job']):
            self.assertEqual(V.drain(root, F.MOD, 1, wait=True), ['read-job'])
        self.assertFalse(V.queue_paths(root, F.MOD, 1)[1].exists())
        with patch.object(V, 'launch_helper') as launch:
            self.assertIn('skipped', V.start_enqueue(root, F.MOD, 1))
            launch.assert_not_called()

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

    def test_a_driver_false_for_an_ended_read_chain_is_paperwork(self):
        import selftest_blind_readers_fix as B
        root = F.visit('visit_ended_read_false', F.mod_fixed(),
                       reviews=[B.fixed(F.READER, F.MOD_FIX['commit'], B.S1), B.fixed(B.R2, B.S1, B.S2)])
        summary = Path(root) / 'design/concepts' / F.MOD / 'version/in_game/visit_1/SUMMARY.md'
        summary.write_text(summary.read_text().replace('exit_met: true', 'exit_met: false'))
        ex = M.read_ingame_exit(root, F.MOD, 1)
        self.assertTrue(ex.get('fix_chain_ended'))
        self.assertEqual(ex['state'], 'met', ex['why'])
        self.assertTrue(ex['paperwork_why'])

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
        # The filing names its seat: the visit driver's service sets no RIMFLOW_SEAT, and cli.py refuses a filing
        # with no seat ('I cannot tell which seat I am'), so no read was ever queued (Pyrelands visit 1, 2026-12-10).
        self.assertIn('--seat', calls[1])
        self.assertEqual(calls[1][calls[1].index('--seat') + 1], 'BENCH')
        with patch.object(M, '_not_own_repo', return_value=None), patch.object(model, 'read', return_value=[]), \
             patch.object(model, 'replay', return_value=SimpleNamespace(items={job['item']:object()})), patch.object(V, 'offers', return_value=[job]):
            self.assertEqual(V.enqueue('/fixture', 'WMod', 1, run=run), [])
        self.assertEqual(len(calls),2)

    def test_a_published_filing_race_is_already_met(self):
        import visit_fix_reads as V
        import model
        from types import SimpleNamespace
        job = dict(item='RIMMANDRAKE_READ_VISIT_FIX_ABC1234_BESIDE_VISIT', title='reader',
                   effect=V.EFFECT + 'WMod 1 abc1234')
        def run(argv, **kw):
            return SimpleNamespace(returncode=0 if argv[-1] == 'hook' else 2,
                                   stdout='already exists', stderr='')
        with patch.object(M, '_not_own_repo', return_value=None), \
             patch.object(model, 'read', return_value=[]), \
             patch.object(model, 'replay', return_value=SimpleNamespace(items={})), \
             patch.object(V, 'offers', return_value=[job]), \
             patch.object(V, 'published_job', return_value=True, create=True):
            self.assertEqual(V.enqueue('/fixture', 'WMod', 1, run=run), [])
        with patch.object(M, '_not_own_repo', return_value=None), \
             patch.object(model, 'read', return_value=[]), \
             patch.object(model, 'replay', return_value=SimpleNamespace(items={})), \
             patch.object(V, 'offers', return_value=[job]), \
             patch.object(V, 'published_job', return_value=False, create=True):
            with self.assertRaises(OSError):
                V.enqueue('/fixture', 'WMod', 1, run=run)

    def test_no_owed_job_reads_no_ledger(self):
        # Waste read 108: the whole-ledger replay (119,003 events, 1.49 s on 2026-12-16) ran before offers() answered,
        # so a drain or sync visit that owed no read paid it for nothing.
        import visit_fix_reads as V
        import model
        with patch.object(M, '_not_own_repo', return_value=None), \
             patch.object(model, 'read', side_effect=AssertionError('ledger read with no owed job')) as read, \
             patch.object(V, 'offers', return_value=[]):
            self.assertEqual(V.enqueue('/fixture', 'WMod', 1, run=None), [])
        self.assertEqual(read.call_count, 0)

    def test_passing_visit_stays_green(self):
        self.assertEqual(F.ingame(F.ALL_PASS, name='unchanged_visit')['state'], 'met')


def t_visit_row_queues_independent_read():
    VisitReads('test_visit_row_queues_independent_read').debug()
    VisitReads('test_recording_returns_while_filing_waits').debug()
    VisitReads('test_inflight_helper_coalesces_requests').debug()
    VisitReads('test_helper_survives_the_visit_service').debug()
    VisitReads('test_failed_filing_keeps_durable_intent').debug()
    VisitReads('test_filing_reuses_ticket_lane_without_provider').debug()
    VisitReads('test_a_published_filing_race_is_already_met').debug()
    VisitReads('test_recorded_utility_visit_offers_reads').debug()


def t_paperwork_holds_tag_not_visit():
    VisitReads('test_paperwork_holds_tag_not_visit').debug()
    VisitReads('test_stale_census_deferred_only_after_visit_fix').debug()
    VisitReads('test_recorded_utility_exit_and_tag').debug()
    VisitReads('test_non_source_fix_owes_no_read').debug()
    VisitReads('test_stale_census_holds_tag_after_sound_read').debug()
    VisitReads('test_a_driver_false_for_an_ended_read_chain_is_paperwork').debug()


def t_completed_read_clears_debt():
    VisitReads('test_completed_read_clears_debt').debug()


def t_live_loop_first_after_emergency():
    VisitReads('test_live_loop_first_after_emergency').debug()
    VisitReads('test_router_replay_live_look_before_build_and_review').debug()


def t_all_recorded_fixes_get_reads():
    VisitReads('test_all_recorded_fixes_get_reads').debug()


def t_no_owed_job_reads_no_ledger():
    VisitReads('test_no_owed_job_reads_no_ledger').debug()


def t_passing_visit_stays_green():
    VisitReads('test_passing_visit_stays_green').debug()


def main():
    tests = [t_visit_row_queues_independent_read, t_paperwork_holds_tag_not_visit,
             t_completed_read_clears_debt, t_live_loop_first_after_emergency, t_passing_visit_stays_green,
             t_all_recorded_fixes_get_reads, t_no_owed_job_reads_no_ledger]
    suite = unittest.TestSuite(unittest.FunctionTestCase(t) for t in tests)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
