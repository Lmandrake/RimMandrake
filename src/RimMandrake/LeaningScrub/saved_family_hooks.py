"""Bind original-scene fresh looks to actual Scene instance lifecycle."""
import contextlib,copy,functools,importlib,inspect,json,sys,math,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
for p in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck',HERE.parent/'rimflow'):
 if str(p) not in sys.path:sys.path.insert(0,str(p))
import saved_family_look as L
import scene_hands
class HookStop(L.LookFault):pass
class HookBlocked(L.LookFault):pass
NUMERIC_SOURCES={'native_production_timing','native_production_retention','native_progress_scope','native_dripping_startup','native_loaded_map_flights'}
FORBIDDEN_STAGE={'jawa/world_tile_map_generate','jawa/map_drop','jawa/spawn_batch','jawa/set_plants','jawa/make_empty_room'}
RESTORE={'jawa/comp_set','jawa/set_thing_props','jawa/set_terrain_batch','jawa/set_roof_batch','jawa/damage','jawa/pawn_force_incapacitate','jawa/pawn_health','jawa/pawn_mental','jawa/weather_set','jawa/map_fire','jawa/set_pawn_age','jawa/research_progress','jawa/thing_refuel','rimworld/reload_mod_settings','rimworld/open_mod_settings','rimworld/execute_gizmo','rimworld/load_game_ready'}
UI_READS={'rimworld/list_mod_settings_surfaces','rimworld/get_selection_semantics','rimworld/list_selected_gizmos','jawa/thing_graphic'}
DIRECT={'jawa/map_fire','jawa/damage','jawa/pawn_force_incapacitate','rimworld/execute_gizmo'}
FIELDS=('id','def','x','z','spawned','rot','stackCount','hitPoints','faction','stuff','quality')
# The companion's JSON omits a null field (a wall has no faction or quality, a pawn no stuff): these read None when absent.
NULLABLE=('faction','stuff','quality')

def stop_order():
 import control
 code,text=control.hook();return text or ('control hook exit '+str(code) if code else '')

def flight_preflight(session,*args,**kwargs):
 import loaded_map_flights
 class Port:
  def call(self,tool,**args):return session._look(tool,**args)
 return loaded_map_flights.require_clear(Port())

def leaf_paths(value,path=()):
 if isinstance(value,dict):
  for key,item in value.items():yield from leaf_paths(item,path+(key,))
 elif isinstance(value,list):
  for key,item in enumerate(value):yield from leaf_paths(item,path+(key,))
 elif isinstance(value,str):yield value,list(path)

def phase_contract(guard):
 stations=guard.binding['states'][guard.current]['stations']
 return dict(guard.binding['contract'],captures={n:guard.binding['stations'][n]['rect'] for n in stations},state_reads=['map']+stations,states={s:dict(captures=guard.binding['states'][s]['stations'],state_reads=['map']+guard.binding['states'][s]['stations']) for s in guard.live.states if s!=guard.current})

class ReusingLook(L.FamilyLook):
 def seal(self,**kwargs):
  self.epoch();L.need(self.current is not None and set(self.live.states)==set(self.binding['states']),'original temporal group incomplete');self.live.contract=phase_contract(self)
  prior=L.J.reusable_live_look(self.root,self.mod,self.commit,scene=self.scene,bridge=self.live,scene_contract=self.live.contract,current_build=self.identity[0],mod_list_hash=self.identity[1])
  if prior is not None:
   L.need(L.J.valid_seal(prior),'prior lookup returned no valid original seal');self.sealed=prior;self.before_handoff('identical native input reuse')
   return dict(observed=copy.deepcopy(prior),reused=True,bar_acceptance=False,verdict_path=str(Path(self.root)/'design/concepts'/self.mod/'version/judge_looks/verdicts.jsonl'),evidence_dir=str(self.folder))
  return dict(super().seal(**kwargs),reused=False)

