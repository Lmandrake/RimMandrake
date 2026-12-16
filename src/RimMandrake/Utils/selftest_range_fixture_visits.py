"""Original fixture reuse is separate from acceptance; no game/model runs."""
import contextlib,copy,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import scene_range as R
import range_live as L
import report_cards as RC
import live_plan as LP
import scene_speed as SS
from selftest_scene_range import Game,spec
from selftest_range_check_acceptance import CheckAcceptance

READY='FIXTURE_READY'

class FixtureVisits(unittest.TestCase):
    def complete(self):
        row=R.rehearse(Game(),spec(),'same')
        row['loaded_mods']={'hash':'measured-list'}
        row['saved'].update(path='native-save',sha256='original-save',defs={'native':'defs'})
        return row
    def incomplete(self):
        row=CheckAcceptance().incomplete()
        row['loaded_mods']={'hash':'measured-list'}
        row['saved'].update(path='native-save',sha256='original-save',defs={'native':'defs'})
        return row
    def reading(self,row):return R.record_reading(row,spec(),'same',purpose='visit')
    def test_fixture_readiness_is_not_acceptance(self):
        row=self.incomplete();before=copy.deepcopy(row)
        self.assertEqual(self.reading(row)['state'],READY)
        self.assertEqual(R.record_reading(row,spec(),'same')['state'],'REFUSED')
        self.assertEqual(R.record_reading(row,spec(),'same',selection={'burn':['c']})['state'],'REFUSED')
        self.assertEqual(row,before)
        done=self.complete();done_before=copy.deepcopy(done)
        self.assertEqual(self.reading(done)['state'],READY)
        self.assertEqual(R.record_reading(done,spec(),'same')['state'],'OK')
        self.assertEqual(done,done_before)
        row['scenes']['quiet']['readings']={}
        self.assertEqual(self.reading(row)['state'],READY,'absence of an old observation does not erase the apparatus')
        self.assertEqual(R.record_reading(row,spec(),'same',purpose='unknown')['state'],'REFUSED')
        self.assertEqual(R.record_reading(row,spec(),'same',purpose='visit',selection={'quiet':['a']})['state'],'REFUSED')
    def test_every_original_is_still_required(self):
        original=self.incomplete();mutations=[]
        for state in ('SITE','UNRUN','PARTIAL'):mutations.append(lambda r,state=state:r.update(state=state))
        mutations += [lambda r:r.update(saved={}),lambda r:r.pop('staged'),lambda r:r['staged'].pop('burn'),lambda r:r['scenes'].pop('burn')]
        mutations.append(lambda r: r['saved'].update(confirmed=False))
        for key in ('null','null_before_save','null_before_first_scene','null_after_final_load'):
            mutations.append(lambda r,key=key:r[key].update(state='SITE'))
        for value in (None,float('nan'),float('inf'),True,-1):mutations.append(lambda r,value=value:r['scenes']['burn'].update(wall_seconds=value))
        mutations.append(lambda r:r['scenes']['burn'].update(null_after_load={'state':'SITE'}))
        for change in mutations:
            row=copy.deepcopy(original);change(row);self.assertEqual(self.reading(row)['state'],'REFUSED')
        print('original fixture defects worst=0 false readiness; limit=0; cases='+str(len(mutations)))
    @patch.dict('os.environ',{'FIXTURE_quiet':'100','FIXTURE_burn':'101'})
    def test_auxiliary_maps_remain_required_on_every_null(self):
        configuration=spec();configuration['maps']=[dict(name=n,size=[250,250],biome='fixture',tile_env='FIXTURE_'+n) for n in ('quiet','burn')]
        for s in configuration['scenes']:s['map']=s['name']
        row=self.incomplete();maps={n:dict(name=n,mapId=i+1,tile=i+100,size=[250,250],biome='fixture') for i,n in enumerate(('quiet','burn'))}
        maps['burn__aux']=dict(name='burn__aux',mapId=3,tile=102,size=[250,250],biome='fixture',owner_scene='burn');row['saved']['maps']=maps
        primary={'quiet':1,'burn':2};all_ids=dict(primary,burn__aux=3)
        for k in ('null','null_before_save','null_before_first_scene','null_after_final_load'):row[k]['map_ids']=copy.deepcopy(primary if k=='null' else all_ids)
        for r in row['scenes'].values():r['null_after_load']['map_ids']=copy.deepcopy(all_ids)
        def read(r):return R.record_reading(r,configuration,'same',purpose='visit')['state']
        self.assertEqual(read(row),READY)
        for key in ('null_before_save','null_before_first_scene','null_after_final_load'):
            bad=copy.deepcopy(row);bad[key]['map_ids'].pop('burn__aux');self.assertEqual(read(bad),'REFUSED')
        for name in row['scenes']:
            bad=copy.deepcopy(row);bad['scenes'][name]['null_after_load']['map_ids'].pop('burn__aux');self.assertEqual(read(bad),'REFUSED')
        bad=copy.deepcopy(row);bad['saved']['maps']['burn__aux']['mapId']=4;self.assertEqual(read(bad),'REFUSED')
    def test_targeted_visit_never_restages(self):
        class Saved(Game):
            def stage(self,*a):raise AssertionError('a visit cannot stage')
            def build(self,*a):raise AssertionError('a visit cannot build')
            def save(self,*a):raise AssertionError('a visit cannot save')
            def read(self,scene,staged):
                self.calls.append(('read',scene['name']));return {bar:dict(value='UNMEASURED',evidence='actual source channel absent') for bar in scene['bars']}
        row=self.incomplete();before=copy.deepcopy(row);game=Saved();out=R.visit(game,spec(),'same',row,'quiet')
        self.assertEqual(out['state'],'INCOMPLETE');self.assertEqual([c[1] for c in game.calls if c[0]=='read'],['quiet'])
        self.assertEqual([c for c in game.calls if c[0] in ('load','read')],[('load',row['save']),('read','quiet'),('load',row['save'])])
        self.assertEqual(row,before)
        self.assertEqual(R.visit(Saved(),spec(),'changed',row,'quiet')['state'],'INCOMPLETE')
        with self.assertRaises(R.RangeFault):R.visit(Saved(),spec(),'same',row,'unknown')
    def test_failed_final_restore_remains_a_site_fault(self):
        class Dirty(Game):
            def load(self,save):
                super().load(save)
                if sum(c[0]=='load' for c in self.calls)==2:self.state['fires']=['unexpected-original-fire']
        with self.assertRaisesRegex(R.RangeFault,'SITE:.*unexpected-original-fire'):R.visit(Dirty(),spec(),'same',self.incomplete(),'quiet')
    def gate_fixture(self,root,row):
        version=root/'design/concepts/Example/version';version.mkdir(parents=True)
        (version/'live_plan.md').write_text('fixture plan')
    def test_gate_checks_saved_bytes_and_loaded_list_without_acceptance(self):
        row=self.incomplete()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.gate_fixture(root,row)
            with patch.object(L,'config',return_value=spec()),patch.object(LP,'parse',return_value={'scenarios':spec()['scenes']}),patch.object(L,'input_hash',return_value='same'),patch.object(L,'newest_record',return_value=row),patch.object(L,'saved_file_matches',return_value=True):
                self.assertEqual(L.read_gate(root,'Example',purpose='visit')['state'],READY)
                self.assertEqual(L.read_gate(root,'Example')['state'],'REFUSED')
                with patch.object(L,'newest_record',return_value=self.complete()):
                    self.assertEqual(L.read_gate(root,'Example',purpose='visit')['state'],READY)
                    self.assertEqual(L.read_gate(root,'Example')['state'],'OK')
                with patch.object(L,'saved_file_matches',return_value=False):self.assertEqual(L.read_gate(root,'Example',purpose='visit')['state'],'REFUSED')
                with patch.object(L,'saved_file_matches',side_effect=FileNotFoundError('not on this host')):self.assertEqual(L.read_gate(root,'Example',purpose='visit')['state'],'REFUSED')
                with patch.object(L,'newest_record',return_value=dict(row,loaded_mods={})):self.assertEqual(L.read_gate(root,'Example',purpose='visit')['state'],'REFUSED')
    def test_authorized_visit_uses_original_save_and_rejects_changed_inputs(self):
        class Saved(Game):
            closed=False
            def stage(self,*a):raise AssertionError('a visit cannot stage')
            def build(self,*a):raise AssertionError('a visit cannot build')
            def save(self,*a):raise AssertionError('a visit cannot save')
            def close(self):self.closed=True
            def read(self,scene,staged):
                self.calls.append(('read',scene['name']));return {bar:dict(value='UNMEASURED',evidence='actual source channel absent') for bar in scene['bars']}
        for changed, selected in ((None, 'quiet'), (None, None), ('fingerprint', 'quiet'), ('fingerprint', None), ('contrary', 'quiet'), ('matching', 'quiet'), ('defs', 'quiet'), ('list', 'quiet')):
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);row=self.incomplete();row['game']='ArchBig';self.gate_fixture(root,row)
                record=root/'rehearsal.json';record.write_text(json.dumps(row))
                loaded=row['loaded_mods'] if changed!='list' else {'hash':'other-list'}
                definitions=row['saved']['defs'] if changed!='defs' else {'different':'defs'}
                game=Saved()
                speed_path=Path(SS.path(root,'Example'))
                speed_path.write_text(json.dumps({'scenes':{'quiet':dict(verdict='AGREE',speed='Ultrafast',key='old',claims={'quiet.a':{'slow':['PASS']},'quiet.b':{'slow':['PASS']}})}}))
                if changed in ('contrary','matching'):
                    game.read=lambda scene,staged: {bar:dict(value='FAIL' if changed=='contrary' else 'PASS',evidence='scripted contrary reading') for bar in scene['bars']}
                with patch.object(L,'ROOT',root),patch.object(L,'config',return_value=spec()),patch.object(LP,'parse',return_value={'scenarios':spec()['scenes']}),patch.object(L,'input_hash',return_value='changed' if changed=='fingerprint' else 'same'),patch.object(L,'record_path',return_value=record),patch.object(RC,'live_gate',return_value=dict(state=RC.GATE_OPEN,why=[])),patch.object(L,'newest_record',return_value=row),patch.object(L,'saved_file_matches',return_value=True),patch.object(L,'runtime_mod_list',return_value=loaded),patch.object(L,'put_back_standalone_settings'),patch.object(L,'runtime_defs',return_value=definitions),patch.object(L,'range_mods',return_value=['fixture.package']),patch('scene.open') as opened,patch.object(L,'LibraryDriver',return_value=game),contextlib.redirect_stdout(io.StringIO()):
                    command = ['visit', 'Example', '--game', 'ArchBig']
                    if selected is not None:
                        command += ['--scene', selected]
                    rc = L.main(command)
                    if changed in ('defs', 'list'):
                        self.assertEqual(rc,2);opened.assert_not_called();self.assertEqual(game.calls,[])
                        if changed == 'defs':
                            self.assertFalse(record.with_name('visit.json').exists())
                            self.assertEqual(json.loads(record.read_text()), row)
                    else:
                        self.assertEqual(rc,0 if changed in ('contrary','matching') else 1);opened.assert_called_once()
                        self.assertEqual(opened.call_args.kwargs['needs']['map'],row['save'])
                        self.assertEqual(game.loaded_defs,row['saved']['defs']);self.assertTrue(game.closed)
                        names = [selected] if selected is not None else ['quiet', 'burn']
                        expected_calls = [('load', row['save'])]
                        for name in names:
                            expected_calls.extend([('read', name), ('load', row['save'])])
                        self.assertEqual([c for c in game.calls if c[0] in ('load', 'read')], [c for c in expected_calls if changed not in ('contrary','matching') or c[0]!='read'])
                        written=json.loads(record.with_name('visit.json').read_text())
                        self.assertEqual(written['state'],'COMPLETE' if changed in ('contrary','matching') else 'INCOMPLETE');self.assertEqual(set(written['scenes']), set(names))
                        if changed=='contrary':
                            self.assertEqual(SS.declared_speeds(root,'Example'),{})
                            self.assertIn('quiet.a read FAIL at Ultrafast; speed 1 read PASS',json.loads(speed_path.read_text())['scenes']['quiet']['set_aside']['evidence'])
                            self.assertTrue(written['speed_record'])
                        else:
                            self.assertEqual(SS.declared_speeds(root,'Example'),{'quiet':'Ultrafast'})
                        self.assertNotIn('verdict',written);self.assertEqual(json.loads(record.read_text()),row)
                        self.assertFalse(L.summary_path(root,'Example').exists())

    def test_visit_fingerprints_are_provenance(self):
        row=self.incomplete();row['scene_fingerprints']={'quiet':'old','burn':'old'}
        before=copy.deepcopy(row)
        for name in (None,'quiet'):
            reading=R.record_reading(row,spec(),'new',purpose='visit',scene_name=name,
                                     scene_fingerprints={'quiet':'new','burn':'new'})
            self.assertEqual(reading['state'],READY,reading)
        self.assertEqual(row,before)
        # Identity and contrary null evidence still decide the fixture.
        row['saved']['confirmed']=False
        self.assertEqual(R.record_reading(row,spec(),'new',purpose='visit')['state'],'REFUSED')

    def test_live_authority_precedes_fixture_reuse(self):
        for authority,fixture in ((RC.GATE_REFUSED,READY),(RC.CNL,READY),(RC.GATE_OPEN,'REFUSED'),(RC.GATE_OPEN,'COULD NOT LOOK')):
            with tempfile.TemporaryDirectory() as tmp,patch.object(L,'ROOT',Path(tmp)),patch.object(L,'config',return_value=spec()),patch.object(L,'input_hash',return_value='same'),patch.object(L,'record_path',return_value=Path(tmp)/'range.json'),patch.object(RC,'live_gate',return_value=dict(state=authority,why=['authority'])) as auth,patch.object(L,'read_gate',return_value=dict(state=fixture,why=['fixture'])) as gate,patch.object(L,'runtime_mod_list',side_effect=AssertionError('game before gates')),patch.object(L,'put_back_standalone_settings') as game,contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(L.main(['visit','Example','--game','ArchBig','--scene','quiet']),2);game.assert_not_called()
                if authority==RC.GATE_OPEN:self.assertEqual(gate.call_args.kwargs,{'purpose':'visit','scene_name':'quiet'})
                else:gate.assert_not_called()


