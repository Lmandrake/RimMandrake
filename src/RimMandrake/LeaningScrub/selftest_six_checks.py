"""Offline instruments only: sc_sworn, sc_tree_shed, sc_tree_scratch,
sc_tree_healing, sc_tanglefuzz. No fixture is live evidence.
Bars: sworn sweetline_shed sweetline_scratching sweetline_visits
sweetline_scratching_healing tanglefuzz.
"""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

try:
    import check_six as C
except ImportError:
    print('worst=6 missing readers; limit=0; cases=6')
    sys.exit(1)


def fixture(kind, tick=100, suffix='1', share=.5, severity=.03):
    def arm(n, **kw):
        return dict(name=n, actor='actor'+suffix, origin='natural', tick_from=tick,
                    tick_to=tick+6000, **kw)
    if kind=='sworn':
        chain=[dict(kind=k,actor='worker'+suffix,target='hedge'+suffix,tick=tick+i*100,
                    completed=True,forced=False) for i,k in enumerate(('research','sow','craft','use'))]
        return [arm(n, enabled=n!='off', faction='owner' if n.endswith('owner') else 'foreign',
            marked=n.startswith('marked') or n=='off', expired=n.startswith('expired'),
            crossed=True, hedge='hedge'+suffix, chain=copy.deepcopy(chain), pre_sow=False,
            interrupted_research=False, interrupted_sow=False, mark_origin='use_job',
            damage=[] if n.startswith('marked') else [dict(source='hedge'+suffix,target='actor'+suffix,injury=1,venom=.1)],
            expiry_before=True,expiry_after=False) for n in C.ARMS[kind]]
    if kind=='tree_shed':
        out=[]
        for n in C.ARMS[kind]:
            active=n=='lifecycle'
            rows=[]
            for i,phase in enumerate(('mature','harvested','reloaded')):
                rows.append(dict(phase=phase,tree='actor'+suffix,growth=1 if i==0 and n!='sapling' else .05,
                    ever_mature=n!='sapling',tick=tick+i*2000,due=tick+(0 if n in ('off','master_off') else i*2000),
                    next_due=tick+(0 if n in ('off','master_off') else i*2000+1000),before=[],after=[dict(id='felt'+suffix+str(i),source='actor'+suffix,def_name='RM_SweetlineWool',count=5)] if active else [],
                    premature=[],bank=0,harvest_job='Harvest' if i and n!='sapling' else '',harvest_completed=bool(i) and n!='sapling',
                    reload_tree='actor'+suffix,reload_ever=n!='sapling',reload_due=tick+(0 if n in ('off','master_off') else i*2000+1000)))
            out.append(arm(n,enabled=n!='off',master=n!='master_off',scratch_count=0,rows=rows))
        return out
    if kind=='tree_scratch':
        out=[]
        for n in C.ARMS[kind]:
            positive=n in ('wild','tame','pen_inside','pen_outside')
            amount=10;ground=round(amount*(1-share));felt=amount*share
            out.append(arm(n,enabled=n!='off',stations=n!='station_off',master=n!='master_off',
                wild=n=='wild',shearable=n!='non_shearable',roped=n=='roped',allowed=n!='area',reachable=n!='unreachable',
                ready=.8,coat_initial=.2,coat_ready=.9 if n!='below' else .799,coat_after=0 if positive else .9 if n!='below' else .799,
                growth_origin='engine_ticks',job='RM_ScratchOnSweetline' if positive else '',forced=False,
                completed=positive,tree='tree'+suffix,path=['start','trunk'] if positive else [],
                wool_def='WoolSheep',amount=amount if positive else 0,share=share,
                ground=[dict(id='wool'+suffix,def_name='WoolSheep',source='actor'+suffix,count=ground)] if positive and ground else [],
                felt=felt if positive else 0,bank_before=0,bank_after=felt*.25 if positive else 0,
                per_unit=.25,cap=120,pen_observed=n.startswith('pen_')))
            if n=='non_shearable':out[-1].update(coat_initial=0.,coat_ready=0.,coat_after=0.,wool_def='',growth_origin='none')
        return out
    if kind=='tree_healing':
        manifest=[dict(def_name='parasite',family='parasite',adapter='severity'),dict(def_name='infection',family='infectious',adapter='severity')]
        result=[]
        for n in C.ARMS[kind]:
            active=n in ('treated','healthy')
            conditions=[]
            for d in manifest:
                conditions.append(dict(**d,initial=severity,mid=severity/2 if active else severity,final=0 if active else severity,
                    removed=active,control_initial=severity,control_final=severity,immunity_before=.2,immunity_after=.2))
            for c in conditions:
                c.update(actor='actor'+suffix,condition='condition'+suffix+c['def_name'],control_actor='control'+suffix,control_condition='controlCondition'+suffix+c['def_name'])
                c['rows']=[dict(tick=tick,severity=c['initial'],immunity=.2,present=True),dict(tick=tick+250,severity=c['mid'],immunity=.2,present=True),dict(tick=tick+6000,severity=c['final'],immunity=.2,present=not c['removed'])]
                c['control_rows']=[dict(tick=tick,severity=severity,immunity=.2,present=True),dict(tick=tick+6000,severity=severity,immunity=.2,present=True)]
                c['pulses']=[dict(tick=tick+250+i*250,actor=c['actor'],condition=c['condition'],source='RM_HediffSweetlineHealing.TickInterval',native=True,count=1,rate=severity/2,minimum=0.,before=severity/(2**i),after=severity/2 if i==0 else 0.,removed=i==1,immunity_before=.2,immunity_after=.2) for i in range(2)] if active else []
            result.append(arm(n,enabled=n!='off',rate=0 if n=='zero' else severity/2,
                rub_completed=n not in ('no_rub','interrupted','unreachable','roped'),
                rub_forced=False,grant_origin='completed_rub' if active else 'none',
                healing_count=1 if active else 0,readable=active,dead=False,medicine=[],
                loaded_manifest=copy.deepcopy(manifest),manifest=copy.deepcopy(manifest),conditions=[] if n=='healthy' else conditions,
                pulse_ticks=[tick+250,tick+500,tick+750] if active else [],observation_ticks=[tick+250,tick+500,tick+750],
                reload_actor='actor'+suffix,age_before=500 if active else 0,age_after=500 if active else 0,
                remaining_before=1000 if active else 0,remaining_after=1000 if active else 0,
                strength_before=int(active),strength_refresh=int(active),count_refresh=int(active),
                refresh_remaining=1500 if active else 0,expired_count=0,post_expiry_change=0,
                permanent_before=['missing_part'],permanent_after=['missing_part']))
        return result
    species=['RM_Fuzzrunner','RM_Vissler','RM_Tikkit']
    result=[]
    for n in C.ARMS[kind]:
        active=n in species
        rows=[dict(tick=tick+i*1000,actor='actor'+suffix,anchor='root'+suffix if active else None,
                job='den_use' if active and i in (0,2) else 'forage',at_anchor=active and i in (0,2),forced=False)
              for i in range(3)]
        result.append(arm(n,enabled=n!='off',reachable=n!='unreachable',anchor_exists=n!='absent',
            species=n if active else species[0],loaded_adapters=species,adapters=species,rows=rows,
            saved_anchor='root'+suffix if active else None,reload_anchor='root'+suffix if active else None,
            reload_actor='actor'+suffix,removed_anchor='root'+suffix if active else None,
            binding_after=None,return_after_removal=False))
    return result


