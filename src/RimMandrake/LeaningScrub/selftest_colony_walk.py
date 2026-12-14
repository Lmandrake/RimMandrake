"""Offline adversarial protocol checks for the actual joined driver."""
import copy
from contextlib import nullcontext
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
import xml.etree.ElementTree as ET
import colony_walk as W
import colony_walk_range as R


class Readings(unittest.TestCase):
    def good(self):
        ids=['colonist'+str(i) for i in range(40)]
        return dict(order='A',before=ids,after=ids,hurt=[],trip=dict(out=True,back=True,delivered=2),
                    ordinary_haul=80,premium_burned=0.1,fuel_burned=0.1,rub=1,felt_harvested=20,blankets=2,claims=2,bank_saved=1,
                    repeat_trip=dict(out=True,back=True,delivered=4),bank_paid_after_reload=True,reload=True,reload_identity=True,claim_clock=True,mixed_fuel=True,cooldown=True,
                    pose_kept=True,wind_work=True,baseline_restored=True,phases=[dict(name=name,state='PASS',ticks=6000,limit=6000) for name in W.FIXED_PHASES+(W.BULK_PHASE,)])

    def test_clean_and_closed_limit(self):
        self.assertEqual([],W.offences(self.good()))

    def test_each_missing_phase_and_old_challenges_refuse(self):
        mutations={'stranded expedition':('trip',dict(out=True,back=False,delivered=2)),
                   'nothing burned':('fuel_burned',0),'restaged actors':('after',['replacement']),
                   'downed colonist':('hurt',['colonist2']), 'missing rub':('rub',0),
                   'missing felt':('felt_harvested',0),'missing craft':('blankets',0),
                   'missing claim':('claims',0),'missing bank':('bank_saved',0),
                   'missing reload':('reload',False),'changed timers':('claim_clock',False),
                   'lost mixed credit':('mixed_fuel',False),'reset cooldown':('cooldown',False),
                   'unpowered work':('wind_work',False),'wrong baseline':('baseline_restored',False),
                   'overrun':('phases',[dict(ticks=6001,limit=6000)])}
        for label,(key,value) in mutations.items():
            with self.subTest(label=label):
                reading=self.good();reading[key]=value
                self.assertTrue(W.offences(reading))

    def test_missing_fields_refuse(self):
        for key in self.good():
            if key=='order':continue
            reading=self.good();del reading[key]
            with self.subTest(key=key):self.assertTrue(W.offences(reading))

    def test_missing_each_production_phase_refuses(self):
        for name in W.FIXED_PHASES+(W.BULK_PHASE,):
            reading=self.good();reading['phases']=[p for p in reading['phases'] if p['name']!=name]
            with self.subTest(phase=name):self.assertTrue(W.offences(reading))

    def test_native_bill_wiring(self):
        calls=[]
        class Port:
            def call(self,tool,**args):
                calls.append((tool,args));return dict(success=True)
        W.start_bill(Port(),'pawn','bench',W.BLANKET_RECIPE)
        self.assertEqual(['jawa/bill_add','jawa/do_bill_now'],[c[0] for c in calls])
        self.assertEqual('DoBillsWorktable',calls[1][1]['workGiverDef'])
        self.assertEqual(0,calls[1][1]['waitTicks'])

    def test_no_goto_is_accepted_as_useful_haul(self):
        row=self.good();row['trip']['delivered']=0
        self.assertTrue(W.offences(row))

    def test_read_never_stages(self):
        class Session:
            def stage(self,**args):raise AssertionError('reader tried staging')
            def _look(self,tool,**args):
                self.assert_read_tool=tool
                if tool!='jawa/stop_job':raise AssertionError('unexpected setup call '+tool)
                return dict(success=True)
        old=R.W.run
        seen=[]
        try:
            R.W.run=lambda port,manifest:seen.append(manifest) or dict(outcome='PASS',cases=1,worst=0,limit=0)
            manifest=dict(colonists=['original'])
            self.assertEqual('PASS',R.read(Session(),dict(manifest=manifest))['colony_walk']['value'])
            self.assertEqual([manifest],seen)
        finally:R.W.run=old

    def test_original_reader_uses_supplied_native_port_without_replacing_cast(self):
        from unittest.mock import patch
        calls=[]
        class Session:
            def stage(self,**args):raise AssertionError('read staged replacement actors')
        class Port:
            def call(self,tool,**args):calls.append((tool,args));return dict(success=True)
        port=Port();manifest=dict(colonists=['original40'])
        with patch.object(R.W,'run',return_value=dict(outcome='PASS',worst=0,limit=0,cases=1)) as native:
            R.read(Session(),dict(manifest=manifest),port=port)
            native.assert_called_once_with(port,manifest)
        self.assertEqual([('jawa/stop_job',dict(pawnId='original40',mode='stopall'))],calls)

    def test_native_branch_save_preserves_actual_typed_stage_metadata(self):
        import scene_stations as S
        stage=S.Stage('actual_range','settlement',(250,250),[dict(name='original_station',rect=[10,10,20,20])])
        class World:
            def __init__(self):self.made={}
            def stage_state(self,key):return stage.to_json()
            def stage_made(self,name,text):self.made[name]=text
        class Session:
            key='b'
            def __init__(self):self.W=World();self.calls=[]
            def _look(self,tool,**args):
                self.calls.append((tool,args))
                if tool=='jawa/map_info':return dict(success=True,mapId=7,sizeX=250,sizeZ=250)
                if tool=='rimworld/save_game':return dict(success=True)
                raise AssertionError(tool)
            def _fixture_sha(self,name):return ('actual_saved_digest',None)
        session=Session();self.assertEqual(R.Port(session).save('original_branch'),'actual_saved_digest')
        self.assertIn('original_branch',session.W.made)
        copied=S.Stage.from_json(session.W.made['original_branch'])
        self.assertEqual((copied.name,copied.kind,copied.size,copied.stations),('original_branch',stage.kind,stage.size,stage.stations))
        self.assertEqual(stage.name,'actual_range')

    def test_adopting_original_sealed_branch_needs_same_map_sha_and_known_stage(self):
        import scene_stations as S
        class World:
            def __init__(self,known=True):self.known=known;self.made=[]
            def stage_state(self,key):return S.Stage('actual_range','settlement',(250,250)).to_json() if self.known else None
            def stage_made(self,name,text):self.made.append((name,text))
        class Session:
            key='b'
            def __init__(self,known=True):self.W=World(known);self.digest='actual_sha';self.map_id=7
            def _look(self,tool,**a):
                self.assert_read=tool
                if tool!='jawa/map_info':raise AssertionError('metadata adoption changed game '+tool)
                return dict(success=True,mapId=self.map_id,sizeX=250,sizeZ=250)
            def _fixture_sha(self,name):return (self.digest,None)
        session=Session();port=R.Port(session)
        self.assertTrue(port.mark_saved_branch('sealed_hunter','actual_sha',map_id=7));self.assertEqual(len(session.W.made),1)
        for field,value in [('digest','different'),('map_id',8)]:
            bad=Session();setattr(bad,field,value)
            with self.assertRaises(W.Unmeasured):R.Port(bad).mark_saved_branch('sealed_hunter','actual_sha',map_id=7)
            self.assertEqual(bad.W.made,[])
        absent=Session(False);self.assertFalse(R.Port(absent).mark_saved_branch('source_with_no_stage','actual_sha',map_id=7));self.assertEqual(absent.W.made,[])

    def test_bridge_string_settings_are_read_as_the_real_api_returns_them(self):
        self.assertTrue(W.setting_true('True'));self.assertFalse(W.setting_true('False'))
        self.assertTrue(W.same_setting('0.000833333333333333',.1/120))
        self.assertFalse(W.same_setting('1',.1/120))

    def test_healing_is_not_reported_as_new_damage(self):
        row=dict(partLabel='left leg',lastInjury=None,severity=2.,**{'def':'Cut'})
        self.assertFalse(W.health_increased(dict(hediffs=[row]),dict(hediffs=[dict(row,severity=1.)])))
        self.assertTrue(W.health_increased(dict(hediffs=[]),dict(hediffs=[row])))


