#!/usr/bin/env python3
"""Read the shipped recovery wrapper against preflight, cancellation and corrupt restore edges."""
import copy
import unittest
from types import SimpleNamespace
import scene_recovery as R

class Session:
    def __init__(self):
        self.calls=[]; self.settings={'one':'False','new_field':'17.25'}
        self.state={'tick':41,'mapId':7,'things':[{'id':'Pawn1','def':'Muffalo','x':3,'z':4,'stackCount':1}]}
        self.saves={}; self.paused=True; self.fail_load=False; self.corrupt=False; self.fail_setting=False; self.truncate=False; self.volatile=False; self.log=[]; self.lose_markers=False
    def call(self,tool,**kw):
        self.calls.append((tool,copy.deepcopy(kw)))
        if tool=='jawa/drain_log':return {'success':True,'totalInBuffer':len(self.log),'messages':copy.deepcopy(self.log[-kw['limit']:])}
        if tool=='jawa/static_call':
            if not self.lose_markers:self.log.append({'type':kw['method'],'text':kw['args']})
            return {'success':True}
        if tool=='rimbridge/get_bridge_status':return {'state':{'paused':self.paused}}
        if tool=='rimworld/pause_game':self.paused=kw['pause'];return {'success':True}
        if tool=='rimworld/get_game_info':return {'ticksGame':self.state['tick']}
        if tool=='jawa/map_info':return {'success':True,'mapId':self.state['mapId'],'tile':13,'sizeX':250,'sizeZ':250}
        if tool=='jawa/list_things':
            rows=copy.deepcopy(self.state['things']); rows=rows[:kw['limit']]
            if self.volatile:
                for row in rows:row.update(label='transient '+str(len(self.calls)),selected=len(self.calls)%2==0)
            return {'success':True,'things':rows,'countMatched':len(self.state['things']),'isCompleteList':not self.truncate and len(rows)==len(self.state['things'])}
        if tool=='jawa/mod_settings_field':
            if kw['action']=='list':return {'success':True,'fields':[{'name':k,'type':'String','kind':'static','value':v} for k,v in self.settings.items()]}
            if kw['action']=='set':
                if self.fail_setting and kw['field']=='one':return {'success':False}
                self.settings[kw['field']]=kw['value'];return {'success':True}
        if tool=='rimworld/save_game':self.saves[kw['saveName']]=copy.deepcopy(self.state);return {'success':True}
        if tool=='rimworld/load_game_ready':
            if self.fail_load:return {'success':False}
            self.state=copy.deepcopy(self.saves[kw['saveName']]);
            if self.corrupt:self.state['things'][0]['id']='replaced-pawn'
            return {'success':True}
        raise AssertionError((tool,kw))

