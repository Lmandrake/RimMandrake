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

if __name__=='__main__':
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Islands))
    print('home islands worst=%d false accepts/missing protocol; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    raise SystemExit(not r.wasSuccessful())
