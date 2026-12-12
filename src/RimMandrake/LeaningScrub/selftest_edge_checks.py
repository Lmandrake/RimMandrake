"""Instrument acceptance for sc_shedding, sc_shokka and sc_shirrel_flight.

Synthetic observations establish checker sensitivity, never live acceptance.
"""
import copy
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import hashlib

HERE = Path(__file__).resolve().parent
try:
    import check_edge_evidence as C
except ImportError:
    print('FAIL edge checks missing; worst=3 missing deciders; limit=0; cases=3')
    sys.exit(1)


def rotate(p, wind):
    return [p[0]*wind[0]-p[1]*wind[1], p[0]*wind[1]+p[1]*wind[0]]


def fixture(kind, wind=(1, 0), scale=1, age='adult'):
    def pos(p):
        return [v+40*scale for v in rotate(p, wind)]
    if kind == 'shedding':
        arms=[]
        for name in ('onset','continued','off','immature','damage_off'):
            deposited=name in ('onset','damage_off')
            litter=[dict(id='Litter1',cell=pos((2,0)),born=101)] if deposited else []
            arms.append(dict(name=name,stand='Vine1',root=pos((0,0)),wind=list(wind),length=8,
                min_growth=.75,growth=.74 if name=='immature' else 1.,enabled=name!='off',
                gale_before=name=='continued',gale_after=True,tick_before=100,tick_after=102,
                before=[],after=litter,deposition='natural',contact_enabled=name!='damage_off',
                pawn='Pawn1',contact_cell=pos((2,0)),damage=[] if name!='onset' else [dict(
                    tick=103,pawn='Pawn1',source='Litter1',amount=1,shared_scratch=True)],
                lifetime=240000,decay=[dict(id='Litter1',age=239999,present=True),
                                     dict(id='Litter1',age=240000,present=False)] if deposited else []))
        return arms
    if kind=='shokka':
        arms=[]
        for name in ('crossing','off_edge','no_cover'):
            attack=name=='crossing'
            arms.append(dict(name=name,predator='Shokka1',prey='Prey1',edge=pos((0,0)),
                cover=name!='no_cover',crossing=pos((0,5) if name=='off_edge' else (2,0)),
                rows=[dict(tick=100+i,predator_cell=pos((0,0) if i<2 or not attack else (1,0)),
                    prey_cell=pos((-1,5) if i==0 and name=='off_edge' else (0,5) if name=='off_edge' else (3,0) if i==0 else (2,0)),job='edge_hold' if i<2 or not attack else 'edge_attack') for i in range(3)]+[dict(tick=6100,predator_cell=pos((1,0) if attack else (0,0)),prey_cell=pos((0,5) if name=='off_edge' else (2,0)),job='edge_attack' if attack else 'edge_hold')],
                jobs=[dict(tick=102,actor='Shokka1',target='Prey1',forced=False,
                           giver='RM_CompNativeEcology.NotifyTraffic',job='PredatorHunt',
                           caller='RM_MapComponent_AmbushTraffic.Moved',native=True)] if attack else [],
                damage=[dict(tick=102,pawn='Prey1',source='Shokka1',amount=1)] if attack else [],
                crossing_tick=101,observation_ticks=6000))
        return arms
    arms=[]
    for name in ('home','other_tree','off','no_gale','busy','cooldown','no_tree'):
        positive=name in ('home','other_tree')
        actors=[]
        for i in range(20):
            p='Shirrel%d'%i
            home='Tree1' if name=='home' else None
            facing={(1,0):'east',(-1,0):'west',(0,1):'north',(0,-1):'south'}[wind]
            rows=[dict(tick=100,cell=pos((0,0)),flying=False,frame=None,facing=None)]
            rows += [dict(tick=100+j,cell=pos((2*j,0) if positive else (0,0)),
                         flying=positive,frame=j if positive else None,facing=facing if positive else None)
                     for j in range(1,5)]
            rows += [dict(tick=105,cell=pos((12,0) if positive else (0,0)),flying=False,frame=None,facing=None),
                     dict(tick=106 if positive else 6100,cell=pos((0,0)),flying=False,frame=None,facing=None)]
            actors.append(dict(id=p,wild=True,age_group=age,home=home,home_cell=pos((0,0)) if home else None,
                reloaded_home=home,rows=rows))
        arms.append(dict(name=name,owner_present=True,enabled=name!='off',gale=name!='no_gale',idle=name!='busy',
            cooldown=name=='cooldown',eligible_tree=name!='no_tree',launch_from_any=True,
            wind=list(wind),hop_min=10.,hop_max=16.,landing_radius=3.,max_flight_ticks=180,
            actors=actors,observation_ticks=6000))
    return arms


