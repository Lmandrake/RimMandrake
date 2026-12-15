"""Explicit offline native-transport fixtures, never a game/mod acceptance.

Only FreshLookFixture in a disposable temp tree receives a synthetic REFUSE
ledger row; no real judge is launched and no PASS/capture of the mod is forged.
"""
import contextlib,copy,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import saved_family_look as F

COMMIT='a'*40
MOD='FreshLookFixture'
FRAME=dict(bars=['fixture_bar'],capture_with='screen',saved_family=dict(schema=1,
    settings_types=['Fixture.Settings'],checks=['fixture_check'],range_scene='fixture_range',stations={
    'original_a':dict(map_path=['maps','a'],rect_path=['rects','a'],subjects={'actor':['ids','a']}),
    'original_b':dict(map_path=['maps','b'],rect_path=['rects','b'],subjects={'actor':['ids','b']})},
    states={'before':dict(stations=['original_a','original_b'],allow_absent=[])}))
STAGED=dict(maps=dict(a=dict(mapId=1,tile=11,size=[250,250],biome='FixtureBiome'),b=dict(mapId=2,tile=22,size=[100,100],biome='FixtureBiome')),
    rects=dict(a=[12,14,10,10],b=[50,60,6,7]),ids=dict(a='OriginalA1',b='OriginalB1'))


class Native:
    """Exact setup/read/capture replies; it simulates no mod decision."""
    def __init__(self,folder):
        self.folder=folder;self.current=1;self.tick=42;self.paused=False;self.calls=[];self.counter=0;self.setting=True;self.providers=[]
        self.capture_colors = {1: (80, 20, 30), 2: (160, 20, 30)}
        self.rows={1:[dict(id='OriginalA1',def_='FixtureA',x=15,z=16,stackCount=1,hitPoints=100,spawned=True,rot=0)],2:[dict(id='OriginalB1',def_='FixtureB',x=51,z=62,stackCount=1,hitPoints=100,spawned=True,rot=0)]}  # the companion omits a null field (Steve1 2026-12-13)
        for rows in self.rows.values():
            for row in rows:row['def']=row.pop('def_')
        self.complete=True;self.drift=False;self.build=('native-build','native-mod-list');self.process=dict(pid=123,start='offline-fixture');self.lock='owned-generation';self.judges=0
    def receipt(self):
        """What jawa/running_mods answers (JawaBenchReceipt.cs; scene_recorded.json): `loaded.utc` is the moment of THIS reading,
        so it differs on every read; `ticksGame` and `state` are the live clock; `operation` is the call's own timing."""
        self.receipts=getattr(self,'receipts',0)+1
        loaded=dict(schema='loaded_receipt/1',utc='2026-12-14T19:05:%02d.%07dZ'%(self.receipts%60,self.receipts),gameKey='fixture.game',pid=self.process['pid'],processStartedUtc=self.process['start'],
            listFingerprint=self.build[1],listCount=1,mods=[dict(packageId='fixture.mod',state='LOADED',assemblies=[dict(name='Fixture',mvid=self.build[0],fileHoldsLoadedCode=True,fileWrittenUtc='2026-12-14T18:00:00.0000000Z')])])
        return dict(success=True,count=1,loaded=loaded,packageIds=['fixture.mod'],state=dict(tick=self.tick+self.receipts,paused=False),ticksGame=self.tick+self.receipts,operation={'duration':self.counter+self.receipts})
    def call(self,tool,**args):
        self.calls.append((tool,copy.deepcopy(args)))
        if tool=='rimworld/pause_game':self.paused=args['pause'];return dict(success=True)
        if tool=='rimbridge/get_bridge_status':return dict(success=True,state=dict(paused=self.paused))
        if tool=='rimworld/get_game_info':return dict(success=True,ticksGame=self.tick)
        if tool=='jawa/running_mods':return self.receipt()
        if tool=='rimworld/get_camera_state':return dict(success=True,fixtureCamera='raw-native-camera-reply')
        if tool=='jawa/set_current_map':
            assert args['mapId'] in (1,2);self.current=args['mapId'];return dict(success=True)
        if tool=='jawa/map_info':
            m=STAGED['maps']['a' if self.current==1 else 'b'];return dict(success=True,mapId=m['mapId'],tile=m['tile'],sizeX=m['size'][0],sizeZ=m['size'][1],mapBiome=m['biome'],operation={'duration':self.counter})
        if tool=='jawa/list_things':
            assert args['includePawns'] is True and args['limit']==F.J.EVERY_THING
            x,z,w,h=map(int,args['rect'].split(','));rows=[dict(r,selected=bool(self.counter%2),label='volatile label '+str(self.counter)) for r in self.rows[self.current] if x<=r['x']<x+w and z<=r['z']<z+h]
            self.counter+=1;return dict(success=True,things=rows,isCompleteList=self.complete)
        if tool=='jawa/mod_settings_field':
            assert args==dict(typeName='Fixture.Settings',action='list')
            return dict(success=True,fields=[dict(name='enabled',type='Boolean',value=self.setting)])
        if tool=='rimworld/screenshot_cell_rect':
            self.counter+=1;p=self.folder/('offline_native_transport_capture_'+str(self.counter)+'.png')
            from PIL import Image,PngImagePlugin
            metadata=PngImagePlugin.PngInfo();metadata.add_text('OFFLINE_TRANSPORT_FIXTURE',str(self.counter)+'/'+self.process['start'])
            Image.new('RGB', (1, 1), self.capture_colors[self.current]).save(p, pnginfo=metadata)
            if self.drift:self.tick+=1
            return dict(success=True,path=str(p))
        raise AssertionError('unrequested native operation: '+tool)


