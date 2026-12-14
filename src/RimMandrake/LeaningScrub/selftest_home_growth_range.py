"""Offline producer protocol, never a simulated game acceptance result."""
import importlib
import re
import unittest

class Growth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.M=importlib.import_module('home_growth_range')
    def test_actual_edge_footprint_is_declared_for_every_heading(self):
        for wind in ([1,0],[-1,0],[0,1],[0,-1]):
            value=self.M.edge_geometry([250,250],wind)
            self.assertTrue(all(0<=x<250 and 0<=z<250 for x,z in value['stand']+value['positive']))
            self.assertTrue(any(x in (0,249) or z in (0,249) for x,z in value['stand']))
            x,z,w,h=value['rect'];self.assertTrue(all(x<=a<x+w and z<=b<z+h for a,b in value['stand']+value['positive']))
    def test_cadence_simulates_ticks_in_bounded_phases(self):
        class Port:
            def __init__(self):self.steps=[]
            def advance(self,ticks):self.steps.append(ticks)
        p=Port();self.M.cadence(p)
        self.assertEqual(sum(p.steps),15000);self.assertTrue(all(0<n<=6000 for n in p.steps))
    def test_original_runner_matures_only_by_real_bounded_ticks(self):
        class P:
            def __init__(self):self.growth=.05;self.ticks=0
            def native(self):return {'plants':[{'id':'born','growth':self.growth}]}
            def advance(self,n):self.ticks+=n;self.growth+=.05
        p=P();self.M._mature_actual_runner(p,[{'id':'born'}]);self.assertEqual(p.ticks,60000);self.assertGreaterEqual(p.growth,.5)
        class Stalled(P):
            def advance(self,n):self.ticks+=n
        p=Stalled()
        with self.assertRaises(self.M.G.Unmeasured):self.M._mature_actual_runner(p,[{'id':'born'}])
        self.assertEqual(p.ticks,60000)
    def test_connected_claim_is_the_native_entire_component(self):
        frame={'plants':[{'id':'front','at':[2,2],'def':self.M.WALK,'smothered':True},
                         {'id':'tail','at':[1,2],'def':self.M.WALK,'smothered':False},
                         {'id':'separate','at':[8,8],'def':self.M.WALK,'smothered':False}]}
        self.assertEqual(self.M._claimed_component(frame,'front'),{'front','tail'})
    def test_growth_reader_cannot_call_direct_gameplay_helpers(self):
        import ast
        source=self.M.__loader__.get_source(self.M.__name__)
        tree=ast.parse(source)
        reader=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='read')
        body=ast.unparse(reader)
        for forbidden in ('stage(', 'set_plants','spawn_batch','time_set_ticks','TickSweep','GaleOnset','StartSmother'):
            self.assertNotIn(forbidden,body)
    def test_no_control_regime_silently_omitted(self):
        import check_vines
        self.assertEqual(set(self.M.WALK_REGIMES),set(check_vines.WALK_REGIMES))
    def test_connected_stand_and_runners_stay_inside_region_for_all_headings(self):
        import math
        from types import SimpleNamespace
        from unittest.mock import patch
        M=self.M
        s=math.sqrt(0.5)
        for wind in ([1.,0.],[-1.,0.],[0.,1.],[0.,-1.],[s,s],[-s,s],[s,-s],[-s,-s]):
            with self.subTest(wind=wind):
                plants=[];claimed=[];soil=[]
                class Session:
                    id='growth.protocol'
                    def range_claim_aux(self,rects):claimed.extend(rects)
                    def _look(self,tool,**kw):
                        if tool=='jawa/ordered_job' and kw.get('jobDef')=='Sow':
                            # Vanilla PlantUtility.AdjacentSowBlocker: a tree beside the cell fails the Sow at once (Steve1).
                            c=[kw['targetAX'],kw['targetAZ']]
                            near=[q for q in plants if q['def']=='Plant_TreeOak' and max(abs(q['at'][0]-c[0]),abs(q['at'][1]-c[1]))==1]
                            assert not near,f'oak {near} blocks the ordered Sow at {c}'
                        return dict(success=True,accepted=True,afterJobDef='Sow')
                    def stage(self,**kw):
                        out={}
                        for t in (kw.get('terrain') or {}).values():
                            if t.get('terrain')=='Soil':soil.append(list(t['rect']))
                        for group in ('cast','things'):
                            for k,v in kw.get(group,{}).items():
                                # The live scene library refuses any alias that is not letters, digits and _.
                                assert re.match(r'^[A-Za-z_]\w*$',k),f'alias {k!r} is not letters, digits and _'
                                # The live library reads a cell only as a tuple (x, z) or a list of tuples.
                                at=v.get('at');assert (isinstance(at,tuple) and len(at)==2) or (isinstance(at,list) and at and all(isinstance(c,tuple) and len(c)==2 for c in at)),f'at {at!r} is not a cell (x, z)'
                                out[k]=SimpleNamespace(id='id_'+k,state='ok')
                        return out
                class FakePort:
                    def __init__(self,session,rect):self.s=session
                    def native(self):return dict(map=7,size=[250,250],wind=list(wind),plants=list(plants))
                    def advance(self,ticks):pass
                    def call(self,tool,**kw):
                        if tool=='jawa/set_terrain_batch':
                            kind,rest=kw['ops'].split(':')
                            if kind=='Soil':soil.append(list(map(int,rest.split(','))))
                        if tool=='jawa/set_plants':
                            kind,rest=kw['ops'].split(':');px,pz,_,_=map(int,rest.split(','))
                            # Outside the bay the map keeps its natural granite (Steve1: RM_WalkingVenomvine refused at 230,0).
                            if not any(M._inside([px,pz],r) for r in soil):return dict(success=False,rejected=1,message='Need more fertile terrain.')
                            plants.append(dict(id='p_'+str(len(plants)),**{'def':kind},at=[px,pz],growth=kw['growth']))
                        elif tool=='jawa/list_things':
                            px,pz,_,_=map(int,kw['rect'].split(','))
                            found=[dict(id=p['id']) for p in plants if p['def']==kw['defName'] and p['at']==[px,pz]]
                            return dict(success=True,things=found[-1:])
                        elif tool=='jawa/static_call' and kw['method']=='Cells':
                            cells=[list(map(int,c.split(','))) for c in kw['args'].split(';')]
                            return dict(success=True,result=__import__('json').dumps([dict(at=c,sown=True) for c in cells]))
                        elif tool=='jawa/lock_apparel':
                            return dict(success=True,pawn=kw['pawn'],all=True,locked=True,items=[dict(id='Apparel_'+kw['pawn'],isLockedNow=True)])
                        return dict(success=True,accepted=True)
                with patch.object(M,'Port',FakePort):
                    staged=M.stage(Session(),dict(name='growth',rect=[10,10,96,96],allow_map_edge=True))
                arm=staged['arms']['connected'];by={p['id']:p['at'] for p in plants if p['def']==M.WALK}
                self.assertEqual(len(arm['ids']),6)
                positions=[by[i] for i in arm['ids'][:3]];positive=[by[i] for i in arm['ids'][3:]]
                frame=dict(plants=plants)
                self.assertEqual(M._scope(frame,arm),set(arm['ids']),'connected stand cell outside arm region')
                for a in positions:
                    for b in positive:
                        self.assertGreater(max(abs(a[0]-b[0]),abs(a[1]-b[1])),1,'connected stands touch')
                for k in range(1,5):
                    runner=M._shift(positive[0],M._step(wind,k))
                    self.assertTrue(any(M._inside(runner,r) for r in arm['regions']),f'runner {runner} outside {arm["regions"]}')
                for r in arm['regions']:
                    self.assertTrue(10<=r[0] and r[0]+r[2]<=106 and 10<=r[1] and r[1]+r[3]<=106)

    def test_worker_keeps_its_apparel_through_the_quiet_range(self):
        """Steve1 rehearsal 50 (2026-12-13): the staged worker Human191198 took off its RUT_WickingWrap191199 inside
        the null interval before the range save ('new thing: 2:RUT_WickingWrap191199'), the same RemoveApparel that
        displaced the first Sow order. The worker's worn apparel is locked when it is staged, and a lock that does not
        read back refuses the stage."""
        M=self.M;calls=[]
        class Port:
            def __init__(self,lock):self.lock=lock
            def call(self,tool,**kw):
                calls.append((tool,kw))
                if tool=='jawa/lock_apparel':return self.lock
                return dict(success=True)
        M._hold_worker(Port(dict(success=True,locked=True,all=True,items=[dict(id='RUT_WickingWrap191199',isLockedNow=True)])),'w1')
        locks=[kw for tool,kw in calls if tool=='jawa/lock_apparel']
        self.assertEqual(locks,[dict(pawn='w1',all=True,locked=True)])
        self.assertTrue(any(tool=='jawa/pen_pin' for tool,kw in calls))
        for bad in (dict(success=False),dict(success=True,locked=True,all=True,items=[dict(id='x',isLockedNow=False)]),dict(success=True,locked=True,all=True)):
            with self.assertRaises(M.G.Unmeasured):M._hold_worker(Port(bad),'w1')
    def test_sown_neighbor_survives_a_displaced_first_order(self):
        """Steve1, 2026-12-13: ordered_job Sow answered success:false, accepted:true, curJob RemoveApparel. The order
        is the order's own answer; the sown cell is the reading. A strict port must not turn that into UNRUN."""
        M=self.M;orders=[];state=dict(sown=False,ticks=0)
        class Session:
            def _look(self,tool,**kw):
                assert tool=='jawa/ordered_job'
                orders.append(state['ticks'])
                if len(orders)>=2:state['due']=state['ticks']+300
                return dict(success=len(orders)>=2,accepted=True,afterJobDef='RemoveApparel' if len(orders)<2 else 'Sow')
        class StrictPort:
            s=Session()
            def call(self,tool,**kw):raise AssertionError('strict port refuses success:false: '+tool)
            def advance(self,ticks):
                state['ticks']+=ticks
                if state.get('due') is not None and state['ticks']>=state['due']:state['sown']=True
        from unittest.mock import patch
        with patch.object(M,'_facts',lambda p,cells:[dict(at=cells[0],sown=state['sown'])]):
            got=M._sow_neighbor(StrictPort(),'w1',[5,5])
        self.assertTrue(state['sown']);self.assertGreaterEqual(len(orders),2);self.assertEqual(len(got),len(orders))
        class Never(Session):
            def _look(self,tool,**kw):return dict(success=False,accepted=False)
        StrictPort.s=Never()
        with patch.object(M,'_facts',lambda p,cells:[dict(at=cells[0],sown=False)]):
            with self.assertRaises(Exception):M._sow_neighbor(StrictPort(),'w1',[5,5])
    def test_dynamic_native_cap_restores_prior_on_every_actual_interruption(self):
        """Native protocol range: two measured onsets2/5, cancelled write/read/onset1/onset2; no game behavior modeled."""
        import copy
        from unittest.mock import patch
        from home_workload_range import Port as RealPort
        M=self.M
        for cancel in (None,'cap_write','cap_read','onset1','onset2'):
            with self.subTest(cancel=cancel):
                class Port:
                    settings=RealPort.settings
                    def __init__(self):
                        self.values=dict(modEnabled=False,walkingEnabled=False,venomvineCreepEnabled=True,walkingMaxCellsPerMap=17,smotherCraftEnabled=False);self.original=copy.deepcopy(self.values);self.count=2;self.tick=10;self.caps=[];self.clears=0;self.capwrites=0;self.cancelled=False;self.phases=[];self.events=[]
                    def interrupt(self,where):
                        if cancel==where and not self.cancelled:self.cancelled=True;raise KeyboardInterrupt('original '+where)
                    def reload(self,name):pass
                    def get(self,field):return self.values[field]
                    def call(self,tool,**kw):
                        assert tool=='jawa/mod_settings_field'
                        if kw['field']=='walkingMaxCellsPerMap':
                            self.capwrites+=1
                            if self.capwrites==2:self.values[kw['field']]=int(kw['value']);self.interrupt('cap_write')
                        self.values[kw['field']]=type(self.values[kw['field']])(kw['value']=='True') if type(self.values[kw['field']]) is bool else int(kw['value'])
                        return dict(success=True)
                    def native(self):
                        if self.capwrites==2:self.interrupt('cap_read')
                        return dict(map=7,tick=self.tick,plants=[dict(id='original'+str(i),**{'def':M.WALK}) for i in range(self.count)])
                    def phase(self,weather):
                        if weather=='Clear':
                            self.clears+=1
                            if self.clears==2:self.count=5
                            return
                        before=self.native();self.caps.append((self.values['walkingMaxCellsPerMap'],self.count));self.tick+=1;self.events=[dict(kind='walking',tick=self.tick,data=dict(before=before,cap=self.values['walkingMaxCellsPerMap']))];self.interrupt('onset'+str(len(self.caps)))
                port=Port();manifest=dict(map=7,arms=dict(cap=dict(front='original0',guard=[])),wind=[1,0])
                with patch.object(M,'_hold_growth_needs'),patch.object(M,'_phase',side_effect=lambda p,w:p.phase(w)),patch.object(M,'_capture'),patch.object(M,'_finish',return_value={}),patch.object(M,'_facts',return_value={}),patch.object(M,'_scope',return_value={'original0'}),patch.object(M.G,'edge',side_effect=lambda p,method:dict(events=p.events)),patch.object(M.G,'walking_step',side_effect=lambda event,scope:dict(before=1,after=1,spawns=[],smothered_ids=[])):
                    if cancel is None:M._walk_arm(port,manifest,'cap','original_saved_fixture');self.assertEqual(port.caps,[(2,2),(5,5)])
                    else:
                        with self.assertRaisesRegex(KeyboardInterrupt,'original '+cancel):M._walk_arm(port,manifest,'cap','original_saved_fixture')
                self.assertEqual(port.values,port.original)

    def test_native_cap_has_locally_visible_restoration_contract(self):
        import sys
        sys.path.insert(0,str(self.M.HERE.parent/'Utils'))
        import proof_restore_check as P
        source=self.M.__loader__.get_source(self.M.__name__)
        self.assertEqual(P.check_py('home_growth_range.py',source,False,False),[])

if __name__=='__main__':
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Growth))
    print('home growth producer worst=%d missing/unsafe protocols; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    raise SystemExit(not r.wasSuccessful())
