"""Actual Scene.run over explicit native transport fixtures; no game/model."""
import contextlib,copy,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import saved_family_hooks as H
import saved_family_frames as G
import scene
REAL_CAMERA=H.SavedFamilyHooks.camera_capture

MOD='HookFixture';SHA='a'*40
OWNED=[dict(mapId=1,tile=11,size=[250,250],biome='FixtureBiome'),dict(mapId=2,tile=22,size=[100,100],biome='FixtureBiome')]
TABLE=dict(mod=MOD,tests={'actual_check':dict(id='actual_check',stage='6',range_scene='family',file='src/RimMandrake/'+MOD+'/saved_range.py',entry='read',command='python3 src/RimMandrake/Utils/range_live.py visit '+MOD+' --game <free-game> --scene family')},bars=[dict(id='actual_bar',scope=None,decides=['actual_check'])])
STAGED=dict(scene='family',rect=[10,10,24,24],ids=dict(actor='Actor1'),bay_pawns=['Actor1'],range_maps=[OWNED[1]])

class NativeSession:
 # Use the real shipped Python lifecycle. Only native _play/transport edges
 # are scripted; this does not simulate or accept any mod behavior.
 run=scene.Session.run
 def __init__(self,folder):
  self.id='fixture_hand';self.hand=object();self._insession=True;self.closed=False;self.contract=None;self._aliases={};self.folder=folder;self.tick=10;self.current=1;self.setting=True;self.move=True;self.calls=[];self.events=[];self.fixture={'name':'actual_original_fixture','sha256':'fixture_bytes'};self.counter=0;self.cut=False
  self.rows={1:[dict(id='Actor1',**{'def':'FixtureActor'},x=12,z=12,spawned=True,rot=0,stackCount=1,hitPoints=100,faction=None,stuff=None,quality=None)],2:[dict(id='AuxActor2',**{'def':'FixtureActor'},x=20,z=20,spawned=True,rot=0,stackCount=1,hitPoints=100,faction=None,stuff=None,quality=None)]}
 def _require_own_driver(self,*a):pass
 def _require_game_health(self):return []
 _begun=None   # scene.Session.run reads the status that _begin read (d78fb555d3); the fixture reads none
 def _begin(self,*a):return SimpleNamespace(could_not_look=[])
 def _play(self,rec,tree,ticks,tracks,limit,speed,rand,st=None):
  start=self.tick;self.tick+=ticks
  if self.move:self.rows[self.current][0]['x']+=1
  self.counter+=1;p=self.folder/('native_'+str(self.counter)+'.jsonl')
  rows=[dict(rec='open',n=1,tick=start),dict(rec='track',n=2,tick=self.tick,name='thing:'+self.rows[self.current][0]['id']+'.Position.x',st='ok',v=self.rows[self.current][0]['x'],phase='last'),dict(rec='end',n=3,tick=self.tick),dict(rec='close',n=4,drained=True,dropped=1 if self.cut else 0,rows=3)]
  p.write_text(''.join(json.dumps(r)+'\n' for r in rows));return SimpleNamespace(tick_from=start,tick=self.tick,trace=str(p),why='hit')
 def _look(self,tool,**args):
  self.calls.append((tool,copy.deepcopy(args)));self.events.append(('native',tool,args))
  if tool=='jawa/map_info':
   m=OWNED[self.current-1] if self.current in (1,2) else dict(mapId=9,tile=99,size=[100,100],biome='FixtureBiome');return dict(success=True,mapId=m['mapId'],tile=m['tile'],sizeX=m['size'][0],sizeZ=m['size'][1],mapBiome=m['biome'])
  if tool=='jawa/list_things':return dict(success=True,isCompleteList=True,things=copy.deepcopy(self.rows[self.current]))
  if tool=='rimworld/get_game_info':return dict(success=True,ticksGame=self.tick)
  if tool=='jawa/set_current_map':self.current=args['mapId'];return dict(success=True)
  if tool=='jawa/mod_settings_field':
   if args['action']=='set':self.setting=args['value'];self.events.append(('restored',self.setting))
   return dict(success=True,value=self.setting)
  if tool=='jawa/static_call':
   if args.get('type')=='RimMandrake.LeaningScrub.RM_LoadedMapFlights':return dict(success=True,result=json.dumps(dict(schema=1,source='native_loaded_map_flights',complete=True,current_map=self.current,tick=self.tick,maps=[dict(mapId=m['mapId'],tile=m['tile'],size=m['size'],pawns=[dict(id=r['id'],flying=False,flight_capable=False) for r in self.rows[m['mapId']]]) for m in OWNED])))
   if args.get('method')=='Take':return dict(success=True,result=json.dumps(dict(schema=1,source='property_spine',map=self.current,tick=self.tick,before={'holder':'OriginalOwner'},after={'holder':'Actor1'})))
   return dict(success=True,result=json.dumps(dict(schema=1,source='native_fixture_event',map=self.current,tick=self.tick,objects=[])))
  if tool in ('rimworld/open_mod_settings','rimworld/close_window'):return dict(success=True)
  if tool=='rimworld/list_mod_settings_surfaces':return dict(success=True,surfaces=[dict(label='FixtureSettings',type='Fixture.Settings')])
  if tool in ('jawa/pen_pin','jawa/ordered_job','jawa/calm_profile'):return dict(success=True,accepted=True)
  if tool=='jawa/pawn_get':return dict(success=True,count=1,pawns=[dict(id=args.get('pawn'),hediffs=[dict(defName='RM_GaleDeafened',severity=1.0)])])
  raise AssertionError('unrequested native fixture call: '+tool)
 def _end_hand(self,*args,**kw):self.events.append(('ended',));self._insession=False
 def _load(self,*args,**kw):self.events.append(('loaded',))
 def _arm(self,*args,**kw):self.hand=object();self._insession=True;self.events.append(('armed',))