class ScriptedPhasePort:
    """Canned native frames, not a model of any RimWorld gameplay decision."""
    def __init__(self,frames):self.frames=frames;self.index=0;self.tick=0;self.calls=[]
    @property
    def frame(self):return self.frames[min(self.index,len(self.frames)-1)]
    def call(self,tool,**args):self.calls.append((tool,args));return dict(success=True)
    def advance(self,ticks):self.tick+=ticks;self.index+=1


class NativeCommands(unittest.TestCase):
    def walk(self,frames):
        p=ScriptedPhasePort(frames);w=object.__new__(W.Walk)
        w.p=p;w.m=dict(worker='Human1',coat_a='Muffalo2',craft_tree='Tree3',hand_bench='Bench4',electric_bench='Bench5',claim_a='Vine6',stove='Stove7',wood='Wood8')
        w.record=[]
        w.snapshot=lambda:dict(tick=p.tick,pawns=[dict(id='Human1',job={'def':'DoBill'})],health={'Human1':dict(hediffs=[])})
        w.resource=lambda key,family:copy.deepcopy(p.frame.get(family,{}))
        w.count=lambda definition:p.frame.get(definition,0)
        w.items=lambda definition=None:copy.deepcopy(p.frame.get('items',[]))
        return w,p

    def test_real_rub_job_requires_observed_bank_increase(self):
        w,p=self.walk([dict(bank=dict(fraction=0)),dict(bank=dict(fraction=2))])
        self.assertEqual(2,w.rub('coat_a','craft_tree'))
        self.assertEqual(('jawa/ordered_job',dict(pawnId='Muffalo2',jobDef='RM_ScratchOnSweetline',waitTicks=0,targetAId='Tree3')),p.calls[0])
        self.assertEqual(30,w.record[0]['ticks'])

    def test_rub_without_actual_bank_movement_times_out(self):
        w,p=self.walk([dict(bank=dict(fraction=0))])
        with self.assertRaises(W.Unmeasured):w.rub('coat_a','craft_tree')
        self.assertEqual(6000,p.tick)

    def test_harvest_requires_both_payout_and_bank_debit(self):
        w,p=self.walk([dict(bank=dict(fraction=2),RM_SweetlineWool=0),dict(bank=dict(fraction=0),RM_SweetlineWool=22)])
        self.assertEqual(22,w.harvest('craft_tree'))
        self.assertEqual('Harvest',p.calls[0][1]['jobDef'])
        w,p=self.walk([dict(bank=dict(fraction=2),RM_SweetlineWool=0),dict(bank=dict(fraction=2),RM_SweetlineWool=22)])
        with self.assertRaises(W.Unmeasured):w.harvest('craft_tree')

    def test_craft_uses_real_bill_and_demands_labor(self):
        w,p=self.walk([dict(RM_SmotherBlanket=0),dict(RM_SmotherBlanket=1)])
        self.assertEqual(1,w.craft('hand_bench'))
        self.assertEqual(['jawa/bill_add','jawa/do_bill_now'],[x[0] for x in p.calls])
        self.assertEqual('RM_Make_SmotherBlanket',p.calls[0][1]['recipe'])
        w,p=self.walk([dict(RM_SmotherBlanket=0),dict(RM_SmotherBlanket=1)])
        w.snapshot=lambda:dict(tick=p.tick,pawns=[dict(id='Human1',job={'def':'Wait'})],health={'Human1':dict(hediffs=[])})
        with self.assertRaises(W.Unmeasured):w.craft('hand_bench')

    def test_refuel_requires_native_fuel_gain(self):
        w,p=self.walk([dict(fuel=dict(fraction=0)),dict(fuel=dict(fraction=1))])
        w.fuel('wood')
        self.assertEqual(dict(pawnId='Human1',jobDef='Refuel',waitTicks=0,targetAId='Stove7',targetBId='Wood8',count=1),p.calls[0][1])

    def test_clock_closed_boundary_and_overrun(self):
        w,p=self.walk([{}]);w.phase('boundary',lambda:p.tick==6000)
        self.assertEqual(6000,w.record[0]['ticks'])
        self.assertEqual(6030,w.record[0]['labor_ticks']+30)
        w,p=self.walk([{}])
        with self.assertRaises(W.Unmeasured):w.phase('missing',lambda:False)
        self.assertEqual(6000,p.tick)