class Instruments(unittest.TestCase):
    def test_sworn(self):
        arms=fixture('sworn');arms[0]['chain'][2]['completed']=False
        self.assertTrue(C.offences('sworn',arms))
        print('sworn worst=0 missed incomplete sap chains; limit=0; cases=1')

    def test_sweetline_shed(self):
        arms=fixture('tree_shed');arms[0]['rows'][2]['after']=[]
        self.assertTrue(C.offences('tree_shed',arms))
        print('sweetline_shed worst=0 missed post-reload failures; limit=0; cases=1')

    def test_sweetline_scratching(self):
        arms=fixture('tree_scratch');arms[0]['coat_after']=.9
        self.assertTrue(C.offences('tree_scratch',arms))
        print('sweetline_scratching worst=0 missed coat debit failures; limit=0; cases=1')

    def test_sweetline_scratching_healing(self):
        arms=fixture('tree_healing');arms[0]['conditions'][0]['removed']=False
        self.assertTrue(C.offences('tree_healing',arms))
        print('sweetline_scratching_healing worst=0 missed retained parasites; limit=0; cases=1')

    def test_healing_absent_in_negative_controls(self):
        arms = fixture('tree_healing')
        self.assertEqual(C.offences('tree_healing', arms), [])
        no_rub = next(arm for arm in arms if arm['name'] == 'no_rub')
        no_rub['healing_count'] = 1
        self.assertTrue(C.offences('tree_healing', arms))

    def test_disabled_shed_preserves_absolute_due(self):
        arms=fixture('tree_shed')
        for a in arms:
            if a['name'] in ('off','master_off'):
                for r in a['rows']:r['next_due']=r['reload_due']=r['due']
        self.assertEqual(C.offences('tree_shed',arms),[])
        next(a for a in arms if a['name']=='off')['rows'][0]['next_due']+=1
        self.assertTrue(C.offences('tree_shed',arms))
        arms=fixture('tree_shed');row=next(a for a in arms if a['name']=='off')['rows'][1]
        for key in ('due','next_due','reload_due'):row[key]+=1
        self.assertTrue(C.offences('tree_shed',arms),'disabled station silently replaced its original absolute due')
        print('disabled shed native absolute deadline worst=0 incorrect decisions; limit=0; cases=3')

    def test_native_control_progression_is_separate_from_healing_pulse(self):
        arms=fixture('tree_healing')
        for a in arms:
            for c in a['conditions']:
                c['control_final']=c['control_initial']+.01;c['immunity_after']=c['immunity_before']+.1
                c['control_rows']=[dict(tick=a['tick_from'],severity=c['control_initial'],immunity=c['immunity_before'],present=True),dict(tick=a['tick_to'],severity=c['control_final'],immunity=c['immunity_after'],present=True)]
                c['rows'][-1]['immunity']=c['immunity_after']
        self.assertEqual(C.offences('tree_healing',arms),[])
        print('native disease control progression worst=0 incorrect refusals; limit=0; cases=%d'%len(arms))

    def test_native_healing_pulse_mutants_remain_refused(self):
        cases=0
        for key,value in [('source','direct_debug'),('actor','replacement'),('condition','foreign'),('native',False),('count',0),('rate',99),('before',0),('after',.03),('removed',True),('immunity_after',1)]:
            arms=fixture('tree_healing');arms[0]['conditions'][0]['pulses'][0][key]=value
            self.assertTrue(C.offences('tree_healing',arms),key);cases+=1
        arms=fixture('tree_healing');arms[0]['conditions'][0]['control_rows']=[];self.assertTrue(C.offences('tree_healing',arms));cases+=1
        print('native pulse provenance/dose/control worst=0 missed; limit=0; cases=%d'%cases)

    def test_sapling_control_never_claims_impossible_harvest(self):
        arms=fixture('tree_shed')
        for r in next(a for a in arms if a['name']=='sapling')['rows']:r.update(harvest_completed=False,harvest_job='')
        self.assertEqual(C.offences('tree_shed',arms),[])
        next(a for a in arms if a['name']=='sapling')['rows'][1].update(harvest_completed=True,harvest_job='Harvest')
        self.assertTrue(C.offences('tree_shed',arms))
        print('sapling native nonharvestability worst=0 incorrect decisions; limit=0; cases=2')

    def test_missing_coat_and_native_pen_reachability_are_not_invented(self):
        arms=fixture('tree_scratch');hare=next(a for a in arms if a['name']=='non_shearable')
        hare.update(coat_initial=0.,coat_ready=0.,coat_after=0.,wool_def='',growth_origin='none')
        outside=next(a for a in arms if a['name']=='pen_outside')
        outside.update(completed=False,job='',path=[],coat_after=outside['coat_ready'],ground=[],amount=0,felt=0,bank_after=0,reachable=False)
        self.assertEqual(C.offences('tree_scratch',arms),[])
        hare['wool_def']='fabricated_provider';self.assertTrue(C.offences('tree_scratch',arms))
        print('absent coat/native pen reachability worst=0 incorrect decisions; limit=0; cases=2')

    def test_absent_healing_has_native_observations_not_fake_pulses(self):
        arms=fixture('tree_healing')
        for a in arms:
            a['observation_ticks']=[a['tick_from']+250,a['tick_from']+500,a['tick_from']+750]
            if a['name'] not in ('treated','healthy'):a['pulse_ticks']=[]
        self.assertEqual(C.offences('tree_healing',arms),[])
        next(a for a in arms if a['name']=='off')['pulse_ticks']=[350,600,850]
        self.assertTrue(C.offences('tree_healing',arms))
        print('absent healing emits no phantom pulse worst=0 incorrect decisions; limit=0; cases=2')

    def test_tanglefuzz(self):
        arms=fixture('tanglefuzz');arms[0]['rows'][2]['at_anchor']=False
        self.assertTrue(C.offences('tanglefuzz',arms))
        print('tanglefuzz worst=0 missed absent den returns; limit=0; cases=1')

    def test_shipped_pen_observation(self):
        arms=fixture('tree_scratch')
        pen=next(a for a in arms if a['name']=='pen_outside')
        pen.update(completed=False,job='',path=[],coat_after=pen['coat_ready'],ground=[],amount=0,felt=0,bank_after=0)
        self.assertEqual(C.offences('tree_scratch',arms),[])
        print('shipped pen observation worst=0 incorrect refusals; limit=0; cases=1')

    def test_reduced_growth_is_not_an_extra_tuning_limit(self):
        arms=fixture('tree_shed');arms[0]['rows'][1]['growth']=.9
        self.assertEqual(C.offences('tree_shed',arms),[])
        print('reduced growth worst=0 incorrect refusals; limit=0; cases=1')

    def test_generated_healthy(self):
        cases=0
        for tick in (0,100,1000000):
            for share in (0,.001,.5,.999,1):
                for severity in (.001,.03,1):
                    for kind in C.ARMS:
                        arms=fixture(kind,tick,str(cases),share,severity)
                        self.assertEqual(C.offences(kind,arms),[],(kind,tick,share,severity));cases+=len(arms)
        print(f'healthy worst=0 violations; limit=0; cases={cases}')

    def test_missing_channels(self):
        cases=0
        def locations(value,path=()):
            if isinstance(value,dict):
                for k,v in value.items():
                    yield path,k
                    yield from locations(v,path+(k,))
            elif isinstance(value,list):
                for i,v in enumerate(value):yield from locations(v,path+(i,))
        for kind in C.ARMS:
            arms=fixture(kind)
            for path,key in locations(arms):
                bad=copy.deepcopy(arms);obj=bad
                for step in path:obj=obj[step]
                del obj[key]
                self.assertTrue(C.offences(kind,bad),(kind,path,key));cases+=1
        print(f'omissions worst=0 missed; limit=0; cases={cases}')

    def test_wrong_world(self):
        faults={
            'sworn':[('marked_owner','damage',[dict(source='hedge1',target='actor1',injury=1,venom=.1)]),('unmarked_owner','damage',[]),('off','damage',[]),('marked_foreign','mark_origin','debug'),('marked_owner','pre_sow',True)],
            'tree_shed':[('lifecycle','scratch_count',1)],
            'tree_scratch':[('wild','growth_origin','filled'),('tame','coat_after',.9),('roped','completed',True),('area','job','RM_ScratchOnSweetline'),('wild','bank_after',0)],
            'tree_healing':[('treated','healing_count',0),('treated','grant_origin','debug'),('treated','strength_refresh',2),('treated','reload_actor','other'),('treated','expired_count',1),('treated','medicine',['dose']),('treated','permanent_after',[])],
            'tanglefuzz':[('RM_Fuzzrunner','saved_anchor',None),('RM_Tikkit','binding_after','root1'),('RM_Vissler','return_after_removal',True),('absent','reload_anchor','root1')]}
        cases=0
        for kind,mutations in faults.items():
            for name,key,value in mutations:
                bad=fixture(kind);next(a for a in bad if a['name']==name)[key]=value
                self.assertTrue(C.offences(kind,bad),(kind,name,key));cases+=1
        print(f'wrong-world worst=0 missed; limit=0; cases={cases}')

    def test_nested_behavior(self):
        changes={
            'sworn':lambda a:a['chain'][1].update(completed=False),
            'tree_shed':lambda a:a['rows'][2].update(reload_tree='replacement'),
            'tree_scratch':lambda a:a['ground'][0].update(def_name='WrongWool'),
            'tree_healing':lambda a:a['conditions'][0].update(final=.03,removed=False),
            'tanglefuzz':lambda a:a['rows'][2].update(at_anchor=False)}
        for kind,change in changes.items():
            arms=fixture(kind);change(arms[0]);self.assertTrue(C.offences(kind,arms),kind)
        arms=fixture('tree_healing');arms[0]['conditions'].pop();self.assertTrue(C.offences('tree_healing',arms))
        print('nested behavior worst=0 missed; limit=0; cases=6')

    def test_malformed(self):
        cases=0
        for kind in C.ARMS:
            for value in (None,{},[],[None],['bad']):self.assertTrue(C.offences(kind,value));cases+=1
            for value in (True,float('nan'),float('inf'),-1):
                arms=fixture(kind);arms[0]['tick_to']=value
                self.assertTrue(C.offences(kind,arms));cases+=1
            arms=fixture(kind);arms[-1]=arms[0];self.assertTrue(C.offences(kind,arms));cases+=1
        print(f'malformed worst=0 missed; limit=0; cases={cases}')

    def check_entries_and_cli(self, launcher=()):
        import validation_six as V

        catalog = C.ROOT / 'design/concepts/LeaningScrub/scenes.json'
        entries = {s['id']: s for s in json.loads(catalog.read_text())['scenes']}
        reader = str(Path(V.__file__).relative_to(C.ROOT))
        self.assertEqual({n for n, _ in V.suite.chains}, {'scene_' + k for k in C.ARMS})
        for kind in C.ARMS:
            with self.subTest(kind=kind):
                entry = entries['sc_' + kind]
                file, scene = entry['entry_point'].split('::')
                command = ['python3', file, scene]
                self.assertEqual(command, ['python3', reader, 'scene_' + kind])
                p = subprocess.run([sys.executable, *launcher, *command[1:]], cwd=C.ROOT,
                                   capture_output=True, text=True, env={})
                self.assertEqual(p.returncode, 1, p.stderr)
                self.assertTrue(p.stdout, p.stderr)
                self.assertEqual(json.loads(p.stdout)['outcome'], 'UNMEASURED')

    def test_entries_and_cli(self):
        self.check_entries_and_cli()
        print('entry commands worst=0 false passes; limit=0; cases=6')

    def test_entries_before_table_generation(self):
        # The CLI runs in a fresh interpreter, so hide the table there.
        launcher = '''
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

table = Path('design/concepts/LeaningScrub/version/test_table.json').resolve()
original = Path.read_text

def before_table(path, *args, **kwargs):
    if path.resolve() == table:
        raise FileNotFoundError('table maker has not written generated output yet')
    return original(path, *args, **kwargs)

sys.argv.pop(0)
script = Path(sys.argv[0])
sys.path[0] = str(script.resolve().parent)
with patch.object(Path, 'read_text', before_table):
    runpy.run_path(str(script), run_name='__main__')
'''
        self.check_entries_and_cli(('-c', launcher))
        print('entry source worst=0 generated-output dependencies; limit=0; cases=6')

    def test_packets_and_seals(self):
        for kind in C.ARMS:
            packet=dict(scene='sc_'+kind,build='b',mod_list_hash='m',look_id='look',scene_fp='fp')
            record=dict(look_id='look',kind='live_game',scene='sc_'+kind,scene_fp='fp',scope=C.BARS[kind],passed=C.BARS[kind])
            records=[record]
            judge=types.SimpleNamespace(valid_seal=lambda r:r.get('seal_ok',True),picture_look_valid=lambda r,b,m:b=='b' and m=='m',read_sealed_verdicts=lambda *a:records)
            with patch.dict(sys.modules,sealed_looks=judge):
                self.assertTrue(C.sealed_look(kind,packet))
                for key,value in dict(look_id='bad',kind='offline',scene='other',scene_fp='other',scope=[],passed=[],void=True,seal_ok=False).items():
                    records[:]=[dict(record,**{key:value})];self.assertFalse(C.sealed_look(kind,packet),(kind,key))
                records[:]=[record]
                self.assertFalse(C.sealed_look(kind,dict(packet,build='other')))
                self.assertFalse(C.sealed_look(kind,dict(packet,mod_list_hash='other')))
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);raw=root/'raw.json';p=root/'packet.json'
                raw.write_text(json.dumps(fixture(kind)));packet.update(observations=raw.name,sha256=hashlib.sha256(raw.read_bytes()).hexdigest());p.write_text(json.dumps(packet))
                with patch.object(C,'sealed_look',return_value=True):self.assertEqual(C.evaluate(kind,p)['outcome'],'PASS')
                with patch.object(C,'sealed_look',return_value=False):self.assertEqual(C.evaluate(kind,p)['outcome'],'UNMEASURED')
                raw.write_text('[]')
                with patch.object(C,'sealed_look',return_value=True):self.assertEqual(C.evaluate(kind,p)['outcome'],'UNMEASURED')
        print('packet identity worst=0 false passes; limit=0; cases=78')

    def test_validation_six_cli_outcomes_and_evidence_sources(self):
        import validation_six as V

        fail_mutations = {
            'sworn': ('marked_owner', 'damage', [dict(source='hedge1', target='actor1', injury=1, venom=.1)]),
            'tree_shed': ('lifecycle', 'scratch_count', 1),
            'tree_scratch': ('wild', 'growth_origin', 'filled'),
            'tree_healing': ('treated', 'healing_count', 0),
            'tanglefuzz': ('RM_Fuzzrunner', 'saved_anchor', None),
        }
        cases = 0
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for kind in C.ARMS:
                def write_packet(tag, arms):
                    raw = root / f'{kind}_{tag}.json'
                    raw.write_text(json.dumps(arms))
                    pkt = root / f'{kind}_{tag}_packet.json'
                    pkt.write_text(json.dumps(dict(
                        scene='sc_' + kind, build='b', mod_list_hash='m', look_id='look', scene_fp='fp',
                        observations=raw.name, sha256=hashlib.sha256(raw.read_bytes()).hexdigest())))
                    return pkt

                pass_pkt = write_packet('pass', fixture(kind))
                bad_arms = fixture(kind)
                arm_name, field, value = fail_mutations[kind]
                next(a for a in bad_arms if a['name'] == arm_name)[field] = value
                fail_pkt = write_packet('fail', bad_arms)

                def call_cli(argv, env, sealed):
                    buf = io.StringIO()
                    with patch.dict(os.environ, env, clear=True), \
                         patch.object(C, 'sealed_look', return_value=sealed), \
                         contextlib.redirect_stdout(buf):
                        rc = V.main(argv)
                    return rc, json.loads(buf.getvalue())

                rc, out = call_cli(['scene_' + kind, '--evidence', str(pass_pkt)], {}, True)
                self.assertEqual((rc, out['outcome']), (0, 'PASS'), kind); cases += 1
                rc, out = call_cli(['scene_' + kind, '--evidence', str(fail_pkt)], {}, True)
                self.assertEqual((rc, out['outcome']), (1, 'FAIL'), kind); cases += 1
                rc, out = call_cli(['scene_' + kind, '--evidence', str(pass_pkt)], {}, False)
                self.assertEqual((rc, out['outcome']), (1, 'UNMEASURED'), kind); cases += 1
                rc, out = call_cli(['scene_' + kind], {'LSCRUB_SIX_EVIDENCE': str(pass_pkt)}, True)
                self.assertEqual((rc, out['outcome']), (0, 'PASS'), kind); cases += 1
                rc, out = call_cli(['scene_' + kind, '--evidence', str(fail_pkt)],
                                   {'LSCRUB_SIX_EVIDENCE': str(pass_pkt)}, True)
                self.assertEqual((rc, out['outcome']), (1, 'FAIL'), kind); cases += 1
        print(f'validation_six cli worst=0 wrong exit/source decisions; limit=0; cases={cases}')

    def test_validation_six_suite_chains_and_run_outcomes(self):
        import validation_six as V

        class StubContext:
            def __init__(self, six_evidence=None):
                self.six_evidence = six_evidence
                self.upstream_failed = False
                self.recorded = []
                self.components = []

            @contextlib.contextmanager
            def component(self, name):
                self.components.append(name)
                yield

            def _record(self, status, why):
                self.recorded.append((status, why))

        cases = 0
        for chain_name, fn in V.suite.chains:
            kind = chain_name.removeprefix('scene_')
            seen = []

            def fake_eval(outcome, why):
                def _eval(k, ev):
                    seen.append((k, ev))
                    return dict(outcome=outcome, why=why)
                return _eval

            ctx = StubContext(six_evidence='from_attr.json')
            buf = io.StringIO()
            with patch.dict(os.environ, {}, clear=True), \
                 patch.object(V, 'evaluate', side_effect=fake_eval('PASS', 'ok')), \
                 contextlib.redirect_stdout(buf):
                fn(ctx)
            self.assertEqual(seen[-1], (kind, 'from_attr.json'))
            self.assertEqual(ctx.components, [kind + '_captured_observations'])
            self.assertEqual(ctx.recorded, [])
            self.assertFalse(ctx.upstream_failed)
            self.assertEqual(json.loads(buf.getvalue())['outcome'], 'PASS')
            cases += 1

            ctx = StubContext(six_evidence=None)
            buf = io.StringIO()
            with patch.dict(os.environ, {'LSCRUB_SIX_EVIDENCE': 'from_env.json'}, clear=True), \
                 patch.object(V, 'evaluate', side_effect=fake_eval('FAIL', 'broken arm')), \
                 contextlib.redirect_stdout(buf):
                with self.assertRaisesRegex(V.ExpectationFailed, 'broken arm'):
                    fn(ctx)
            self.assertEqual(seen[-1], (kind, 'from_env.json'))
            self.assertEqual(ctx.components, [kind + '_captured_observations'])
            self.assertEqual(ctx.recorded, [])
            self.assertFalse(ctx.upstream_failed)
            cases += 1

            ctx = StubContext(six_evidence=None)
            buf = io.StringIO()
            with patch.dict(os.environ, {}, clear=True), \
                 patch.object(V, 'evaluate', side_effect=fake_eval('UNMEASURED', 'missing live evidence')), \
                 contextlib.redirect_stdout(buf):
                with self.assertRaisesRegex(RuntimeError, 'missing live evidence'):
                    fn(ctx)
            self.assertEqual(seen[-1], (kind, None))
            self.assertEqual(ctx.components, [kind + '_captured_observations'])
            self.assertEqual(ctx.recorded, [('UNMEASURED', 'missing live evidence')])
            self.assertTrue(ctx.upstream_failed)
            cases += 1
        print(f'validation_six chains worst=0 wrong run/dispatch outcomes; limit=0; cases={cases}')


def main():
    result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Instruments))
    return 0 if result.wasSuccessful() else 1

if __name__=='__main__':sys.exit(main())