LOOKS=[]
class FixtureLook:
 def __init__(self,s,root,mod,sha,game,scene,normalized,folder):LOOKS.append(self);self.s=s;self.normalized=normalized;self.folder=Path(folder);self.folder.mkdir();self.captures=[];self.fail=False
 def capture(self,state,raw,files=()):self.captures.append((state,copy.deepcopy(raw)));self.s.events.append(('capture',state,self.s.setting));return {}
 def seal(self):
  self.s.events.append(('judge',self.s.setting))
  if getattr(self.s,'judge_fails',False):raise ValueError('fixture judge unavailable')
  return dict(observed=dict(verdict='REFUSE',source='OFFLINE_PROTOCOL_FIXTURE'),bar_acceptance=False)
 def before_handoff(self,reason):self.s.events.append(('sealed_boundary',reason))

@contextlib.contextmanager
def fixture(*,numeric=False,frame=True):
 with tempfile.TemporaryDirectory(prefix='family-hooks-offline-') as tmp:
  root=Path(tmp);s=NativeSession(root);doc=G.generate(TABLE,['Fixture.Settings'],numerical_checks=['actual_check'] if numeric else []) if frame else dict(scenes={})
  with patch.object(H.L.J,'published_commit',return_value=SHA),patch.object(H.L.J,'_commit_json',return_value=doc),patch.object(H.SavedFamilyHooks,'camera_capture',lambda *a:None):
   f=H.SavedFamilyHooks(s,root,MOD,SHA,'FixtureGame','family',STAGED,root/'looks',OWNED,look_factory=FixtureLook,stop_check=lambda:'',flight_check=lambda session,*a,**kw:session.events.append(('flight_checked',)))
   yield s,f

