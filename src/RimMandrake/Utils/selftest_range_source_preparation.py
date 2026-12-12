"""Source preparation at the actual range build seam; no bridge or game."""
import copy,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import range_live as L

class Preparation(unittest.TestCase):
    def driver(self):
        self.calls=[]
        def prepare(session,spec):self.calls.append('prepare');return {'native':'original proof'}
        module=SimpleNamespace(prepare=prepare)
        driver=L.LibraryDriver(SimpleNamespace(),dict(mod='Example',null_ticks=1,scenes=[dict(name='one',size=[3,3],bars=['bar'],disturbs=['none'],interferers=['fire'])],preparation=dict(module=Path(__file__).resolve().relative_to(L.ROOT).as_posix(),inputs=[])))
        driver.module=lambda row:module
        return driver,module
    def test_actual_build_prepares_once_before_any_native_map_build(self):
        driver,module=self.driver()
        with patch.object(L.MapSlotsMixin,'build',side_effect=lambda bays:self.calls.append('build')):driver.build([])
        self.assertEqual(self.calls,['prepare','build']);self.assertEqual(driver.s.range_preparation,{'native':'original proof'})
    def test_actual_saved_reuse_loads_original_without_source_preparation(self):
        driver,module=self.driver();prior=dict(fingerprint='same',saved={'confirmed':True,'defs':[]},save='original_range')
        with patch.object(driver,'load',side_effect=lambda name:self.calls.append(('load',name))),patch.object(driver,'quiet'),patch.object(L.R,'null_run',return_value={'state':'PASS'}):
            L.R.prepare(driver,driver.spec,prior,'same')
        self.assertEqual(self.calls,[('load','original_range')])
    def test_missing_invalid_or_failed_proof_never_builds_maps(self):
        for result in (None,{},'PASS',{'opaque':object()}):
            driver,module=self.driver();module.prepare=lambda *a:result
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
            self.assertEqual(set(L.preparation_paths(root,spec)),{module,data})
            for bad in ('missing.json','../outside.json',str(Path(foreign)/'external.json')):
                mutant=copy.deepcopy(spec);mutant['preparation']['inputs']=[bad]
                with self.assertRaises(L.R.RangeFault):L.preparation_paths(root,mutant)
            external=Path(foreign)/'external.json';external.write_text('{}');(root/'linked.json').symlink_to(external)
            spec['preparation']['inputs']=['linked.json']
            with self.assertRaises(L.R.RangeFault):L.preparation_paths(root,spec)
    def test_real_fingerprint_includes_module_imports_and_declared_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);base=root/'design/concepts/Example/version';base.mkdir(parents=True)
            for name in ('range.json','live_plan.md','locked_bars.json','small_list.json'):(base/name).write_text('{}')
            module=root/'src/Example/preparation.py';module.parent.mkdir(parents=True);module.write_text('import source_helper\ndef prepare(session,spec):return {}\n')
            helper=module.with_name('source_helper.py');helper.write_text('ORIGINAL=1\n')
            data=root/'source.json';data.write_text('{"sha":"first"}')
            spec=dict(scenes=[],preparation=dict(module='src/Example/preparation.py',inputs=['source.json']))
            source=root/'src/RimMandrake';source.mkdir(parents=True)
            (source/'Utils').symlink_to(L.HERE,target_is_directory=True)
            (source/'bridgetools').symlink_to(L.HERE.parent/'bridgetools',target_is_directory=True)
            with patch.object(L,'HERE',source/'Utils'),patch.object(L,'local_mod_dirs',return_value=[]):
                first=L.input_hash(root,'Example',spec)
                for file in (module,helper,data):
                    before=file.read_text();file.write_text(before+'\n')
                    self.assertNotEqual(first,L.input_hash(root,'Example',spec),file.name)
                    file.write_text(before)

def t_fresh_source_before_build():
    case=Preparation();case.test_actual_build_prepares_once_before_any_native_map_build();case.test_missing_invalid_or_failed_proof_never_builds_maps()
def t_reuse_never_reloads_source():
    case=Preparation();case.test_actual_saved_reuse_loads_original_without_source_preparation();case.test_legacy_range_calls_no_preparation_module()
def t_preparation_inputs_stale_range():Preparation().test_real_fingerprint_includes_module_imports_and_declared_metadata()
def t_preparation_stays_in_repository():Preparation().test_preparation_paths_refuse_missing_escape_and_external_link()
def main():
    t_fresh_source_before_build();t_reuse_never_reloads_source();t_preparation_inputs_stale_range();t_preparation_stays_in_repository()
    print('range source preparation worst=0 faults; limit=0; cases=6');return 0
if __name__=='__main__':raise SystemExit(main())
