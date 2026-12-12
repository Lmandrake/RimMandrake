"""Synthetic challenges for sc_vine_contact, sc_walking, sc_weeper; never live evidence."""
from contextlib import nullcontext, redirect_stdout
import copy
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import subprocess
import struct
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
try:
    import check_vines as C
except ImportError:
    print('worst=3 missing instruments; limit=0; cases=3',flush=True)
    sys.exit(1)
KINDS=('vine_contact','walking','weeper')


def base(name, origin=100):
    return dict(name=name,actor='vine1',tick_from=origin,tick_to=origin+6000,phases=[[origin,origin+6000]],natural=True)


def fixture(kind, origin=100, shift=0):
    if kind=='vine_contact':
        rows=[]
        for form in C.FORMS:
            path='none' if form in ('RM_HollowVenomvine','RM_SleeperVenomvine') else 'marked' if form in ('RM_WalkingVenomvine','RM_SwornVenomvine') else 'shared'
            free=None if form=='RM_SleeperVenomvine' else 1.2 if form=='RM_HollowVenomvine' else .8
            block=None if form=='RM_SleeperVenomvine' else 1.5
            for size in C.sizes(free,block):
                for regime in C.CONTACT_REGIMES:
                    growth=.05 if regime=='young' else (.2 if form=='RM_SwornVenomvine' else .5) if regime=='armed' else 1
                    barrier=block is not None and regime!='pass_off'
                    band='blocked' if barrier and size>block else 'thread' if barrier and size>free else 'free'
                    hurts=path!='none' and growth>=(.2 if form=='RM_SwornVenomvine' else .5) and regime not in ('immune','airborne','contact_off','zero') and not(path=='marked' and regime=='smothered')
                    a=base(regime,origin)
                    a.update(form=form,path=path,free=free,block=block,min_growth=None if path=='none' else .2 if form=='RM_SwornVenomvine' else .5,
                        body=size,growth=growth,contact_enabled=regime!='contact_off',pass_enabled=regime!='pass_off',
                        grounded=regime!='airborne',immune=regime=='immune',smothered=regime=='smothered',marked=False,
                        multiplier=0 if regime=='zero' else 1,lethal=regime!='nonlethal',
                        band=band,crossed=band!='blocked',path_cells=[] if band=='blocked' else [[shift,0],[shift+1,0],[shift+2,0]],
                        lane=[shift+1,0],bare_ticks=100,travel_ticks=None if band=='blocked' else 400 if band=='thread' else 100,
                        resident='pawn1',residence_ticks=30,scratch_amount=None if path=='none' else 3,
                        hits=[dict(source='vine1',target='pawn1',damage_def='RM_VenomvineScratch',amount=3,tick=origin+15)] if hurts else [],
                        wound_delta=3 if hurts else 0,venom_delta=.01 if hurts else 0,venom_source='vine1' if hurts else None,
                        dead=False,venom_after=.99 if regime=='nonlethal' and hurts else .01 if hurts else 0,lethal_severity=1)
                    rows.append(a)
        return rows
    if kind=='walking':
        rows=[]
        for n in C.WALK_REGIMES:
            positive=n in ('natural','trim','edge','connected')
            a=base(n,origin)
            a.update(master=n!='master_off',enabled=n!='off',cap=4 if n=='cap' else 20,
                trimmed=n=='trim',connected_smother=n=='connected',wind=[1,0],steps=[])
            for i in range(2):
                tick=origin+2500*i+1
                source='separate' if n=='connected' else 'front'
                spawn=[dict(id=f'runner{i}',source=source,at=[shift+2+i,0],from_cell=[shift+i,0],growth=.05)] if positive else []
                trial=dict(id=f'tail{i}',growth=1,stand_cells=2,exposed=True,draw=.25,destroyed=True,cane=10) if positive and n!='connected' else None
                a['steps'].append(dict(tick=tick,was_gale=False,is_gale=n!='no_onset',direct=False,before=4,after=4+len(spawn)-(1 if trial else 0),
                    spawns=spawn,tail_trials=[trial] if trial else [],protected_before=['cell'],protected_after=['cell'],
                    smothered_ids=['front'] if n=='connected' else [],available=True))
            rows.append(a)
        return rows
    rows=[]
    for n in C.WEEP_REGIMES:
        active=n not in ('off','master_off','young')
        a=base(n,origin)
        counter=12 if n=='capped' else 0
        pool=dict(tick=origin+2000,cell=[shift+1,0],in_bounds=True,walkable=True,draw=.05,filth='RM_VenomPool')
        pollutes=active and n not in ('pollution_off','capped')
        additions=[dict(tick=origin+2000,cell=[shift+1,0],was_polluted=False,count=1)] if pollutes else []
        saved=counter+len(additions)
        a.update(master=n!='master_off',enabled=n!='off',pollution_enabled=n!='pollution_off',growth=.49 if n=='young' else .5,
            center=[shift,0],cap=12,before=counter,pools=[pool] if active else [],pollution=additions,
            opportunities=[dict(tick=origin+2000,cell=[shift+1,0],in_bounds=True,walkable=True,draw=.05)],
            saved=saved,loaded=saved,reload_tick=origin+3000,after=saved,post_pools=[dict(pool,tick=origin+4000)] if active else [],
            post_opportunities=[dict(pool,tick=origin+4000)],post_pollution=[],cleaned=[shift+1,0],
            description='Leaves venom pools and can poison nearby soil.',hazard_source='vine1',contact_damage=0 if n=='young' else 3,large_blocked=n!='master_off')
        # Before the post-reload opportunity all the remaining lifetime budget is consumed;
        # each success has an original timed pool and clean-cell pollution record.
        if pollutes:
            for i in range(1,12):
                cell=next(c for j,c in enumerate([[shift+dx,dz] for dx in range(-2,3) for dz in range(-2,3) if 0<dx*dx+dz*dz<=4 and (dx,dz)!=(1,0)]) if j==i-1)
                op=dict(tick=origin+2000+i,cell=cell,in_bounds=True,walkable=True,draw=.05)
                a['opportunities'].append(op);a['pools'].append(dict(op,filth='RM_VenomPool'))
                a['pollution'].append(dict(tick=op['tick'],cell=cell,was_polluted=False,count=i+1))
            a.update(saved=12,loaded=12,after=12)
        rows.append(a)
    return rows