class SavedFamilyHooks:
 def __init__(self,session,root,mod,commit,game,family,staged,folder,owned_maps,*,look_factory=ReusingLook,stop_check=stop_order,flight_check=flight_preflight):
  self.s=session;self.root=str(Path(root).resolve());self.mod=mod;self.game=game;self.family=family;self.staged=copy.deepcopy(staged);self.folder=Path(folder).absolute();self.folder.mkdir(parents=True,exist_ok=True)
  self.owned={m['mapId']:copy.deepcopy(m) for m in owned_maps};L.need(self.owned and len(self.owned)==len(owned_maps),'measured retained map registry missing/duplicated')
  self.factory=look_factory;self.stop_check=stop_check;self.flight_check=flight_check;self.depth=0;self.phase=None;self.index=0;self.records=[];self.blocked=None;self.stopping=False;self.original={};self.had={};self.packets={};self.entered=False;self.ui_mode=False;self.stop_notes=[]
  self.group_stack=[];self.group_runs=[];self.wrapped=[];self.expected_identity=None
  self.commit=L.J.published_commit(self.root,commit);document=L.J._commit_json(self.root,self.commit,'design/concepts/'+mod+'/version/judge_look_scenes.json')
  matches=[(name,e) for name,e in document.get('scenes',{}).items() if e.get('saved_family',{}).get('range_scene')==family]
  L.need(len(matches)<=1,'duplicate published dense family frames');self.scene,self.frame=matches[0] if matches else (None,None)
  self.policy=(self.frame or {}).get('saved_family_hook',{});self.phase_groups=copy.deepcopy((self.frame or {}).get('saved_family',{}).get('phase_groups') or {});self.enabled=self.frame is not None
 def current_group(self):
  return self.group_stack[-1] if self.group_stack else None
 @contextlib.contextmanager
 def group(self,key):
  if self.phase_groups:L.need(key in self.phase_groups,'undeclared phase group: '+str(key))
  self.phase_boundary('enter phase group '+str(key))
  spec=copy.deepcopy(self.phase_groups.get(key) or {})
  entry=dict(key=key,spec=spec,maps=[],completed=False,error=None)
  self.group_stack.append(entry)
  try:
   yield entry
   self.phase_boundary('exit phase group '+str(key))
   entry['completed']=True
  except BaseException as exc:
   entry['error']=str(exc)
   raise
  finally:
   if self.group_stack and self.group_stack[-1] is entry:self.group_stack.pop()
   self.group_runs.append(dict(key=entry['key'],maps=copy.deepcopy(entry['maps']),completed=entry['completed'],error=entry['error'],look=bool(spec.get('look',True)),support_only=bool(spec.get('support_only',False))))
 def _make_guard(self,normalized,folder,group_key):
  kwargs={}
  if group_key is not None:
   try:
    params=inspect.signature(self.factory).parameters
    if 'phase_group' in params or any(p.kind==inspect.Parameter.VAR_KEYWORD for p in params.values()):kwargs['phase_group']=group_key
   except (TypeError,ValueError):pass
  guard=self.factory(self.s,self.root,self.mod,self.commit,self.game,self.scene,normalized,folder,**kwargs)
  if self.expected_identity is None and isinstance(getattr(guard,'identity',None),(tuple,list)) and len(guard.identity)==2:
   self.expected_identity=tuple(guard.identity)
  return guard
 def _install_wrappers(self):
  by_target={}
  for key,spec in self.phase_groups.items():
   if spec.get('explicit'):continue
   by_target.setdefault((spec['module'],spec['target']),[]).append(spec)
  for (mod_name,target),candidates in by_target.items():
   container=importlib.import_module(mod_name)
   parts=target.split('.')
   for part in parts[:-1]:container=getattr(container,part)
   attr=parts[-1];orig=getattr(container,attr);sig=inspect.signature(orig)
   def _build(orig_fn,orig_sig,group_rows):
    @functools.wraps(orig_fn)
    def wrapped(*args,**kwargs):
     matched=None
     try:
      bound=orig_sig.bind(*args,**kwargs);bound.apply_defaults()
      for row in group_rows:
       if all(bound.arguments.get(k)==v for k,v in (row.get('select') or {}).items()):
        path=row.get('session') or ['session']
        if path[0] in bound.arguments:
         obj=bound.arguments[path[0]]
         for step in path[1:]:obj=getattr(obj,step,None)
         if getattr(obj,'_saved_family_hook_owner',None) is self:matched=row['id'];break
     except TypeError:matched=None
     if matched is None:return orig_fn(*args,**kwargs)
     with self.group(matched):return orig_fn(*args,**kwargs)
    return wrapped
   setattr(container,attr,_build(orig,sig,candidates))
   self.wrapped.append((container,attr,orig))
 def _restore_wrappers(self):
  for container,attr,orig in reversed(self.wrapped):setattr(container,attr,orig)
  self.wrapped.clear()
 @contextlib.contextmanager
 def suspended(self):
  self.depth+=1
  try:yield
  finally:self.depth-=1
 def call(self,tool,**args):
  reply=self.original['_look'](tool,**args);L.need(isinstance(reply,dict) and reply.get('success') is not False,'native phase read failed: '+tool);return reply
 def order(self):
  text=self.stop_check()
  if text:self.stopping=True;return text
  return ''
 def snapshot(self):
  info=self.call('jawa/map_info');mid=info.get('mapId');L.need(mid in self.owned,'reader left measured retained maps');m=self.owned[mid]
  L.need((info.get('tile'),[info.get('sizeX'),info.get('sizeZ')],info.get('mapBiome'))==(m['tile'],m['size'],m['biome']),'retained native map identity changed')
  reply=self.call('jawa/list_things',includePawns=True,limit=L.J.EVERY_THING);rows=reply.get('things');L.need(reply.get('isCompleteList') is True and isinstance(rows,list),'native original census incomplete')
  L.need(all(all(k in row for k in FIELDS if k not in NULLABLE) for row in rows),'native original pose fields incomplete');ids=[r['id'] for r in rows];L.need(len(ids)==len(set(ids)),'duplicate native original IDs')
  tick=self.call('rimworld/get_game_info').get('ticksGame');L.need(type(tick) is int,'native game clock unread')
  return dict(map=mid,tick=tick,identity=m,things=sorted(({k:r.get(k) for k in FIELDS} for r in rows),key=lambda r:r['id']))
 def rect(self,native):
  m=native['identity'];r=self.staged.get('rect')
  if native['map']==self.primary and isinstance(r,list) and len(r)==4:
   boxes=[r]+self.staged.get('aux_rects',[]);x=min(b[0] for b in boxes);z=min(b[1] for b in boxes);right=max(b[0]+b[2] for b in boxes);top=max(b[1]+b[3] for b in boxes);r=[x,z,right-x,top-z];ids={i for i,p in leaf_paths(self.staged)}
   if all(r[0]<=row['x']<r[0]+r[2] and r[1]<=row['z']<r[1]+r[3] for row in native['things'] if row['id'] in ids):return r
  return [0,0,*m['size']]
 def begin(self):
  if self.phase is not None:return
  native=self.snapshot();self.index+=1;ids={r['id'] for r in native['things']};sources={}
  for identity,path in leaf_paths(self.staged):
   if identity in ids:sources.setdefault(identity,[]).append(path)
  rectangle=self.rect(native);x,z,w,h=rectangle;originals=[r for r in native['things'] if x<=r['x']<x+w and z<=r['z']<z+h]
  actor_ids=self.staged.get('bay_pawns',[]);anchors=[i for i in actor_ids if i in {r['id'] for r in originals}]+[r['id'] for r in originals];normalized=copy.deepcopy(self.staged);guard=None
  active=self.current_group();group_key=active['key'] if active is not None else None
  if active is not None and native['identity'] not in active['maps']:active['maps'].append(copy.deepcopy(native['identity']))
  wants_look=self.enabled and bool(anchors) and not self.policy.get('numerical_only') and (active is None or bool(active['spec'].get('look',True)))
  if wants_look:
   normalized['look']=dict(map=native['identity'],rect=rectangle,anchor=anchors[0])
   with self.suspended():
    guard=self._make_guard(normalized,self.folder/('phase_'+str(self.index)),group_key);self.camera_capture(guard,anchors[0],native);guard.capture('before',{'native':native})
  self.phase=dict(before=native,originals=originals,sources=sources,guard=guard,runs=[],packets=[],dirty=False,physical=False,hand=self.s.hand,folder=str(self.folder/('phase_'+str(self.index))),group=group_key,original_map=copy.deepcopy(native['identity']))
 def camera_capture(self,guard,anchor,native):
  import play_zoom
  camera=self.call('rimworld/get_camera_state');root=camera.get('rootSize');L.need(type(root) in (float,int) and root>0,'actual native camera rootSize absent');row=next(r for r in native['things'] if r['id']==anchor)
  cal=play_zoom.Calibration();ppc=None
  if not self.ui_mode:
   probe=self.call('rimworld/screenshot_cell_rect',x=row['x'],z=row['z'],width=1,height=1,paddingCells=0,rootSize=root,fileName='ls_family_scale_'+str(self.index),suppressMessage=True)
   ppc=play_zoom.measured_ppc(probe);L.need(ppc is not None and ppc>0,'native camera density unread');L.need(cal.learn(probe),'native camera calibration absent')
  def take(name):
   with guard.live.station(name):
    filename='ls_family_'+str(self.index)+'_'+name+'_'+str(len(guard.live.commands))
    if self.ui_mode:
     reply=guard.live.call('rimworld/take_screenshot',fileName=filename,suppressMessage=True);L.need(reply.get('success') and reply.get('path'),'original UI screenshot absent');made=reply['path']
    else:
     L.need(ppc is not None,'world capture needs its original native calibration')
     x,z,w,h=guard.live.contract['captures'][name];r=cal.k/ppc
     max_h=max(1,math.floor(cal.tall*r)-2*play_zoom.MARGIN_CELLS) if cal.tall else h
     max_w=max(1,math.floor(cal.wide*r)-2*play_zoom.MARGIN_CELLS) if cal.wide else w
     # the player's screenshot mode hides the panels for the shot and closes no window of the original state; the
     # panels were stamped into every tile and covered the subject (LeaningScrub walk judge, 2026-12-15)
     was=bool((guard.live.call('jawa/screenshot_mode') or {}).get('activeAfter'))   # live reply: activeBefore, activeAfter (Steve3, 2026-12-15)
     guard.live.call('jawa/screenshot_mode',enabled=True)
     try:grid=[[play_zoom._one(guard.live,cal,(bx,bz,bw,bh),ppc,filename+'_b'+str(i)+'c'+str(j),L.LookFault)['path'] for j,(bx,bw) in enumerate(play_zoom.bands(x,w,max_w))] for i,(bz,bh) in enumerate(play_zoom.bands(z,h,max_h))]
     finally:guard.live.call('jawa/screenshot_mode',enabled=was)
     made=grid[0][0] if len(grid)==1 and len(grid[0])==1 else play_zoom.stitch(list(reversed(grid)),str(Path(guard.live.folder)/(filename+'_stitched.png')))
    target=Path(guard.live.folder)/(name+'_'+str(len(guard.live.commands))+'.png');shutil.copyfile(L.J.game_path_here(str(made)),target);return dict(path=str(target))
  guard.live.take_capture=take;guard.live.binding['contract']['native_camera']=dict(rootSize=root,measured_ppc=ppc,camera=camera,mode='original_ui_full_screen' if self.ui_mode else 'world_rect_measured_scale',clear_ui=False,screenshot_mode=not self.ui_mode)
 def checkpoint(self,why):
  try:current=self.snapshot() if self.original else None
  except BaseException as failure:current=dict(unread=str(failure))
  value=dict(current=current,family=self.family,session=self.s.id,game=self.game,commit=self.commit,fixture=copy.deepcopy(getattr(self.s,'fixture',None)),why=why,stopping=self.stopping,phase=None if self.phase is None else {k:v for k,v in self.phase.items() if k not in ('guard','hand')},records=self.records)
  (self.folder/'hook_state.json').write_text(json.dumps(value,sort_keys=True,allow_nan=False)+'\n');return value
 def run(self,*args,**kwargs):
  if self.depth:return self.original['run'](*args,**kwargs)
  if self.order():raise HookStop('STOP ORDER before another native run')
  self.begin()
  with self.suspended():self.flight_check(self.s,*args,**kwargs)
  hand=self.s.hand;phase=self.phase;phase['dirty']=True
  try:
   result=self.original['run'](*args,**kwargs)
   L.need(self.s.hand is hand and getattr(self.s,'_insession',False) is True,'Scene.run unexpectedly changed its hand')
   trace=Path(result.trace);L.need(trace.is_file(),'actual Scene trace absent');rows=[json.loads(line) for line in trace.read_text().splitlines() if line.strip()];why=scene_hands.trace_fault(rows);L.need(why is None,'actual Scene trace incomplete: '+str(why))
   L.need(type(result.tick_from) is int and type(result.tick) is int and result.tick>=result.tick_from,'actual phase clock unread');end=next(r for r in rows if r['rec']=='end');L.need(end.get('tick')==result.tick,'native trace/result clock differs')
   after=self.snapshot();L.need(after['tick']==result.tick,'clock moved after Scene.run');phase['runs'].append(dict(tick_from=result.tick_from,tick=result.tick,trace=str(trace.absolute()),sha256=L.J.sha256_file(str(trace))))
   phase['physical']|=phase['before']['things']!=after['things'];return result
  except (KeyboardInterrupt,SystemExit):raise
  except BaseException as error:
   self.blocked=error
   try:self.checkpoint('native run evidence incomplete: '+str(error))
   except BaseException as failure:error.add_note('hook checkpoint failed: '+str(failure))
   raise
 def native_packet(self,tool,args,reply):
  if tool!='jawa/static_call':return
  value=reply.get('result')
  if isinstance(value,str):
   try:value=json.loads(value)
   except ValueError:return
  if not isinstance(value,dict) or not isinstance(value.get('source'),str):return
  source=value['source']
  if not(source.startswith('native_') or source in ('production','property_spine')):return
  try:L.raw_only(value)
  except L.LookFault:return
  self.packets[(args.get('type'),args.get('method'),args.get('args',''))]=copy.deepcopy(value)
  changed_property=source=='property_spine' and value.get('before')!=value.get('after')
  if changed_property and self.phase is None:self.begin()
  if self.phase is not None:
   self.phase['packets'].append(copy.deepcopy(value))
   self.phase['dirty']|=changed_property
 def boundary_tool(self,tool,args):
  if tool in ('rimworld/close_window','rimworld/update_mod_settings','rimworld/set_camera_zoom'):return True
  if tool=='jawa/mod_settings_field':return args.get('action') in ('set','reset')
  if tool=='jawa/calm_profile':return args.get('action') in ('leave','restore')
  if tool=='jawa/session':return args.get('action') in ('close','abort')
  if tool=='jawa/set_current_map':return self.phase is not None and args.get('mapId')!=self.phase['before']['map']
  return tool in RESTORE
 def look(self,tool,**args):
  if self.depth:return self.original['_look'](tool,**args)
  L.need(tool not in FORBIDDEN_STAGE,'read attempted to stage/generate/drop originals: '+tool)
  if self.boundary_tool(tool,args):self.phase_boundary(tool)
  taking=tool=='jawa/static_call' and args.get('type')=='RimMandrake.Property.RM_PropertyEvidenceObservation' and args.get('method')=='Take'
  if taking:self.phase_boundary('native property Take input')
  if tool=='rimworld/open_mod_settings' or tool=='rimworld/list_mod_settings_surfaces':self.ui_mode=True
  if tool in DIRECT or tool in UI_READS or taking or tool=='rimworld/open_mod_settings':self.begin()
  reply=self.original['_look'](tool,**args)
  if isinstance(reply,dict) and reply.get('success') is not False:
   self.native_packet(tool,args,reply)
   if tool in UI_READS:
    try:L.raw_only(reply)
    except L.LookFault:pass
    else:self.phase['packets'].append(dict(source='native_ui_read',tool=tool,native={k:v for k,v in reply.items() if k!='operation'}));self.phase['dirty']=True
   if tool=='jawa/pawn_get' and args.get('pawn') and self.phase is not None:
    # a named pawn's health read joins the open phase's packet, so a judge reads a hediff no map frame can show
    # (weather_plain's RM_GaleDeafened, 2026-12-15); it opens no phase and dirties none (scene_hands polls pawn_get)
    try:L.raw_only(reply)
    except L.LookFault:pass
    else:self.phase['packets'].append(dict(source='native_health_read',tool=tool,native={k:v for k,v in reply.items() if k!='operation'}))
   if tool=='rimworld/close_window':self.ui_mode=False
   if tool in DIRECT:
    now=self.snapshot();self.phase['physical']|=self.phase['before']['things']!=now['things'];self.phase['dirty']|=self.phase['physical']
  return reply
 def phase_boundary(self,reason):
  if self.depth or self.phase is None:return None
  if not self.phase['dirty']:self.phase=None;return None
  if self.stopping or self.order():
   self.records.append(dict(kind='stopped_original',reason=reason,group=self.phase.get('group'),original_map=copy.deepcopy(self.phase.get('original_map') or self.phase['before']['identity']),phase={k:v for k,v in self.phase.items() if k not in ('guard','hand')},visual_acceptance=False,bar_acceptance=False))
   try:self.checkpoint('STOP before handoff')
   except BaseException as failure:self.stop_notes.append(str(failure))
   self.phase=None;return None
  if self.blocked is not None:raise HookBlocked('unsealed original remains blocked: '+str(self.blocked)) from self.blocked
  phase=self.phase
  try:
   after=self.snapshot();sources={p.get('source') for p in phase['packets']};meaningful=phase['physical'] or bool(sources-NUMERIC_SOURCES)
   if not meaningful or phase['guard'] is None:
    record=dict(reason=reason,kind='numerical_or_unjudged',group=phase.get('group'),original_map=copy.deepcopy(phase.get('original_map') or phase['before']['identity']),visual_acceptance=False,bar_acceptance=False,before=phase['before'],after=after,runs=phase['runs'],sources=sorted(s for s in sources if s))
   else:
    guard=phase['guard'];directory=Path(phase['folder']);directory.mkdir(parents=True,exist_ok=True);semantic=[]
    for run in phase['runs']:
     L.need(L.J.sha256_file(run['trace'])==run['sha256'],'original native trace changed before look')
     for line in Path(run['trace']).read_text().splitlines():
      row=json.loads(line)
      if row.get('rec')=='track':semantic.append({k:row[k] for k in ('rec','tick','name','st','v','detail','phase') if k in row})
    trace=directory/'native_values.jsonl';trace.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in semantic))
    originals=[dict(id=r['id'],source_paths=phase['sources'].get(r['id'],[]),before=r,after=next((a for a in after['things'] if a['id']==r['id']),None)) for r in phase['originals']]
    raw=dict(native=dict(after,originals=originals),events=phase['packets'])
    with self.suspended():guard.capture('after',raw,files=[trace]);receipt=guard.seal();guard.before_handoff(reason)
    record=dict(reason=reason,kind='sealed_original',group=phase.get('group'),original_map=copy.deepcopy(phase.get('original_map') or phase['before']['identity']),visual_acceptance=False,bar_acceptance=False,receipt=receipt,runs=phase['runs'])
   self.records.append(record);self.phase=None;self.checkpoint('phase complete: '+reason);return record
  except BaseException as error:
   self.blocked=error
   try:self.checkpoint('blocked original: '+str(error))
   except BaseException as failure:error.add_note('hook checkpoint failed: '+str(failure))
   raise
 def end_hand(self,*args,**kwargs):
  self.phase_boundary('Scene._end_hand before close/restart');return self.original['_end_hand'](*args,**kwargs)
 def load(self,*args,**kwargs):
  self.phase_boundary('Scene._load before replacement');return self.original['_load'](*args,**kwargs)
 def arm(self,*args,**kwargs):
  L.need(self.phase is None or not self.phase['dirty'],'rearm before original seal');answer=self.original['_arm'](*args,**kwargs);self.phase=None;self.packets.clear();return answer
 def __enter__(self):
  L.need(not getattr(self.s,'_saved_family_hook_owner',None),'hook already owns this Scene')
  for name in ('run','_look','_end_hand','_load','_arm'):
   L.need(callable(getattr(self.s,name,None)),'actual Scene lifecycle unavailable: '+name);self.original[name]=getattr(self.s,name);self.had[name]=name in vars(self.s)
  self.primary=self.call('jawa/map_info').get('mapId');L.need(self.primary in self.owned,'initial family map is not retained')
  allowed={self.primary}
  def retained(value):
   if isinstance(value,dict):
    for key,item in value.items():
     if key=='range_maps' and isinstance(item,list):allowed.update(r['mapId'] for r in item if isinstance(r,dict) and type(r.get('mapId')) is int)
     retained(item)
   elif isinstance(value,list):
    for item in value:retained(item)
  retained(self.staged);L.need(allowed<=set(self.owned),'family auxiliary map absent from measured registry');self.owned={m:self.owned[m] for m in allowed}
  self.s._saved_family_hook_owner=self
  for name,method in [('run',self.run),('_look',self.look),('_end_hand',self.end_hand),('_load',self.load),('_arm',self.arm)]:setattr(self.s,name,method)
  self._install_wrappers()
  self.entered=True;return self
 def restore(self):
  self._restore_wrappers()
  for name,method in self.original.items():
   if self.had[name]:setattr(self.s,name,method)
   else:delattr(self.s,name)
  if getattr(self.s,'_saved_family_hook_owner',None) is self:delattr(self.s,'_saved_family_hook_owner')
  self.entered=False
 def __exit__(self,typ,error,tb):
  if isinstance(error,(KeyboardInterrupt,SystemExit,HookStop)) or self.order():
   self.stopping=True
   try:self.checkpoint('cancel/STOP cleanup; no new judge')
   except BaseException as failure:
    if error is not None:error.add_note('hook checkpoint failed: '+str(failure))
    else:raise
   finally:self.restore()
   return False
  try:self.phase_boundary('saved_range.read completed')
  except BaseException as failure:
   if error is not None:error.add_note('fresh original boundary: '+str(failure))
   else:raise
  finally:
   if self.blocked is None:self.restore()
  return False
