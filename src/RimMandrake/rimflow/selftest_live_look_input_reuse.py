#!/usr/bin/env python3
"""Disposable protocol fixtures for native-scene look reuse; no model or game."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image,PngImagePlugin
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parent.parent/'Utils')]
import judge_beside as J
import look_input_identity as I
import overmeasure as O


class Cases(unittest.TestCase):
    def context(self,actor='original-A',**more):return dict(stations={'map':1,'subjects':[actor],'pose':[2,3]},settings={'enabled':True},native={'health':100},**more)
    def stamp(self,actor='original-A',scene='scene-A',contract=None,**more):return I.identity(scene,contract or {'bars':['bar'],'captures':{'original':[1,1,3,3]}},self.context(actor,**more),criteria={'bar':'locked words'})
    def row(self,root,stamp,look,verdict='PASS',bars=('bar',)):
        bars=list(bars)
        return J.seal_verdict(str(root),'InputFixture',dict(look_id=look,mod='InputFixture',kind='live_game',version='0.1.0',commit='a'*40,loaded_build='same-build',mod_list_hash='same-list',scope=bars,passed=[{'clause':b} for b in bars] if verdict=='PASS' else [],refusals=[{'clause':b} for b in bars] if verdict=='REFUSE' else [],verdict=verdict,scene_input=stamp))
    def test_changed_native_inputs_owe_a_look(self):
        a=self.stamp();prior={'verdict':'PASS','build':'same-build','mod_list_hash':'same-list','scene_input':a}
        for current in (self.stamp(actor='original-B'),I.identity('scene-A',{'bars':['bar'],'captures':{'original':[2,1,3,3]}},self.context(),criteria={'bar':'locked words'}),I.identity('scene-A',{'bars':['bar'],'captures':{'original':[1,1,3,3]}},dict(self.context(),settings={'enabled':False}),criteria={'bar':'locked words'})):
            scope=J.compute_scope(['bar'],last_passes={'bar':prior},kind='live_game',current_build='same-build',mod_list_hash='same-list',scene_input=current)
            self.assertEqual(scope['owed'],['bar'])
        self.assertFalse(J.picture_look_valid(prior,'different-build','same-list',scene_input=a))
        self.assertFalse(J.picture_look_valid(prior,'same-build','different-list',scene_input=a))
    def test_same_inputs_keep_their_pass(self):
        a=self.stamp();prior={'verdict':'PASS','build':'same-build','mod_list_hash':'same-list','scene_input':a}
        self.assertTrue(J.picture_look_valid(prior,'same-build','same-list',scene_input=a))
        self.assertEqual(J.compute_scope(['bar'],last_passes={'bar':prior},kind='live_game',current_build='same-build',mod_list_hash='same-list',scene_input=a)['skipped'],['bar'])
        legacy=dict(prior);legacy.pop('scene_input')
        self.assertTrue(J.picture_look_valid(legacy,'same-build','same-list'))
        self.assertFalse(J.picture_look_valid(legacy,'same-build','same-list',scene_input=a))
    def test_pixel_identity_ignores_filenames_and_png_text(self):
        with tempfile.TemporaryDirectory() as t:
            a=Path(t,'worker-a.png');b=Path(t,'worker-b.png');c=Path(t,'changed.png');image=Image.new('RGBA',(3,4),(1,2,3,255));image.save(a)
            text=PngImagePlugin.PngInfo();text.add_text('worker','different-worker');image.save(b,pnginfo=text)
            self.assertEqual(I.pixel_identity(a),I.pixel_identity(b))
            Image.new('RGBA',(3,4),(1,2,4,255)).save(c);self.assertNotEqual(I.pixel_identity(a),I.pixel_identity(c))
    def test_scene_alias_alone_does_not_owe_another_look(self):
        original=self.stamp(scene='original-name')
        alias=self.stamp(scene='different-committed-name')
        self.assertEqual(alias,original)
        prior={'bar':{'verdict':'PASS','loaded_build':'same-build','mod_list_hash':'same-list','scene_input':original}}
        self.assertEqual(J.compute_scope(['bar'],last_passes=prior,kind='live_game',current_build='same-build',mod_list_hash='same-list',scene_input=alias)['owed'],[])
        findings=O.judge_look(['bar'],prior,lambda _: {'bar':'untouched'},owed=O._picture_look_owed({'kind':'live_game','loaded_build':'same-build','mod_list_hash':'same-list','scene_input':alias}))
        self.assertEqual(findings['over'],['bar'])

    def test_prior_pass_is_kept_per_native_scene(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);a=self.stamp();b=self.stamp(actor='original-B');self.row(root,a,'A');self.row(root,b,'B')
            got=J._prior_look_passes(str(root),'InputFixture','live_game','0.1.0',scene_input=a)
            self.assertEqual(got['bar']['look_id'],'A')
            self.assertEqual(got['bar']['scene_input'],a)
            self.row(root,b,'B-refuse','REFUSE')
            self.assertEqual(J._prior_look_passes(str(root),'InputFixture','live_game','0.1.0',scene_input=a)['bar']['look_id'],'A')
    def test_reuse_returns_the_original_seal_and_rejects_stale_inputs(self):
        native=self.context(captures=[{'name':'original','state':None,'pixels':{'size':[2,2],'rgba_sha256':'pix-a'}}]);contract={'bars':['bar'],'captures':{'original':[1,1,3,3]}}
        class Bridge:
            def look_input_context(self):return copy.deepcopy(native)
        with tempfile.TemporaryDirectory() as t:
            stamp=I.identity('scene-A',contract,native,criteria={'bar':'locked words'})
            original=self.row(Path(t),stamp,'original-A')
            self.row(Path(t),self.stamp(actor='B'),'other-scene')
            with patch.object(J,'_commit_json',return_value={'version':'0.1.0'}),patch.object(J,'_bar_words',return_value={'bar':'locked words'}):
                kwargs=dict(scene='scene-A',bridge=Bridge(),scene_contract=contract,current_build='same-build',mod_list_hash='same-list')
                before=J.read_sealed_verdicts(t,'InputFixture')
                found=J.reusable_live_look(t,'InputFixture','a'*40,**kwargs)
                self.assertEqual(found,original);self.assertTrue(J.valid_seal(found))
                self.assertEqual(J.read_sealed_verdicts(t,'InputFixture'),before)
                for key,value in (('current_build','changed-build'),('mod_list_hash','changed-list')):
                    self.assertIsNone(J.reusable_live_look(t,'InputFixture','a'*40,**dict(kwargs,**{key:value})))
                with self.assertRaises(J.CouldNotLook):
                    J.reusable_live_look(t,'InputFixture','a'*40,**dict(kwargs,mod_list_hash=None))
                with patch.object(J,'_bar_words',return_value={'bar':'changed locked words'}):
                    self.assertIsNone(J.reusable_live_look(t,'InputFixture','a'*40,**kwargs))
                native['captures'][0]['pixels']['rgba_sha256']='pix-b'
                self.assertIsNone(J.reusable_live_look(t,'InputFixture','a'*40,**kwargs))
                native['captures'][0]['pixels']['rgba_sha256']='pix-a'
                native['native']['health']=0
                self.assertIsNone(J.reusable_live_look(t,'InputFixture','a'*40,**kwargs))
                native['native']['health']=100
                self.row(Path(t),stamp,'later-refusal','REFUSE')
                self.assertIsNone(J.reusable_live_look(t,'InputFixture','a'*40,**kwargs))

    def test_reuse_retains_the_original_archived_seal(self):
        native=self.context();contract={'bars':['bar'],'captures':{'original':[1,1,3,3]}}
        class Bridge:
            def look_input_context(self):return copy.deepcopy(native)
        with tempfile.TemporaryDirectory() as t:
            stamp=I.identity('scene-A',contract,native,criteria={'bar':'locked words'})
            original=self.row(Path(t),stamp,'archived-A')
            current=Path(t,'design/concepts/InputFixture/version/judge_looks/verdicts.jsonl')
            archived=Path(t,'design/concepts/InputFixture/version/previous/0.1.0/judge_looks/verdicts.jsonl')
            archived.parent.mkdir(parents=True);current.rename(archived)
            with archived.open("a") as rows:rows.write("null\n")
            archived_text=archived.read_text()
            with patch.object(J,'_commit_json',return_value={'version':'0.2.0'}),patch.object(J,'_bar_words',return_value={'bar':'locked words'}):
                result=J.reusable_live_look(t,'InputFixture','b'*40,scene='scene-A',bridge=Bridge(),scene_contract=contract,current_build='same-build',mod_list_hash='same-list')
                self.assertEqual(result,original);self.assertTrue(J.valid_seal(result))
                self.assertFalse(current.exists())
                self.assertEqual(archived.read_text(),archived_text)

    def test_reuse_rejects_distinct_partial_seals_and_writes_no_verdict(self):
        native=self.context();contract={'bars':['bar-a','bar-b'],'captures':{'original':[1,1,3,3]}}
        criteria={'bar-a':'locked a','bar-b':'locked b'}
        class Bridge:
            def look_input_context(self):return copy.deepcopy(native)
        with tempfile.TemporaryDirectory() as t:
            stamp=I.identity('scene-A',contract,native,criteria=criteria)
            self.row(Path(t),stamp,'partial-A',bars=['bar-a'])
            self.row(Path(t),stamp,'partial-B',bars=['bar-b'])
            before=J.read_sealed_verdicts(t,'InputFixture')
            with patch.object(J,'_commit_json',return_value={'version':'0.1.0'}),patch.object(J,'_bar_words',return_value=criteria):
                kwargs=dict(scene='scene-A',bridge=Bridge(),scene_contract=contract,current_build='same-build',mod_list_hash='same-list')
                self.assertIsNone(J.reusable_live_look(t,'InputFixture','a'*40,**kwargs))
                self.assertEqual(J.read_sealed_verdicts(t,'InputFixture'),before)
                whole=self.row(Path(t),stamp,'whole-AB',bars=['bar-a','bar-b'])
                before_whole=J.read_sealed_verdicts(t,'InputFixture')
                found=J.reusable_live_look(t,'InputFixture','a'*40,**kwargs)
                self.assertEqual(found,whole);self.assertTrue(J.valid_seal(found))
                self.assertEqual(J.read_sealed_verdicts(t,'InputFixture'),before_whole)

    def test_scope_and_overmeasure_agree(self):
        a=self.stamp();b=self.stamp(actor='original-B');prior={'bar':{'verdict':'PASS','commit':'a'*40,'loaded_build':'same-build','mod_list_hash':'same-list','scene_input':a}}
        for stamp,over in ((a,['bar']),(b,[])):
            current={'kind':'live_game','loaded_build':'same-build','mod_list_hash':'same-list','scene_input':stamp}
            result=O.judge_look(['bar'],prior,lambda rows:{'bar':'untouched'},owed=O._picture_look_owed(current))
            self.assertEqual(result['over'],over)
    def test_producer_context_is_checked_by_actual_look(self):
        native=self.context();calls=[]
        class Bridge:
            def look_input_context(self):calls.append('native');return copy.deepcopy(native)
        with tempfile.TemporaryDirectory() as t:
            def inputs(root,mod,kind,commit,**kw):
                self.assertEqual(kw['scene_input'],I.identity('scene-A',{'bars':['bar'],'captures':{'original':[1,1,3,3]}},native,criteria={'bar':'locked words'}))
                raise StopIteration('source context reached scope')
            table={'bars':[{'id':'bar','text':'locked words'}]}
            with patch.object(J,'look_inputs',side_effect=inputs),patch.object(J,'_commit_json',return_value=table),patch.object(J,'_bar_words',return_value={'bar':'locked words'}):
                with self.assertRaisesRegex(StopIteration,'source context reached scope'):
                    J.look(t,'InputFixture','live_game','a'*40,'opus',None,scene='scene-A',router_fx={'binds':False},look_options={'bridge':Bridge(),'scene_contract':{'bars':['bar'],'captures':{'original':[1,1,3,3]}},'deployed_build':'same-build','mod_list_hash':'same-list'})
            self.assertEqual(calls,['native'])


    def test_disk_overmeasure_keeps_intervening_scene_histories_separate(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);a=self.stamp();b=self.stamp(actor='original-B')
            self.row(root,a,'A');self.row(root,b,'B');self.row(root,a,'A-again')
            with patch.object(O,'table',return_value=({'bars':[],'tests':{}},[])),patch.object(O,'_look_relate',return_value=lambda rows:{k:'untouched' for k in rows}):
                looks=O.disk_looks(str(root),'InputFixture','0.1.0')
            findings=[O.judge_look(r['scope'],r['prior_passes'],r['relate'],walk_passes=r['walk_passes'],owed=r['owed']) for r in looks]
            self.assertEqual([r['over'] for r in findings],[[],[],['bar']])
    def test_absent_or_caller_supplied_context_cannot_make_a_digest(self):
        for value in (None,{},[],float('nan')):
            with self.assertRaises((ValueError,TypeError)):I.identity('scene',{'bars':['bar']},value,criteria={'bar':'locked words'})
            with self.assertRaises((ValueError,TypeError)):I.identity('scene',{'bars':['bar']},I.settled_context(value),criteria={'bar':'locked words'})
        self.assertNotEqual(I.settled_context({}),I.settled_context({'captures':[]}))
        self.assertEqual(I.settled_context({'captures':[None]}),{'captures':[None]})
        with self.assertRaisesRegex(J.Refused,'program computes'):
            J.look('/fixture','InputFixture','live_game','a'*40,'opus',None,router_fx={'binds':False},look_options={'scene_input':'caller-forced-new-digest'})
    def test_native_scene_change_after_scope_refuses_before_model(self):
        first=self.context();calls=[]
        class Bridge:
            def look_input_context(self):
                calls.append('native');return copy.deepcopy(first if len(calls)==1 else dict(first,native={'health':0}))
        with tempfile.TemporaryDirectory() as t:
            contract={'bars':['bar'],'captures':{'original':[1,1,3,3]}}
            def runlook(root,req,room,scope,role,bars,judge,**kw):
                launch=J.judge_launch_spec(room,'live_game',model='opus')
                return judge({'bars':bars,'look_id':'fixture','files':[]},launch,None)
            with patch.object(J,'look_inputs',return_value=({},['bar'],{'bar':'locked words'})),patch.object(J,'_commit_json',return_value={'bars':[]}),patch.object(J,'_bar_words',return_value={'bar':'locked words'}),patch.object(J,'look_store',return_value=t),patch.object(J,'_room_parent',return_value=t),patch.object(J,'run_look',side_effect=runlook),patch.object(J,'_judge_process',side_effect=AssertionError('model must not launch')):
                with self.assertRaisesRegex(J.CouldNotLook,'changed after scope'):
                    J.look(t,'InputFixture','live_game','a'*40,'opus',None,scene='scene-A',router_fx={'binds':False},look_options={'bridge':Bridge(),'scene_contract':contract,'deployed_build':'same-build','mod_list_hash':'same-list'})
    def test_declared_animated_read_field_between_two_reads_is_not_a_scene_change(self):
        """GSS visit 3 (Steve1, 2026-12-13): a live fallen wire's writhing end (fallen_lays TipNow/OutNow) moves in real time on
        a paused map, so every look at sc_fallen_wire_curve_look stopped as 'changed after scope'. A field the committed
        contract declares animated is masked in the in-run recheck; an undeclared field, or any other change, still refuses."""
        def ctx(tip_now,tip='(99.74,179.86)'):
            lays='{seed=1} => [Pts=[(1,2)], Tip=%s, TipNow=%s, OutNow=(0.99,-0.16)]' % (tip,tip_now)
            return dict(self.context(),state_reads=[{'name':'fallen_lays','state':None,'data':{'values':{'lays':lays}}}])
        animated={'bars':['bar'],'captures':{'original':[1,1,3,3]},'animated_reads':{'fallen_lays':['TipNow','OutNow']}}
        for bad in ({'fallen_lays':['TipNow']},{'map':'TipNow'},{'map':['Tip Now']}):     # an unread state, not a list, not a name
            with self.assertRaisesRegex(J.Refused,'animated_reads'):
                J.check_scene_contract({'bars':['bar'],'captures':{'original':[1,1,3,3]},'state_reads':['map'],'animated_reads':bad})
        J.check_scene_contract({'bars':['bar'],'captures':{'original':[1,1,3,3]},'state_reads':['map'],'animated_reads':{'map':['TipNow']}})
        # Across looks, the seal still identifies the exact native reading.
        criteria={'bar':'locked words'}
        self.assertNotEqual(
            I.identity('scene-A',animated,ctx('(99.73,179.83)'),criteria=criteria),
            I.identity('scene-A',animated,ctx('(99.70,179.71)'),criteria=criteria),
        )
        plain={'bars':['bar'],'captures':{'original':[1,1,3,3]}}
        for contract,second,refuses in ((animated,ctx('(99.70,179.71)'),False),(animated,ctx('(99.70,179.71)',tip='(98.00,179.86)'),True),
                                        (plain,ctx('(99.70,179.71)'),True)):
            calls=[]
            class Bridge:
                def look_input_context(self):
                    calls.append(1);return copy.deepcopy(ctx('(99.73,179.83)') if len(calls)==1 else second)
            with tempfile.TemporaryDirectory() as t:
                def runlook(root,req,room,scope,role,bars,judge,**kw):
                    launch=J.judge_launch_spec(room,'live_game',model='opus')
                    return judge({'bars':bars,'look_id':'fixture','files':[]},launch,None)
                with patch.object(J,'look_inputs',return_value=({},['bar'],{'bar':'locked words'})),patch.object(J,'_commit_json',return_value={'bars':[]}),patch.object(J,'_bar_words',return_value={'bar':'locked words'}),patch.object(J,'look_store',return_value=t),patch.object(J,'_room_parent',return_value=t),patch.object(J,'run_look',side_effect=runlook),patch.object(J,'_judge_process',side_effect=StopIteration('reached the judge')):
                    with self.assertRaisesRegex(J.CouldNotLook if refuses else StopIteration,'changed after scope' if refuses else 'reached the judge'):
                        J.look(t,'InputFixture','live_game','a'*40,'opus',None,scene='scene-A',router_fx={'binds':False},look_options={'bridge':Bridge(),'scene_contract':contract,'deployed_build':'same-build','mod_list_hash':'same-list'})
    def test_water_shimmer_between_two_captures_is_not_a_scene_change(self):
        def ctx(h,size=(2,2),health=100):
            return dict(self.context(),native={'health':health},captures=[{'name':'water','state':None,'pixels':{'size':list(size),'rgba_sha256':h}}])
        contract={'bars':['bar'],'captures':{'original':[1,1,3,3]}}
        exact_a=I.identity('scene-A',contract,ctx('shimmer-a'),criteria={'bar':'locked words'})
        exact_b=I.identity('scene-A',contract,ctx('shimmer-b'),criteria={'bar':'locked words'})
        self.assertNotEqual(exact_a,exact_b)
        for second,refuses in ((ctx('shimmer-b'),False),(ctx('shimmer-b',health=0),True),(ctx('shimmer-b',size=(3,3)),True)):
            calls=[]
            seen_inputs=[]
            class Bridge:
                def look_input_context(self):
                    calls.append(1);return copy.deepcopy(ctx('shimmer-a') if len(calls)==1 else second)
            with tempfile.TemporaryDirectory() as t:
                def inputs(root,mod,kind,commit,**kw):
                    seen_inputs.append(kw.get('scene_input'))
                    return {},['bar'],{'bar':'locked words'}
                def runlook(root,req,room,scope,role,bars,judge,**kw):
                    seen_inputs.append(kw.get('scene_input'))
                    launch=J.judge_launch_spec(room,'live_game',model='opus')
                    return judge({'bars':bars,'look_id':'fixture','files':[]},launch,None)
                with patch.object(J,'look_inputs',side_effect=inputs),patch.object(J,'_commit_json',return_value={'bars':[]}),patch.object(J,'_bar_words',return_value={'bar':'locked words'}),patch.object(J,'look_store',return_value=t),patch.object(J,'_room_parent',return_value=t),patch.object(J,'run_look',side_effect=runlook),patch.object(J,'_judge_process',side_effect=StopIteration('reached the judge')):
                    with self.assertRaisesRegex(J.CouldNotLook if refuses else StopIteration,'changed after scope' if refuses else 'reached the judge'):
                        J.look(t,'InputFixture','live_game','a'*40,'opus',None,scene='scene-A',router_fx={'binds':False},look_options={'bridge':Bridge(),'scene_contract':contract,'deployed_build':'same-build','mod_list_hash':'same-list'})
                self.assertEqual(seen_inputs,[exact_a,exact_a])
    def test_ordinary_native_producer_context_contains_pixels_and_reads(self):
        with tempfile.TemporaryDirectory() as t:
            png=Path(t,'capture.png');Image.new('RGBA',(2,2),(1,2,3,255)).save(png)
            class Ordinary(J.LiveEvidence):
                def identity(self):return ('fixture-build','fixture-list')
                def pause(self):pass
                def read_tick(self):return 12
                def scene_fingerprint(self):return 'native-original-fingerprint'
                def site_census(self):
                    import site_watch as SW
                    return SW.quiet_fixture(tick=12)
                def take_capture(self,name):return {'path':str(png)}
                def read_state(self,name):return {'original':'actor-A','health':100}
            live=Ordinary(t,'InputFixture','Fixture',{'captures':{'original':[1,1,2,2]},'state_reads':['original']},t,None,'a'*40)
            context=live.look_input_context()
            self.assertEqual(context['captures'][0]['pixels'],I.pixel_identity(png))
            self.assertEqual(context['state_reads'][0]['data']['original'],'actor-A')


    def test_native_context_is_preserved_in_the_official_seal(self):
        # Reuse the existing disposable official-look fixture, with its fake
        # model/bridge. This is protocol evidence, never a mod acceptance.
        import selftest_report_cards as T
        root,sha,table=T._make_mod_repo()
        with tempfile.TemporaryDirectory() as room:
            bridge=T.FakeBridge(build='fixture-build',tick=12,fp='original-fingerprint')
            lock=T.FakeGameLock('fixture-holder')
            stamp=self.stamp()
            def runner(**kw):return {'verdict_obj':{'verdict':'PASS'},'usage':{'input_tokens':1,'output_tokens':1,'cache_creation_input_tokens':0,'cache_read_input_tokens':0}}
            result=J.run_look(root,{'mod':T.MOD,'kind':'live_game','sha':sha,'game':'ArchBig'},room,['B1'],'roles/live_look.md',{'B1':'works'},runner,test_table=table,bridge=bridge,game_lock=lock,scene_contract={'captures':['original']},deployed_build='fixture-build',scene_input=stamp)
            self.assertTrue(J.valid_seal(result))
            self.assertEqual(result['scene_input'],stamp)


def t_changed_native_inputs_owe_a_look():return unittest.TestSuite([Cases('test_changed_native_inputs_owe_a_look')])
def t_same_inputs_keep_their_pass():return unittest.TestSuite([Cases('test_same_inputs_keep_their_pass'),Cases('test_pixel_identity_ignores_filenames_and_png_text'),Cases('test_scene_alias_alone_does_not_owe_another_look'),Cases('test_prior_pass_is_kept_per_native_scene'),Cases('test_reuse_returns_the_original_seal_and_rejects_stale_inputs'),Cases('test_reuse_retains_the_original_archived_seal'),Cases('test_reuse_rejects_distinct_partial_seals_and_writes_no_verdict')])
def t_scope_and_overmeasure_agree():return unittest.TestSuite([Cases('test_scope_and_overmeasure_agree'),Cases('test_disk_overmeasure_keeps_intervening_scene_histories_separate')])
def t_producer_context_is_checked():return unittest.TestSuite([Cases('test_producer_context_is_checked_by_actual_look'),Cases('test_absent_or_caller_supplied_context_cannot_make_a_digest'),Cases('test_native_scene_change_after_scope_refuses_before_model'),Cases('test_water_shimmer_between_two_captures_is_not_a_scene_change'),Cases('test_declared_animated_read_field_between_two_reads_is_not_a_scene_change'),Cases('test_ordinary_native_producer_context_contains_pixels_and_reads'),Cases('test_native_context_is_preserved_in_the_official_seal')])
def main():
    r=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([t_changed_native_inputs_owe_a_look(),t_same_inputs_keep_their_pass(),t_scope_and_overmeasure_agree(),t_producer_context_is_checked()]))
    print('live look inputs worst=%d limit=0 cases=%d'%(len(r.failures)+len(r.errors),r.testsRun));return int(not r.wasSuccessful())
if __name__=='__main__':raise SystemExit(main())