class FixtureSession:
    def __init__(self):self.id='scene_fixture';self.calls=[];self.things=[];self.serial=0;self.colonists=[];self.pawns=[]
    def make(self,kind,at,pawn=False):
        self.serial+=1;identity=kind+str(self.serial)
        row=dict(id=identity,defName=kind,**{'def':kind},x=at[0],z=at[1],stackCount=1)
        (self.pawns if pawn else self.things).append(row)
        return SimpleNamespace(id=identity,state='ok')
    def stage(self,cast,things,terrain):
        self.stage_spec=dict(cast=cast,things=things,terrain=terrain)
        out={}
        for groups,pawn in ((cast,True),(things,False)):
            for key,spec in groups.items():
                kind=spec.get('kind',spec.get('thing'));positions=spec['at']
                many=isinstance(positions,list);positions=positions if many else [positions]
                rows=[self.make(kind,at,pawn) for at in positions]
                out[key]=rows if many else rows[0]
        self.colonists=[p['id'] for p in self.pawns if p['def']=='Colonist']
        return out
    def _look(self,tool,**args):
        self.calls.append((tool,args))
        if tool=='jawa/map_info':return dict(success=True,sizeX=250,sizeZ=250)
        if tool=='jawa/get_defs':return dict(success=True,defs=[dict(defName=x.split('/')[1],found=True,fields=dict(saveCompressible=False)) for x in args['defs'].split(';')])
        if tool=='jawa/get_pawns_batch':return dict(success=True,rows=[dict(ok=True,pawn=dict(thingId=pid,skills=[dict(skill=k,disabled=False) for k in ('Plants','Crafting','Cooking')])) for pid in self.colonists])
        if tool=='jawa/set_plants':
            
            for operation in args['ops'].split(';'):
                kind,cell=operation.split(':');x,z,*_=map(int,cell.split(','));self.make(kind,(x,z))
        if tool=='jawa/spawn_batch':
            for operation in args['ops'].split(';'):
                kind,cell=operation.split(':');x,z,count=map(int,cell.split(','));made=self.make(kind,(x,z));self.things[-1]['stackCount']=count
        if tool=='jawa/list_things':
            x,z,w,h=map(int,args['rect'].split(','));rows=[p for p in self.things if p['def']==args['defName'] and x<=p['x']<x+w and z<=p['z']<z+h]
            return dict(success=True,things=rows,isCompleteList=True)
        if tool=='jawa/pen_pin':return dict(success=True,pawns=[dict(pawn=pid,job='Wait') for pid in args['pawns'].split(',')])
        if tool=='jawa/map_commit':return dict(success=True,mapSize=dict(x=250,z=250))
        if tool=='jawa/mod_settings_field':return dict(success=True,value='120')
        if tool=='jawa/set_player_settings':return dict(success=True,area=args['area'])
        if tool=='jawa/set_work_priority':return dict(success=True,readBack=args['priority'])
        allowed={'jawa/set_pawn_skill','jawa/pawn_need','jawa/comp_set','jawa/new_allowed_area','jawa/paint_area','jawa/set_player_settings','jawa/set_plants','jawa/spawn_batch'}
        if tool not in allowed:raise AssertionError('unverified fixture command '+tool)
        return dict(success=True)


