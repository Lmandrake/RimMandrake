#!/usr/bin/env python3
"""Disposable protocol fixtures: a sealed live look stands for its scene and bars until the scene, its staging or the bar words change; no model or game."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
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
    def test_changed_subject_or_bar_owes_a_look(self):
        """A different staged subject, a different committed capture of the scene, or changed bar words: the look never saw it."""
        a=self.stamp();prior={'verdict':'PASS','build':'same-build','mod_list_hash':'same-list','scene_input':a}
        for current in (self.stamp(actor='original-B'),I.identity('scene-A',{'bars':['bar'],'captures':{'original':[2,1,3,3]}},self.context(),criteria={'bar':'locked words'}),I.identity('scene-A',{'bars':['bar'],'captures':{'original':[1,1,3,3]}},self.context(),criteria={'bar':'changed locked words'})):
            scope=J.compute_scope(['bar'],last_passes={'bar':prior},kind='live_game',current_build='same-build',mod_list_hash='same-list',scene_input=current)
            self.assertEqual(scope['owed'],['bar'])
        staged = dict(prior, scene_input=self.stamp(checks=['check-A']))
        scope = J.compute_scope(['bar'], last_passes={'bar': staged}, kind='live_game',
                                current_build='same-build', mod_list_hash='same-list',
                                scene_input=self.stamp(checks=['check-B']))
        self.assertEqual(scope['owed'], ['bar'])
        self.assertTrue(J.picture_look_valid(prior,'different-build','same-list',scene_input=a))
        self.assertTrue(J.picture_look_valid(prior,'same-build','different-list',scene_input=a))
    def test_build_and_list_are_provenance(self):
        prior={'verdict':'PASS','loaded_build':'old','mod_list_hash':'old-list','scene_input':self.stamp()}
        current={'kind':'live_game','loaded_build':'new','mod_list_hash':'new-list','scene_input':self.stamp()}
        scope=J.compute_scope(['bar'],last_passes={'bar':prior},kind='live_game',current_build='new',mod_list_hash='new-list',scene_input=self.stamp())
        self.assertEqual(scope['skipped'],['bar'])
        self.assertEqual(O._picture_look_owed(current)({'bar':prior}),{})
        # Source membership alone cannot describe how this scene's reading changed.
        with patch.object(J,'_commit_json',return_value={'bars':[{'id':'bar'}]}),patch.object(J,'_item_touched_since',return_value=True):
            relation=O._look_relate('.', 'InputFixture', {}, 'new-commit', picture=True)
            self.assertEqual(relation({'bar':dict(prior,commit='old-commit')}),{'bar':'untouched'})
            self.assertEqual(relation({'bar':dict(prior,commit='old-commit',source='his_walk')}),{'bar':'touched'})
        sealed=dict(prior,sealed=True,kind='live_game',passed=[{'clause':'bar'}])
        self.assertEqual(J.card_looks_complete(['bar'],[sealed],'now',kind='live_game',current_build='new'),(True,[]))

    def test_named_change_sets_aside_only_named_bars(self):
        with tempfile.TemporaryDirectory() as root:
            original=self.row(Path(root),self.stamp(),'original',bars=('bar','kept'))
            for change,why in (('', 'moves the subject'), ('Kernel.cs: renderer', '')):
                with self.assertRaises(J.Refused):
                    J.set_aside_look(root,'InputFixture','original',['bar'],change,why)
            with self.assertRaises(J.Refused):
                J.set_aside_look(root,'InputFixture','original',['absent'],'Kernel.cs: renderer','moves the subject')
            self.assertEqual(J.main(['set-aside','InputFixture','--look-id','original','--bar','bar','--change','Kernel.cs: renderer','--why','moves the subject'],root=root),0)
            records=J.read_sealed_verdicts(root,'InputFixture')
            self.assertEqual(records[0],original)
            self.assertTrue(J.valid_seal(records[-1]))
            self.assertEqual(records[-1]['set_aside']['change'],'Kernel.cs: renderer')
            prior=J._prior_look_passes(root,'InputFixture','live_game','0.1.0',scene_input=self.stamp())
            self.assertEqual(set(prior),{'kept'})
            self.assertEqual(J.card_looks_complete(['bar','kept'],records,'now',kind='live_game',current_build='new'),(False,['bar']))
            state={}
            for record in records: O._apply_verdict_to_prior(state,record)
            self.assertEqual(set(state),{'kept'})
            with patch.object(O,'table',return_value=({'bars':[],'tests':{}},[])),patch.object(O,'_look_relate',return_value=lambda rows:{k:'untouched' for k in rows}):
                looks=O.disk_looks(root,'InputFixture','0.1.0')
            self.assertEqual([r['look_id'] for r in looks],['original'])

    def test_same_inputs_keep_their_pass(self):
        a=self.stamp();prior={'verdict':'PASS','build':'same-build','mod_list_hash':'same-list','scene_input':a}
        self.assertTrue(J.picture_look_valid(prior,'same-build','same-list',scene_input=a))
        self.assertEqual(J.compute_scope(['bar'],last_passes={'bar':prior},kind='live_game',current_build='same-build',mod_list_hash='same-list',scene_input=a)['skipped'],['bar'])
        legacy=dict(prior);legacy.pop('scene_input')
        self.assertTrue(J.picture_look_valid(legacy,'same-build','same-list'))
        self.assertFalse(J.picture_look_valid(legacy,'same-build','same-list',scene_input=a))
    def test_readings_decide_nothing(self):
        """Pixels, ticks, state-read values, settings values, fingerprints and worker/session names a producer returns
        never enter the identity: a sealed pass of the scene stands across them (the owner's ruling of 2026-12-15)."""
        a=self.stamp();prior={'bar':{'verdict':'PASS','loaded_build':'same-build','mod_list_hash':'same-list','scene_input':a}}
        moved=dict(self.context(),settings={'enabled':False},native={'health':0},tick=99,scene_fingerprint='fp-other',session='worker-b',
                   captures=[{'name':'original','pixels':{'size':[2,2],'rgba_sha256':'one-pixel-changed'}}],
                   state_reads=[{'name':'original','data':{'TipNow':'(1,2)'}}])
        b=I.identity('scene-A',{'bars':['bar'],'captures':{'original':[1,1,3,3]}},moved,criteria={'bar':'locked words'})
        self.assertEqual(a,b)
        self.assertEqual(J.compute_scope(['bar'],last_passes=prior,kind='live_game',current_build='same-build',mod_list_hash='same-list',scene_input=b)['skipped'],['bar'])
        self.assertTrue(I.is_current(a))
    def test_moved_readings_between_scope_and_judge_reach_the_judge(self):
        """No recheck between scope and judge: the game moving under a paused scene (water shimmer, a writhing wire end,
        a tick) does not stop the look (it stopped GSS sc_fallen_wire_curve_look, Steve1, 2026-12-13)."""
        calls=[]
        class Bridge:
            def look_input_context(self):
                calls.append(1);return dict(self_ctx,tick=len(calls),captures=[{'pixels':{'rgba_sha256':str(len(calls))}}])
        self_ctx=self.context()
        contract={'bars':['bar'],'captures':{'original':[1,1,3,3]}}
        with tempfile.TemporaryDirectory() as t:
            def runlook(root,req,room,scope,role,bars,judge,**kw):
                return judge({'bars':bars,'look_id':'fixture','files':[]},J.judge_launch_spec(room,'live_game',model='opus'),None)
            with patch.object(J,'look_inputs',return_value=({},['bar'],{'bar':'locked words'})),patch.object(J,'_commit_json',return_value={'bars':[]}),patch.object(J,'_bar_words',return_value={'bar':'locked words'}),patch.object(J,'look_store',return_value=t),patch.object(J,'_room_parent',return_value=t),patch.object(J,'run_look',side_effect=runlook),patch.object(J,'_judge_process',side_effect=StopIteration('reached the judge')):
                with self.assertRaisesRegex(StopIteration,'reached the judge'):
                    J.look(t,'InputFixture','live_game','a'*40,'opus',None,scene='scene-A',router_fx={'binds':False},look_options={'bridge':Bridge(),'scene_contract':contract,'deployed_build':'same-build','mod_list_hash':'same-list'})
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
    def test_reuse_returns_the_original_seal_and_rejects_another_scene_or_bar(self):
        original_states = {'before': {'stations': ['map']}}
        native = self.context(states=original_states, captures=[
            {'name': 'original', 'state': None, 'pixels': {'size': [2, 2], 'rgba_sha256': 'pix-a'}}])
        contract={'bars':['bar'],'captures':{'original':[1,1,3,3]}}
        class Bridge:
            def look_input_context(self):return copy.deepcopy(native)
        with tempfile.TemporaryDirectory() as t:
            stamp=I.identity('scene-A',contract,native,criteria={'bar':'locked words'})
            original=self.row(Path(t),stamp,'original-A')
            self.row(Path(t),self.stamp(actor='B', states=original_states),'other-scene')
            with patch.object(J,'_commit_json',return_value={'version':'0.1.0'}),patch.object(J,'_bar_words',return_value={'bar':'locked words'}):
                kwargs=dict(scene='scene-A',bridge=Bridge(),scene_contract=contract,current_build='same-build',mod_list_hash='same-list')
                before=J.read_sealed_verdicts(t,'InputFixture')
                found=J.reusable_live_look(t,'InputFixture','a'*40,**kwargs)
                self.assertEqual(found,original);self.assertTrue(J.valid_seal(found))
                self.assertEqual(J.read_sealed_verdicts(t,'InputFixture'),before)
                for key,value in (('current_build','changed-build'),('mod_list_hash','changed-list')):
                    self.assertEqual(J.reusable_live_look(t,'InputFixture','a'*40,**dict(kwargs,**{key:value})),original)
                with self.assertRaises(J.CouldNotLook):
                    J.reusable_live_look(t,'InputFixture','a'*40,**dict(kwargs,mod_list_hash=None))
                with patch.object(J,'_bar_words',return_value={'bar':'changed locked words'}):
                    self.assertIsNone(J.reusable_live_look(t,'InputFixture','a'*40,**kwargs))
                native['captures'][0]['pixels']['rgba_sha256']='pix-b';native['native']['health']=0     # readings moved: the pass stands
                self.assertEqual(J.reusable_live_look(t,'InputFixture','a'*40,**kwargs),original)
                native['states'] = {'after': {'stations': ['map']}}
                changed = I.identity('scene-A', contract, native, criteria={'bar': 'locked words'})
                scope = J.compute_scope(['bar'], last_passes={'bar': original}, kind='live_game',
                                        current_build='same-build', mod_list_hash='same-list', scene_input=changed)
                self.assertEqual(scope['owed'], ['bar'])
                self.assertIsNone(J.reusable_live_look(t, 'InputFixture', 'a'*40, **kwargs))
                native['states'] = original_states
                native['stations']['subjects']=['original-B']                                          # another subject staged
                self.assertIsNone(J.reusable_live_look(t,'InputFixture','a'*40,**kwargs))
                native['stations']['subjects']=['original-A']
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

    def test_an_archived_old_stamp_pass_stands_for_overmeasure(self):
        """A previous version's pass whose stamp was made before the ruling is recomputed from its commit there too."""
        contract={'bars':['bar'],'captures':{'original':[1,1,3,3]}};words={'bar':'locked words'}
        now=I.identity('scene-A',contract,I.LIVE_EVIDENCE,criteria=words)
        with tempfile.TemporaryDirectory() as t:
            J.seal_verdict(t,'InputFixture',dict(look_id='legacy-0.0.9',mod='InputFixture',kind='live_game',version='0.0.9',commit='c'*40,scene='scene-A',loaded_build='same-build',mod_list_hash='same-list',scope=['bar'],passed=[{'clause':'bar'}],refusals=[],verdict='PASS',scene_input='sha256:'+'0'*64))
            vd=Path(t,'design/concepts/InputFixture/version');archived=vd/'previous/0.0.9/judge_looks/verdicts.jsonl'
            archived.parent.mkdir(parents=True);(vd/'judge_looks/verdicts.jsonl').rename(archived)
            self.row(Path(t),now,'current')
            J._SCENE_INPUT_AT.clear()
            with patch.object(J,'scene_contract_at',return_value=contract),patch.object(J,'_commit_json',return_value={'version':'0.1.0'}),patch.object(J,'_bar_words',return_value=words), \
                 patch.object(O,'table',return_value=({'bars':[],'tests':{}},[])),patch.object(O,'_look_relate',return_value=lambda rows:{k:'untouched' for k in rows}):
                looks=O.disk_looks(t,'InputFixture','0.1.0')
            J._SCENE_INPUT_AT.clear()
            self.assertEqual([O.judge_look(r['scope'],r['prior_passes'],r['relate'],walk_passes=r['walk_passes'],owed=r['owed'])['over'] for r in looks],[['bar']])
    def test_scope_and_overmeasure_agree(self):
        a=self.stamp();b=self.stamp(actor='original-B');prior={'bar':{'verdict':'PASS','commit':'a'*40,'loaded_build':'same-build','mod_list_hash':'same-list','scene_input':a}}
        for stamp,over in ((a,['bar']),(b,[])):
            current={'kind':'live_game','loaded_build':'same-build','mod_list_hash':'same-list','scene_input':stamp}
            result=O.judge_look(['bar'],prior,lambda rows:{'bar':'untouched'},owed=O._picture_look_owed(current))
            self.assertEqual(result['over'],over)
        for key,value in (('loaded_build','different-build'),('mod_list_hash','different-list')):
            current={'kind':'live_game','loaded_build':'same-build','mod_list_hash':'same-list','scene_input':a}
            current[key]=value
            self.assertEqual(O.judge_look(['bar'],prior,lambda rows:{'bar':'untouched'},owed=O._picture_look_owed(current))['over'],['bar'])
        walk={'bar':{'verdict':'PASS','commit':'a'*40}}
        current={'kind':'live_game','loaded_build':'different-build','mod_list_hash':'different-list','scene_input':b}
        self.assertEqual(O.judge_look(['bar'],{},lambda rows:{'bar':'untouched'},walk_passes=walk,owed=O._picture_look_owed(current))['over'],['bar'])
        self.assertEqual(J.compute_scope(['bar'],round_scope=set(),walk_passes=walk,touched=lambda *_:False,kind='live_game',current_build='different-build',mod_list_hash='different-list',scene_input=b)['skipped'],['bar'])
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
        with self.assertRaises(ValueError):I.identity('scene',{'bars':['bar']},{'tick':1,'captures':[]},criteria={'bar':'locked words'})
        with self.assertRaisesRegex(J.Refused,'program computes'):
            J.look('/fixture','InputFixture','live_game','a'*40,'opus',None,router_fx={'binds':False},look_options={'scene_input':'caller-forced-new-digest'})
    def test_ordinary_producer_reads_no_game_for_its_identity(self):
        class Ordinary(J.LiveEvidence):
            def __getattribute__(self,name):
                if name in ('pause','read_tick','scene_fingerprint','take_capture','read_state','identity','call'):
                    raise AssertionError('the identity read the game: '+name)
                return object.__getattribute__(self,name)
        with tempfile.TemporaryDirectory() as t:
            live=Ordinary(t,'InputFixture','Fixture',{'captures':{'original':[1,1,2,2]},'state_reads':['original']},t,None,'a'*40)
            self.assertEqual(live.look_input_context(),I.LIVE_EVIDENCE)

    def test_a_stamp_from_before_the_ruling_stands_by_its_own_commit(self):
        """A seal whose stamp held readings keeps its pass: its identity is recomputed from its commit's contract and words."""
        contract={'bars':['bar'],'captures':{'original':[1,1,3,3]}};words={'bar':'locked words'}
        now=I.identity('scene-A',contract,I.LIVE_EVIDENCE,criteria=words)
        with tempfile.TemporaryDirectory() as t:
            legacy=J.seal_verdict(t,'InputFixture',dict(look_id='legacy',mod='InputFixture',kind='live_game',version='0.1.0',commit='c'*40,scene='scene-A',loaded_build='same-build',mod_list_hash='same-list',scope=['bar'],passed=[{'clause':'bar'}],refusals=[],verdict='PASS',scene_input='sha256:'+'0'*64))
            J._SCENE_INPUT_AT.clear()
            with patch.object(J,'scene_contract_at',return_value=contract),patch.object(J,'_commit_json',return_value={'version':'0.1.0'}),patch.object(J,'_bar_words',return_value=words):
                got=J._prior_look_passes(t,'InputFixture','live_game','0.1.0',scene_input=now)
                self.assertEqual(got['bar']['look_id'],'legacy')
                self.assertEqual(J.read_sealed_verdicts(t,'InputFixture'),[legacy])          # the sealed record is unchanged
                class Bridge:
                    def look_input_context(self):return dict(I.LIVE_EVIDENCE)
                self.assertEqual(J.reusable_live_look(t,'InputFixture','a'*40,scene='scene-A',bridge=Bridge(),scene_contract=contract,current_build='same-build',mod_list_hash='same-list'),legacy)
            J._SCENE_INPUT_AT.clear()
            with patch.object(J,'scene_contract_at',return_value=contract),patch.object(J,'_commit_json',return_value={'version':'0.1.0'}),patch.object(J,'_bar_words',return_value={'bar':'other words then'}):
                self.assertEqual(J._prior_look_passes(t,'InputFixture','live_game','0.1.0',scene_input=now),{})
            J._SCENE_INPUT_AT.clear()
            # An unreadable old commit cannot establish that the judge saw today's contract.
            def read_commit(root, commit, path):
                if commit == legacy['commit']:
                    raise J.CouldNotLook('historical commit unavailable')
                return {'version': '0.1.0', 'scenes': {'scene-A': contract}}

            with patch.object(J, '_commit_json', side_effect=read_commit), patch.object(J, '_bar_words', return_value=words):
                prior = J._prior_look_passes(t, 'InputFixture', 'live_game', '0.1.0', scene_input=now)
                scope = J.compute_scope(['bar'], last_passes=prior, kind='live_game',
                                        current_build='same-build', mod_list_hash='same-list', scene_input=now)
                self.assertEqual(scope['owed'], ['bar'])
                self.assertIsNone(J.reusable_live_look(
                    t, 'InputFixture', 'a'*40, scene='scene-A', bridge=Bridge(), scene_contract=contract,
                    current_build='same-build', mod_list_hash='same-list'))
            J._SCENE_INPUT_AT.clear()
            # the over-measurement reader agrees: a new look of the same scene after the old-stamp pass re-measured it
            self.row(Path(t),now,'after-legacy')
            with patch.object(J,'scene_contract_at',return_value=contract),patch.object(J,'_commit_json',return_value={'version':'0.1.0'}),patch.object(J,'_bar_words',return_value=words), \
                 patch.object(O,'table',return_value=({'bars':[],'tests':{}},[])),patch.object(O,'_look_relate',return_value=lambda rows:{k:'untouched' for k in rows}):
                looks=O.disk_looks(t,'InputFixture','0.1.0')
            self.assertEqual([O.judge_look(r['scope'],r['prior_passes'],r['relate'],walk_passes=r['walk_passes'],owed=r['owed'])['over'] for r in looks],[[],['bar']])
            J._SCENE_INPUT_AT.clear()

    def test_unrecomputable_old_stamp_keeps_its_stamp(self):
        """A saved-family look or unreadable commit from before 2026-12-15 keeps its old stamp and matches no new look."""
        old_stamp='sha256:'+'0'*64
        contract={'bars':['bar'],'captures':{'original':[1,1,3,3]}}
        saved_contract=dict(contract,saved_family={'schema':1})
        words={'bar':'locked words'}
        now=I.identity('scene-A',contract,I.LIVE_EVIDENCE,criteria=words)
        with tempfile.TemporaryDirectory() as t:
            rec=J.seal_verdict(t,'InputFixture',dict(look_id='legacy-sf',mod='InputFixture',kind='live_game',version='0.1.0',commit='c'*40,scene='scene-A',loaded_build='same-build',mod_list_hash='same-list',scope=['bar'],passed=[{'clause':'bar'}],refusals=[],verdict='PASS',scene_input=old_stamp))
            J._SCENE_INPUT_AT.clear()
            with patch.object(J,'scene_contract_at',return_value=saved_contract),patch.object(J,'_commit_json',return_value={'version':'0.1.0'}),patch.object(J,'_bar_words',return_value=words):
                self.assertEqual(J.record_scene_input(t,'InputFixture',rec),old_stamp)
                self.assertEqual(J._prior_look_passes(t,'InputFixture','live_game','0.1.0',scene_input=now),{})
            J._SCENE_INPUT_AT.clear()
            with patch.object(J,'scene_contract_at',side_effect=J.CouldNotLook('unreadable commit')):
                self.assertEqual(J.record_scene_input(t,'InputFixture',rec),old_stamp)
                self.assertEqual(J._prior_look_passes(t,'InputFixture','live_game','0.1.0',scene_input=now),{})
            J._SCENE_INPUT_AT.clear()

    def test_native_context_is_preserved_in_the_official_seal(self):
        # Reuse the existing disposable official-look fixture, with its fake
        # model/bridge. This is protocol evidence, never a mod acceptance.
        import selftest_report_cards as T
        root,sha,table=T._make_mod_repo()
        with tempfile.TemporaryDirectory() as room:
            bridge=T.FakeBridge(build='fixture-build',tick=12,fp='original-fingerprint')
            lock=T.FakeGameLock('fixture-holder')
            stamp=self.stamp()
            def runner(**kw):return {'verdict_obj':{'verdict':'PASS','passed':[{'clause':c,'evidence':list(kw['packet']['files'])} for c in kw['packet']['scope']]},'usage':{'input_tokens':1,'output_tokens':1,'cache_creation_input_tokens':0,'cache_read_input_tokens':0}}
            result=J.run_look(root,{'mod':T.MOD,'kind':'live_game','sha':sha,'game':'ArchBig'},room,['B1'],'roles/live_look.md',{'B1':'works'},runner,test_table=table,bridge=bridge,game_lock=lock,scene_contract={'captures':['original']},deployed_build='fixture-build',scene_input=stamp)
            self.assertTrue(J.valid_seal(result))
            import refusal_contract as RCON
            self.assertEqual(result["criterion_hashes"], {"B1": RCON.criterion_hash("works")})
            self.assertEqual(result['scene_input'],stamp)


def t_changed_subject_or_bar_owes_a_look():return unittest.TestSuite([Cases('test_changed_subject_or_bar_owes_a_look')])
def t_criterion_hashes_are_provenance():return unittest.TestSuite([Cases('test_native_context_is_preserved_in_the_official_seal'),Cases('test_same_inputs_keep_their_pass')])
def t_build_and_list_are_provenance():return unittest.TestSuite([Cases('test_build_and_list_are_provenance')])
def t_named_change_sets_aside_only_named_bars():return unittest.TestSuite([Cases('test_named_change_sets_aside_only_named_bars')])
def t_readings_decide_nothing():return unittest.TestSuite([Cases('test_readings_decide_nothing'),Cases('test_reuse_returns_the_original_seal_and_rejects_another_scene_or_bar'),Cases('test_ordinary_producer_reads_no_game_for_its_identity'),Cases('test_moved_readings_between_scope_and_judge_reach_the_judge')])
def t_same_inputs_keep_their_pass():return unittest.TestSuite([Cases('test_same_inputs_keep_their_pass'),Cases('test_scene_alias_alone_does_not_owe_another_look'),Cases('test_prior_pass_is_kept_per_native_scene'),Cases('test_reuse_retains_the_original_archived_seal'),Cases('test_reuse_rejects_distinct_partial_seals_and_writes_no_verdict'),Cases('test_a_stamp_from_before_the_ruling_stands_by_its_own_commit'),Cases('test_unrecomputable_old_stamp_keeps_its_stamp')])
def t_scope_and_overmeasure_agree():return unittest.TestSuite([Cases('test_scope_and_overmeasure_agree'),Cases('test_an_archived_old_stamp_pass_stands_for_overmeasure'),Cases('test_disk_overmeasure_keeps_intervening_scene_histories_separate')])
def t_producer_context_is_checked():return unittest.TestSuite([Cases('test_producer_context_is_checked_by_actual_look'),Cases('test_absent_or_caller_supplied_context_cannot_make_a_digest'),Cases('test_native_context_is_preserved_in_the_official_seal')])
def main():
    r=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([t_build_and_list_are_provenance(),t_named_change_sets_aside_only_named_bars(),t_criterion_hashes_are_provenance(),t_changed_subject_or_bar_owes_a_look(),t_readings_decide_nothing(),t_same_inputs_keep_their_pass(),t_scope_and_overmeasure_agree(),t_producer_context_is_checked()]))
    print('live look inputs worst=%d limit=0 cases=%d'%(len(r.failures)+len(r.errors),r.testsRun));return int(not r.wasSuccessful())
if __name__=='__main__':raise SystemExit(main())
