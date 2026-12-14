"""Corrupt native fire/property recordings; fixtures never count as game evidence."""
import copy
import unittest

from selftest_fire_accountability_range import packet


def property_fixture():
    from fire_accountability_range import ARMS
    first=packet();thing=first['native']['thing'];actor=first['native']['actor']
    for state in ('before','after'):first[state].update(tick=50,map='1',traces=[])
    first['after']['acts'][0].update(maker_cell_at_act=[2,0],direct_observers=[dict(observer='3',cell_at_act=[0,1],awake=True,los=True)])
    first['after']['contacts'][0].update(trace=-1,cell=[2,0])
    first['after']['traces']=[dict(act=1,id=1,previous=-1,tick=50,cell=[2,0])]
    f=dict(thing=thing,actor=actor,map='1',bound=10,observers=['3'])
    manifest=dict(ids=dict(actor=actor),fixtures={name:dict(f) for name in ('humanlike_taking','animal_only','no_los')})
    rows=[]
    for name in ARMS:
        p=copy.deepcopy(first)
        if name=='animal_only':p['native']['observers'][0]['humanlike']=False;p['event']['witnesses']=[];p['after']['contacts']=[]
        elif name=='no_los':p['native']['observers'][0]['los_source']=False;p['event']['witnesses']=[];p['after']['contacts']=[]
        elif name=='no_adapter':p['native']['property_enabled']=False;p['event']['witnesses']=None;p['after']=copy.deepcopy(p['before'])
        if name=='swapped_actor_tick':
            controls=[]
            for field,value in (('actor','wrong'),('tick',51)):
                fault=copy.deepcopy(first);fault['event'][field]=value;controls.append(dict(field=field,packet=fault))
            row=dict(name=name,controls=controls)
        elif name=='expired':
            row=dict(name=name,packet=p,later=dict(tick=120,map='1',acts=[],contacts=[],traces=[]),deadline=120)
        elif name=='fire_only_same_actor':
            before=dict(tick=50,map='1',acts=[]);event=dict(id=7,kind='fire',tick=51,bookkeeping_maker=actor,source=[4,4])
            after=dict(tick=51,map='1',acts=[event])
            raw=dict(active=False,overflow=False,frames=[dict(tick=51)],acts=[dict(kind='fire',tick=51,maker=actor,source=[4,4],map='1',maker_present=True)])
            row=dict(name=name,observation=dict(before=before,after=after,raw=raw))
        else:row=dict(name=name,packet=p)
        row['check']=dict(outcome='PASS',worst=0,limit=0,cases=1) # deliberately untrusted labels
        rows.append(row)
    serialization=dict(before=copy.deepcopy(first['after']),after=copy.deepcopy(first['after']),native_before=copy.deepcopy(first['native']),native_after=copy.deepcopy(first['native']))
    return manifest,dict(arms=rows,serialization=serialization,actual_settings=dict(shared_trace_horizon=60))