class FixtureProtocol(unittest.TestCase):
    def test_fixture_definitions_resolve_in_actual_authored_sources(self):
        import sys;sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"Utils"));import game_paths
        core=Path(game_paths.A_GAME_DIR)/'Data'/'Core'/'Defs'  # this machine's install (RM_STEAMAPPS), never one hard-wired path
        self.assertTrue(core.is_dir(),'actual game def source is required for the fixture manifest')
        local=Path(__file__).resolve().parent/'Defs';names=set()
        for folder in (core,local):
            for path in folder.rglob('*.xml'):
                root=ET.parse(path).getroot()
                for definition in root:
                    name=definition.findtext('defName')
                    if name:names.add(name)
        session=FixtureSession();R.stage(session,dict(name='colony',rect=[0,0,96,96]))
        selected=[]
        for group in session.stage_spec.values():
            for spec in group.values():
                selected.extend(spec[k] for k in ('kind','thing','stuff','terrain') if k in spec)
        selected+=['RawRice','MealSurvivalPack','Steel','RM_FuzzFiber',W.CANE,'RM_VisslerArm',W.BLANKET_RECIPE,'CookMealSimple','CookMealSimpleBulk']
        for name in selected:
            with self.subTest(definition=name):self.assertTrue(name in names,'fixture def missing: '+name)

    def test_no_conduit_is_staged_under_the_turbine(self):
        from selftest_home_wind_range import footprints_vanilla,conduits_under_buildings
        session=FixtureSession();R.stage(session,dict(name='colony',rect=[0,0,96,96]))
        sizes=footprints_vanilla({'WindTurbine','ElectricTailoringBench'})
        self.assertEqual([],conduits_under_buildings(session.stage_spec['things'],sizes))

    def test_reload_marks_the_quiet_range_down_until_it_is_restored(self):
        # A load drops the range pins; a renewal falling due in the load read that as 'pins expired during the scene'
        # (sweetline_economy and runway_ecology, Steve1 rehearsal 49, 2026-12-13).
        seen=[]
        class S:
            id='drv';_insession=True;range_quiet_down=None
            def _end_hand(self,*a):seen.append(('close',self.range_quiet_down))
            def _load(self,did,name,rec):seen.append(('load',self.range_quiet_down))
            def _settle(self,did,name):seen.append(('settle',self.range_quiet_down))
            def _receipt(self,name):return name
            def range_restore_scene(self):seen.append(('restore',self.range_quiet_down))
        s=S();port=R.Port(s,[0,0,10,10])
        port.call=lambda tool,**a:(seen.append((tool,s.range_quiet_down)),dict(success=True))[1]
        port.reload('ls_save')
        self.assertEqual([('jawa/calm_profile','ls_save'),('close','ls_save'),('load','ls_save'),('settle','ls_save'),('restore','ls_save')],seen)
        self.assertIsNone(s.range_quiet_down)

    def test_single_map_reload_requires_calm_control_readback(self):
        from unittest.mock import patch

        for status in ('HELD', 'COULD NOT ARM'):
            with self.subTest(status=status):
                session=SimpleNamespace(id='drv', _insession=False, contract=None,
                    _load=lambda *a:None, _settle=lambda *a:None,
                    _arm=lambda *a:None, _receipt=lambda name:name)
                port=R.Port(session,[0,0,10,10])
                def call(tool,**args):
                    if tool=='jawa/range_environment':
                        return dict(success=True,timePinned=True,temperaturePinned=True)
                    if tool=='jawa/list_pawns':
                        return dict(success=True,pawns=[dict(id='held',x=0,z=1)])
                    self.assertEqual(tool,'jawa/calm_profile')
                    self.assertEqual(session.range_quiet_down,'branch')
                    return dict(success=True,armed=True,controls=[
                        dict(name='weather',status='HELD'),dict(name='needs_hold',status=status)])
                with patch.object(port,'call',side_effect=call):
                    if status=='HELD':
                        port.reload('branch')
                        self.assertIsNone(session.range_quiet_down)
                    else:
                        with self.assertRaisesRegex(W.Unmeasured,'needs_hold'):
                            port.reload('branch')
                        self.assertEqual(session.range_quiet_down,'branch')

    def test_fixture_has_original_ids_and_two_distinct_real_trees(self):
        session=FixtureSession();staged=R.stage(session,dict(name='colony',rect=[10,10,96,96]));m=staged['manifest']
        self.assertEqual(40,len(m['colonists']));self.assertNotEqual(m['craft_tree'],m['bank_tree'])
        self.assertEqual(3,len(set(m['expeditions'])))
        self.assertTrue(all(x['growth']==1 and x['clearFirst'] is False for t,x in session.calls if t=='jawa/set_plants'))
        self.assertFalse(any(t in ('jawa/safe_advance','jawa/ordered_job','jawa/do_bill_now') for t,x in session.calls))
        self.assertEqual(2,len([1 for t,x in session.calls if t=='jawa/comp_set' and x['comp']=='CompShearable']))
        self.assertEqual(1,len([1 for t,x in session.calls if t=='jawa/comp_set' and x['member']=='allowAutoRefuel' and x['value']=='false']))

    def test_small_map_is_explicitly_unmeasured(self):
        session=FixtureSession();old=session._look
        session._look=lambda tool,**args:dict(success=True,mapSize=dict(x=200,z=200)) if tool=='jawa/map_commit' else old(tool,**args)
        with self.assertRaises(W.Unmeasured):R.stage(session,dict(name='colony',rect=[0,0,96,96]))

    def test_missing_manifest_is_not_synthesized(self):
        class NoCalls:
            def call(self,*args,**kwargs):raise AssertionError('missing fixture attempted gameplay')
        self.assertEqual('UNMEASURED',W.run(NoCalls(),{})['outcome'])


class LifecyclePort:
    def __init__(self):self.clock='1';self.actions=[];self.saved=None;self.world='original'
    def call(self,tool,**args):
        self.actions.append((tool,args))
        if tool=='jawa/get_defs':return dict(success=True,defs=[dict(defName=x.split('/')[1],found=True,fields=dict(saveCompressible=False)) for x in args['defs'].split(';')])
        if tool!='jawa/mod_settings_field':raise AssertionError('unexpected lifecycle tool '+tool)
        if args['action']=='set':self.clock=args['value']
        value=self.clock if args['field']=='ProofClockScale' else '120' if args['field']=='smotherDays' else 'True'
        return dict(success=True,value=value)
    def save(self,name):self.actions.append(('save',name));self.saved=self.world
    def reload(self,name):self.actions.append(('reload',name));self.world=self.saved


class LifecycleContracts(unittest.TestCase):
    def setup_walk(self):
        w=object.__new__(W.Walk);w.p=LifecyclePort();w.m={};w.active=None;w.record=[]
        w.power=lambda:[]
        w.trees=lambda:[dict(values=dict(Growth='1'))]
        w.snapshot_without_capture=lambda:dict(original_identity=w.p.world)
        return w

    def test_second_order_reloads_identical_baseline_first(self):
        w=self.setup_walk();seen=[]
        def arm(order,restored):
            seen.append((order,w.p.world,restored))
            w.p.world='changed by '+order
            return dict(phases=[dict(ticks=30)])
        w.run_arm=arm
        result=w.run()
        self.assertEqual('PASS',result['outcome'])
        self.assertEqual([('A','original',True),('B','original',True)],seen)
        self.assertEqual(1,len([a for a in w.p.actions if a[0]=='reload']))
        self.assertEqual('1',w.p.clock)

    def test_changed_baseline_refuses_reordered_arm(self):
        w=self.setup_walk();w.p.reload=lambda name:None
        def arm(order,restored):w.p.world='wrong';return dict(phases=[])
        w.run_arm=arm
        self.assertEqual('UNMEASURED',w.run()['outcome']);self.assertEqual('1',w.p.clock)

    def test_clock_restored_when_capture_stop_itself_raises(self):
        w=self.setup_walk()
        def arm(order,restored):w.active='still-open';raise W.Unmeasured('missing observation')
        w.run_arm=arm;old=W.E.collect
        try:
            W.E.collect=lambda *args:(_ for _ in ()).throw(ValueError('bridge stop lost'))
            with self.assertRaises(ValueError):w.run()
            self.assertEqual('1',w.p.clock)
        finally:W.E.collect=old

    def test_missing_shipped_setting_never_resets_to_defaults(self):
        w=self.setup_walk();original=w.p.call
        w.p.call=lambda tool,**args:dict(success=True,value='False') if args.get('field')=='sweetlineScratchingEnabled' else original(tool,**args)
        self.assertEqual('UNMEASURED',w.run()['outcome'])
        self.assertFalse(any(a[0]=='save' for a in w.p.actions))


