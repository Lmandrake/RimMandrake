"""Synthetic instrument challenges for sc_twitcher, sc_thornhold_quill and sc_thornhold_den.
Never use these fixtures as live evidence. Range: version/evidence/thorns_range.md.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
try:
    import check_thorns as C
except ImportError:
    print('worst=3 missing instruments; limit=0; cases=3', flush=True)
    sys.exit(1)

KINDS = ('twitcher', 'thornhold_quill', 'thornhold_den')


def fixture(kind, origin=300, suffix='1', growth=.5, factor=1, body=1):
    def arm(name, **kw):
        end=origin+max(6000, round(2500*factor)+60) if kind=='twitcher' else origin+6000
        phases=[]
        start=origin
        while start<end:
            stop=min(start+6000,end);phases.append([start,stop]);start=stop
        return dict(name=name, actor='actor'+suffix, tick_from=origin,
                    tick_to=end, phases=phases, **kw)
    if kind == 'twitcher':
        names = ('cycle','off','master_off','young','downed','dead','airborne','outside','edge','multiple','tuned','zero')
        result=[]
        for n in names:
            yes=n in ('cycle','edge','multiple','tuned','zero')
            recovery=max(60,round(2500*factor)); strike=origin+30
            ready=strike+recovery
            hits=[dict(tick=strike,source='actor'+suffix,target='victim'+suffix,
                       damage_def='RM_VenomvineScratch',amount=0 if n=='zero' else 8),
                  dict(tick=ready+30,source='actor'+suffix,target='victim'+suffix,
                       damage_def='RM_VenomvineScratch',amount=0 if n=='zero' else 8)] if yes else []
            states=[dict(tick=origin,ready_tick=-1,inspect='Poised to strike.',pose='poised'),
                    dict(tick=strike+1,ready_tick=ready,inspect='Spent, drooping: strikes again in ...',pose='drooping'),
                    dict(tick=ready-1,ready_tick=ready,inspect='Spent, drooping: strikes again in ...',pose='drooping'),
                    dict(tick=ready,ready_tick=ready,inspect='Poised to strike.',pose='poised')] if yes else []
            result.append(arm(n,master=n!='master_off',enabled=n!='off',growth=.49 if n=='young' else growth,
                min_growth=.5,recovery_ticks=2500,recovery_factor=factor,damage_factor=0 if n=='zero' else 1,
                at_map_edge=n=='edge',grounded=n!='airborne',alive=n!='dead',standing=n!='downed',distance=2 if n=='outside' else 1,
                victims=['victim'+suffix,'other'+suffix] if n=='multiple' else ['victim'+suffix],
                natural=True,hits=hits,states=states,reload_tick=strike+10 if yes else None,
                saved_ready=ready if yes else -1,loaded_ready=ready if yes else -1,
                ready_after=(ready+30+recovery) if yes else -1))
        return result
    if kind == 'thornhold_quill':
        result=[]
        for n in ('combat','hunting','ordinary','blocked'):
            damage=0 if n=='blocked' else 6
            venom=.015*damage/body if n=='combat' else 0
            result.append(arm(n,target='victim'+suffix,body_size=body,armor=1 if n=='blocked' else 0,
                hunting=n=='hunting',tool='Scratch' if n=='ordinary' else 'RM_ThornholdQuillLash',
                damage_def='Scratch' if n=='ordinary' else 'RM_ThornholdQuill',
                source='actor'+suffix,damage=damage,wound_delta=damage,venom_before=.1,
                venom_after=.1+venom,venom_source='actor'+suffix if venom else None,
                contact_hits=[],natural=True,event_tick=origin+30))
        return result
    result=[]
    names=('near','boundary','off','master_off','den_off','far','passerby','no_den','blocked',
           'tamed','downed','nonviolent','departure','attacker_downed','despawn','reload','plant_lost')
    for n in names:
        den=n not in ('no_den','blocked','den_off','master_off')
        yes=n in ('near','boundary','departure','attacker_downed','despawn','reload','plant_lost')
        candidates=[] if n=='no_den' else [dict(id='vine'+suffix,distance=2,reachable=n!='blocked')]
        result.append(arm(n,master=n!='master_off',enabled=n!='off',den_enabled=n!='den_off',
            wild=n!='tamed',standing=n!='downed',candidates=candidates,search_radius=30,
            den='vine'+suffix if den else None,home='vine'+suffix if den else 'old'+suffix,
            attacker='attacker'+suffix,passerby='passerby'+suffix,
            hit_source='attacker'+suffix if n!='passerby' else None,
            external=n not in ('nonviolent','passerby'),distance=6 if n=='boundary' else 37**.5 if n=='far' else 2,
            den_cell=[40,40],actor_cell=[46,40] if n=='boundary' else [46,41] if n=='far' else [42,40],
            attacker_cell=[45,40] if n=='boundary' else [45,41] if n=='far' else [41,40],
            stand_radius=6,damage_hook=n!='passerby',direct_start=False,
            state='RM_ThornholdStand' if yes else None,target='attacker'+suffix if yes else None,
            aggression_targets=['attacker'+suffix] if yes else [],
            recovery_reason=n if n in ('departure','attacker_downed','despawn','plant_lost') else 'withdrawal',
            recovered=True,return_before=10,return_after=1,
            saved_den='vine'+suffix if den else None,loaded_den='vine'+suffix if den else None,
            released_den=n in ('plant_lost','master_off','den_off'),natural=True))
    return result


class Instruments(unittest.TestCase):
    def test_generated_valid_regions(self):
        count=0
        for kind in KINDS:
            for origin in (0,300,10000000):
                for growth in (.5,.50001,1):
                    for factor in (.25,1,2):
                        for body in (.4,1,3):
                            self.assertEqual(C.offences(kind,fixture(kind,origin,str(count),growth,factor,body)),[],kind)
                            count+=1
        print(f'generated worst=0 violations; limit=0; cases={count}',flush=True)

    def test_native_den_lattice_and_master_release(self):
        import math
        arms=fixture('thornhold_den')
        for a in arms:
            n=a['name'];dx,dz=(6,0) if n=='boundary' else (6,1) if n=='far' else (2,0)
            a.update(den_cell=[40,40],actor_cell=[40+dx,40+dz],attacker_cell=[39+dx,40+dz],distance=math.hypot(dx,dz))
            if n in ('master_off','den_off'):
                a.update(den=None,home='old1',saved_den=None,loaded_den=None,released_den=True)
        self.assertEqual(C.offences('thornhold_den',arms),[])
        for name in ('near','boundary','far'):
            broken=copy.deepcopy(arms);a=next(a for a in broken if a['name']==name)
            a['actor_cell']=[80,80]
            self.assertTrue(C.offences('thornhold_den',broken))
        broken=copy.deepcopy(arms);a=next(a for a in broken if a['name']=='master_off')
        a.update(den='vine1',home='vine1',saved_den='vine1',loaded_den='vine1',released_den=False)
        self.assertTrue(C.offences('thornhold_den',broken))

    def test_den_radius_measures_defender_not_adjacent_attacker(self):
        arms=fixture('thornhold_den')
        for a in arms:
            a['attacker_cell']=[a['actor_cell'][0]+1,a['actor_cell'][1]]
        self.assertEqual(C.offences('thornhold_den',arms),[])
        broken=copy.deepcopy(arms);next(a for a in broken if a['name']=='near')['actor_cell']=[90,90]
        self.assertTrue(C.offences('thornhold_den',broken))

    def test_full_settings_range(self):
        for factor in (.25, .251, 1, 2, 3, 4):
            for damage in (.25, 1, 3):
                arms=fixture('twitcher',factor=factor)
                a=next(a for a in arms if a['name']=='tuned')
                a['damage_factor']=damage
                for hit in a['hits']:hit['amount']=8*damage
                self.assertEqual(C.offences('twitcher',arms),[])

    def test_every_observation_is_required(self):
        count=0
        for kind in KINDS:
            arms=fixture(kind)
            self.assertTrue(C.offences(kind,arms[:-1]))
            self.assertTrue(C.offences(kind,arms+[arms[0]]))
            for i,a in enumerate(arms):
                for field in a:
                    broken=copy.deepcopy(arms);del broken[i][field]
                    self.assertTrue(C.offences(kind,broken),(kind,a['name'],field));count+=1
        print(f'omissions worst=0 missed fields; limit=0; cases={count}',flush=True)

    def test_behavior_corruptions(self):
        mutations={
            'twitcher': [('cycle','hits',[]),('cycle','loaded_ready',0),('cycle','ready_after',0),
                ('off','hits',[{}]),('cycle','natural',False),('edge','distance',2),('edge','at_map_edge',False),('young','growth',.5)],
            'thornhold_quill': [('combat','venom_after',.1),('hunting','venom_after',.2),
                ('ordinary','venom_after',.2),('blocked','damage',6),('combat','source','vine'),
                ('combat','venom_source','vine'),('combat','contact_hits',['vine']),('combat','wound_delta',0)],
            'thornhold_den': [('near','state',None),('near','target','passerby1'),('near','direct_start',True),
                ('passerby','state','RM_ThornholdStand'),('boundary','recovered',False),
                ('departure','return_after',10),('reload','loaded_den','other'),('plant_lost','released_den',False),
                ('near','damage_hook',False),('off','aggression_targets',['attacker1']),('near','home','old1')]}
        count=0
        for kind,rows in mutations.items():
            for name,key,value in rows:
                arms=fixture(kind);next(a for a in arms if a['name']==name)[key]=value
                self.assertTrue(C.offences(kind,arms),(kind,name,key));count+=1
        # Challenge the named false pass: correct inspect with random art; spent duplicate;
        # quill hit misattributed to a vine; nearest reachable selection beyond a blocked plant.
        for key,value in [('pose','poised'),('ready_tick',0),('inspect','Poised to strike.')]:
            arms=fixture('twitcher');arms[0]['states'][1][key]=value
            self.assertTrue(C.offences('twitcher',arms));count+=1
        arms=fixture('twitcher');arms[0]['hits'].insert(1,dict(arms[0]['hits'][0],tick=331))
        self.assertTrue(C.offences('twitcher',arms));count+=1
        for target in ('other1','unknown'):
            arms=fixture('twitcher');arms[0]['hits'][0]['target']=target
            self.assertTrue(C.offences('twitcher',arms));count+=1
        arms=fixture('thornhold_den')
        arms[0]['candidates']=[dict(id='closer',distance=1,reachable=True)]+arms[0]['candidates']
        self.assertTrue(C.offences('thornhold_den',arms));count+=1
        print(f'challenges worst=0 missed faults; limit=0; cases={count}',flush=True)

    def test_dense_clock_boundary_and_candidate_regions(self):
        count=0
        for shift in range(-30,31):
            arms=fixture('twitcher');a=arms[0];a['hits'][1]['tick']=a['saved_ready']+shift
            a['ready_after']=a['hits'][1]['tick']+2500
            self.assertEqual(bool(C.offences('twitcher',arms)),shift<0);count+=1
        for blocked in (0,1,39,40,41,100):
            arms=fixture('thornhold_den');a=arms[0]
            a['candidates']=[dict(id=f'blocked{i}',distance=1,reachable=False) for i in range(blocked)]+a['candidates']
            self.assertEqual(C.offences('thornhold_den',arms),[]);count+=1
        print(f'boundary worst=0 wrong decisions; limit=0; cases={count}',flush=True)

    def test_observation_time_is_complete(self):
        for kind in KINDS:
            for phases in ([], [[300,6301]], [[301,6300]], [[300,400],[401,6300]], [[300,400]]):
                arms=fixture(kind);arms[0]['phases']=phases
                self.assertTrue(C.offences(kind,arms))
        for field,value in [('tick',299),('tick',6301),('source','other'),('damage_def','Scratch'),('amount',7)]:
            arms=fixture('twitcher');arms[0]['hits'][0][field]=value
            self.assertTrue(C.offences('twitcher',arms))

    def test_malformed_is_unmeasured(self):
        for kind in KINDS:
            for data in (None,{},[],[None],[1],['bad']):self.assertTrue(C.offences(kind,data))
            self.assertEqual(C.evaluate(kind,None)['outcome'],'UNMEASURED')

    def test_unreadable_phase_clock_is_unmeasured(self):
        for field in ('tick_from', 'tick_to'):
            with self.subTest(field=field):
                arms=fixture('twitcher')
                arms[0][field]=None
                bad=C.offences('twitcher',arms)
                self.assertEqual(len(bad),1,bad)
                self.assertTrue(bad[0].startswith('UNMEASURED cycle:'),bad)

    def test_sealed_identity_and_explicit_bar_verdicts(self):
        for kind in KINDS:
            packet=dict(scene='sc_'+kind,build='build1',mod_list_hash='list1',look_id='look1',scene_fp='fp1')
            record=dict(look_id='look1',kind='live_game',scene='sc_'+kind,scene_fp='fp1',
                        scope=C.BARS[kind],passed=C.BARS[kind])
            records=[record]
            judge=types.SimpleNamespace(valid_seal=lambda r:r.get('seal_ok',True),
                picture_look_valid=lambda r,b,m:b=='build1' and m=='list1',
                read_sealed_verdicts=lambda *a:records)
            with patch.dict(sys.modules,judge_beside=judge):
                self.assertTrue(C.sealed_look(kind,packet))
                for field,value in dict(look_id='other',kind='offline',scene='sc_other',scene_fp='other',
                        scope=[],passed=[],void=True,seal_ok=False).items():
                    records[:]=[dict(record,**{field:value})]
                    self.assertFalse(C.sealed_look(kind,packet),(kind,field))
                records[:]=[record]
                for field in ('build','mod_list_hash'):
                    self.assertFalse(C.sealed_look(kind,dict(packet,**{field:'other'})))

    def test_packet_provenance(self):
        for kind in KINDS:
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);raw=root/'observations.json';path=root/'packet.json'
                raw.write_text(json.dumps(fixture(kind)))
                packet=dict(scene='sc_'+kind,build='b',mod_list_hash='m',look_id='l',scene_fp='f',
                    observations=raw.name,sha256=hashlib.sha256(raw.read_bytes()).hexdigest())
                path.write_text(json.dumps(packet))
                with patch.object(C,'sealed_look',return_value=True):
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'PASS')
                    raw.write_text('[]')
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')
                    packet['sha256']=hashlib.sha256(raw.read_bytes()).hexdigest();path.write_text(json.dumps(packet))
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')
                    raw.write_text(json.dumps(fixture(kind)));packet['sha256']=hashlib.sha256(raw.read_bytes()).hexdigest()
                    packet['observations']='../escape.json';path.write_text(json.dumps(packet))
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')
                packet['observations']=raw.name;path.write_text(json.dumps(packet))
                with patch.object(C,'sealed_look',return_value=False):
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')

    def test_scene_contracts_and_table_wiring(self):
        con=HERE.parents[2]/'design/concepts/LeaningScrub'
        scenes=json.loads((con/'scenes.json').read_text())['scenes']
        looks=json.loads((con/'version/judge_look_scenes.json').read_text())['scenes']
        maker=(con/'version/pilot_throwaway/make_test_table.py').read_text()
        for kind in KINDS:
            scene=next(s for s in scenes if s['id']=='sc_'+kind)
            self.assertEqual(scene['entry_point'],f'src/RimMandrake/LeaningScrub/validation_thorns.py::scene_{kind}')
            self.assertEqual(set(looks['sc_'+kind]['bars']),set(C.BARS[kind]))
        self.assertIn('T_THORNS_CHECKS',maker)
        self.assertIn('THORNS_READS',maker)

    def assert_live_binding(self,row,kind):
        reader='src/RimMandrake/LeaningScrub/validation_thorns.py'
        checker='src/RimMandrake/LeaningScrub/check_thorns.py'
        if row.get('range_scene') is None:
            self.assertEqual(row['command'],f'python3 {reader} scene_{kind}')
            self.assertEqual(row['file'],reader)
            self.assertEqual(row['entry'],'scene_'+kind)
        else:
            family='vine_rooms' if kind=='twitcher' else 'runway_ecology'
            self.assertEqual(row['range_scene'],family)
            self.assertEqual(row['command'],'python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <free-game> --scene '+family)
            self.assertEqual(row['file'],'src/RimMandrake/LeaningScrub/saved_range.py')
            self.assertEqual(row['entry'],'read')
            self.assertEqual(row['original_entry'],dict(file=reader,entry='scene_'+kind,command=f'python3 {reader} scene_{kind}'))
        self.assertTrue({reader,checker}.issubset(row['reads']))

    def test_published_table_wiring(self):
        con=HERE.parents[2]/'design/concepts/LeaningScrub'
        tests=json.loads((con/'version/test_table.json').read_text())['tests']
        reader='src/RimMandrake/LeaningScrub/validation_thorns.py'
        checker='src/RimMandrake/LeaningScrub/check_thorns.py'
        for kind in KINDS:
            with self.subTest(kind=kind):
                row=tests['sc_'+kind]
                self.assert_live_binding(row,kind)
        self.assertEqual(tests.get('T_THORNS_CHECKS',{}).get('command'),
                         'python3 src/RimMandrake/LeaningScrub/selftest_thorns_checks.py')

    def test_live_binding_rejects_changed_command_entry_family_or_provenance(self):
        reader='src/RimMandrake/LeaningScrub/validation_thorns.py'
        checker='src/RimMandrake/LeaningScrub/check_thorns.py'
        for kind in KINDS:
            family='vine_rooms' if kind=='twitcher' else 'runway_ecology'
            legacy=dict(command=f'python3 {reader} scene_{kind}',file=reader,entry='scene_'+kind,reads=[reader,checker])
            saved=dict(command='python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <free-game> --scene '+family,file='src/RimMandrake/LeaningScrub/saved_range.py',entry='read',range_scene=family,original_entry=dict(file=reader,entry='scene_'+kind,command=f'python3 {reader} scene_{kind}'),reads=[reader,checker])
            for row in (legacy,saved):
                self.assert_live_binding(row,kind)
                for change in (dict(command='python3 wrong.py'),dict(file='wrong.py'),dict(entry='wrong'),dict(reads=[reader])):
                    with self.assertRaises(AssertionError):self.assert_live_binding(dict(row,**change),kind)
            for change in (dict(range_scene='wrong'),dict(original_entry='scene_other')):
                with self.assertRaises(AssertionError):self.assert_live_binding(dict(saved,**change),kind)
        print('live thorns bindings worst=0 invalid commands accepted; limit=0; cases=36')

    def test_entries_run_without_game_and_refuse_absence(self):
        path=HERE/'validation_thorns.py'
        for kind in KINDS:
            p=subprocess.run([sys.executable,str(path),'scene_'+kind],capture_output=True,text=True)
            self.assertEqual(p.returncode,1,p.stdout+p.stderr)
            self.assertEqual(json.loads(p.stdout)['outcome'],'UNMEASURED')
        spec=importlib.util.spec_from_file_location('validation_thorns_test',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        self.assertEqual(set(dict(module.suite.chains)),{'scene_'+k for k in KINDS})


if __name__=='__main__':unittest.main()
