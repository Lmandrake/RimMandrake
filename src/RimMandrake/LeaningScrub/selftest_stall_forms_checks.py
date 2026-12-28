"""Offline instrument tests; synthetic packets never establish live acceptance.

Supports sc_stall_wait (stall_freeze/stall_wait), sc_stall_predation
(stall_hunter/stall_predation), ix_conceal_hunt, sc_sleeper and sc_smother_claim
(smother_craft/smother_claim)."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
KINDS = ('stall_wait', 'stall_predation', 'ix_conceal_hunt', 'sleeper', 'smother_claim')
try:
    import check_stall_forms as C
except ImportError:
    print('worst=5 missing check instruments; limit=0; cases=5', flush=True)
    sys.exit(1)


def base_fixture(kind, origin=100, suffix='1', growth=.25, days=120):
    def arm(name, **kw):
        return dict(name=name, actor='actor'+suffix, tick_from=origin,
                    tick_to=origin+6000, **kw)
    if kind == 'stall_wait':
        return [arm(n, enabled=n!='off', master=n!='master_off', stall=n not in ('normal','recovery'),
                    eligible=n!='large', busy=n in ('feed','flee'),
                    job_before=n if n in ('feed','flee') else 'wander',
                    job_after=n if n in ('feed','flee') else 'wait' if n=='small' else 'wander',
                    job_id_before='job'+suffix, job_id_after='job'+suffix,
                    distance=0 if n=='small' else 3, progress=1,
                    forced=False, blocked=False)
                for n in ('small','large','feed','flee','normal','off','master_off','recovery')]
    if kind in ('stall_predation','ix_conceal_hunt'):
        names = ('visible','hidden','unreachable','off','master_off','normal','busy') if kind=='stall_predation' else ('bare','covered_still','covered_moving','lee','no_wall','busy')
        result=[]
        for n in names:
            hidden=n in ('hidden','covered_still','no_wall')
            yes=n in ('visible','bare','covered_moving','lee')
            result.append(arm(n, enabled=n!='off', master=n!='master_off', stall=n!='normal',
                idle=n!='busy', ripple=True, cover=n not in ('visible','bare'),
                moving=n=='covered_moving', lee=n=='lee', hidden=hidden,
                reachable=n!='unreachable', prey='prey'+suffix,
                job='PredatorHunt' if yes else 'feed' if n=='busy' else 'Wait',
                target='prey'+suffix if yes else None,
                source='RM_MapComponent_StallHunt' if yes else None, forced=False,
                distance_before=5, distance_after=1 if yes else 5,
                damage=[dict(source='actor'+suffix,target='prey'+suffix,amount=1)] if yes else [],
                preserved_busy=n=='busy', eligible_prey=True))
        return result
    if kind == 'sleeper':
        return [arm(n, enabled=n!='off', master=n!='master_off', grounded=n!='airborne',
                    eligible=n!='small', traffic=n!='no_traffic', venom_enabled=n!='damage_off',
                    damage_factor=0 if n=='zero' else 1, growth_before=growth, growth_after=growth,
                    old_stand='old'+suffix, awake_stand='awake'+suffix if n in ('wake','damage_off','zero') else None,
                    wake_count=1 if n in ('wake','damage_off','zero') else 0,
                    reloaded_stand='awake'+suffix if n in ('wake','damage_off','zero') else 'old'+suffix,
                    reload_extra_hits=0, natural=True,
                    victims=[dict(id='victim'+suffix, grounded=True, in_radius=True, dead=False)],
                    damage=[dict(target='victim'+suffix, source='awake'+suffix, amount=1, shared=True)] if n=='wake' else [])
                for n in ('wake','off','master_off','small','airborne','no_traffic','damage_off','zero')]
    result=[]
    for n in ('default','lower','upper','tuning','interrupted','retry','duplicate','off_new','master_off','held_due','invalid','overflow','insufficient'):
        duration=600 if n=='upper' else days if n=='tuning' else 120
        claim=n not in ('interrupted','off_new','master_off','invalid','overflow','insufficient')
        payout=claim and n!='held_due'
        result.append(arm(n, days=duration, duration=duration*60000, due=origin+duration*60000,
            default_days=120, min_days=120, max_days=600,
            enabled=n!='off_new', master=n!='master_off', material_sufficient=n!='insufficient',
            harvest_origin='harvest', craft_origin='tailoring', fiber=40, felt=15,
            blankets=['blanketA'+suffix,'blanketB'+suffix],
            consumed=['blanketA'+suffix] if claim else [], claims=1 if claim else 0,
            stand='stand'+suffix, claim_stand='stand'+suffix if claim else None,
            production_job=True, interrupted_before_consume=n=='interrupted', duplicate_order=n=='duplicate',
            reloaded_duration=duration*60000 if claim else None,
            reloaded_due=origin+duration*60000 if claim else None,
            tuning_after=600 if duration!=600 else 120,
            before_due_payouts=0, due_enabled=n!='held_due', due_payouts=1 if payout else 0,
            reenable_payouts=1 if n=='held_due' else 0, repeat_payouts=0,
            diagnosed=n in ('invalid','overflow'), converted=False,
            invalid_field='duration' if n=='invalid' else 'due' if n=='overflow' else None,
            invalid_value=-1 if n=='invalid' else 2147483648 if n=='overflow' else None))
    return result


def native_fixture(kind, *args, **kw):
    rows=base_fixture(kind,*args,**kw)
    for a in rows:
        a['coverage']=dict(source='native_stall_forms',phases=[dict(name='observed',tick_from=a['tick_from'],tick_to=a['tick_to'],limit=6000)],
            opportunities=[dict(kind={'stall_wait':'native_job_tick','stall_predation':'native_hunt_tick','ix_conceal_hunt':'native_hunt_tick','sleeper':'native_sleeper_tick','smother_claim':'native_smother_tick'}[kind],tick=a['tick_from']+1,actor=a['actor'])])
        a['job_events']=[]
    if kind=='sleeper':
        for a in rows:
            a.update(reload_tick=a['tick_to']-30,reload_observed_to=a['tick_to'])
            a['coverage']['opportunities'].append(dict(kind='native_sleeper_tick',actor=a['actor'],tick=a['tick_to']))
    if kind=='smother_claim':
        for a in rows:
            yes=a['claims']==1
            a.update(start=a['tick_from']+600 if yes else -1,scheduled_duration=2500 if yes else 0,proof_scale=2500/(a['days']*60000),
                duration=a['duration'] if yes else 0,due=a['tick_from']+3100 if yes else -1,
                reloaded_start=a['tick_from']+600 if yes else None,reloaded_scheduled_duration=2500 if yes else None,
                reloaded_due=a['tick_from']+3100 if yes else None,production_job=a['name']!='insufficient',
                craft_attempt=dict(success=False) if a['name']=='insufficient' else None,
                craft_inputs=dict(fiber=0,felt=0) if a['name']=='insufficient' else None)
    if kind in ('stall_predation','ix_conceal_hunt'):
        for a in rows:
            a.update(job_id_before='busy1' if a['name']=='busy' else 'wait1',job_id_after='busy1' if a['name']=='busy' else 'hunt1' if a['damage'] else 'wait1',
                hunt_job_id='hunt1' if a['damage'] else None,hunt_start_tick=a['tick_from']+1 if a['damage'] else None,
                hunt_start_sequence=1 if a['damage'] else None,wind_pair=None)
            a['cover']=a['name'] in ('hidden','covered_still','covered_moving','lee','no_wall')
            a['moving']=a['name'] in ('covered_moving','lee')
            for d in a['damage']:d.update(source_job='PredatorHunt',source_job_id='hunt1',tick=a['tick_from']+2,sequence=2)
            if a['name'] in ('lee','no_wall'):
                a['wind_pair']=dict(actor=a['actor'],prey=a['prey'],weather='Clear',moving=True,cover=True,lee=a['name']=='lee',hidden=a['name']!='lee',tick=a['tick_from'],source='native_ripple_tick',ripple=True,lean=True,windbreak=True,body_size=.2)
    return rows


fixture=native_fixture

class Instruments(unittest.TestCase):
    def test_native_semantics(self):
        # These are independent normalized native facts, not proposed gameplay.
        for kind in KINDS:self.assertEqual(C.offences(kind,native_fixture(kind)),[],kind)
        claim=native_fixture('smother_claim')
        self.assertEqual(C.offences('smother_claim',claim),[])
        sleeper=native_fixture('sleeper')
        for a in sleeper:
            if not a['wake_count']:a['growth_after']=min(1,a['growth_before']+.01)
        self.assertEqual(C.offences('sleeper',sleeper),[])
        wait=native_fixture('stall_wait');feed=next(a for a in wait if a['name']=='feed')
        feed.update(job_after='wander',job_id_after='next',distance=0,progress=1,
            job_events=[dict(kind='job_end',actor=feed['actor'],job_id=feed['job_id_before'],condition='Succeeded',tick=200,sequence=1)])
        self.assertEqual(C.offences('stall_wait',wait),[])
        for a in native_fixture('stall_predation'):
            a['tick_to']=a['tick_from']+500
            a['coverage']['phases'][0]['tick_to']=a['tick_to']
            C.check_arm('stall_predation',a)

    def test_native_evidence_faults(self):
        cases=[('smother_claim','default','scheduled_duration',1),('smother_claim','default','reloaded_start',0),
            ('smother_claim','off_new','duration',7200000),('smother_claim','insufficient','craft_inputs',dict(fiber=40,felt=15)),
            ('sleeper','wake','reload_observed_to',6070),('sleeper','off','wake_count',1),
            ('stall_predation','visible','damage',[dict(source='actor1',target='prey1',amount=1,source_job='Wait',source_job_id='hunt1',tick=102,sequence=2)]),
            ('ix_conceal_hunt','lee','wind_pair',None)]
        for kind,name,key,value in cases:
            rows=fixture(kind);next(a for a in rows if a['name']==name)[key]=value
            self.assertTrue(C.offences(kind,rows),(kind,name,key))
        for kind in KINDS:
            rows=fixture(kind);rows[0]['coverage']['opportunities']=[]
            self.assertTrue(C.offences(kind,rows),kind)
            rows=fixture(kind);rows[0]['coverage']['phases'][0]['limit']=6001
            self.assertTrue(C.offences(kind,rows),kind)
        rows = fixture('stall_predation')
        visible = next(a for a in rows if a['name'] == 'visible')
        visible['damage'][0]['source_job_id'] = 'earlier_hunt'
        self.assertTrue(C.offences('stall_predation', rows), 'damage from a different hunt job')
        for condition in ('InterruptForced','Incompletable','Errored'):
            rows=fixture('stall_wait');a=next(a for a in rows if a['name']=='feed')
            a['job_events']=[dict(kind='job_end',actor=a['actor'],job_id=a['job_id_before'],condition=condition,tick=200,sequence=1)]
            self.assertTrue(C.offences('stall_wait',rows),condition)
        print('native-facts worst=0 accepted faults; limit=0; cases=22',flush=True)

    def test_registered_entries(self):
        utils=HERE.parent/'Utils'
        code=f"""