def t_fixture_readiness_is_not_acceptance():FixtureVisits().test_fixture_readiness_is_not_acceptance()
def t_every_original_is_still_required():
    t=FixtureVisits();t.test_every_original_is_still_required();t.test_auxiliary_maps_remain_required_on_every_null();t.test_gate_checks_saved_bytes_and_loaded_list_without_acceptance()
def t_targeted_visit_never_restages():
    t=FixtureVisits();t.test_targeted_visit_never_restages();t.test_failed_final_restore_remains_a_site_fault()
def t_live_authority_precedes_fixture_reuse():
    t=FixtureVisits();t.test_live_authority_precedes_fixture_reuse();t.test_authorized_visit_uses_original_save_and_rejects_changed_inputs()
def t_visit_fingerprints_are_provenance():FixtureVisits().test_visit_fingerprints_are_provenance()
def main():
    try:
        for fn in (t_fixture_readiness_is_not_acceptance,t_every_original_is_still_required,t_targeted_visit_never_restages,t_live_authority_precedes_fixture_reuse,t_visit_fingerprints_are_provenance):fn()
    except BaseException:print('fixture visits worst=1 broken promise; limit=0; cases=8');raise
    print('fixture visits worst=0 broken promises; limit=0; cases=8');return 0
if __name__=='__main__':raise SystemExit(main())
