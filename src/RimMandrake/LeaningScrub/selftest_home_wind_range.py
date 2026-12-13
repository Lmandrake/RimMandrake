"""Native wind instrument protocol; no power, weather or repair simulation."""
import copy
import importlib
import unittest

class Wind(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.M=importlib.import_module('home_wind_range')
    def test_complete_counterfactuals_and_repair_required(self):
        good=dict(clear_ratio=1.,gale_ratio=1.3,factor=1.3,battery_delta=50.,broken_power=0.,
            mtb0_broken=False,seeded_broken=True,unowned_broken=False,repaired=True)
        self.assertEqual(self.M.wind_faults(good),[])
        for key in good:
            bad=copy.deepcopy(good);bad.pop(key)
            with self.subTest(missing=key),self.assertRaises(self.M.G.Unmeasured):self.M.wind_faults(bad)
        for key,value in [('clear_ratio',1.3),('gale_ratio',1.1),('battery_delta',0.),('broken_power',1.),('mtb0_broken',True),('seeded_broken',False),('unowned_broken',True),('repaired',False)]:
            bad=copy.deepcopy(good);bad[key]=value;self.assertTrue(self.M.wind_faults(bad),key)
    def test_power_never_defaults_absent_fields_to_zero(self):
        # A battery is no power trader: the live row carries isPowerTrader false and no energyOutputPerTick (Steve1, 2026-12-13).
        rows=[dict(query='t',ok=True,thing=dict(id='t'),connected=True,netIndex=0,net=dict(currentStoredEnergy=10.),isPowerTrader=True,energyOutputPerTick=.01),
              dict(query='b',ok=True,thing=dict(id='b'),connected=True,netIndex=0,net=dict(currentStoredEnergy=10.),isPowerTrader=False)]
        self.assertEqual(self.M.power_rows(dict(rows=rows),['t','b'])[0]['energyOutputPerTick'],.01)
        for key in ('energyOutputPerTick','thing','net','connected','isPowerTrader'):
            bad=copy.deepcopy(rows);bad[0].pop(key)
            with self.subTest(key=key),self.assertRaises(self.M.G.Unmeasured):self.M.power_rows(dict(rows=bad),['t','b'])
        bad=copy.deepcopy(rows);bad[1].pop('isPowerTrader')
        with self.assertRaises(self.M.G.Unmeasured):self.M.power_rows(dict(rows=bad),['t','b'])
    def test_reader_never_manufactures_breakdown_or_repair(self):
        import ast
        tree=ast.parse(self.M.__loader__.get_source(self.M.__name__));reader=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='read')
        body=ast.unparse(reader)
        for forbidden in ('stage(', 'spawn_batch','comp_set','DoBreakdown','time_set_ticks','FinishJob'):
            self.assertNotIn(forbidden,body)
        self.assertIn('FixBrokenDownBuilding',body)

if __name__=='__main__':
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Wind))
    print('home wind worst=%d false accepts/missing protocol; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    raise SystemExit(not r.wasSuccessful())
