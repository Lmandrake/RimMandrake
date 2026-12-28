"""Synthetic instruments for sc_strangler/sc_tree_landmark/sc_tree_bank/sc_surrik.

No fixture is game evidence. Assigned inventory bars: sweetline_landmark,
sweetline_canopy, sweetline_felt_bank, surrik_crustswim.
"""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

try:
    import check_ecology as C
except ImportError:
    print('worst=4 missing ecology readers; limit=0; cases=4')
    sys.exit(1)


def fixture(kind, offset=(1,0), bank=2.25, suffix='1', origin=100):
    def arm(n, **kw):
        return dict(name=n, actor='actor'+suffix, tick_from=origin, tick_to=origin+6000,
                    origin='natural', **kw)
    if kind=='strangler':
        out=[]
        for n in C.ARMS[kind]:
            active=n not in ('off','master_off','immature','unwrappable')
            target='wall'+suffix if active else None
            out.append(arm(n, enabled=n!='off', master=n!='master_off', trim=n!='trim_off',
                growth=.25 if n=='immature' else 1, damage_factor=0 if n=='zero' else 1,
                candidates=[dict(id='wall'+suffix, cell=list(offset), cells=[list(offset)], kind='tree' if n=='tree' else 'wall',
                    player=n!='foreign', spawned=True, destroyed=False, wrappable=n!='unwrappable', hp=100),
                    dict(id='far'+suffix,cell=[2,2],cells=[[2,2]],kind='wall',player=False,spawned=True,destroyed=False,wrappable=True,hp=100)],
                root=[0,0],target=target,wrap_before=0,wrap_after=.2 if active else 0,
                hp_after=98 if active and n!='zero' else 100,
                damage=[dict(source='actor'+suffix,target=target,amount=2)] if active and n!='zero' else [],
                designations=['actor'+suffix] if active and n not in ('foreign','trim_off') else [],
                reload_target=target,reload_wrap=.2 if active else 0))
        return out
    if kind=='tree_landmark':
        tree=dict(id='tree'+suffix,name='Name'+suffix,reload_name='Name'+suffix,
                  reload_id='tree'+suffix,growth=1,age_years=300,
                  origin='genstep')
        return [arm(n,enabled=n!='off',master=n!='master_off',chance=0 if n=='zero' else .3 if n=='ordinary' else 1,
                    maps=[dict(seed=1,fit_sampled=True,preexisting=[],trees=[copy.deepcopy(tree)]),dict(seed=2,fit_sampled=False,preexisting=[],trees=[])] if n=='ordinary' else
                         [dict(seed=1,fit_sampled=True,preexisting=[],trees=[copy.deepcopy(tree)] if n=='one' else [])],
                    variants=[dict(variant=v,trunk=v,canopy=v,close=True,colony=True) for v in C.variants()])
                for n in C.ARMS[kind]]
    if kind=='tree_bank':
        out=[]
        for n in C.ARMS[kind]:
            before=0 if n=='zero' else bank
            pay=int(before) if n in ('success','repeat') else 0
            out.append(arm(n,enabled=n!='off',master=n!='master_off',bank_before=before,bank_after=before-pay,
                rubs=[dict(id='rub'+suffix,job='RM_ScratchOnSweetline',completed=True,credit=before)],bank_initial=0,
                reload_bank=before,reload_after=before-pay,harvest='success' if n in ('success','repeat','zero','off','master_off') else n,
                job='Harvest',base_yield=20 if n in ('success','repeat','zero','off','master_off') else 0,
                items=[dict(id='item'+suffix,source='actor'+suffix,bank=pay,base=20)] if n in ('success','repeat','zero','off','master_off') else [],
                free_shed=[],repeat_bank=before-pay,repeat_items=[]))
        return out
    result=[]
    for n in C.ARMS[kind]:
        swim=n not in ('off','invalid','bloom_up')
        result.append(arm(n,enabled=n!='off',terrain=C.terrains()[0] if n=='off' or n.startswith('bloom') else
                          'Concrete' if n=='invalid' else n, ripple=True,
            rows=[dict(tick=origin,cell=[0,0],submerged=swim,ripple_hidden=False),
                  dict(tick=origin+3000,cell=[1,0],submerged=swim,ripple_hidden=False),
                  dict(tick=origin+6000,cell=[2,0],submerged=False if n.startswith('bloom') or swim else False,ripple_hidden=False)],
            prey='prey'+suffix,strike=[dict(source='actor'+suffix,target='prey'+suffix,amount=1,surfaced=True,job='PredatorHunt',forced=False,tick=origin+6000)] if swim and not n.startswith('bloom') else [],
            bloom=n.startswith('bloom'),bloom_source='RM_RunwayBloom' if n.startswith('bloom') else None,
            holes_before=[],holes_after=[dict(id='hole'+suffix,source='actor'+suffix,cell=[2,0])] if n=='bloom_under' else [],
            terrains_loaded=C.terrains()))
    for a in result:
        if not a['bloom']:
            a['bloom_edge']=None
            continue
        t=origin+30;under=a['name']=='bloom_under'
        a['bloom_edge']=dict(tick=t,cell=[0,0],actor=a['actor'],source='RM_RunwayBloom',natural=True,
            before_submerged=under,after_submerged=False,surfaced_ticks=300,surface_until=t+300)
        a['rows']=[dict(tick=origin,cell=[0,0],submerged=under,ripple_hidden=False)]+[
            dict(tick=q,cell=[0 if q==t else 1,0],submerged=False,ripple_hidden=False) for q in range(t,t+300)]+[
            dict(tick=origin+6000,cell=[2,0],submerged=True,ripple_hidden=False)]
        if under:a['holes_after'][0]['cell']=[0,0]
    return result


