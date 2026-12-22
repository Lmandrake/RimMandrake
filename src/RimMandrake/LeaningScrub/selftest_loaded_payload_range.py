"""Scripted native recordings prove saved payload refusal paths, never game behavior."""
import copy
import unittest

class PayloadProtocol(unittest.TestCase):
    def test_split_timer_requires_real_original_map_work_and_complete_samples(self):
        from loaded_payload_protocol import timing_faults
        window=dict(schema=1,source='native_mapcomponent_timing',map=4,active=False,ended='tick_bound',tickFrom=10,tick=1210,ticksElapsed=1200,declaredTicks=1200,coverage='ok',failure=None,overflow=False,patchedMethods=1,candidateMethods=1,patchFailures=[],foreignThreadCalls=0,orphanExits=0,components=[dict(type='RimMandrake.LeaningScrub.Component',assembly='RimMandrake.LeaningScrub',packageId='mandrake.rm.biomes',calls=2,totalMs=3.,maxMs=2.,samplesMs=[1.,2.],exceptions=[])])
        self.assertEqual(timing_faults(window,4),[])
        for fault in ('map','empty','sample','negative','exception','active','clock','foreign','manual','coverage'):
            w=copy.deepcopy(window)
            if fault=='map':w['map']=5
            elif fault=='empty':w['components']=[]
            elif fault=='sample':w['components'][0]['samplesMs'].pop()
            elif fault=='negative':w['components'][0]['samplesMs'][0]=-1
            elif fault=='exception':w['components'][0]['exceptions']=['NativeError']
            elif fault=='active':w['active']=True
            elif fault=='clock':w['ticksElapsed']=-1200
            elif fault=='foreign':w['foreignThreadCalls']=1
            elif fault=='manual':w['source']='helper_loop'
            else:w['coverage']='degraded'
            self.assertTrue(timing_faults(w,4),fault)
    def test_acoustic_actual_pulse_requires_new_native_letter_and_original_target(self):
        from loaded_payload_protocol import acoustic_faults
        targets=[dict(label='tree',reading='one tree',pawnRaces=[],thingDefs=['RM_SweetlineTree']),dict(label='hollow',reading='empty cane',pawnRaces=[],thingDefs=['RM_HollowVenomvine'])]
        manifest=dict(sounder='Sounder7',target='Tree9',label='tree',map=4,targets=targets,quiet='quiet ground')
        data=dict(map=4,sounder='Sounder7',target_before='Tree9',target_after='Tree9',before_tick=30,pulse_before=-999,pulse_after=30,after_tick=40,gizmo=dict(id='g',label='Sound the ground',disabled=False),execute=dict(success=True),letters_before=['l1'],letters_after=[dict(id='l1',label='old',text='one tree'),dict(id='l2',label='Sounding reading',text='one tree')])
        self.assertEqual(acoustic_faults(data,manifest),[])
        for field,value in [('pulse_after',-999),('target_after','replacement'),('map',5),('execute',dict(success=False)),('letters_after',data['letters_after'][:1])]:
            bad=copy.deepcopy(data);bad[field]=value;self.assertTrue(acoustic_faults(bad,manifest),field)
    def test_hatch_uses_original_eggs_native_growth_and_new_output_ids(self):
        from loaded_payload_protocol import hatch_faults
        m=dict(map=4,days=3.,radius=3.,pawn='Worm',trigger='Human1',eggs={k:dict(id=k,cell=[20,20],def_='Egg') for k in ('near','far','infertile','timer')})
        for k,c in zip(('near','far','infertile','timer'),([20,20],[40,40],[60,60],[80,80])):m['eggs'][k]['cell']=c
        def state(tick,egg=True,progress=.96,child=False,near=False,which='near'):
            return dict(map=4,tick=tick,eggs=[dict(id=k,cell=m['eggs'][k]['cell'],count=1,progress=progress if k=='timer' else 0.,damaged=False) for k in m['eggs'] if egg or k!='near'],pawns=[dict(id='Human1',kind='Colonist',cell=[m['eggs'][which]['cell'][0]+1,m['eggs'][which]['cell'][1]] if near else [30,20],dead=False)]+([dict(id='new',kind='Worm',cell=m['eggs'][which]['cell'],dead=False)] if child else []))
        near=dict(before=state(10),after=state(40,False,child=True,near=True),later=state(340,False,child=True,near=True),enabled=True,approach=[dict(tick=t,cell=[max(21,30-(t-10)),20]) for t in range(11,41)],goto_receipt=dict(success=True))
        timer=dict(before=state(10,progress=.96,near=True,which='timer'),early=state(1510,progress=.96+1500/180000,near=True,which='timer'),after=state(7220,progress=1.,child=True,near=True,which='timer'),enabled=False)
        timer['after']['eggs']=[e for e in timer['after']['eggs'] if e['id']!='timer']
        data=dict(near=near,far=dict(before=state(10),after=state(310),enabled=True),infertile=dict(before=state(10,near=True,which='infertile'),after=state(310,near=True,which='infertile'),enabled=True),timer=timer)
        self.assertEqual(hatch_faults(data,m),[])
        parallel=copy.deepcopy(data);parallel['far']['after']['pawns'].append(dict(id='unrelated_near_child',kind='Worm',cell=[20,20],dead=False))
        self.assertEqual(hatch_faults(parallel,m),[],'another original station may hatch while the original far egg remains')
        for fault in ('replaced','duplicate','early','no_growth','remote','helper','clock','far_child','infertile_child','already_near'):
            r=copy.deepcopy(data)
            if fault=='replaced':r['far']['after']['eggs'][1]['id']='other'
            elif fault=='duplicate':r['near']['later']['pawns'].append(dict(id='second',kind='Worm',cell=[20,20],dead=False))
            elif fault=='early':r['timer']['early']['eggs']=[]
            elif fault=='no_growth':next(e for e in r['timer']['early']['eggs'] if e['id']=='timer')['progress']=.96
            elif fault=='remote':r['near']['after']['pawns'][0]['cell']=[30,20]
            elif fault=='helper':r['timer']['enabled']=True
            elif fault=='far_child':r['far']['after']['pawns'].append(dict(id='spurious_far',kind='Worm',cell=[40,40],dead=False))
            elif fault=='infertile_child':r['infertile']['after']['pawns'].append(dict(id='spurious_inf',kind='Worm',cell=[60,60],dead=False))
            elif fault=='already_near':
                r['near']['before']['pawns'][0]['cell']=[21,20]
                for step in r['near']['approach']:step['cell']=[21,20]
            else:r['near']['after']['tick']=9
            self.assertTrue(hatch_faults(r,m),fault)
    def test_real_settings_window_write_reload_restores_file_bytes_and_runtime(self):
        import loaded_payload_range as R
        from pathlib import Path
        import tempfile,json
        for fault in (None,'omitted','cancel','foreign_host'):
            with tempfile.TemporaryDirectory(prefix='payload-ui-') as tmp:
                folder=Path(tmp);file=folder/'Mod_Biomes_RM_LeaningScrubMod.xml';original=b'\xef\xbb\xbf{"smotherDays":120.0,"rippleEnabled":true}'
                file.write_bytes(original)
                class Session:
                    id='payload.ui.protocol';run_dir=str(folder/'run')
                    def __init__(self):self.values=dict(smotherDays=120.,rippleEnabled=True);self.calls=[]
                    def _look(self,tool,**a):
                        self.calls.append((tool,a));out=dict(success=True)
                        if tool=='rimworld/list_mod_settings_surfaces':out['surfaces']=[dict(modId='surface',settingsType=R.SETTINGS,folderName='Biomes',hasSettingsWindow=True)]
                        elif tool=='jawa/static_call':
                            if a['method']=='get_ConfigFolderPath':out['result']=str(folder)
                            elif a['method']=='SanitizeFilename':out['result']=a['args']
                            elif a['method']=='Exists':out['result']=str(Path(a['args']).exists() and fault!='foreign_host')
                            elif a['method']=='ReadAllText':out['result']=Path(a['args']).read_text(encoding='utf-8-sig')
                            else:raise AssertionError(a)
                        elif tool=='jawa/mod_settings_field':
                            if a['action']=='set':self.values[a['field']]=float(a['value']) if a['field']=='smotherDays' else str(a['value']).lower()=='true'
                            out['value']=self.values[a['field']]
                        elif tool=='rimworld/open_mod_settings':out.update(changed=True,dialog=dict(windowType='RimWorld.Dialog_ModSettings'))
                        elif tool=='rimworld/close_window':file.write_text(json.dumps(self.values))
                        elif tool=='rimworld/reload_mod_settings':
                            if fault=='cancel':raise KeyboardInterrupt('actual UI reload cancelled')
                            self.values=json.loads(file.read_text())
                            if fault=='omitted':self.values['smotherDays']=120.
                        else:raise AssertionError(tool)
                        return out
                session=Session();port=R.Port(session,[0,0,112,112])
                if fault=='cancel':
                    with self.assertRaises(KeyboardInterrupt):R.settings_file_roundtrip(port,list(session.values))
                elif fault=='foreign_host':
                    with self.assertRaises(ValueError):R.settings_file_roundtrip(port,list(session.values))
                    self.assertFalse(any(t=='rimworld/open_mod_settings' for t,a in session.calls))
                else:
                    packet=R.settings_file_roundtrip(port,list(session.values));self.assertEqual(bool(packet['faults']),fault=='omitted')
                    self.assertTrue(packet['backup']['original_exists'])
                    import hashlib
                    written=Path(packet['written_bytes_path']);self.assertTrue(written.is_absolute());self.assertTrue(written.is_file())
                    self.assertEqual(hashlib.sha256(written.read_bytes()).hexdigest(),packet['written_sha256'])
                    self.assertEqual(json.loads(written.read_text())['smotherDays'],packet['expected']['smotherDays'])
                self.assertEqual(file.read_bytes(),original);self.assertEqual(session.values,dict(smotherDays=120.,rippleEnabled=True))
    def test_visual_saved_original_captures_need_actual_external_readings(self):
        import loaded_payload_protocol as Q
        packet=dict(manifest={'Tree':dict(texPath='Plants/OwnTree',size=5)},originals={'Tree':dict(id='Tree1',cell=[10,10])},textures={'Tree':'Plants/OwnTree'},captures={'Tree':[dict(path='native-normal.png',appliedRootSize=24),dict(path='native-close.png',appliedRootSize=11)]},overhang=dict(art_click=True,beyond_click=False,ack='Goto'))
        self.assertEqual(Q.visual_faults(packet,{'Tree':'Tree'},{'Tree':'GREEN'}),[])
        for field,value in [('originals',{}),('captures',{'Tree':[]}),('textures',{'Tree':'BadTex'})]:
            bad=copy.deepcopy(packet);bad[field]=value;self.assertTrue(Q.visual_faults(bad,{'Tree':'Tree'},{'Tree':'GREEN'}),field)
        # Both native capture scales are required: one scale alone, or the normal scale twice under two paths, refuses.
        for label,shots in [('normal scale only',[dict(path='native-normal.png',appliedRootSize=24)]),('normal scale twice',[dict(path='native-normal.png',appliedRootSize=24),dict(path='native-second.png',appliedRootSize=24)])]:
            bad=copy.deepcopy(packet);bad['captures']={'Tree':shots};self.assertTrue(Q.visual_faults(bad,{'Tree':'Tree'},{'Tree':'GREEN'}),label)
        self.assertTrue(Q.visual_faults(packet,{}, {'Tree':'GREEN'}))
        self.assertTrue(Q.visual_faults(packet,{'Tree':'Tree'}, {}))
    def test_split_timer_stops_on_original_cancellation_without_hiding_it(self):
        import loaded_payload_range as R
        class Port:
            def __init__(self):self.calls=[]
            def map(self):return dict(mapId=4)
            def static(self,type_,method,args=''):
                self.calls.append(method)
                return dict(active=method=='BeginTiming',coverage='ok')
        port=Port()
        with self.assertRaises(KeyboardInterrupt):
            with R.timing_window(port):raise KeyboardInterrupt('original cancellation')
        self.assertEqual(port.calls,['ReadTiming','BeginTiming','StopTiming'])
    def test_actual_payload_clock_always_uses_loaded_map_flight_preflight(self):
        import loaded_payload_range as R
        from unittest.mock import patch
        from types import SimpleNamespace
        class Session:
            def run(self,**args):raise AssertionError('must enter common flight preflight')
        port=R.Port(Session(),[0,0,112,112]);calls=[]
        def guarded(p,session,**kwargs):
            calls.append(kwargs);p.flight_checks=getattr(p,'flight_checks',[])+[dict(all_maps=True)];return SimpleNamespace(why='hit',tick_from=1,tick=11,trace='actual-clock')
        with patch.object(R.FLIGHTS,'run',guarded):port.advance(10)
        self.assertEqual(len(calls),1);self.assertEqual(calls[0]['limit'],10);self.assertTrue(port.phases[0]['flight_preflight']['all_maps'])
        with self.assertRaises(ValueError):port.advance(6001)
        self.assertEqual(len(calls),1)
        short=SimpleNamespace(why='hit',tick_from=100,tick=101,trace='early-hit')
        with patch.object(R.FLIGHTS,'run',return_value=short):
            with self.assertRaisesRegex(ValueError,'clock stopped/overran'):
                port.advance(10)
            self.assertIs(port.advance(10,until=object()),short)
        self.assertEqual(len(port.phases),2)

    def test_collector_restores_actual_original_after_cancel_and_preserves_restore_fault(self):
        import loaded_payload_range as R
        from unittest.mock import patch
        class Port:
            def __init__(self,*a):self.loads=[];ports.append(self)
            def map(self):return dict(mapId=4,tile=7,sizeX=250,sizeZ=250,mapBiome='RM_LeaningScrub')
            def save(self,name):return dict(sha='actual-save')
            def reload(self,name):self.loads.append(name);raise RuntimeError('actual load failed')
        class Session:id='payload.cancel'
        ports=[];m=dict(rect=[1,1,112,112],map=dict(name='payload',mapId=4,tile=7,size=[250,250],biome='RM_LeaningScrub'))
        with patch.object(R,'Port',Port),patch.object(R,'loaded_manifest',side_effect=KeyboardInterrupt('original cancelled')):
            with self.assertRaises(KeyboardInterrupt) as caught:R.collect(Session(),dict(manifest=m))
        self.assertEqual(ports[0].loads,['payload.cancel_payload_original'])
        self.assertTrue(any('actual load failed' in n for n in caught.exception.__notes__))
    def test_three_reloads_preserve_originals_but_do_not_accept_missing_lifecycle_or_prior_save(self):
        import loaded_payload_range as R
        class Port:
            def __init__(self,lose):self.s=type('S',(),dict(id='payload.persistence'))();self.lose=lose;self.cycles=0;self.calls=[]
            def rows(self):return {'Colonist1':dict(kindDef='Colonist',x=4,z=4,dead=False,downed=False)}
            def call(self,tool,**args):
                self.calls.append(tool)
                if tool=='jawa/texture_memory':return dict(success=True,textures=4,totals=dict(profilerBytes=None),mods=[])
                if tool=='jawa/list_things':return dict(things=[] if self.lose and self.cycles else [dict(id='Tree1',def_='Tree',**{'def':'Tree'},x=3,z=3,stackCount=1)])
                raise AssertionError(tool)
            def save(self,name):return dict(sha='actual-source-bytes',bytes=1000,path='native-save.rws')
            def reload(self,name):self.cycles+=1
        for lose in (False,True):
            port=Port(lose);packet=R.persistence(port,dict(rect=[1,1,112,112]));self.assertEqual(bool(packet['faults']),lose)
            self.assertEqual(packet['outcome'],'UNMEASURED');self.assertEqual(port.cycles,3)
            self.assertEqual(port.calls.count('jawa/texture_memory'),2)
            self.assertIsNone(packet['texture_memory_after']['totals']['profilerBytes'])
            self.assertEqual(set(packet['remaining']),{'production_lifecycles','prior_unmodded_addition'})
    def test_generated_cast_maps_keep_census_but_no_wildlife(self):
        import contextlib,os
        from types import SimpleNamespace
        import loaded_payload_range as R
        class World:
            def __init__(self,lie=False):self.maps={0:['home_pet']};self.current=0;self.next=1;self.lie=lie;self.tile=self.biome=None
            def call(self,tool,**a):
                if tool=='jawa/world_tile_map_generate':
                    i=self.next;self.next+=1;self.maps[i]=['wild%d_%d'%(i,k) for k in range(3)];self.tile=a['tile'];self.biome=a['biome'];return dict(wasAlreadyGenerated=False,mapId=i,mapIndex=i)
                if tool=='jawa/set_current_map':self.current=a['mapId'];return dict(success=True)
                if tool=='jawa/map_drop':del self.maps[a['mapIndex']];return dict(success=True)
                if tool=='jawa/destroy_bulk':
                    gone=list(self.maps[self.current]);self.maps[self.current]=[] if not self.lie else gone[:1]
                    return dict(success=True,dryRun=a['dryRun'],matchedCount=len(gone),destroyed=gone[1:] if self.lie else gone)
                raise AssertionError('unscripted '+tool)
            def map(self):return dict(mapId=self.current,tile=self.tile,sizeX=150,sizeZ=150,mapBiome=self.biome)
            def defs(self,selectors,fields,deep=False):return [dict(found=True,fields=dict(wildPlants=[],wildAnimals=[dict(animal='RM_Ribbonwhip',commonality=1)],animalDensity=1))]
            def things(self,d):return []
            def rows(self):return {k:dict(kindDef='RM_Ribbonwhip',faction=None) for k in self.maps[self.current]}
            def setting(self,*a):return contextlib.nullcontext()
        old=(R.validation,R.FLIGHTS.prune_current,os.environ.get('LSCRUB_CAST_TILES'))
        R.validation=lambda:SimpleNamespace(_roster=lambda f:({},{'RM_Ribbonwhip':1.}),CAST_MAP_SIZE=150,CAST_CONTROL_BIOME='AridShrubland')
        R.FLIGHTS.prune_current=lambda port,m:dict(removed=[]);os.environ['LSCRUB_CAST_TILES']='11,12,13'
        try:
            world=World();out=R.stage_cast(world)
            self.assertEqual([3,3,3],[m['animals']['RM_Ribbonwhip'] for m in out['maps']])
            self.assertEqual([[],[],[]],[world.maps[m['map']['mapId']] for m in out['maps']])
            self.assertEqual(['home_pet'],world.maps[0])
            with self.assertRaises(ValueError):R.stage_cast(World(lie=True))
        finally:
            R.validation,R.FLIGHTS.prune_current=old[:2]
            if old[2] is None:os.environ.pop('LSCRUB_CAST_TILES',None)
            else:os.environ['LSCRUB_CAST_TILES']=old[2]

    def test_missing_original_manifest_refuses_before_any_bridge_or_staging(self):
        import loaded_payload_range as R
        class Forbidden:
            def _look(self,*a,**k):raise AssertionError('missing original must refuse before bridge')
            def stage(self,*a,**k):raise AssertionError('read never stages')
        with self.assertRaises(ValueError):R.read(Forbidden(),{})


    def recovery_port(self,cancel=None,restore_fails=False):
        from selftest_scene_recovery import Session
        from types import SimpleNamespace
        import scene_recovery
        native=Session();native.settings={'probe':'8.0'};native.saves['baseline']=copy.deepcopy(native.state)
        class Port:
            def __init__(self):self.native=native;self.cancelled=False;self.restore_attempts=0
            def interrupt(self,where):
                if cancel==where and not self.cancelled:self.cancelled=True;raise KeyboardInterrupt('original '+where)
            def get(self,type_,field):
                if native.settings[field]!='8.0':self.interrupt('readback')
                return native.settings[field]
            def call(self,tool,**kw):
                if tool=='jawa/mod_settings_field' and kw['action']=='set' and kw['value']=='8.0':
                    self.restore_attempts+=1
                    if restore_fails and self.cancelled:return dict(success=False,message='native original-setting restore refused')
                if tool=='jawa/ordered_job':self.interrupt('ordered_job');return dict(success=True,accepted=True)
                out=native.call(tool,**kw)
                if tool=='jawa/mod_settings_field' and kw['action']=='set' and kw['value']!='8.0':self.interrupt('set')
                if tool=='jawa/static_call' and str(kw.get('args','')).endswith('_END'):self.interrupt('finish')
                return out
            def reload(self,name):return native.call('rimworld/load_game_ready',saveName=name)
            def advance(self,ticks):native.state['tick']+=ticks;self.interrupt('advance')
        return Port(),SimpleNamespace(RECOVERY_SETTING='probe',CONCEPT='protocol_fixture')

    def test_recovery_raw_mutation_restores_on_every_actual_cancellation_without_closing_checkpoint(self):
        import loaded_payload_range as L
        import scene_recovery as R
        from unittest.mock import patch
        original=R.Checkpoint
        for cancel in ('set','readback','ordered_job','advance','finish'):
            with self.subTest(cancel=cancel):
                port,v=self.recovery_port(cancel);checkpoints=[]
                def create(t,scene,concept,record,*a,**kw):
                    t._test_records=[]
                    def tracked(*row):t._test_records.append(row);record(*row)
                    cp=original(t,scene,concept,tracked,*a,**kw);checkpoints.append(cp);return cp
                with patch.object(L,'validation',return_value=v),patch.object(R,'Checkpoint',side_effect=create):
                    with self.assertRaisesRegex(KeyboardInterrupt,'original '+cancel):L.recovery(port,dict(rect=[1,1,112,112],ids=dict(payload_ack='Pawn1',recovery_inside='OriginalInside',recovery_outside='OriginalOutside')),'baseline')
                self.assertEqual(port.native.settings,{'probe':'8.0'});self.assertGreater(port.restore_attempts,0)
                self.assertEqual(len(checkpoints),1);self.assertNotIn('scene-end',[a[0] for a in checkpoints[0].t._test_records])
                self.assertEqual(len([tool for tool,a in port.native.calls if tool=='rimworld/load_game_ready']),1,'cancellation must not manufacture a closed recovery reload')

    def test_recovery_first_failed_restore_remains_open_until_real_retry(self):
        import loaded_payload_range as L
        from unittest.mock import patch
        port,v=self.recovery_port()
        with patch.object(L,'validation',return_value=v):data=L.recovery(port,dict(rect=[1,1,112,112],ids=dict(payload_ack='Pawn1',recovery_inside='OriginalInside',recovery_outside='OriginalOutside')),'baseline')
        self.assertEqual(len(data['probes']),2);failed=data['probes'][1];self.assertFalse(failed['first_restored']);self.assertTrue(failed['first_error']);self.assertNotIn('scene-end',[r[0] for r in failed['first_records']]);self.assertTrue(failed['repaired']);self.assertIn('scene-end',[r[0] for r in failed['records']]);self.assertEqual(port.native.settings,{'probe':'8.0'})

    def test_recovery_failed_cancel_restore_preserves_original_cancellation_and_open_record(self):
        import loaded_payload_range as L
        from unittest.mock import patch
        port,v=self.recovery_port('advance',restore_fails=True)
        with patch.object(L,'validation',return_value=v):
            with self.assertRaisesRegex(KeyboardInterrupt,'original advance') as caught:L.recovery(port,dict(rect=[1,1,112,112],ids=dict(payload_ack='Pawn1',recovery_inside='OriginalInside',recovery_outside='OriginalOutside')),'baseline')
        self.assertTrue(any('restore' in note for note in getattr(caught.exception,'__notes__',[])));self.assertNotEqual(port.native.settings,{'probe':'8.0'});self.assertGreater(port.restore_attempts,0)


    def test_port_reads_real_get_game_info_envelope_and_refuses_failures(self):
        # rimworld/get_game_info carries no payload `success`; only its envelope says Completed (Steve1, 2026-12-13).
        import loaded_payload_range as L
        from types import SimpleNamespace
        info=dict(status='game_loaded',ticksGame=2,mapCount=1,selectedPawns=[],operation=dict(Status='Completed',Success=True))
        port=L.Port(SimpleNamespace(id='payload.env',_look=lambda tool,**k:info),[0,0,112,112])
        self.assertEqual(port.call('rimworld/get_game_info'),info)
        for bad in (dict(success=False,operation=dict(Success=True)),dict(ticksGame=2),
                    dict(ticksGame=2,operation=dict(Success=False)),dict(ticksGame=2,operation='Completed'),None):
            with self.assertRaises(L.P.Unmeasured):
                L.Port(SimpleNamespace(id='payload.env',_look=lambda tool,**k:bad),[0,0,112,112]).call('rimworld/get_game_info')


