"""Saved fixture protocol challenges; these fixtures establish no AI outcome."""
import copy
import importlib
import unittest
from unittest.mock import patch

class Workload(unittest.TestCase):
    def test_stage_hands_the_scene_library_tuple_terrain_rects(self):
        # scene_names refuses a list rect: "terrain.developed rect is (x, z, w, h) ..." (Steve1 rehearsal, 2026-12-13).
        import home_workload_range as H
        seen={}
        class Stop(Exception):pass
        class Session:
            def stage(self,**a):
                for alias,d in (a.get('terrain') or {}).items():
                    r=d['rect'];seen[alias]=r
                    if not (isinstance(r,tuple) and len(r)==4 and r[2]>0 and r[3]>0):raise ValueError('BAD_ARGS terrain.'+alias)
                raise Stop()
        class FakePort:
            def __init__(self,*a):pass
            def native(self):return dict(size=[250,250],wind=[1.,0.])
        with patch.object(H,'Port',FakePort):
            with self.assertRaises(Stop):H.stage(Session(),dict(rect=[10,10,*H.SIZE],name='home_workload'))
        self.assertEqual(set(seen),{'soil','developed'})

    @classmethod
    def setUpClass(cls):cls.W=importlib.import_module('home_workload_range')
    def test_geometry_keeps_two_routes_for_all_heading_quadrants(self):
        for wind in ([1,0],[-1,0],[0,1],[0,-1],[.707,.707],[-.707,.707]):
            g=self.W.geometry(100,100,wind)
            self.assertEqual(len(g['a']),84);self.assertEqual(len(g['b']),84)
            self.assertFalse(set(map(tuple,g['a']))&set(map(tuple,g['b'])))
            self.assertTrue(all(75<=x<=125 and 75<=z<=125 for x,z in g['walls']))
    def test_home_reading_uses_twenty_inputs_and_independent_work(self):
        good=dict(requested=20,deliveries=20,developed_invaded=[],maintained=True,dirt_invaded=[],wild_growth=3,
            cut_samples=20,busy_samples=400,other_samples=40,blocked=[])
        self.assertEqual(self.W.home_faults(good),[])
        for key,value in [('deliveries',19),('developed_invaded',[[1,2]]),('dirt_invaded',[[2,3]]),('other_samples',0),('wild_growth',0),('blocked',[[4,5]]),('cut_samples',400)]:
            bad=copy.deepcopy(good);bad[key]=value
            self.assertTrue(self.W.home_faults(bad),key)
    def test_native_entry_observation_decides_every_original_worker(self):
        row=dict(kind='pawn_entry',data=dict(pawn='original39',before=[1,1],after=[2,1],target=[2,1],job='HaulToCell',forced=False,
            hazards=[dict(id='vine',growth=1.,min_growth=.5,damage=3.,spared=False,enabled=True)]))
        self.assertTrue(self.W.entry_faults([row],['original39']))
        safe=copy.deepcopy(row);safe['data']['after']=[1,1]
        self.assertEqual(self.W.entry_faults([safe],['original39']),[])
        safe=copy.deepcopy(row);safe['data']['hazards'][0]['growth']=.05
        self.assertEqual(self.W.entry_faults([safe],['original39']),[])
        with self.assertRaises(self.W.G.Unmeasured):self.W.reconcile_entries([], [{'tick':8,'pawn':'original39','before':[1,1],'after':[2,1]}])
        event=copy.deepcopy(row);event['tick']=8
        self.W.reconcile_entries([event],[{'tick':8,'pawn':'original39','before':[1,1],'after':[2,1]}])
        bad=copy.deepcopy(row);del bad['data']['hazards'][0]['min_growth']
        with self.assertRaises(self.W.G.Unmeasured):self.W.entry_faults([bad],['original39'])
    def test_workload_reader_never_restages_or_spawns(self):
        import ast
        tree=ast.parse(self.W.__loader__.get_source(self.W.__name__))
        readers=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name!='stage']
        self.assertTrue({'read','_arm','_phase','_census','_reading'}<={n.name for n in readers})
        source='\n'.join(ast.unparse(n) for n in readers)
        for forbidden in ('stage(', 'spawn_batch','set_plants','set_pawn_skill','comp_set','time_set_ticks'):
            self.assertNotIn(forbidden,source)
    def test_bounded_simulation_never_uses_clock_jump(self):
        class Session:
            def __init__(self):self.runs=[]
            def run(self,**kw):self.runs.append(kw);return type('Result',(),dict(why='hit',tick_from=100,tick=100+kw['until']))()
        p=self.W.Port(Session(),[0,0,72,72])
        for ticks in (0,-1,6001,1.5):
            with self.assertRaises(self.W.G.Unmeasured):p.advance(ticks)
        self.assertEqual(p.s.runs,[])

if __name__=='__main__':
    result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Workload))
    print('home workload worst=%d false accepts/missing protocol; limit=0; cases=%d'%(len(result.failures)+len(result.errors),result.testsRun),flush=True)
    raise SystemExit(not result.wasSuccessful())