class Hooks(unittest.TestCase):
 def test_actual_scene_run_keeps_hand_polls_then_seals_once_before_restore(self):
  with fixture() as (s,h):
   original=s.hand
   with h:
    for i in range(3):s.run(until=5,limit=5)
    self.assertIs(s.hand,original);self.assertFalse(any(e[0]=='judge' for e in s.events))
    s._look('jawa/mod_settings_field',typeName='Fixture.Settings',field='enabled',action='set',value=False)
    s._look('jawa/mod_settings_field',typeName='Fixture.Settings',field='other',action='set',value=False)
   judges=[i for i,e in enumerate(s.events) if e[0]=='judge'];restores=[i for i,e in enumerate(s.events) if e[0]=='restored']
   self.assertEqual(len(judges),1);self.assertLess(judges[0],restores[0]);self.assertTrue(s.events[judges[0]][1]);self.assertNotIn('run',vars(s));self.assertEqual(len(h.records),1)
 def test_internal_reload_and_vine_restart_close_are_actual_intercepts(self):
  with fixture() as (s,h):
   with h:
    s.run(until=5,limit=5);s._end_hand('close',s.id);s.events.append(('process_stop',));s._load({},'original',None);s._arm({},None,None)
    self.assertTrue(s._insession)
   names=[e[0] for e in s.events];self.assertLess(names.index('judge'),names.index('ended'));self.assertLess(names.index('judge'),names.index('process_stop'));self.assertEqual(names.count('judge'),1)
 def test_numeric_only_and_untouched_setup_do_not_gain_visual_pass(self):
  for numeric in (False,True):
   with fixture(numeric=numeric) as (s,h):
    s.move=False
    with h:
     s._look('jawa/pen_pin',pawns='Actor1');s.run(until=5,limit=5);s._look('jawa/mod_settings_field',action='set',value=False)
    self.assertFalse(any(e[0]=='judge' for e in s.events));self.assertFalse(any(r['visual_acceptance'] for r in h.records))
 def test_a_named_pawn_health_read_joins_the_open_phase_packet(self):
  # weather_plain's bar is a hediff (RM_GaleDeafened) that no map frame shows: the health read goes to the judge
  # with the phase (2026-12-15). A pawn_get poll with no named pawn, or one outside a phase, opens and dirties nothing.
  with fixture() as (s,h):
   with h:
    s._look('jawa/pawn_get',pawn='Actor1');self.assertIsNone(h.phase)
    s.run(until=5,limit=5);s._look('jawa/pawn_get',limit=200);s._look('jawa/pawn_get',pawn='Actor1')
    s._look('jawa/mod_settings_field',typeName='Fixture.Settings',field='enabled',action='set',value=False)
   self.assertEqual(sum(e[0]=='judge' for e in s.events),1)
   health=[p for st,raw in LOOKS[-1].captures if st=='after' for p in raw.get('events',[]) if p.get('source')=='native_health_read']
   self.assertEqual(len(health),1);self.assertEqual(health[0]['native']['pawns'][0]['hediffs'][0]['defName'],'RM_GaleDeafened')
 def test_reads_and_recorder_polls_do_not_judge(self):
  with fixture() as (s,h):
   with h:
    s.run(until=5,limit=5)
    for i in range(10):s._look('jawa/static_call',type='FixtureObservation',method='Read',args='')
    self.assertFalse(any(e[0]=='judge' for e in s.events))
   self.assertEqual(sum(e[0]=='judge' for e in s.events),1)
 def test_real_stop_and_cancel_preserve_state_and_allow_outer_cleanup(self):
  with fixture() as (s,h):
   with h:
    s.run(until=5,limit=5);h.stop_check=lambda:'STOP ORDER fixture';s._end_hand('close',s.id)
   self.assertFalse(any(e[0]=='judge' for e in s.events));self.assertFalse(s._insession);self.assertTrue((h.folder/'hook_state.json').is_file());self.assertNotIn('run',vars(s))
  with fixture() as (s,h):
   with self.assertRaises(KeyboardInterrupt):
    with h:s.run(until=5,limit=5);raise KeyboardInterrupt('cancel fixture')
   self.assertNotIn('run',vars(s));s._end_hand('close',s.id);self.assertFalse(any(e[0]=='judge' for e in s.events))
 def test_judge_failure_latches_without_running_restore_or_paid_retry_loop(self):
  with fixture() as (s,h):
   s.judge_fails=True
   with self.assertRaises(ValueError):
    with h:s.run(until=5,limit=5);s._look('jawa/mod_settings_field',action='set',value=False)
   self.assertTrue(s.setting);self.assertTrue(h.entered)
   with self.assertRaises(H.HookBlocked):s._look('jawa/mod_settings_field',action='set',value=False)
   self.assertEqual(sum(e[0]=='judge' for e in s.events),1)
   h.stop_check=lambda:'STOP ORDER explicit cleanup';s._end_hand('close',s.id);h.restore()
 def test_forbidden_read_restage_and_foreign_map_never_run(self):
  with fixture() as (s,h):
   with h:
    with self.assertRaises(H.L.LookFault):s._look('jawa/spawn_batch',ops='FAKE')
    s.current=9
    with self.assertRaises(H.L.LookFault):s.run(until=5,limit=5)
   self.assertFalse(any(t=='jawa/spawn_batch' for t,a in s.calls))
 def test_incomplete_native_trace_latches_before_original_can_be_loaded(self):
  with fixture() as (s,h):
   s.cut=True
   with self.assertRaises(H.L.LookFault):
    with h:s.run(until=5,limit=5)
   self.assertIsNotNone(h.blocked)
   with self.assertRaises(H.HookBlocked):s._load({},'must_not_replace',None)
   self.assertFalse(any(e[0]=='loaded' for e in s.events))
   h.stop_check=lambda:'STOP ORDER explicit release';s._end_hand('close',s.id);h.restore()
 def test_checkpoint_write_failure_does_not_hide_cancel_or_trap_cleanup(self):
  with fixture() as (s,h):
   with self.assertRaises(KeyboardInterrupt) as cm:
    with h:
     s.run(until=5,limit=5)
     h.checkpoint=lambda reason:(_ for _ in ()).throw(OSError('fixture output unavailable'))
     raise KeyboardInterrupt('original cancel')
   self.assertIn('output unavailable',' '.join(cm.exception.__notes__));self.assertNotIn('run',vars(s));s._end_hand('close',s.id)

 def test_synchronous_original_take_captures_before_call_and_seals_before_restore(self):
  with fixture() as (s,h):
   with h:
    s._look('jawa/static_call',type='RimMandrake.Property.RM_PropertyEvidenceObservation',method='Take',args='original_actor,original_thing')
    self.assertEqual(s.tick,10);self.assertFalse(any(e[0]=='judge' for e in s.events))
    guard=h.phase['guard']
    s._look('jawa/mod_settings_field',action='set',value=False)
    after=next(raw for state,raw in guard.captures if state=='after')
    self.assertEqual([event['source'] for event in after['events']],['property_spine'])
   before=next(i for i,e in enumerate(s.events) if e[:2]==('capture','before'));take=next(i for i,e in enumerate(s.events) if e[0]=='native' and e[1]=='jawa/static_call');judge=next(i for i,e in enumerate(s.events) if e[0]=='judge');restore=next(i for i,e in enumerate(s.events) if e[0]=='restored')
   self.assertLess(before,take);self.assertLess(take,judge);self.assertLess(judge,restore)
 def test_ui_observation_seals_original_before_window_closes(self):
  with fixture() as (s,h):
   with h:
    s._look('rimworld/open_mod_settings',modName='Fixture');s._look('rimworld/list_mod_settings_surfaces');s._look('rimworld/close_window')
   judge=next(i for i,e in enumerate(s.events) if e[0]=='judge');close=next(i for i,e in enumerate(s.events) if e[0]=='native' and e[1]=='rimworld/close_window');self.assertLess(judge,close)
 def test_dirty_map_departure_seals_once_before_switch(self):
  with fixture() as (s,h):
   with h:
    s.run(until=5,limit=5)
    s._look('jawa/set_current_map',mapId=2)
   switch_index=s.events.index(('native','jawa/set_current_map',{'mapId':2}))
   judges=[i for i,event in enumerate(s.events) if event[0]=='judge']
   self.assertEqual(len(judges),1)
   self.assertLess(judges[0],switch_index)
   self.assertEqual(h.records[0]['original_map']['mapId'],1)
   self.assertEqual(s.current,2)
 def test_clean_map_departure_discards_untouched_setup_without_judge(self):
  with fixture() as (s,h):
   with h:
    h.begin();s._look('jawa/set_current_map',mapId=2);s.run(until=5,limit=5)
    self.assertEqual(h.phase['before']['map'],2)
   self.assertEqual(sum(e[0]=='judge' for e in s.events),1)
 def test_census_rows_without_null_fields_snapshot_as_none(self):
  # The companion's JSON omits a null field: a wall has no faction or quality, a pawn no stuff (Steve1 2026-12-13,
  # rehearsal 49: 'native original pose fields incomplete' on weather_plain and fire_accountability).
  with fixture() as (s,h):
   with h:
    for row in s.rows[1]:
     for k in ('faction','stuff','quality'):row.pop(k,None)
    native=h.snapshot();thing=native['things'][0]
    self.assertEqual((thing['faction'],thing['stuff'],thing['quality']),(None,None,None))
    del s.rows[1][0]['x']
    with self.assertRaisesRegex(Exception,'native original pose fields incomplete'):h.snapshot()
 def test_camera_capture_retains_ui_and_world_does_not_clear_ui(self):
  import play_zoom
  for ui in (False,True):
   with fixture() as (s,h):
    with h:
     h.ui_mode=ui;native=h.snapshot();png=s.folder/'native_capture.png';png.write_bytes(b'actual-fixture-capture-bytes');calls=[];modes=[]
     class Live:
      def __init__(self):self.folder=s.folder/'pictures';self.folder.mkdir();self.commands=[];self.contract={'captures':{'original_scene':[10,10,24,24]}};self.binding={'contract':{}}
      @contextlib.contextmanager
      def station(self,name):yield
      def call(self,tool,**kw):
       calls.append(tool);self.commands.append(tool);modes.append((tool,kw.get('enabled')))
       if tool=='jawa/screenshot_mode':return dict(success=True,activeBefore=False,activeAfter=bool(kw.get('enabled')) if 'enabled' in kw else False)
       return dict(success=True,path=str(png),fullyVisible=True,clipRect=dict(width=kw.get('width',1)*10,height=kw.get('height',1)*10),requestedRect=dict(width=kw.get('width',1),height=kw.get('height',1)),appliedRootSize=24,cameraDuringCapture=dict(rootSize=24,viewRect=dict(width=50,height=50)))
     live=Live();guard=SimpleNamespace(live=live)
     original_call=h.call
     def call(tool,**kw):return dict(success=True,rootSize=24) if tool=='rimworld/get_camera_state' else live.call(tool,**kw)
     h.call=call;REAL_CAMERA(h,guard,'Actor1',native);made=live.take_capture('original_scene');h.call=original_call
     self.assertEqual(Path(made['path']).read_bytes(),png.read_bytes());self.assertNotIn('jawa/clear_ui',calls);self.assertNotIn('rimworld/close_window',calls)
     # a world capture hides the panels with the player's screenshot mode (no window closes) and puts the mode back:
     # panels stamped into every tile covered the subject (LeaningScrub walk judge, 2026-12-15)
     sets=[e for t,e in modes if t=='jawa/screenshot_mode' and e is not None];shots=[i for i,(t,e) in enumerate(modes) if t=='rimworld/screenshot_cell_rect']
     if ui:self.assertEqual(sets,[])
     else:
      on=[i for i,(t,e) in enumerate(modes) if t=='jawa/screenshot_mode' and e is True];off=[i for i,(t,e) in enumerate(modes) if t=='jawa/screenshot_mode' and e is False]
      self.assertTrue(on and off and on[0]<shots[-1]<off[-1],modes)
      self.assertEqual(sets[-1],False)
     self.assertEqual('rimworld/take_screenshot' in calls,ui);self.assertEqual(live.binding['contract']['native_camera']['mode'],'original_ui_full_screen' if ui else 'world_rect_measured_scale')

 def test_flight_refusal_precedes_actual_clock_without_a_visual_acceptance(self):
  with fixture() as (s,h):
   h.flight_check=lambda *a,**kw:(_ for _ in ()).throw(ValueError('unsafe original flight fixture'))
   with self.assertRaisesRegex(ValueError,'unsafe original'):
    with h:s.run(until=5,limit=5)
   self.assertEqual(s.tick,10);self.assertEqual(s.counter,0);self.assertFalse(any(e[0]=='judge' for e in s.events));self.assertNotIn('run',vars(s))

 def test_real_global_safety_packet_alone_cannot_manufacture_a_visual_look(self):
  with fixture() as (s,h):
   s.move=False;h.flight_check=H.flight_preflight
   with h:
    s.run(until=5,limit=5);s._look('jawa/static_call',type='RimMandrake.LeaningScrub.RM_LoadedMapFlights',method='Read',args='')
   self.assertFalse(any(e[0]=='judge' for e in s.events));self.assertEqual(h.records[0]['kind'],'numerical_or_unjudged');self.assertIn('native_loaded_map_flights',h.records[0]['sources'])

 def test_reuse_consumes_original_program_seal_without_launch_or_rewriting(self):
  original=dict(source='OFFLINE_PROTOCOL_FIXTURE',look_id='original_fixture',seal_sha256='fixture_seal')
  guard=object.__new__(H.ReusingLook);guard.root='fixture_root';guard.mod=MOD;guard.commit=SHA;guard.scene='saved_family_family';guard.current='after';guard.identity=('fixture_build','fixture_list');guard.folder=Path('/fixture');guard.epoch=lambda:None;guard.before_handoff=lambda reason:None
  guard.binding=dict(states=dict(before=dict(stations=['original_scene']),after=dict(stations=['original_scene'])),stations={'original_scene':dict(rect=[10,10,24,24])},contract={'bars':['actual_bar']});guard.live=SimpleNamespace(states=dict(before={},after={}))
  with patch.object(H.L.J,'reusable_live_look',return_value=original) as lookup,patch.object(H.L.J,'valid_seal',return_value=True),patch.object(H.L.FamilyLook,'seal',side_effect=AssertionError('must not relaunch original scope')):
   result=guard.seal()
  self.assertEqual(result['observed'],original);self.assertEqual(guard.sealed,original);self.assertTrue(result['reused']);self.assertFalse(result['bar_acceptance']);self.assertEqual(lookup.call_count,1)

 def test_generator_uses_actual_checks_and_excludes_owner_deferred_legacy(self):
  table=copy.deepcopy(TABLE)
  for key,changes in [('owner',dict(file='owner_collector.py')),('legacy',dict(entry='scene_old')),('later',{})]:
   table['tests'][key]=dict(table['tests']['actual_check'],id=key,**changes);table['bars'].append(dict(id=key,scope='later' if key=='later' else None,decides=[key]))
  out=G.generate(table,['Fixture.Settings']);self.assertEqual(len(out['scenes']),1);entry=next(iter(out['scenes'].values()));self.assertEqual(entry['saved_family']['checks'],['actual_check']);self.assertEqual(entry['saved_family']['stations']['original_scene']['rect_path'],['look','rect']);self.assertEqual(set(out['excluded']),{'owner','legacy','later'})
 def test_normalized_originals_use_native_dimensions_and_real_manifest_paths(self):
  with fixture() as (s,h):
   with h:s.run(until=5,limit=5)
   row=h.records[0];self.assertEqual(row['kind'],'sealed_original');self.assertEqual(row['runs'][0]['tick'],15)
   self.assertFalse(row['bar_acceptance'])

