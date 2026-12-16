"""Source preparation at the actual range build seam; no bridge or game."""
import contextlib,copy,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import range_live as L

class Preparation(unittest.TestCase):
    def driver(self,proof=None,prepare_fn=None,stage_fn=None,read_fn=None, *, mutate_proof=False):
        self.calls=[]
        payload={'native':'original proof'} if proof is None else proof
        def prepare(session,spec):
            self.calls.append('prepare')
            return copy.deepcopy(payload)
        def stage(session,bay):
            self.calls.append(('stage',bay['name']))
            got=getattr(session,'range_preparation',None)
            if not isinstance(got,dict) or not got:raise L.R.RangeFault('missing preparation proof')
            return {'proof':copy.deepcopy(got)}
        def read(session,staged):
            self.calls.append(('read',copy.deepcopy(staged)))
            got=staged.get('proof') if isinstance(staged,dict) else None
            if not isinstance(got,dict) or not got:raise L.R.RangeFault('missing staged preparation proof')
            evidence = copy.deepcopy(got)
            if mutate_proof:
                got['reader_note'] = 'local to this read'
            return {'bar':{'value':'PASS','evidence':evidence}}
        module=SimpleNamespace(prepare=prepare_fn or prepare,stage=stage_fn or stage,read=read_fn or read)
        session=SimpleNamespace(_aliases={},run=lambda *a,**k:None)
        spec=dict(mod='Example',null_ticks=1,scenes=[dict(name='one',size=[3,3],bars=['bar'],disturbs=['none'],interferers=['fire'])],
                  preparation=dict(module=Path(__file__).resolve().relative_to(L.ROOT).as_posix(),inputs=[]))
        driver=L.LibraryDriver(session,spec)
        driver.module=lambda row:module
        return driver,module

    @contextlib.contextmanager
    def transport(self,driver):
        clean=dict(fires=[],things=[],hostiles=[],downed=[],errors=[],weather='Clear')
        with (patch.object(L.MapSlotsMixin,'build',side_effect=lambda bays:self.calls.append('build')),
              patch.object(driver,'load',side_effect=lambda name:self.calls.append(('load',name))),
              patch.object(driver,'quiet'),
              patch.object(driver,'snapshot',return_value=clean),
              patch.object(driver,'advance'),
              patch.object(driver,'settle_cast',return_value={'transport':'no cast in this source preparation fixture'}),
              patch.object(driver,'clear_hidden',return_value=[]),  # no map of this fixture holds a hidden hostile
              patch.object(driver,'save',side_effect=lambda name:dict(save=name,confirmed=True,defs='d1',sha256='0'*64,path=name+'.rws'))):
            yield

    def test_actual_build_prepares_once_before_any_native_map_build(self):
        driver,module=self.driver()
        with patch.object(L.MapSlotsMixin,'build',side_effect=lambda bays:self.calls.append('build')):driver.build([])
        self.assertEqual(self.calls,['prepare','build']);self.assertEqual(driver.s.range_preparation,{'native':'original proof'})

    def test_fresh_rehearse_persists_proof_in_staged_manifest_and_feeds_stage_and_read(self):
        driver,_=self.driver()
        with self.transport(driver):
            record=L.R.rehearse(driver,driver.spec,'fp1')
        self.assertEqual(record['state'],'COMPLETE')
        self.assertEqual(record['staged']['one']['data']['proof'],{'native':'original proof'})
        self.assertEqual(record['scenes']['one']['readings']['bar']['evidence'],{'native':'original proof'})
        self.assertEqual(self.calls.count('prepare'),1)
        self.assertLess(self.calls.index('prepare'),self.calls.index('build'))
        self.assertLess(self.calls.index('build'),self.calls.index(('stage','one')))
        self.assertLess(self.calls.index(('stage','one')),self.calls.index(('read',{'proof':{'native':'original proof'}})))

    def test_actual_saved_reuse_loads_original_without_source_preparation(self):
        fresh_driver,_=self.driver()
        with self.transport(fresh_driver):
            prior=L.R.rehearse(fresh_driver,fresh_driver.spec,'fp1')
        self.assertEqual(prior['state'],'COMPLETE')
        before=copy.deepcopy(prior)
        reuse_driver,_=self.driver(
            mutate_proof=True,
            prepare_fn=lambda *a:(_ for _ in ()).throw(AssertionError('source preparation called on reuse')),
            stage_fn=lambda *a:(_ for _ in ()).throw(AssertionError('stage called on reuse')))
        with self.transport(reuse_driver):
            reused=L.R.rehearse(reuse_driver,reuse_driver.spec,'fp1',previous=prior)
        self.assertEqual(reused['state'],'COMPLETE')
        self.assertNotIn('prepare',self.calls);self.assertNotIn('build',self.calls)
        self.assertIn(('load',prior['save']),self.calls)
        self.assertEqual(reused['staged']['one']['data']['proof'],{'native':'original proof'})
        self.assertEqual(reused['scenes']['one']['readings']['bar']['evidence'],{'native':'original proof'})
        self.assertEqual(prior,before)
        missing_proof = copy.deepcopy(prior)
        missing_proof['staged']['one']['data'] = {}
        with self.transport(reuse_driver):
            refused = L.R.rehearse(reuse_driver, reuse_driver.spec, 'fp1', previous=missing_proof)
        self.assertNotEqual(refused['state'], 'COMPLETE')
        self.assertIn('missing staged preparation proof', refused['why'])

        missing_staged=copy.deepcopy(prior);missing_staged.pop('staged')
        # A record with no staged map is no standing save (scene_range.standing): the run stages the range afresh, with its preparation.
        self.assertFalse(L.R.standing(missing_staged))
        missing_driver,_=self.driver()
        with self.transport(missing_driver):
            redone=L.R.rehearse(missing_driver,missing_driver.spec,'fp1',previous=missing_staged)
        self.assertEqual(redone['state'],'COMPLETE');self.assertIn('prepare',self.calls);self.assertIn('build',self.calls)

    def test_visit_retains_original_proof_without_preparation_or_mutation(self):
        fresh_driver,_=self.driver()
        with self.transport(fresh_driver):
            prior=L.R.rehearse(fresh_driver,fresh_driver.spec,'fp1')
        before=copy.deepcopy(prior)
        visit_driver,_=self.driver(
            mutate_proof=True,
            prepare_fn=lambda *a:(_ for _ in ()).throw(AssertionError('source preparation called on visit')),
            stage_fn=lambda *a:(_ for _ in ()).throw(AssertionError('stage called on visit')))
        with self.transport(visit_driver):
            visited=L.R.visit(visit_driver,visit_driver.spec,'fp1',prior)
        self.assertEqual(visited['state'],'COMPLETE')
        first_read = next(i for i, call in enumerate(self.calls) if call[0] == 'read')
        self.assertIn(('load', prior['save']), self.calls[:first_read])
        self.assertNotIn('prepare',self.calls);self.assertNotIn('build',self.calls)
        self.assertEqual(visited['scenes']['one']['readings']['bar']['evidence'],{'native':'original proof'})
        self.assertEqual(prior,before)
        missing_proof=copy.deepcopy(prior);missing_proof['staged']['one']['data']={}
        with self.transport(visit_driver):
            with self.assertRaisesRegex(L.R.RangeFault,'missing staged preparation proof'):
                L.R.visit(visit_driver,visit_driver.spec,'fp1',missing_proof)
            changed = L.R.visit(visit_driver,visit_driver.spec,'fp2',prior)
            self.assertEqual(changed['state'],'COMPLETE')
            self.assertEqual(changed['scenes']['one']['readings']['bar']['evidence'],{'native':'original proof'})
            self.assertEqual(prior,before)
        stale_driver,_=self.driver(proof={'native':'fresh proof'})
        # A changed fingerprint never rebuilds the standing save: it is loaded and each bay is staged again in place, with a fresh preparation.
        with self.transport(stale_driver),patch.object(L._SingleMapDriver,'clear_bay'):
            rebuilt=L.R.rehearse(stale_driver,stale_driver.spec,'fp2',previous=prior)
        self.assertEqual(rebuilt['state'],'COMPLETE',(rebuilt.get('why'),rebuilt.get('faults'),rebuilt.get('stopped')))
        self.assertIn('prepare',self.calls);self.assertNotIn('build',self.calls);self.assertIn(('load',prior['save']),self.calls)
        self.assertEqual(rebuilt['staged']['one']['data']['proof'],{'native':'fresh proof'})
        self.assertEqual(rebuilt['scenes']['one']['readings']['bar']['evidence'],{'native':'fresh proof'})

    def test_missing_invalid_or_failed_proof_never_builds_maps(self):
        for result in (None,{},'PASS',{'opaque':object()},{'nan':float('nan')}):
            driver,module=self.driver();module.prepare=lambda *a:result
            with patch.object(L.MapSlotsMixin,'build') as build:
                with self.assertRaises(L.R.RangeFault):driver.build([])
                build.assert_not_called()
        driver,module=self.driver();del module.prepare
        with patch.object(L.MapSlotsMixin,'build') as build:
            with self.assertRaises(L.R.RangeFault):driver.build([])
            build.assert_not_called()
        driver,module=self.driver();module.prepare=lambda *a:(_ for _ in ()).throw(ValueError('source load failed'))
        with patch.object(L.MapSlotsMixin,'build') as build:
            with self.assertRaisesRegex(L.R.RangeFault,'source load failed'):driver.build([])
            build.assert_not_called()

    def test_legacy_range_calls_no_preparation_module(self):
        driver=L.LibraryDriver(SimpleNamespace(),{})
        driver.module=lambda *a:(_ for _ in ()).throw(AssertionError('new module called'))
        with patch.object(L.MapSlotsMixin,'build',return_value='legacy'):self.assertEqual(driver.build([]),'legacy')

    def test_preparation_paths_refuse_missing_escape_and_external_link(self):
        with tempfile.TemporaryDirectory() as tmp,tempfile.TemporaryDirectory() as foreign:
            root=Path(tmp);module=root/'src/Example/preparation.py';module.parent.mkdir(parents=True);module.write_text('def prepare(session,spec):return {}\n')
            data=root/'source.json';data.write_text('{"original":"sha"}')
            spec=dict(preparation=dict(module='src/Example/preparation.py',inputs=['source.json']))
            self.assertEqual(set(L.preparation_paths(root,spec)),{module.resolve(),data.resolve()})
            mutant=copy.deepcopy(spec);mutant['preparation']['inputs']=['missing.json']
            with self.assertRaisesRegex(L.R.RangeFault,'missing\\.json'):L.preparation_paths(root,mutant)
            for bad in ('../outside.json',str(Path(foreign)/'external.json'),'src/Example'):
                mutant=copy.deepcopy(spec);mutant['preparation']['inputs']=[bad]
                with self.assertRaises(L.R.RangeFault):L.preparation_paths(root,mutant)
            external=Path(foreign)/'external.json';external.write_text('{}');(root/'linked.json').symlink_to(external)
            mutant=copy.deepcopy(spec);mutant['preparation']['inputs']=['linked.json']
            with self.assertRaises(L.R.RangeFault):L.preparation_paths(root,mutant)
            mutant=copy.deepcopy(spec);mutant['preparation']['module']='src/Example/missing_mod.py'
            with self.assertRaisesRegex(L.R.RangeFault,'missing_mod\\.py'):L.preparation_paths(root,mutant)
            external_py=Path(foreign)/'external.py';external_py.write_text('def prepare(s,p):return {}\n')
            (root/'linked.py').symlink_to(external_py)
            for bad in ('../outside.py',str(external_py),'linked.py','src/Example','source.json'):
                mutant=copy.deepcopy(spec);mutant['preparation']['module']=bad
                with self.assertRaises(L.R.RangeFault):L.preparation_paths(root,mutant)
            for bad_prep in ({'module':'src/Example/preparation.py'},{'module':'src/Example/preparation.py','inputs':'source.json'},{'module':'src/Example/preparation.py','inputs':[],'extra':1}):
                with self.assertRaises(L.R.RangeFault):L.preparation_paths(root,dict(preparation=bad_prep))

    def test_real_module_not_imported_when_declared_input_missing_and_loads_when_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);marker=root/'imported.flag'
            module=root/'src/Example/preparation.py';module.parent.mkdir(parents=True)
            module.write_text(f'from pathlib import Path\nPath({str(marker)!r}).write_text("imported")\ndef prepare(session,spec):return {{"native":"from_real_module"}}\n')
            data=root/'source.json';data.write_text('{"sha":"first"}')
            bad_driver=L.LibraryDriver(SimpleNamespace(),dict(preparation=dict(module='src/Example/preparation.py',inputs=['missing_source.json'])))
            with patch.object(L,'ROOT',root),patch.object(L.MapSlotsMixin,'build') as build:
                with self.assertRaisesRegex(L.R.RangeFault,'missing_source\\.json'):bad_driver.build([])
                build.assert_not_called()
            self.assertFalse(marker.exists());self.assertEqual(bad_driver.modules,{})
            ok_driver=L.LibraryDriver(SimpleNamespace(),dict(preparation=dict(module='src/Example/preparation.py',inputs=['source.json'])))
            with patch.object(L,'ROOT',root),patch.object(L.MapSlotsMixin,'build',return_value='built') as build:
                self.assertEqual(ok_driver.build([]),'built')
                build.assert_called_once_with([])
            self.assertTrue(marker.exists());self.assertEqual(ok_driver.s.range_preparation,{'native':'from_real_module'})

    def test_real_fingerprint_includes_module_imports_and_declared_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);base=root/'design/concepts/Example/version';base.mkdir(parents=True)
            for name in ('range.json','live_plan.md','locked_bars.json','small_list.json'):(base/name).write_text('{}')
            module=root/'src/Example/preparation.py';module.parent.mkdir(parents=True);module.write_text('import source_helper\ndef prepare(session,spec):return {}\n')
            helper=module.with_name('source_helper.py');helper.write_text('ORIGINAL=1\n')
            data=root/'source.json';data.write_text('{"sha":"first"}')
            secondary = root / 'source_metadata.json'
            secondary.write_text('{"source": "second"}')
            spec=dict(scenes=[],preparation=dict(module='src/Example/preparation.py',
                                                 inputs=['source.json', secondary.name]))
            source=root/'src/RimMandrake';source.mkdir(parents=True)
            (source/'Utils').symlink_to(L.HERE,target_is_directory=True)
            (source/'bridgetools').symlink_to(L.HERE.parent/'bridgetools',target_is_directory=True)
            with patch.object(L,'HERE',source/'Utils'),patch.object(L,'local_mod_dirs',return_value=[]):
                first=L.input_hash(root,'Example',spec)
                self.assertEqual(first,L.input_hash(root,'Example',spec))
                for file in (module, helper, data, secondary):
                    before=file.read_text();file.write_text(before+'\n')
                    self.assertNotEqual(first,L.input_hash(root,'Example',spec),file.name)
                    file.write_text(before)
                    self.assertEqual(first,L.input_hash(root,'Example',spec),file.name)

def t_fresh_source_before_build():
    case=Preparation();case.test_actual_build_prepares_once_before_any_native_map_build();case.test_fresh_rehearse_persists_proof_in_staged_manifest_and_feeds_stage_and_read();case.test_missing_invalid_or_failed_proof_never_builds_maps()
def t_reuse_never_reloads_source():
    case=Preparation();case.test_actual_saved_reuse_loads_original_without_source_preparation();case.test_visit_retains_original_proof_without_preparation_or_mutation();case.test_legacy_range_calls_no_preparation_module()
def t_preparation_inputs_stale_range():Preparation().test_real_fingerprint_includes_module_imports_and_declared_metadata()
def t_preparation_stays_in_repository():
    case=Preparation();case.test_preparation_paths_refuse_missing_escape_and_external_link();case.test_real_module_not_imported_when_declared_input_missing_and_loads_when_valid()
def main():
    t_fresh_source_before_build();t_reuse_never_reloads_source();t_preparation_inputs_stale_range();t_preparation_stays_in_repository()
    print('range source preparation worst=0 faults; limit=0; cases=9');return 0
if __name__=='__main__':raise SystemExit(main())
