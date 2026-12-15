#!/usr/bin/env python3
"""Separate game permission from saved-range acceptance; no game or bridge."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'rimflow')]
os.environ.setdefault('RM_UNDER_SELFTEST','1')
import range_live as RL
import report_cards as RC
import mod_built as MB
import maturation as M
import site_watch
# site_watch: the recorder reads the game's quiet readings over a PASS or FAIL row's run (a quiet fake journal here)
M.SITE_READER = lambda game, since, until: [site_watch.quiet_fixture(at=since)]


def specification():
    return dict(mod='Example',null_ticks=120,scenes=[dict(name='quiet',bars=['a'],size=[20,20],disturbs=['none'],interferers=['fire'])])


class OrderedRangeTests(unittest.TestCase):
    def test_game_permission_does_not_require_a_rehearsal(self):
        complete={card:(RC.COMPLETE,'verified') for card in RC.CARDS}
        plan=dict(state='OK',landed=True,runs={'check':'quiet'})
        with patch.object(RC,'rehearsal_read',return_value=dict(state='REFUSED',why=['no range exists'])) as rehearsal:
            actual=RC.live_gate('.', 'Example',fast_add=False,fx_states=lambda m:complete,
                fx_plan=lambda m:plan,fx_built=lambda m:dict(state=MB.BUILT))
        self.assertEqual(actual['state'],RC.GATE_OPEN)
        rehearsal.assert_not_called()
        for card in ('offline_build','blind_challenge'):
            missing=dict(complete,**{card:(RC.OPEN,'not complete')})
            result=RC.live_gate('.', 'Example',fast_add=False,fx_states=lambda m:missing,
                fx_plan=lambda m:plan,fx_built=lambda m:dict(state=MB.BUILT))
            self.assertEqual(result['state'],RC.GATE_REFUSED)
        for built,plan_state in ((MB.NOT_BUILT,'OK'),(MB.BUILT,'REFUSED'),('COULD NOT LOOK','OK')):
            result=RC.live_gate('.', 'Example',fast_add=False,fx_states=lambda m:complete,
                fx_plan=lambda m:dict(plan,state=plan_state),fx_built=lambda m:dict(state=built,faults=[],why='planted unread'))
            self.assertNotEqual(result['state'],RC.GATE_OPEN)

    def test_rehearsal_obeys_game_permission_before_bridge(self):
        for verb in ('rehearse','plant-fire'):
            for state in (RC.GATE_REFUSED,RC.CNL):
                with self.subTest(verb=verb,state=state), tempfile.TemporaryDirectory() as tmp, \
                     patch.object(RL,'ROOT',Path(tmp)), \
                     patch.object(RL,'config',return_value=specification()), \
                     patch.object(RL,'input_hash',return_value='current'), \
                     patch.object(RL,'record_path',return_value=Path(tmp)/'rehearsal.json'), \
                     patch.object(RC,'live_gate',return_value=dict(state=state,why=['build not finished'],path='finish offline')) as gate, \
                     patch.object(RL,'runtime_mod_list',side_effect=AssertionError('game read before gate')),patch.object(RL,'put_back_standalone_settings') as loaded, patch('scene.open',side_effect=AssertionError('bridge before gate')) as opened, \
                     contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(RL.main([verb,'Example','--game','ArchBig']),2)
                    gate.assert_called_once()
                    loaded.assert_not_called();opened.assert_not_called()

    def test_visit_requires_current_complete_saved_range(self):
        # A locally fresh-looking record does not replace the full reader's
        # scene/bar/save checks. Refuse before consulting the live game.
        for state,why in [('REFUSED','UNRUN'),('REFUSED','scene bars differ'),
                          ('REFUSED','incomplete saved range'),('COULD NOT LOOK','unread save')]:
            with self.subTest(why=why), tempfile.TemporaryDirectory() as tmp, \
                 patch.object(RL,'ROOT',Path(tmp)), \
                 patch.object(RL,'config',return_value=specification()), \
                 patch.object(RL,'input_hash',return_value='current'), \
                 patch.object(RL,'record_path',return_value=Path(tmp)/'rehearsal.json'), \
                 patch.object(RC,'live_gate',return_value=dict(state=RC.GATE_OPEN,why=[])), \
                 patch.object(RL,'read_gate',return_value=dict(state=state,why=[why],path='rehearse Example')) as saved, \
                 patch.object(RL,'needs_rebuild',return_value=False), \
                 patch.object(RL,'runtime_mod_list',side_effect=AssertionError('game read before gate')),patch.object(RL,'put_back_standalone_settings') as loaded, patch('scene.open',side_effect=AssertionError('bridge before gate')) as opened, \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(RL.main(['visit','Example','--game','ArchBig']),2)
                saved.assert_called_once();loaded.assert_not_called();opened.assert_not_called()
                refusal = json.loads(output.getvalue())
                self.assertIn(why, refusal['why'])
                self.assertIn('rehearse Example', refusal['why'])

    def test_early_rows_wait_for_complete_saved_range(self):
        row=dict(test='check',verdict='PASS',outcome='SUCCESS',game='ArchBig',mod_sha='build',
                 at='2026-12-12T10:00:00Z',before_visit=1)
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(M,'LIVE_GATE',None), \
             patch.object(RC,'live_gate',return_value=dict(state=RC.GATE_OPEN,why=[])), \
             patch.object(RC,'rehearsal_read',return_value=dict(state='REFUSED',why=['UNRUN quiet'],path='rehearse Example')) as saved, \
             patch.object(M,'record_early_row',return_value=row) as record, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(M.main(['--root',tmp,'live-row','Example','--item','I','--row',json.dumps(row)]),2)
            saved.assert_called_once();record.assert_not_called()

    def test_authorized_pass_row_records_with_complete_range(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(M,'LIVE_GATE',None), \
             patch.object(RC,'live_gate',return_value=dict(state=RC.GATE_OPEN,why=[])), \
             patch.object(RC,'rehearsal_read',return_value=dict(state='OK',why=[])) as saved, \
             contextlib.redirect_stdout(io.StringIO()) as output:
            base = Path(M.mod_dir(tmp,'Example'))
            (base/'version').mkdir(parents=True)
            (base/M.RECORD).write_text(json.dumps(dict(stage='offline_build',moves=[])))
            (base/'version/test_table.json').write_text(json.dumps(
                dict(tests=dict(check=dict(id='check',kind='live_minimal',stage='6')))))
            row = dict(test='check',verdict='PASS',outcome='SUCCESS',game='ArchBig',mod_sha='build',
                       command='range read quiet',evidence='original-run.json',site_checked=True,held=[],run_started=1.0,
                       mod_hash='hash',game_build='1.7',active_mods=['ludeon.rimworld'],tier='small')
            result = M.main(['--root',tmp,'live-row','Example','--item','I','--row',json.dumps(row)])
            self.assertEqual(result,0,output.getvalue())
            saved.assert_called_once()
            written = [json.loads(line) for line in (base/M.EARLY_FILE).read_text().splitlines()]
            self.assertEqual(len(written),1)
            self.assertEqual({key: written[0][key] for key in row},row)

    def test_authorized_nonpass_rows_record_with_incomplete_range(self):
        # Exercise the real append path, with actual apparatus/mod evidence.
        for verdict,outcome in [('UNMEASURED','APPARATUS FAULT'),('uNmEaSuReD','ENVIRONMENT FAULT'),('fail','MOD FAILURE')]:
            with self.subTest(verdict=verdict),tempfile.TemporaryDirectory() as tmp, \
                 patch.object(M,'LIVE_GATE',None), \
                 patch.object(RC,'live_gate',return_value=dict(state=RC.GATE_OPEN,why=[])) as permission, \
                 patch.object(RC,'rehearsal_read',return_value=dict(state='REFUSED',why=['INCOMPLETE quiet'],path='rehearse Example')) as saved, \
                 contextlib.redirect_stdout(io.StringIO()):
                base=Path(M.mod_dir(tmp,'Example'));(base/'version').mkdir(parents=True)
                (base/M.RECORD).write_text(json.dumps(dict(stage='offline_build',moves=[])))
                (base/'version/test_table.json').write_text(json.dumps(dict(tests=dict(check=dict(id='check',kind='live_minimal',stage='6')))))
                row=dict(test='check',verdict=verdict,outcome=outcome,game='ArchBig',mod_sha='build',
                    command='range read quiet',evidence='original-run.json',site_checked=True,held=[],run_started=1.0,
                    mod_hash='hash',game_build='1.7',active_mods=['ludeon.rimworld'],tier='small')
                self.assertEqual(M.main(['--root',tmp,'live-row','Example','--item','I','--row',json.dumps(row)]),0)
                permission.assert_called_once();saved.assert_not_called()
                written=[json.loads(line) for line in (base/M.EARLY_FILE).read_text().splitlines()]
                self.assertEqual(len(written),1)
                self.assertEqual(written[0]['verdict'].upper(),verdict.upper())
                self.assertEqual(written[0]['outcome'],outcome)

    def test_every_row_verdict_requires_readable_game_authorization(self):
        for verdict in ('PASS','pAsS','FAIL','UNMEASURED'):
            for state in (RC.GATE_REFUSED,RC.CNL):
                with self.subTest(verdict=verdict,state=state),tempfile.TemporaryDirectory() as tmp, \
                     patch.object(M,'LIVE_GATE',None), \
                     patch.object(RC,'live_gate',return_value=dict(state=state,why=['authorization closed'],path='finish cards')) as permission, \
                     patch.object(RC,'acceptance_gate',return_value=dict(state=RC.GATE_OPEN,why=[])) as acceptance, \
                     patch.object(M,'record_early_row') as record,contextlib.redirect_stdout(io.StringIO()):
                    row=dict(test='check',verdict=verdict)
                    self.assertEqual(M.main(['--root',tmp,'live-row','Example','--item','I','--row',json.dumps(row)]),2)
                    permission.assert_called_once();acceptance.assert_not_called();record.assert_not_called()

    def test_mixed_case_pass_still_requires_complete_saved_range(self):
        for state in ('REFUSED','COULD NOT LOOK'):
            with self.subTest(state=state),tempfile.TemporaryDirectory() as tmp, \
                 patch.object(M,'LIVE_GATE',None), \
                 patch.object(RC,'live_gate',return_value=dict(state=RC.GATE_OPEN,why=[])), \
                 patch.object(RC,'rehearsal_read',return_value=dict(state=state,why=['INCOMPLETE quiet'],path='rehearse Example')) as saved, \
                 patch.object(M,'record_early_row') as record,contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(M.main(['--root',tmp,'live-row','Example','--item','I','--row',json.dumps(dict(test='check',verdict='pAsS'))]),2)
                saved.assert_called_once();record.assert_not_called()


if __name__=='__main__':
    result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(OrderedRangeTests))
    print('ordered range gate worst=%d failed promises; limit=0; cases=%d'%(len(result.failures)+len(result.errors),result.testsRun),flush=True)
    sys.exit(0 if result.wasSuccessful() else 1)
