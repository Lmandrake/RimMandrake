"""Native-record instrument challenges; these fixtures are never live evidence."""
import copy
import json
import tempfile
import contextlib
import math
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import vine_rooms_range as V


def record():
    return dict(form='RM_VenomvineThicket',plant='plant',pawn='pawn',body=1.,growth=1.,
        properties=dict(free=.8,block=1.5,min_growth=.5,damage=3.,path='shared'),
        settings=dict(contact=True,passability=True,multiplier=1.,lethal=True),
        before=dict(id='pawn',grounded=True,immune=False,injury=0.,venom=0.,dead=False),
        after=dict(id='pawn',grounded=True,immune=False,injury=3.,venom=.1,dead=False),
        tick_from=100,tick_to=130,opportunities=2,
        hits=[dict(tick=115,source='plant',target='pawn',amount=3.,requested=3.,damage_def='RM_VenomvineScratch')])


def lure_record():
    def frame(tick,nearby,food=.18,at=(32,46)):
        return dict(map=1,tick=tick,plants=[dict(id='plot',fruit_nearby=nearby,fruit_nutrition=.05,fruit_preferability='RawTasty',state={'lure':dict(cap=3,fruit='RM_LureFruit')},lure_animals=[dict(id='animal',can_eat=True,fruit_reach=[dict(id='fruit',reachable=True)])])],things=[dict(id='animal',present=True,dead=False,downed=False,grounded=True,animal=True,predator=False,eats_meat=False,food=food,food_eat_threshold=.3,at=list(at)),dict(id='berry',**{'def':'RawBerries'},nutrition=.05,preferability='RawTasty')])
    def item(identity,count,kind='RM_LureFruit'):return dict(id=identity,**{'def':kind},family='items',count=count,owner=None,fields=['stackCount'],meta={})
    flows=[dict(sequence=i+1,tick=t,kind=k,id=identity,amount=n,owner=None,reason=why) for i,(t,k,identity,n,why) in enumerate([(2100,'produce','fruit',1,'native spawn'),(4100,'produce','fruit',1,'native absorb from transient1'),(6100,'produce','fruit',1,'native absorb from transient2'),(8200,'consume','fruit',1,'native split'),(8200,'produce','carried',1,'native split from fruit'),(8400,'consume','carried',1,'native destroy')])]
    production=dict(schema=1,source='production',capture='lure-test',active=False,complete=True,failure=None,reloads=0,scope=dict(items='all_noncompressible_map_and_held_items',excluded_compressible_defs=[]),required=['items'],before=dict(map=1,tick=100,objects=[item('berry',1,'RawBerries')]),after=dict(map=1,tick=8500,objects=[item('berry',1,'RawBerries'),item('fruit',2)]),events=flows)
    decisions=[dict(kind='native_lure_decision',plant='plot',natural=True,tick=2100+i*2000,nearby=i,cap=3,result=i<3) for i in range(4)]
    row=dict(plant='plot',actor='animal',berry='berry',fruit_def='RM_LureFruit',mode='active',before=frame(100,0),steps=[frame(2100+i*2000,min(i+1,3)) for i in range(4)],released=frame(8100,3),after=frame(8500,2,.22,(33,46)),production=production,packet=dict(complete=True,events=decisions+[dict(kind='native_lure_fruit',plant='plot',natural=True,thing=dict(id='fruit',count=1,**{'def':'RM_LureFruit'})),dict(kind='job_start',actor='animal',job='Ingest',job_id='42',target='fruit',forced=False,source='JobGiver_GetFood',tick=8200),dict(kind='native_ingested',actor='animal',item='carried',natural=True,nutrition=.05,job='Ingest',job_id='42',forced=False,before={'def':'RM_LureFruit'},tick=8400),dict(kind='job_end',actor='animal',job='Ingest',job_id='42',condition='Succeeded',tick=8400)]))
    return row


def weeper_record():
    cells=[[10+dx,10+dz] for dx in range(-2,3) for dz in range(-2,3) if dx*dx+dz*dz<=4]
    def grid(count):return [dict(at=cell,polluted=i<count) for i,cell in enumerate(cells)]
    def state(n):return dict(polluted=n,cap=12,radius=2,pool_def='RM_VenomPool')
    def frame(tick,n):return dict(map=1,tick=tick,biotech=True,plants=[dict(id='plot',state={'weeper':state(n)},pollution=grid(n),pollution_expected=13)],things=[])
    events=[]
    for tick,before,after in ((2100,0,1),(4100,1,1),(6100,1,1),(8100,1,2)):
        success=after>before;events.append(dict(sequence=len(events)+1,kind='native_weeper_decision',plant='plot',tick=tick,natural=True,on=True,result=success,roll=.01 if success else .9,chance=.1))
        if success:events.append(dict(sequence=len(events)+1,kind='native_weeper_pool_attempt',plant='plot',tick=tick,natural=True,accepted=True,**{'def':'RM_VenomPool'},at=cells[after-1]))
        seq=len(events)+1;events.append(dict(sequence=seq,kind='native_weeper_long',plant='plot',tick=tick,natural=True,before={'weeper':state(before)},after={'weeper':state(after)}))
        events.append(dict(sequence=len(events)+1,kind='native_weeper_effect',plant='plot',tick=tick,natural=True,long_sequence=seq,pools_before=[dict(id='pool'+str(i+1),at=cells[i]) for i in range(before)],pools=[dict(id='pool'+str(after),**{'def':'RM_VenomPool'},present=True,spawned=True,at=cells[after-1])] if success else [],pollution_before=grid(before),pollution_after=grid(after)))
    row=dict(plants=['plot'],mode='active',before=frame(100,0),seen=frame(6100,1),saved=frame(6100,1),loaded=frame(6100,1),after=frame(8100,2),packet=dict(complete=True,events=events))
    return row


class StageProtocol:
    """Native-format transport replies; gameplay is never simulated here."""
    id='vine_protocol'
    def __init__(self):self._aliases={};self.plants={};self.pawns={};self.calls=[];self.serial=0
    def stage(self,cast=None,things=None,terrain=None):
        import scene_names
        # Read the actual scene library's grammar. Def availability is the
        # separate loaded native census; do not ask any game in this test.
        with patch.object(scene_names,'_refuse_cut'):
            plan=scene_names._plan_stage(self,cast,things,terrain,None)
        made={}
        for what,alias,many,cells,spec in plan:
            if what=='terrain':continue
            rows=[]
            for cell in cells:
                self.serial+=1;identity='native'+str(self.serial);rows.append(SimpleNamespace(id=identity,state='ok'))
                if what=='pawn':
                    kind=spec['kind'];self.pawns[identity]=dict(id=identity,at=list(cell),kind=kind,body={'Hare':.2,'Colonist':1.,'Muffalo':2.4,'RM_Thornhold':1.2,'Elephant':4.}[kind],immune=kind=='RM_Thornhold',grounded=True,dead=False,downed=False,injury=0.,venom=0.)
            self._aliases[alias]=[r.id for r in rows] if many else rows[0].id;made[alias]=rows if many else rows[0]
        return made
    def _look(self,tool,**args):
        self.calls.append((tool,args))
        if tool=='jawa/pen_pin' and not 1<=args['ticks']<=600000:return dict(success=False,error='actual PenPin API accepts1..600000')
        if tool=='jawa/set_work_priority':return dict(success=True,readBack=args['priority'])
        if tool=='jawa/static_call':return dict(success=True,result=json.dumps(dict(schema=1,source='native_vine_rooms',size=[250,250],map=1,tick=0,errors=[],plants=list(self.plants.values()),pawns=list(self.pawns.values()))))
        if tool=='jawa/set_plants':
            kind,rect=args['ops'].split(':');x,z,_,_=map(int,rect.split(','));at=[x,z]
            old=next((r for r in self.plants.values() if r['at']==at),None)
            # Live set_plants refuses an occupied cell unless clearFirst (Steve1, 2026-12-13: 'blocked by venomvine thicket').
            if old and not args.get('clearFirst'):return dict(success=False,planted=0,rejected=1,message='blocked by '+old['def_'])
            if old:del self.plants[old['id']]
            if True:
                self.serial+=1;identity='plant'+str(self.serial);path='none' if kind in ('RM_HollowVenomvine','RM_SleeperVenomvine') else 'marked' if kind in ('RM_WalkingVenomvine','RM_SwornVenomvine') else 'shared'
                self.plants[identity]=dict(id=identity,at=at,growth=args['growth'],def_=kind,properties=dict(free=1.2 if kind=='RM_HollowVenomvine' else None if kind=='RM_SleeperVenomvine' else .8,block=None if kind=='RM_SleeperVenomvine' else 1.5,min_growth=None if path=='none' else .2 if kind=='RM_SwornVenomvine' else .5,damage=None if path=='none' else 3.,path=path))
        if tool=='jawa/list_things':
            x,z,_,_=map(int,args['rect'].split(','));return dict(success=True,things=[r for r in self.plants.values() if r['at']==[x,z] and r['def_']==args['defName']])
        return dict(success=True)


