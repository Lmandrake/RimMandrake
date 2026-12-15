"""Offline protocol challenges; no fixture is live acceptance."""
import copy
import importlib
import unittest

class Sweetline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.M=importlib.import_module('sweetline_range')
    def test_native_capture_schema_keeps_independent_base(self):
        frame=dict(schema=1,source='native_sweetline',tick=10,map=7,tile=23,size=[250,250],biome='RM_LeaningScrub',install_errors=[],flight_capable=[],
            base=dict(tick=10,map=7,objects=[]),objects=[],generation=['{"native":true,"map":7}'])
        self.assertIs(self.M.packet(frame)['base'],frame['base'])
        for key,value in [('source','copy'),('map',8),('tick',11),('install_errors',['missing']),('flight_capable',['flyer'])]:
            bad=copy.deepcopy(frame);bad[key]=value
            with self.assertRaises(self.M.G.Unmeasured):self.M.packet(bad,7)
    def test_healing_normalizer_does_not_invent_removed_immunity(self):
        event=dict(tick=100,actor='original',native=True,source='RM_HediffSweetlineHealing.TickInterval',count=1,rate=.01,
            before=[dict(id='disease',**{'def':'GutWorms'},severity=.005,minimum=0,immunity=.2)],
            after=[dict(id='disease',**{'def':'GutWorms'},severity=0,present=False,immunity=.2)])
        value=self.M.pulse_rows(event)[0];self.assertTrue(value['removed']);self.assertEqual(value['immunity_after'],.2)
        for key,value in [('native',False),('source','debug'),('actor','')]:
            bad=copy.deepcopy(event);bad[key]=value
            with self.assertRaises(self.M.G.Unmeasured):self.M.pulse_rows(bad)
        bad=copy.deepcopy(event);del bad['after'][0]['immunity']
        with self.assertRaises(self.M.G.Unmeasured):self.M.pulse_rows(bad)
    def test_nonhome_camp_is_held_by_one_drafted_sealed_colonist(self):
        # Vanilla removes a Camp with no free colonist within ~900 ticks (Steve1 2026-12-13: a drafted colonist held one,
        # a player hare did not, the empty control went); the nonhome trace arm reads that map in the visit.
        class FakePort:
            def __init__(s,spawn_ok=True):s.calls=[];s.spawn_ok=spawn_ok
            def call(s,tool,**a):
                s.calls.append((tool,a))
                if tool=='jawa/spawn_pawn':
                    return dict(success=s.spawn_ok,spawnedCount=1 if s.spawn_ok else 0,pawns=[dict(id='Keeper1',x=a['x'],z=a['z'])] if s.spawn_ok else [])
                if tool=='jawa/set_pawn_backstory':return dict(success=True,disabledWorkTypes=[])   # the fixed cast's read-back
                return dict(success=True)
        frame=dict(size=[250,250],trees=[dict(id='t1',cell=[10,12]),dict(id='t2',cell=[30,230])])
        port=FakePort();held=self.M._hold_nonhome(port,frame,dict(trees=[dict(id='t1'),dict(id='t2')]))
        self.assertEqual(held['keeper'],'Keeper1');self.assertEqual(held['cell'],[243,6])
        tools=[t for t,_ in port.calls]
        self.assertEqual(tools[0],'jawa/spawn_pawn');self.assertEqual(port.calls[0][1]['kindDef'],'Colonist');self.assertEqual(port.calls[0][1]['faction'],'Player')
        walls=[a for t,a in port.calls if t=='jawa/build_batch'];self.assertEqual(len(walls),1);self.assertEqual(len(walls[0]['ops'].split(';')),8)
        x,z=held['cell']
        expected={f'Wall:{x+dx},{z+dz}' for dx in (-1,0,1) for dz in (-1,0,1) if (dx,dz)!=(0,0)}
        self.assertEqual(set(walls[0]['ops'].split(';')),expected)
        self.assertIn(('jawa/set_draft',dict(pawnId='Keeper1',drafted=True)),port.calls)
        self.assertIn('jawa/set_pawn_backstory',tools)   # the keeper is the fixed cast (scene_cast), never a random colonist
        with self.assertRaises(self.M.G.Unmeasured):self.M._hold_nonhome(FakePort(spawn_ok=False),frame,dict(trees=[dict(id='t1')]))
    def test_generation_record_requires_native_originals(self):
        row=dict(native=True,map=7,tile=23,preexisting=[],trees=[dict(id='tree',name='Original')],fits_tested=4,fits_accepted=1,settings=dict(sweetlineTreeMapChance=1.,sweetlineStationsEnabled=True,modEnabled=True))
        self.assertEqual(self.M.generation_record([row],7)['trees'][0]['id'],'tree')
        for rows in ([],[row,row],[dict(row,native=False)],[dict(row,map=8)],[dict(row,preexisting=['staged'])]):
            with self.assertRaises(self.M.G.Unmeasured):self.M.generation_record(rows,7)
    def test_shipped_partial_coat_crosses_real_float_boundary(self):
        prior=self.M.partial_coat(.8,1/(15*60000))
        self.assertLess(prior,self.M._f32(.8));self.assertGreaterEqual(self.M._f32(prior+self.M._f32(1/(15*60000))),self.M._f32(.8))
        for ready,step in ((0,0),(1.,-1),(.8,float('nan'))):
            with self.assertRaises(self.M.G.Unmeasured):self.M.partial_coat(ready,step)
    def test_harvest_base_uses_actual_native_post_skill_quantity(self):
        events=[dict(kind='sweetline_base_yield',native=True,worker='worker',tree='tree',tick=100,amount=5),
            dict(kind='sweetline_base_placement',native=True,worker='worker',tree='tree',tick=100,raw_roll=5,amount=7)]
        self.assertEqual(self.M.harvest_base(events,'worker','tree',90,True),7)
        for change in ({'native':False},{'worker':'foreign'},{'raw_roll':6},{'amount':-1}):
            bad=copy.deepcopy(events);bad[1].update(change)
            with self.assertRaises(self.M.G.Unmeasured):self.M.harvest_base(bad,'worker','tree',90,True)
        with self.assertRaises(self.M.G.Unmeasured):self.M.harvest_base(events,'worker','tree',90,False)
        self.assertEqual(self.M.harvest_base([],'worker','tree',90,False),0)
        self.assertEqual(self.M.harvest_base([dict(events[0],amount=0)],'worker','tree',90,True),0)
    def test_pickup_is_not_delivery_or_clearance(self):
        frame=dict(trees=[dict(id='tree',cell=[0,0],wool_def='felt')],ground=[],base=dict(objects=[dict(id='worker',present=True,job='HaulToCell')]))
        self.assertFalse(self.M.haul_arrived(frame,'worker','tree','item',[10,10],0,5))
        frame['base']['objects'][0]['job']='Wait';frame['ground']=[dict(id='merged',**{'def':'felt'},cell=[10,10],count=5)]
        self.assertTrue(self.M.haul_arrived(frame,'worker','tree','item',[10,10],0,5))
        frame['ground'][0]['count']=4;self.assertFalse(self.M.haul_arrived(frame,'worker','tree','item',[10,10],0,5))
    def test_capture_cleanup_uses_each_original_map(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        maps=[];closed=[]
        class Port:
            s=SimpleNamespace(_sweet_common_map=7,_sweet_economy_map=9)
            def call(self,tool,**args):maps.append(args['mapId']);return {}
        port=Port()
        with patch.object(self.M.COMMON,'edge',side_effect=lambda p,m:closed.append(('common',maps[-1])) or {}),patch.object(self.M.ECONOMY,'read',side_effect=lambda c,m:closed.append(('economy',maps[-1])) or {}):
            self.M.close_captures(port)
        self.assertEqual(closed,[('common',7),('economy',9)])
        self.assertFalse(hasattr(port.s,'_sweet_common_map'));self.assertFalse(hasattr(port.s,'_sweet_economy_map'))
    def test_failed_capture_stop_stays_tracked_and_other_channel_closes(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        maps=[]
        class Port:
            s=SimpleNamespace(_sweet_common_map=7,_sweet_economy_map=9)
            def call(self,tool,**args):maps.append(args['mapId']);return {}
        port=Port()
        with patch.object(self.M.COMMON,'edge',side_effect=RuntimeError('native stop unavailable')),patch.object(self.M.ECONOMY,'read',return_value={}):
            with self.assertRaises(self.M.G.Unmeasured):self.M.close_captures(port)
        self.assertEqual(maps,[7,9]);self.assertEqual(port.s._sweet_common_map,7)
        self.assertFalse(hasattr(port.s,'_sweet_economy_map'))
    def test_empty_loaded_disease_manifest_refuses_before_stage_writes(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        port=SimpleNamespace(native=lambda:dict(map=7,manifest=[]))
        with patch.object(self.M,'Port',return_value=port),patch.object(self.M.E,'_shell') as shell:
            with self.assertRaises(self.M.G.Unmeasured):self.M.stage(SimpleNamespace(game='offline'),dict(name='sweet',rect=[0,0,224,224]))
        shell.assert_not_called()
    def test_adult_age_accepts_an_older_animal_and_refuses_other_faults(self):
        """Steve1, 2026-12-13: set_pawn_age answered FORWARD-ONLY for a 9-year-old asked to be 1.33; that animal is already adult."""
        from types import SimpleNamespace
        replies=[]
        session=SimpleNamespace(_look=lambda tool,**kw:replies.pop(0))
        port=SimpleNamespace(s=session)
        replies[:]=[dict(success=False,message='DebugSetAge is FORWARD-ONLY - ... Pawn is 9, you asked for 1.3333.')]
        self.assertEqual(self.M._age_adult(port,'a',1.3333),'already older')
        replies[:]=[dict(success=True)]
        self.assertEqual(self.M._age_adult(port,'a',1.3333),'aged')
        replies[:]=[dict(success=False,message='Age out of range')]
        with self.assertRaises(self.M.G.Unmeasured):self.M._age_adult(port,'a',1.3333)
    def test_food_stack_op_is_an_integer_count(self):
        """Steve1, 2026-12-13: read_paths gave Kibble stackLimit 75.0 and spawn_batch refused 'Kibble:109,21,75.0'."""
        self.assertEqual(self.M._stack_op('Kibble',[109,21],75.0),'Kibble:109,21,75')
        for bad in (75.5,0,None,'75'):
            with self.assertRaises(self.M.G.Unmeasured):self.M._stack_op('Kibble',[109,21],bad)
    def test_stage_selects_open_bay_workers_outside_scratch_shells(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        import json
        from scene_range import wall_cells
        M=self.M
        bay = dict(name='sweet', rect=[0, 0, 224, 224])
        # The live range builds this ring before Sweetline staging. Rebuilding
        # it made zero new walls and stopped staging on Steve1 (2026-12-13).
        perimeter = set(wall_cells(bay))
        assert_is_none = self.assertIsNone
        class Session:
            game='offline'
            def __init__(self):self.serial=0;self.positions={};self.trees={};self.disabled=set()
            def stage(self,**kw):
                out={}
                for group in ('cast','things'):
                    for alias,spec in (kw.get(group) or {}).items():
                        if group == 'things' and spec.get('thing') == 'Wall':
                            at = spec['at']
                            cells = [at] if isinstance(at[0], int) else at
                            duplicate = next((cell for cell in map(tuple, cells) if cell in perimeter), None)
                            assert_is_none(duplicate, f'{alias} rebuilds the bay perimeter')
                        self.serial+=1;tid=group[:1].upper()+str(self.serial)
                        if group=='cast':self.positions[tid]=list(spec['at'])
                        out[alias]=SimpleNamespace(id=tid,state='ok')
                return out
            def _look(self,tool,**args):
                if tool=='jawa/set_plants':
                    for op in args['ops'].split(';'):
                        _,coords=op.split(':');x,z,*_=map(int,coords.split(','));self.serial+=1;self.trees[(x,z)]='Tree'+str(self.serial)
                    return dict(success=True)
                if tool=='jawa/list_things':
                    x,z,w,h=map(int,args['rect'].split(','))
                    return dict(success=True,things=[dict(id=tid) for (px,pz),tid in self.trees.items() if x<=px<x+w and z<=pz<z+h])
                if tool=='jawa/get_pawns_batch':
                    rows=[]
                    for pid in args['pawns'].split(','):
                        rows.append(dict(ok=True,pawn=dict(thingId=pid,skills=[dict(skill='Plants',disabled=False),dict(skill='Crafting',disabled=pid in self.disabled)])))
                    return dict(success=True,rows=rows)
                if tool=='jawa/read_paths':return dict(success=True,values=[dict(state='ok',v=75)])
                if tool=='jawa/static_call' and args.get('type')==M.COMMON.EDGE:
                    return dict(success=True,result=json.dumps(dict(schema=1,source='native_stall_forms',complete=True,install_errors=[],active=args['method']!='Stop')))
                if tool=='jawa/static_call' and args.get('type')==M.EDGE:
                    objs=[dict(id=pid,coat=None,adult_age=1,parts=[dict(def_='Torso',**{'def':'Torso'})]) for pid in self.positions]
                    trees=[dict(id=tid,cell=[px,pz],token_def='RM_SweetlineToken',token_cap=3) for (px,pz),tid in self.trees.items()]
                    frame=dict(schema=1,source='native_sweetline',tick=10,map=7,tile=23,size=[250,250],biome='RM_LeaningScrub',install_errors=[],flight_capable=[],
                        base=dict(tick=10,map=7,objects=[]),objects=objs,trees=trees,ground=[],settings=dict(sweetlineCoatReady=.8),
                        manifest=[dict(def_name='GutWorms',family='parasite',adapter='severity',minimum=0.,initial=.2,lethal=-1.)])
                    return dict(success=True,result=json.dumps(frame))
                return dict(success=True)
        for disable_first in (False,True):
            session=Session()
            orig=session.stage
            def stage_wrap(**kw):
                res=orig(**kw)
                if disable_first and 'ls_sweet_0_0_worker' in res:session.disabled.add(res['ls_sweet_0_0_worker'].id)
                return res
            session.stage=stage_wrap
            with patch.object(self.M,'_stage_generation',return_value=dict(records=[],retained=[],ordinary={})):
                m=self.M.stage(session,bay)
            scratch_workers={r['worker'] for r in m['scratch'].values()}
            shells=[r['rect'] for r in m['scratch'].values()]
            self.assertNotEqual(m['worker'],m['fail_worker'])
            for label in ('worker','fail_worker'):
                pid=m[label];cx,cz=session.positions[pid]
                self.assertNotIn(pid,scratch_workers,(disable_first,label))
                for rx,rz,rw,rh in shells:
                    self.assertFalse(rx<=cx<rx+rw and rz<=cz<rz+rh,(disable_first,label,(cx,cz),(rx,rz,rw,rh)))
    def test_read_cancel_closes_open_capture_and_restores_home_map(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        session=SimpleNamespace();maps=[];closed=[]
        class Port:
            def __init__(self,*args):self.s=session
            def save(self,*args):pass
            def call(self,tool,**kwargs):
                if tool=='jawa/set_current_map':maps.append(kwargs['mapId'])
                return {}
        def cancelled(*args):
            session._sweet_common_map=9
            raise KeyboardInterrupt('operator cancel')
        with patch.object(self.M,'Port',Port),patch.object(self.M,'_landmark',side_effect=cancelled),patch.object(self.M.COMMON,'edge',side_effect=lambda p,m:closed.append(m) or {}):
            with self.assertRaises(KeyboardInterrupt):
                self.M.read(session,dict(rect=[0,0,224,224],map=7,home=7))
        self.assertEqual(closed,['Stop']);self.assertEqual(maps,[9,7])
        self.assertFalse(hasattr(session,'_sweet_common_map'))
    def test_dispatch_keeps_visual_and_missing_native_opportunities_honest(self):
        self._dispatch(False)
    def test_persistent_native_stop_failure_prevents_new_capture(self):
        self._dispatch(True)
    def test_a_family_that_raises_any_error_loses_only_its_own_bars(self):
        """split_read: a bridge error (not one of the listed Unmeasured kinds) in one family leaves the others read."""
        import contextlib
        from types import SimpleNamespace
        from unittest.mock import patch
        session=SimpleNamespace()
        class Port:
            def __init__(self,*args):self.s=session
            def save(self,*args):pass
            def call(self,*args,**kwargs):return {}
        def capture(*args):return [],dict(records=[dict(frames=[{}])]),True
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(self.M,'Port',Port))
            stack.enter_context(patch.object(self.M.COMMON,'edge',return_value={}))
            for name in self.M.FAMILIES:stack.enter_context(patch.object(self.M,'_'+name,side_effect=RuntimeError('planted bridge error') if name=='landmark' else capture))
            result=self.M.read(session,dict(rect=[0,0,224,224],map=7,home=7))
        landmark={'sweetline_landmark','sweetline_canopy','tree_landmark'}
        self.assertEqual(set(result),set(self.M.BARS))
        self.assertEqual({bar for bar,r in result.items() if 'read_error' in r['evidence']},landmark)
        for bar,r in result.items():
            self.assertEqual(r['value'],'UNMEASURED' if bar in landmark else 'CAPTURED',bar)
            if bar in landmark:
                error=r['evidence']['read_error']
                self.assertEqual(error['step'],'sweetline.landmark')
                self.assertIn('planted bridge error',error['why'])
    def _dispatch(self,stop_fails):
        import contextlib
        from types import SimpleNamespace
        from unittest.mock import patch
        session=SimpleNamespace();calls=[]
        class Port:
            def __init__(self,*args):self.s=session
            def save(self,*args):pass
            def call(self,*args,**kwargs):return {}
        def capture(*args):calls.append('captured');return [],dict(records=[dict(frames=[{}])]),True
        def absent(*args):
            calls.append('absent')
            if stop_fails:session._sweet_common_map=7
            raise self.M.G.Unmeasured('native opportunity absent')
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(self.M,'Port',Port))
            stack.enter_context(patch.object(self.M.COMMON,'edge',side_effect=RuntimeError('native stop unavailable') if stop_fails else None,return_value={}))
            for name in self.M.FAMILIES:stack.enter_context(patch.object(self.M,'_'+name,side_effect=absent if name=='landmark' else capture))
            result=self.M.read(session,dict(rect=[0,0,224,224],map=7,home=7))
        self.assertEqual(set(result),set(self.M.BARS));self.assertEqual(result['tree_landmark']['value'],'UNMEASURED')
        if stop_fails:
            self.assertEqual(calls,['absent']);self.assertEqual({r['value'] for r in result.values()},{'UNMEASURED'})
            self.assertEqual(session._sweet_common_map,7)
        else:
            self.assertEqual(result['tree_shed']['value'],'CAPTURED');self.assertNotIn('PASS',{r['value'] for r in result.values()})
    def test_retained_generated_maps_keep_no_wildlife(self):
        import contextlib,json
        M=self.M
        class World:
            def __init__(self,lie=False):self.maps={0:['home_pet']};self.current=0;self.next=1;self.tiles={};self.lie=lie
            def get(self,name):return .3
            def settings(self,**k):return contextlib.nullcontext()
            def call(self,tool,**a):
                if tool=='jawa/world_tile_map_generate':
                    i=self.next;self.next+=1;self.maps[i]=['wild%d_%d'%(i,k) for k in range(3)];self.tiles[i]=a['tile'];return dict(wasAlreadyGenerated=False,mapId=i)
                if tool=='jawa/set_current_map':self.current=a['mapId'];return dict(success=True)
                if tool=='jawa/map_drop':m=self.current;del self.maps[m];return dict(removedMap=dict(mapId=m))
                if tool=='jawa/destroy_bulk':
                    gone=list(self.maps[self.current]);self.maps[self.current]=gone[:1] if self.lie else []
                    return dict(success=True,dryRun=a['dryRun'],matchedCount=len(gone),destroyed=gone[1:] if self.lie else gone)
                raise AssertionError('unscripted '+tool)
            def native(self):
                i=self.current;planted=i not in (2,3,4,7)
                row=dict(native=True,map=i,preexisting=[],trees=[dict(id='t%d'%i,name='n%d'%i)] if planted else [],fits_tested=1,fits_accepted=1,settings={})
                return dict(map=i,tile=self.tiles[i],home=i!=5,size=[250,250],biome='RM_LeaningScrub',generation=[json.dumps(row)])
        old=(M.FLIGHTS.prune_current,M._hold_nonhome)
        M.FLIGHTS.prune_current=lambda p,m:dict(removed=[]);M._hold_nonhome=lambda p,frame,gen:dict(keeper='k')
        try:
            world=World();m=dict(home=0)
            out=M._stage_generation(world,None,dict(tree_tiles=list(range(20,27))),m)
            kept=[r['frame']['map'] for r in out['retained']]
            self.assertTrue(kept);self.assertEqual([[] for _ in kept],[world.maps[i] for i in kept])
            self.assertEqual(['home_pet'],world.maps[0]);self.assertEqual(0,world.current)
            with self.assertRaises(M.G.Unmeasured if hasattr(M.G,'Unmeasured') else Exception):M._stage_generation(World(lie=True),None,dict(tree_tiles=list(range(20,27))),dict(home=0))
        finally:M.FLIGHTS.prune_current,M._hold_nonhome=old

    def test_generation_reader_never_stages_or_drops(self):
        import ast
        tree=ast.parse(self.M.__loader__.get_source(self.M.__name__))
        reader=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='read')
        for forbidden in ('world_tile_map_generate','spawn_batch','set_plants','comp_set','pawn_health','Proof','Rub(','CompletedRub('):self.assertNotIn(forbidden,ast.unparse(reader))
    def test_native_provider_never_samples_random_harvest(self):
        from pathlib import Path
        here=Path(self.M.__file__).parent
        source=here/'Source/RM_SweetlineObservation.cs'
        if not source.is_file():source=here/'ObserverDraft/RM_SweetlineObservation.cs'
        text=source.read_text()
        for token in ('YieldNow(', 'Rand.Value','Rand.Range','Rand.Chance','SetFullness(','ForceSurface(','AddHediff('):self.assertNotIn(token,text)
        self.assertIn('"count",state.Count',text);self.assertIn('"Advance",null,"AdvanceAfter"',text)

def main():
    result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Sweetline))
    print('Sweetline native saved protocol worst=%d; limit=0; cases=%d'%(len(result.failures)+len(result.errors),result.testsRun),flush=True)
    return 0 if result.wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
