"""Protocol challenges for normally generated saved island maps."""
import copy
import importlib
import unittest

class Islands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.M=importlib.import_module('home_islands_range')
    def test_tiles_are_actual_distinct_inputs(self):
        self.assertEqual(self.M.tiles(dict(world_tiles=[11,22,33])),[11,22,33])
        for value in ([1,1,2],[1,2],[-1,2,3],['1',2,3]):
            with self.assertRaises(self.M.G.Unmeasured):self.M.tiles(dict(world_tiles=value))
    def test_start_never_becomes_a_substituted_center(self):
        frame=dict(start_valid=True,start=[121,104],map=7,tile=2)
        self.assertEqual(self.M.actual_start(frame),[121,104])
        for missing in ('start_valid','start'):
            bad=copy.deepcopy(frame);bad.pop(missing)
            with self.assertRaises(self.M.G.Unmeasured):self.M.actual_start(bad)
        with self.assertRaises(self.M.G.Unmeasured):self.M.actual_start(dict(frame,start_valid=False,start=[125,125]))
    def test_regeneration_compares_layout_not_generated_ids(self):
        a=dict(plants=[{'id':'old','def':'RM_VenomvineThicket','at':[4,7],'growth':.8}])
        b=copy.deepcopy(a);b['plants'][0]['id']='new_generation'
        self.assertEqual(self.M.layout(a),self.M.layout(b))
        b['plants'][0]['at']=[4,8];self.assertNotEqual(self.M.layout(a),self.M.layout(b))
    def test_stage_sanitizes_only_new_owned_maps_and_reader_is_strict(self):
        import ast
        tree=ast.parse(self.M.__loader__.get_source(self.M.__name__))
        stage=ast.unparse(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='stage'))
        reader=ast.unparse(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='read'))
        self.assertIn('FLIGHTS.prune_current',stage)
        self.assertIn('FLIGHTS.require_clear',reader)
        self.assertNotIn('prune_current',reader)
    def test_reader_has_no_generation_or_staging_path(self):
        import ast
        tree=ast.parse(self.M.__loader__.get_source(self.M.__name__));node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='read')
        source=ast.unparse(node)
        for forbidden in ('world_tile_map_generate','map_drop','stage(','spawn_batch','set_plants'):
            self.assertNotIn(forbidden,source)
    def test_stage_drafts_exit_walkers_so_arrival_holds_across_poll_step(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        import json
        M=self.M
        class Session:
            id='island.stage.protocol'
            def __init__(self):self.map=1;self.next_map=10;self.serial=0;self.drafted=set();self.pawns={};self.tiles={1:1}
            def stage(self,**kw):
                out={}
                for alias,spec in (kw.get('cast') or {}).items():
                    self.serial+=1;pid='Colonist'+str(self.serial)
                    self.pawns[pid]=dict(id=pid,x=spec['at'][0],z=spec['at'][1],dead=False,downed=False,job='Wait')
                    out[alias]=SimpleNamespace(id=pid,state='ok')
                return out
            def _look(self,tool,**args):
                if tool=='jawa/world_tile_map_generate':
                    mid=self.next_map;self.next_map+=1;self.tiles[mid]=args['tile']
                    return dict(success=True,wasAlreadyGenerated=False,mapId=mid,tile=args['tile'])
                if tool=='jawa/set_current_map':self.map=args['mapId'];return dict(success=True)
                if tool=='jawa/map_drop':return dict(success=True,removedMap=dict(mapId=self.map),mapCountBefore=2,mapCountAfter=1)
                if tool=='jawa/mod_settings_field':return dict(success=True,value='0.2')
                if tool=='jawa/set_draft':
                    if args.get('drafted'):self.drafted.add(args['pawnId'])
                    return dict(success=True)
                if tool=='jawa/static_call' and args.get('type')==M.FLIGHTS.EDGE:
                    return dict(success=True,result=json.dumps(dict(schema=1,source='native_loaded_map_flights',complete=True,tick=10,current_map=self.map,maps=[dict(mapId=self.map,pawns=[])])))
                if tool=='jawa/static_call':
                    return dict(success=True,result=json.dumps(dict(schema=1,source='native_home_routes',complete=True,install_errors=[],map=self.map,tile=self.tiles[self.map],tick=10,size=[250,250],biome='RM_LeaningScrub',wind=[1.,0.],settings={},open=4000,start_valid=True,start=[125,125],plants=[],originals=[])))
                return dict(success=True)
        session=Session()
        with patch.object(self.M,'validation',return_value=SimpleNamespace(_island_defs=lambda:('RM_VenomvineThicket',[],[]),ISLAND_MIN_CELLS=10)):
            staged=self.M.stage(session,dict(name='home.islands',rect=[0,0,64,56],world_tiles=[11,22,33]))
        self.assertTrue(staged['regeneration']['same'])
        # Steve1, 2026-12-13: two generations of one tile differed in ~165 venomvine cells. Reproducibility is scored by
        # read() as a FAIL of the island bar; staging must record the difference, never stop the whole range UNRUN.
        varied=Session();plain=varied._look
        def look(tool,**args):
            out=plain(tool,**args)
            if tool=='jawa/static_call' and args.get('type')!=M.FLIGHTS.EDGE:
                row=json.loads(out['result']);row['plants']=[dict(id='v'+str(varied.map),at=[varied.map,1],growth=1.,**{'def':'RM_VenomvineThicket'})];out=dict(out,result=json.dumps(row))
            return out
        varied._look=look
        with patch.object(self.M,'validation',return_value=SimpleNamespace(_island_defs=lambda:('RM_VenomvineThicket',[],[]),ISLAND_MIN_CELLS=10)):
            moved=self.M.stage(varied,dict(name='home.islands',rect=[0,0,64,56],world_tiles=[11,22,33]))
        self.assertFalse(moved['regeneration']['same']);self.assertEqual(moved['regeneration']['only_first'],1)
        self.assertEqual(len(staged['bay_pawns']),12)
        self.assertEqual(set(staged['bay_pawns']),session.drafted)
        # An undrafted colonist arriving mid-step wanders off target before the
        # 96-tick poll completes; a drafted colonist holds target and is read.
        pid=staged['maps'][0]['walkers']['north'];target=[125,244]
        class WalkPort:
            def __init__(self,drafted):self.pos=[125,125];self.drafted=drafted;self.tick=10;self.goal=None
            def native(self):return dict(tick=self.tick)
            def advance(self,step):
                self.tick+=step
                if self.goal is not None:self.pos=list(self.goal) if self.drafted else [self.goal[0]+1,self.goal[1]]
            def call(self,tool,**args):
                if tool=='jawa/list_pawns':return dict(success=True,pawns=[dict(id=pid,x=self.pos[0],z=self.pos[1],dead=False,downed=False,job='Wait_Combat' if self.drafted else 'GotoWander')])
                if tool=='jawa/ordered_job':self.goal=[args['targetAX'],args['targetAZ']];return dict(success=True,accepted=True)
                raise AssertionError(tool)
        self.assertTrue(self.M._walk(WalkPort(pid in session.drafted),pid,target,staged['maps'][0]['frame']['map'])['reached'])
    def test_read_scores_non_reproducible_layout_as_fail(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        M=self.M
        def make_frame(mid,tile,plants):
            return dict(map=mid,tile=tile,tick=10,size=[250,250],biome='RM_LeaningScrub',open=4000,start_valid=True,start=[125,125],plants=plants)
        def make_staged(first_plants,second_plants):
            frames=[make_frame(12,11,second_plants),make_frame(13,22,[]),make_frame(14,33,[])]
            return dict(home=1,rect=[0,0,64,56],regeneration=dict(same=first_plants==second_plants),
                first=make_frame(10,11,first_plants),off=make_frame(11,11,[]),cfg={},
                maps=[dict(frame=f,walkers={d:'p_%d_%s'%(f['map'],d) for d in ('north','south','east','west')}) for f in frames])
        def run_read(staged):
            by_map={r['frame']['map']:r['frame'] for r in staged['maps']}
            class FakePort:
                def __init__(self,*a):self.map=staged['home'];self.phases=[]
                def call(self,tool,**args):
                    if tool=='jawa/set_current_map':self.map=args['mapId']
                    return dict(success=True)
                def native(self):return by_map[self.map]
            with patch.object(M,'Port',FakePort),patch.object(M.FLIGHTS,'require_clear',return_value={}),\
                 patch.object(M,'_walk',return_value=dict(reached=True,samples=[dict(tick=10)])),\
                 patch.object(M,'validation',return_value=SimpleNamespace(_island_offences=lambda *a:[])):
                return M.read(None,staged)
        plant_a=[dict(id='v1',at=[20,20],growth=1.,**{'def':'RM_VenomvineThicket'})]
        plant_b=[dict(id='v2',at=[21,20],growth=1.,**{'def':'RM_VenomvineThicket'})]
        same=run_read(make_staged(plant_a,plant_a))
        self.assertEqual({k:v['value'] for k,v in same.items()},{b:'CAPTURED' for b in M.BARS})
        self.assertEqual(same['island_land']['evidence']['faults'],[])
        diff=run_read(make_staged(plant_a,plant_b))
        self.assertEqual({k:v['value'] for k,v in diff.items()},{b:'FAIL' for b in M.BARS})
        self.assertIn('same-tile positive layout was not reproducible',diff['island_land']['evidence']['faults'])

if __name__=='__main__':
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Islands))
    print('home islands worst=%d false accepts/missing protocol; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    raise SystemExit(not r.wasSuccessful())
