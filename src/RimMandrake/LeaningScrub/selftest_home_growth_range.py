"""Offline producer protocol, never a simulated game acceptance result."""
import importlib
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
                plants=[];claimed=[]
                class Session:
                    id='growth.protocol'
                    def range_claim_aux(self,rects):claimed.extend(rects)
                    def stage(self,**kw):
                        out={}
                        for group in ('cast','things'):
                            for k,v in kw.get(group,{}).items():out[k]=SimpleNamespace(id='id_'+k,state='ok')
                        return out
                class FakePort:
                    def __init__(self,session,rect):self.s=session
                    def native(self):return dict(map=7,size=[250,250],wind=list(wind),plants=list(plants))
                    def advance(self,ticks):pass
                    def call(self,tool,**kw):
                        if tool=='jawa/set_plants':
                            kind,rest=kw['ops'].split(':');px,pz,_,_=map(int,rest.split(','))
                            plants.append(dict(id='p_'+str(len(plants)),**{'def':kind},at=[px,pz],growth=kw['growth']))
                        elif tool=='jawa/list_things':
                            px,pz,_,_=map(int,kw['rect'].split(','))
                            found=[dict(id=p['id']) for p in plants if p['def']==kw['defName'] and p['at']==[px,pz]]
                            return dict(success=True,things=found[-1:])
                        elif tool=='jawa/static_call' and kw['method']=='Cells':
                            cells=[list(map(int,c.split(','))) for c in kw['args'].split(';')]
                            return dict(success=True,result=__import__('json').dumps([dict(at=c,sown=True) for c in cells]))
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

if __name__=='__main__':
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Growth))
    print('home growth producer worst=%d missing/unsafe protocols; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    raise SystemExit(not r.wasSuccessful())