def t_actual_native_payload_readings():
    t=PayloadProtocol();t.test_acoustic_actual_pulse_requires_new_native_letter_and_original_target()
    t.test_hatch_uses_original_eggs_native_growth_and_new_output_ids()
    t.test_visual_saved_original_captures_need_actual_external_readings()
    t.test_port_reads_real_get_game_info_envelope_and_refuses_failures()


def t_settings_file_exact_recovery():
    PayloadProtocol().test_real_settings_window_write_reload_restores_file_bytes_and_runtime()


def t_native_clock_scope_and_cleanup():
    t=PayloadProtocol();t.test_split_timer_requires_real_original_map_work_and_complete_samples()
    t.test_split_timer_stops_on_original_cancellation_without_hiding_it()
    t.test_actual_payload_clock_always_uses_loaded_map_flight_preflight()


def t_generated_maps_keep_no_wildlife():
    PayloadProtocol().test_generated_cast_maps_keep_census_but_no_wildlife()


def t_saved_identity_and_cancellation():
    t=PayloadProtocol();t.test_missing_original_manifest_refuses_before_any_bridge_or_staging()
    t.test_collector_restores_actual_original_after_cancel_and_preserves_restore_fault()
    t.test_three_reloads_preserve_originals_but_do_not_accept_missing_lifecycle_or_prior_save();t.test_recovery_raw_mutation_restores_on_every_actual_cancellation_without_closing_checkpoint();t.test_recovery_first_failed_restore_remains_open_until_real_retry();t.test_recovery_failed_cancel_restore_preserves_original_cancellation_and_open_record()


def main():
    try:
        for test in (t_actual_native_payload_readings,t_settings_file_exact_recovery,t_native_clock_scope_and_cleanup,t_saved_identity_and_cancellation,t_generated_maps_keep_no_wildlife):test()
    except BaseException:
        import traceback;traceback.print_exc()
        print('loaded payload protocol worst=1 false accepts/refusals limit=0 cases=15');return 1
    print('loaded payload protocol worst=0 false accepts/refusals limit=0 cases=15');return 0


if __name__=='__main__':raise SystemExit(main())
