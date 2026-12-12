"""Composite ownership protocol; native game behavior is not simulated here."""
import importlib
import unittest
class Composite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.M=importlib.import_module('home_scene_range')
    def test_twelve_bars_have_exactly_one_primary_reader(self):
        expected={'gale_turbines','vine_islands','vine_creep','vine_growth_exemption','walking','dependable_home_routes','ordered_crossing_policy','working_wind','island_land','creep','home_routes','ordered_travel'}
        reads=[b for module in self.M.MODULES.values() for b in self.M.bars(module)]
        self.assertEqual(set(reads),expected);self.assertEqual(len(reads),len(set(reads)))
    def test_bays_fit_declared_actual_map(self):
        rects=list(self.M.OFFSETS.values())
        for i,(x,z,w,h) in enumerate(rects):
            self.assertTrue(0<=x<x+w<=self.M.SIZE[0] and 0<=z<z+h<=self.M.SIZE[1])
            for a,b,c,d in rects[i+1:]:self.assertTrue(x+w<=a or a+c<=x or z+h<=b or b+d<=z)
    def test_reader_uses_saved_submanifests_and_restores_between_them(self):
        from unittest.mock import patch
        seen=[]
        class P:
            def __init__(self,*a):pass
            def save(self,name):seen.append(('save',name))
            def reload(self,name):seen.append(('reload',name))
        class Reader:
            def __init__(self,name):self.name=name
            def read(self,session,data):seen.append(('read',data['original']));return {self.name:{'value':'PASS'}}
        mods={name:Reader(name) for name in ('a','b')}
        with patch.object(self.M,'Port',P),patch.object(self.M,'MODULES',mods):
            got=self.M.read(object(),dict(rect=[0,0,160,192],map=7,parts={'a':{'original':'idA'},'b':{'original':'idB'}}))
        self.assertEqual(set(got),{'a','b'});self.assertEqual([v[0] for v in seen],['save','reload','read','reload','read','reload'])
        self.assertIn(('read','idA'),seen);self.assertIn(('read','idB'),seen)
if __name__=='__main__':
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Composite))
    print('home composite worst=%d ownership/protocol faults; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    raise SystemExit(not r.wasSuccessful())