class Instruments(unittest.TestCase):
    def test_loaded_float_precision_preserves_strict_bands(self):
        arms=fixture('vine_contact')
        for a in arms:
            for key in ('free','block','min_growth','body','growth'):
                if a[key] is not None:
                    a[key]=struct.unpack('f',struct.pack('f',a[key]))[0]
        self.assertEqual(C.offences('vine_contact',arms),[])
        row=next(a for a in arms if a['form']=='RM_WeeperVenomvine' and a['body']==1.5 and a['name']=='baseline')
        row['crossed']=False
        self.assertTrue(C.offences('vine_contact',arms))

    def test_threshold_equality_not_replaced_by_float_neighbor(self):
        arms=fixture('vine_contact')
        row=next(a for a in arms if a['form']=='RM_WeeperVenomvine' and a['body']==1.5 and a['name']=='baseline')
        row.update(body=1.5000001192092896,band='blocked',crossed=False,path_cells=[],travel_ticks=None)
        self.assertTrue(C.offences('vine_contact',arms))
        arms=fixture('vine_contact')
        row=next(a for a in arms if a['form']=='RM_WeeperVenomvine' and a['body']==.8 and a['name']=='baseline')
        row['body']=.7999999523162842
        self.assertTrue(C.offences('vine_contact',arms))

    def test_locked_form_census(self):
        expected={'RM_VenomvineThicket','RM_DrippingVenomvine','RM_TwitcherVenomvine',
            'RM_HollowVenomvine','RM_CrownVenomvine','RM_RearingVenomvine','RM_WalkingVenomvine',
            'RM_HoardVenomvine','RM_QuenchVenomvine','RM_SwornVenomvine','RM_SheddingVenomvine',
            'RM_StranglerVenomvine','RM_WeeperVenomvine','RM_SleeperVenomvine',
            'RM_SleeperVenomvineAwake','RM_LureVenomvine'}
        self.assertEqual(set(C.FORMS),expected)
        self.assertEqual(len(C.FORMS),16)

    def test_generated_valid_regions(self):
        cases=0
        for kind in KINDS:
            for origin in (0,100,10000000):
                for shift in (-50,0,50):
                    arms=fixture(kind,origin,shift)
                    self.assertEqual(C.offences(kind,arms),[],kind);cases+=len(arms)
        print(f'generated worst=0 violations; limit=0; cases={cases}',flush=True)

    def test_every_regime_and_field_required(self):
        cases=0
        for kind in KINDS:
            arms=fixture(kind)
            self.assertTrue(C.offences(kind,arms[:-1]))
            self.assertTrue(C.offences(kind,arms+[arms[0]]))
            # Full field omission across each distinct schema/regime (contact shares schema).
            samples=range(len(arms)) if kind!='vine_contact' else range(len(C.CONTACT_REGIMES))
            for i in samples:
                for field in arms[i]:
                    broken=copy.deepcopy(arms);del broken[i][field]
                    self.assertTrue(C.offences(kind,broken),(kind,field));cases+=1
        print(f'omissions worst=0 accepted missing channels; limit=0; cases={cases}',flush=True)

    def test_growth_regions_around_arming(self):
        cases=0
        for growth in (0,.01,.49999,.5,.50001,.999,1):
            arms=fixture('weeper')
            for a in arms:
                if a['name']=='young':a['growth']=min(growth,.49999)
                else:a['growth']=max(growth,.5)
            self.assertEqual(C.offences('weeper',arms),[],growth);cases+=len(arms)
        for gap in (.00001,.0001,.01):
            arms=fixture('vine_contact')
            for a in arms:
                threshold=a['min_growth'] or .5
                if a['name']=='young':a['growth']=threshold-gap
                elif a['name']!='armed':a['growth']=threshold+gap
            self.assertEqual(C.offences('vine_contact',arms),[],gap);cases+=len(arms)
        print(f'growth worst=0 wrong boundary regimes; limit=0; cases={cases}',flush=True)

    def test_absent_components_are_explicit(self):
        arms=fixture('vine_contact')
        self.assertEqual(C.offences('vine_contact',arms),[])
        for form,key,value in [('RM_SleeperVenomvine','free',.8),
                ('RM_SleeperVenomvine','block',1.5),('RM_HollowVenomvine','scratch_amount',3),
                ('RM_HollowVenomvine','min_growth',.5)]:
            broken=copy.deepcopy(arms)
            next(a for a in broken if a['form']==form)[key]=value
            self.assertTrue(C.offences('vine_contact',broken),(form,key))

    def test_contact_strict_threshold_and_each_form(self):
        arms=fixture('vine_contact')
        for form in C.FORMS:
            for body in (1.5,1.51):
                broken=copy.deepcopy(arms)
                row=next(a for a in broken if a['form']==form and a['body']==body and a['name']=='baseline')
                row['crossed']=not row['crossed']
                self.assertTrue(C.offences('vine_contact',broken),form)
        for delta in (-.0001,-.00001,0,.00001,.0001):
            self.assertEqual(C.band(1.5+delta,.8,1.5,True),'blocked' if delta>0 else 'thread')

    def test_contact_corruption_controls_and_attribution(self):
        arms=fixture('vine_contact')
        for name,field,value in [('baseline','hits',[]),('contact_off','wound_delta',3),('zero','venom_delta',1),
                ('baseline','path_cells',[]),('baseline','venom_source','other'),('nonlethal','dead',True),
                ('young','hits',[{}]),('pass_off','band','blocked'),('baseline','travel_ticks',1),('baseline','natural',False)]:
            broken=copy.deepcopy(arms);row=next(a for a in broken if a['form']=='RM_WeeperVenomvine' and a['body']==1 and a['name']==name)
            row[field]=value;self.assertTrue(C.offences('vine_contact',broken),(name,field))

    def test_walking_corruptions(self):
        for name,field,value in [('natural','spawns',[]),('connected','spawns',[]),('trim','spawns',[]),
                ('off','spawns',[{}]),('natural','direct',True),('natural','was_gale',True),
                ('natural','after',99),('roof','protected_after',[]),('natural','tail_trials',[])]:
            arms=fixture('walking');row=next(a for a in arms if a['name']==name);row['steps'][0][field]=value
            self.assertTrue(C.offences('walking',arms),(name,field))
        for field,value in [('growth',.5),('at',[9,0]),('source','front')]:
            arms=fixture('walking');row=next(a for a in arms if a['name']=='connected');row['steps'][0]['spawns'][0][field]=value
            self.assertTrue(C.offences('walking',arms),field)
        arms=fixture('walking');arms[0]['steps'][0]['tail_trials'][0]['cane']=0
        self.assertTrue(C.offences('walking',arms))

    def test_walking_all_wind_regions(self):
        cases=0
        for degree in range(0,360,5):
            angle=math.radians(degree);wind=[math.cos(angle),math.sin(angle)]
            arms=fixture('walking')
            for a in arms:
                a['wind']=wind
                for step in a['steps']:
                    for spawn in step['spawns']:
                        spawn['at']=[v+round(d*2) for v,d in zip(spawn['from_cell'],wind)]
            self.assertEqual(C.offences('walking',arms),[],degree);cases+=1
        print(f'wind worst=0 rejected valid grid headings; limit=0; cases={cases}',flush=True)

    def test_weeper_master_switch_releases_barrier(self):
        arms=fixture('weeper')
        self.assertEqual(C.offences('weeper',arms),[])
        next(a for a in arms if a['name']=='master_off')['large_blocked']=True
        self.assertTrue(C.offences('weeper',arms))

    def test_weeper_spends_budget_on_first_clean_successes(self):
        arms = fixture('weeper')
        active = next(a for a in arms if a['name'] == 'active')
        first = active['opportunities'][0]
        extra = dict(first, tick=active['opportunities'][-1]['tick'] + 1)
        active['opportunities'].append(extra)
        active['pools'].append(dict(extra, filth='RM_VenomPool'))
        self.assertEqual(C.offences('weeper', arms), [])

        # If the first clean cell was skipped, it is still clean at the extra opportunity.
        skipped = active['pollution'].pop(0)
        active['pollution'].append(dict(skipped, tick=extra['tick']))
        for count, event in enumerate(active['pollution'], 1):
            event['count'] = count
        self.assertTrue(C.offences('weeper', arms), 'accepted a skipped clean opportunity')

    def test_weeper_corruptions(self):
        for name,field,value in [('active','pools',[]),('active','loaded',0),('active','after',13),('active','description','Safe passage through this vine.'),
                ('young','contact_damage',3),('active','contact_damage',0),('active','large_blocked',False),('off','pools',[{}]),
                ('pollution_off','pollution',[{}]),('capped','post_pollution',[{}]),('active','post_pools',[])]:
            arms=fixture('weeper');next(a for a in arms if a['name']==name)[field]=value
            self.assertTrue(C.offences('weeper',arms),(name,field))
        for field,value in [('cell',[99,99]),('draw',.8),('filth','Dirt')]:
            arms=fixture('weeper');arms[0]['pools'][0][field]=value
            self.assertTrue(C.offences('weeper',arms),field)
        arms=fixture('weeper');arms[0]['pollution'][0]['was_polluted']=True
        self.assertTrue(C.offences('weeper',arms))

    def test_malformed_and_time_gaps(self):
        for kind in KINDS:
            for data in (None,{},[],[None],[{}]):self.assertTrue(C.offences(kind,data))
            for value in (None,[],[[100,200]],[[101,6100]],[[100,6200]]):
                arms=fixture(kind);arms[0]['phases']=value;self.assertTrue(C.offences(kind,arms))
            self.assertEqual(C.evaluate(kind,None)['outcome'],'UNMEASURED')

    def test_sealed_identity_and_explicit_bar_verdicts(self):
        for kind in KINDS:
            packet=dict(scene='sc_'+kind,build='b',mod_list_hash='m',look_id='l',scene_fp='f')
            record=dict(look_id='l',kind='live_game',scene='sc_'+kind,scene_fp='f',scope=C.BARS[kind],passed=C.BARS[kind])
            records=[record]
            judge=types.SimpleNamespace(valid_seal=lambda r:r.get('seal_ok',True),picture_look_valid=lambda r,b,m:b=='b' and m=='m',read_sealed_verdicts=lambda *a:records)
            with patch.dict(sys.modules,judge_beside=judge):
                self.assertTrue(C.sealed_look(kind,packet))
                for key,value in dict(look_id='x',kind='offline',scene='x',scene_fp='x',scope=[],passed=[],void=True,seal_ok=False).items():
                    records[:]=[dict(record,**{key:value})];self.assertFalse(C.sealed_look(kind,packet),(kind,key))
                records[:]=[record]
                for key in ('build','mod_list_hash'):self.assertFalse(C.sealed_look(kind,dict(packet,**{key:'x'})))

    def test_packet_provenance(self):
        for kind in KINDS:
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);raw=root/'observations.json';path=root/'packet.json'
                raw.write_text(json.dumps(fixture(kind)))
                packet=dict(scene='sc_'+kind,build='b',mod_list_hash='m',look_id='l',scene_fp='f',observations=raw.name,sha256=hashlib.sha256(raw.read_bytes()).hexdigest())
                path.write_text(json.dumps(packet))
                with patch.object(C,'sealed_look',return_value=True):
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'PASS')
                    raw.write_text('[]');self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')
                    packet['observations']='../escape.json';path.write_text(json.dumps(packet))
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')
                packet['observations']=raw.name;raw.write_text(json.dumps(fixture(kind)));path.write_text(json.dumps(packet))
                with patch.object(C,'sealed_look',return_value=False):self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')

    def test_entry_registration_and_absence(self):
        path=HERE/'validation_vines.py'
        for kind in KINDS:
            proc=subprocess.run([sys.executable,str(path),'scene_'+kind],capture_output=True,text=True)
            self.assertEqual(proc.returncode,1,proc.stdout+proc.stderr)
            reading=json.loads(proc.stdout);self.assertEqual(reading['outcome'],'UNMEASURED')
            self.assertTrue({'worst','limit','cases'}<=reading.keys())
        spec=importlib.util.spec_from_file_location('validation_vines_test',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        self.assertEqual(set(dict(module.suite.chains)),{'scene_'+k for k in KINDS})

        for kind in KINDS:
            scene = 'scene_' + kind
            evidence = f'/captured/{kind}/packet.json'
            reading = dict(outcome='PASS', worst=0, limit=0, cases=1)
            with self.subTest(scene=scene, entry='cli'):
                with patch.object(module, 'evaluate', return_value=reading) as evaluate, redirect_stdout(io.StringIO()):
                    self.assertEqual(module.main([scene, '--evidence', evidence]), 0)
                evaluate.assert_called_once_with(kind, evidence)
            with self.subTest(scene=scene, entry='chain'):
                context = types.SimpleNamespace(vines_evidence=evidence, component=lambda name: nullcontext())
                with patch.object(module, 'evaluate', return_value=reading) as evaluate, redirect_stdout(io.StringIO()):
                    dict(module.suite.chains)[scene](context)
                evaluate.assert_called_once_with(kind, evidence)


if __name__=='__main__':unittest.main()