class Recovery(unittest.TestCase):
    def make(self):
        s=Session(); events=[]; t=SimpleNamespace(session=s,anchor=(1,2),_record=lambda *a:None)
        return t,s,events
    def run_protected(self,t,events,fn):
        return R.protect(t,fn,scene='sc_recovery_test',concept='concept',record=lambda *a:events.append(a))
    def test_preflight_is_inside_checkpoint_and_restores_all_actual_settings(self):
        t,s,events=self.make(); baseline=copy.deepcopy(s.state)
        def preflight_then_scene():
            self.assertTrue(s.saves); self.assertTrue(hasattr(t,'_lscrub_recovery'))
            s.state['things'].append({'id':'Fixture2','def':'Muffalo'});s.settings['new_field']='99';t.anchor=(8,9)
            t._lscrub_recovery.hold='owner_review'
            return 123
        self.assertEqual(self.run_protected(t,events,preflight_then_scene),123)
        self.assertEqual(s.state,baseline);self.assertEqual(s.settings,{'one':'False','new_field':'17.25'});self.assertEqual(t.anchor,(1,2))
        self.assertEqual(events[0][0],'scene-begin');self.assertEqual(events[-1][0],'scene-hold');self.assertFalse(hasattr(t,'_lscrub_recovery'))
        self.assertTrue(any(name.endswith('_review') for name in s.saves))
    def test_cancellation_restores_and_preserves_cancellation(self):
        t,s,events=self.make(); baseline=copy.deepcopy(s.state)
        def interrupted():s.state['tick']=99;s.settings['one']='True';raise KeyboardInterrupt('cancelled')
        with self.assertRaises(KeyboardInterrupt):self.run_protected(t,events,interrupted)
        self.assertEqual(s.state,baseline);self.assertEqual(s.settings['one'],'False');self.assertEqual(events[-1][0],'scene-end')
    def test_restore_failure_leaves_recovery_open(self):
        for fault in ('fail_load','corrupt','fail_setting'):
            with self.subTest(fault=fault):
                t,s,events=self.make()
                def broken():s.settings['one']='True';s.paused=False;setattr(s,fault,True)
                with self.assertRaises(R.RecoveryError):self.run_protected(t,events,broken)
                self.assertNotIn('scene-end',[a[0] for a in events]);self.assertTrue(t._lscrub_recovery.error);self.assertTrue(s.paused)
    def test_failed_restoration_does_not_mask_original(self):
        t,s,events=self.make()
        def broken():s.fail_load=True;raise KeyboardInterrupt('original')
        with self.assertRaisesRegex(KeyboardInterrupt,'original'):self.run_protected(t,events,broken)
        self.assertTrue(t._lscrub_recovery.error)
    def test_truncated_identity_prevents_scene(self):
        t,s,events=self.make();s.truncate=True;called=[]
        with self.assertRaises(R.RecoveryError):self.run_protected(t,events,lambda:called.append(True))
        self.assertEqual(called,[])
    def test_nested_protection_borrows_original_checkpoint(self):
        t,s,events=self.make()
        def outer():
            checkpoint=t._lscrub_recovery
            self.run_protected(t,events,lambda:self.assertIs(t._lscrub_recovery,checkpoint))
        self.run_protected(t,events,outer)
        self.assertEqual([e[0] for e in events],['scene-begin','scene-end'])
    def test_render_and_selection_noise_does_not_refuse_identity(self):
        t,s,events=self.make();s.volatile=True
        self.run_protected(t,events,lambda:None)
        self.assertEqual(events[-1][0],'scene-end')
    def test_cleanup_log_failure_preserves_body_cancellation(self):
        import selftest_leaningscrub as M
        t,s,events=self.make()
        def work():
            def cancelled():
                s.lose_markers=True
                raise KeyboardInterrupt('original body cancellation')
            M.V._stable(t,cancelled)
        with self.assertRaisesRegex(KeyboardInterrupt,'original body cancellation'):
            self.run_protected(t,events,work)
        self.assertEqual(events[-1][0],'scene-end')
    def test_review_checkpoint_precedes_cleanup_and_is_not_overwritten(self):
        t,s,events=self.make()
        def work():
            s.state['things'].append({'id':'Fixture2','def':'Muffalo','x':4,'z':4,'stackCount':1})
            t._lscrub_recovery.hold='owner_review'
            t._lscrub_recovery.finish_observation()
            s.state['things'].pop()
        self.run_protected(t,events,work)
        review=next(v for k,v in s.saves.items() if k.endswith('_review'))
        self.assertEqual(len(review['things']),2)
    def test_missing_log_tap_cannot_run_scene_and_still_restores(self):
        import scene_log_guard as L
        t,s,events=self.make();s.lose_markers=True;called=[]
        with self.assertRaises(L.LogError):self.run_protected(t,events,lambda:called.append(True))
        self.assertEqual(called,[]);self.assertEqual(events[-1][0],'scene-end')
        self.assertFalse(hasattr(t,'_lscrub_recovery'))
    def test_catalog_mutative_entries_are_protected_before_preflight(self):
        import selftest_leaningscrub as M
        functions=dict(M.V.suite.chains)
        self.assertEqual(getattr(functions['scene_dripping'],'_lscrub_scene_id',None),'sc_dripping')
        self.assertFalse(hasattr(functions['scene_route_observer'],'_lscrub_scene_id'))
        self.assertFalse(hasattr(functions['scene_stall_wait'],'_lscrub_scene_id'))
        game=M.Fake(); t=M.TestContext(game,anchor=(100,100)); records=[]
        real_prep=M.V._prep; real_record=M.V.SCENE_RECORD
        def preflight(context,*args,**kwargs):
            self.assertTrue(hasattr(context,'_lscrub_recovery'))
            self.assertTrue(game.saves)
            game.weather='ChangedByPreflight'
            raise KeyboardInterrupt('preflight interruption')
        M.V._prep=preflight;M.V.SCENE_RECORD=lambda *a:records.append(a)
        try:
            with self.assertRaisesRegex(KeyboardInterrupt,'preflight interruption'):
                functions['scene_dripping'](t)
        finally:
            M.V._prep=real_prep;M.V.SCENE_RECORD=real_record
        self.assertEqual(game.weather,'RM_ScrubWind')
        self.assertEqual([r[0] for r in records],['scene-begin','scene-end'])
    def test_base_stamper_fake_keeps_native_species_in_base(self):
        import selftest_leaningscrub as M
        self.assertIn('RM_Thunderstep',M.Fake().stamper_layers()['base'])
        self.assertEqual(M.Fake(['no_base_stamper']).stamper_layers()['base'],[])
    def test_declaration_needs_no_bridge(self):
        t=SimpleNamespace(session=None)
        self.assertEqual(self.run_protected(t,[],lambda:'declared'),'declared')

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Recovery)
    result=unittest.TextTestRunner().run(suite)
    print('scene recovery worst=%d escaped restoration failures; limit=0; cases=%d' % (len(result.failures)+len(result.errors),result.testsRun))
    raise SystemExit(not result.wasSuccessful())