class NativeReplay:
    """Offline bridge protocol oracle, never used by a live entry.

The frames declare native job outcomes and durations. They do not implement
the mod's placement, routing, eligibility, crafting or resource decisions.
Those shipped C# decisions have their own linked-core/offline checks. This
oracle tests that Walk actually asks every production command and reads its
independent native frames, including the real economy packet checker.
"""
    def __init__(self,fault=None):
        self.fault=fault;self.tick=0;self.clock='1';self.calls=[];self.saves={};self.serial=300
        self.active=False;self.capture=None;self.events=[];self.before=None;self.reloads=0;self.pending=None;self.cooldown=-1
        self.cols=['Human'+str(i) for i in range(1,41)];self.positions={p:(12,24) for p in self.cols};self.jobs={}
        self.m=dict(colonists=self.cols,worker='Human1',hauler='Human2',craft_tree='Tree100',bank_tree='Tree101',coat_a='Muffalo102',coat_b='Muffalo103',claim_a='Vine104',claim_b='Vine105',twitcher='Twitcher106',stove='Stove107',hand_bench='Bench108',electric_bench='Bench109',turbine='Wind110',wood='Wood200',cane='Cane201',rice='Rice202',fiber='Fiber203',arm_item='Arm204',expeditions=['Steel205','Steel206','Steel207'],home=[12,24],ingredient_cell=[18,26],rect=[0,0,96,96],capture_events=100000,capture_objects=100000)
        self.things={};self.growth={self.m['craft_tree']:1.,self.m['bank_tree']:1.}
        for key in ('craft_tree','bank_tree','claim_a','claim_b','twitcher','stove','hand_bench','electric_bench','turbine'):
            self.add(self.m[key],key,20,25,1,item=False)
        for key,definition,count,at in [('fiber','RM_FuzzFiber',80,(8,30)),('wood','WoodLog',1,(18,32)),('cane',W.CANE,1,(17,32)),('rice','RawRice',150,(22,32)),('arm_item','RM_VisslerArm',1,(8,33))]:self.add(self.m[key],definition,*at,count)
        for identity,count,at in zip(self.m['expeditions'],(2,3,4),((57,16),(60,16),(62,16))):self.add(identity,'Steel',*at,count)
        self.positions.update(Muffalo102=(10,38),Muffalo103=(16,38))
        self.resources={}
        for key in ('craft_tree','bank_tree'):self.res(key,'bank',0,['rmSweetlineFeltStore'])
        for key in ('coat_a','coat_b'):self.res(key,'coat',1,['woolGrowth'])
        self.res('stove','fuel',0,['fuel','rmMaterialFuelCredits','rmFuelBurnedSinceHeat','rmPremiumBurnedSinceHeat','rmFuelClippedCredit'],dict(valid=True,segments=[]))
        self.recipes={}

    def add(self,identity,definition,x,z,count,item=True):self.things[identity]=dict(id=identity,**{'def':definition},x=x,z=z,stackCount=count,_item=item)
    def new(self,definition,count):
        self.serial+=1;identity=definition+str(self.serial);self.add(identity,definition,18,26,count);return identity
    def res(self,key,family,fraction,fields,meta=None):
        identity=self.m[key]+':'+family
        self.resources[identity]=dict(id=identity,**{'def':key},count=1,owner='player',due=None,fraction=fraction,fields=fields,family=family,meta=meta or {})
    def snapshot(self):
        rows=[dict(id=t['id'],**{'def':t['def']},count=t['stackCount'],owner='player',due=None,fraction=None,fields=['stackCount'],family='arms' if t['def']=='RM_VisslerArm' else 'items',meta={}) for t in self.things.values() if t['_item']]
        return dict(tick=self.tick,map=1,objects=copy.deepcopy(rows+list(self.resources.values())))
    def event_diff(self,before):
        if not self.active:return
        b={r['id']:r for r in before['objects']};a={r['id']:r for r in self.snapshot()['objects']}
        for identity in sorted(set(a)|set(b)):
            old,new=b.get(identity),a.get(identity)
            if old is None:kind='produce';amount=new['count']
            elif new is None:kind='consume';amount=old['count']
            elif old['fraction'] is not None:kind='accrue';amount=new['fraction']-old['fraction']
            else:
                delta=new['count']-old['count'];kind='produce' if delta>0 else 'consume';amount=abs(delta)
            if amount:self.events.append(dict(sequence=len(self.events)+1,tick=self.tick,kind=kind,id=identity,amount=amount,owner='player',reason='independent scripted native frame'))
    def packet(self):return dict(schema=1,source='production',capture=self.capture,active=self.active,complete=True,failure=None,reloads=self.reloads,scope=dict(items='all_noncompressible_map_and_held_items',excluded_compressible_defs=[]),required=self.required,before=self.before,after=self.snapshot(),events=copy.deepcopy(self.events))
    def decrease(self,definition,count):
        for identity,row in list(self.things.items()):
            if row['def']!=definition:continue
            used=min(count,row['stackCount']);row['stackCount']-=used;count-=used
            if row['stackCount']==0:del self.things[identity]
            if count==0:return
        raise AssertionError('native oracle lacks ingredient '+definition)
    def finish_job(self,task):
        job,args=task['job'],task['args'];pid=args['pawnId']
        if job=='HaulToCell':
            row=self.things[args['targetAId']];row['x'],row['z']=args['targetBX'],args['targetBZ']
        elif job=='RM_ExpeditionHaul':
            if self.fault=='trip_never_returns':return False
            self.positions[pid]=task['origin'];row=self.things[args['targetAId']];row['x'],row['z']=task['origin']
        elif job=='RM_ScratchOnSweetline':
            if self.fault=='missing_rub':return False
            self.resources[pid+':coat']['fraction']=0;self.resources[args['targetAId']+':bank']['fraction']=25
        elif job=='Harvest':
            tree=args['targetAId'];self.growth[tree]=.05
            if self.fault!='duplicate_bank':self.resources[tree+':bank']['fraction']=0
            self.new(W.FELT,45)
        elif job=='Refuel':
            row=self.things[args['targetBId']];material=row['def']
            if self.fault=='fuel_unpatched' and material==W.CANE:return False
            units=1 if material=='WoodLog' else 2
            self.decrease(material,1);fuel=self.resources[self.m['stove']+':fuel'];fuel['fraction']+=units
            fuel['meta']['segments'].append(dict(material=material,remaining=units,units=units,premium=material==W.CANE))
        elif job=='RM_SmotherVenomvine':
            self.decrease('RM_SmotherBlanket',1);plant=args['targetAId'];identity=plant+':claim'
            start=self.tick-1 if self.fault!='bad_start' else 0
            meta=dict(start=start,duration=7200000 if self.fault!='bad_duration' else 72000,scheduled_duration=6000,proof_clock_scale=float(self.clock),valid=True)
            self.resources[identity]=dict(id=identity,**{'def':'vine'},count=1,owner='player',due=start+6000,fraction=None,fields=['rmSmotherStartTick','rmSmotherDurationTicks','rmSmotherScheduledTicks','rmSmotherDueTick'],family='claims',meta=meta)
        elif job=='DoBill':
            if task['recipe']==W.BLANKET_RECIPE:
                if self.fault=='missing_craft':return False
                self.decrease('RM_FuzzFiber',40);self.decrease(W.FELT,15);self.new('RM_SmotherBlanket',1)
            else:
                bulk=task['recipe']=='CookMealSimpleBulk';self.decrease('RawRice',40 if bulk else 10);self.new('MealSimple',4 if bulk else 1)
                fuel=self.resources[self.m['stove']+':fuel'];used=1.6 if bulk else .4
                if self.fault=='nothing_burned':used=0
                fuel['fraction']-=used
                for segment in list(fuel['meta']['segments']):
                    take=min(segment['remaining'],used);segment['remaining']-=take;used-=take
                    if segment['remaining']==0:fuel['meta']['segments'].remove(segment)
        else:raise AssertionError('unverified native job '+job)
        self.jobs[pid]=None;self.pending=None;return True

    def advance(self,ticks):
        before=self.snapshot();self.tick+=ticks
        if self.pending:
            task=self.pending;task['elapsed']+=ticks
            if task['job']=='RM_ExpeditionHaul':
                row=self.things[task['args']['targetAId']];self.positions[task['args']['pawnId']]=(row['x'],row['z'])
                self.cooldown=self.tick+2500
            if task['elapsed']>=task['duration']:self.finish_job(task)
        for identity,row in list(self.resources.items()):
            if row['family']=='claims' and self.tick>=row['due'] and self.tick%2500==0:
                del self.resources[identity];del self.things[identity[:-6]];self.new(W.CANE,40)
        self.event_diff(before)

    def call(self,tool,**args):
        self.calls.append((tool,copy.deepcopy(args)))
        if tool=='jawa/stop_job':self.jobs[args['pawnId']]=None;return dict(success=True)
        if tool=='jawa/get_defs':return dict(success=True,defs=[dict(defName=x.split('/')[1],found=True,fields=dict(saveCompressible=False)) for x in args['defs'].split(';')])
        if tool=='jawa/mod_settings_field':
            if args['action']=='set':self.clock=args['value']
            return dict(success=True,value=self.clock if args['field']=='ProofClockScale' else '120' if args['field']=='smotherDays' else 'True')
        if tool=='jawa/static_call':
            method=args['method']
            if args['type']==W.E.EXPORT:
                if method=='Begin':
                    head,actors,required=args['args'].split(';');self.capture=head.split(',')[0];self.required=required.split(',');self.active=True;self.events=[];self.reloads=0;self.before=self.snapshot()
                if method=='Stop':self.active=False
                return dict(success=True,result=json.dumps(self.packet()))
            token=None
            if self.pending and self.pending['job']=='RM_ExpeditionHaul':token=dict(pawn='2',map='1',job='99',phase=0,active=self.fault!='expired_token')
            return dict(success=True,result=json.dumps(dict(pawn='2',map='1',job='99',token=token)))
        if tool=='jawa/pawn_census':
            rows=[dict(id=pid,isColonist=True,isPlayer=True,spawned=True,dead=False,downed=self.fault=='colonist_downed' and pid=='Human3',inMentalState=False,x=self.positions[pid][0],z=self.positions[pid][1],job=copy.deepcopy(self.jobs.get(pid)),needs=dict(food=1,rest=1,mood=1,joy=1)) for pid in self.cols]
            return dict(success=True,pawns=rows,readErrors=[],truncated=0,ticksGame=self.tick)
        if tool=='jawa/list_pawns':return dict(success=True,pawns=[dict(id=pid,health=dict(hediffs=[],capacities={},painTotal=0,bleedRate=0)) for pid in self.cols])
        if tool=='jawa/list_things':return dict(success=True,things=[copy.deepcopy(row) for row in self.things.values() if not args.get('defName') or row['def']==args['defName']],isCompleteList=True)
        if tool=='jawa/comp_read':return dict(success=True,missing=[],values=dict(readyTick=str(self.cooldown)))
        if tool=='jawa/thing_read':
            rows=[]
            for identity in args['thingIds'].split(','):
                values=dict(Growth=str(self.growth[identity]),HarvestableNow='True' if self.growth[identity]==1 else 'False') if identity in self.growth else dict(ActiveState='False' if self.cooldown>self.tick else 'True',Rotation='North')
                rows.append(dict(id=identity,values=values,missing=[]))
            return dict(success=True,rows=rows,truncated=False)
        if tool=='jawa/get_power_nets_batch':return dict(success=True,rows=[dict(ok=True,connected=True,netIndex=0,powerOn=True,energyOutputPerTick=(0 if self.fault=='no_wind' else .1) if i==0 else -.01,net=dict(powerCompsCount=2,batteryCompsCount=0)) for i in range(2)])
        if tool=='jawa/bill_add':self.recipes[args['giverId']]=args['recipe'];return dict(success=True)
        if tool in ('jawa/ordered_job','jawa/do_bill_now'):
            native=dict(args);job=args.get('jobDef','DoBill');recipe=self.recipes.get(args.get('billGiverId'))
            duration=600 if job in ('RM_ExpeditionHaul','RM_ScratchOnSweetline') else 4200 if job=='Harvest' else 2400 if recipe==W.BLANKET_RECIPE else 1200 if recipe=='CookMealSimpleBulk' else 300
            self.pending=dict(job=job,args=native,recipe=recipe,duration=duration,elapsed=0,origin=self.positions[args['pawnId']]);self.jobs[args['pawnId']]={'def':job}
            return dict(success=True)
        raise AssertionError('unverified live command '+tool)

    def save(self,name):
        self.calls.append(('save',name))
        keys=('tick','positions','jobs','things','growth','resources','cooldown','pending','active','capture','events','before','reloads','serial')
        self.saves[name]={key:copy.deepcopy(getattr(self,key)) for key in keys}
    def reload(self,name):
        self.calls.append(('reload',name))
        if self.fault=='omitted_reload':return
        for key,value in self.saves[name].items():setattr(self,key,copy.deepcopy(value))
        if self.active:self.reloads+=1
        if self.fault=='reload_loses_pawn':self.cols=self.cols[:-1]
        if self.fault=='lost_mixed_credit':self.resources[self.m['stove']+':fuel']['meta']['segments']=[]
        if self.fault=='lost_cooldown':self.cooldown=-1


