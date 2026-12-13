"""Actual taking-spine receipts must agree with independently read native facts."""
import copy
import itertools
import unittest
from property_witness_protocol import taking
from selftest_loaded_map_flights import grounded_packet
from loaded_map_flights import EDGE
import json


def packet():
    observer=dict(id='3',map='1',cell=[0,1],alive=True,spawned=True,downed=False,awake=True,humanlike=True,
                  range_source=True,range_actor=True,los_source=True,los_actor=True)
    return dict(schema=1,source='property_spine',
        native=dict(tick=50,map='1',map_size=[250,250],population=1,complete=True,actor='1',thing='WoodLog9',source=[0,0],actor_cell=[2,0],
                    actor_present=True,property_enabled=True,shared_enabled=True,observers=[observer]),
        event=dict(tick=50,actor='1',thing='WoodLog9',authorized=False,witnesses=['3']),
        before=dict(acts=[],contacts=[]),after=dict(acts=[dict(id=1,kind='taking',tick=50,bookkeeping_maker='1',source=[0,0])],
            contacts=[dict(observer='3',act=1,identified=True,justified=50)]))


class TakingProtocol(unittest.TestCase):
    def test_port_accepts_completed_envelope_without_payload_success_and_refuses_failures(self):
        # rimworld/get_game_info carries no payload `success`; only its envelope says Completed (Steve1, 2026-12-13).
        import fire_accountability_range as R
        from types import SimpleNamespace
        info=dict(status='game_loaded',ticksGame=2,mapCount=1,selectedPawns=[],operation=dict(Status='Completed',Success=True))
        self.assertEqual(R.Port(SimpleNamespace(id='env.protocol',_look=lambda tool,**k:info)).call('rimworld/get_game_info'),info)
        for bad in (dict(success=False,operation=dict(Success=True)),dict(ticksGame=2),
                    dict(ticksGame=2,operation=dict(Success=False)),dict(ticksGame=2,operation='Completed'),None):
            with self.subTest(reply=bad),self.assertRaises(R.Unmeasured):
                R.Port(SimpleNamespace(id='env.protocol',_look=lambda tool,**k:bad)).call('rimworld/get_game_info')

    def test_actual_property_switch_restores_on_cancellation(self):
        import fire_accountability_range as R
        class Session:
            id='property.setting.protocol'
            def __init__(self):self.value=True;self.calls=[]
            def _look(self,tool,**args):
                self.calls.append((tool,args))
                if args['action']=='set':self.value=args['value']
                return dict(success=True,value=self.value)
        session=Session();p=R.Port(session)
        with self.assertRaises(KeyboardInterrupt):
            with p.setting(R.PROPERTY_SETTINGS,'perceptionEnabled',False):raise KeyboardInterrupt('cancel')
        self.assertEqual(str(session.value).lower(),'true')
        self.assertTrue(all(a['driver']==session.id for t,a in session.calls if a['action']=='set'))

    def test_accepted_goto_without_original_arrival_is_not_a_reading(self):
        import fire_accountability_range as R
        from types import SimpleNamespace
        class Session:
            id='property.walk.protocol'
            def _look(self,tool,**args):
                if tool=='jawa/static_call' and args.get('type')==EDGE:return dict(success=True,result=json.dumps(grounded_packet()))
                if tool=='jawa/ordered_job':return dict(success=True)
                return dict(success=True,result=dict(ok=True,native=dict(actor='1',thing='WoodLog9',map='1',actor_cell=[0,0]),store={}))
            def run(self,**args):return SimpleNamespace(why='hit',tick=10,tick_from=0)
        f=dict(thing='WoodLog9',actor='1',map='1',observers=['3'],bound=10)
        with self.assertRaises(R.Unmeasured):R.Port(Session()).walk('1',[1,1],f)

    def test_native_ignite_cleanup_preserves_cancellation_when_stop_refuses(self):
        import fire_accountability_range as R
        from unittest.mock import patch
        class Session:
            id='ignite.cancel.protocol'
            def _look(self,tool,**args):
                if tool=='jawa/list_things':return dict(success=True,things=[dict(id='grass1')] if args['defName']=='Plant_Grass' else [])
                if tool=='jawa/static_call' and args['method']=='Snapshot':
                    return dict(success=True,result=dict(ok=True,native=dict(actor='1',thing='WoodLog9',map='1'),store=dict(tick=50,map='1',acts=[])))
                if tool=='jawa/static_call' and args['method']=='StopWitness':return dict(success=False,error='native stop refused')
                if tool=='jawa/static_call' and args.get('type')==EDGE:return dict(success=True,result=json.dumps(grounded_packet()))
                if tool=='jawa/ordered_job':return dict(success=True)
                raise AssertionError(tool)
            def run(self,**args):raise KeyboardInterrupt('original cancellation')
        f=dict(thing='WoodLog9',actor='1',observers=['3'],bound=10,map='1')
        m=dict(grass='grass1',fire_rect=[0,0,5,5])
        with patch.object(R,'capture_start',return_value=dict(kind='witness')):
            with self.assertRaises(KeyboardInterrupt) as caught:R.Port(Session()).ignite(m,f)
        self.assertTrue(any('stop refused' in n for n in caught.exception.__notes__))

    def test_seven_arm_driver_uses_original_receipts_and_restores_switch(self):
        import fire_accountability_range as R
        class Port:
            def __init__(self):self.enabled=True;self.calls=[];self.tick=50;self.takes=0
            def walk(self,*args):self.calls.append(('walk',args))
            def pin(self,*args):self.calls.append(('pin',args))
            def get(self,type_,field):return 60 if field=='traceHorizon' else self.enabled
            def advance(self,ticks):self.tick+=ticks
            @__import__('contextlib').contextmanager
            def setting(self,type_,field,value):
                old=self.enabled;self.enabled=value
                try:yield
                finally:self.enabled=old
            def snapshot(self,f):
                return dict(native=dict(tick=self.tick),store=dict(tick=self.tick,map='1',acts=[],contacts=[],traces=[]))
            def call(self,tool,**args):
                self.calls.append((tool,args));self.takes+=1;p=packet()
                p['native']['thing']=p['event']['thing']=args['args'].split(';')[0]
                if self.takes==2:
                    p['native']['observers'][0]['humanlike']=False;p['event']['witnesses']=[];p['after']['contacts']=[]
                if self.takes==3:
                    p['native']['observers'][0]['los_source']=False;p['event']['witnesses']=[];p['after']['contacts']=[]
                if not self.enabled:
                    p['native']['property_enabled']=False;p['event']['witnesses']=None;p['after']=copy.deepcopy(p['before'])
                return dict(success=True,result=p)
            def ignite(self,m,f):
                before=dict(tick=self.tick,map='1',acts=[])
                after=dict(tick=self.tick+1,map='1',acts=[dict(id=8,kind='fire',tick=self.tick+1,bookkeeping_maker='1',source=[4,4])])
                raw=dict(active=False,overflow=False,acts=[dict(kind='fire',tick=self.tick+1,maker='1',map='1',source=[4,4],maker_present=True)],frames=[dict(tick=self.tick+1)])
                return dict(before=before,after=after,raw=raw)
        f=dict(thing='WoodLog9',actor='1',observers=['3'],bound=10,map='1')
        m=dict(ids=dict(actor='1',observer='3'),fixtures={k:dict(f) for k in ('humanlike_taking','animal_only','no_los')},
               parking=[70,85],human_cell=[11,14],animal_cell=[47,14],blocked_cell=[11,54],observer_cell=[14,16],fire_cell=[47,54])
        p=Port();result=R.run(p,m)
        self.assertEqual(result['outcome'],'PASS',result)
        self.assertEqual([a['name'] for a in result['arms']],list(R.ARMS))
        self.assertEqual(p.takes,5);self.assertTrue(p.enabled)
        self.assertEqual(result['arms'][0]['packet']['event']['actor'],'1')
        self.assertFalse(result.get('whole_fire_bar_acceptance',True))
        class Substituted(Port):
            def call(self,*args,**kw):
                result=super().call(*args,**kw);p=result['result']
                p['native']['actor']=p['event']['actor']='9'
                for act in p['after']['acts']:act['bookkeeping_maker']='9'
                return result
        self.assertNotEqual(R.run(Substituted(),m)['outcome'],'PASS','runner must preserve original-identity refusal')

    def test_stage_prepares_walls_before_cast_and_claims_before_save(self):
        import fire_accountability_range as R
        from types import SimpleNamespace
        class Session:
            id='property.range.protocol'
            def __init__(self):self.calls=[];self.next=10;self.pawns={}
            def stage(self,**args):
                self.calls.append(('stage',copy.deepcopy(args)));made={}
                for alias,row in args.get('cast',{}).items():
                    self.next+=1;pid='Human'+str(self.next)
                    self.pawns[pid]=dict(thingId=pid,thingIdNumber=self.next,position=dict(zip(('x','z'),row['at'])))
                    made[alias]=SimpleNamespace(id=pid,state='ok')
                for alias,row in args.get('things',{}).items():
                    self.next+=1;made[alias]=SimpleNamespace(id='Bench'+str(self.next),state='ok')
                return made
            def _look(self,tool,**args):
                self.calls.append((tool,copy.deepcopy(args)))
                if tool=='jawa/map_info':return dict(success=True,mapId=1)
                if tool=='jawa/mod_settings_field':return dict(success=True,value=5 if args['field']=='witnessRadius' else True)
                if tool=='jawa/get_defs':return dict(success=True,defs=[dict(defName=n.split('/')[1],found=True,fields=dict(saveCompressible=False)) for n in args['defs'].split(';')])
                if tool=='jawa/get_pawns_batch':return dict(success=True,rows=[dict(ok=True,pawn=self.pawns[pid]) for pid in args['pawns'].split(',')])
                if tool=='jawa/list_pawns':return dict(success=True,pawns=list(self.pawns.values()))
                if tool=='jawa/static_call':
                    item,owner=args['args'].split(';');return dict(success=True,result=dict(ok=True,thing=item,owner=owner))
                if tool=='jawa/list_things':return dict(success=True,things=[dict(id='Grass1')])
                if tool in ('jawa/set_plants','jawa/pawn_need','jawa/set_draft','jawa/pen_pin','jawa/map_commit'):return dict(success=True)
                raise AssertionError('unknown stage API '+tool)
        session=Session();staged=R.stage(session,dict(name='fire',rect=[0,0,96,96]))
        stages=[(i,args) for i,(tool,args) in enumerate(session.calls) if tool=='stage']
        self.assertEqual(len(stages),2)
        self.assertIn('sealed_walls',stages[0][1]['things'])
        self.assertFalse(stages[0][1].get('cast'))
        self.assertTrue(stages[1][1]['cast'])
        seeds=[args for tool,args in session.calls if tool=='jawa/static_call']
        self.assertEqual(len(seeds),3);self.assertTrue(all(a['method']=='SeedOwner' for a in seeds))
        self.assertEqual(set(staged['arms']),set(R.ARMS))
        self.assertEqual(staged['radius'],5)
        self.assertNotIn('rimworld/save_game',[tool for tool,args in session.calls])
        self.assertNotIn('Take',[a['method'] for a in seeds])

    def test_physical_arms_require_their_observed_opportunities(self):
        import fire_accountability_range as R
        p=packet()
        self.assertEqual(R.physical('humanlike_taking',p)['outcome'],'PASS')
        self.assertEqual(R.physical('animal_only',p)['outcome'],'UNMEASURED')
        animal=packet();animal['native']['observers'][0]['humanlike']=False
        animal['event']['witnesses']=[];animal['after']['contacts']=[]
        self.assertEqual(R.physical('animal_only',animal)['outcome'],'PASS')
        self.assertEqual(R.physical('no_los',animal)['outcome'],'UNMEASURED')
        blocked=packet();blocked['native']['observers'][0]['los_source']=False
        blocked['event']['witnesses']=[];blocked['after']['contacts']=[]
        self.assertEqual(R.physical('no_los',blocked)['outcome'],'PASS')
        blocked['event']['witnesses']=['3']
        self.assertEqual(R.physical('no_los',blocked)['outcome'],'FAIL')

    def test_expiry_keeps_historical_receipt_and_requires_native_deadline(self):
        import fire_accountability_range as R
        original=packet();before=copy.deepcopy(original)
        later=dict(tick=120,map='1',acts=[],contacts=[],traces=[])
        self.assertEqual(R.expiry(original,later,120)['outcome'],'PASS')
        self.assertEqual(original,before)
        for changed in (dict(later,tick=119),dict(later,acts=original['after']['acts']),
                        dict(later,contacts=original['after']['contacts']),dict(later,map='2')):
            self.assertNotEqual(R.expiry(original,changed,120)['outcome'],'PASS')

    def test_actual_fire_tap_and_typed_event_cannot_cross_attribute(self):
        import fire_accountability_range as R
        before=dict(tick=50,map='1',acts=[])
        typed=dict(id=8,kind='fire',tick=51,bookkeeping_maker='1',source=[4,4])
        after=dict(tick=51,map='1',acts=[typed])
        raw=dict(active=False,overflow=False,acts=[dict(kind='fire',tick=51,maker='1',map='1',source=[4,4],maker_present=True)],frames=[dict(tick=51)])
        self.assertEqual(R.fire_reading(before,after,raw,'1')['outcome'],'PASS')
        for mutate in ('kind','actor','tick','missing','overflow','frames','substitutedmap'):
            a,b,c=copy.deepcopy(before),copy.deepcopy(after),copy.deepcopy(raw)
            if mutate=='kind':b['acts'][0]['kind']='taking'
            elif mutate=='actor':c['acts'][0]['maker']='9'
            elif mutate=='tick':c['acts'][0]['tick']=52
            elif mutate=='missing':c['acts']=[]
            elif mutate=='overflow':c['overflow']=True
            elif mutate=='frames':c['frames']=[]
            else:b['map']='2'
            self.assertNotEqual(R.fire_reading(a,b,c,'1')['outcome'],'PASS',mutate)

    def test_native_taking_driver_retains_receipt_and_independent_channels(self):
        import fire_accountability_range as R
        class Port:
            def __init__(self):self.calls=[]
            def call(self,tool,**args):
                self.calls.append((tool,args))
                return dict(success=True,result=copy.deepcopy(packet()))
        port=Port()
        result=R.take(port,dict(thing='WoodLog9',actor='1',observers=['3'],bound=10))
        self.assertEqual(result['check']['outcome'],'PASS')
        self.assertEqual(result['packet'],packet())
        self.assertEqual(port.calls,[('jawa/static_call',dict(type=R.PROPERTY,method='Take',args='WoodLog9;1;10;3'))])

    def test_native_taking_driver_never_fills_missing_or_corrupt_channels(self):
        import fire_accountability_range as R
        class Port:
            def __init__(self,value):self.value=value
            def call(self,*args,**kw):return dict(success=True,result=self.value)
        for key in ('native','event','after'):
            p=packet();p.pop(key)
            self.assertEqual(R.take(Port(p),dict(thing='WoodLog9',actor='1',observers=['3'],bound=10))['check']['outcome'],'UNMEASURED')
        p=packet();p['event']['actor']='wrong'
        self.assertEqual(R.take(Port(p),dict(thing='WoodLog9',actor='1',observers=['3'],bound=10))['check']['outcome'],'FAIL')

    def test_taking_opportunity_cannot_be_substituted(self):
        import fire_accountability_range as R
        class Port:
            def call(self,*args,**kw):return dict(success=True,result=packet())
        for key,value in (('actor','different_actor'),('thing','different_original_thing')):
            f=dict(thing='WoodLog9',actor='1',observers=['3'],bound=10);f[key]=value
            self.assertEqual(R.take(Port(),f)['check']['outcome'],'UNMEASURED')

    def test_real_receipt_and_large_target_touch(self):
        self.assertEqual(taking(packet())['outcome'],'PASS')

    def test_each_native_reporting_gate(self):
        for key in ('alive','spawned','awake','humanlike','range_source','range_actor','los_source','los_actor'):
            with self.subTest(gate=key):
                p=packet();p['native']['observers'][0][key]=False;p['event']['witnesses']=[];p['after']['contacts']=[]
                if key=='spawned':p['native']['population']=0
                self.assertEqual(taking(p)['outcome'],'PASS')
                p['event']['witnesses']=['3'];self.assertEqual(taking(p)['outcome'],'FAIL')
        p=packet();p['native']['observers'][0]['map']='2';p['native']['population']=0;p['event']['witnesses']=[];p['after']['contacts']=[]
        self.assertEqual(taking(p)['outcome'],'PASS')
        p['event']['witnesses']=['3'];self.assertEqual(taking(p)['outcome'],'FAIL')

    def test_store_actor_kind_clock_and_receipt_are_independent(self):
        for scope,key,value in [('event','actor','9'),('event','thing','WrongItem'),('event','tick',51),
                                ('act','kind','fire'),('act','bookkeeping_maker','9'),('act','tick',51),
                                ('act','source',[9,9]),('contact','observer','9'),('contact','identified',False),
                                ('contact','justified',51)]:
            with self.subTest(scope=scope,key=key):
                p=packet();row=p['after']['acts'][0] if scope=='act' else p['after']['contacts'][0] if scope=='contact' else p['event']
                row[key]=value;self.assertEqual(taking(p)['outcome'],'FAIL')

    def test_missing_native_channel_never_passes(self):
        for key in ('native','event','before','after'):
            p=packet();p.pop(key);self.assertEqual(taking(p)['outcome'],'UNMEASURED')
        p=packet();p['source']='fixture';self.assertEqual(taking(p)['outcome'],'UNMEASURED')
        p=packet();p['native']['observers'][0].pop('los_actor');self.assertEqual(taking(p)['outcome'],'UNMEASURED')

    def test_native_census_cannot_drop_a_potential_reporter(self):
        p=packet();p['native']['observers']=[];p['event']['witnesses']=[];p['after']['contacts']=[]
        self.assertEqual(taking(p)['outcome'],'UNMEASURED')
        p=packet();p['native']['complete']=False;self.assertEqual(taking(p)['outcome'],'UNMEASURED')
        p=packet();p['native']['source']=None;p['after']['acts'][0]['source']=None
        self.assertEqual(taking(p)['outcome'],'UNMEASURED')

    def test_disabled_and_authorized_conditions_remain_distinct(self):
        for field in ('property_enabled','shared_enabled'):
            p=packet();p['native'][field]=False;p['event']['witnesses']=None;p['after']=copy.deepcopy(p['before'])
            self.assertEqual(taking(p)['outcome'],'PASS')
        p=packet();p['event']['authorized']=True;self.assertEqual(taking(p)['outcome'],'UNMEASURED')


def main():
    class Count(unittest.TextTestResult):
        def __init__(self,*args,**kw):super().__init__(*args,**kw);self.subcases=0
        def addSubTest(self,test,subtest,error):self.subcases+=1;super().addSubTest(test,subtest,error)
    result=unittest.TextTestRunner(resultclass=Count).run(unittest.defaultTestLoader.loadTestsFromTestCase(TakingProtocol))
    print('property native protocol worst=%d false accepts or refusals; limit=0; cases=%d'%(len(result.errors)+len(result.failures),result.testsRun+result.subcases))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':raise SystemExit(main())