class Instruments(unittest.TestCase):
    def test_variant_pool_is_read_from_the_tracked_names_when_the_pngs_are_not_on_disk(self):
        """Steve3, 2026-12-14: sweetline_economy faulted at staging ('missing/mismatched shipped trunk/canopy pools') in
        a slim helper clone, which tracks every PNG but holds none on disk. The pool is the set of tracked names; a
        mismatched pool still refuses."""
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);mod=root/'Mod'
            def put(letters,parts=('Tree','Trunk','Canopy')):
                for part in parts:
                    for x in letters:
                        f=mod/'Textures/Things/Plant'/('RM_Sweetline'+part)/('RM_Sweetline'+part+x+'.png');f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b'png')
            put('AB')
            git=lambda *a:subprocess.run(['git','-C',str(root)]+list(a),check=True,capture_output=True)
            git('init','-q');git('add','-A');git('-c','user.name=t','-c','user.email=t@t','commit','-qm','t')
            # A disk-first reader would silently drop B while all three A files remain.
            for f in (mod/'Textures').rglob('*B.png'):
                f.unlink()
            C._plant_names.cache_clear()
            self.assertEqual(C.variants(mod),['A','B'])
            for f in (mod/'Textures').rglob('*.png'):f.unlink()
            C._plant_names.cache_clear()
            self.assertEqual(C.variants(mod),['A','B'])
            put('C',parts=('Tree',));git('add','-A');C._plant_names.cache_clear()
            with self.assertRaises(ValueError):C.variants(mod)

    def test_surrik_bloom_observes_breach_edge_before_later_travel(self):
        arms=fixture('surrik')
        for a in arms:
            if not a['bloom']:continue
            t=a['tick_from']+30;under=a['name']=='bloom_under'
            a['bloom_edge']=dict(tick=t,cell=[0,0],actor=a['actor'],source='RM_RunwayBloom',natural=True,
                before_submerged=under,after_submerged=False,surfaced_ticks=300,surface_until=t+300)
            a['rows']=[dict(tick=a['tick_from'],cell=[0,0],submerged=under,ripple_hidden=False)]+[
                dict(tick=q,cell=[0 if q==t else 1,0],submerged=False,ripple_hidden=False) for q in range(t,t+300)]+[
                dict(tick=a['tick_to'],cell=[5,0],submerged=True,ripple_hidden=False)]
            if under:a['holes_after'][0]['cell']=[0,0]
        self.assertEqual(C.offences('surrik',arms),[])
        for change in (lambda a:a['bloom_edge'].update(source='helper'),
                       lambda a:a['bloom_edge'].update(after_submerged=True),
                       lambda a:a['bloom_edge'].update(surface_until=a['bloom_edge']['tick']),
                       lambda a:a['rows'][2].update(submerged=True),
                       lambda a:a['holes_after'][0].update(cell=[5,0])):
            broken=copy.deepcopy(arms);a=next(a for a in broken if a['name']=='bloom_under');change(a)
            self.assertTrue(C.offences('surrik',broken))

    def test_surrik_can_resume_swimming_after_native_surface_strike(self):
        arms=fixture('surrik');a=arms[0];t=a['tick_from']
        a['rows']=[dict(tick=t,cell=[0,0],submerged=True,ripple_hidden=False),
                   dict(tick=t+300,cell=[1,0],submerged=True,ripple_hidden=False),
                   dict(tick=t+1000,cell=[2,0],submerged=False,ripple_hidden=False),
                   dict(tick=t+6000,cell=[3,0],submerged=True,ripple_hidden=False)]
        a['strike'][0]['tick']=t+1000
        self.assertEqual(C.offences('surrik',arms),[])
        a['rows'][2]['submerged']=True
        self.assertTrue(C.offences('surrik',arms))

    def test_entries(self):
        import validation_ecology as V
        self.assertEqual({n for n,_ in V.suite.chains},{'scene_'+k for k in C.ARMS})
        for kind in C.ARMS:
            self.assertEqual(C.evaluate(kind,None)['outcome'],'UNMEASURED')
        print('entries worst=0 missing; limit=0; cases=4')

    def test_scene_components_and_cli(self):
        import contextlib
        import subprocess
        import validation_ecology as V
        class Context:
            def component(self, name):return contextlib.nullcontext()
            def _record(self,*args):pass
        for kind in C.ARMS:
            fn=dict(V.suite.chains)['scene_'+kind]
            with patch.object(V,'evaluate',return_value=dict(outcome='PASS',why='synthetic reader control')):fn(Context())
            with patch.object(V,'evaluate',return_value=dict(outcome='FAIL',why='planted wrong-world observation')):
                with self.assertRaises(V.ExpectationFailed):fn(Context())
            with patch.object(V,'evaluate',return_value=dict(outcome='UNMEASURED',why='missing channel')):
                with self.assertRaises(RuntimeError):fn(Context())
            run=subprocess.run([sys.executable,str(Path(V.__file__)),'scene_'+kind],capture_output=True,text=True,
                               env={'PATH':__import__('os').environ['PATH']})
            self.assertEqual(run.returncode,1);self.assertEqual(json.loads(run.stdout)['outcome'],'UNMEASURED')
        print('scene components worst=0 false passes; limit=0; cases=16')

    def test_selection_and_boundary_challenges(self):
        for growth,valid in ((.499,False),(.5,True),(.501,True)):
            arms=fixture('strangler');arms[0]['growth']=growth
            self.assertEqual(not C.offences('strangler',arms),valid)
        for key,value in (('destroyed',True),('spawned',False),('wrappable',False),('cell',[2,0])):
            arms=fixture('strangler');arms[0]['candidates'][0][key]=value
            if key=='cell':arms[0]['candidates'][0]['cells']=[value]
            self.assertTrue(C.offences('strangler',arms))
        arms=fixture('tree_landmark');arms[0]['maps'][0]['trees'][0]['reload_name']=''
        self.assertTrue(C.offences('tree_landmark',arms))
        arms=fixture('tree_landmark');arms[0]['variants'][0]['canopy']='other'
        self.assertTrue(C.offences('tree_landmark',arms))
        for bad in (.999999,1,1.000001,2):
            arms=fixture('tree_bank',bank=bad);arms[0]['repeat_items']=[dict(id='duplicate')]
            self.assertTrue(C.offences('tree_bank',arms))
        arms=fixture('strangler');arms[0]['candidates'][0].update(cell=[2,0],cells=[[2,0],[1,0]])
        self.assertEqual(C.offences('strangler',arms),[])
        arms=fixture('tree_landmark');arms[0]['maps'][0]['fit_sampled']=False
        self.assertIn('UNMEASURED','; '.join(C.offences('tree_landmark',arms)))
        print('boundary challenges worst=0 incorrect verdicts; limit=0; cases=15')

    def test_prefers_eligible_player_target(self):
        arms=fixture('strangler')
        foreign=next(a for a in arms if a['name']=='foreign')
        foreign['candidates'][1].update(cell=[0,1],cells=[[0,1]],player=True)
        self.assertEqual(C.offences('strangler',arms),
                         ['foreign: player candidate not preferred'])

    def test_success_demonstrates_bank_credit_and_payout(self):
        self.assertIn('success: no whole bank unit earned by completed rubs',
                      C.offences('tree_bank',fixture('tree_bank',bank=0)))

    def test_generated_healthy(self):
        cases=0
        for dx,dz in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            for bank in (0,.25,.999,1,1.001,119.999,120):
                for kind in C.ARMS:
                    arms=fixture(kind,(dx,dz),bank,str(cases),cases*7000)
                    if kind=='tree_bank' and bank<1:
                        arms[0]=fixture(kind,(dx,dz),bank+1,str(cases),cases*7000)[0]
                    self.assertEqual(C.offences(kind,arms),[],(kind,dx,dz,bank))
                    cases+=len(arms)
        print(f'healthy worst=0 violations; limit=0; cases={cases}')

    def test_required_channels(self):
        cases=0
        for kind in C.ARMS:
            arms=fixture(kind)
            for i,a in enumerate(arms):
                for key in a:
                    bad=copy.deepcopy(arms);del bad[i][key]
                    self.assertTrue(C.offences(kind,bad),(kind,a['name'],key));cases+=1
        print(f'omissions worst=0 missed; limit=0; cases={cases}')

    def test_behavior_faults(self):
        faults={
          'strangler': [('wall','target','far1'),('wall','hp_after',100),('wall','damage',[]),('trim_off','designations',['actor1']),('wall','reload_wrap',0),('off','wrap_after',.1),('wall','origin','helper')],
          'tree_landmark':[('one','maps',[]),('zero','maps',[dict(seed=1,fit_sampled=True,preexisting=[],trees=[{}])]),('one','variants',[]),('ordinary','chance',1),('one','origin','spawn')],
          'tree_bank':[('success','bank_after',2.25),('failed','bank_after',0),('success','items',[]),('success','reload_after',0),('success','repeat_items',[{}]),('success','origin','yield_call')],
          'surrik':[('bloom_under','holes_after',[]),('bloom_up','holes_after',[{}]),('off','enabled',True),('bloom_under','bloom_source','helper'),(C.terrains()[0],'strike',[])]}
        count=0
        for kind,fs in faults.items():
            for name,key,value in fs:
                bad=fixture(kind);next(a for a in bad if a['name']==name)[key]=value
                self.assertTrue(C.offences(kind,bad),(kind,name,key));count+=1
        print(f'corruptions worst=0 missed; limit=0; cases={count}')

    def test_nested_faults(self):
        cases=0
        for kind in C.ARMS:
            arms=fixture(kind)
            for i,a in enumerate(arms):
                for key,value in a.items():
                    if isinstance(value,list) and value and isinstance(value[0],dict):
                        for subkey in value[0]:
                            bad=copy.deepcopy(arms);del bad[i][key][0][subkey]
                            self.assertTrue(C.offences(kind,bad),(kind,key,subkey))
                            self.assertIn('UNMEASURED','; '.join(C.offences(kind,bad)),(kind,key,subkey));cases+=1
        bad=fixture('surrik');bad[0]['rows'][1]['submerged']=False
        self.assertTrue(C.offences('surrik',bad))
        bad=fixture('surrik');bad[0]['strike'][0]['forced']=True
        self.assertTrue(C.offences('surrik',bad))
        print(f'nested omissions worst=0 missed; limit=0; cases={cases+2}')

    def test_malformed(self):
        for kind in C.ARMS:
            for data in (None,{},[],[None],[1],['bad']): self.assertTrue(C.offences(kind,data))
            for bad_number in (float('nan'),float('inf'),True):
                arms=fixture(kind);arms[0]['tick_to']=bad_number
                self.assertTrue(C.offences(kind,arms))

    def test_packet_and_seal(self):
        import types
        for kind in C.ARMS:
            packet=dict(scene='sc_'+kind,build='build1',mod_list_hash='list1',look_id='look1',scene_fp='fp1')
            record=dict(look_id='look1',kind='live_game',scene='sc_'+kind,scene_fp='fp1',scope=C.BARS[kind],passed=C.BARS[kind])
            records=[record]
            judge=types.SimpleNamespace(valid_seal=lambda r:r.get('seal_ok',True),picture_look_valid=lambda r,b,m:b=='build1' and m=='list1',read_sealed_verdicts=lambda *a:records)
            with patch.dict(sys.modules,sealed_looks=judge):
                self.assertTrue(C.sealed_look(kind,packet))
                for field,value in dict(look_id='other',kind='offline',scene='other',scene_fp='other',scope=[],passed=[],void=True,seal_ok=False).items():
                    records[:]=[dict(record,**{field:value})];self.assertFalse(C.sealed_look(kind,packet),(kind,field))
                records[:]=[record]
                for key in ('build','mod_list_hash'):self.assertFalse(C.sealed_look(kind,dict(packet,**{key:'other'})))
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);raw=root/'observations.json';path=root/'packet.json'
                raw.write_text(json.dumps(fixture(kind)));packet.update(observations=raw.name,sha256=hashlib.sha256(raw.read_bytes()).hexdigest());path.write_text(json.dumps(packet))
                with patch.object(C,'sealed_look',return_value=True):self.assertEqual(C.evaluate(kind,path)['outcome'],'PASS')
                with patch.object(C,'sealed_look',return_value=False):self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')
                if kind == 'tree_bank':
                    arms = fixture(kind)
                    next(a for a in arms if a['name'] == 'success')['items'] = []
                    raw.write_text(json.dumps(arms))
                    packet['sha256'] = hashlib.sha256(raw.read_bytes()).hexdigest()
                    path.write_text(json.dumps(packet))
                    with patch.object(C, 'sealed_look', return_value=True):
                        self.assertEqual(C.evaluate(kind, path)['outcome'], 'FAIL')
                raw.write_text('[]')
                with patch.object(C,'sealed_look',return_value=True):self.assertEqual(C.evaluate(kind,path)['outcome'],'UNMEASURED')


def main():
    result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Instruments))
    return 0 if result.wasSuccessful() else 1

if __name__=='__main__':sys.exit(main())
