"""Actual public fixture modules in sealed children; never simulated game acceptance."""
import copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
CLI=HERE/'scene_empty_game.py'
class SavedEmpty(unittest.TestCase):
 def fixture(self,root,body):
  mod='EmptyRangeFixture';file='src/RimMandrake/'+mod+'/saved_range.py';path=root/file;path.parent.mkdir(parents=True);path.write_text(body)
  folder=root/'design/concepts'/mod/'version';folder.mkdir(parents=True)
  table=dict(mod=mod,tests=dict(check_one=dict(id='check_one',kind='live_minimal',stage='6',file=file,entry='read',range_scene='family',command='python3 src/RimMandrake/Utils/range_live.py visit '+mod+' --game <free-game> --scene family')),bars=[dict(id='bar_one',decides=['check_one'])])
  spec=dict(mod=mod,scenes=[dict(name='family',module=file,bars=['bar_one'])]);(folder/'test_table.json').write_text(json.dumps(table));(folder/'range.json').write_text(json.dumps(spec));return mod,folder,table,spec
 def call(self,root,mod,checks='check_one'):
  r=subprocess.run([sys.executable,str(CLI),'--root',str(root),'--saved-range',mod,'--checks',checks,'--json'],capture_output=True,text=True,timeout=30)
  self.assertTrue(r.stdout.strip(),r.stderr);return r.returncode,json.loads(r.stdout.strip().splitlines()[-1])
 def test_actual_public_reader_and_nested_pass_mutant(self):
  with tempfile.TemporaryDirectory(prefix='empty-range-') as tmp:
   root=Path(tmp);body="def read(session, staged):\n r=session._look('jawa/list_things')\n return {'bar_one':{'value':'UNMEASURED','evidence':{'family':{'outcome':'UNMEASURED' if not r.get('things') else 'PASS'}}}}\n";mod,_,_,_=self.fixture(root,body)
   rc,got=self.call(root,mod);self.assertEqual(rc,0);self.assertEqual(got['attempted'],['check_one']);self.assertEqual(got['completed'],['check_one']);self.assertEqual(got['vacuous'],[]);self.assertFalse(got['live_evidence'])
   (root/'src/RimMandrake'/mod/'saved_range.py').write_text(body.replace("'UNMEASURED' if not r.get('things') else 'PASS'","'PASS'"))
   rc,got=self.call(root,mod);self.assertEqual(rc,1);self.assertIn(['check_one','$.bar_one.evidence.family.outcome'],got['vacuous'])
 def test_mapping_arity_missing_and_returned_errors_never_complete(self):
  bodies=["def read(session):return {'value':'PASS'}\n","def read(session,staged):raise RuntimeError('actual gate refused')\n","def read(session,staged):return {'value':'ERROR'}\n","def read(session,staged):return {'value':'COULD NOT LOOK'}\n","def read(session,staged):return None\n"]
  for body in bodies:
   with tempfile.TemporaryDirectory(prefix='empty-range-') as tmp:
    root=Path(tmp);mod,_,_,_=self.fixture(root,body);rc,got=self.call(root,mod);self.assertEqual(rc,2);self.assertEqual(got.get('completed',[]),[]);self.assertFalse(got.get('vacuous'));self.assertTrue(got.get('errors') or got.get('did_not_run'))
  for fault in ('check','module','entry','family','missing'):
   with tempfile.TemporaryDirectory(prefix='empty-range-') as tmp:
    root=Path(tmp);mod,folder,table,spec=self.fixture(root,"def read(session,staged):return {'value':'PASS'}\n")
    if fault=='module':table['tests']['check_one']['file']='src/Other/saved_range.py'
    elif fault=='entry':table['tests']['check_one']['entry']='stage'
    elif fault=='family':table['tests']['check_one']['range_scene']='not_declared'
    elif fault=='missing':(root/table['tests']['check_one']['file']).unlink()
    (folder/'test_table.json').write_text(json.dumps(table));rc,got=self.call(root,mod,'unknown_check' if fault=='check' else 'check_one');self.assertEqual(rc,2);self.assertFalse(got.get('completed'));self.assertFalse(got.get('attempted'));self.assertFalse(got.get('vacuous'))
 def test_sandbox_refuses_import_call_process_socket_and_caught_write(self):
  for action in ('write','process','socket','import_write','caught_write'):
   with tempfile.TemporaryDirectory(prefix='empty-range-') as tmp:
    root=Path(tmp);target=root/'forbidden_marker';snippet={'write':f"open({str(target)!r},'w').write('bad')",'process':"__import__('subprocess').run(['true'])",'socket':"__import__('socket').create_connection(('127.0.0.1',9))",'import_write':f"open({str(target)!r},'w').write('bad')",'caught_write':f"try:open({str(target)!r},'w').write('bad')\nexcept PermissionError:pass"}[action]
    body=snippet+'\ndef read(session,staged):return {\'value\':\'UNMEASURED\'}\n' if action=='import_write' else 'def read(session,staged):\n '+snippet.replace('\n','\n ')+'\n return {\'value\':\'UNMEASURED\'}\n'
    mod,_,_,_=self.fixture(root,body);rc,got=self.call(root,mod);self.assertEqual(rc,2);self.assertFalse(target.exists());self.assertFalse(got.get('completed'));self.assertGreater(got.get('refused_count',0),0,action)
 def test_actual_leaningscrub_public_reader_errors_before_any_side_effect(self):
  root=HERE.parents[2];rc,got=self.call(root,'LeaningScrub','sc_wind_plain');self.assertEqual(rc,2);self.assertEqual(got['attempted'],['sc_wind_plain']);self.assertEqual(got['completed'],[]);self.assertEqual(got['refused_count'],0);self.assertIn('original primary map',got['errors']['sc_wind_plain']);self.assertFalse(got['live_evidence'])
 def test_certificate_call_helper_refuses_nested_pass_and_preserves_errors(self):
  import scene_empty_range as E
  with tempfile.TemporaryDirectory(prefix='empty-range-') as tmp:
   root=Path(tmp);mod,_,table,_=self.fixture(root,"def read(session,staged):return {'bar_one':{'evidence':{'outcome':'PASS'}}}\n");rows=[];missing=[]
   E.certificate_rows(root,mod,table,{'check_one':[('bar_one','check_one')]},lambda *args:rows.append(args),missing,timeout=30)
   self.assertEqual(len(rows),1);self.assertEqual(rows[0][2:4],('asks_on_empty_game','REFUSED'));self.assertFalse(missing)
   (root/'src/RimMandrake'/mod/'saved_range.py').write_text("def read(session,staged):raise RuntimeError('actual gate refused')\n")
   rows=[];missing=[];E.certificate_rows(root,mod,table,{'check_one':[('bar_one','check_one')]},lambda *args:rows.append(args),missing,timeout=30);self.assertFalse(rows);self.assertTrue(any('ERROR' in s and 'actual gate refused' in s for s in missing))
 def test_certificate_malformed_partial_timeout_and_mixed_pass_error_never_complete(self):
  import scene_empty_range as E
  from types import SimpleNamespace
  with tempfile.TemporaryDirectory(prefix='empty-range-') as tmp:
   root=Path(tmp);mod,_,table,_=self.fixture(root,"def read(session,staged):return {'bar_one':{'value':'UNMEASURED'}}\n")
   rc,real=self.call(root,mod)
   for fault in ('missing_entry','duplicate','foreign','false_complete','wrong_exit','cnl','timeout'):
    packet=copy.deepcopy(real);exit_code=rc
    if fault=='missing_entry':packet.pop('entries')
    elif fault=='duplicate':packet['attempted']*=2
    elif fault=='foreign':packet['completed'].append('foreign')
    elif fault=='false_complete':packet['entries']['check_one']['status']='ERROR';packet['errors']['check_one']='gate failure'
    elif fault=='wrong_exit':exit_code=2
    elif fault=='cnl':packet={'did_not_run':'no tool'}
    def runner(*a,**kw):
     if fault=='timeout':raise subprocess.TimeoutExpired(a[0],kw['timeout'])
     return SimpleNamespace(stdout=json.dumps(packet),returncode=exit_code)
    rows=[];missing=[];E.certificate_rows(root,mod,table,{'check_one':[('bar_one','check_one')]},lambda *args:rows.append(args),missing,timeout=30,runner=runner);self.assertFalse(rows,fault);self.assertTrue(missing,fault)
   (root/'src/RimMandrake'/mod/'saved_range.py').write_text("def read(session,staged):return {'value':'ERROR','evidence':{'family':'PASS'}}\n")
   rows=[];missing=[];E.certificate_rows(root,mod,table,{'check_one':[('bar_one','check_one')]},lambda *args:rows.append(args),missing,timeout=30);self.assertEqual(len(rows),1);self.assertTrue(missing)

 def test_actual_certificate_routes_public_reader_instead_of_suite_fallback(self):
  sys.path.insert(0,str(HERE.parent/'rimflow'));import judge_certificate as J
  with tempfile.TemporaryDirectory(prefix='empty-range-') as tmp:
   root=Path(tmp);mod,_,table,_=self.fixture(root,"def read(session,staged):return {'bar_one':{'evidence':{'outcome':'PASS'}}}\n");rows=[];missing=[]
   J._asks_on_empty_game(str(root),table,lambda *args:rows.append(args),missing)
   self.assertEqual(len(rows),1);self.assertEqual(rows[0][2:4],('asks_on_empty_game','REFUSED'));self.assertFalse(missing)


def t_actual_public_reader():SavedEmpty().test_actual_public_reader_and_nested_pass_mutant()
def t_strict_mapping_and_absence():
 t=SavedEmpty();t.test_mapping_arity_missing_and_returned_errors_never_complete();t.test_actual_leaningscrub_public_reader_errors_before_any_side_effect()
def t_sandbox_stays_closed():SavedEmpty().test_sandbox_refuses_import_call_process_socket_and_caught_write()
def t_certificate_conserves_errors():
 t=SavedEmpty();t.test_certificate_call_helper_refuses_nested_pass_and_preserves_errors();t.test_certificate_malformed_partial_timeout_and_mixed_pass_error_never_complete();t.test_actual_certificate_routes_public_reader_instead_of_suite_fallback()
def main():
 try:
  for test in (t_actual_public_reader,t_strict_mapping_and_absence,t_sandbox_stays_closed,t_certificate_conserves_errors):test()
 except BaseException:
  import traceback;traceback.print_exc();print('saved empty range worst=1 unsafe/misclassified readings limit=0 methods=7');return 1
 print('saved empty range worst=0 unsafe/misclassified readings limit=0 methods=7');return 0
if __name__=='__main__':raise SystemExit(main())
