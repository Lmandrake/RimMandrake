"""Whole-loaded-world no-flight gate and stage-only owned-map cleanup."""
import copy
import importlib
import json
import unittest

def grounded_packet():
    return dict(schema=1,source="native_loaded_map_flights",complete=True,tick=10,current_map=7,maps=[dict(mapId=7,pawns=[])])


class Flights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.M=importlib.import_module('loaded_map_flights')
    def packet(self):return dict(schema=1,source='native_loaded_map_flights',complete=True,tick=10,current_map=7,maps=[dict(mapId=0,pawns=[]),dict(mapId=7,pawns=[dict(id='ground',flying=False,flight_capable=False),dict(id='native_flyer',flying=False,flight_capable=True)])])
    class Port:
        def __init__(self,packet):self.packet=copy.deepcopy(packet);self.writes=[]
        def call(self,tool,**kwargs):
            if tool=='jawa/static_call':return dict(success=True,result=json.dumps(self.packet))
            if tool=='jawa/pawn_force_incapacitate':
                self.writes.append(kwargs['pawn'])
                for m in self.packet['maps']:m['pawns']=[p for p in m['pawns'] if p['id']!=kwargs['pawn']]
                return dict(success=True)
            raise AssertionError(tool)
    def test_global_gate_sees_an_unsafe_noncurrent_greenroom(self):
        packet=self.packet();packet['maps'][1]['pawns']=[];packet['maps'][0]['pawns']=[dict(id='owner_flyer',flying=False,flight_capable=True)]
        port=self.Port(packet)
        with self.assertRaises(self.M.Unmeasured):self.M.require_clear(port)
        with self.assertRaises(self.M.Unmeasured):self.M.prune_current(port,7)
        self.assertEqual(port.writes,[])
    def test_stage_prunes_only_actual_owned_flyers_then_reads_back(self):
        port=self.Port(self.packet());record=self.M.prune_current(port,7)
        self.assertEqual(port.writes,['native_flyer']);self.assertEqual(record['removed'],['native_flyer'])
        self.assertEqual(self.M.require_clear(port)['maps'][1]['pawns'][0]['id'],'ground')
    def test_missing_or_foreign_flight_facts_never_mean_grounded(self):
        for change in ('schema','complete','flight_capable','flying','mapId'):
            packet=self.packet()
            if change in ('schema','complete'):packet.pop(change)
            elif change=='mapId':packet['maps'][1]['mapId']=0
            else:packet['maps'][1]['pawns'][0].pop(change)
            with self.assertRaises(self.M.Unmeasured):self.M.census(self.Port(packet))
    def test_wrong_map_or_incomplete_prune_refuses(self):
        with self.assertRaises(self.M.Unmeasured):self.M.prune_current(self.Port(self.packet()),8)
        class Ignored(self.Port):
            def call(self,tool,**kwargs):
                if tool=='jawa/pawn_force_incapacitate':return dict(success=True)
                return super().call(tool,**kwargs)
        with self.assertRaises(self.M.Unmeasured):self.M.prune_current(Ignored(self.packet()),7)

    def test_stage_cleanup_requires_all_original_owned_map_identities(self):
        class Maps(self.Port):
            def call(self,tool,**kwargs):
                if tool=='jawa/set_current_map':
                    self.packet['current_map']=kwargs['mapId'];return dict(success=True)
                if tool=='jawa/pawn_force_incapacitate':
                    owner=next(m['mapId'] for m in self.packet['maps'] if any(p['id']==kwargs['pawn'] for p in m['pawns']))
                    if owner!=self.packet['current_map']:raise AssertionError('foreign map pawn mutation')
                return super().call(tool,**kwargs)
        packet=self.packet()
        for i,row in enumerate(packet['maps']):row.update(tile=10+i,size=[250,250])
        packet['maps'][0]['pawns']=[dict(id='first_flyer',flying=False,flight_capable=True)]
        owned=[{k:m[k] for k in ('mapId','tile','size')} for m in packet['maps']]
        port=Maps(packet);record=self.M.prune_owned(port,owned)
        self.assertEqual(set(port.writes),{'native_flyer','first_flyer'})
        self.assertEqual(record['after']['current_map'],7)
        self.assertEqual(record['after']['tick'],packet['tick'])
        self.assertEqual(record['after']['maps'][1]['pawns'],[packet['maps'][1]['pawns'][0]])
        for bad in (owned[:1],[dict(owned[0],tile=99),owned[1]],[owned[0],dict(owned[1],size=[100,100])],[owned[0],owned[0]]):
            port=Maps(packet)
            with self.subTest(owned=bad),self.assertRaises(self.M.Unmeasured):self.M.prune_owned(port,bad)
            self.assertEqual(port.writes,[])

    def test_every_ordinary_range_clock_refuses_before_simulation(self):
        from types import SimpleNamespace
        import weather_plain_range as weather
        import colony_walk_range as colony
        import fire_accountability_range as property_
        import fire_family_range as fire
        for module in (weather,colony,property_,fire):
            for airborne in (False,True):
                packet=self.packet();packet['maps'][1]['pawns']=[]
                packet['maps'][0]['pawns']=[dict(id='foreign_flyer',flying=airborne,flight_capable=True)]
                class Session:
                    id='clock.integration'
                    def __init__(self):self.clocks=0
                    def _look(self,tool,**kwargs):
                        if tool=='jawa/static_call' and kwargs.get('type')==self_M.EDGE:
                            return dict(success=True,result=json.dumps(packet))
                        raise AssertionError('unexpected native call '+tool)
                    def run(self,**kwargs):
                        self.clocks+=1
                        return SimpleNamespace(why='hit',tick=11,tick_from=10,trace='protocol')
                self_M=self.M;session=Session()
                manifest=dict(rect=[0,0,192,192],stampers=[],actor='1',innocent='2')
                port=module.Port(session,manifest) if module is fire else module.Port(session)
                with self.subTest(module=module.__name__,airborne=airborne):
                    with self.assertRaises(self.M.Unmeasured):port.advance(1)
                    self.assertEqual(session.clocks,0)
        # Non-advance simulation helpers in weather_plain_range and
        # fire_family_range must also enter the common flight preflight gate.
        packet=self.packet();packet['maps'][1]['pawns']=[]
        packet['maps'][0]['pawns']=[dict(id='foreign_flyer',flying=False,flight_capable=True)]
        from selftest_weather_plain_range import native as weather_native
        class WalkSession:
            id='walk.clock.integration'
            def __init__(self):self.clocks=0
            def _look(self,tool,**kwargs):
                if tool=='jawa/static_call' and kwargs.get('type')==self.M.EDGE:
                    return dict(success=True,result=json.dumps(packet))
                if tool=='jawa/static_call' and kwargs.get('type')==weather.OBSERVER:
                    row=weather_native();row['pawns']=[dict(id='original',x=1,z=2,roofed=False,dead=False,downed=False,mechanoid=False,hearing=1.,talking=1.,hediffs=[])]
                    return dict(success=True,result=json.dumps(row))
                if tool=='jawa/static_call' and kwargs.get('type')==fire.OBSERVER and kwargs.get('method')=='Snapshot':
                    return dict(success=True,result=json.dumps(dict(pawns=[dict(id='1',cell=[1,2])])))
                if tool=='jawa/ordered_job':return dict(success=True,accepted=True)
                raise AssertionError('unexpected native call '+tool)
            def run(self,**kwargs):
                self.clocks+=1
                return SimpleNamespace(why='hit',tick=11,tick_from=10,trace='protocol')
        WalkSession.M=self.M
        ws=WalkSession()
        with self.assertRaises(self.M.Unmeasured):weather._walk(weather.Port(ws),'original',[3,4])
        self.assertEqual(ws.clocks,0)
        fs=WalkSession()
        fport=fire.Port(fs,dict(rect=[0,0,192,192],stampers=[],actor='1',innocent='2'))
        with self.assertRaises(self.M.Unmeasured):fport.walk('1',[3,4])
        self.assertEqual(fs.clocks,0)
        from unittest.mock import patch
        import contextlib
        ms=WalkSession()
        mport=fire.Port(ms,dict(rect=[0,0,192,192],stampers=[],actor='1',innocent='2',lighter_cell=[1,2],ignite='Grass1',blaze=[10,10,3,4],escape=[20,20],further=[30,30]))
        with patch.object(mport,'reload'),patch.object(mport,'walk'),patch.object(mport,'release'),patch.object(mport,'capture',return_value=contextlib.nullcontext({})):
            with self.assertRaises(self.M.Unmeasured):fire.maker(mport,'base')
        self.assertEqual(ms.clocks,0)

def main():
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Flights))
    print('loaded map flight gate worst=%d broken protocols; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    return 0 if r.wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