@contextlib.contextmanager
def harness(frame=None,gate='OPEN'):
    with tempfile.TemporaryDirectory(prefix='saved-look-offline-') as tmp:
        root=Path(tmp);native=Native(root);session=SimpleNamespace(id='original-fixture-session',hand=object(),_insession=True,_look=native.call)
        document=dict(scenes={'fixture_scene':copy.deepcopy(frame or FRAME)})
        def look(repo,mod,kind,commit,model,runner,**kw):
            native.judges+=1;options=kw['look_options'];live=options['bridge']
            native.providers.append(kw['provider']);assert kind=='live_game' and live.bridge.session is session
            evidence=F.J.gather_live_evidence(options['scene_contract'],live,native.build[0]);native.looked=dict(evidence=evidence,options=options)
            # A synthetic REFUSE in a temporary fixture ledger tests transport
            # and official ledger linkage. It never claims a mod has passed.
            row=dict(look_id='OFFLINE-TRANSPORT-FIXTURE',kind='live_game',mod=mod,commit=commit,game=kw['game'],scene=kw['scene'],loaded_build=native.build[0],mod_list_hash=native.build[1],tick_start=evidence['tick_start'],tick_end=live.read_tick(),scope=['fixture_bar'],verdict='REFUSE',void=False)
            return F.J.seal_verdict(repo,mod,row)
        with contextlib.ExitStack() as s:
            s.enter_context(patch.object(F.RC,'live_gate',return_value=dict(state=gate,why=['fixture gate'])))
            s.enter_context(patch.object(F.J,'published_commit',side_effect=lambda r,c:COMMIT))
            table=dict(tests={'fixture_check':dict(range_scene='fixture_range',file='src/RimMandrake/'+MOD+'/saved_range.py',entry='read',command='python3 src/RimMandrake/Utils/range_live.py visit '+MOD+' --game <free-game> --scene fixture_range')},bars=[dict(id='fixture_bar',decides=['fixture_check'])])
            s.enter_context(patch.object(F.J,'_commit_json',side_effect=lambda root,sha,path:table if path.endswith('test_table.json') else document))
            s.enter_context(patch.object(F.J,'_held_game',return_value=('FixtureGame','FixtureGame')))
            s.enter_context(patch.object(F.J.LiveEvidence,'identity',side_effect=lambda:native.build))
            s.enter_context(patch.object(F.J.LiveEvidence,'process',side_effect=lambda:copy.deepcopy(native.process)))
            s.enter_context(patch.object(F.J.LiveEvidence,'holder',side_effect=lambda g:native.lock))
            s.enter_context(patch.object(F.J.LiveEvidence,'site_census',side_effect=lambda:F.J.SW.quiet_fixture(tick=native.tick) if hasattr(F.J,'SW') else __import__('site_watch').quiet_fixture(tick=native.tick)))   # the quiet reading of every map (site_watch, 2026-12-14): a quiet site
            s.enter_context(patch.object(F.J,'card_launch_runner',side_effect=lambda *a,**k:object()))
            s.enter_context(patch.object(F.J,'look',side_effect=look))
            def make():return F.FamilyLook(session,root,MOD,COMMIT,'FixtureGame','fixture_scene',STAGED,root/'look')
            yield SimpleNamespace(root=root,native=native,session=session,make=make)


