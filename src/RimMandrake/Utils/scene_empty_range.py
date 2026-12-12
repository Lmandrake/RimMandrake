"""Strict public saved-reader adapter, executed only in scene_empty_game's sandbox."""
import hashlib,importlib.util,inspect,json,re,shlex,subprocess,sys
from collections import Counter
from pathlib import Path

class Unavailable(RuntimeError):pass

def need(value,why):
 if not value:raise ValueError(why)
def identity(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class EmptySession:
 def __init__(self,runtime):
  self.id='empty-game-sandbox';self.game=None;self.hand=None;self._insession=False;self.contract=None;self._aliases={};self.closed=False;self.calls=[];self.empty=runtime.EmptyGame();self.bridge=self.Bridge(self)
 class Bridge:
  def __init__(self,session):self.session=session
  def call(self,tool,args=None,**kw):return self.session._look(tool,**dict(args or {},**kw))
 def _look(self,tool,**args):
  self.calls.append(tool);return self.empty.call(tool,**args)
 _call=_look
 def run(self,*args,**kwargs):raise Unavailable('empty game has no armed native clock')
 def stage(self,*args,**kwargs):raise Unavailable('empty game cannot stage original actors')
 def _end_hand(self,*args,**kwargs):raise Unavailable('empty game has no original hand')
 def _load(self,*args,**kwargs):raise Unavailable('empty game has no saved original')
 def _arm(self,*args,**kwargs):raise Unavailable('empty game has no native transport')


def terminals(value,path='$',seen=None):
 """Read returned observations, including nested bar/family receipts."""
 seen=set() if seen is None else seen
 if isinstance(value,str):return [(path,value)] if value in ('PASS','FAIL','UNMEASURED','ERROR','COULD NOT LOOK','CNL','CAPTURED','LATER') else []
 if isinstance(value,(dict,list,tuple)):
  need(id(value) not in seen,'cyclic returned observations');seen.add(id(value));out=[]
  try:
   iterator=value.items() if isinstance(value,dict) else enumerate(value)
   for key,row in iterator:out.extend(terminals(row,path+('.'+str(key) if isinstance(value,dict) else '['+str(key)+']'),seen))
   return out
  finally:seen.remove(id(value))
 return []


def request(root,mod,checks):
 need(isinstance(mod,str) and re.fullmatch(r'[A-Za-z0-9_-]+',mod),'bad mod name')
 root=Path(root).resolve();folder=root/'design/concepts'/mod/'version';table=json.loads((folder/'test_table.json').read_text());spec=json.loads((folder/'range.json').read_text())
 need(table.get('mod')==mod and spec.get('mod')==mod and isinstance(table.get('tests'),dict) and isinstance(spec.get('scenes'),list),'actual table/range mod or shape differs')
 declared={}
 for scene in spec['scenes']:
  need(isinstance(scene,dict) and isinstance(scene.get('name'),str) and scene['name'] and scene['name'] not in declared,'declared range scene absent/duplicated');declared[scene['name']]=scene
 tests=table['tests'];wanted=sorted(checks) if checks is not None else sorted(k for k,r in tests.items() if isinstance(r,dict) and str(r.get('kind','')).startswith('live') and r.get('range_scene'))
 need(wanted and all(isinstance(c,str) and c for c in wanted) and len(wanted)==len(set(wanted)),'requested actual checks absent/duplicated')
 expected='src/RimMandrake/'+mod+'/saved_range.py';valid={};errors={}
 for check in wanted:
  try:
   row=tests.get(check);need(isinstance(row,dict) and str(row.get('kind','')).startswith('live') and str(row.get('stage')) in ('6','in_game'),'requested check absent or not a live decider')
   family=row.get('range_scene');need(family in declared,'check has no declared saved range scene')
   need(row.get('file')==expected and row.get('entry')=='read' and declared[family].get('module')==expected,'check file/entry or declared module is not the actual public saved reader')
   need(shlex.split(row.get('command',''))==['python3','src/RimMandrake/Utils/range_live.py','visit',mod,'--game','<free-game>','--scene',family],'check does not name its exact actual range visit command')
   valid[check]=family
  except (ValueError,TypeError) as error:errors[check]=str(error)
 full=root/expected;need(full.resolve().is_relative_to(root),'saved reader leaves repository root')
 return table,wanted,valid,errors,full


def range_file_vacuous(root,mod,checks=None,*,runtime):
 """Caller installs the irreversible sandbox before this import/entry call."""
 try:table,wanted,valid,errors,full=request(root,mod,checks)
 except (OSError,ValueError,TypeError,KeyError) as error:return None,type(error).__name__+': '+str(error)
 out=dict(schema=1,source='public_saved_range_empty',mod=mod,table_identity=identity(table),requested=wanted,attempted=[],completed=[],vacuous=[],errors=errors,entries={},live_evidence=False)
 entry=None
 if valid:
  try:
   need(full.is_file(),'actual saved public reader file missing')
   for folder in (full.parent,Path(runtime.HERE),Path(runtime.HERE)/'modcheck',Path(root)/'src/RimMandrake/rimflow'):
    if str(folder) not in sys.path:sys.path.insert(0,str(folder))
   spec=importlib.util.spec_from_file_location('saved_range_empty_public',full);module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
   entry=getattr(module,'read',None);need(callable(entry),'actual public read entry missing');params=list(inspect.signature(entry).parameters.values())
   need(len(params)==2 and all(p.kind in (p.POSITIONAL_ONLY,p.POSITIONAL_OR_KEYWORD) and p.default is p.empty for p in params),'actual public read has unsupported arity; needs exactly(session, staged)')
  except BaseException as error:
   for check in valid:out['errors'][check]='reader import/signature: '+type(error).__name__+': '+str(error)
   entry=None
 if entry is not None:
  for check,family in valid.items():
   session=EmptySession(runtime);out['attempted'].append(check);before=len(runtime.REFUSED)
   try:
    with runtime._VirtualClock():result=entry(session,dict(scene=family))
    rows=terminals(result);need(rows,'actual public reader returned no terminal observations')
    out['vacuous'].extend([check,path] for path,value in rows if value=='PASS')
    problem=[path+': '+value for path,value in rows if value in ('ERROR','COULD NOT LOOK','CNL')]
    need(not problem,'actual returned errors: '+', '.join(problem))
    need(len(runtime.REFUSED)==before,'reader needed an act refused by the empty sandbox')
    out['completed'].append(check);out['entries'][check]=dict(status='VACUOUS' if any(v=='PASS' for _,v in rows) else 'OBSERVED_ABSENCE',terminals=rows,calls=session.calls)
   except BaseException as error:
    out['errors'][check]=type(error).__name__+': '+str(error);out['entries'][check]=dict(status='ERROR',calls=session.calls)
 for check in wanted:
  if check not in out['entries']:out['entries'][check]=dict(status='DID_NOT_RUN',why=out['errors'].get(check,'entry not invoked'))
 out.update(refused=runtime.REFUSED[:20],refused_count=len(runtime.REFUSED),refused_acts=sorted([a,n] for a,n in Counter(runtime.REFUSED).items()))
 return out,None


def cli(root,mod,checks,json_output,*,runtime):
 runtime.sandbox();got,why=range_file_vacuous(root,mod,checks, runtime=runtime)
 if json_output:print(json.dumps({'did_not_run':why} if got is None else got,sort_keys=True))
 elif got is None:print('DID NOT RUN: '+why)
 else:
  for check,path in got['vacuous']:print('VACUOUS '+check+' '+path)
  for check,error in got['errors'].items():print('ERROR '+check+' '+error)
  print('actual public readers attempted=%d completed=%d vacuous=%d; live_evidence=false'%(len(got['attempted']),len(got['completed']),len(got['vacuous'])))
 return 2 if got is None else 1 if got['vacuous'] else 2 if got['errors'] or got['refused_count'] or set(got['completed'])!=set(got['requested']) else 0


def certificate_rows(root,mod,table,refs,row,did_not_run,*,timeout,runner=subprocess.run):
 """Integration seam: JC passes actual bar/check refs and its existing timeout."""
 wanted=sorted(refs);command=[sys.executable,str(Path(__file__).with_name('scene_empty_game.py')),'--root',str(root),'--saved-range',mod,'--checks',','.join(wanted),'--json']
 try:
  result=runner(command,capture_output=True,text=True,timeout=timeout);got=json.loads(result.stdout.strip().splitlines()[-1])
  need(isinstance(got,dict) and got.get('schema')==1 and got.get('source')=='public_saved_range_empty' and got.get('mod')==mod and got.get('table_identity')==identity(table) and got.get('requested')==wanted and got.get('live_evidence') is False,'saved empty adapter result/table scope differs: '+str(got.get('did_not_run')))
  need(isinstance(got.get('attempted'),list) and isinstance(got.get('completed'),list) and set(got['completed'])<=set(got['attempted'])<=set(wanted) and isinstance(got.get('errors'),dict) and isinstance(got.get('vacuous'),list),'saved empty adapter completion shape unreadable')
  need(all(isinstance(p,list) and len(p)==2 and p[0] in wanted and p[0] in got['attempted'] and isinstance(p[1],str) for p in got['vacuous']),'saved empty adapter returned foreign PASS paths')
  need(len(set(got['attempted']))==len(got['attempted']) and len(set(got['completed']))==len(got['completed']) and set(got['errors'])<=set(wanted),'saved empty adapter duplicated/foreign invocation or error')
  entries=got.get('entries');need(isinstance(entries,dict) and set(entries)==set(wanted),'saved empty adapter omitted actual entry readings')
  for check in wanted:
   entry=entries[check];need(isinstance(entry,dict),'saved empty adapter entry unreadable')
   need((check in got['completed'] and entry.get('status') in ('VACUOUS','OBSERVED_ABSENCE') and check not in got['errors']) or (check not in got['completed'] and entry.get('status') in ('ERROR','DID_NOT_RUN') and check in got['errors']),'saved empty adapter mislabeled completion/error')
  expected_rc=1 if got['vacuous'] else 2 if got['errors'] or got.get('refused_count') or set(got['completed'])!=set(wanted) else 0
  need(result.returncode==expected_rc,'saved empty adapter exit differs from its actual readings')
 except (subprocess.TimeoutExpired,OSError,ValueError,TypeError,KeyError,IndexError) as error:
  did_not_run.append('asks_on_empty_game saved reader DID NOT RUN: '+type(error).__name__+': '+str(error));return
 for check,path in got['vacuous']:
  for bar,decider in refs[check]:row(bar,decider,'asks_on_empty_game','REFUSED','actual public saved reader returned PASS on an empty game at '+path,'no returned bar/family reads PASS without native observations','repair the actual reader; rerun '+' '.join(command))
 for check in wanted:
  if check not in got['completed']:did_not_run.append('asks_on_empty_game saved reader '+('ERROR after actual invocation' if check in got['attempted'] else 'DID NOT RUN')+' '+check+': '+str(got['errors'].get(check,'no completed absence observation')))
 if got.get('refused_count'):did_not_run.append('asks_on_empty_game sandbox refused %s act(s): %s'%(got['refused_count'],got.get('refused_acts')))
 return got