def maker_fixture():
    """Scripted native channels, with real-clock-shaped movement/call cadence."""
    import json
    from selftest_runtime_observer_collection import witness_fixture
    template=witness_fixture()
    def rename(v):
        if isinstance(v,str):return {'1':'2','2':'1','7':'1'}.get(v,v)
        if isinstance(v,list):return [rename(x) for x in v]
        if isinstance(v,dict):return {k:rename(x) for k,x in v.items()}
        return v
    template=rename(template);herd=['2','4','5'];frames=[];motion=[];calls=[]
    action=template['raw']['acts'][0];action['tick']=59;action['production']['tick']=59
    action['production']['acts'][0]['tick']=59
    action['observers']=[dict(action['observers'][0],observer=pid,cell=[0,i*2]) for i,pid in enumerate(herd)]
    action['production']['contacts']=[dict(template['raw']['frames'][0]['production']['contacts'][0],observer=pid,justified=59) for pid in herd]
    for tick in range(59,201):
        actor=[2+(0 if tick<60 else 1+(tick-60)//13),0]
        h=0 if tick<=60 else min(3,1+(tick-61)//13)
        if tick>=121:h=4+(tick-121)//13
        justified=59 if tick<60 else 60 if tick<120 else 120 if tick<180 else 180
        known=[2,0] if justified==59 else [3,0] if justified==60 else [7,0] if justified==120 else [12,0]
        prod=dict(tick=tick,map='1',acts=[dict(action['production']['acts'][0])],traces=[],contacts=[dict(observer=pid,act=1,trace=-1,identified=True,justified=justified,cell=list(known)) for pid in herd])
        worlds=[dict(observer=pid,cell=[h,i*2],present=True,awake=True,makers=[dict(act=1,maker='1',maker_cell=list(actor),present=True,los=True)],trails=[]) for i,pid in enumerate(herd)]
        frames.append(dict(tick=tick,production=prod,world=worlds))
        pawns=[dict(id='1',cell=actor,alive=True,downed=False,awake=True,wild=False,mental=False,marker=False,kind='Colonist',job='Goto',job_target=[20,0]),
               dict(id='9',cell=[2,2],alive=True,downed=False,awake=True,wild=False,mental=False,marker=False,kind='Colonist',job='Wait',job_target=None)]
        pawns += [dict(id=pid,cell=[h,i*2],alive=True,downed=False,awake=True,wild=True,mental=False,marker=True,kind='RM_Thunderstep',job='Goto' if tick>=60 and (tick<87 or tick>=120) else 'Wait',job_target=list(known) if tick>=60 and (tick<87 or tick>=120) else None) for i,pid in enumerate(herd)]
        motion.append(dict(tick=tick,map='1',pawns=pawns,fires=[]))
        if tick in (60,120,180):
            calls += [dict(event='pursue',tick=tick,observer=pid,returned=True,destination_returned=True,
                           destination=list(known),visible_maker='1',job='Goto',job_target=list(known),game_tick=True,map_tick=True) for pid in herd]
    witness=dict(kind='witness',subjects=','.join(herd),settings=template['settings'],raw=dict(active=False,overflow=False,acts=[action],frames=frames))
    native=dict(schema=1,source='native_fire_observation',map='1',active=False,overflow=False,failure=None,frames=motion,calls=calls)
    saved=dict(tick=140,map='1',production=copy.deepcopy(frames[81]['production']),pawns=copy.deepcopy(motion[81]['pawns']))
    complete=copy.deepcopy(witness)
    witness['raw']['frames']=witness['raw']['frames'][:82]
    native['frames']=native['frames'][:82];native['calls']=[c for c in calls if c['tick']<=140]
    no_event=copy.deepcopy(native)
    for frame in no_event['frames']:
        frame['fires']=[dict(id='Fire'+str(i),cell=[1+i%3,i//3],roofed=False,outdoors=True) for i in range(5)]
    for call in no_event['calls']:call.update(returned=False,destination_returned=False,destination=None,visible_maker=None)
    quiet=copy.deepcopy(witness);quiet['raw']['acts']=[]
    for frame in quiet['raw']['frames']:
        frame['production'].update(acts=[],traces=[],contacts=[])
        for world in frame['world']:world.update(makers=[],trails=[])
    # A later genuine native call demonstrates resumed pursuit on the original
    # saved actor; the serialization comparison itself retains exact ages.
    after=copy.deepcopy(native);after['frames']=copy.deepcopy(motion[82:]);after['calls']=[dict(c) for c in calls if c['tick']>140]
    manifest=dict(actor='1',innocent='9',stampers=herd,map='1',kind='RM_Thunderstep')
    result=dict(direct=dict(witness=witness,motion=native),reload=dict(before=saved,after=copy.deepcopy(saved),motion=after,witness=complete),
                no_event=dict(witness=quiet,motion=no_event))
    return manifest,result


def bias_fixture():
    m,_=maker_fixture();m['beds']=[dict(cell=[106+7*(i%4),164+7*(i//4)],grass_ids=['g'+str(i*9+j) for j in range(9)]) for i in range(16)]
    rows=[]
    for r in range(4):
        arms={}
        for arm in ('on','off'):
            calls=[];selected={};centers={}
            for i,bed in enumerate(m['beds']):
                down=(r*16+i)<(60 if arm=='on' else 24);x,z=bed['cell'];target=[x+1,z] if down else [x,z+1]
                fire=str(100+r*16+i);centers[fire]=i
                call=dict(event='spread',tick=1,fire=fire,cell=[x,z],native_body=arm=='off',game_tick=True,rand_before='123',rand_after='456',candidates=[dict(cell=target,chance=.5)],starts=[dict(cell=target,returned=True,instigator=None)])
                calls.append(call);selected[i]=dict(call=copy.deepcopy(call),ignition=copy.deepcopy(call['starts'][0]))
            arms[arm]=dict(native=dict(schema=1,source='native_fire_observation',map='1',active=False,overflow=False,failure=None,frames=[dict(tick=1,map='1',pawns=[],fires=[])],calls=calls),first_neighbours=selected,original_centers=centers,replay_open=dict(rec='open',rand=str(r+1)),weather=dict(schema=1,map=1,wind=[1.,0.]),actual_enabled=arm=='on')
        rows.append(dict(index=r,rand=str(r+1),arms=arms))
    return m,dict(rounds=rows,seeds=['1','2','3','4'],actual_bias=.8)


def stamping_fixture():
    m,data=maker_fixture();m.update(source='HandTailoringBench77',source_numeric='77',blaze=[0,0,4,2],roofed=[30,30,3,2],subthreshold=[60,60,2,2],overlay='Campfire8')
    positive=copy.deepcopy(data['no_event']);p=positive['motion'];p['frames']=p['frames'][:3]
    for i,f in enumerate(p['frames']):
        for pawn in f['pawns']:
            if pawn['id'] in m['stampers']:pawn.update(cell=[-18+i,pawn['cell'][1]],job='Goto',job_target=[1,0])
    p['frames'][-1]['fires']=p['frames'][-1]['fires'][1:]
    p['calls']=[dict(event='stomp',tick=61,observer='2',fire='Fire0',cell=[1,0],destroyed=True,before=[dict(id='77',hp=100)],after=[dict(id='77',hp=88)],game_tick=True,map_tick=True)]
    controls={}
    for name in ('roofed','subthreshold','disabled','overlay'):
        r=copy.deepcopy(positive);r['motion']['calls']=[]
        for f in r['motion']['frames']:
            for pawn in f['pawns']:
                if pawn['id'] in m['stampers']:pawn.update(job='Wait',job_target=None)
            if name=='roofed':
                for fire in f['fires']:fire.update(roofed=True,outdoors=False,cell=[30,30])
            elif name=='subthreshold':
                f['fires']=f['fires'][:4]
                for i,fire in enumerate(f['fires']):fire['cell']=[60+i%2,60+i//2]
            elif name=='overlay':f['fires']=[]
        if name=='roofed':r['motion']['frames'][-1]['fires']=copy.deepcopy(r['motion']['frames'][0]['fires'])
        r.update(fuel_before=dict(thing=m['overlay'],hasFuel=True,fuelAfter=20.),fuel_after=dict(thing=m['overlay'],hasFuel=True,fuelAfter=19.8))
        controls[name]=r
    return m,positive,controls


class PropertyConsumer(unittest.TestCase):
    def test_maker_uses_native_jobs_receipts_and_reload_without_positive_labels(self):
        from fire_family_protocol import maker_offences
        manifest,data=maker_fixture();self.assertEqual(maker_offences(data,manifest),dict(staged=[],direct=[],reload=[],no_event=[]))
        for name in ('innocent','forgot','no_event','base_missing','native_missing','not_resumed'):
            m,r=copy.deepcopy(manifest),copy.deepcopy(data)
            if name=='innocent':r['direct']['motion']['calls'][0]['job_target']=[2,2]
            elif name=='forgot':r['reload']['after']['production']['contacts']=[]
            elif name=='no_event':r['no_event']['motion']['calls'][0]['returned']=True
            elif name=='base_missing':
                for frame in r['direct']['motion']['frames']:
                    for pawn in frame['pawns']:
                        if pawn['id'] in m['stampers']:pawn['marker']=False
            elif name=='native_missing':r['direct']['witness']['raw']['acts']=[]
            else:r['reload']['motion']['calls']=[]
            check=maker_offences(r,m)
            self.assertTrue(any(check.values()),name)
    def test_scene_maker_requires_saved_native_context_and_reads_all_seven_arms(self):
        import selftest_leaningscrub as main
        from modcheck import TestContext
        fixture,property_data=property_fixture();manifest,maker=maker_fixture()
        for fault in (None,'property','maker','missing'):
            t=TestContext(main.Fake(),anchor=(100,100))
            if fault!='missing':
                t.fire_family=dict(manifest=dict(maker=manifest,property=fixture),maker=copy.deepcopy(maker),property=copy.deepcopy(property_data))
                if fault=='property':t.fire_family['property']['arms'][-1]['observation']['after']['acts'][0]['kind']='taking'
                if fault=='maker':t.fire_family['maker']['reload']['after']['production']['contacts']=[]
            main.V.scene_maker(t)
            rows={c.name:c.verdict for c in t.components}
            if fault is None:self.assertTrue(rows and all(v=='PASS' for v in rows.values()),rows)
            elif fault=='property':self.assertEqual(rows['maker_shared_evidence_store'],'FAIL')
            elif fault=='maker':self.assertEqual(rows['maker_pursuit_survives_reload'],'FAIL')
            else:self.assertTrue(rows and all(v!='PASS' for v in rows.values()),rows)
    def test_property_roundtrip_intercepts_actual_take_and_never_replaces_receipt(self):
        import fire_family_range as family
        fixture,data=property_fixture();actual=data['arms'][0]['packet'];events=[]
        class Session:
            id='fire.family.protocol'
            def _look(self,tool,**args):
                events.append((tool,args))
                if tool=='jawa/static_call' and args['method']=='Take':return dict(success=True,result=copy.deepcopy(actual))
                if tool=='jawa/static_call' and args['method']=='Snapshot':return dict(success=True,result=dict(ok=True,native=copy.deepcopy(actual['native']),store=copy.deepcopy(actual['after'])))
                raise AssertionError((tool,args))
        from unittest.mock import patch
        with patch.object(family.C.Port,'save',side_effect=lambda s:events.append(('save',s)) or 'sha'),patch.object(family.C.Port,'reload',side_effect=lambda s:events.append(('load',s))):
            port=family.PropertyPort(Session(),[0,0,192,192],fixture)
            result=port.call('jawa/static_call',type=family.P.PROPERTY,method='Take',args=family.P.argument(fixture['fixtures']['humanlike_taking']))
        self.assertEqual(result['result'],actual)
        self.assertEqual([e[0] for e in events],['jawa/static_call','jawa/static_call','save','load','jawa/static_call'])
        self.assertEqual(port.serialization['before'],actual['after'])
        self.assertEqual(port.serialization['before'],port.serialization['after'])
    def test_saved_family_stage_and_read_have_no_destructive_read_fallback(self):
        import fire_family_range as family
        class Forbidden:
            def stage(self,*a,**k):raise AssertionError('read must not stage')
            def _look(self,*a,**k):raise AssertionError('missing saved identities refuse before bridge')
        with self.assertRaises(ValueError):family.read(Forbidden(),dict())
    def test_shared_native_capture_keeps_spread_and_stomp_beside_pursuit(self):
        from fire_family_protocol import maker_offences
        m,data=maker_fixture()
        for key in ('direct','reload','no_event'):
            data[key]['motion']['calls'].append(dict(event='spread',tick=130,fire='17',game_tick=True))
            data[key]['motion']['calls'].append(dict(event='stomp',tick=120,observer='2',fire='17',game_tick=True,map_tick=True))
        self.assertFalse(any(maker_offences(data,m).values()))
    def test_bias_rechecks_actual_native_ignitions_and_all_original_beds(self):
        from fire_family_protocol import bias_offences
        m,data=bias_fixture();self.assertEqual(bias_offences(data,m),[])
        for fault in ('no_ignition','no_native_call','off_still_biased','no_lift','wrong_source','same_rng','unacknowledged_rng','dropped_frame'):
            r=copy.deepcopy(data)
            for round_ in r['rounds']:
                for arm,v in round_['arms'].items():
                    for row in v['first_neighbours'].values():
                        if fault=='no_ignition':row['ignition']['returned']=False
                        if fault=='no_native_call':v['native']['calls']=[]
                        if fault in ('off_still_biased','no_lift') and arm==('off' if fault=='off_still_biased' else 'on'):
                            target=[row['call']['cell'][0]+1,row['call']['cell'][1]] if fault=='off_still_biased' else [row['call']['cell'][0],row['call']['cell'][1]+1]
                            old=copy.deepcopy(row['call']);row['call']['starts'][0]['cell']=target;row['call']['candidates'][0]['cell']=target;row['ignition']['cell']=target
                            v['native']['calls'][v['native']['calls'].index(old)]=copy.deepcopy(row['call'])
                        if fault=='wrong_source':row['call']['cell']=[0,0]
                    if fault=='unacknowledged_rng':v['replay_open']['rand']='99'
                    if fault=='dropped_frame':v['native']['frames']=[]
            if fault=='same_rng':r['seeds']=['1']*4
            self.assertTrue(bias_offences(r,m),fault)
    def test_bias_rejects_later_ignition_selected_over_first(self):
        from fire_family_protocol import bias_offences
        m, data = bias_fixture()
        arm = data['rounds'][0]['arms']['on']
        native = arm['native']
        native['frames'].insert(0, dict(native['frames'][0], tick=0))
        earlier = copy.deepcopy(native['calls'][0])
        x, z = earlier['cell']
        earlier['tick'] = 0
        earlier['starts'][0]['cell'] = [x, z + 1]
        earlier['candidates'][0]['cell'] = [x, z + 1]
        native['calls'].insert(0, earlier)

        self.assertTrue(bias_offences(data, m))
        arm['first_neighbours'][0] = dict(call=earlier, ignition=earlier['starts'][0])
        self.assertEqual(bias_offences(data, m), [])

    def test_stamping_reads_native_approach_stomp_source_damage_and_controls(self):
        from fire_family_protocol import stamping_offences
        m,positive,controls=stamping_fixture();self.assertEqual(stamping_offences(positive,controls,m),[])
        for fault in ('no_stomp','no_damage','teleport','no_approach','roof_ignored','off_ignored','no_overlay_burn','missing_control'):
            p,c=copy.deepcopy(positive),copy.deepcopy(controls)
            if fault=='no_stomp':p['motion']['calls']=[]
            elif fault=='no_damage':p['motion']['calls'][0]['after'][0]['hp']=100
            elif fault=='teleport':p['motion']['frames'][1]['pawns'][-1]['cell']=[1,0]
            elif fault=='no_approach':
                for f in p['motion']['frames']:
                    for pawn in f['pawns']:pawn['job']='Wait'
            elif fault in ('roof_ignored','off_ignored'):c['roofed' if fault=='roof_ignored' else 'disabled']['motion']['calls']=copy.deepcopy(p['motion']['calls'])
            elif fault=='no_overlay_burn':c['overlay']['fuel_after']['fuelAfter']=20.
            else:c.pop('subthreshold')
            self.assertTrue(stamping_offences(p,c,m),fault)
    def test_stage_prepares_geometry_before_cast_and_reads_original_native_ids(self):
        import fire_family_range as family
        from types import SimpleNamespace
        from unittest.mock import patch
        property_manifest,_=property_fixture();property_manifest.update(map='1',ids=dict(actor='1',observer='3',owner='4',animal='5',blocked='6'))
        class Session:
            id='fire.stage.protocol'
            def __init__(self):self.events=[];self.serial=100;self.objects={};self.cast=False;self.walls=set();self.grass=set();self.plant_requests=[]
            def stage(self,**args):
                self.events.append(('stage',args));made={}
                for key,spec in args.get('things',{}).items():
                    if spec['thing']=='Wall':
                        self_assert(not self.cast,'walls must precede actual actors')
                        pts=spec['at'];self.walls.update(pts if isinstance(pts,list) and pts and isinstance(pts[0],tuple) else [pts])
                for key,spec in dict(args.get('things',{}),**args.get('cast',{})).items():
                    points=spec['at'];many=isinstance(points,list) and points and isinstance(points[0],tuple)
                    rows=[]
                    for at in points if many else [points]:
                        self.serial+=1;tid='T'+str(self.serial);self.objects[tid]=(self.serial,spec.get('kind',spec.get('thing')));rows.append(SimpleNamespace(id=tid,state='ok'))
                    made[key]=rows if many else rows[0]
                if args.get('cast'):self.cast=True
                return made
            def _look(self,tool,**args):
                self.events.append((tool,args));out=dict(success=True)
                if tool=='jawa/thing_refuel':out.update(capacity=20,hasFuel=True,fuelAfter=20)
                elif tool=='jawa/get_pawns_batch':out['rows']=[dict(ok=True,pawn=dict(thingId=pid,thingIdNumber=self.objects[pid][0])) for pid in args['pawns'].split(',')]
                elif tool=='jawa/list_pawns':out['pawns']=[dict(id=str(i)) for i in range(9)]
                elif tool=='jawa/set_plants':
                    for op in args['ops'].split(';'):
                        kind,coords=op.split(':');px,pz,pw,ph=map(int,coords.split(','))
                        for gx in range(px,px+pw):
                            for gz in range(pz,pz+ph):
                                self.plant_requests.append((gx,gz))
                                if kind=='Plant_Grass' and (gx,gz) not in self.walls:self.grass.add((gx,gz))
                elif tool=='jawa/list_things':
                    x,z,w,h=map(int,args['rect'].split(','))
                    out['things']=[dict(id='G'+str(px)+'_'+str(pz)) for px in range(x,x+w) for pz in range(z,z+h) if (px,pz) in self.grass]
                elif tool=='jawa/thing_read':out.update(truncated=False,rows=[dict(id=args['thingIds'],values=dict(thingIDNumber=str(self.objects[args['thingIds']][0])))])
                elif tool=='jawa/static_call':
                    self_assert(args['method']=='Snapshot','stage never calls a production verdict/driver')
                    numbers=args['args'].split(',');herd=numbers[:3]
                    out['result']=dict(pawns=[dict(id=i,kind='RM_Thunderstep' if i in herd else 'Colonist',marker=i in herd,wild=i in herd,awake=True,alive=True) for i in numbers])
                else:self_assert(tool in ('jawa/pawn_need','jawa/pen_pin','jawa/set_draft','jawa/set_roof_batch','jawa/map_commit'),tool)
                return out
        self_assert=self.assertTrue
        session=Session()
        def property_stage(s,b):s.events.append(('property_stage',b));s.cast=True;return property_manifest
        with patch.object(family.P,'stage',side_effect=property_stage):result=family.stage(session,dict(name='fire',rect=[0,0,192,192]))
        m=result['manifest'];self.assertEqual(len(m['maker']['stampers']),3);self.assertEqual(len(m['maker']['beds']),16)
        self.assertTrue(all(len(b['grass_ids'])==9 for b in m['maker']['beds']))
        self.assertTrue(all(f['bound']==9 for f in m['property']['fixtures'].values()))
        self.assertTrue(m['maker']['source_numeric'].isdigit())
        self.assertFalse(set(session.plant_requests)&session.walls,'set_plants requested grass on staged Wall cells')
        for key in ('subthreshold','blaze','roofed'):
            rx,rz,rw,rh=m['maker'][key]
            cells={(cx,cz) for cx in range(rx,rx+rw) for cz in range(rz,rz+rh)}
            self.assertFalse(cells&session.walls,key+' overlaps staged Wall cells')
        for bed in m['maker']['beds']:
            bx,bz=bed['cell']
            cells={(cx,cz) for cx in range(bx-1,bx+2) for cz in range(bz-1,bz+2)}
            self.assertFalse(cells&session.walls,'bed overlaps staged Wall cells')
    def test_joint_capture_refuses_existing_taps_and_stops_own_on_cancel(self):
        import fire_family_range as family
        from unittest.mock import patch
        m,_=maker_fixture();m['rect']=[0,0,192,192]
        class Session:
            id='fire.capture.protocol'
            def __init__(self,busy=False):self.calls=[];self.busy=busy
            def _look(self,tool,**args):
                self.calls.append(args['method'])
                if args['method'] in ('Read','ReadWitness'):return dict(success=True,result=dict(active=self.busy))
                return dict(success=True,result=dict(active=args['method']=='Begin'))
        session=Session(True)
        with self.assertRaises(ValueError):
            with family.Port(session,m).capture():pass
        self.assertNotIn('Stop',session.calls)
        session=Session()
        with patch.object(family,'capture_start',side_effect=KeyboardInterrupt('cancel after native begin')):
            with self.assertRaises(KeyboardInterrupt):
                with family.Port(session,m).capture():pass
        self.assertEqual(session.calls[-2:],['Stop','StopWitness'])
    def test_whole_reader_keeps_original_cancellation_when_baseline_restore_fails(self):
        import fire_family_range as family
        from unittest.mock import patch
        import contextlib
        m,_=maker_fixture();m['rect']=[0,0,192,192];prop,_=property_fixture()
        class Session:id='fire.restore.protocol'
        class Port:
            def __init__(self,*a):pass
            def get(self,*a):return 60
            def save(self,*a):return 'actual_sha'
            def reload(self,*a):raise ValueError('baseline restore failed')
            @contextlib.contextmanager
            def setting(self,*a):yield
        with patch.object(family,'Port',Port),patch.object(family.P,'run',side_effect=KeyboardInterrupt('native cancellation')):
            with self.assertRaises(KeyboardInterrupt) as caught:family.read(Session(),dict(manifest=dict(maker=m,property=prop)))
        self.assertTrue(any('baseline restore failed' in n for n in caught.exception.__notes__))
    def test_actual_adjacent_melee_attempt_does_not_need_an_attack_job(self):
        from fire_family_protocol import maker_offences
        m,data=maker_fixture();row=data['direct'];call=row['motion']['calls'][0]
        call.update(job='Wait',job_target=None,melee=dict(target='1',returned=False,attacker_cell=[2,0],target_cell=[3,0]))
        for tick,cell in ((59,[1,0]),(60,[2,0])):
            for frame in row['motion']['frames']:
                if frame['tick']==tick:
                    next(p for p in frame['pawns'] if p['id']=='2')['cell']=cell
            for frame in row['witness']['raw']['frames']:
                if frame['tick']==tick:next(p for p in frame['world'] if p['observer']=='2')['cell']=cell
        row['witness']['raw']['acts'][0]['observers'][0]['cell']=[1,0]
        self.assertFalse(any(maker_offences(data,m).values()))
        for fault in ('innocent','remote','unseen'):
            damaged=copy.deepcopy(data);c=damaged['direct']['motion']['calls'][0]
            if fault=='innocent':c['melee']['target']='9'
            elif fault=='remote':c['melee']['attacker_cell']=[0,0]
            else:c['visible_maker']=None
            self.assertTrue(any(maker_offences(damaged,m).values()),fault)
    def test_native_seven_arms_are_rechecked_without_trusting_pass_labels(self):
        from fire_family_protocol import property_offences
        fixture,result=property_fixture();self.assertEqual(property_offences(result,fixture),[])
        for name in ('humanlike_taking','animal_only','no_los','no_adapter','expired','fire_only_same_actor','swapped_actor_tick'):
            with self.subTest(arm=name):
                bad=copy.deepcopy(result);row=next(r for r in bad['arms'] if r['name']==name)
                if name=='fire_only_same_actor':row['observation']['after']['acts'][0]['kind']='taking'
                elif name=='swapped_actor_tick':row['controls'][0]['packet']=copy.deepcopy(result['arms'][0]['packet'])
                elif name=='expired':row['later']['acts']=copy.deepcopy(row['packet']['after']['acts'])
                elif name=='humanlike_taking':row['packet']['event']['actor']='wrong'
                elif name=='animal_only':row['packet']['event']['witnesses']=['3']
                elif name=='no_los':row['packet']['event']['witnesses']=['3']
                else:row['packet']['native']['property_enabled']=True
                self.assertTrue(property_offences(bad,fixture),name)
    def test_missing_original_or_current_schema_roundtrip_never_passes(self):
        from fire_family_protocol import property_offences
        fixture,result=property_fixture()
        for mutate in ('missing_arm','missing_packet','original_actor','original_thing','clock','lost_store','native_geometry','one_word'):
            with self.subTest(mutation=mutate):
                f,r=copy.deepcopy(fixture),copy.deepcopy(result)
                if mutate=='missing_arm':r['arms'].pop()
                elif mutate=='missing_packet':r['arms'][0].pop('packet')
                elif mutate=='original_actor':f['ids']['actor']='substituted'
                elif mutate=='original_thing':f['fixtures']['humanlike_taking']['thing']='different'
                elif mutate=='clock':r['serialization']['native_after']['tick']+=1
                elif mutate=='lost_store':r['serialization']['after']['acts']=[]
                elif mutate=='native_geometry':
                    r['serialization']['native_before']['source']=[99,99];r['serialization']['native_after']['source']=[99,99]
                else:r={'arms':{name:'PASS' for name in ('humanlike_taking','animal_only')}}
                self.assertTrue(property_offences(r,f),mutate)


def t_saved_native_maker_context():
    t=PropertyConsumer()
    t.test_maker_uses_native_jobs_receipts_and_reload_without_positive_labels()
    t.test_scene_maker_requires_saved_native_context_and_reads_all_seven_arms()
    t.test_saved_family_stage_and_read_have_no_destructive_read_fallback()
    t.test_shared_native_capture_keeps_spread_and_stomp_beside_pursuit()
    t.test_actual_adjacent_melee_attempt_does_not_need_an_attack_job()


def t_shared_property_consumer():
    t=PropertyConsumer()
    t.test_native_seven_arms_are_rechecked_without_trusting_pass_labels()
    t.test_missing_original_or_current_schema_roundtrip_never_passes()
    t.test_property_roundtrip_intercepts_actual_take_and_never_replaces_receipt()


def t_native_bias_and_stamping():
    t=PropertyConsumer()
    t.test_bias_rechecks_actual_native_ignitions_and_all_original_beds()
    t.test_bias_rejects_later_ignition_selected_over_first()
    t.test_stamping_reads_native_approach_stomp_source_damage_and_controls()


def t_stage_once_restore_exactly():
    t=PropertyConsumer()
    t.test_stage_prepares_geometry_before_cast_and_reads_original_native_ids()
    t.test_joint_capture_refuses_existing_taps_and_stops_own_on_cancel()
    t.test_whole_reader_keeps_original_cancellation_when_baseline_restore_fails()


def t_stamping_herd_is_cast_wild():
    """Steve1, 2026-12-13: the scene library's cast faction defaults to 'player'; the herd came out tame (wild False) and
    the stage stopped 'herd not marker-bound/available'. The stampers are cast with faction 'none'."""
    import ast
    src=open(__file__.replace('selftest_fire_family_range.py','fire_family_range.py')).read()
    found=False
    for node in ast.walk(ast.parse(src)):
        if isinstance(node,ast.keyword) and node.arg=='fire_herd' and isinstance(node.value,ast.Call):
            kw={k.arg:k.value for k in node.value.keywords};found=True
            assert isinstance(kw.get('faction'),ast.Constant) and kw['faction'].value=='none','fire_herd faction: '+(ast.unparse(kw['faction']) if 'faction' in kw else 'default player')
    assert found,'fire_herd cast not found'


class LateObserver(unittest.TestCase):
    """PF_GS_WITNESS_IDENTITY_WITHOUT_CONTACT: the late observer arm. normalize_witness is replaced by a recording of its
    two answers (it raises on an identity taken off the trace); the arm's own geometry and verdict are what is tested."""
    def row(self,events):
        frames=[dict(tick=t,pawns=[dict(id='9',cell=[100,185]),dict(id='2',cell=[123,183])]) for t in (10,11,12)]
        return dict(observer='2',motion=dict(frames=frames),witness=dict(settings=dict(trail_range=4.)),events=events)
    def offences(self,row,answer):
        import collect_runtime_observers as C
        from fire_family_protocol import late_offences
        old=C.normalize_witness
        def fake(packet):
            if isinstance(answer,Exception):raise answer
            return answer
        C.normalize_witness=fake
        try:return late_offences(row,dict(actor='9'))
        finally:C.normalize_witness=old
    def test_late_identity_off_the_trace_fails(self):
        bad,unread=self.offences(self.row([]),ValueError('identified without physical contact'))
        self.assertTrue(bad);self.assertEqual(unread,[])
    def test_late_follow_off_the_trace_without_identity_passes(self):
        follow=dict(observer='2',kind='follow',tick=11,trace=dict(cell=[104,185]))   # maker 4 cells from the trace, 3.6 from the observer? no: see row
        row=self.row([follow]);row['motion']['frames'][1]['pawns'][0]['cell']=[121,185]
        bad,unread=self.offences(row,dict(outcome='PASS',events=[follow],faults=[]))
        self.assertEqual((bad,unread),([],[]))
    def test_late_arm_without_an_off_trace_follow_is_unmeasured(self):
        on_trace=dict(observer='2',kind='follow',tick=11,trace=dict(cell=[121,184]))
        row=self.row([on_trace]);row['motion']['frames'][1]['pawns'][0]['cell']=[121,185]
        for events in ([],[on_trace]):
            bad,unread=self.offences(row,dict(outcome='PASS',events=events,faults=[]))
            self.assertEqual(bad,[]);self.assertTrue(unread)
        bad,unread=self.offences(row,ValueError('witness capture incomplete'))
        self.assertEqual(bad,[]);self.assertTrue(unread)
    def test_late_cells_stand_beyond_the_herd_witness_radius(self):
        import math,fire_family_range as F
        beds=[dict(cell=[106+7*(i%4),164+7*(i//4)]) for i in range(16)]
        cells=F.late_cells(dict(beds=beds))
        self.assertEqual(cells['source'],[126,185]);self.assertLessEqual(math.dist(cells['light'],cells['source']),1)
        self.assertLessEqual(math.dist(cells['approach'],cells['source']),4);self.assertLessEqual(math.dist(cells['approach'],cells['rest']),4)
        self.assertGreater(math.dist(cells['rest'],cells['source']),1)
        for i in range(3):self.assertGreater(math.dist((115,117+4*i),cells['source']),24)
    def test_readings_put_the_late_arm_on_the_maker_bars_only(self):
        import saved_range as S,fire_family_protocol as FP
        old=(FP.maker_offences,FP.property_offences,FP.bias_offences,FP.stamping_offences)
        e=dict(manifest=dict(maker={},property={}),maker=dict(no_event={}),property={},bias={},stamping={})
        try:
            FP.property_offences=FP.bias_offences=FP.stamping_offences=lambda *a:[]
            for late,unread,want in ((['identity off the trace'],[],'FAIL'),([],['no chance'],'UNMEASURED'),([],[],'PASS')):
                FP.maker_offences=lambda *a,late=late,unread=unread:dict(staged=[],direct=[],reload=[],no_event=[],late=late,late_unmeasured=unread)
                out=S.fire_readings(dict(evidence=e))
                self.assertEqual(out['maker']['value'],want);self.assertEqual(out['fire_bias']['value'],'PASS')
        finally:FP.maker_offences,FP.property_offences,FP.bias_offences,FP.stamping_offences=old


def t_late_observer_arm():
    for name in ('test_late_identity_off_the_trace_fails','test_late_follow_off_the_trace_without_identity_passes',
                 'test_late_arm_without_an_off_trace_follow_is_unmeasured','test_late_cells_stand_beyond_the_herd_witness_radius',
                 'test_readings_put_the_late_arm_on_the_maker_bars_only'):
        getattr(LateObserver(name),name)()


def main():
    try:
        for test in (t_saved_native_maker_context,t_shared_property_consumer,t_native_bias_and_stamping,t_stage_once_restore_exactly,t_stamping_herd_is_cast_wild,t_late_observer_arm):test()
    except Exception:
        import traceback
        traceback.print_exc()
        print('fire family protocol worst=1 false accepts/refusals limit=0 cases=13')
        return 1
    print('fire family protocol worst=0 false accepts/refusals limit=0 cases=13')
    return 0


if __name__=='__main__':raise SystemExit(main())