class Family(unittest.TestCase):
    def test_requires_published_original_station_frame(self):
        bound=F.bind_frame(FRAME,STAGED);self.assertEqual(bound['stations']['original_a']['rect'],[12,14,10,10])
        for bad in [dict(FRAME,saved_family=None),dict(FRAME,saved_family={}),dict(bars=['fixture_bar'],captures={'legacy':[100,100,50,50]})]:
            with self.assertRaises(F.LookFault):F.bind_frame(bad,STAGED)
        for key,value in [('rects',dict(a=[249,249,2,2],b=STAGED['rects']['b'])),('ids',dict(a='',b='B'))]:
            with self.assertRaises(F.LookFault):F.bind_frame(FRAME,dict(STAGED,**{key:value}))
    def test_actual_check_ids_and_retained_range_entry_are_required(self):
        binding=F.bind_frame(FRAME,STAGED)
        row=dict(range_scene='fixture_range',file='src/RimMandrake/'+MOD+'/saved_range.py',entry='read',command='python3 src/RimMandrake/Utils/range_live.py visit '+MOD+' --game <free-game> --scene fixture_range')
        table=dict(tests={'fixture_check':row},bars=[dict(id='fixture_bar',decides=['fixture_check'])])
        F.check_rows(binding,FRAME,table,MOD)
        for change in [dict(entry='scene_concealment'),dict(file='src/RimMandrake/'+MOD+'/validation.py'),dict(command='bridge: validation.py scene_concealment'),dict(command=row['command']+' --scene'),dict(range_scene='other_scene')]:
            bad=copy.deepcopy(table);bad['tests']['fixture_check'].update(change)
            with self.assertRaises(F.LookFault):F.check_rows(binding,FRAME,bad,MOD)
        bad=copy.deepcopy(table);bad['tests']={}
        with self.assertRaises(F.LookFault):F.check_rows(binding,FRAME,bad,MOD)

    def test_closed_gate_refuses_before_any_native_or_judge(self):
        with harness(gate='REFUSED') as h:
            with self.assertRaises(F.LookFault):h.make()
            self.assertEqual(h.native.calls,[]);self.assertEqual(h.native.judges,0)
    def test_read_inside_the_rehearse_that_makes_the_standing_save_is_not_refused_for_its_absence(self):
        """Steve3, 2026-12-14: rehearse LeaningScrub with no standing save (or after --rebuild, a pending one) passes
        range_live's door (makes_save=True), but each family read asked the gate again without makes_save and would
        refuse 'has no standing save' before the save the rehearse is making exists. A read builds no map."""
        seen=[]
        def gate(root,mod,**kw):
            seen.append(kw);return dict(state='OPEN' if kw.get('makes_save') else 'REFUSED',why=['no standing save'])
        with harness() as h,patch.object(F.RC,'live_gate',side_effect=gate):
            h.make()
        self.assertTrue(seen and seen[0].get('makes_save'))
    def test_exact_native_maps_original_rects_and_subjects_captured_without_clock(self):
        with harness() as h:
            guard=h.make();row=guard.capture('before',{'native':{'original_actual_count':2}})
            self.assertEqual(row['tick'],42);self.assertEqual(h.native.tick,42);self.assertEqual(h.native.current,1)
            shots=[args for tool,args in h.native.calls if tool=='rimworld/screenshot_cell_rect']
            self.assertEqual({(a['x'],a['z'],a['width'],a['height']) for a in shots},{(12,14,10,10),(50,60,6,7)})
            self.assertEqual(row['observations'],{'native':{'original_actual_count':2}})
            for cap in row['captures']:self.assertTrue(Path(cap['path']).is_file())
            self.assertNotIn('rimworld/load_game_ready',[t for t,a in h.native.calls])
    def test_declared_breaches_reach_the_look_contract(self):
        # judge_look_scenes.json declared the scene's own forced weather, and the quiet reading still refused it:
        # bind_frame dropped `declared` (LeaningScrub walk, Steve3, 2026-12-15).
        frame=copy.deepcopy(FRAME);frame['declared']=[dict(kind='condition',why='the scene forces its own weather')]
        frame['declared'][0]['def']='WeatherController'
        with harness(frame) as h:
            guard=h.make()
            self.assertEqual(guard.binding['contract'].get('declared'),frame['declared'])
        bad=copy.deepcopy(FRAME);bad['declared']=[dict(kind='condition',why='x')]
        with harness(bad) as h,self.assertRaises(Exception):h.make()
    def test_requires_sealed_original_before_handoff_and_records_refusal_honestly(self):
        with harness() as h:
            guard=h.make();guard.capture('before',{'native':{'source':'fixture'}});actions=[]
            with self.assertRaises(F.LookFault):guard.handoff('schema reload',lambda:actions.append('loaded'))
            self.assertEqual(actions,[])
            result=guard.seal();self.assertEqual(result['observed']['verdict'],'REFUSE');self.assertFalse(result['bar_acceptance'])
            # the judge's provider is the router's: a pin to a model with no weighted_v2 price let no look run (LeaningScrub walk, 2026-12-15)
            self.assertEqual(h.native.providers,[None])
            self.assertTrue(F.J.valid_seal(result['observed']));self.assertTrue(Path(result['verdict_path']).is_file())
            self.assertEqual(guard.handoff('schema reload',lambda:actions.append('loaded') or 17),17)
            self.assertEqual(actions,['loaded']);self.assertEqual(h.native.judges,1)
            with self.assertRaises(F.LookFault):guard.before_handoff('another restart')
    def test_no_reload_rearm_restart_or_changed_original_even_when_ticks_identical(self):
        for fault in ('hand','process','reused_pid','lock','build','cell','settings','tick'):
            with self.subTest(fault=fault),harness() as h:
                guard=h.make();guard.capture('before',{'native':{}});guard.seal()
                if fault=='hand':h.session.hand=object()
                elif fault=='process':h.native.process['pid']+=1
                elif fault=='reused_pid':h.native.process['start']='offline-fixture-restarted'
                elif fault=='lock':h.native.lock='other owner'
                elif fault=='build':h.native.build=('other-build','native-mod-list')
                elif fault=='cell':h.native.rows[1][0]['x']+=1
                elif fault=='settings':h.native.setting=False
                else:h.native.tick+=1
                with self.assertRaises(F.LookFault):guard.before_handoff('must not hand off')
    def test_missing_temporal_state_or_corrupted_original_files_refuses(self):
        frame=copy.deepcopy(FRAME);frame['saved_family']['states']['after']=copy.deepcopy(frame['saved_family']['states']['before'])
        with harness(frame) as h:
            guard=h.make();first=guard.capture('before',{'events':[]})
            with self.assertRaises(F.LookFault):guard.seal()
            self.assertEqual(h.native.judges,0)
            h.native.tick+=60;guard.capture('after',{'events':[]})
            Path(first['captures'][0]['path']).write_bytes(b'CORRUPTED OFFLINE FIXTURE')
            with self.assertRaises(F.LookFault):guard.seal()
            self.assertEqual(h.native.judges,0)
    def test_truncated_swapped_moved_native_original_or_clock_never_supplies_capture(self):
        for fault in ('cut','id','outside','tick'):
            with self.subTest(fault=fault),harness() as h:
                guard=h.make()
                if fault=='cut':h.native.complete=False
                elif fault=='id':h.native.rows[2][0]['id']='SubstituteB'
                elif fault=='outside':h.native.rows[2][0]['x']=99
                else:h.native.drift=True
                with self.assertRaises((F.LookFault,F.J.CouldNotLook)) as cm:
                    guard.capture('before',{'native':{}})
                if fault=='tick':
                    self.assertIn('moved: tick',str(cm.exception))
                self.assertEqual(h.native.current,1);self.assertEqual(guard.live.states,{})
    def test_raw_trace_is_copied_hashed_and_cannot_change_after_capture(self):
        with harness() as h:
            trace=h.root/'native_trace.jsonl';trace.write_text('{"source":"OFFLINE_NATIVE_TRACE_FIXTURE","tick":42}\n')
            guard=h.make();row=guard.capture('before',{'traces':[]},files=[trace]);kept=Path(row['files'][0]['path'])
            self.assertTrue(kept.is_file());self.assertEqual(kept.read_bytes(),trace.read_bytes());self.assertNotEqual(kept,trace)
            kept.write_bytes(b'CHANGED FIXTURE')
            with self.assertRaises(F.LookFault):guard.seal()
    def test_duplicate_source_basenames_keep_distinct_original_bytes(self):
        with harness() as h:
            (h.root/'one').mkdir();(h.root/'two').mkdir();a=h.root/'one/native.jsonl';b=h.root/'two/native.jsonl'
            a.write_bytes(b'OFFLINE SOURCE ONE');b.write_bytes(b'OFFLINE SOURCE TWO')
            guard=h.make();row=guard.capture('before',{'events':[]},files=[a,b])
            paths=[Path(f['path']) for f in row['files']]
            self.assertEqual(len({p.name for p in paths}),2)
            self.assertEqual([p.read_bytes() for p in paths],[a.read_bytes(),b.read_bytes()])
            guard.seal()
    def test_existing_composed_identity_or_scope_refusal_is_not_bypassed(self):
        with harness() as h,patch.object(F.J.LiveEvidence,'identity',side_effect=F.J.CouldNotLook('actual composed-payload reader refused')):
            with self.assertRaises(F.J.CouldNotLook):h.make()
            self.assertEqual(h.native.judges,0)
        with harness() as h:
            guard=h.make();guard.capture('before',{'events':[]})
            with patch.object(F.J,'look',side_effect=F.J.Refused('no line item owes this look')):
                with self.assertRaises(F.J.Refused):guard.seal()
            with self.assertRaises(F.LookFault):guard.before_handoff('no fabricated seal fallback')
    def test_official_ledger_and_state_artifacts_must_still_match_at_boundary(self):
        with harness() as h:
            guard=h.make();guard.capture('before',{'native':{}});receipt=guard.seal()
            Path(receipt['verdict_path']).write_text('')
            with self.assertRaises(F.LookFault):guard.before_handoff('ledger lost')
        with harness() as h:
            guard=h.make();guard.capture('before',{'native':{}});guard.seal()
            (guard.folder/'before/state.json').write_text('CHANGED OFFLINE STATE FIXTURE')
            with self.assertRaises(F.LookFault):guard.before_handoff('state artifact changed')

    def test_capture_cancel_restores_map_or_preserves_visible_restore_failure(self):
        for failed_restore in (False,True):
            with self.subTest(failed_restore=failed_restore),harness() as h:
                guard=h.make();original=h.native.call;cancelled=False
                def call(tool,**args):
                    nonlocal cancelled
                    if tool=='rimworld/screenshot_cell_rect' and h.native.current==2:
                        cancelled=True;raise KeyboardInterrupt('offline cancellation')
                    if failed_restore and cancelled and tool=='jawa/set_current_map' and args['mapId']==1:raise ValueError('actual current-map restore refused')
                    return original(tool,**args)
                h.session._look=call
                with self.assertRaises(KeyboardInterrupt) as cm:guard.capture('before',{'native':{}})
                self.assertEqual(h.native.current,2 if failed_restore else 1)
                if failed_restore:self.assertIn('restore refused',' '.join(cm.exception.__notes__))
                self.assertEqual(guard.live.states,{})
                with self.assertRaises(F.LookFault):guard.before_handoff('cancelled capture')

    def test_complete_flag_without_native_pose_and_identity_fields_refuses(self):
        for field in ('def','x','spawned','stackCount','hitPoints'):
            with self.subTest(field=field),harness() as h:
                guard=h.make();original=h.native.call
                def call(tool,**args):
                    reply=original(tool,**args)
                    if tool=='jawa/list_things':
                        for row in reply['things']:row.pop(field,None)
                    return reply
                h.session._look=call
                with self.assertRaises(F.LookFault):guard.capture('before',{'native':{}})
                self.assertEqual(guard.live.states,{})

    def test_look_identity_is_what_was_staged_never_a_reading(self):
        """Another worker, process, tick, pixel or raw observation leaves the family look's identity unchanged (the owner's
        ruling of 2026-12-15: readings decide nothing); another staged subject role changes it."""
        from PIL import Image
        contexts = []
        pixels = []
        for suffix in ('first_worker','second_worker'):
            with harness() as h:
                h.session.id=suffix;h.native.process={'pid':123 if suffix=='first_worker' else 456,'start':suffix}
                if suffix=='second_worker':h.native.capture_colors[2]=(161,20,30);h.native.tick+=60
                guard=h.make();guard.capture('before',{'native':{'map':1,'tick':h.native.tick,'original':'OriginalA1' if suffix=='first_worker' else 'ChangedOriginal'},'commands':[{'transport':suffix}]})
                contexts.append(guard.live.look_input_context())
                captures = guard.live.states['before']['captures']
                station, = [cap for cap in captures if cap['name'] == 'original_b']
                with Image.open(station['path']) as image:
                    pixels.append(image.convert('RGB').getpixel((0, 0)))
        self.assertNotEqual(pixels[0], pixels[1])
        self.assertEqual(contexts[0], contexts[1])
        frame=copy.deepcopy(FRAME);frame['saved_family']['stations']['original_a']['subjects']={'victim':['ids','a']}
        with harness(frame) as h:
            guard=h.make();guard.capture('before',{'native':{'map':1,'tick':42,'original':'OriginalA1'}})
            self.assertNotEqual(contexts[0],guard.live.look_input_context())

    def test_no_builder_verdict_and_no_forged_unsealed_or_missing_ledger_decision(self):
        with harness() as h:
            guard=h.make()
            for raw in ({'verdict':'PASS'},{'native':{'outcome':'PASS'}},{'events':[{'diagnosis':'it works'}]},{'native':{'result':'PASS proof helper'}},{'native':{'tick':999}}):
                with self.assertRaises(F.LookFault):guard.capture('before',raw)
            guard.capture('before',{'native':{}})
            self.assertEqual(h.native.judges,0)
            with patch.object(F.J,'look',return_value=dict(verdict='PASS',sealed=True)):
                with self.assertRaises(F.LookFault):guard.seal()
            self.assertIsNone(guard.sealed)
            with patch.object(F.J,'read_sealed_verdicts',return_value=[]):
                with self.assertRaises(F.LookFault):guard.seal()
            self.assertIsNone(guard.sealed)


    def test_phase_group_narrows_contract_and_requires_canonical_phase_observation_seal(self):
        frame=copy.deepcopy(FRAME)
        frame['bars']=['fixture_bar','other_bar']
        frame['saved_family']['phase_groups']={
            'fixture.part':dict(id='fixture.part',checks=['fixture_check'],bars=['fixture_bar'],states=['before','after'],clauses={'fixture_bar':['original']},observation='observe fixture.part only')
        }
        with harness(frame) as h:
            table=dict(tests={'fixture_check':dict(range_scene='fixture_range',file='src/RimMandrake/'+MOD+'/saved_range.py',entry='read',command='python3 src/RimMandrake/Utils/range_live.py visit '+MOD+' --game <free-game> --scene fixture_range')},bars=[dict(id='fixture_bar',decides=['fixture_check']),dict(id='other_bar',decides=['fixture_check'])])
            doc=dict(scenes={'fixture_scene':frame})
            def phase_look(repo,mod,kind,commit,model,runner,**kw):
                options=kw['look_options'];live=options['bridge'];contract=options['scene_contract']
                self.assertEqual(contract['bars'],['fixture_bar'])
                po=contract['phase_observation']
                self.assertEqual(po['group'],'fixture.part')
                evidence=F.J.gather_live_evidence(contract,live,h.native.build[0])
                row=dict(look_id='OFFLINE-PHASE-FIXTURE',kind='phase_observation',phase_only=True,bar_acceptance=False,starts_fix=False,holds_card=False,phase_observation=dict(po,bars=['fixture_bar']),mod=mod,commit=commit,game=kw['game'],scene=kw['scene'],loaded_build=h.native.build[0],mod_list_hash=h.native.build[1],tick_start=evidence['tick_start'],tick_end=live.read_tick(),scope=['fixture_bar'],verdict='REFUSE',void=False)
                return F.J.seal_verdict(repo,mod,row)
            with patch.object(F.J,'_commit_json',side_effect=lambda root,sha,path:table if path.endswith('test_table.json') else doc),patch.object(F.J,'look',side_effect=phase_look):
                guard=F.FamilyLook(h.session,h.root,MOD,COMMIT,'FixtureGame','fixture_scene',STAGED,h.root/'phase_look',phase_group='fixture.part')
                self.assertEqual(guard.binding['contract']['bars'],['fixture_bar'])
                guard.capture('before',{'native':{'source':'fixture'}})
                res=guard.seal()
                self.assertEqual(res['observed']['kind'],'phase_observation')
                self.assertFalse(res['bar_acceptance'])
            # A legacy live_game seal must be refused when phase_group is active
            with patch.object(F.J,'_commit_json',side_effect=lambda root,sha,path:table if path.endswith('test_table.json') else doc):
                guard2=F.FamilyLook(h.session,h.root,MOD,COMMIT,'FixtureGame','fixture_scene',STAGED,h.root/'phase_look_bad',phase_group='fixture.part')
                guard2.capture('before',{'native':{'source':'fixture'}})
                with self.assertRaises(F.LookFault):guard2.seal()