class FullNativeProtocol(unittest.TestCase):
    def test_both_orders_execute_actual_driver_and_all_production_commands(self):
        port=NativeReplay();result=W.run(port,port.m)
        self.assertEqual('PASS',result['outcome'],result.get('why'))
        self.assertEqual(['A','B'],[x['order'] for x in result['arms']])
        jobs={args.get('jobDef') for tool,args in port.calls if tool=='jawa/ordered_job'}
        self.assertEqual({'HaulToCell','RM_ExpeditionHaul','RM_ScratchOnSweetline','Harvest','Refuel','RM_SmotherVenomvine'},jobs)
        self.assertEqual(2,len([1 for tool,args in port.calls if tool=='reload' and args.endswith('_mid')]))
        self.assertEqual(1,len([1 for tool,args in port.calls if tool=='reload' and args.endswith('_baseline')]))

    def test_original_and_new_adversarial_worlds_are_refused(self):
        for fault in ('trip_never_returns','fuel_unpatched','reload_loses_pawn','colonist_downed','missing_rub','duplicate_bank','missing_craft','nothing_burned','expired_token','bad_start','bad_duration','no_wind','omitted_reload','lost_mixed_credit','lost_cooldown'):
            with self.subTest(fault=fault):
                port=NativeReplay(fault);result=W.run(port,port.m)
                self.assertNotEqual('PASS',result['outcome'],fault)