class NativeContact(unittest.TestCase):
    def test_actual_settings_are_restored_when_first_dripping_ui_operation_throws(self):
        import loaded_payload_range as L
        class Cancel(RuntimeError):pass
        class Port:
            rect=[0,0,52,52];session=SimpleNamespace()
            settings=V.BasePort.settings
            def __init__(self):self.values=dict(modEnabled=False,drippingRegrowEnabled=False)
            def get(self,field):return self.values[field]
            def call(self,tool,**args):
                self_outer.assertEqual(tool,'jawa/mod_settings_field')
                self.values[args['field']]=str(args['value']).lower()=='true'
                return dict(success=True)
        self_outer=self;p=Port();original=dict(p.values)
        def ui(port,fields):
            self.assertEqual(p.values,dict(modEnabled=True,drippingRegrowEnabled=True))
            raise Cancel('actual UI failed before producing any profile')
        lp=SimpleNamespace(get=lambda type_,field:p.values[field])
        with patch.object(L,'Port',return_value=lp),patch.object(L,'validation',return_value=SimpleNamespace(_cs_settings=lambda:(dict(p.values),None))),patch.object(L,'settings_file_roundtrip',side_effect=ui):
            with self.assertRaises(Cancel):V._dripping_run(p,dict(dripping_inputs=dict(plants=['original'],worker='worker',destination=[20,20])),0,True)
        self.assertEqual(p.values,original)
        print('native settings cancellation worst=0 leaked original values; limit=0; cases=2')

    def test_native_proof_settings_have_no_unguarded_raw_write_paths(self):
        import proof_restore_check as P
        hits=P.check_py('src/RimMandrake/LeaningScrub/vine_rooms_range.py',Path(V.__file__).read_text(),True,True)
        self.assertEqual(hits,[])
        print('native settings structural guard worst='+str(len(hits))+' unrestored writes; limit=0; cases=1')

    def test_dripping_family_reads_actual_scene_assembly_identity_before_startup_harvest(self):
        import scene
        import loaded_payload_range as L
        import prior_save_acquisition as A
        import vine_startup as S
        import xml.etree.ElementTree as ET
        assembly=ET.parse(V.HERE/'Source/RM_LeaningScrub.csproj').findtext('.//AssemblyName')
        self.assertEqual(assembly,'RimMandrake.LeaningScrub')
        for fault in (None,'missing','short_name','wrong','empty','short_name_fallback'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as tmp:
                tmp=Path(tmp);original=b'original settings';target=tmp/'settings.xml';target.write_bytes(original);backup=tmp/'original';backup.write_bytes(original);save=tmp/'same-original.rws';save.write_bytes(b'same original world')
                name='LeaningScrub' if fault=='short_name' else assembly
                entries=[] if fault=='missing' else [dict(name=name,mvid='wrong-mvid' if fault in ('wrong','short_name_fallback') else '' if fault=='empty' else 'published-mvid',fileSha256='native-sha',fileHoldsLoadedCode=True)]
                if fault=='short_name_fallback':entries.append(dict(name='LeaningScrub',mvid='published-mvid',fileSha256='native-sha',fileHoldsLoadedCode=True))
                raw=dict(success=True,packageIds=['rimmandrake.leaningscrub'],loaded=dict(gameKey='archmagi.b',pid=44,listFingerprint='native-list',gameVersion='1.7.5028',mods=[dict(assemblies=entries)],companion=dict(srcHash='companion-source',mvid='bridge-mvid',version='bridge-version')))
                # Run Scene's actual producer, rather than copying its dlls
                # comprehension into the protocol fixture.
                session=SimpleNamespace(key='archmagi.b',game='ArchSmall',letter='b',W=SimpleNamespace(connect=lambda letter:None,companion_hash=lambda:'companion-source'),_require_game_health=lambda:[],_catalog=lambda:[{'name':'jawa/running_mods'}],_look=lambda *a,**k:raw,_get_state=lambda:dict(stamps=[],session=None))
                scene.Session._identify(session,{'did':[]},[],None,SimpleNamespace(could_not_look=[]))
                calls=[];values=dict(modEnabled=True,drippingRegrowEnabled=True);mode=[True]
                class Port:
                    rect=[0,0,52,52]
                    def __init__(self):self.session=session
                    settings=V.BasePort.settings
                    def get(self,field):return values[field]
                    def reload(self,name):calls.append(('reload',name))
                    def call(self,tool,**a):
                        if tool=='jawa/mod_settings_field':values[a['field']]=str(a['value']).lower()=='true';return dict(success=True)
                        self_outer.assertEqual(tool,'jawa/static_call')
                        return dict(success=True,result=json.dumps(dict(schema=1,source='native_dripping_startup',complete=True,failure=None,current_writes=0,startup=dict(process=session.pid,engine_startup=True,writes_before=0,master=True,regrow=mode[0],assembly_mvid='published-mvid',defs=[dict(id='RM_DrippingVenomvine',after=.3 if mode[0] else 0,requested=.3)]))))
                self_outer=self;p=Port()
                def profile(enabled):
                    mode[0]=enabled;written=tmp/('actual-ui-'+str(enabled));written.write_bytes(b'native UI true' if enabled else b'native UI false')
                    return dict(faults=[],written_bytes_path=str(written),written_sha256=S.digest(written),backup=dict(local_path=str(target),original_exists=True,original_bytes_path=str(backup),sha256=S.digest(backup)))
                def leaf(port,room,index,enabled,apply_ui=True):
                    calls.append(('harvest',index,enabled,apply_ui));return dict(ui=profile(enabled)),[]
                def restart(s,*a):s.pid+=1;return dict(fresh_process=s.pid)
                lp=SimpleNamespace(get=lambda type_,field:values[field])
                with patch.object(L,'Port',return_value=lp),patch.object(L,'validation',return_value=SimpleNamespace(_cs_settings=lambda:(dict(values),None))),patch.object(L,'settings_file_roundtrip',return_value=dict(faults=[])),patch.object(V,'write_dripping',side_effect=lambda port,enabled:profile(enabled)),patch.object(V,'_dripping_run',side_effect=leaf),patch.object(A,'_native_file',return_value=('native-save',save)),patch.object(A,'_host'),patch.object(S,'restart',side_effect=restart):
                    if fault:
                        with self.assertRaises(V.Unmeasured):V._dripping_family(p,{},'baseline')
                        self.assertFalse(any(c[0]=='harvest' and c[-1] is False for c in calls))
                    else:
                        rows,bad,missing=V._dripping_family(p,{},'baseline');self.assertFalse(bad);self.assertFalse(missing)
                        self.assertEqual([(r['arm'],r.get('startup',{}).get('startup',{}).get('regrow')) for r in rows[-2:]],[('startup',False),('startup',True)])
                        self.assertEqual([c[2] for c in calls if c[0]=='harvest' and c[-1] is False],[False,True])
                self.assertEqual(target.read_bytes(),original)
        result=self._outcome.result;worst=len(result.failures)+len(result.errors)
        print('native Dripping Scene identity worst='+str(worst)+' false startup identities; limit=0; cases=6')
    def test_decay_rate_reserves_a_complete_actual_cell_scan(self):
        for age in (0,1,2500):
            for lifetime in (180000,300000):
                for scan in (1,1645,5999):
                    factor=V.decay_factor(age,lifetime,scan)
                    crossing=math.floor((lifetime-age)/factor)+1
                    self.assertLessEqual(crossing+scan,6000)
        for scan in (0,6000,6001):
            with self.assertRaises(V.Unmeasured):V.decay_factor(0,180000,scan)
        print('native filth scheduling worst=0 missed final scans; limit=0; cases=21')
    def test_crown_stage_seals_actual_ids_then_removes_only_owned_flyers_without_tick(self):
        import loaded_map_flights as F
        with tempfile.TemporaryDirectory() as tmp:
            class Session(StageProtocol):
                game='ArchSmall';run_dir=tmp
                def stage(self,cast=None,things=None,terrain=None):
                    import scene_names
                    with patch.object(scene_names,'_refuse_cut'):plan=scene_names._plan_stage(self,cast,things,terrain,None)
                    made={}
                    for what,alias,many,cells,spec in plan:
                        rows=[]
                        for cell in cells:
                            self.serial+=1;identity='flyer'+str(self.serial);rows.append(SimpleNamespace(id=identity,state='ok'));self.pawns[identity]=dict(id=identity,at=list(cell))
                        self._aliases[alias]=[r.id for r in rows] if many else rows[0].id;made[alias]=rows if many else rows[0]
                    return made
                def run(self,**kw):raise AssertionError('never advance a flyer while staging')
            session=Session();calls=[];forced=set();pinned=set()
            class Port:
                def call(self,tool,**a):
                    calls.append((tool,a))
                    if tool=='jawa/pawn_force_incapacitate':session.pawns.pop(a['pawn'])
                    if tool=='jawa/pen_pin':pinned.update(a['pawns'].split(','))
                    if tool=='jawa/ordered_job':
                        # Vanilla TryTakeOrderedJob answers true and keeps a pinned Wait that JobIsSameAs the ordered Wait
                        # (Steve1, 2026-12-13): only an unpinned mobber takes the forced Wait.
                        if a['pawnId'] not in pinned:forced.add(a['pawnId'])
                        return dict(success=True,accepted=True)
                    if tool=='jawa/static_call' and a['type']==F.EDGE:
                        return dict(success=True,result=json.dumps(dict(schema=1,source='native_loaded_map_flights',complete=True,tick=0,current_map=1,maps=[dict(mapId=1,pawns=[dict(id=identity,flying=False,flight_capable=True) for identity in session.pawns])])))
                    return dict(success=True)
                def save(self,name):calls.append(('save',name));return 'actual.sha'
            def frame(p):return dict(map=1,tick=0,plants=[dict(id='stand',crown=dict(cap=3,settle_radius=3.,mobber_def='RM_Dustflutter',members=[dict(id=identity,member=True,idle=identity not in forced,resident=sum((a-b)**2 for a,b in zip(pawn['at'],[30,46]))<=16,heading=False,grounded=True) for identity,pawn in session.pawns.items()]))])
            with patch.object(V,'forms',side_effect=frame),patch.object(V,'capture',return_value=contextlib.nullcontext()),patch.object(V,'_plant_at',return_value='stand'):
                seal=V._stage_crown_variant(session,Port(),dict(rect=[0,0,52,52]),'actual')
            self.assertTrue(seal['removed_from_main']);self.assertFalse(session.pawns);self.assertFalse(session._aliases)
            self.assertEqual(len(seal['residents']),1);self.assertEqual(len(seal['idle']),4);self.assertEqual(len(seal['stage_flight_cast']['maps'][0]['pawns']),6)
            self.assertEqual(json.loads(Path(seal['manifest_path']).read_text())['sha'],'actual.sha')
            self.assertEqual([a['pawn'] for t,a in calls if t=='jawa/pawn_force_incapacitate'],sorted(seal['residents']+seal['idle']+[seal['busy']]))
            self.assertFalse(any(t=='jawa/static_call' and a['method'] in ('TryLaunch','StartFlying') for t,a in calls if isinstance(a,dict)))

    def test_sworn_stage_uses_real_capabilities_negative_research_and_native_scene_grammar(self):
        session=StageProtocol();calls=[]
        class Port:
            def call(self,tool,**a):
                calls.append((tool,a))
                if tool=='jawa/get_pawns_batch':return dict(success=True,rows=[dict(ok=True,pawn=dict(thingId='worker',skills=[dict(skill=k,disabled=False) for k in ('Plants','Crafting','Intellectual')]))])
                return dict(success=True,readBack=1)
        with patch.object(V,'forms',return_value=dict(research=dict(id='RM_SwornHedgecraft',progress=50))),patch.object(V,'_plant_at',return_value='ordinary'):
            fixture=V._stage_sworn(session,Port(),dict(rect=[0,0,52,52],lanes=[dict(actors={'thread':'worker'})]),'sworn')
        self.assertEqual(len(fixture['venom']),4);self.assertEqual(fixture['worker'],'worker');self.assertIn(fixture['foreign'],session.pawns)
        self.assertTrue(any(t=='jawa/research_progress' and a['action']=='add' and a['amount']==-50 for t,a in calls))
        self.assertFalse(any(t in ('jawa/research_finish_project','jawa/pawn_health') for t,a in calls))
    def test_crown_saved_original_reader_never_ticks_and_restores_main_on_refusal(self):
        import loaded_map_flights as F
        for missing in (False,True):
            calls=[];members=[dict(id='r',member=True,idle=True,resident=True,heading=False,grounded=True),dict(id='i',member=True,idle=True,resident=False,heading=False,grounded=True),dict(id='b',member=True,idle=False,resident=False,heading=False,grounded=True)]
            frame=dict(map=1,tick=100,plants=[] if missing else [dict(id='stand',crown=dict(cap=3,members=members))])
            variant=dict(plant='stand',residents=['r'],idle=['i'],busy='b',save='sealed',sha='actualsha',map=1,tick=100,capture_stopped=True,removed_from_main=True)
            class Session:
                id='actual';_insession=True;contract=None
                def run(self,**k):raise AssertionError('no native flyer clock may advance')
                def _end_hand(self,*a):calls.append('close')
                def _load(self,p,name,r):calls.append(('load',name))
                def _settle(self,*a):calls.append('settle')
                def _arm(self,*a):calls.append('arm')
                def _receipt(self,*a):return None
            class Port:
                session=Session()
                def mark_saved_branch(self,*a):calls.append(('verify',a));return True
                def call(self,*a,**k):calls.append(('call',a,k))
                def reload(self,name):calls.append(('restore',name))
            p=Port()
            with patch.object(V,'capture',return_value=contextlib.nullcontext()),patch.object(V,'forms',return_value=frame),patch.object(V,'observation',return_value=dict(complete=True,events=[])),patch.object(F,'require_clear',return_value=dict(clear=True)),patch.object(V,'crown_owner_manifest',return_value=dict(owner_command='exact owner command')):
                if missing:
                    with self.assertRaises(V.Unmeasured):V._crown_ground_run(p,dict(crown_variant=variant),'main')
                else:self.assertEqual(V._crown_ground_run(p,dict(crown_variant=variant),'main')[1],[])
            self.assertEqual(calls[-1],('restore','main'));self.assertNotIn('stage',calls)
    def test_crown_grounded_record_never_promotes_snapshot_to_flight_acceptance(self):
        members=[dict(id='r'+str(i),member=True,idle=True,resident=True,heading=False,grounded=True) for i in range(3)]+[dict(id='idle',member=True,idle=True,resident=False,heading=False,grounded=True),dict(id='busy',member=True,idle=False,resident=False,heading=False,grounded=True)]
        row=dict(plant='stand',residents=['r0','r1','r2'],idle=['idle'],busy='busy',frame=dict(map=1,tick=100,plants=[dict(id='stand',crown=dict(cap=5,members=members))]))
        self.assertEqual(V.crown_ground_faults(row),[])
        for change in (lambda r:r['frame']['plants'][0]['crown']['members'][-1].update(idle=True),lambda r:r['frame']['plants'][0]['crown']['members'][0].update(grounded=False),lambda r:r['frame']['plants'][0]['crown']['members'][0].update(id='replacement'),lambda r:r['frame']['plants'][0]['crown']['members'][0].update(resident=False)):
            broken=copy.deepcopy(row);change(broken)
            try:self.assertTrue(V.crown_ground_faults(broken))
            except V.Unmeasured:pass
        print('native Crown ground-only instrument worst=0 false safe/cap inputs; limit=0; cases=5')
    def test_shedding_requires_native_onset_new_downwind_litter_contact_and_decay(self):
        source=dict(id='original',at=[10,10],growth=1.,shedding=dict(min_growth=.75,litter_def='RM_ThornLitter'))
        litter=dict(id='litter',**{'def':'RM_ThornLitter'},at=[12,10],age=0,lifetime=180000)
        row=dict(mode='active',actor='walker',before=dict(map=1,tick=100,forms_was_gale=False),deposited=dict(map=1,tick=350,things=[litter]),saved=dict(map=1,tick=350,things=[litter]),loaded=dict(map=1,tick=350,things=[litter]),after=dict(map=1,tick=7000,things=[]),litter=['litter'],hits=[dict(kind='damage',source='litter',target='walker',amount=1.)],packet=dict(complete=True,events=[dict(kind='native_shedding',natural=True,weather='RM_Gale',input=dict(direction=[1.,0.],sources=[source]),before=[],after=[litter]),dict(kind='native_progress_age',id='litter',original=100,scaled=180001,full=180000)]))
        row['controls']=[]
        for mode in ('contact_off','zero','immune'):
            pawn=dict(id='walker',immune=mode=='immune',injury=0.,venom=0.,dead=False)
            before=dict(marked_passes=1,pawns=[copy.deepcopy(pawn)]);after=dict(marked_passes=2,pawns=[copy.deepcopy(pawn)],settings=dict(contact=mode!='contact_off',multiplier=0. if mode=='zero' else 1.))
            row['controls'].append(dict(mode=mode,actor='walker',before=before,after=after,hits=[]))
        row['packet']['events'][1:1]=[dict(kind='native_shed_cells',plant='original',natural=True,cells=[[12,10]]),dict(kind='native_shed_attempt',plant='original',natural=True,accepted=True,at=[12,10],**{'def':'RM_ThornLitter'})]
        self.assertEqual(V.shedding_faults(row),[])
        changes=[lambda r:r['packet']['events'][0].update(natural=False),lambda r:r['packet']['events'][0].update(before=[litter]),lambda r:r['packet']['events'][0]['after'][0].update(at=[8,10]),lambda r:r.update(hits=[]),lambda r:r['loaded']['things'][0].update(id='replacement'),lambda r:r['after'].update(things=[litter]),lambda r:r['packet']['events'].pop(),lambda r:r['before'].update(forms_was_gale=True)]
        for change in changes:
            broken=copy.deepcopy(row);change(broken)
            try:self.assertTrue(V.shedding_faults(broken))
            except V.Unmeasured:pass
        print('native Shedding instrument worst=0 false onset/lifecycle accepts; limit=0; cases=9')
    def test_sworn_refuses_injected_mark_omitted_recipe_cancelled_sow_and_renewed_expiry(self):
        actor='worker';mark=dict(id='mark-condition',**{'def':'RM_SwornSapMarked'},remaining=120000,full=120000,severity=1.)
        def frame(tick,health=(),finished=False,plants=()):return dict(map=1,tick=tick,research=dict(id='RM_SwornHedgecraft',progress=600 if finished else 0,cost=600,finished=finished),plants=copy.deepcopy(list(plants)),things=[dict(id=actor,health=copy.deepcopy(list(health)))])
        plant=dict(id='sown',sown=True,growth=.2)
        row=dict(actor=actor,plant='sown',item='sap',other_plant='ordinary',before=frame(100),researched=frame(200,finished=True),sown=frame(300,finished=True,plants=[plant]),used=frame(500,[mark],True,[plant]),saved=frame(500,[mark],True,[plant]),loaded=frame(500,[mark],True,[plant]),expired=frame(6500,(),True,[plant]),spared_hits=[],other_hits=[dict(source='ordinary',target=actor,amount=3.)],expired_hits=[dict(source='sown',target=actor,amount=3.)],packet=dict(complete=True,events=[dict(kind='native_research',actor=actor,project='RM_SwornHedgecraft',natural=True,before=0,after=600,finished=True),dict(kind='native_work_spawn',actor=actor,job='Sow',job_id='sow',thing=plant),dict(kind='job_end',actor=actor,job='Sow',job_id='sow',condition='Succeeded'),dict(kind='job_end',actor=actor,job='DoBill',job_id='craft',condition='Succeeded'),dict(kind='native_use_item',actor=actor,item='sap',natural=True,destroyed=True,before=dict(job='UseItem',job_id='use',health=dict(health=[])),after=dict(health=[mark])),dict(kind='job_end',actor=actor,job='UseItem',job_id='use',condition='Succeeded')]))
        row['packet']['events'].append(dict(kind='native_work_spawn',actor=actor,job='DoBill',job_id='craft',recipe='RM_Make_SwornSapMark',thing=dict(id='sap',**{'def':'RM_SwornSapMark'})))
        foreign_mark=dict(mark,id='neutral-condition');foreign_used=dict(map=1,tick=520,things=[dict(id='neutral',faction=None,health=[foreign_mark])])
        row['foreign']=dict(actor='neutral',item='sap2',before=dict(things=[dict(id='neutral',faction=None,health=[])]),used=foreign_used,spared_hits=[],other_hits=[dict(source='ordinary',target='neutral',amount=3.)],off_hits=[dict(source='sown',target='neutral',amount=3.)],expired_hits=[dict(source='sown',target='neutral',amount=3.)])
        for key in ('saved','loaded'):
            row[key]['tick']=580;row[key]['things'][0]['health'][0]['remaining']=119920
            row[key]['things'].append(dict(id='neutral',faction=None,health=[dict(foreign_mark,remaining=119940)]))
        row['expired']['things'].append(dict(id='neutral',faction=None,health=[]))
        row['packet']['events'] += [dict(kind='native_work_spawn',actor=actor,job='DoBill',job_id='craft2',recipe='RM_Make_SwornSapMark',thing=dict(id='sap2',**{'def':'RM_SwornSapMark'})),dict(kind='job_end',actor=actor,job='DoBill',job_id='craft2',condition='Succeeded'),dict(kind='native_use_item',actor='neutral',item='sap2',natural=True,destroyed=True,before=dict(job='UseItem',job_id='foreign-use')) ,dict(kind='job_end',actor='neutral',job='UseItem',job_id='foreign-use',condition='Succeeded'),dict(kind='native_progress_loss',id='mark-condition',original=1,scaled=20,full=120000),dict(kind='native_progress_loss',id='neutral-condition',original=1,scaled=20,full=120000)]
        self.assertEqual(V.sworn_faults(row),[])
        def use(r):return next(e for e in r['packet']['events'] if e['kind']=='native_use_item')
        changes=[lambda r:use(r).update(natural=False),lambda r:use(r)['before']['health'].update(health=[mark]),lambda r:r['packet']['events'].pop(3),lambda r:r['packet']['events'][2].update(condition='InterruptForced'),lambda r:r['loaded']['things'][0]['health'][0].update(remaining=120001),lambda r:r.update(expired_hits=[]),lambda r:r.update(spared_hits=[dict(amount=1.)]),lambda r:r['researched']['research'].update(finished=False)]
        for change in changes:
            broken=copy.deepcopy(row);change(broken)
            try:self.assertTrue(V.sworn_faults(broken))
            except V.Unmeasured:pass
        print('native Sworn instrument worst=0 injected/incomplete accepts; limit=0; cases=9')
    def test_dripping_driver_uses_original_harvest_ui_native_growth_scope_and_real_haul(self):
        def frame(tick,growth):return dict(schema=1,source='native_vine_forms',errors=[],map=1,tick=tick,counts={'harvest':int(tick>=200)+int(tick>=4300),'haul':int(tick>=4400)},plants=[dict(id='stand',growth=growth,harvest_after=.3,harvest_def='RM_RawVenom',harvest_min=.65,growth_per_tick=.00001)],things=[dict(id='venom',**{'def':'RM_RawVenom'},count=4,spawned=True,at=[20,20])])
        frames=[frame(t,g) for t,g in ((100,1.),(100,1.),(200,.3),(2200,.32),(2200,.32),(4200,.7),(4200,.7),(4300,.3),(4300,.3),(4400,.3))]
        events=[]
        for job,tick in (('j1',200),('j2',4300)):
            events += [dict(kind='native_harvest_collection',plant='stand',actor='worker',natural=True,tick=tick,before=dict(job_id=job,growth=1.,configured_after=.3),destroyed=False,growth_after=.3),dict(kind='job_end',actor='worker',job='Harvest',job_id=job,condition='Succeeded',tick=tick)]
        events.append(dict(kind='job_end',actor='worker',job='HaulToCell',job_id='haul',condition='Succeeded',tick=4400))
        production=dict(schema=1,source='production',capture='vine_dripping_0_items',active=False,complete=True,failure=None,reloads=1,required=['items'],scope=dict(items='all_noncompressible_map_and_held_items',excluded_compressible_defs=[]),before=dict(map=1,tick=100,objects=[]),after=dict(map=1,tick=4400,objects=[dict(id='venom',**{'def':'RM_RawVenom'},family='items',count=4,owner=None,fields=['stackCount'],meta={})]),events=[dict(sequence=1,tick=200,kind='produce',id='venom',amount=4,owner=None,reason='native spawn')])
        class Port:
            rect=[0,0,52,52];session=object()
            def __init__(self):self.calls=[];self.active=False;self.items=False;self.frames=copy.deepcopy(frames)
            @contextlib.contextmanager
            def settings(self,**v):yield
            @contextlib.contextmanager
            def hazards(self,**v):yield
            def save(self,n):self.calls.append(('save',n))
            def reload(self,n):self.calls.append(('reload',n))
            def until(self,label,c):self.calls.append(('until',label))
            def call(self,tool,**a):
                self.calls.append((tool,a))
                if tool!='jawa/static_call':return dict(success=True,accepted=True)
                if a['type']==V.FORM_EDGE:return dict(success=True,result=json.dumps(self.frames.pop(0)))
                if a['type']==V.PROGRESS_EDGE:return dict(success=True,result=json.dumps(dict(schema=1,source='native_progress_scope',active=a['method']=='Begin',complete=True)))
                if a['type']==V.EDGE:
                    if a['method']=='Begin':self.active=True
                    if a['method']=='Stop':self.active=False
                    return dict(success=True,result=json.dumps(dict(schema=1,source='native_vine_events',active=self.active,capture='vine_dripping_0',complete=True,events=events)))
                if a['method']=='Begin':self.items=True
                if a['method']=='Stop':self.items=False
                return dict(success=True,result=json.dumps(dict(production,active=self.items)))
        p=Port()
        with patch.object(V,'write_dripping',return_value={'actual_ui':True}) as ui:
            row,bad=V._dripping_run(p,dict(dripping_inputs=dict(plants=['stand'],worker='worker',destination=[20,20])),0,True)
        self.assertEqual(bad,[]);self.assertFalse(p.frames);self.assertFalse(p.active);self.assertFalse(p.items);ui.assert_called_once_with(p,True)
        orders=[a for t,a in p.calls if t=='jawa/ordered_job'];self.assertEqual([a['jobDef'] for a in orders],['Harvest','Harvest','HaulToCell'])
        self.assertEqual([a['targetAId'] for a in orders],['stand','stand','venom'])
        self.assertFalse(any(t in ('jawa/set_plants','jawa/pawn_health') for t,a in p.calls))
        self.assertTrue(any(t=='jawa/static_call' and a['type']==V.PROGRESS_EDGE and a['method']=='Stop' for t,a in p.calls if isinstance(a,dict)))
    def test_dripping_stage_retains_three_original_mature_stands_and_real_cutter(self):
        calls=[]
        class Port:
            session=StageProtocol()
            def call(self,tool,**a):calls.append((tool,a));return dict(success=True,readBack=1)
        p=Port();room=dict(rect=[10,20,52,52],lanes=[dict(name='mature',actors={'thread':'worker'})])
        def plant(p,kind,at,growth):calls.append(('plant',dict(kind=kind,at=at,growth=growth)));return 'stand'+str(len(calls))
        with patch.object(V,'_plant_at',side_effect=plant):fixture=V._stage_dripping(p.session,p,room,'tag')
        self.assertEqual(len(set(fixture['plants'])),3);self.assertEqual(fixture['worker'],'worker')
        self.assertTrue(all(a['kind']=='RM_DrippingVenomvine' and a['growth']==1. for t,a in calls if t=='plant'))
        self.assertTrue(any(t=='jawa/set_work_priority' and a['workType']=='PlantCutting' for t,a in calls))
    def test_dripping_rejects_cancelled_replacement_undelivered_and_non_native_harvest(self):
        def frame(tick,growth,exists=True):
            return dict(map=1,tick=tick,plants=[dict(id='stand',growth=growth,harvest_after=.3,harvest_def='RM_RawVenom',harvest_min=.65)] if exists else [],things=[])
        row=dict(plant='stand',actor='worker',enabled=True,before=frame(100,1.),collected=frame(200,.3),natural=frame(2200,.31),saved=frame(2200,.31),loaded=frame(2200,.31),mature=frame(4200,1.),second=frame(4300,.3),delivered=[dict(id='venom',count=2,at=[20,20])],destination=[20,20],packet=dict(complete=True,events=[]))
        for job,tick in (('j1',200),('j2',4300)):
            row['packet']['events'] += [dict(kind='native_harvest_collection',plant='stand',actor='worker',natural=True,tick=tick,before=dict(job_id=job,growth=1.,configured_after=.3),destroyed=False,growth_after=.3),dict(kind='job_end',actor='worker',job='Harvest',job_id=job,condition='Succeeded',tick=tick)]
        row['packet']['events'].append(dict(kind='job_end',actor='worker',job='HaulToCell',job_id='haul',condition='Succeeded',tick=4400))
        self.assertEqual(V.dripping_faults(row),[])
        changes=[lambda r:r['packet']['events'][1].update(condition='InterruptForced'),lambda r:r['loaded']['plants'][0].update(id='replacement'),lambda r:r.update(delivered=[]),lambda r:r['packet']['events'][0].update(natural=False),lambda r:r['natural']['plants'][0].update(growth=.3),lambda r:r['second']['plants'][0].update(growth=1.),lambda r:r['delivered'][0].update(at=[19,20]),lambda r:r['packet']['events'].pop()]
        for change in changes:
            broken=copy.deepcopy(row);change(broken)
            try:self.assertTrue(V.dripping_faults(broken))
            except V.Unmeasured:pass
        print('native Dripping instrument worst=0 false harvest accepts; limit=0; cases=9')
    def test_weeper_driver_uses_native_regions_and_frozen_reload_without_rate_writes(self):
        data=weeper_record();frames=[data[k] for k in ('before','seen','loaded','after')]
        for f in frames:f.update(schema=1,source='native_vine_forms',errors=[],counts={})
        class Port:
            def __init__(self):self.calls=[];self.active=False;self.frames=copy.deepcopy(frames)
            @contextlib.contextmanager
            def settings(self,**values):self.calls.append(('settings',values));yield
            @contextlib.contextmanager
            def hazards(self,**values):self.calls.append(('hazards',values));yield
            def call(self,tool,**args):
                self.calls.append((tool,args))
                if tool!='jawa/static_call':return dict(success=True)
                if args['type']==V.FORM_EDGE:return dict(result=json.dumps(self.frames.pop(0)))
                if args['method']=='Snapshot':return dict(result=json.dumps(dict(schema=1,source='native_vine_rooms',errors=[],size=[250,250],map=1,tick=100,plants=[],pawns=[])))
                if args['method']=='Begin':self.active=True;self.label=args['args'].split(',')[0]
                if args['method']=='Stop':self.active=False
                return dict(result=json.dumps(dict(data['packet'],schema=1,source='native_vine_events',active=self.active,capture=getattr(self,'label',None))))
            def advance(self,n):self.calls.append(('advance',n))
            def save(self,name):self.calls.append(('save',name))
            def reload(self,name):self.calls.append(('reload',name))
        p=Port();row,bad=V._weeper_run(p,dict(weeper_inputs={'plots':['plot']}),dict(bay_pawns=[]),'active')
        self.assertEqual(bad,[]);self.assertFalse(p.active);self.assertFalse(p.frames)
        self.assertEqual([v for t,v in p.calls if t=='advance'],[6000,2000])
        self.assertEqual([v for t,v in p.calls if t=='save'],[v for t,v in p.calls if t=='reload'])
        self.assertFalse(any(t in ('jawa/set_pollution','jawa/set_plants','jawa/filth') or t=='jawa/static_call' and a.get('method') in ('CompTickLong','ProofForm') for t,a in p.calls if isinstance(a,dict)))

    def test_weeper_requires_actual_pool_grid_counter_and_saved_identity(self):
        row=weeper_record()
        self.assertEqual(V.weeper_faults(row),[])
        def event(r,kind):return next(e for e in r['packet']['events'] if e['kind']==kind)
        changes=[lambda r:r['loaded']['plants'][0]['state']['weeper'].update(polluted=0),lambda r:event(r,'native_weeper_effect').update(pools=[]),lambda r:event(r,'native_weeper_effect').update(natural=False),lambda r:event(r,'native_weeper_long')['after']['weeper'].update(polluted=13),lambda r:event(r,'native_weeper_effect').update(long_sequence=999),lambda r:r['after']['plants'][0]['pollution'].pop(),lambda r:event(r,'native_weeper_decision').update(result=False),lambda r:r['after'].update(biotech=False)]
        for change in changes:
            broken=copy.deepcopy(row);change(broken)
            try:self.assertTrue(V.weeper_faults(broken))
            except V.Unmeasured:pass
        print('native Weeper instrument worst=0 false pool/pollution accepts; limit=0; cases=9')

    def test_weeper_stage_packs_disjoint_original_regions_without_writes(self):
        session=StageProtocol();calls=[]
        def made(p,form,cell,growth):calls.append((form,cell,growth));return 'plot'+str(len(calls))
        with patch.object(V,'_plant_at',side_effect=made):result=V._stage_weeper(session,object(),dict(rect=[0,0,52,52]),'tag')
        self.assertEqual(len(result['plots']),24);self.assertEqual(len(set(result['plots'])),24)
        self.assertTrue(all(f=='RM_WeeperVenomvine' and g==1. for f,c,g in calls))
        for i,(_,a,_) in enumerate(calls):
            for _,b,_ in calls[i+1:]:self.assertGreater(sum((x-y)**2 for x,y in zip(a,b)),4**2)
        self.assertEqual(sorted({c[1] for f,c,g in calls}),[4,20,36])
    def test_lure_driver_releases_original_actor_and_reuses_real_item_capture(self):
        import economy_capture as E
        data=lure_record();frames=[data['before']]+data['steps']+[data['after']]
        for i,frame in enumerate(frames):frame.update(schema=1,source='native_vine_forms',errors=[],counts=dict(lure=min(i,4),eat_complete=int(i==5)))
        class Port:
            def __init__(self):self.calls=[];self.active=False;self.items_active=False;self.frames=copy.deepcopy(frames)
            @contextlib.contextmanager
            def settings(self,**values):self.calls.append(('settings',values));yield
            @contextlib.contextmanager
            def hazards(self,**values):self.calls.append(('hazards',values));yield
            def call(self,tool,**args):
                self.calls.append((tool,args))
                if tool!='jawa/static_call':return dict(success=True,released=1)
                if args['type']==E.EXPORT:
                    if args['method']=='Begin':self.items_active=True;self.items_label=args['args'].split(',')[0]
                    if args['method']=='Stop':self.items_active=False
                    packet=copy.deepcopy(data['production']);packet.update(active=self.items_active,capture=getattr(self,'items_label','prior'))
                    return dict(success=True,result=json.dumps(packet))
                if args['type']==V.FORM_EDGE:return dict(success=True,result=json.dumps(self.frames.pop(0)))
                if args['method']=='Begin':self.active=True;self.label=args['args'].split(',')[0]
                if args['method']=='Stop':self.active=False
                return dict(success=True,result=json.dumps(dict(data['packet'],schema=1,source='native_vine_events',active=self.active,capture=getattr(self,'label',None))))
            def until(self,label,condition):self.calls.append(('native_condition',label))
            def advance(self,n):self.calls.append(('advance',n))
        p=Port();room=dict(lure_inputs=dict(plant='plot',berry='berry',actors=dict(hungry='animal',fed='fed',unreachable='caged'),opportunities=4,fruit_def='RM_LureFruit'))
        row,bad=V._lure_run(p,room,'active');self.assertEqual(bad,[]);self.assertFalse(p.active);self.assertFalse(p.items_active);self.assertFalse(p.frames)
        self.assertEqual([a['pawns'] for t,a in p.calls if t=='jawa/pen_release'],['animal'])
        self.assertTrue(any(t=='jawa/static_call' and a['type']==E.EXPORT and a['method']=='Begin' and a['args'].endswith(';animal;items') for t,a in p.calls if isinstance(a,dict)))
        self.assertFalse(any(t in ('jawa/ordered_job','jawa/spawn_batch','jawa/pawn_need') for t,a in p.calls))
        self.assertEqual(len([c for c in p.calls if c[0]=='native_condition']),5)

    def test_lure_requires_native_birth_lineage_and_completed_autonomous_eating(self):
        row=lure_record()
        self.assertEqual(V.lure_faults(row),[])
        changes=[lambda r:r['packet']['events'][-2].update(nutrition=0),lambda r:r['packet']['events'][-2].update(forced=True),lambda r:r['packet']['events'][-2].update(item='fabricated'),lambda r:r['packet']['events'][-1].update(condition='Incompletable'),lambda r:r['packet']['events'][3].update(result=True),lambda r:r['steps'][-1]['plants'][0].update(fruit_nearby=4),lambda r:r['production']['events'][4].update(reason='native unrelated source'),lambda r:r['before']['things'][1].update(nutrition=.1),lambda r:r['after']['things'][0].update(food=.1),lambda r:r['after']['things'][0].update(at=[32,46]),lambda r:r['packet']['events'][4].update(natural=False)]
        for change in changes:
            broken=copy.deepcopy(row);change(broken);self.assertTrue(V.lure_faults(broken))
        print('native Lure instrument worst=0 false attraction/lineage accepts; limit=0; cases=12')

    def test_lure_stage_has_original_enclosed_herbivores_and_equal_alternative(self):
        session=StageProtocol()
        class Port:
            def __init__(self):self.calls=[]
            def call(self,tool,**args):self.calls.append((tool,args));return dict(success=True)
        p=Port();room=dict(rect=[0,0,52,52],lanes=[])
        # Stage's shell contains44wall cells and the separate cage8; the
        # actor/food IDs are then read from those actual-format replies.
        actor_ids=['native53','native54','native55'];berry='native56'
        frame=dict(plants=[dict(id='plot',fruit_nearby=0,state={'lure':dict(cap=3,fruit='RM_LureFruit',reach=3.,min_growth=.5)})],things=[dict(id=berry,present=True,count=1,compressible=False)]+[dict(id=i,animal=True,predator=False,eats_meat=False,grounded=True,food_max=2.4,food_eat_threshold=.3,food_max_fall=.00001) for i in actor_ids])
        with patch.object(V,'_plant_at',return_value='plot'),patch.object(V,'capture',return_value=contextlib.nullcontext()),patch.object(V,'forms',return_value=frame):
            result=V._stage_lure(session,p,room,'tag')
        self.assertEqual(result['plant'],'plot');self.assertEqual(result['berry'],berry);self.assertEqual(result['opportunities'],4)
        self.assertEqual(result['actors'],dict(hungry=actor_ids[0],fed=actor_ids[1],unreachable=actor_ids[2]))
        self.assertTrue(all(k=='Muffalo' for k in (session.pawns[i]['kind'] for i in actor_ids)))
        levels={a['pawn']:a['level'] for t,a in p.calls if t=='jawa/pawn_need' and a['need']=='Food'}
        self.assertEqual(levels[actor_ids[1]],1.);self.assertLess(levels[actor_ids[0]],.3)
        self.assertFalse(any(t=='jawa/spawn_batch' and 'RM_LureFruit' in a.get('ops','') for t,a in p.calls))
    def test_lure_hunger_input_is_measured_and_cannot_starve_before_emission(self):
        for maximum,threshold,rate,opportunities in ((2.4,.3,0.,4),(2.4,.3,4.8e-6,4),(2.4,.3,.00002,4),(1.,.5,.00001,5)):
            row=dict(food_max=maximum,food_eat_threshold=threshold,food_max_fall=rate)
            value=V.hungry_level(row,opportunities);self.assertGreater(value,0);self.assertLess(value,threshold)
            margin=value-rate/maximum*(opportunities*2000+150)
            self.assertGreater(margin,0);self.assertLessEqual(abs(margin-threshold/2),2*math.ulp(value)) # One addition/subtraction, measured IEEE rounding bound.
        for change in ({'food_max':0},{'food_eat_threshold':0},{'food_max_fall':float('nan')},{'food_max_fall':1}):
            row=dict(food_max=2.4,food_eat_threshold=.3,food_max_fall=.00001);row.update(change)
            with self.assertRaises(V.Unmeasured):V.hungry_level(row,4)

    def test_quench_driver_uses_native_fire_clean_beat_and_recovery_commands(self):
        def frame(tick,ready,until,count,fires=(),foam=False,clean=0):
            things=[dict(id='worker',present=True,dead=False,downed=False)]
            if foam:things.append(dict(id='foam',**{'def':'Filth_FireFoam'},present=True,at=[20,40]))
            return dict(schema=1,source='native_vine_forms',errors=[],map=1,tick=tick,counts=dict(quench=count,clean=clean),fires=[dict(id=i,at=[20,40]) for i in fires],things=things,plants=[dict(id='vine',growth=1.,quench_min_growth=.5,state={'at':[20,40],'active_pose':ready,'quench':dict(ready=ready,ready_tick=until,trigger_radius=1.5)})])
        frames=[frame(100,True,-1,0),frame(100,True,-1,0,['fire1']),frame(190,False,6130,1,foam=True),frame(1000,False,6130,1,clean=1),frame(1000,False,6130,1,['fire2'],clean=1),frame(1060,False,6130,1,['fire2'],clean=1),frame(1060,False,6130,1,['fire2'],clean=1),frame(6130,True,6130,1,clean=1),frame(6130,True,6130,1,['fire3'],clean=1),frame(6220,False,12160,2,foam=True,clean=1)]
        events=[dict(kind='native_quench',plant='vine',natural=True,accepted=True,tick=t,ready_after=t+6000) for t in (130,6160)]+[dict(kind='damage',source='vine',target=f,tick=t,damage_def='Extinguish',requested=25,amount=0) for f,t in (('fire1',131),('fire3',6161))]+[dict(kind='native_clean_thin',item='foam',actor='worker',natural=True,tick=1000,destroyed=True),dict(kind='job_start',actor='worker',job='Clean',job_id='42',tick=800),dict(kind='job_end',actor='worker',job='Clean',job_id='42',condition='Succeeded',tick=1000),dict(kind='damage',source='worker',source_job='BeatFire',target='fire2',tick=1100,damage_def='Extinguish')]
        class Port:
            def __init__(self):self.calls=[];self.frames=copy.deepcopy(frames);self.active=False;self.session=SimpleNamespace(_look=self.call)
            @contextlib.contextmanager
            def settings(self,**values):self.calls.append(('settings',values));yield
            @contextlib.contextmanager
            def hazards(self,**values):self.calls.append(('hazards',values));yield
            def call(self,tool,**args):
                self.calls.append((tool,args))
                if tool=='jawa/static_call':
                    if args['type']==V.FORM_EDGE:
                        if args['method']=='Snapshot':self.last=self.frames.pop(0)
                        return dict(result=json.dumps(self.last))
                    if args['method']=='Begin':self.active=True;self.label=args['args'].split(',')[0]
                    if args['method']=='Stop':self.active=False
                    return dict(result=json.dumps(dict(schema=1,source='native_vine_events',complete=True,active=self.active,capture=getattr(self,'label',None),events=events)))
                return dict(success=True,accepted=True,firesStarted=1,cellsTried=1,cellsFailed=0)
            def until(self,label,condition):self.calls.append(('native_condition',label))
            def advance(self,n):self.calls.append(('advance',n))
            def save(self,name):self.calls.append(('save',name))
            def reload(self,name):self.calls.append(('reload',name))
        p=Port();room=dict(quench_inputs=dict(worker='worker',outside_cell=[26,40]),lanes=[dict(name='mature',plant='vine',cell=[20,40])])
        row,bad=V._quench_run(p,room,'active');self.assertEqual(bad,[]);self.assertFalse(p.frames);self.assertFalse(p.active)
        fires=[a for t,a in p.calls if t=='jawa/map_fire'];self.assertEqual(len(fires),3);self.assertTrue(all(a['action']=='start' and a['rect']=='20,40,1,1' for a in fires))
        self.assertTrue(any(t=='jawa/pen_release' and a['pawns']=='worker' for t,a in p.calls))
        self.assertTrue(any(t=='jawa/ordered_job' and a['jobDef']=='BeatFire' and a['targetAId']=='fire2' for t,a in p.calls))
        self.assertFalse(any(t=='jawa/static_call' and a.get('method') in ('Burst','SweepQuench','ThinFilth','QuenchReady','ProofForm') for t,a in p.calls if isinstance(a,dict)))

    def test_quench_stage_prepares_actual_cleaning_policy_and_physical_fire_cells(self):
        class Port:
            def __init__(self):self.calls=[]
            def call(self,tool,**args):self.calls.append((tool,args));return dict(success=True)
        session=StageProtocol();session._look=lambda tool,**args:dict(success=True,readBack=1)
        room=dict(lanes=[dict(name='mature',plant='vine',cell=[20,40],actors={'thread':'worker'})]);p=Port()
        metadata=dict(things=[dict(id='worker',work_priorities=[dict(def_='unused',**{'def':k},priority=v) for k,v in (('Cleaning',1),('Hauling',2),('Firefighter',1))])])
        with patch.object(V,'capture',return_value=contextlib.nullcontext()),patch.object(V,'forms',return_value=metadata):
            fixture=V._stage_quench(session,p,room,'tag')
        self.assertEqual(fixture['worker'],'worker');self.assertEqual(fixture['outside_cell'],[26,40])
        self.assertTrue(any(t=='jawa/timetable' and a==dict(pawnId='worker',hour=-1,assignment='Work') for t,a in p.calls))
        priorities={a['workType']:a['priority'] for t,a in p.calls if t=='jawa/set_work_priority'};self.assertEqual(priorities,dict(Cleaning=1,Hauling=0,Firefighter=0))
        self.assertFalse(any(t=='jawa/map_fire' for t,a in p.calls)) # Fire starts only as the real read-time stimulus.
    def test_quench_requires_actual_fire_foam_cleaning_spent_and_reburst(self):
        def frame(tick,ready,until,fires=(),foam=False):
            things=[dict(id='worker',present=True,dead=False,downed=False)]
            if foam:things.append(dict(id='foam',def_='Filth_FireFoam',**{'def':'Filth_FireFoam'},present=True,spawned=True,at=[20,40]))
            return dict(map=1,tick=tick,fires=[dict(id=i,at=[20,40]) for i in fires],things=things,plants=[dict(id='vine',growth=1.,quench_min_growth=.5,state={'active_pose':ready,'at':[20,40],'quench':dict(ready=ready,ready_tick=until,trigger_radius=1.5)})])
        row=dict(plant='vine',worker='worker',mode='active',fire='fire1',spent_fire='fire2',recovered_fire='fire3',foam=['foam'],before=frame(100,True,-1),lit=frame(100,True,-1,['fire1']),spent=frame(130,False,6130,foam=True),cleaned=frame(1000,False,6130),spent_lit=frame(1000,False,6130,['fire2']),held=frame(1060,False,6130,['fire2']),saved=frame(1060,False,6130,['fire2']),loaded=frame(1060,False,6130,['fire2']),ready=frame(6130,True,6130),again=frame(6160,False,12160,foam=True),packet=dict(complete=True,events=[dict(kind='native_quench',plant='vine',natural=True,accepted=True,tick=130,ready_after=6130),dict(kind='damage',source='vine',target='fire1',tick=131,damage_def='Extinguish',requested=25,amount=0),dict(kind='native_clean_thin',item='foam',actor='worker',natural=True,tick=1000,thickness_before=1,thickness_after=0,destroyed=True),dict(kind='job_start',actor='worker',job='Clean',job_id='42',tick=800),dict(kind='job_end',actor='worker',job='Clean',job_id='42',condition='Succeeded',tick=1000),dict(kind='damage',source='worker',source_job='BeatFire',target='fire2',tick=1100,damage_def='Extinguish',requested=25,amount=0),dict(kind='native_quench',plant='vine',natural=True,accepted=True,tick=6160,ready_after=12160),dict(kind='damage',source='vine',target='fire3',tick=6161,damage_def='Extinguish',requested=25,amount=0),dict(kind='native_vine_forms_tick',tick=1060)]))
        # Explosion propagation follows the Burst call on subsequent native
        # ticks; snapshots must follow the attributed terminal damage.
        row['spent']['tick']=160;row['again']['tick']=6190;row['recovered_lit']=frame(6130,True,6130,['fire3'])
        self.assertEqual(V.quench_faults(row),[])
        changes=[lambda r:r['packet']['events'][1].update(source=None),lambda r:r['packet']['events'][2].update(actor='replacement'),lambda r:r['packet']['events'][2].update(natural=False),lambda r:r['packet']['events'][4].update(condition='Incompletable'),lambda r:r['loaded']['plants'][0]['state']['quench'].update(ready_tick=1),lambda r:r['held'].update(fires=[]),lambda r:r['ready']['plants'][0]['state'].update(active_pose=False),lambda r:r['again']['plants'][0]['state']['quench'].update(ready=True),lambda r:r['packet']['events'][6].update(natural=False),lambda r:r['packet']['events'][0].update(accepted=False)]
        for change in changes:
            broken=copy.deepcopy(row);change(broken);self.assertTrue(V.quench_faults(broken))
        print('native Quench instrument worst=0 false burst/identity decisions; limit=0; cases=11')

    def test_hoard_driver_waits_native_clocks_then_orders_real_cut(self):
        def frame(tick,count,held,clocks,gear=True,plant=True):
            ids=['loose','weapon','parka'];items=[dict(id=i,present=True,spawned=i not in held and i=='loose',compressible=False,hoard_holder='vine' if i in held else None,count=1) for i in ids]
            if not plant:
                for item in items:item['spawned']=True
            items.extend([dict(id='corpse',present=True,spawned=True,at=[21,40],corpse_pawn='dead_pawn',equipment=['weapon'] if gear else [],apparel=['parka'] if gear else []),dict(id='worker',present=True,dead=False,downed=False)])
            return dict(schema=1,source='native_vine_forms',errors=[],map=1,tick=tick,counts=dict(hoard=count,release=int(not plant)),things=items,plants=[dict(id='vine',hoard_resources=dict(held=[i for i in items if i['id'] in held],clocks=[dict(id=i,first_seen=v) for i,v in clocks.items()],capacity=64))] if plant else [])
        b=frame(100,0,[],{});s=frame(250,1,[],dict(loose=250,corpse=250));h=frame(500,2,['loose','weapon','parka'],{},False);r=frame(900,2,[],{},False,False)
        class Port:
            def __init__(self):self.calls=[];self.active=False;self.session=SimpleNamespace(_look=self.call);self.frames=[b,s,copy.deepcopy(s),h,r]
            @contextlib.contextmanager
            def settings(self,**values):self.calls.append(('settings',values));yield
            @contextlib.contextmanager
            def hazards(self,**values):self.calls.append(('hazards',values));yield
            def call(self,tool,**args):
                self.calls.append((tool,args))
                if tool=='jawa/ordered_job':return dict(accepted=True,requestedJobDef='CutPlant')
                if args['type']==V.FORM_EDGE:return dict(result=json.dumps(self.frames.pop(0)))
                if args['method']=='Begin':self.active=True;self.label=args['args'].split(',')[0]
                if args['method']=='Stop':self.active=False
                events=[dict(kind='native_hoard',plant='vine',natural=True,tick=t,now=t,grow_in=125) for t in (250,500)]+[dict(kind='native_hoard_release',plant='vine',natural=True,tick=900,before={'held':h['plants'][0]['hoard_resources']['held']},after={'held':[]}),dict(kind='job_start',actor='worker',job='CutPlant',job_id='42',target='vine',tick=600),dict(kind='job_end',actor='worker',job='CutPlant',job_id='42',condition='Succeeded',tick=900)]
                return dict(result=json.dumps(dict(schema=1,source='native_vine_events',complete=True,active=self.active,capture=getattr(self,'label',None),events=events)))
            def until(self,label,condition):self.calls.append(('native_condition',label))
            def advance(self,n):self.calls.append(('advance',n))
            def save(self,name):self.calls.append(('save',name))
            def reload(self,name):self.calls.append(('reload',name))
        room=dict(lanes=[dict(name='mature',plant='vine',hoard_inputs=dict(worker='worker',corpse='corpse',loose='loose',gear=['weapon','parka']))])
        p=Port();row,bad=V._hoard_run(p,room,'active');self.assertEqual(bad,[]);self.assertFalse(p.active);self.assertFalse(p.frames)
        orders=[a for t,a in p.calls if t=='jawa/ordered_job'];self.assertEqual(orders,[dict(pawnId='worker',jobDef='CutPlant',targetAId='vine',waitTicks=0)])
        self.assertEqual(len([c for c in p.calls if c[0]=='native_condition']),3)
        self.assertEqual([c[1] for c in p.calls if c[0]=='save'],[c[1] for c in p.calls if c[0]=='reload'])
        self.assertFalse(any(t=='jawa/static_call' and a.get('method') in ('Sweep','PostDeSpawn','ProofForm') for t,a in p.calls if isinstance(a,dict)))

    def test_hoard_conserves_original_loose_and_corpse_gear_through_native_release(self):
        def frame(tick,held,clocks,gear=True,plant=True):
            items=[dict(id=i,present=True,spawned=i not in held and i=='loose',compressible=False,hoard_holder='vine' if i in held else None,count=1) for i in ('loose','weapon','parka')]
            items += [dict(id='corpse',present=True,spawned=True,at=[21,40],corpse_pawn='dead_pawn',equipment=['weapon'] if gear else [],apparel=['parka'] if gear else []),dict(id='worker',present=True,dead=False,downed=False)]
            return dict(map=1,tick=tick,things=items,plants=[dict(id='vine',hoard_resources=dict(held=[i for i in items if i['id'] in held],clocks=[dict(id=i,first_seen=v) for i,v in clocks.items()],capacity=64))] if plant else [])
        first=frame(250,[],dict(loose=250,corpse=250));held=frame(500,['loose','weapon','parka'],{},False);released=frame(900,[],{},False,False)
        for item in released['things'][:3]:item['spawned']=True
        row=dict(plant='vine',worker='worker',corpse='corpse',loose='loose',gear=['weapon','parka'],mode='active',before=frame(100,[],{}),seen=first,saved=first,loaded=copy.deepcopy(first),held=held,released=released,packet=dict(complete=True,events=[dict(kind='native_hoard',plant='vine',natural=True,tick=250,now=250,grow_in=125),dict(kind='native_hoard',plant='vine',natural=True,tick=500,now=500,grow_in=125),dict(kind='native_hoard_release',plant='vine',natural=True,tick=900,before={'held':held['plants'][0]['hoard_resources']['held']},after={'held':[]}),dict(kind='job_start',actor='worker',job='CutPlant',job_id='42',target='vine',tick=600),dict(kind='job_end',actor='worker',job='CutPlant',job_id='42',condition='Succeeded',tick=900)]))
        self.assertEqual(V.hoard_faults(row),[])
        changes=[lambda r:r['loaded']['plants'][0]['hoard_resources']['clocks'][0].update(first_seen=251),lambda r:r['held']['plants'][0]['hoard_resources']['held'][0].update(id='replacement'),lambda r:r['before']['things'][0].update(compressible=True),lambda r:r['held']['things'][3].update(equipment=['weapon']),lambda r:r['released']['things'][0].update(spawned=False),lambda r:r['packet']['events'][2].update(natural=False),lambda r:r['packet']['events'][-1].update(condition='Incompletable'),lambda r:r['packet']['events'][0].update(natural=False)]
        for change in changes:
            broken=copy.deepcopy(row);change(broken)
            try:self.assertTrue(V.hoard_faults(broken))
            except V.Unmeasured:pass # A missing original cannot be normalized into acceptance.
        print('native Hoard instrument worst=0 conservation faults; limit=0; cases=9')

    def test_rearing_driver_replays_real_routes_native_reveal_and_reload(self):
        def frame(tick,active,until,hidden,count):
            return dict(schema=1,source='native_vine_forms',errors=[],map=1,tick=tick,weather='Clear',counts={'rear':count},plants=[dict(id='vine',state={'active_pose':active,'rear':dict(active=active,until=until)})],things=[dict(id='actor',present=True,dead=False,downed=False,hidden=hidden,can_alert=True)])
        class Port:
            def __init__(self):
                self.calls=[];self.active=False;self.session=SimpleNamespace(_look=self.call)
                self.frames=[frame(100,False,-1,True,0),frame(130,True,255,True,1),frame(130,True,255,True,1),frame(190,True,315,False,3),frame(220,True,315,False,3),frame(315,False,315,False,3)]
            @contextlib.contextmanager
            def settings(self,**values):self.calls.append(('settings',values));yield
            @contextlib.contextmanager
            def hazards(self,**values):self.calls.append(('hazards',values));yield
            def call(self,tool,**args):
                self.calls.append((tool,args))
                if tool=='jawa/static_call':
                    if args['type']==V.FORM_EDGE:return dict(result=json.dumps(self.frames.pop(0)))
                    if args['method']=='Begin':self.active=True;self.label=args['args'].split(',')[0]
                    if args['method']=='Stop':self.active=False
                    return dict(result=json.dumps(dict(schema=1,source='native_vine_events',complete=True,active=self.active,capture=getattr(self,'label',None),events=[dict(kind='native_rear',plant='vine',natural=True,accepted=True,tick=130,ticks=125,until_after=255),dict(kind='native_rearing_reveal',plant='vine',actor='actor',natural=True,tick=130,hidden_before=True,visible_before=-99999,visible_after=130),dict(kind='native_rearing_message',text='A rearing venomvine has stood up: actor is pushing through it.',natural=True,accepted=True,message_def='NeutralEvent',tick=130),dict(kind='native_vine_forms_tick',tick=130)])))
                return dict(success=True,accepted=True)
            def until(self,label,condition):self.calls.append(('native_condition',label))
            def go(self,*args,**kw):return V.Port.go(self,*args,**kw)
            def advance(self,n):self.calls.append(('advance',n))
            def save(self,name):self.calls.append(('save',name))
            def reload(self,name):self.calls.append(('reload',name))
        room=dict(rect=[0,0,52,52],rear_actor='actor',rear_home=[12,46],lanes=[dict(name='mature',plant='vine',cell=[20,40],actors=dict(resident='resident',immune='immune',small='hare'))])
        port=Port();row,bad=V._rearing_run(port,room,'normal');self.assertEqual(bad,[]);self.assertFalse(port.frames);self.assertFalse(port.active)
        self.assertEqual([c[1] for c in port.calls if c[0]=='save'],[c[1] for c in port.calls if c[0]=='reload'])
        orders=[args for tool,args in port.calls if tool=='jawa/ordered_job'];self.assertTrue(all(o['jobDef']=='RM_ExpeditionRoute' for o in orders));self.assertEqual(orders[-2]['pawnId'],'actor')
        self.assertFalse(any(tool=='jawa/static_call' and args.get('method') in ('Rear','BecomeVisible','ProofForm') for tool,args in port.calls if isinstance(args,dict)))

    def test_rearing_reads_original_pose_reveal_alert_and_weather_duration(self):
        def frame(tick,active,until,hidden):
            return dict(map=1,tick=tick,weather='Clear',settings=dict(rearing=True,rearing_hours=.05),plants=[dict(id='vine',state={'active_pose':active,'rear':dict(active=active,until=until,min_body=.8,min_growth=.5)})],things=[dict(id='actor',present=True,dead=False,downed=False,hidden=hidden,can_alert=True)])
        row=dict(plant='vine',actor='actor',mode='normal',before=frame(100,False,-1,True),raised=frame(130,True,255,True),saved=frame(130,True,255,True),loaded=frame(130,True,255,True),revealed=frame(191,True,315,False),settled=frame(400,False,315,False),packet=dict(complete=True,events=[dict(kind='native_rear',plant='vine',natural=True,accepted=True,tick=130,ticks=125,until_before=-1,until_after=255),dict(kind='native_rearing_reveal',plant='vine',actor='actor',natural=True,tick=130,hidden_before=True,visible_before=-99999,visible_after=130),dict(kind='native_rearing_message',text='A rearing venomvine has stood up: native actor is pushing through it.',message_def='NeutralEvent',accepted=True,natural=True,tick=130),dict(kind='native_vine_forms_tick',tick=130)]))
        self.assertEqual(V.rearing_faults(row),[])
        changes=[lambda r:r['loaded']['plants'][0]['state']['rear'].update(until=1),lambda r:r['raised']['plants'][0]['state'].update(active_pose=False),lambda r:r['packet']['events'][0].update(ticks=1),lambda r:r['packet']['events'][1].update(natural=False),lambda r:r['packet']['events'][1].update(actor='replacement'),lambda r:r['revealed']['things'][0].update(hidden=True),lambda r:r['packet']['events'][2].update(accepted=False),lambda r:r['settled']['plants'][0]['state']['rear'].update(active=True),lambda r:r['packet']['events'][0].update(accepted=False)]
        for change in changes:
            broken=copy.deepcopy(row);change(broken);self.assertTrue(V.rearing_faults(broken))
        gale=copy.deepcopy(row);gale['mode']='gale'
        for key in ('before','raised','saved','loaded','revealed','settled'):gale[key]['weather']='RM_Gale'
        gale['packet']['events'].pop(2);self.assertEqual(V.rearing_faults(gale),[])
        gale['packet']['events'].append(row['packet']['events'][2]);self.assertTrue(V.rearing_faults(gale))
        stall=copy.deepcopy(row);stall['mode']='stall'
        for key in ('before','raised','saved','loaded','revealed','settled'):
            stall[key]['weather']='RM_Stall'
            if key!='before':stall[key]['plants'][0]['state']['rear']['until']+=125
        stall['settled']['tick']=600;stall['packet']['events'][0].update(ticks=250,until_after=380)
        self.assertEqual(V.rearing_faults(stall),[])
        print('native Rearing instrument worst=0 wrong decisions; limit=0; cases=13')

    def test_strangler_driver_uses_actual_longtick_and_original_reload(self):
        def frame(tick,count,wrap,hp,cut):
            return dict(schema=1,source='native_vine_forms',errors=[],map=1,tick=tick,counts={'strangler':count},plants=[dict(id='vine',cut=cut,state={'strangler':dict(target='wall' if wrap else None,wrap=wrap,trim_called=cut)})],things=[dict(id='wall',hp=hp,compressible=False),dict(id='worker',present=True,dead=False,downed=False)])
        class Port:
            def __init__(self):self.calls=[];self.active=False;self.frames=[frame(100,0,0,510,False),frame(2100,1,.1,509,True),frame(2100,1,.1,509,True),frame(4100,2,.2,507,True)]
            @contextlib.contextmanager
            def settings(self,**values):self.calls.append(('settings',values));yield
            @contextlib.contextmanager
            def hazards(self,**values):self.calls.append(('hazards',values));yield
            def call(self,tool,**args):
                self.calls.append((tool,args))
                if args['type']==V.FORM_EDGE:return dict(result=json.dumps(self.frames.pop(0)))
                if args['method']=='Begin':self.active=True;self.label=args['args'].split(',')[0]
                if args['method']=='Stop':self.active=False
                return dict(result=json.dumps(dict(schema=1,source='native_vine_events',complete=True,active=self.active,capture=getattr(self,'label',None),events=[dict(kind='native_strangler_long',plant='vine',natural=True,tick=t,before={'strangler':dict(wrap=w-.1)},after={'strangler':dict(target='wall',wrap=w)}) for t,w in ((2100,.1),(4100,.2))]+[dict(kind='damage',source='vine',target='wall',tick=t,damage_def='Blunt',amount=1,requested=w*12) for t,w in ((2100,.1),(4100,.2))])))
            def until(self,label,condition):self.calls.append(('native_condition',label))
            def save(self,name):self.calls.append(('save',name))
            def reload(self,name):self.calls.append(('reload',name))
        room=dict(worker='worker',unwrappable='other',lanes=[dict(name='mature',plant='vine',walls=['wall'])])
        port=Port();row,bad=V._strangler_run(port,room,'active');self.assertEqual(bad,[]);self.assertFalse(port.active);self.assertFalse(port.frames)
        self.assertEqual(len([c for c in port.calls if c[0]=='native_condition']),2)
        self.assertEqual([c[1] for c in port.calls if c[0]=='save'],[c[1] for c in port.calls if c[0]=='reload'])
        self.assertFalse(any(c[0]=='jawa/static_call' and c[1].get('method') in ('CompTickLong','TakeDamage','ProofForm') for c in port.calls))

    def test_strangler_requires_native_selection_damage_reload_and_trim(self):
        def frame(tick,wrap,hp,cut=False):
            return dict(map=1,tick=tick,plants=[dict(id='vine',cut=cut,state={'strangler':dict(target='wall' if wrap else None,wrap=wrap,trim_called=cut,wrap_step=.1,full_damage=12)})],things=[dict(id='wall',hp=hp,present=True,compressible=False),dict(id='worker',present=True,dead=False,downed=False)])
        row=dict(plant='vine',worker='worker',mode='active',candidates=['wall'],before=frame(100,0,510),wrapped=frame(2100,.1,509,True),saved=frame(2100,.1,509,True),loaded=frame(2100,.1,509,True),again=frame(4100,.2,507,True),
            packet=dict(complete=True,events=[dict(kind='native_strangler_long',plant='vine',natural=True,tick=2100,before={'strangler':dict(target=None,wrap=0)},after={'strangler':dict(target='wall',wrap=.1)}),dict(kind='native_strangler_long',plant='vine',natural=True,tick=4100,before={'strangler':dict(target='wall',wrap=.1)},after={'strangler':dict(target='wall',wrap=.2)}),dict(kind='damage',source='vine',target='wall',damage_def='Blunt',tick=2100,requested=1.2,amount=1),dict(kind='damage',source='vine',target='wall',damage_def='Blunt',tick=4100,requested=2.4,amount=2)]))
        self.assertEqual(V.strangler_faults(row),[])
        changes=[lambda r:r['loaded']['plants'][0]['state']['strangler'].update(wrap=.2),lambda r:r['wrapped']['plants'][0].update(cut=False),lambda r:r['again']['plants'][0]['state']['strangler'].update(target='replacement'),lambda r:r['packet']['events'][0].update(natural=False),lambda r:r['packet']['events'][2].update(source='helper'),lambda r:r['again']['things'][0].update(hp=510),lambda r:r['before']['things'][0].update(compressible=True),lambda r:r['packet'].update(complete=False)]
        for change in changes:
            broken=copy.deepcopy(row);change(broken);self.assertTrue(V.strangler_faults(broken))
        for mode in ('off','young','unwrappable'):
            excluded=copy.deepcopy(row);excluded.update(mode=mode,wrapped=frame(2100,0,510),again=frame(4100,0,510),saved=frame(2100,0,510),loaded=frame(2100,0,510));excluded['packet']['events']=[dict(kind='native_strangler_long',plant='vine',natural=True,tick=2100)]
            self.assertEqual(V.strangler_faults(excluded),[])
            excluded['again']['plants'][0]['state']['strangler']['wrap']=.1;self.assertTrue(V.strangler_faults(excluded))
        print('native Strangler instrument worst=0 wrong decisions; limit=0; cases=12')

    def test_capture_starts_past_a_finished_capture_failure_and_names_any_refusal(self):
        # Steve1 rehearsal 50 (2026-12-13): the idle check before Begin read 'Events' through the completeness gate, so a
        # Failure that an earlier capture left on the map component (saved with the map) refused every later capture
        # as "native vine event stream incomplete", and the refusal dropped the failure text.
        def events(active,complete,failure=None,capture=None):
            return dict(result=json.dumps(dict(schema=1,source='native_vine_events',capture=capture,active=active,complete=complete,failure=failure,errors=[],tick=1,map=1,events=[])))
        calls=[]
        class Port:
            def __init__(self,stop):self.stop=stop
            def call(self,tool,**kw):
                calls.append(kw['method'])
                if kw['method']=='Events':return events(False,False,'original contact identity absent: old')
                if kw['method']=='Begin':return events(True,True,capture='lbl')
                return self.stop
        with V.capture(Port(events(False,True,capture='lbl')),'lbl',['a']):pass
        self.assertEqual(calls,['Events','Begin','Stop'])
        with self.assertRaises(V.Unmeasured) as raised:V.observation(Port(None),'Events')
        self.assertIn('original contact identity absent: old',str(raised.exception))

    def test_stage_adult_aging_accepts_forward_only_and_refuses_other_errors(self):
        def run_with_age_reply(age_reply):
            session=StageProtocol();base_look=session._look
            def look(tool,**args):
                if tool=='jawa/set_pawn_age':session.calls.append((tool,args));return age_reply
                return base_look(tool,**args)
            session._look=look
            with patch.object(V,'_stage_hoard',return_value=dict(ready='ok')),patch.object(V,'_stage_quench',return_value=dict(ready='ok')),patch.object(V,'_stage_lure',return_value=dict(actors={})),patch.object(V,'_stage_weeper',return_value=dict(plots=[])),patch.object(V,'_stage_sworn',return_value=dict(worker='w',foreign='f')),patch.object(V,'_stage_crown_variant',return_value=dict(removed_from_main=True)):
                return V.stage(session,dict(name='vine_rooms',rect=[0,0,224,224])),session
        staged,session=run_with_age_reply(dict(success=False,message='DebugSetAge is FORWARD-ONLY - Pawn is 35, you asked for 30.'))
        self.assertEqual(len(staged['rooms']),16)
        self.assertTrue(any(t=='jawa/set_pawn_age' for t,_ in session.calls))
        with self.assertRaises(V.Unmeasured):
            run_with_age_reply(dict(success=False,message='Age out of range'))

    def test_stage_uses_actual_scene_grammar_and_original_immune_contact(self):
        session=StageProtocol()
        # Hoard's independent native corpse/gear census has its own transport
        # challenge below; this test audits all shared scene grammar.
        with patch.object(V,'_stage_hoard',return_value=dict(ready='separate native fixture census')),patch.object(V,'_stage_quench',return_value=dict(ready='separate cleaner policy census')),patch.object(V,'_stage_lure',return_value=dict(actors={})),patch.object(V,'_stage_weeper',return_value=dict(plots=[])),patch.object(V,'_stage_sworn',return_value=dict(worker='separate native capability test',foreign='independent_native_foreign')),patch.object(V,'_stage_crown_variant',return_value=dict(removed_from_main=True)):
            staged=V.stage(session,dict(name='vine_rooms',rect=[0,0,224,224]))
        self.assertEqual(len(staged['rooms']),16)
        # Steve1, 2026-12-13: a cast Colonist can be a teenager (body 0.8 = the free threshold), which reads 'free', not
        # 'thread'. Every human cohort actor is aged to an adult before the bands are read.
        aged={a['pawn'] for t,a in session.calls if t=='jawa/set_pawn_age' and a.get('biologicalYears',0)>=18}
        for room in staged['rooms']:
            for lane in room['lanes']:
                self.assertIn(lane['actors']['thread'],aged);self.assertIn(lane['actors']['resident'],aged)
        # Rehearsal 52 (Steve1, 2026-12-14): a generated frail resident with a bad back went down from one contact pass.
        # Every cast pawn of the vine rooms is healed whole before any reading, and the heal must read back.
        healed={a['pawn'] for t,a in session.calls if t=='jawa/pawn_health' and a.get('action')=='healAll' and a.get('confirmDestructive') is True}
        for room in staged['rooms']:
            for lane in room['lanes']:
                self.assertLessEqual(set(lane['actors'].values()),healed)
            for key in ('lash_actor','rear_actor'):
                if key in room:self.assertIn(room[key],healed)
        for room in staged['rooms']:
            for lane in room['lanes']:
                immune=lane['actors']['immune'];plant=lane['immune_plant']
                self.assertTrue(session.pawns[immune]['immune'])
                self.assertEqual(session.pawns[immune]['at'],session.plants[plant]['at'])
                self.assertNotEqual(plant,lane['resident_plant'])

    def test_hoard_stage_reads_actual_original_corpse_and_unique_gear(self):
        session=StageProtocol()
        class Port:
            def __init__(self):self.calls=[]
            def call(self,tool,**args):self.calls.append((tool,args));return dict(success=True)
        p=Port();room=dict(rect=[0,0,52,52],lanes=[dict(name='mature',plant='vine',cell=[20,40],actors=dict(thread='worker'))])
        # These are native reply identities. No eating, collection or release
        # result is supplied by the staging transport model.
        corpse=dict(id='corpse',corpse_pawn='native2',equipment=[],apparel=['gear_pants','gear_parka'])
        frame=dict(things=[corpse]+[dict(id=i,present=True,compressible=False,count=1) for i in ('native1','gear_pants','gear_parka')])
        session._look=lambda tool,**args:dict(success=True,readBack=1)
        with patch.object(V,'forms',return_value=frame):made=V._stage_hoard(session,p,room,'tag')
        self.assertEqual(made['corpse'],'corpse');self.assertEqual(made['gear'],['gear_pants','gear_parka']);self.assertEqual(made['loose'],'native1')
        self.assertTrue(any(t=='jawa/pawn_force_incapacitate' and a['action']=='kill' for t,a in p.calls))
        self.assertEqual([(a['action'],a['def']) for t,a in p.calls if t=='jawa/pawn_gear' and a['action']!='clear'],[('wear','Apparel_Pants'),('wear','Apparel_Parka')])
        broken=copy.deepcopy(frame);broken['things'][1]['compressible']=True
        with patch.object(V,'forms',return_value=broken),self.assertRaises(V.Unmeasured):V._stage_hoard(StageProtocol(),p,room,'tag')
        # A corpse retaining only one worn item (e.g. if an item dropped to the ground) must be refused rather than
        # mixing a loose ground item into corpse gear.
        dropped=dict(things=[dict(corpse,apparel=['gear_parka'],at=[21,40]),dict(id='native1',present=True,compressible=False,count=1,at=[19,40],**{'def':'MeleeWeapon_Knife'}),
            dict(id='gear_weapon',present=True,spawned=True,compressible=False,count=1,at=[22,40],**{'def':'MeleeWeapon_Knife'}),dict(id='gear_parka',present=True,compressible=False,count=1,**{'def':'Apparel_Parka'})])
        session=StageProtocol();session._look=lambda tool,**args:dict(success=True,readBack=1)
        with patch.object(V,'forms',return_value=dropped),self.assertRaises(V.Unmeasured):V._stage_hoard(session,Port(),room,'tag')

    def test_hoard_stage_post_kill_gear_matches_hoard_faults(self):
        # Vanilla Pawn.Kill drops equipped weapons beside the corpse and keeps worn apparel on the corpse.
        # Staged gear must stay on the corpse so hoard_faults accepts the real post-Kill corpse in active, gear_off and off.
        session=StageProtocol();session._look=lambda tool,**args:dict(success=True,readBack=1)
        equipped=[];worn=[]
        class Port:
            def __init__(self):self.calls=[]
            def call(self,tool,**args):
                self.calls.append((tool,args))
                if tool=='jawa/pawn_gear':
                    if args['action']=='clear':equipped.clear();worn.clear()
                    elif args['action']=='equip':equipped.append((f'eq_{len(equipped)+1}',args['def']))
                    elif args['action']=='wear':worn.append((f'worn_{len(worn)+1}',args['def']))
                return dict(success=True)
        room=dict(rect=[0,0,52,52],lanes=[dict(name='mature',plant='vine',cell=[20,40],actors=dict(thread='worker'))])
        def post_kill_frame(_p):
            things=[dict(id='corpse',present=True,spawned=True,at=[21,40],corpse_pawn='native2',equipment=[],apparel=[i for i,_ in worn]),
                dict(id='native1',present=True,spawned=True,compressible=False,count=1,at=[19,40],**{'def':'MeleeWeapon_Knife'})]
            for i,d in equipped:things.append(dict(id=i,present=True,spawned=True,compressible=False,count=1,at=[22,40],**{'def':d}))
            for i,d in worn:things.append(dict(id=i,present=True,spawned=False,compressible=False,count=1,at=[21,40],**{'def':d}))
            return dict(things=things)
        with patch.object(V,'forms',side_effect=post_kill_frame):made=V._stage_hoard(session,Port(),room,'tag')
        on_corpse=[i for i,_ in worn]
        for mode in ('active','gear_off','off'):
            def frame(tick,held,clocks,stripped=False,plant=True):
                items=[dict(id='native1',present=True,spawned='native1' not in held,compressible=False,hoard_holder='vine' if 'native1' in held else None,count=1)]
                for i in made['gear']:
                    is_held=i in held
                    is_spawned=(not plant) or (not is_held and i not in on_corpse)
                    items.append(dict(id=i,present=True,spawned=is_spawned,compressible=False,hoard_holder='vine' if is_held else None,count=1))
                items+=[dict(id='corpse',present=True,spawned=True,at=[21,40],corpse_pawn='native2',equipment=[],apparel=[] if stripped else list(on_corpse)),
                    dict(id='worker',present=True,dead=False,downed=False)]
                return dict(map=1,tick=tick,things=items,plants=[dict(id='vine',hoard_resources=dict(held=[t for t in items if t['id'] in held],clocks=[dict(id=k,first_seen=v) for k,v in clocks.items()],capacity=64))] if plant else [])
            if mode=='off':
                f0=frame(100,[],{});f1=frame(250,[],{});f2=frame(500,[],{})
                row=dict(made,plant='vine',mode=mode,before=f0,seen=f1,saved=f1,loaded=copy.deepcopy(f1),held=f2,released=copy.deepcopy(f2),packet=dict(complete=True,events=[dict(kind='native_vine_forms_tick',tick=250)]))
            else:
                clocks={'native1':250,'corpse':250} if mode=='active' else {'native1':250}
                kept=['native1']+made['gear'] if mode=='active' else ['native1']
                f0=frame(100,[],{});f1=frame(250,[],clocks);f2=frame(500,kept,{},stripped=mode=='active');f3=frame(900,[],{},stripped=mode=='active',plant=False)
                row=dict(made,plant='vine',mode=mode,before=f0,seen=f1,saved=f1,loaded=copy.deepcopy(f1),held=f2,released=f3,packet=dict(complete=True,events=[
                    dict(kind='native_hoard',plant='vine',natural=True,tick=250,now=250,grow_in=125),
                    dict(kind='native_hoard',plant='vine',natural=True,tick=500,now=500,grow_in=125),
                    dict(kind='native_hoard_release',plant='vine',natural=True,tick=900,before={'held':f2['plants'][0]['hoard_resources']['held']},after={'held':[]}),
                    dict(kind='job_start',actor='worker',job='CutPlant',job_id='42',target='vine',tick=600),
                    dict(kind='job_end',actor='worker',job='CutPlant',job_id='42',condition='Succeeded',tick=900)]))
            self.assertEqual(V.hoard_faults(row),[],mode)

    def test_raw_native_artifacts_are_absolute_hashed_and_immutable(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            evidence=dict(map=1,rows=[record()],raw=[dict(source='native_vine_events',events=[])],traversals=[],travel_raw=[])
            files=V.persist_observations(Path(tmp),evidence)
            for item in files.values():
                path=Path(item['path']);self.assertTrue(path.is_absolute());self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),item['sha256'])
            self.assertEqual(V.persist_observations(Path(tmp),evidence),files)
            Path(files['raw']['path']).write_text('changed')
            with self.assertRaises(V.Unmeasured):V.persist_observations(Path(tmp),evidence)

    def test_native_lash_requires_frozen_recovery_and_real_second_strike(self):
        def plant(ready,poised):return dict(id='vine',state={'active_pose':poised,'lash':dict(ready=ready,poised=poised,inspect='native',recovery=2500)},growth=1.)
        def frame(tick,ready,poised):return dict(map=1,tick=tick,things=[dict(id='actor',present=True,dead=False,downed=False)],plants=[plant(ready,poised)])
        row=dict(plant='vine',actor='actor',before=frame(100,-1,True),spent=frame(130,2630,False),saved=frame(160,2630,False),loaded=frame(160,2630,False),ready=frame(2630,2630,True),recovered=frame(2660,5160,False),
            packet=dict(complete=True,events=[dict(kind='native_lash_tick',tick=130),dict(kind='native_lash',plant='vine',victim='actor',natural=True,struck=True,tick=130,ready_before=-1,ready_after=2630),dict(kind='native_lash',plant='vine',victim='actor',natural=True,struck=False,tick=160,ready_before=2630,ready_after=2630),dict(kind='native_lash',plant='vine',victim='actor',natural=True,struck=True,tick=2660,ready_before=2630,ready_after=5160)]))
        self.assertEqual(V.lash_faults(row),[])
        changes=[lambda r:r['loaded']['plants'][0]['state']['lash'].update(ready=1),lambda r:r['spent']['plants'][0]['state']['lash'].update(poised=True),
            lambda r:r['packet']['events'][-1].update(natural=False),lambda r:r['packet']['events'][-1].update(victim='replacement'),lambda r:r['packet']['events'].pop(),
            lambda r:r['packet']['events'][2].update(struck=True),lambda r:r['packet'].update(complete=False)]
        for change in changes:
            broken=copy.deepcopy(row);change(broken);self.assertTrue(V.lash_faults(broken))

    def test_lash_driver_replays_native_production_protocol(self):
        def frame(tick,ready,poised,count):
            return dict(schema=1,source='native_vine_forms',errors=[],map=1,tick=tick,counts={'lash':count},things=[dict(id='actor',present=True,dead=False,downed=False)],plants=[dict(id='vine',state={'active_pose':poised,'lash':dict(ready=ready,poised=poised)})])
        class Port:
            def __init__(self):
                self.calls=[];self.active=False;self.session=SimpleNamespace(_look=self.call)
                self.frames=[frame(100,-1,True,0),frame(130,2630,False,1),frame(160,2630,False,1),frame(160,2630,False,1),frame(220,2630,False,1),frame(2630,2630,True,1),frame(2660,5160,False,2)]
            @contextlib.contextmanager
            def settings(self,**values):self.calls.append(('settings',values));yield
            @contextlib.contextmanager
            def hazards(self,**values):self.calls.append(('hazards',values));yield
            def call(self,tool,**args):
                self.calls.append((tool,args))
                if tool=='jawa/static_call':
                    if args['type']==V.FORM_EDGE:return dict(success=True,result=json.dumps(self.frames.pop(0)))
                    if args['method']=='Begin':self.active=True;self.label=args['args'].split(',')[0]
                    if args['method']=='Stop':self.active=False
                    packet=dict(schema=1,source='native_vine_events',active=self.active,complete=True,capture=getattr(self,'label',None),events=[dict(kind='native_lash_tick',tick=130),dict(kind='native_lash',plant='vine',victim='actor',natural=True,struck=True,tick=130,ready_before=-1,ready_after=2630),dict(kind='native_lash',plant='vine',victim='actor',natural=True,struck=True,tick=2660,ready_before=2630,ready_after=5160)])
                    return dict(success=True,result=json.dumps(packet))
                return dict(success=True,accepted=True)
            def until(self,label,condition):self.calls.append(('predicate',label))
            def go(self,*args,**kw):return V.Port.go(self,*args,**kw)
            def advance(self,n):self.calls.append(('advance',n))
            def save(self,name):self.calls.append(('save',name))
            def reload(self,name):self.calls.append(('reload',name))
        p=Port();room=dict(rect=[0,0,52,52],lash_actor='actor',lash_home=[12,46],lanes=[dict(name='mature',plant='vine',cell=[20,40],actors=dict(resident='resident',immune='immune'))])
        raw,bad=V._lash_run(p,room,'active');self.assertEqual(bad,[]);self.assertFalse(p.active);self.assertFalse(p.frames)
        orders=[args for tool,args in p.calls if tool=='jawa/ordered_job']
        self.assertTrue(all(o['jobDef']=='RM_ExpeditionRoute' for o in orders));self.assertEqual(orders[-1]['pawnId'],'actor');self.assertEqual([orders[-1]['targetAX'],orders[-1]['targetAZ']],[19,40])
        self.assertEqual(len([x for x in p.calls if x[0]=='save']),1);self.assertEqual(len([x for x in p.calls if x[0]=='reload']),1)
        self.assertFalse(any(tool=='jawa/static_call' and args.get('method') in ('TryStrike','ProofForm','Rear','Burst') for tool,args in p.calls if isinstance(args,dict)))
        print('native lash driver worst=0 wrong commands; limit=0; cases=8')

    def test_hollow_reads_its_own_contact_and_matched_band(self):
        contact=record();contact.update(form='RM_HollowVenomvine',hits=[]);contact['properties'].update(path='none',free=1.2);contact['after'].update(injury=0.,venom=0.)
        h=dict(form='RM_HollowVenomvine',pawn='walker',body=1.,cell=[20,8],properties=dict(free=1.2,block=1.5),baseline=dict(pawn='walker',body=1.,path=[[5,8],[20,8],[27,8]],arrival=30),observed=dict(pawn='walker',body=1.,path=[[5,8],[20,8],[27,8]],arrival=30))
        t=copy.deepcopy(h);t.update(form='RM_VenomvineThicket');t['properties']['free']=.8;t['observed']['arrival']=330
        self.assertEqual(V.hollow_faults([contact],[h,t]),[])
        with self.assertRaises(V.Unmeasured):V.hollow_faults([],[h,t])
        h['properties']['free']=.8;self.assertTrue(V.hollow_faults([contact],[h,t]))

    def test_native_contact_requires_original_opportunity_and_damage(self):
        self.assertEqual(V.contact_faults(record()),[])
        mutations=[lambda r:r.update(hits=[]),lambda r:r['after'].update(id='replacement'),
            lambda r:r['hits'][0].update(source='other'),lambda r:r['hits'][0].update(tick=99),
            lambda r:r.update(opportunities=0),lambda r:r['after'].update(injury=0.),
            lambda r:r['after'].update(venom=0.),lambda r:r['after'].update(dead=True),
            lambda r:r['before'].update(grounded=False),lambda r:r.update(tick_to=6101)]
        for change in mutations:
            r=record();change(r)
            self.assertTrue(V.contact_faults(r))

    def test_exclusions_and_effective_loaded_paths(self):
        cases=0
        for path in ('shared','marked','none'):
            for enabled in (False,True):
                for immune in (False,True):
                    for growth in (.49,.5,1.):
                        for mult in (0.,1.):
                            r=record();r['properties']['path']=path
                            r['settings'].update(contact=enabled,multiplier=mult)
                            r['before']['immune']=r['after']['immune']=immune;r['growth']=growth
                            hurts=path!='none' and enabled and not immune and growth>=.5 and mult>0
                            if not hurts:r.update(hits=[]);r['after'].update(injury=0.,venom=0.)
                            self.assertEqual(V.contact_faults(r),[],r);cases+=1
        print(f'native contact regimes worst=0 wrong decisions; limit=0; cases={cases}')

    def test_native_traversal_compares_same_actor_and_real_cell_path(self):
        base=dict(pawn='walker',body=1.,cell=[20,8],properties=dict(free=.8,block=1.5),
            baseline=dict(pawn='walker',body=1.,path=[[5,8],[20,8],[27,8]],arrival=30),
            observed=dict(pawn='walker',body=1.,path=[[5,8],[20,8],[27,8]],arrival=330))
        self.assertEqual(V.traversal_faults(base),[])
        for change in (lambda r:r['observed'].update(pawn='replacement'),
                       lambda r:r['observed'].update(arrival=30),
                       lambda r:r['observed'].update(path=[[5,8],[27,8]]),
                       lambda r:r['baseline'].update(body=.2)):
            r=copy.deepcopy(base);change(r);self.assertTrue(V.traversal_faults(r))
        r=copy.deepcopy(base);r['body']=r['baseline']['body']=r['observed']['body']=2.4
        r['observed'].update(path=[[5,8],[19,8]],arrival=None)
        self.assertEqual(V.traversal_faults(r),[])
        r['observed']['path'].append([20,8]);self.assertTrue(V.traversal_faults(r))

    def test_missing_channels_are_unmeasured(self):
        for key in record():
            r=record();del r[key]
            with self.assertRaises(V.Unmeasured):V.contact_faults(r)

    def test_native_json_and_nested_channels_fail_closed(self):
        class Port:
            def __init__(self,value):self.value=value
            def call(self,*args,**kw):return dict(success=True,result=json.dumps(self.value))
        for value in (None,[],True,{},dict(schema=1,source='native_vine_rooms',errors=[])):
            with self.assertRaises(V.Unmeasured):V.native(Port(value))
        for channel,keys in (('properties',('path','min_growth','damage','free','block')),
                             ('before',('id','grounded','immune','injury','venom','dead')),
                             ('settings',('contact','passability','multiplier','lethal'))):
            for key in keys:
                r=record();del r[channel][key]
                with self.assertRaises(V.Unmeasured):V.contact_faults(r)
        for key in ('min_growth','damage'):
            r=record();r['properties'][key]='bad'
            with self.assertRaises(V.Unmeasured):V.contact_faults(r)

    def test_loaded_bands_do_not_require_impossible_body_fixtures(self):
        for size,want in ((.2,'free'),(.8,'free'),(.80001,'thread'),(1.,'thread'),(1.5,'thread'),(1.50001,'blocked'),(2.4,'blocked')):
            self.assertEqual(V.band(size,.8,1.5,True),want)
        self.assertEqual(V.band(2.4,.8,1.5,False),'free')
        self.assertEqual(V.band(2.4,None,None,True),'free')


class RangeStagingOrder(unittest.TestCase):
    """The vine rooms stand their cast on armed vines. A later stage that reloads drops the bridge session, which puts the
    shipped vine settings back while that stage ticks every map: rehearsal 51b (Steve1, 2026-12-14) saved the range
    with two armed residents downed by their own vines and a young Sleeper woken, so every restore read SITE and the
    vine read could not find its contact plant. No stage may run after the vine rooms are staged."""
    def test_vine_rooms_is_staged_last(self):
        spec=json.loads((Path(__file__).resolve().parents[3]/'design/concepts/LeaningScrub/version/range.json').read_text())
        self.assertEqual(spec['scenes'][-1]['name'],'vine_rooms')


if __name__=='__main__':unittest.main()
