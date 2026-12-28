"""Offline composition adversaries; scripted family packets never prove a mod bar."""
import copy
import unittest
from pathlib import Path
from unittest.mock import patch
import saved_range as R

class SavedRange(unittest.TestCase):
    def test_stage_hands_the_scene_library_cells_as_tuples(self):
        """Steve1, 2026-12-13: the library refuses a list cell ('at is a cell (x, z) ... not [20, 24]') and a list rect;
        the scene modules build cells as lists. Every scene's staging goes through one tuple conversion."""
        seen=[]
        class Session:
            def stage(self,**kw):seen.append(kw);return {}
        session=Session()
        class Module:
            @staticmethod
            def stage(session,bay):
                session.stage(cast={'a':dict(kind='Colonist',at=[20,24])},things={'w':dict(thing='Wall',at=[[1,2],(3,4)]),'t':dict(thing='Wall',at=(5,6))},
                    terrain={'soil':dict(terrain='Soil',rect=[1,2,3,4])})
                return dict(bay_pawns=[])
        class Port:
            def __init__(self,*a):pass
            def map(self):return dict(mapId=1)
        with patch.object(R,'_module',return_value=Module),patch.object(R.PAYLOAD,'Port',Port),patch.object(R.PAYLOAD,'_identity',return_value={}),\
             patch.object(R.FLIGHTS,'prune_owned',return_value={}),patch.object(R.FLIGHTS,'census',return_value={}),patch.object(R,'owned_records',return_value=[]),\
             patch.dict('sys.modules',range_maps=type('M',(),{'inputs':staticmethod(lambda spec:{})})),patch.object(R,'_spec',return_value={}):
            R.stage(session,dict(name='weather_plain',rect=[0,0,10,10]))
        kw=seen[0]
        self.assertEqual(kw['cast']['a']['at'],(20,24));self.assertEqual(kw['things']['w']['at'],[(1,2),(3,4)]);self.assertEqual(kw['things']['t']['at'],(5,6))
        self.assertEqual(kw['terrain']['soil']['rect'],(1,2,3,4))
        self.assertFalse('stage' in vars(session),'the conversion must not outlive the scene stage')
    def test_merge_keeps_every_independent_fault_and_missing_evidence(self):
        rows=R.merge(dict(b=dict(value='PASS',evidence={'original':1})),dict(b=dict(value='FAIL',evidence={'fault':'wrong native result'})))
        self.assertEqual(rows['b']['value'],'FAIL');self.assertEqual(len(rows['b']['evidence']),2)
        rows=R.merge(dict(b=dict(value='PASS',evidence={'original':1})),dict(b=dict(value='UNMEASURED',evidence={'missing':'clock'})))
        self.assertEqual(rows['b']['value'],'UNMEASURED')
        with self.assertRaises(ValueError):R.merge(dict(b=dict(value='PASS',evidence={})))
    def test_fire_native_parts_cannot_hide_behind_whole_family_pass(self):
        raw=dict(value='PASS',evidence=dict(faults={'bias':[]},manifest=dict(maker={'original':1},property={'original':2}),maker={'no_event':{'original':3}},property={'original':4},bias={'faults':[]},stamping={'original':5}))
        parts={key:[] for key in ('staged','direct','reload','no_event','property','bias','stamping')}
        def decide_maker(value,manifest):
            self.assertIs(value,raw['evidence']['maker']);self.assertIs(manifest,raw['evidence']['manifest']['maker'])
            return {key:parts[key] for key in ('staged','direct','reload','no_event')}
        with patch.object(R.F_PROTOCOL,'maker_offences',side_effect=decide_maker),patch.object(R.F_PROTOCOL,'property_offences',side_effect=lambda *args:parts['property']),patch.object(R.F_PROTOCOL,'bias_offences',side_effect=lambda *args:parts['bias']),patch.object(R.F_PROTOCOL,'stamping_offences',side_effect=lambda *args:parts['stamping']):
            got=R.fire_readings(raw);self.assertEqual(got['downwind_fire']['value'],'PASS');self.assertEqual(got['maker']['value'],'PASS')
            for key,affected,unaffected in [('bias','downwind_fire','maker'),('stamping','stamping','downwind_fire'),('property','maker','downwind_fire'),('direct','maker','stamping')]:
                parts[key]=['genuine native protocol fault']
                rows=R.fire_readings(raw);self.assertEqual(rows[affected]['value'],'FAIL',key);self.assertEqual(rows[unaffected]['value'],'PASS',key)
                parts[key]=[]
            parts.pop('bias')
            with self.assertRaises(KeyError):R.fire_readings(raw)
    def test_actual_plan_has_no_unbound_family_bar(self):
        import json
        import ripple_range as RIPPLE
        import stall_forms_producer as STALL
        configuration=json.loads((R.HERE.parents[2]/'design/concepts/LeaningScrub/version/range.json').read_text())
        observations={k:dict(outcome='PASS',faults=[],native=k) for k in ('native_cast','cuts','settings','hatch','acoustic','persistence')}
        loaded=R.loaded_readings(dict(value='PASS',evidence=dict(observations=observations)),dict(value='PASS',evidence={'native':'original walk'}))
        for scene in configuration['scenes']:
            if scene['name']=='fire_accountability':continue  # Each native fire part is decided separately above.
            known=set(getattr(R._module(scene['name']),'BARS',()))
            if scene['name']=='loaded_colony':known.update(loaded)
            if scene['name']=='runway_ecology':
                known.update(RIPPLE.BARS);known.update(bar for bars in STALL.CHECK.BARS.values() for bar in bars)
            known.update(R.deferred_readings(scene['bars']));known.update(R.OWNER_FLIGHT)
            self.assertFalse(set(scene['bars'])-known,scene['name']+': native bar has no binding')

    def test_missing_reading_never_becomes_an_acceptance(self):
        got=R.complete('weather_plain',{'weather_calendar':dict(value='PASS',evidence={'native':1})},['weather_calendar','wind_sound'])
        self.assertEqual(got['weather_calendar']['value'],'PASS');self.assertEqual(got['wind_sound']['value'],'UNMEASURED')
        self.assertIn('weather_plain',got['wind_sound']['evidence']['command'])
    def test_original_map_registry_rejects_substitution_before_cleanup(self):
        native=dict(current_map=1,maps=[dict(mapId=1,tile=33,size=[250,250]),dict(mapId=2,tile=44,size=[250,250])])
        expected=[dict(name='one',tile=33,size=[250,250]),dict(name='two',tile=44,size=[250,250])]
        self.assertEqual([r['mapId'] for r in R.owned_records(native,expected)],[1,2])
        for key,value in [('tile',55),('size',[249,250])]:
            bad=copy.deepcopy(native);bad['maps'][1][key]=value
            with self.assertRaises(ValueError):R.owned_records(bad,expected)
        bad=copy.deepcopy(native);bad['maps'].append(copy.deepcopy(bad['maps'][0]))
        with self.assertRaises(ValueError):R.owned_records(bad,expected)

    def test_loaded_subparts_preserve_unmeasured_and_faults_independently(self):
        observations={k:dict(outcome='PASS',faults=[],original=k) for k in ('native_cast','cuts','settings','hatch','acoustic','persistence')}
        payload=dict(value='PASS',evidence=dict(observations=observations))
        walk=dict(value='PASS',evidence=dict(original_workers=['worker'+str(i) for i in range(40)]))
        self.assertEqual(R.loaded_readings(payload,walk)['native_cast']['value'],'PASS')
        observations['acoustic']['outcome']='UNMEASURED'
        observations['settings']['faults']=['actual restored setting differs']
        rows=R.loaded_readings(payload,walk)
        self.assertEqual(rows['acoustic_payload']['value'],'UNMEASURED')
        self.assertEqual(rows['settings']['value'],'FAIL')
        self.assertEqual(rows['biome_cast']['value'],'PASS')
        self.assertEqual(rows['smother_claim']['value'],'PASS')
        self.assertEqual(rows['colony_walk']['evidence']['actual_walk'],walk['evidence'])
        del observations['hatch']
        with self.assertRaises(ValueError):R.loaded_readings(payload,walk)

    def test_source_preparation_uses_one_unchanged_install_before_real_addition(self):
        import prior_save_acquisition as A
        import tempfile,json
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);here=root/'src/RimMandrake/LeaningScrub';here.mkdir(parents=True)
            metadata=root/'prior.json';record=dict(path='unchanged_original.rws',sha256='a'*64);metadata.write_text(json.dumps(record))
            session=SimpleNamespace(run_dir=str(root/'run'));spec=dict(preparation=dict(inputs=['prior.json']))
            installed=dict(path='actual_native_Saves/disposable.rws',sha256='a'*64);raw=dict(source=record,original_identity_readings=['actual native original census'])
            order=[]
            with patch.object(R,'HERE',here),patch.object(A,'install_source',side_effect=lambda *a:order.append('install') or installed) as install,patch.object(A,'add_to_loaded_small',side_effect=lambda *a:order.append('actual add') or raw) as addition:
                result=R.prepare(session,spec)
            self.assertEqual(order,['install','actual add']);self.assertEqual(install.call_args.args[:2],(session,record));self.assertEqual(addition.call_args.args[:2],(session,installed))
            self.assertEqual(result['prior_addition'],raw)

    def test_prior_transport_reads_the_real_get_game_info_shape_and_still_refuses_failures(self):
        # rimworld/get_game_info carries no payload `success`; only its envelope says Completed (measured on Steve1, 2026-12-13).
        import prior_save_acquisition as A
        from types import SimpleNamespace
        info=dict(status='game_loaded',ticksGame=2,mapCount=1,selectedPawns=[],operation=dict(Status='Completed',Success=True))
        self.assertEqual(A._call(SimpleNamespace(_look=lambda tool,**k:info),'rimworld/get_game_info'),info)
        for bad in (dict(success=False,operation=dict(Success=True)),dict(ticksGame=2),dict(ticksGame=2,operation=dict(Success=False)),None):
            with self.assertRaises(ValueError):A._call(SimpleNamespace(_look=lambda tool,**k:bad),'rimworld/get_game_info')

    def test_payload_hidden_reads_a_def_type_without_the_field_as_shown(self):
        # jawa/get_defs answers '(no such field)' for `hidden` on all 136 shipped defs (Steve1, 2026-12-13).
        import loaded_payload_range as L
        self.assertFalse(L.hidden({'hidden':'(no such field)'}));self.assertFalse(L.hidden({}));self.assertTrue(L.hidden({'hidden':'True'}))
        for bad in ({'hidden':'maybe'},{'hidden':None}):
            with self.assertRaises(ValueError):L.hidden(bad)

    def test_payload_floors_and_raw_native_readings_survive_bar_binding(self):
        observations={k:dict(outcome='PASS',faults=[],original=k) for k in ('native_cast','cuts','settings','hatch','acoustic','persistence','runtime','visual','recovery','payload')}
        payload=dict(value='PASS',evidence=dict(observations=observations))
        walk=dict(value='PASS',evidence=dict(original='actual forty-worker arms'))
        rows=R.loaded_readings(payload,walk)
        self.assertEqual(rows['colony_walk']['evidence']['loaded_payload'],payload['evidence'])
        self.assertEqual(rows['colony_walk']['evidence']['actual_walk'],walk['evidence'])

    def test_workload_timer_wraps_one_real_native_phase_before_any_reload(self):
        from contextlib import contextmanager
        from types import SimpleNamespace
        order=[];ids=['original'+str(i) for i in range(40)]
        class Session:
            def _look(self,tool,**args):
                order.append(tool)
                if tool=='jawa/pawn_census':return dict(success=True,pawns=[dict(id=i) for i in ids])
                if tool=='jawa/time_perf':return dict(success=True,meanTickTime=1.)
                if tool=='jawa/map_info':return dict(success=True,mapId=4)
                raise AssertionError('unexpected native write/read '+tool)
        @contextmanager
        def timer(port,ticks,map_id):
            self.assertEqual((ticks,map_id),(30,4));order.append('timer.begin');data={}
            yield data
            order.append('timer.end');data['window']=dict(raw='native window')
        with patch.object(R.PAYLOAD,'timing_window',timer),patch.object(R.COLONY.Port,'advance',side_effect=lambda ticks:order.append('native.tick')):
            port=R.TimedColonyPort(Session(),dict(rect=[10,10,96,96],colonists=ids))
            port.advance(30);port.advance(30)
        self.assertEqual(order.count('timer.begin'),1);self.assertEqual(order.count('native.tick'),2)
        self.assertLess(order.index('timer.begin'),order.index('native.tick'));self.assertLess(order.index('native.tick'),order.index('timer.end'))
        self.assertEqual(port.work['original_colonists'],ids);self.assertEqual(port.work['native_phase_ticks'],30)

    def test_runway_stages_ripple_before_globally_last_sealed_stall(self):
        from types import SimpleNamespace
        import ripple_range as RIPPLE
        order=[];session=SimpleNamespace();bay=dict(name='runway_ecology',rect=[10,10,224,224])
        ecology=dict(bay_pawns=['eco'],range_maps=[dict(mapId=1)])
        ripple=dict(bay_pawns=['rip'],range_maps=[dict(mapId=2)])
        stall=dict(bay_pawns=['stall']);record=dict(mapId=3)
        with patch.object(R.PAYLOAD.Port,'map',return_value=dict(mapId=1,tile=11,sizeX=250,sizeZ=250,mapBiome='RM_LeaningScrub')),patch.object(R,'_spec',return_value={}),patch('range_maps.inputs',return_value=[]),patch.object(R.FLIGHTS,'census',return_value=dict(maps=[])),patch.object(R.FLIGHTS,'prune_owned',return_value={}),patch.object(R,'_module',return_value=SimpleNamespace(stage=lambda *a:order.append('ecology') or ecology)),patch.object(RIPPLE,'stage',side_effect=lambda *a:order.append('ripple') or ripple),patch.object(R,'_aux_stall',side_effect=lambda *a:order.append('sealed stall') or (stall,record)):
            result=R.stage(session,bay)
        self.assertEqual(order,['ecology','ripple','sealed stall'])
        self.assertEqual(result['bay_pawns'],['eco','rip','stall'])
        self.assertEqual(result['range_maps'],[dict(mapId=1),dict(mapId=2),dict(mapId=3)])
        self.assertIs(result['parts']['ripple'],ripple)

    def test_runway_reads_original_ripple_and_keeps_its_independent_fault(self):
        import contextlib
        from types import SimpleNamespace
        import ripple_range as RIPPLE
        import stall_forms_range as STALL
        order=[];session=SimpleNamespace();parts=dict(ecology={'native':'eco'},ripple={'native':'ripple'},stall={'native':'stall'})
        staged=dict(scene='runway_ecology',rect=[10,10,224,224],parts=parts)
        @contextlib.contextmanager
        def selected(*args):order.append('stall enter');yield;order.append('stall leave')
        eco=dict(ribbon_route=dict(value='PASS',evidence={'original':'route'}))
        rip=dict(ripple=dict(value='FAIL',evidence={'original':'real native ripple defect'}))
        stall=dict(stall_wait=dict(value='PASS',evidence={'original':'wait'}))
        with patch.object(R,'_module',return_value=SimpleNamespace(read=lambda *a:order.append('ecology') or eco)),patch.object(RIPPLE,'read',side_effect=lambda *a:order.append('ripple') or rip) as read,patch.object(R,'_on_stall',selected),patch.object(STALL,'read',side_effect=lambda *a:order.append('stall') or stall),patch.object(R,'_scene',return_value=dict(bars=['ripple','stall_wait'])):
            got=R._read(session,staged)
        self.assertEqual(order,['ecology','ripple','stall enter','stall','stall leave'])
        self.assertEqual(read.call_args.args,(session,parts['ripple']))
        self.assertEqual(got['ripple']['value'],'FAIL');self.assertEqual(got['stall_wait']['value'],'PASS')

    def test_loaded_exception_restores_original_session_inputs(self):
        from types import SimpleNamespace
        prior={'prior_addition':{'original':'base save'}};session=SimpleNamespace(loaded_payload_inputs=prior)
        staged=dict(parts=dict(colony=dict(manifest=dict(rect=[10,10,96,96])),persistence={},payload={}))
        fake=SimpleNamespace(rect=[10,10,96,96])
        with patch.object(R,'TimedColonyPort',return_value=fake),patch.object(R.PAYLOAD.Port,'map',return_value=dict(mapId=4)),patch.object(R.COLONY,'read',side_effect=ValueError('actual worker phase unread')):
            with self.assertRaisesRegex(ValueError,'worker phase'):R._loaded(session,staged)
        self.assertIs(session.loaded_payload_inputs,prior)


    def test_deferred_scope_is_preserved_without_acceptance_or_guessed_authority(self):
        record=dict(inventory=[dict(id='calling_pyre',scope='later',scope_source='OWNER:real_record'),dict(id='weather_calendar',scope='not_opened')])
        got=R.deferred_readings(['calling_pyre','weather_calendar'],record)
        self.assertEqual(set(got),{'calling_pyre'});self.assertEqual(got['calling_pyre']['value'],'LATER');self.assertFalse(got['calling_pyre']['evidence']['acceptance'])
        record['inventory'][0]['scope_source']='builder_guess'
        with self.assertRaises(ValueError):R.deferred_readings(['calling_pyre'],record)

    def test_no_grounded_fact_can_become_a_prohibited_flight_pass(self):
        out=R.owner_flight_readings('runway_ecology',['bloom','shirrel_glide'],dict(bloom=dict(value='PASS',evidence={'ground':'real'})))
        self.assertEqual(out['bloom']['value'],'UNMEASURED');self.assertEqual(out['shirrel_glide']['value'],'UNMEASURED')
        self.assertEqual(out['bloom']['evidence']['grounded_observations']['evidence'],{'ground':'real'})
        self.assertTrue(out['bloom']['evidence']['command'])

    def test_original_family_map_registry_requires_saved_native_ids_and_auxiliaries(self):
        from types import SimpleNamespace
        session=SimpleNamespace();primary=dict(name='weather_plain',mapId=4,tile=44,size=[250,250],biome='RM_LeaningScrub');aux=dict(name='wind',mapId=7,tile=77,size=[100,100],biome='RM_LeaningScrub')
        staged=dict(scene='weather_plain',rect=[10,10,160,180],original_map=primary,range_maps=[aux])
        native=dict(current_map=4,maps=[dict(mapId=4,tile=44,size=[250,250]),dict(mapId=7,tile=77,size=[100,100])])
        info=dict(success=True,tileValid=True,mapId=4,tile=44,sizeX=250,sizeZ=250,mapBiome='RM_LeaningScrub')
        with patch.object(R.FLIGHTS,'census',return_value=native),patch.object(R.PAYLOAD.Port,'map',return_value=info):
            self.assertEqual(R.family_maps(session,staged),[primary,aux])
            for field,value in [('mapId',5),('tile',55),('size',[249,250]),('biome','Substitute')]:
                bad=copy.deepcopy(staged);bad['original_map'][field]=value
                with self.assertRaises(ValueError,msg=field):R.family_maps(session,bad)
            bad=copy.deepcopy(staged);bad['range_maps'][0]['mapId']=8
            with self.assertRaises(ValueError):R.family_maps(session,bad)
            del bad['original_map']
            with self.assertRaises(ValueError):R.family_maps(session,bad)

    def test_actual_public_empty_reader_refuses_missing_fixture_before_process_or_output(self):
        from types import SimpleNamespace
        session=SimpleNamespace(game=None)
        with patch.object(R.subprocess,'check_output',side_effect=AssertionError('empty reader must not start a process')):
            with self.assertRaisesRegex(ValueError,'original primary map'):R.read(session,dict(scene='weather_plain'))

    def test_all_six_actual_native_hunt_predicates_pass_the_same_strict_hook_gate(self):
        import stall_forms_range as N
        import scene_cond as c
        from types import SimpleNamespace
        class Session:
            def run(self,**kw):
                self.tree=c.compile_until(kw['until'])[0]
                self_test.assertEqual(kw['limit'],6000);self_test.assertEqual(kw['speed'],'Normal')
                return SimpleNamespace(why='hit',tick_from=10,tick=11,trace='native_fixture_trace')
        self_test=self;session=Session();port=N.NativePort(session,[10,10,96,96])
        root='static:'+N.P.EDGE
        guard=c.value(root,'Active.HuntGuardOkay')==False
        counters=dict(hunt_attempts=2,hunt_attacks=3,hunt_passes=5,ripple_passes=7)
        attempt=c.value(root,'Active.HuntAttempts')>2
        expected={
            'attempt':attempt,
            'attack':(c.value(root,'Active.HuntAttacks')>3)|(c.value('thing:original_actor','CurJobDef.defName')!='PredatorHunt'),
            'pass':(c.value(root,'Active.HuntPasses')>5)|attempt,
            'arrival':(c.value('thing:original_prey','pather.Moving')==False)|attempt,
            'ripple':(c.value(root,'Active.RipplePasses')>7)|attempt,
            'clock':c.game.tick>=12,
        }
        for mode, condition in expected.items():
            with self.subTest(mode=mode):
                result=port.hunt_until(mode,counters,actor='original_actor',prey='original_prey',limit=6000,target_tick=12)
                self.assertEqual(session.tree,c.compile_until(condition|guard)[0])
                self.assertEqual(result['mode'],mode);self.assertEqual(result['tick'],11)