class LockedEntry(unittest.TestCase):
    def execute(self,fault=None):
        import validation as V
        names=('_prep','_scene','_stable','_comp','_live','_note','_fail','_unmeasured')
        old={name:getattr(V,name) for name in names};port=NativeReplay(fault)
        def refuse(*args):raise RuntimeError('row refused: '+str(args[-1]))
        try:
            V._prep=lambda *args:(_ for _ in ()).throw(AssertionError('acceptance entry used old pad staging'))
            V._scene=lambda *args,**kwargs:nullcontext()
            V._stable=lambda context,body:body()
            V._comp=lambda *args,**kwargs:nullcontext()
            V._live=lambda context:True
            V._note=lambda *args,**kwargs:None
            V._fail=V._unmeasured=refuse
            V.scene_colony_walk(SimpleNamespace(session=None,colony_walk_staged=dict(manifest=port.m),colony_walk_port=port))
            return port
        finally:
            for name,value in old.items():setattr(V,name,value)

    def test_locked_entry_uses_actual_joined_driver_without_restaging(self):
        port=self.execute()
        self.assertTrue(any(tool=='jawa/do_bill_now' for tool,args in port.calls))

    def test_locked_entry_refuses_real_protocol_fault(self):
        with self.assertRaises(RuntimeError):self.execute('omitted_reload')


