"""Compile retained-family selector frames; no game or legacy callback runs."""
import argparse,json,re,shlex,hashlib
from pathlib import Path

def need(ok,why):
 if not ok:raise ValueError(why)

def generate(table,settings_types,scope=None,numerical_checks=(),exclude_checks=(),exclude_bars=(),phase_groups=None):
 mod=table.get('mod');need(isinstance(mod,str) and mod,'actual table mod absent')
 need(settings_types and all(isinstance(t,str) and t for t in settings_types) and len(set(settings_types))==len(settings_types),'declare actual settings classes')
 tests=table.get('tests',{});tests={r['id']:r for r in tests} if isinstance(tests,list) else tests
 bars=table.get('bars',[]);bars=[dict(r,id=k) for k,r in bars.items()] if isinstance(bars,dict) else bars
 allowed=set(scope) if scope is not None else {b['id'] for b in bars if b.get('scope') not in ('out','later')}
 numeric=set(numerical_checks);need(numeric<=set(tests),'numerical-only IDs absent')
 excluded_checks=set(exclude_checks);excluded_bars=set(exclude_bars);need(excluded_checks<=set(tests) and excluded_bars<={b['id'] for b in bars},'excluded owner IDs absent');allowed-=excluded_bars
 groups={};excluded={}
 for check,row in tests.items():
  if str(row.get('stage')) not in ('6','in_game'):continue
  if check in excluded_checks:excluded[check]='owner-only observation; builder never starts flight';continue
  family=row.get('range_scene');selected=[b['id'] for b in bars if b['id'] in allowed and b.get('scope')!='later' and check in b.get('decides',[])]
  if not selected:excluded[check]='deferred/out of current scope';continue
  if not family or row.get('file')!='src/RimMandrake/'+mod+'/saved_range.py' or row.get('entry')!='read':excluded[check]='owner collector or legacy/non-retained entry; not invoked';continue
  words=shlex.split(row.get('command',''));options={words[i]:words[i+1] for i in range(4,len(words)-1,2)}
  need(words[:4]==['python3','src/RimMandrake/Utils/range_live.py','visit',mod] and options.get('--scene')==family and options.get('--game'),'retained visit command malformed: '+check)
  need(re.fullmatch(r'[A-Za-z0-9_-]+',family),'bad family name');group=groups.setdefault(family,dict(checks=[],bars=set()));group['checks'].append(check);group['bars'].update(selected)
 scenes={}
 for family,group in sorted(groups.items()):
  checks=sorted(group['checks'])
  scenes['saved_family_'+family]=dict(bars=sorted(group['bars']),capture_with='screen',saved_family=dict(schema=1,checks=checks,range_scene=family,settings_types=list(settings_types),stations={'original_scene':dict(map_path=['look','map'],rect_path=['look','rect'],subjects={'anchor':['look','anchor']})},states=dict(before=dict(stations=['original_scene'],allow_absent=[]),after=dict(stations=['original_scene'],allow_absent=['original_scene:anchor']))),saved_family_hook=dict(schema=1,numerical_checks=sorted(numeric&set(checks)),numerical_only=set(checks)<=numeric,capture_scale='native_current',originals='native census plus retained manifest paths'))
 if phase_groups is not None:
  for entry in scenes.values():
   family=entry['saved_family']['range_scene'];entry['saved_family']['phase_groups']={key:value for key,value in phase_groups.items() if value['family']==family}
 return dict(schema=1,mod=mod,scenes=scenes,excluded=excluded,generation_inputs=dict(settings_types=list(settings_types),scope=sorted(scope) if scope is not None else None,numerical_checks=sorted(numeric),exclude_checks=sorted(excluded_checks),exclude_bars=sorted(excluded_bars)))

def merge_document(document,generated):
 need(document.get('mod')==generated['mod'] and isinstance(document.get('scenes'),dict),'existing selector document mod/scenes differ')
 out=dict(document);out['scenes']={name:row for name,row in document['scenes'].items() if not name.startswith('saved_family_')};out['scenes'].update(generated['scenes'])
 out['saved_family_generation']=dict(schema=1,made_by='src/RimMandrake/LeaningScrub/saved_family_frames.py',excluded=generated['excluded'],inputs=generated['generation_inputs'])
 out['why']='Saved-family frames bind actual retained map identities, declared bay/auxiliary geometry, original native subject IDs and temporal states through saved_range/read. Native camera scale is measured and UI windows retain their original native screen. Owner flight checks remain outside this builder scope. Legacy named entries remain provenance/owner contracts; the saved reader never invokes their staging callbacks.'
 return out


def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--table',required=True);p.add_argument('--settings-type',action='append',required=True);p.add_argument('--scope-file');p.add_argument('--numerical-check',action='append',default=[]);p.add_argument('--exclude-check',action='append',default=[]);p.add_argument('--exclude-bar',action='append',default=[]);p.add_argument('--output',required=True);p.add_argument('--merge-existing',action='store_true');p.add_argument('--phase-matrix',action='store_true')
 a=p.parse_args(argv);scope=json.loads(Path(a.scope_file).read_text()) if a.scope_file else None
 if isinstance(scope,dict):scope=scope.get('in',scope.get('ids'))
 table=json.loads(Path(a.table).read_text());phase_groups=None
 if a.phase_matrix:
  import saved_phase_matrix as M
  import sys
  root=Path(__file__).resolve().parents[3];sys.path.insert(0,str(root/'src/RimMandrake/rimflow'));import judge_beside as J
  import subprocess
  commit=J.published_commit(str(root),subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip())
  words=J._bar_words(str(root),table['mod'],commit,table,[b['id'] for b in table['bars']]);phase_groups=M.make(table,words,root)
 value=generate(table,a.settings_type,scope,a.numerical_check,a.exclude_check,a.exclude_bar,phase_groups);count=len(value['scenes']);excluded=len(value['excluded'])
 if a.merge_existing:
  value=merge_document(json.loads(Path(a.output).read_text()),value);value['saved_family_generation'].update(table=a.table,table_sha256=hashlib.sha256(Path(a.table).read_bytes()).hexdigest())
 Path(a.output).write_text(json.dumps(value,indent=2,sort_keys=True)+'\n');print('selector families=%d excluded=%d; no game/model'%(count,excluded));return 0
if __name__=='__main__':raise SystemExit(main())