def t_composition_readings():
    t=SavedRange();t.test_merge_keeps_every_independent_fault_and_missing_evidence();t.test_fire_native_parts_cannot_hide_behind_whole_family_pass();t.test_actual_plan_has_no_unbound_family_bar();t.test_missing_reading_never_becomes_an_acceptance();t.test_loaded_subparts_preserve_unmeasured_and_faults_independently();t.test_payload_floors_and_raw_native_readings_survive_bar_binding()
def t_original_map_and_lifecycle():
    t=SavedRange();t.test_original_map_registry_rejects_substitution_before_cleanup();t.test_source_preparation_uses_one_unchanged_install_before_real_addition();t.test_workload_timer_wraps_one_real_native_phase_before_any_reload();t.test_runway_stages_ripple_before_globally_last_sealed_stall();t.test_runway_reads_original_ripple_and_keeps_its_independent_fault();t.test_loaded_exception_restores_original_session_inputs();t.test_original_family_map_registry_requires_saved_native_ids_and_auxiliaries();t.test_actual_public_empty_reader_refuses_missing_fixture_before_process_or_output()
def t_grounded_native_bound():
    t=SavedRange();t.test_all_six_actual_native_hunt_predicates_pass_the_same_strict_hook_gate()
def t_no_owner_flight_acceptance():
    t=SavedRange();t.test_deferred_scope_is_preserved_without_acceptance_or_guessed_authority();t.test_no_grounded_fact_can_become_a_prohibited_flight_pass()

def main():
    # The count printed is the count run: the SavedRange cases ran nowhere before 2026-12-13 while main() printed their number.
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(SavedRange);cases=suite.countTestCases()+4
    result=unittest.TextTestRunner().run(suite);worst=len(result.failures)+len(result.errors)
    for test in (t_composition_readings,t_original_map_and_lifecycle,t_grounded_native_bound,t_no_owner_flight_acceptance):
        try:test()
        except BaseException:
            import traceback;traceback.print_exc();worst+=1
    print('saved range composition worst=%d faults; limit=0; cases=%d'%(worst,cases));return 1 if worst else 0
if __name__=='__main__':raise SystemExit(main())
