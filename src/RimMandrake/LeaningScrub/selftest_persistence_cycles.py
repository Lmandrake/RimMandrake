"""Adversarial production recordings; no game or mod verdict stubs."""
import unittest,copy

class Persistence(unittest.TestCase):
    def recording(self,index=0):
        import economy_capture as E
        tree='Tree'+str(index);stand='Stand'+str(index);blanket='Blanket'+str(index);wool='Wool'+str(index);wood='Wood'+str(index);fiber='Fiber'+str(index)
        m=dict(worker='Human1',map=4,duration=7200000,pass_interval=2500,cycles=[dict(tree='Tree'+str(i),stand='Stand'+str(i)) for i in range(30)])
        def obj(id,def_,count,family='items'):
            return dict(id=id,def_=def_,**{'def':def_},count=count,family=family,owner='map4',fields=['rmSweetlineFeltStore'] if family=='bank' else ['stackCount'],fraction=0 if family=='bank' else None,meta={})
        bank=obj(tree+':bank','RM_SweetlineTree',0,'bank');claim=obj(stand+':claim','RM_VenomvineThicket',1,'claims')
        before=dict(map=4,tick=index*5000,objects=[bank,obj(fiber,'RM_FuzzFiber',40)])
        after=dict(map=4,tick=index*5000+4000,objects=[bank,obj(wool,'RM_SweetlineWool',5),obj(wood,'RM_DeadVenomvine',10)])
        events=[]
        for kind,id,amount,reason in [('produce',wool,20,'native spawn'),('consume',wool,15,'native split'),('consume',fiber,40,'native destroy'),('produce',blanket,1,'native spawn'),('produce',stand+':claim',1,'completed smother claim'),('consume',blanket,1,'native destroy'),('resource_destroy',stand,1,__import__('json').dumps(claim)),('produce',wood,10,'native spawn')]:
            offset=100 if id==wool and kind=='produce' else 500 if id in (wool,fiber) or (id==blanket and kind=='produce') else 1000 if id in (stand+':claim',blanket) else 3500
            events.append(dict(sequence=len(events)+1,tick=before['tick']+offset,kind=kind,id=id,amount=amount,reason=reason))
        economy=dict(schema=1,source='production',capture='cycle'+str(index),complete=True,failure=None,active=False,scope=dict(items='all_noncompressible_map_and_held_items',excluded_compressible_defs=[]),before=before,after=after,required=['bank'],events=events)
        native_events=[dict(kind='plant_collected',actor='Human1',plant=tree,job='Harvest',mode='Harvest',job_id='h',tick=before['tick']+100),dict(kind='recipe_product',actor='Human1',recipe='RM_Make_SmotherBlanket',job='DoBill',job_id='c',**{'def':'RM_SmotherBlanket'},count=1,product=blanket,tick=before['tick']+500),dict(kind='claim_start',stand=stand,duration=7200000,due=before['tick']+3500,valid=True,production_job=True,tick=before['tick']+1000),dict(kind='claim_payout',stand=stand,natural=True,tick=before['tick']+3500)]
        native_events=[dict(kind='sweetline_base_yield',tree=tree,worker='Human1',amount=20,native=True,tick=before['tick']+100),dict(kind='sweetline_base_placement',tree=tree,worker='Human1',amount=20,raw_roll=20,native=True,thing=wool,tick=before['tick']+100)]+native_events
        for i,e in enumerate(native_events,1):e['sequence']=i
        def frame(offset,growth=1,smothered=False,present=True):
            return dict(map=4,tick=before['tick']+offset,objects=[dict(id=tree,present=True,growth=growth,harvestable=growth>=1),dict(id=stand,present=present,claim=dict(smothered=smothered,valid=smothered,duration=7200000,scheduled_duration=2500,start=before['tick']+1000,due=before['tick']+3500))])
        frames=[frame(0),frame(100,.05),frame(500,.05),frame(1000,.05,True),frame(4000,.05,True,False)]
        native=dict(schema=1,source='native_stall_forms',complete=True,active=False,install_errors=[],events=native_events,frame=frames[-1])
        row=dict(index=index,frames=frames,native=native,economy=economy,phases=[dict(state='PASS',ticks=1000,limit=6000)]*4,retention=dict(source='native_production_retention',map=4,tick=after['tick'],claim_refs=[],pending_refs=[]),save=dict(bytes=1000,sha='nativebytes'),textures=dict(success=True,totals=dict(profilerBytes=4096),mods=[],textures=4))
        self.assertEqual(E.evaluate(economy)['outcome'],'PASS',E.evaluate(economy))
        return row,m
    def test_native_cycle_requires_actual_original_harvest_craft_claim_and_mature(self):
        import persistence_protocol as P
        row,m=self.recording();self.assertEqual(P.cycle_faults(row,m),[])
        for fault in ('receipt','actor','helper','early','claim','leak','profiler','tree','economy','product','clock','flow_clock','yield'):
            r=copy.deepcopy(row)
            if fault=='receipt':r['native']['events'].pop()
            elif fault=='actor':next(e for e in r['native']['events'] if e['kind']=='plant_collected')['actor']='replacement'
            elif fault=='helper':next(e for e in r['native']['events'] if e['kind']=='claim_start')['production_job']=False
            elif fault=='early':next(e for e in r['native']['events'] if e['kind']=='claim_payout')['tick']=3499
            elif fault=='claim':r['frames'][3]['objects'][1]['claim']['duration']=2500
            elif fault=='leak':r['retention']['claim_refs']=[dict(id='Stand0',destroyed=True)]
            elif fault=='profiler':r['textures']['totals']['profilerBytes']=None
            elif fault=='tree':r['frames'][-1]['objects'][0]['growth']=1
            elif fault=='economy':r['economy']['events'].pop()
            elif fault=='product':next(e for e in r['native']['events'] if e['kind']=='recipe_product')['product']='Fiber0'
            elif fault=='flow_clock':next(e for e in r['economy']['events'] if e['id']=='Blanket0' and e['kind']=='produce')['tick']+=1
            elif fault=='yield':next(e for e in r['native']['events'] if e['kind']=='sweetline_base_yield')['amount']=0
            else:r['frames'][-1]['tick']=-1
            self.assertTrue(P.cycle_faults(r,m),fault)
    def test_thirty_original_cycles_no_replay_or_partial_window(self):
        import persistence_protocol as P
        rows=[self.recording(i)[0] for i in range(30)];m=self.recording()[1]
        self.assertEqual(P.series_faults(rows,m),[])
        self.assertTrue(P.series_faults(rows[:-1],m))
        r=copy.deepcopy(rows);r[2]=r[1];self.assertTrue(P.series_faults(r,m))
    def test_actual_source_save_metadata_and_bytes_are_not_forged(self):
        import prior_save_acquisition as A
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'actual_disposable.rws'
            def xml(extra='',mod=''):
                return '<savegame><meta><gameVersion>1.6.4871</gameVersion><modIds>'+''.join('<li>'+p+'</li>' for p in sorted(A.OFFICIAL))+mod+'</modIds></meta><game><tickManager><ticksGame>1</ticksGame></tickManager><maps><li><uniqueID>4</uniqueID><mapInfo><size>(250, 1, 250)</size></mapInfo>'+extra+'</li></maps></game></savegame>'
            original=xml();path.write_text(original);record=A.inspect_source(path)
            self.assertTrue(record['eligible']);self.assertEqual(path.read_text(),original)
            for extra,mod in [('<li Class="RimMandrake.LeaningScrub.RM_MapComponent_Lean"/>',''),('<rmSweetlineFeltStore>1</rmSweetlineFeltStore>',''),('', '<li>mandrake.rm.biomes</li>'),('<def>RM_Fuzz</def>','')]:
                path.write_text(xml(extra,mod));self.assertFalse(A.inspect_source(path)['eligible'])
            self.assertEqual(path.read_text(),xml('<def>RM_Fuzz</def>',''))
            path.rename(path.with_name('CANONICAL_owner.rws'))
            self.assertFalse(A.inspect_source(path.with_name('CANONICAL_owner.rws'))['loadable'])
    def test_native_double_scale_readback_and_cancellation_restore(self):
        import persistence_cycles as C
        class Port:
            def __init__(self):self.value='1';self.writes=[]
            def get(self,*args):return self.value
            def call(self,tool,**a):self.writes.append(a['value']);self.value=format(float(a['value']),'.15g');return dict(success=True)
        port=Port()
        with self.assertRaises(KeyboardInterrupt):
            with C.clock_scale(port,2500/7200000):raise KeyboardInterrupt('original stop')
        self.assertEqual(port.value,'1');self.assertEqual(len(port.writes),2)
    def test_historical_base_original_id_comparison_refuses_substitutions(self):
        import prior_save_acquisition as A
        original=dict(mapId=4,size=[250,250],things=[dict(id='Human1',def_='Human',x=5,z=6,stackCount=1)])
        current=dict(mapId=4,sizeX=250,sizeZ=250);rows=[dict(id='Human1',**{'def':'Human'},x=5,z=6,stackCount=1)]
        self.assertEqual(A.source_identity_faults(original,current,rows),[])
        for fault in ('missing','duplicate','moved','map'):
            r=copy.deepcopy(rows);m=copy.deepcopy(current)
            if fault=='missing':r=[]
            elif fault=='duplicate':r+=r
            elif fault=='moved':r[0]['x']=8
            else:m['mapId']=5
            self.assertTrue(A.source_identity_faults(original,m,r),fault)
    def test_load_wipe_excuses_only_filth_under_a_non_standable_thing(self):
        # Map.FinalizeLoading spawns compressed chunks and buildings after full-saved filth with WipeMode.FullRefund;
        # GenSpawn.SpawningWipes wipes filth under any non-Standable thing (1058 such on Steve1's prior base load, 2026-12-13).
        import prior_save_acquisition as A
        original=dict(mapId=4,size=[250,250],things=[dict(id='Filth_MachineBits1',def_='Filth_MachineBits',x=5,z=6,stackCount=1),
                                                     dict(id='Filth_MachineBits2',def_='Filth_MachineBits',x=9,z=9,stackCount=1),
                                                     dict(id='Steel3',def_='Steel',x=7,z=7,stackCount=1)])
        current=dict(mapId=4,sizeX=250,sizeZ=250)
        defs={'Filth_MachineBits':('Filth','Standable'),'Steel':('Item','Standable'),'ChunkSandstone':('Item','PassThroughOnly'),'Plant_Grass':('Plant','Standable')}
        def session(cells):
            def look(tool,**a):
                if tool=='jawa/get_defs':
                    names=[s.split('/',1)[1] for s in a['defs'].split(';')]
                    return dict(success=True,malformed=[],defs=[dict(defName=n,found=True,fields=dict(category=defs[n][0],passability=defs[n][1])) for n in names])
                if tool=='rimworld/get_cell_info':return dict(success=True,cell=dict(x=a['x'],z=a['z'],things=[dict(defName=d) for d in cells.get((a['x'],a['z']),[])]))
                raise AssertionError(tool)
            from types import SimpleNamespace
            return SimpleNamespace(_look=look)
        rows=[dict(id='Filth_MachineBits2',**{'def':'Filth_MachineBits'},x=9,z=9,stackCount=1),dict(id='Steel3',**{'def':'Steel'},x=7,z=7,stackCount=1)]
        wiped=A.load_wiped_filth(session({(5,6):['ChunkSandstone']}),original,rows)
        self.assertEqual(sorted(wiped),['Filth_MachineBits1']);self.assertEqual(A.source_identity_faults(original,current,rows,wiped),[])
        # the same miss on open ground, under a standable plant, or a missing non-filth object stays a fault
        for cells,kept in (({},rows),({(5,6):['Plant_Grass']},rows),({(5,6):['ChunkSandstone'],(7,7):['ChunkSandstone']},rows[:1])):
            wiped=A.load_wiped_filth(session(cells),original,kept)
            self.assertTrue(A.source_identity_faults(original,current,kept,wiped),(cells,kept))
    def test_actual_cycle_transport_orders_native_jobs_and_collects_real_channels(self):
        import persistence_cycles as C
        from unittest.mock import patch
        sample,m=self.recording();m['rect']=[1,1,96,96];m['billIndex']=0
        class Port:
            def __init__(self):self.calls=[];self.step=0;self.s=type('S',(),dict(id='persistence.protocol'))()
            def call(self,tool,**a):
                self.calls.append((tool,a))
                if tool=='jawa/static_call':
                    if a['type']==C.N.EDGE:
                        packet=copy.deepcopy(sample['native']);packet['active']=a['method']!='Stop';packet['frame']=copy.deepcopy(sample['frames'][self.step])
                        packet['events']=packet['events'][:[0,3,4,5,6][self.step]];return dict(success=True,result=__import__('json').dumps(packet))
                    if a['type']==C.E.EXPORT:
                        packet=copy.deepcopy(sample['economy']);packet['active']=a['method']!='Stop';packet['capture']='persistence.protocol_production_0';return dict(success=True,result=__import__('json').dumps(packet))
                if tool=='jawa/texture_memory':return sample['textures']
                if tool=='jawa/configure_bill':return dict(success=True,repeatCount=a.get('repeatCount',0),suspended=a['suspended'])
                return dict(success=True,accepted=True)
            def static(self,type_,method,args=''):return sample['retention']
            def save(self,name):return sample['save']
            def advance(self,ticks):self.step+=1
        class Walk:
            def __init__(self,port,manifest):self.p=port;self.record=[]
            def order(self,pawn,job,**args):return C.W.checked(self.p,'jawa/ordered_job',pawnId=pawn,jobDef=job,**args)
            def phase(self,name,predicate):
                self.p.advance(1);self.assertion=predicate()
                if not self.assertion:raise AssertionError('real phase did not observe native receipt')
                return dict(name=name,state='PASS',ticks=1,limit=6000)
        runner=C.Runner.__new__(C.Runner);runner.port=Port();runner.colony=dict(hand_bench='Bench1',capture_events=100000,capture_objects=100000);runner.m=m;runner.rows=[];runner.active_economy=None;runner.active_native=False
        with patch.object(C.W,'Walk',Walk):row=runner.cycle(0)
        self.assertEqual(row['faults'],[]);self.assertFalse(runner.active_native);self.assertIsNone(runner.active_economy)
        calls=runner.port.calls
        self.assertEqual([a['jobDef'] for tool,a in calls if tool=='jawa/ordered_job'],['Harvest','RM_SmotherVenomvine'])
        self.assertEqual(len([1 for tool,a in calls if tool=='jawa/bill_add']),0,'read must reuse its one pre-baseline bill, not accumulate30completedbills')
        self.assertEqual([a['suspended'] for tool,a in calls if tool=='jawa/configure_bill'],[False,True])
        self.assertEqual(len([1 for tool,a in calls if tool=='jawa/do_bill_now']),1)
        forbidden=('spawn_batch','set_plants','comp_set','pawn_need','set_thing_props')
        self.assertFalse(any(any(name in tool for name in forbidden) for tool,a in calls))
    def test_protected_base_save_yields_only_an_unchanged_disposable_copy(self):
        import prior_save_acquisition as A
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'CANONICAL_base.rws';copy=Path(tmp)/'disposable_base.rws'
            p.write_text('<savegame><meta><modIds>'+''.join('<li>'+m+'</li>' for m in A.OFFICIAL)+'</modIds></meta><game><tickManager><ticksGame>1</ticksGame></tickManager><maps><li><uniqueID>4</uniqueID><mapInfo><size>(250, 1, 250)</size></mapInfo></li></maps></game></savegame>')
            before=p.read_bytes();source=A.inspect_source(p);self.assertTrue(source['eligible']);self.assertFalse(source['loadable'])
            acquired=A.acquire_disposable(p,copy);self.assertTrue(acquired['loadable']);self.assertEqual(copy.read_bytes(),before);self.assertEqual(p.read_bytes(),before)
            with self.assertRaises(ValueError):A.acquire_disposable(copy,p)
            with self.assertRaises(ValueError):A.acquire_disposable(p,copy)
    def test_actual_host_install_checks_original_hash_before_any_load_or_save(self):
        import prior_save_acquisition as A
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);source=folder/'source.rws';saves=folder/'Saves';saves.mkdir()
            source.write_text('<savegame><meta><modIds>'+''.join('<li>'+m+'</li>' for m in A.OFFICIAL)+'</modIds></meta><game><tickManager><ticksGame>1</ticksGame></tickManager><maps><li><uniqueID>4</uniqueID><mapInfo><size>(250, 1, 250)</size></mapInfo></li></maps></game></savegame>')
            record=A.inspect_source(source)
            class Session:
                def __init__(self):self.calls=[]
                def _look(self,tool,**a):
                    self.calls.append((tool,a))
                    if tool=='jawa/static_call' and a['method']=='get_SavedGamesFolderPath':return dict(success=True,result=str(saves))
                    if tool=='jawa/static_call' and a['method']=='ReadAllText':return dict(success=True,result=Path(a['args']).read_text())
                    raise AssertionError(tool)
            session=Session()
            with patch.object(A,'_gate',return_value=dict(state='OPEN')):
                installed=A.install_source(session,record,'native_copy')
                self.assertEqual(installed['sha256'],record['sha256']);self.assertEqual((saves/'native_copy.rws').read_bytes(),source.read_bytes())
                wrong=dict(record,sha256='0'*64)
                with self.assertRaises(ValueError):A.install_source(session,wrong,'not_created')
            self.assertFalse((saves/'not_created.rws').exists());self.assertTrue(all(t=='jawa/static_call' for t,a in session.calls))
    def test_only_actual_waiting_originals_are_released_no_false_noop_refusal(self):
        import persistence_cycles as C
        class Port:
            def __init__(self,waiting):self.waiting=waiting;self.calls=[]
            def call(self,tool,**a):
                self.calls.append((tool,a))
                if tool=='jawa/pawn_census':return dict(success=True,pawns=[dict(id='Human1',job=dict(def_='Wait',**{'def':'Wait' if self.waiting else 'Ingest'}))])
                if tool=='jawa/pen_release':return dict(success=self.waiting)
                raise AssertionError(tool)
        for waiting in (False,True):
            port=Port(waiting);result=C.release_waiting(port,['Human1']);self.assertEqual(len(result['released_waiting']),int(waiting));self.assertEqual(len(port.calls),1+int(waiting))
    def test_cycle_cancel_stops_both_taps_restores_clock_and_never_hides_failed_cleanup(self):
        import persistence_cycles as C
        import json
        for stop_error in (False,True):
            class Port:
                def __init__(self):self.clock='1';self.calls=[];self.bill_suspended=True
                def get(self,type_,field):return self.clock if field=='ProofClockScale' else '120'
                def static(self,*a):return 7200000
                def call(self,tool,**a):
                    self.calls.append((tool,a))
                    if tool=='jawa/static_call':
                        if a['type']==C.N.EDGE:
                            if a['method']=='Stop' and stop_error:raise RuntimeError('native tap stop transport failed')
                            return dict(success=True,result=json.dumps(dict(schema=1,source='native_stall_forms',complete=True,active=False,install_errors=[])))
                        if a['type']==C.E.EXPORT:return dict(success=True,result=json.dumps(dict(active=False,capture='owned-cycle')))
                    if tool=='jawa/pawn_census':return dict(success=True,pawns=[dict(id='Human'+str(i),job=dict(def_='Ingest',**{'def':'Ingest'})) for i in range(40)])
                    if tool=='jawa/mod_settings_field':self.clock=format(float(a['value']),'.15g');return dict(success=True)
                    if tool=='jawa/bill_list':return dict(success=True,billCount=1,bills=[dict(index=0,recipeDefName=C.W.BLANKET_RECIPE,suspended=self.bill_suspended)])
                    if tool=='jawa/configure_bill':self.bill_suspended=a['suspended'];return dict(success=True,suspended=self.bill_suspended)
                    raise AssertionError(tool)
            runner=C.Runner.__new__(C.Runner);runner.port=Port();runner.colony=dict(hand_bench='Bench1');runner.m=dict(cycles=[dict(stand='Stand'+str(i)) for i in range(30)],colonists=['Human'+str(i) for i in range(40)],pass_interval=2500,max_ticks=720000,billIndex=0);runner.rows=[];runner.partial=[];runner.active_native=False;runner.active_economy=None
            def cancelled(index):runner.port.bill_suspended=False;runner.active_native=True;runner.active_economy='owned-cycle';raise KeyboardInterrupt('original native cancellation')
            runner.cycle=cancelled
            with self.assertRaises(KeyboardInterrupt) as caught:runner.run()
            self.assertEqual(str(caught.exception),'original native cancellation');self.assertEqual(runner.port.clock,'1')
            self.assertTrue(runner.port.bill_suspended)
            self.assertTrue(any(t=='jawa/configure_bill' and a.get('giverId')=='Bench1' and a.get('billIndex')==0 and a.get('suspended') is True for t,a in runner.port.calls))
            stops=[a['type'] for t,a in runner.port.calls if t=='jawa/static_call' and a['method']=='Stop']
            self.assertEqual(stops,[C.N.EDGE,C.E.EXPORT])
            self.assertEqual(bool(getattr(caught.exception,'__notes__',[])),stop_error)
    def test_prior_addition_raw_packets_rechecked_and_missing_packets_never_pass(self):
        import persistence_protocol as Q,prior_save_acquisition as A,loaded_payload_range as L
        import validation as V,small_list
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'genuine.rws';p.write_text('<savegame><meta><modIds>'+''.join('<li>'+m+'</li>' for m in A.OFFICIAL)+'</modIds></meta><game><tickManager><ticksGame>1</ticksGame></tickManager><maps><li><uniqueID>4</uniqueID><mapInfo><size>(250, 1, 250)</size></mapInfo><things><thing Class="Pawn"><def>Human</def><id>Human1</id><pos>(5, 0, 6)</pos></thing><thing Class="Filth"><def>Filth_MachineBits</def><id>Filth_MachineBits1</id><pos>(7, 0, 8)</pos></thing></things></li></maps></game></savegame>')
            source=A.inspect_source(p);mods=sorted(A.OFFICIAL|{'brrainz.harmony','mandrake.rm.biomes'});model=V._payload_manifest();pres=V._save_manifest()
            shipped=[dict(defType=k.split('/')[0],defName=k.rsplit('/',1)[-1],found=True) for k in V.SHIPPED]
            probes=list(dict.fromkeys([V.ALIAS_CONTROL]+pres['aliases']+pres['tombstones']+pres['products']));found=set([V.ALIAS_CONTROL]+pres['products'])
            negative=[dict(defType=k.split('/')[0],defName=k.rsplit('/',1)[-1],found=k in found) for k in probes]
            row=dict(state='wordPASSisIgnored',source=source,loaded=dict(packageIds=mods),actual=dict(game=dict(ticksGame=2),map=dict(mapId=4)),original_identity_readings=[dict(original_map=4,current=dict(mapId=4,sizeX=250,sizeZ=250),things=dict(isCompleteList=True,things=[dict(id='Human1',**{'def':'Human'},x=5,z=6,stackCount=1)]),engine_load_wiped=dict(Filth_MachineBits1=['ChunkSandstone']))],absent_field_defaults=dict(source='native_production_retention',map=4,claim_refs=[],pending_refs=[],economy=dict(active=False,events=0,watched=0,actors=0,transient_refs=[]),native=dict(active=False,events=0,watched=0,roles=0)),loaded_payload=dict(shipped=shipped,loaded=dict(packageIds=mods),manifest=model,negative_probes=negative),log_records=[dict(name='whole-scene log window and same-list control',data=dict(scene='prior_unmodded_addition',tap_loss=0,owned_errors=[]))])
            # The existing policy resolver has separate installed-mod tests;
            # this protocol fixture isolates the actual source/native boundary.
            with patch.object(small_list,'walk_save_why',return_value=None):
                self.assertEqual(Q.addition_faults(row),[])
                # A load reads the saved tick plus one engine load tick (saved 1 -> 2, 4503 -> 4504, measured on Steve1 2026-12-13).
                for fault in ('identity','defaults','log','hash','shipped','probe','sourceclock','noloadtick','wiped_non_filth','wiped_empty_blocker','wiped_non_dict','wiped_unexcused'):
                    r=copy.deepcopy(row)
                    if fault=='identity':r['original_identity_readings'][0]['things']['things'][0]['id']='replacement'
                    elif fault=='defaults':r['absent_field_defaults']['claim_refs']=[dict(id='oldclaim')]
                    elif fault=='log':r['log_records'][0]['data']['tap_loss']=1
                    elif fault=='hash':r['source']['sha256']='wrong'
                    elif fault=='shipped':r['loaded_payload']['shipped']=[]
                    elif fault=='probe':r['loaded_payload']['negative_probes']=[]
                    elif fault=='noloadtick':r['actual']['game']['ticksGame']=1
                    elif fault=='wiped_non_filth':
                        r['original_identity_readings'][0]['things']['things']=[]
                        r['original_identity_readings'][0]['engine_load_wiped']['Human1']=['ChunkSandstone']
                    elif fault=='wiped_empty_blocker':r['original_identity_readings'][0]['engine_load_wiped']['Filth_MachineBits1']=[]
                    elif fault=='wiped_non_dict':r['original_identity_readings'][0]['engine_load_wiped']=['Filth_MachineBits1']
                    elif fault=='wiped_unexcused':r['original_identity_readings'][0]['engine_load_wiped']={}
                    else:r['actual']['game']['ticksGame']=3
                    self.assertTrue(Q.addition_faults(r),fault)
            with patch.object(small_list,'walk_save_why',return_value='wrong actual tier'):self.assertTrue(Q.addition_faults(row))
            class Port:
                def __init__(self,inputs):self.s=type('S',(),dict(id='payload.raw.persistence',loaded_payload_inputs=inputs))();self.cycles=0
                def rows(self):return {'Human1':dict(kindDef='Colonist',x=5,z=6,dead=False,downed=False)}
                def call(self,tool,**a):return dict(success=True,things=[],totals=dict(profilerBytes=1000))
                def save(self,name):return dict(bytes=1000,sha='sourcebytes')
                def reload(self,name):self.cycles+=1
            cycles=[self.recording(i)[0] for i in range(30)];manifest=self.recording()[1]
            with patch.object(small_list,'walk_save_why',return_value=None):
                valid=L.persistence(Port(dict(production_cycles=dict(manifest=manifest,cycles=cycles),prior_addition=row)),dict(rect=[0,0,112,112]))
                self.assertEqual(valid['outcome'],'PASS');self.assertEqual(valid['faults'],[])
                invalid=L.persistence(Port(dict(production_cycles=dict(outcome='PASS',manifest=manifest,cycles=cycles[:1]),prior_addition=row)),dict(rect=[0,0,112,112]))
                self.assertEqual(invalid['outcome'],'FAIL');self.assertTrue(invalid['faults'])
                missing=L.persistence(Port({}),dict(rect=[0,0,112,112]));self.assertEqual(missing['outcome'],'UNMEASURED')
    def test_runtime_requires_raw_forty_original_worker_jobs_clocks_and_native_mean_tick_time(self):
        import loaded_payload_protocol as Q
        ids=['Human'+str(i) for i in range(40)]
        def census(tick):return dict(success=True,ticksGame=tick,truncated=0,readErrors=[],pawns=[dict(id=p,isColonist=True,isPlayer=True,spawned=True,dead=False,downed=False,inMentalState=False,job={'def':'HaulToCell' if p==ids[0] else 'Wait'}) for p in ids])
        perf=dict(success=True,meanTickTime=2.5,ticksThisFrame=1,tickRateMultiplier=1.,curTimeSpeed='Paused',paused=True)
        timing=dict(tickFrom=10,tick=40,ticksElapsed=30)
        work=dict(original_colonists=ids,before=census(10),after=census(40),perf_before=perf,perf_after=perf,native_phase_ticks=30)
        self.assertEqual(Q.busy_work_faults(work,timing),[])
        for fault in ('clock','identity','idle','dead','truncated','mean','phase','speed'):
            w=copy.deepcopy(work)
            if fault=='clock':w['before']['ticksGame']=9
            elif fault=='identity':w['after']['pawns'][0]['id']='replacement'
            elif fault=='idle':
                for c in ('before','after'):
                    for r in w[c]['pawns']:r['job']={'def':'Wait'}
            elif fault=='dead':w['after']['pawns'][1]['dead']=True
            elif fault=='truncated':w['before']['truncated']=1
            elif fault=='mean':w['perf_after']['meanTickTime']=float('nan')
            elif fault=='phase':w['native_phase_ticks']=6000
            else:w['perf_before'].pop('curTimeSpeed')
            self.assertTrue(Q.busy_work_faults(w,timing),fault)
    def test_prior_reload_releases_old_hand_and_arms_loaded_original_before_reads(self):
        import prior_save_acquisition as A
        class Session:
            id='prior.reload.protocol';contract={'actual':'contract'};_insession=True
            def __init__(self):self.map=4;self.held=4;self.calls=[]
            def _receipt(self,label):self.calls.append(('receipt',label));return label
            def _end_hand(self,action,who):self.calls.append(('end',action,who));self.held=None
            def _load(self,state,name,receipt):
                self.assertion=(self.held is None and self._insession is False)
                if not self.assertion:raise AssertionError('old scene hand still armed while loading')
                self.calls.append(('load',name));self.map=7
            def _settle(self,state,name):self.calls.append(('settle',name))
            def _arm(self,state,contract,receipt):
                if contract is not self.contract:raise AssertionError('guessed contract')
                self.calls.append(('arm',self.map));self.held=self.map;self._insession=True
            def _look(self,*args,**kw):
                if self.held!=self.map:raise AssertionError('query afterload used stale oldmap hand')
                return {'success':True,'mapId':self.map}
        session=Session();A.reload_source(session,'original_base')
        self.assertEqual(A._call(session,'jawa/map_info')['mapId'],7)
        self.assertEqual([r[0] for r in session.calls if r[0]!='receipt'],['end','load','settle','arm'])
        with self.assertRaises(ValueError):A.reload_source(object(),'original_base')
    def test_closed_gate_refuses_before_prior_save_bridge_or_mutation(self):
        import prior_save_acquisition as A
        from unittest.mock import patch
        class Forbidden:
            def _look(self,*a,**kw):raise AssertionError('no native access before gate')
        with patch.object(A,'_gate',side_effect=ValueError('live gate closed')):
            with self.assertRaises(ValueError):A.prepare(Forbidden(),'new_source','unused.json')
            with self.assertRaises(ValueError):A.add_to_loaded_small(Forbidden(),{},'unused.json')
            with self.assertRaises(ValueError):A.install_source(Forbidden(),{},'new_source')


