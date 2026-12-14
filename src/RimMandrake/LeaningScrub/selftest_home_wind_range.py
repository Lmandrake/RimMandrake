"""Native wind instrument protocol; no power, weather or repair simulation."""
import copy
import importlib
import unittest


def footprints_vanilla(names):
    """Sizes read from the installed Core defs: a hand-typed size could agree with a wrong layout."""
    import sys;from pathlib import Path;import xml.etree.ElementTree as ET
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Utils'));import game_paths
    sizes={}
    for path in (Path(game_paths.A_GAME_DIR)/'Data'/'Core'/'Defs').rglob('*.xml'):
        for d in ET.parse(path).getroot():
            if d.findtext('defName') in names and d.findtext('size'):sizes[d.findtext('defName')]=tuple(int(v) for v in d.findtext('size').strip('()').split(','))
    return sizes


def conduits_under_buildings(things,sizes):
    """Cells where staged PowerConduit lies inside a staged power building's rotation-North footprint
    (GenAdj.OccupiedRect). Staging allows that; the load's FullRefund spawn then wipes the building
    (Steve1 2026-12-13: WindTurbine191038 and Battery191040 refunded on load)."""
    wire={tuple(c) for spec in things.values() if spec.get('thing')=='PowerConduit' for c in (spec['at'] if isinstance(spec['at'],list) else [spec['at']])}
    clash=[]
    for key,spec in things.items():
        if spec.get('thing') not in sizes:continue
        for cx,cz in (spec['at'] if isinstance(spec['at'],list) else [spec['at']]):
            w,h=sizes[spec['thing']];x0,z0=cx-(w-1)//2,cz-(h-1)//2
            clash+=[(key,c) for c in sorted(wire) if x0<=c[0]<x0+w and z0<=c[1]<z0+h]
    return clash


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
    def test_power_sample_rejects_separate_native_networks(self):
        class Port:
            def call(self,tool,**args):
                if tool=='jawa/get_power_nets_batch':
                    return dict(rows=[
                        dict(ok=True,connected=True,thing=dict(id='t'),netIndex=0,net={},
                             isPowerTrader=True,energyOutputPerTick=.01),
                        dict(ok=True,connected=True,thing=dict(id='b'),netIndex=1,
                             net=dict(currentStoredEnergy=10.),isPowerTrader=False)])
                return dict(result='{"tick":1,"raw":1,"factor":1,"speed":1,"weather":"Clear"}')

        with self.assertRaisesRegex(self.M.G.Unmeasured,'same real network'):
            self.M._power(Port(),dict(ids=dict(turbine='t',battery='b')),{})

    def test_no_conduit_is_staged_under_the_turbine_or_battery(self):
        class Captured(Exception):pass
        class Session:
            def stage(self,cast,things,terrain):self.things=things;raise Captured()
        session=Session()
        with self.assertRaises(Captured):self.M.stage(session,dict(name='wind',rect=[14,98,48,48]))
        sizes=footprints_vanilla({'WindTurbine','Battery'});self.assertEqual({'WindTurbine','Battery'},set(sizes))
        self.assertEqual([],conduits_under_buildings(session.things,sizes))
        prefix='ls_home_wind_14_98_'
        wire=set(session.things[prefix+'wire']['at'])
        footprints=[]
        for key in ('turbine','battery'):
            spec=session.things[prefix+key]
            cx,cz=spec['at']
            width,height=sizes[spec['thing']]
            x,z=cx-(width-1)//2,cz-(height-1)//2
            footprints.append({(a,b) for a in range(x,x+width) for b in range(z,z+height)})

        def neighbors(cells):
            return {(x+dx,z+dz) for x,z in cells for dx,dz in ((1,0),(-1,0),(0,1),(0,-1))}

        reached=wire & neighbors(footprints[0])
        while True:
            expanded=reached | (wire & neighbors(reached))
            if expanded==reached:break
            reached=expanded
        self.assertTrue(reached & neighbors(footprints[1]),'no continuous conduit from turbine to battery')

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