class EdgeChecks(unittest.TestCase):
    def test_entries_run(self):
        path=HERE/'validation_edges.py'
        self.assertTrue(path.is_file(), 'missing registered scene module')
        # Load from outside mod dir through the same importlib pattern as the driver.
        with tempfile.TemporaryDirectory() as tmp:
            probe="""
import importlib.util,sys
s=importlib.util.spec_from_file_location('edge_validation',sys.argv[1])
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
from suite import TestContext
for name,fn in m.suite.chains:
 t=TestContext(None,anchor=(0,0));fn(t)
 assert t.components and all(c.verdict!='PASS' for c in t.components),(name,t.components)
assert {n for n,_ in m.suite.chains}=={'scene_shedding','scene_shokka','scene_shirrel_flight'}
"""
            p=subprocess.run([sys.executable,'-c',probe,str(path)],cwd=tmp,capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)

    def test_registered_scenes(self):
        scenes=json.loads((C.ROOT/'design/concepts/LeaningScrub/scenes.json').read_text())['scenes']
        for scene in scenes:
            if scene['id'] in ('sc_shedding','sc_shokka','sc_shirrel_flight'):
                self.assertEqual(scene['entry_point'],'src/RimMandrake/LeaningScrub/validation_edges.py::scene_'+scene['id'][3:])
        maker=(C.ROOT/'design/concepts/LeaningScrub/version/pilot_throwaway/make_test_table.py').read_text()
        self.assertIn('T_EDGE_CHECKS',maker)
        self.assertIn('check_edge_evidence.py',maker)

    def test_judge_contracts_cover_the_six_bars(self):
        sys.path.insert(0,str(C.ROOT/'src/RimMandrake/rimflow'))
        import judge_beside as J
        contracts=json.loads((C.ROOT/'design/concepts/LeaningScrub/version/judge_look_scenes.json').read_text())['scenes']
        expected={'sc_shedding':{'shedding'},'sc_shokka':{'shokka','shokka_ambush'},
                  'sc_shirrel_flight':{'shirrel_flight','shirrel_glide','shirrel_flight_art'}}
        for name,bars in expected.items():
            contract=J.check_scene_contract(contracts[name])
            self.assertEqual(set(contract['bars']),bars)
            self.assertTrue(contract.get('states'))
            if name=='sc_shirrel_flight':
                self.assertTrue({'frame_1','frame_2','frame_3','frame_4'}.issubset(contract['states']))

    def test_correct_regimes(self):
        cases=0
        for kind in ('shedding','shokka','shirrel_flight'):
            for wind in ((1,0),(-1,0),(0,1),(0,-1)):
                for shift in (1,-1):
                    for age in ('adult','juvenile'):
                        arms=fixture(kind,wind,shift,age)
                        self.assertEqual(C.offences(kind,arms),[],(kind,wind,shift,age))
                        cases+=len(arms)
        print('valid observation regimes worst=0 offences; limit=0; cases=%d'%cases)

    def reject(self,kind,change):
        arms=fixture(kind)
        change(arms)
        self.assertTrue(C.offences(kind,arms),kind)

    def test_unlaunched_batch_member_does_not_invent_a_quota(self):
        arms=fixture('shirrel_flight')
        arms[0]['actors'][0]['rows']=[dict(tick=t,cell=[40,40],flying=False,frame=None,facing=None) for t in (100,6100)]
        self.assertEqual(C.offences('shirrel_flight',arms),[])

    def test_missing_and_malformed_channels(self):
        cases=0
        for kind in ('shedding','shokka','shirrel_flight'):
            for bad in (None,{},[],[None],fixture(kind)[:-1],fixture(kind)+fixture(kind)[:1]):
                self.assertTrue(C.offences(kind,bad));cases+=1
            for i,arm in enumerate(fixture(kind)):
                for key in arm:
                    for bad in ('delete',None,{},'unreadable',True,float('nan')):
                        arms=fixture(kind)
                        if bad=='delete':del arms[i][key]
                        else:arms[i][key]=bad
                        # A field's genuine bool/None value can be a valid control.
                        if bad==arm[key]:continue
                        if key in ('home_cell',):continue
                        result=C.offences(kind,arms)
                        self.assertIsInstance(result,list)
                        if bad=='delete':self.assertTrue(result,(kind,key))
                        cases+=1
        print('malformed observation sweep worst=0 crashes; limit=0; cases=%d'%cases)

    def test_shedding_rejects_wrong_worlds(self):
        changes=[lambda a:a[0].update(deposition='spawned'),
                 lambda a:a[0]['after'][0].update(cell=[38,40]),
                 lambda a:a[0]['after'][0].update(cell=[49,40]),
                 lambda a:a[0]['damage'][0].update(source='OtherLitter'),
                 lambda a:a[0]['damage'][0].update(pawn='OtherPawn'),
                 lambda a:a[0]['damage'][0].update(shared_scratch=False),
                 lambda a:a[0].update(damage=[]),
                 lambda a:a[-1].update(damage=[dict(tick=103,pawn='Pawn1',source='Litter1',amount=1,shared_scratch=True)]),
                 lambda a:a[1].update(after=copy.deepcopy(a[0]['after'])),
                 lambda a:a[0]['decay'][-1].update(present=True),
                 lambda a:a[0]['decay'][0].update(present=False),
                 lambda a:a[0].update(after=[])]
        for change in changes:self.reject('shedding',change)

    def test_native_shokka_crossing_uses_real_hunt_caller(self):
        arms=fixture('shokka')
        for arm in arms:
            x,z=arm['edge'];far=arm['name']=='off_edge'
            arm['crossing']=[x+5,z] if far else [x+2,z]
            arm['rows'][0]['prey_cell']=[x+6,z] if far else [x+3,z]
            for row in arm['rows'][1:]:row['prey_cell']=list(arm['crossing'])
        job=arms[0]['jobs'][0]
        job.update(job='PredatorHunt',giver='RM_CompNativeEcology.NotifyTraffic',
                   caller='RM_MapComponent_AmbushTraffic.Moved',native=True)
        self.assertEqual(C.offences('shokka',arms),[])
        for field,value in (('caller','JobGiver_GetFood'),('native',False),('giver','JobGiver_GetFood')):
            broken=copy.deepcopy(arms);broken[0]['jobs'][0][field]=value
            self.assertTrue(C.offences('shokka',broken))
        for before in ([x+1,z],[x+2,z]):
            broken=copy.deepcopy(arms);broken[0]['rows'][0]['prey_cell']=before
            self.assertTrue(C.offences('shokka',broken))

    def test_shokka_requires_prey_to_enter_crossing_cell(self):
        arms = fixture('shokka')
        crossing = arms[0]
        crossing['rows'][0]['prey_cell'] = crossing['crossing']
        self.assertTrue(C.offences('shokka', arms))

    def test_shokka_rejects_chase_and_forced_hunt(self):
        for change in (lambda a:a[0]['jobs'][0].update(forced=True),
                       lambda a:a[0]['jobs'][0].update(job='edge_attack'),
                       lambda a:a[0]['jobs'][0].update(giver='JobGiver_GetFood'),
                       lambda a:a[0]['jobs'][0].update(tick=100),
                       lambda a:a[0]['rows'][1].update(predator_cell=[41,40]),
                       lambda a:a[0]['damage'][0].update(source='OtherShokka'),
                       lambda a:a[1].update(jobs=copy.deepcopy(a[0]['jobs'])),
                       lambda a:a[0].update(jobs=[],damage=[])):
            self.reject('shokka',change)

    def test_flight_requires_motion_frames_return_and_controls(self):
        for change in (lambda a:a[0].update(owner_present=False),
                       lambda a:a[0].update(actors=a[0]['actors'][:1]),
                       lambda a:a[0]['actors'][0].update(reloaded_home='OtherTree'),
                       lambda a:a[0]['actors'][0]['rows'][-1].update(cell=[52,40]),
                       lambda a:[actor.update(rows=[dict(tick=100,cell=[40,40],flying=False,frame=None,facing=None),dict(tick=101,cell=[40,40],flying=False,frame=None,facing=None)]) for actor in a[0]['actors']],
                       lambda a:a[0]['actors'][0]['rows'][1].update(cell=[36,40]),
                       lambda a:a[0]['actors'][0]['rows'][1].update(facing='west'),
                       lambda a:a[0]['actors'][0]['rows'][2].update(frame=1),
                       lambda a:a[2]['actors'][0]['rows'][1].update(flying=True),
                       lambda a:a[0]['actors'][0].update(wild=False)):
            self.reject('shirrel_flight',change)

    def test_control_duration_and_observed_crossing(self):
        self.reject('shokka',lambda a:a[1]['rows'][1].update(prey_cell=[40,40]))
        self.reject('shokka',lambda a:a[1]['rows'][-1].update(tick=103))
        self.reject('shirrel_flight',lambda a:a[2]['actors'][0]['rows'][-1].update(tick=107))

    def test_packet_requires_real_captures_and_sealed_look(self):
        self.assertNotEqual(C.evaluate('shedding',None)['outcome'],'PASS')
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'packet.json'
            p.write_text(json.dumps(dict(scene='sc_shedding',build='test-build',mod_list_hash='list',
                  look_id='look1',captures={},arms=fixture('shedding'))))
            self.assertNotEqual(C.evaluate('shedding',p)['outcome'],'PASS')

    def test_evidence_packet_outcomes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'packet.json'
            source=Path(tmp)/'capture.txt'
            source.write_text('original fixture capture')
            for kind in C.ARMS:
                packet=dict(scene='sc_'+kind,build='test-build',mod_list_hash='list',look_id='look1',
                    scene_fp='scene-fingerprint',captures={'capture.txt':hashlib.sha256(source.read_bytes()).hexdigest()},
                    arms=fixture(kind))
                path.write_text(json.dumps(packet))
                with mock.patch.object(C,'sealed_look',return_value=True):
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'PASS')
                with mock.patch.object(C,'sealed_look',return_value=False):
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')
                packet['arms']=[]
                path.write_text(json.dumps(packet))
                with mock.patch.object(C,'sealed_look',return_value=True):
                    self.assertEqual(C.evaluate(kind,path)['outcome'],'FAIL')
            packet['arms'] = fixture(kind)
            path.write_text(json.dumps(packet))
            with mock.patch.object(C, 'sealed_look', return_value=True):
                self.assertEqual(C.evaluate(kind, path)['outcome'], 'PASS')
                source.write_text('changed capture')
                reading = C.evaluate(kind, path)
                self.assertEqual(reading['outcome'], 'UNMEASURED')
                self.assertIn('changed capture capture.txt', reading['why'])

    def test_sealed_look_build_scope_and_scene_match(self):
        sys.path.insert(0,str(C.ROOT/'src/RimMandrake/rimflow'))
        import judge_beside as J
        packet=dict(scene='sc_shokka',build='build1',mod_list_hash='list1',look_id='look1',scene_fp='fingerprint')
        record=dict(kind='live_game',look_id='look1',scene='sc_shokka',loaded_build='build1',
                    mod_list_hash='list1',verdict='PASS',sealed=True,scope=['shokka','shokka_ambush'],
                    scene_fp='fingerprint')
        record['seal_sha256']=J._seal_digest(record)
        with mock.patch.object(J,'read_sealed_verdicts',return_value=[record]):
            self.assertTrue(C.sealed_look(packet))
            for key,value in [('build','other-build'),('mod_list_hash','other-list'),('look_id','other-look'),
                              ('scene_fp','other-scene')]:
                changed=dict(packet,**{key:value})
                self.assertFalse(C.sealed_look(changed),key)
        for key,value in [('sealed',False),('scope',['shokka']),('passed',[{'clause':'shokka'}]),('void',True),('kind','blind_round'),('verdict','REFUSE')]:
            changed=dict(record,**{key:value})
            changed['seal_sha256']=J._seal_digest(changed)
            with mock.patch.object(J,'read_sealed_verdicts',return_value=[changed]):
                self.assertFalse(C.sealed_look(packet),key)


if __name__=='__main__':
    program=unittest.main(exit=False)
    result=program.result
    print('edge checks worst=%d failed tests; limit=0; cases=%d'%(len(result.failures)+len(result.errors),result.testsRun),flush=True)
    sys.exit(0 if result.wasSuccessful() else 1)