def t_native_thirty_production_cycles():
    t=Persistence();t.test_native_cycle_requires_actual_original_harvest_craft_claim_and_mature()
    t.test_thirty_original_cycles_no_replay_or_partial_window()
    t.test_actual_cycle_transport_orders_native_jobs_and_collects_real_channels()


def t_genuine_prior_source():
    t=Persistence();t.test_actual_source_save_metadata_and_bytes_are_not_forged()
    t.test_historical_base_original_id_comparison_refuses_substitutions()
    t.test_load_wipe_excuses_only_filth_under_a_non_standable_thing()
    t.test_protected_base_save_yields_only_an_unchanged_disposable_copy()
    t.test_actual_host_install_checks_original_hash_before_any_load_or_save()
    t.test_closed_gate_refuses_before_prior_save_bridge_or_mutation()
    t.test_prior_reload_releases_old_hand_and_arms_loaded_original_before_reads()


def t_exact_cleanup():
    t=Persistence();t.test_native_double_scale_readback_and_cancellation_restore()
    t.test_only_actual_waiting_originals_are_released_no_false_noop_refusal()
    t.test_cycle_cancel_stops_both_taps_restores_clock_and_never_hides_failed_cleanup()


def t_independent_payload_runtime():
    t=Persistence();t.test_prior_addition_raw_packets_rechecked_and_missing_packets_never_pass()
    t.test_runtime_requires_raw_forty_original_worker_jobs_clocks_and_native_mean_tick_time()


def main():
    try:
        for test in (t_native_thirty_production_cycles,t_genuine_prior_source,t_exact_cleanup,t_independent_payload_runtime):test()
    except BaseException:
        import traceback;traceback.print_exc();print('persistence instruments worst=1 false accepts/refusals limit=0 cases=15');return 1
    print('persistence instruments worst=0 false accepts/refusals limit=0 cases=15');return 0

if __name__=='__main__':raise SystemExit(main())
