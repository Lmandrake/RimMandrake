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
    def test_dispatch_keeps_visual_and_missing_native_opportunities_honest(self):
        self._dispatch(False)
    def test_persistent_native_stop_failure_prevents_new_capture(self):
        self._dispatch(True)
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