def t_published_frame_scope():
    t=Family();t.test_requires_published_original_station_frame();t.test_actual_check_ids_and_retained_range_entry_are_required();t.test_closed_gate_refuses_before_any_native_or_judge();t.test_existing_composed_identity_or_scope_refusal_is_not_bypassed()
    t.test_read_inside_the_rehearse_that_makes_the_standing_save_is_not_refused_for_its_absence();t.test_declared_breaches_reach_the_look_contract()

def t_original_native_epoch():
    t=Family();t.test_exact_native_maps_original_rects_and_subjects_captured_without_clock();t.test_no_reload_rearm_restart_or_changed_original_even_when_ticks_identical();t.test_truncated_swapped_moved_native_original_or_clock_never_supplies_capture();t.test_capture_cancel_restores_map_or_preserves_visible_restore_failure();t.test_complete_flag_without_native_pose_and_identity_fields_refuses()

def t_immutable_temporal_evidence():
    t=Family();t.test_missing_temporal_state_or_corrupted_original_files_refuses();t.test_raw_trace_is_copied_hashed_and_cannot_change_after_capture();t.test_duplicate_source_basenames_keep_distinct_original_bytes();t.test_look_identity_is_what_was_staged_never_a_reading()

def t_official_sealed_boundary():
    t=Family();t.test_requires_sealed_original_before_handoff_and_records_refusal_honestly();t.test_official_ledger_and_state_artifacts_must_still_match_at_boundary();t.test_no_builder_verdict_and_no_forged_unsealed_or_missing_ledger_decision();t.test_phase_group_narrows_contract_and_requires_canonical_phase_observation_seal()