class CastCapability(unittest.TestCase):
    """A random cast colonist's backstory can disable a skill or work type that a scene needs (Steve1, 2026-12-13:
    ChildStar74 disabled Hauling; another cast pawn had Plants disabled). The port must give that pawn two vanilla
    backstories that disable no work, retry once, and keep the swap as evidence; an unrelated refusal stays a refusal."""
    def session(self,disabled):
        calls=[]
        disabled_by_pawn={'p1':set(disabled)}
        class S:
            id='cap.protocol'
            def _look(self,tool,**kw):
                calls.append((tool,kw))
                if tool=='jawa/set_pawn_backstory':
                    disabled_by_pawn.pop(kw['pawn'],None)
                    return dict(success=True,childhood=kw['childhood'],adulthood=kw['adulthood'])
                if tool=='jawa/set_pawn_skill':
                    if kw['skill'] in disabled_by_pawn.get(kw['pawn'],()):return dict(success=False,message="Skill '%s' is TOTALLY DISABLED on this pawn by backstory, trait or gene."%kw['skill'])
                    return dict(success=True,level=kw['level'])
                if tool=='jawa/set_work_priority':
                    if kw['workType'] in disabled_by_pawn.get(kw['pawnId'],()):return dict(success=False,details=dict(disabledWorkTypes=[kw['workType']]))
                    return dict(success=True,readBack=kw['priority'])
                return dict(success=False,message='unknown')
        return S(),calls
    def test_disabled_skill_and_work_are_repaired_once_with_evidence(self):
        for tool,args,word in (('jawa/set_pawn_skill',dict(pawn='p1',skill='Plants',level=20),'Plants'),
                               ('jawa/set_work_priority',dict(pawnId='p1',workType='Hauling',priority=1),'Hauling')):
            with self.subTest(tool=tool):
                session,calls=self.session({word})
                port=R.Port(session)
                reply=port.call(tool,**args)
                self.assertIs(reply.get('success'),True)
                self.assertEqual([c[0] for c in calls],[tool,'jawa/set_pawn_backstory',tool])
                self.assertEqual(calls[1][1]['pawn'],'p1')
                self.assertEqual(len(port.capability_fixes),1)
                self.assertEqual(port.capability_fixes[0]['pawn'],'p1')
    def test_every_base_port_repairs_a_disabled_work_type(self):
        """Steve1, 2026-12-13: the ripple observer's backstory disabled Hunting, and ripple's Port (via loaded_payload_range
        and fire_accountability_range) lacked the swap, so the range stopped UNRUN. Every base scene Port repairs it."""
        import importlib
        for name in ('fire_accountability_range','weather_plain_range','loaded_payload_range','ripple_range'):
            with self.subTest(port=name):
                module=importlib.import_module(name);session,calls=self.session({'Hunting'})
                port=module.Port(session,dict(rect=[0,0,1,1])) if name=='ripple_range' else module.Port(session,[0,0,1,1]) if name=='loaded_payload_range' else module.Port(session)
                reply=port.call('jawa/set_work_priority',pawnId='p1',workType='Hunting',priority=1)
                self.assertEqual(reply.get('readBack'),1)
                self.assertEqual([c[0] for c in calls],['jawa/set_work_priority','jawa/set_pawn_backstory','jawa/set_work_priority'])
                self.assertEqual(calls[1][1]['pawn'],'p1')
                self.assertEqual(len(port.capability_fixes),1)
    def test_stall_forms_worker_census_follows_the_repairing_skill_writes(self):
        """Steve1, 2026-12-13: stall_forms_range read the worker's skills, found Plants or Crafting disabled and stopped
        UNRUN before its set_pawn_skill writes (which repair the backstory through the Port) could run."""
        import os
        text=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'stall_forms_range.py')).read()
        write=text.index("P.checked(port,'jawa/set_pawn_skill',pawn=m['worker']");census=text.index("'generated worker cannot perform real harvesting/tailoring'")
        self.assertLess(write,census)
    def test_other_refusals_and_trait_locks_are_not_hidden(self):
        session,calls=self.session(set())
        port=R.Port(session)
        self.assertIs(port.call('jawa/set_pawn_skill',pawn='p1',skill='Plants',level=99).get('success'),True)
        for tool,args,reply in (
            ('jawa/set_pawn_skill',dict(pawn='p1',skill='Plants',level=20),dict(success=False,message='Pawn not found')),
            ('jawa/set_work_priority',dict(pawnId='p1',workType='Hauling',priority=1),dict(success=False,message='Invalid priority',details=dict(disabledWorkTypes=['Cooking']))),
        ):
            with self.subTest(unrelated=tool):
                seen=[]
                class Unrelated:
                    id='cap.unrelated'
                    def _look(self,t,**kw):seen.append(t);return reply
                port=R.Port(Unrelated())
                self.assertEqual(port.call(tool,**args),reply)
                self.assertEqual(seen,[tool])
                self.assertEqual(getattr(port,'capability_fixes',[]),[])
        class Locked:
            id='cap.locked'
            def _look(self,tool,**kw):
                calls.append(tool)
                if tool=='jawa/set_pawn_backstory':return dict(success=True)
                return dict(success=False,message="Skill 'Plants' is TOTALLY DISABLED on this pawn by backstory, trait or gene.")
        port=R.Port(Locked());calls.clear()
        self.assertIs(port.call('jawa/set_pawn_skill',pawn='p2',skill='Plants',level=20).get('success'),False)
        self.assertEqual(calls,['jawa/set_pawn_skill','jawa/set_pawn_backstory','jawa/set_pawn_skill'])


def main():
    class Result(unittest.TextTestResult):
        def __init__(self,*args,**kwargs):super().__init__(*args,**kwargs);self.subcases=0
        def addSubTest(self,test,subtest,outcome):self.subcases+=1;super().addSubTest(test,subtest,outcome)
    result=unittest.TextTestRunner(resultclass=Result).run(unittest.defaultTestLoader.loadTestsFromModule(__import__(__name__)))
    print('joined colony protocol worst=%d limit=0 cases=%d'%(len(result.errors)+len(result.failures),result.testsRun+result.subcases))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':raise SystemExit(main())