import sys
sys.path[:0]={[str(utils),str(utils/'modcheck')]!r}
from runner import load_validation
from suite import TestContext
expected={['scene_'+k for k in KINDS]!r}
chains=dict(load_validation({str(HERE)!r}).chains)
assert all(k in chains for k in expected), sorted(set(expected)-chains.keys())
for k in expected:
 t=TestContext(None,anchor=(0,0))
 chains[k](t)
 assert t.components and all(c.verdict=='UNMEASURED' for c in t.components), [(c.verdict,c.detail) for c in t.components]
"""
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(subprocess.run([sys.executable,'-c',code],cwd=tmp).returncode,0)

    def test_generated_regimes(self):
        count=0
        for kind in KINDS:
            for origin in (0,100,10000000):
                for growth in (0,.49,.5,1):
                    for days in (120,121,600):
                        self.assertEqual(C.offences(kind,fixture(kind,origin,str(count),growth,days)),[],kind)
                        count+=1
        print(f'generated worst=0 violations; limit=0; cases={count}',flush=True)

    def test_every_channel_is_required(self):
        count=0
        for kind in KINDS:
            arms=fixture(kind)
            self.assertTrue(C.offences(kind,arms[:-1]))
            self.assertTrue(C.offences(kind,arms+[arms[0]]))
            for i,a in enumerate(arms):
                for key in a:
                    broken=copy.deepcopy(arms); del broken[i][key]
                    self.assertTrue(C.offences(kind,broken),(kind,a['name'],key))
                    count+=1
        print(f'missing-channel worst=0 undetected omissions; limit=0; cases={count}',flush=True)

    def test_corruptions(self):
        cases={
            'stall_wait': [('small','distance',1),('small','blocked',True),('small','forced',True),('feed','job_id_after','other'),('normal','distance',0),('large','job_after','wait'),('recovery','distance',0)],
            'stall_predation': [('visible','target','other'),('visible','source','vanilla'),('visible','forced',True),('visible','damage',[]),('visible','distance_after',5),('hidden','job','PredatorHunt'),('unreachable','target','prey1'),('busy','preserved_busy',False)],
            'ix_conceal_hunt': [('lee','hidden',True),('covered_still','hidden',False),('bare','ripple',False),('covered_moving','damage',[]),('busy','preserved_busy',False)],
            'sleeper': [('wake','growth_after',.5),('wake','wake_count',2),('wake','damage',[]),('damage_off','damage',[dict(source='awake1',target='victim1',amount=1,shared=True)]),('zero','wake_count',0),('wake','reload_extra_hits',1),('wake','natural',False),('wake','reloaded_stand','other')],
            'smother_claim': [('default','default_days',30),('upper','duration',120*60000),('tuning','reloaded_due',1),('interrupted','consumed',['blanketA1']),('duplicate','claims',2),('held_due','due_payouts',1),('held_due','reenable_payouts',0),('default','repeat_payouts',1),('default','craft_origin','spawn'),('default','fiber',39),('invalid','diagnosed',False),('overflow','converted',True),('invalid','invalid_value',7200000),('insufficient','claims',1)]}
        count=0
        for kind,mutations in cases.items():
            for name,key,value in mutations:
                arms=fixture(kind)
                next(a for a in arms if a['name']==name)[key]=value
                self.assertTrue(C.offences(kind,arms),(kind,name,key));count+=1
        print(f'corruption worst=0 missed faults; limit=0; cases={count}',flush=True)

    def test_claim_due_fits_engine_clock(self):
        arms = fixture('smother_claim')
        arm = next(a for a in arms if a['name'] == 'default')
        for due, rejected in ((2147483647, False), (2147483648, True), (2154677000, True)):
            with self.subTest(due=due):
                start=due-arm['scheduled_duration']
                arm.update(start=start,tick_from=start-600,tick_to=min(due,2147483647),due=due,reloaded_start=start,reloaded_due=due)
                arm['coverage']['phases']=[dict(name='clock',tick_from=arm['tick_from'],tick_to=arm['tick_to'],limit=6000)]
                arm['coverage']['opportunities'][0]['tick']=arm['tick_from']+1
                self.assertEqual(bool(C.offences('smother_claim', arms)), rejected)

    def test_wake_requires_an_eligible_victim(self):
        arms = fixture('sleeper')
        wake = next(a for a in arms if a['name'] == 'wake')
        wake['victims'][0]['grounded'] = False
        wake['damage'] = []
        self.assertEqual(C.offences('sleeper', arms), ['wake: UNMEASURED no eligible wake victim'])

    def test_malformed_is_not_pass(self):
        for kind in KINDS:
            for data in (None,{},[],[None],[1],['bad']):
                self.assertTrue(C.offences(kind,data))
            self.assertEqual(C.evaluate(kind,None)['outcome'],'UNMEASURED')

    def test_sealed_identity(self):
        import types
        packet=dict(scene='sc_sleeper',build='build1',mod_list_hash='list1',look_id='look1',scene_fp='fp1')
        record=dict(look_id='look1',kind='live_game',scene='sc_sleeper',scene_fp='fp1',scope=['sleeper'],passed=['sleeper'])
        records=[record]
        judge=types.SimpleNamespace(valid_seal=lambda r:r.get('seal_ok',True),
            picture_look_valid=lambda r,b,m:b=='build1' and m=='list1',
            read_sealed_verdicts=lambda *a:records)
        with patch.dict(sys.modules,sealed_looks=judge):
            self.assertTrue(C.sealed_look('sleeper',packet))
            for field,value in dict(look_id='other',kind='offline',scene='sc_other',scene_fp='other',
                                    scope=[],passed=['other'],void=True,seal_ok=False).items():
                records[:]=[dict(record,**{field:value})]
                self.assertFalse(C.sealed_look('sleeper',packet),(field,value))
            records[:]=[record]
            for field in ('build','mod_list_hash'):
                self.assertFalse(C.sealed_look('sleeper',dict(packet,**{field:'other'})))
        print('seal identity worst=0 accepted stale or unsealed looks; limit=0; cases=11',flush=True)

    def test_packet_provenance(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); raw=root/'observations.json'; path=root/'packet.json'
            arms=fixture('sleeper');raw.write_text(json.dumps(arms))
            p=dict(scene='sc_sleeper',build='build1',mod_list_hash='list1',look_id='look1',scene_fp='fp1',
                   observations=raw.name,sha256=hashlib.sha256(raw.read_bytes()).hexdigest())
            path.write_text(json.dumps(p))
            with patch.object(C,'sealed_look',return_value=True):
                self.assertEqual(C.evaluate('sleeper',path)['outcome'],'PASS')
                self.assertEqual(C.evaluate('stall_wait',path)['outcome'],'UNMEASURED')
                raw.write_text('[]')
                self.assertEqual(C.evaluate('sleeper',path)['outcome'],'UNMEASURED')
                p['sha256']=hashlib.sha256(raw.read_bytes()).hexdigest();path.write_text(json.dumps(p))
                self.assertEqual(C.evaluate('sleeper',path)['outcome'],'UNMEASURED')
            raw.write_text(json.dumps(arms));p['sha256']=hashlib.sha256(raw.read_bytes()).hexdigest();path.write_text(json.dumps(p))
            with patch.object(C,'sealed_look',return_value=False):
                self.assertEqual(C.evaluate('sleeper',path)['outcome'],'UNMEASURED')


def main():
    result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Instruments))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__': sys.exit(main())