def t_moved_capture_names_its_part():
    """Rehearsal 52 (Steve1, 2026-12-14): weather_plain refused 'original scene moved during capture' with no part named."""
    a=dict(tick=5,process=1,build=['b','f'],settings={'x':1},stations={'s1':[1],'s2':[2]})
    b=dict(a,settings={'x':2},stations={'s1':[1],'s2':[3]})
    got=F.moved_parts(a,b)
    assert got=='settings, stations:s2',got
    assert F.moved_parts(a,dict(a))=='nothing',F.moved_parts(a,dict(a))
    assert F.moved_parts(None,a)=='parts unread',F.moved_parts(None,a)


def t_big_station_census_goes_to_a_file():
    """Rehearsal 54 (Steve1, 2026-12-14): weather_plain's whole-bay station held 780 things (707 walls), and its look
    packet inlined that census twice (before and now): 280,573 characters against the 120,000 size guard, so the look
    could not be taken. home_routes_expedition's station held 2,220 things (407,834 characters in one read). The judge
    now gets a bounded summary of each station and the full census as an evidence file named by its sha256."""
    frame=copy.deepcopy(FRAME)
    frame['saved_family']['states']['after']=copy.deepcopy(frame['saved_family']['states']['before'])
    with harness(frame) as h:
        walls=[dict(id='Wall%d'%i,x=12+i%10,z=14+(i//10)%10,stackCount=1,hitPoints=300,spawned=True,rot=0,stuff='Steel',faction='PlayerColony') for i in range(2220)]
        for w in walls:w['def']='Wall'
        h.native.rows[1]=h.native.rows[1]+walls
        guard=h.make();guard.capture('before',{'native':{'source':'fixture'}})
        h.native.tick+=1
        h.native.rows[1][0]['x']=16
        guard.capture('after',{'native':{'source':'fixture'}});guard.seal()
        evidence=h.native.looked['evidence'];given={Path(f).name for f in h.native.looked['options']['evidence_files']}
        F.J.bound_packet(dict(evidence=evidence),mod=MOD)   # raises CouldNotLook over the guard
        size=len(json.dumps(evidence));assert size<20000,size
        recorded=[r for r in guard.live.states['before']['state_reads'] if r['name']=='original_a']
        reads={r['name']:r for r in evidence['state_reads']}
        stations=[reads['before.original_a'],reads['original_a']]
        assert stations[0]['data']==recorded[0]['data']
        assert stations[0]['data']['things_sha256']!=stations[1]['data']['things_sha256']
        assert any(f['sha256']==recorded[0]['data']['things_sha256'] for f in guard.live.states['before']['census']),guard.live.states['before']['census']
        for read in stations:
            data=read['data'];assert data['thing_count']==2221 and data['def_counts']=={'FixtureA':1,'Wall':2220},data
            assert data['subjects']=={'actor':'OriginalA1'} and data['missing']==[] and data['rect']==[12,14,10,10],data
            name=data['things_file'];assert name.startswith('evidence/') and Path(name).name in given,(name,sorted(given))
            path=next(Path(f) for f in h.native.looked['options']['evidence_files'] if Path(f).name==Path(name).name)
            assert F.J.sha256_file(str(path))==data['things_sha256']
            full=json.loads(path.read_text());assert len(full['things'])==2221 and full['subjects']==data['subjects'],len(full['things'])
        assert 'things' not in stations[0]['data']
    with harness() as h:
        guard=h.make();guard.capture('before',{'native':{'source':'fixture'}})
        Path(guard.live.states['before']['census'][0]['path']).write_text('{"things": []}\n')
        try:guard.seal()
        except F.LookFault as refusal:assert 'census' in str(refusal),refusal
        else:raise AssertionError('a changed station census file was given to the judge')


def t_identity_is_read_once_per_game_process():
    """Rehearsal 54 (Steve1, 2026-12-14): weather_plain's read took 4,303 s, 82% of the run outside bridge calls.
    LiveEvidence.identity() rebuilds the committed carrier and compares it with the deployed folder (about 3 minutes),
    and every fingerprint and epoch asked it again. The loaded build cannot change inside one game process, so the
    family live reads it once per process and reads it again when the process changes."""
    with harness() as h:
        asked=[]
        def identity():asked.append(1);return h.native.build
        with patch.object(F.J.LiveEvidence,'identity',side_effect=identity):
            guard=h.make();guard.capture('before',{'native':{'source':'fixture'}});guard.seal()
            assert len(asked)==1,len(asked)
            h.native.process=dict(pid=124,start='offline-fixture-restarted')
            try:guard.epoch()
            except F.LookFault:pass
            else:raise AssertionError('a restarted game kept the old epoch')
            guard.live.identity();assert len(asked)==2,len(asked)
            h.native.build=('reloaded-build','native-mod-list');guard.live.identity();assert len(asked)==3,len(asked)


def t_identity_key_ignores_the_moment_of_the_reading_and_keeps_what_was_loaded():
    """The five Leaning Scrub reads of 2026-12-14 were each refused, `game process or loaded mods changed while its identity was
    read`: the key hashed the whole receipt, and `loaded.utc` (the time of the reading) and the game clock differ between two
    readings of one unchanged game. Two receipts of one game 3 s apart give one key; another mod list, another build, a changed
    loaded file or another process gives another."""
    import time
    with harness() as h:
        asked=[]
        def identity():asked.append(1);return h.native.build
        with patch.object(F.J.LiveEvidence,'identity',side_effect=identity):
            guard=h.make();live=guard.live;assert len(asked)==1,len(asked)   # the look's own opening read
            first=h.native.receipt();time.sleep(0.01);second=h.native.receipt()
            assert first['loaded']['utc']!=second['loaded']['utc'] and first['ticksGame']!=second['ticksGame'],'fixture: two receipts must differ in the moment and the clock'
            key=live.identity_key;a=key();b=key()
            assert a==b,'two readings of one unchanged game gave two keys'
            live.identity();live.identity();assert len(asked)==1,len(asked)   # later reads of the unchanged game are the cached one
            h.native.build=('native-build','other-mod-list');assert key()!=a,'another mod list kept the key'
            h.native.build=('other-build','native-mod-list');assert key()!=a,'another build kept the key'
            h.native.build=('native-build','native-mod-list');assert key()==a
            h.native.process=dict(pid=124,start='offline-fixture');assert key()!=a,'another process kept the key'
            h.native.process=dict(pid=123,start='offline-fixture');assert key()==a
            real=h.native.receipt
            def changed_file():
                r=real();r['loaded']['mods'][0]['assemblies'][0]['fileHoldsLoadedCode']=False;return r
            h.native.receipt=changed_file;assert key()!=a,'a mod file that changed after the load kept the key'
            h.native.receipt=real
            def other_list():
                r=real();r['packageIds']=['fixture.mod','other.mod'];return r
            h.native.receipt=other_list;assert key()!=a,'another running list kept the key'


def t_an_unsteady_identity_key_refuses_before_the_slow_read():
    """loaded_colony ran its clock 1,104 s and then refused on the identity check, and four other reads refused after 3 to 12
    minutes (Leaning Scrub sitting, 2026-12-14): the key held a part that changes by itself, so every check compared two
    different keys, but only after the slow read (about 3 minutes) had run. Two readings of the key a moment apart show
    that at once: the family live refuses before the slow read is asked, and names the key as the cause."""
    with harness() as h:
        asked=[]
        def identity():asked.append(1);return h.native.build
        with patch.object(F.J.LiveEvidence,'identity',side_effect=identity):
            guard=h.make();live=guard.live;assert len(asked)==1,len(asked)
            real=h.native.receipt
            def drifting():
                r=real();r['loaded']['drift']=h.native.receipts;return r   # a part of the key that moves on each reading
            h.native.receipt=drifting
            try:live.identity()
            except F.LookFault as refusal:assert 'by itself' in str(refusal),refusal
            else:raise AssertionError('an identity key that changes on every reading was not refused')
            assert len(asked)==1,'the slow identity read ran %d more time(s) before the refusal' % (len(asked)-1)


def t_producer_pins_match_their_source():
    """Commit 06b60df201 (2026-12-14) changed three phase producers' command strings and left judge_look_scenes.json's
    producer sha256 pins old; every saved-family look of weather_plain, home_routes and runway_ecology then refused
    'committed phase producer source changed', found only live hours later (LeaningScrub walk, Steve3, 2026-12-15)."""
    import hashlib;from pathlib import Path
    root=Path(__file__).resolve().parents[3];doc=json.loads((root/'design/concepts/LeaningScrub/version/judge_look_scenes.json').read_text())
    stale=set()
    def walk(o):
        if isinstance(o,dict):
            p=o.get('producer')
            if isinstance(p,dict) and p.get('file'):
                if hashlib.sha256((root/p['file']).read_bytes()).hexdigest()!=p.get('sha256'):stale.add(p['file'])
            for v in o.values():walk(v)
        elif isinstance(o,list):
            for v in o:walk(v)
    walk(doc)
    assert not stale,'phase producer pins are stale (re-pin judge_look_scenes.json): '+', '.join(sorted(stale))

def main():
    try:
        for test in (t_producer_pins_match_their_source,t_published_frame_scope,t_original_native_epoch,t_immutable_temporal_evidence,t_official_sealed_boundary,t_moved_capture_names_its_part,t_big_station_census_goes_to_a_file,t_identity_is_read_once_per_game_process,t_identity_key_ignores_the_moment_of_the_reading_and_keeps_what_was_loaded,t_an_unsteady_identity_key_refuses_before_the_slow_read):test()
    except BaseException:
        import traceback;traceback.print_exc();print('saved family look worst=1 transport faults limit=0 cases=23');return 1
    print('saved family look worst=0 transport faults limit=0 cases=23');return 0
if __name__=='__main__':raise SystemExit(main())