def t_same_hand_phase_boundary():
 t=Hooks();t.test_actual_scene_run_keeps_hand_polls_then_seals_once_before_restore();t.test_internal_reload_and_vine_restart_close_are_actual_intercepts();t.test_reads_and_recorder_polls_do_not_judge();t.test_clean_map_departure_discards_untouched_setup_without_judge()
 t.test_dirty_map_departure_seals_once_before_switch();t.test_a_named_pawn_health_read_joins_the_open_phase_packet()
def t_native_original_capture():
 t=Hooks();t.test_synchronous_original_take_captures_before_call_and_seals_before_restore();t.test_ui_observation_seals_original_before_window_closes();t.test_camera_capture_retains_ui_and_world_does_not_clear_ui();t.test_normalized_originals_use_native_dimensions_and_real_manifest_paths()
def t_stop_and_lost_evidence():
 t=Hooks();t.test_real_stop_and_cancel_preserve_state_and_allow_outer_cleanup();t.test_judge_failure_latches_without_running_restore_or_paid_retry_loop();t.test_incomplete_native_trace_latches_before_original_can_be_loaded();t.test_checkpoint_write_failure_does_not_hide_cancel_or_trap_cleanup()
def t_honest_scope_and_reuse():
 t=Hooks();t.test_flight_refusal_precedes_actual_clock_without_a_visual_acceptance();t.test_real_global_safety_packet_alone_cannot_manufacture_a_visual_look();t.test_numeric_only_and_untouched_setup_do_not_gain_visual_pass();t.test_forbidden_read_restage_and_foreign_map_never_run();t.test_generator_uses_actual_checks_and_excludes_owner_deferred_legacy();t.test_reuse_consumes_original_program_seal_without_launch_or_rewriting()

def t_census_rows_without_null_fields():
 Hooks().test_census_rows_without_null_fields_snapshot_as_none()

def main():
 try:
  for test in (t_same_hand_phase_boundary,t_native_original_capture,t_stop_and_lost_evidence,t_honest_scope_and_reuse,t_census_rows_without_null_fields):test()
 except BaseException:
  import traceback;traceback.print_exc();print('family hooks worst=1 limit=0 cases=20');return 1
 print('family hooks worst=0 limit=0 cases=20');return 0
if __name__=='__main__':raise SystemExit(main())
