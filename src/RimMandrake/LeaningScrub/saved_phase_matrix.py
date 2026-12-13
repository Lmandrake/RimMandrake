"""Authored producer/coverage declarations; generated frames contain frozen hashes."""
import ast,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
OWNER_CHECKS={'sc_crown','sc_bloom','sc_shirrel_flight'}
OWNER_BARS={'crown_mob','crown','runway_bloom','bloom','shirrel_glide','shirrel_flight_art','shirrel_flight'}


def declarations():
 import check_vines,check_stall_forms
 rows=[]
 def add(key,family,module,target,checks,regimes,*,select=None,session=('session',),maps='primary',look=True,explicit=False,support=False,observation=None):
  rows.append(dict(id=key,family=family,module=module,target=target,checks=checks.split(),regimes=list(regimes),select=select or {},session=list(session),maps=maps,look=look,explicit=explicit,support_only=support,observation=observation or ('Inspect only the original before/after native states and actual retained traces of '+key+'. The named regimes are checked by the native producer; this single epoch claims no unshown regime or whole bar.')))
 W='weather_plain'
 for key,checks,regimes,maps,look in [
  ('exposure','sc_gale_exposure',['normal','gale','disabled','recovered'],'primary',True),
  ('calendar','sc_wind_plain',['actual loaded WIND_WEATHERS calendar'],'primary',True),
  ('geometry','sc_wind_plain',['two actual wind tiles','same-tile reload/generation','on','off'],'family',True),
  ('gale','sc_gale_drawing',['positive','disabled','ordinary','returning'],'primary',True),
  ('raid','sc_raid_weight',['actual empty incident queue','all loaded raid strategies','on','off'],'primary',False),
  ('scent','sc_scent',['upwind','downwind','blocked','off'],'primary',True),
  ('audio','sc_wind_audio',['actual supplied PCM and transition observations'],'primary',True)]:
  add('weather.'+key,W,'weather_plain_range','read.collect',checks,regimes,maps=maps,look=look,explicit=True)
 H='home_routes_expedition'
 add('home.routes',H,'home_routes_range','read','sc_home_routes sc_ordered_travel ix_route_growth',['locked real route branches and reloads'])
 add('home.workload',H,'home_workload_range','read','sc_home_routes sc_ordered_travel ix_route_growth',['maintained','withheld'])
 add('home.wind',H,'home_wind_range','read','sc_working_wind',['Clear','Gale','off','master_off','breakdown','repair'])
 add('home.creep',H,'home_growth_range','_creep','sc_creep ix_route_growth',['active','off','master_off','growth exemption'],session=('p','s'))
 for name in check_vines.WALK_REGIMES:add('home.walk.'+name,H,'home_growth_range','_walk_arm','sc_walking ix_route_growth',[name,'two actual onsets'],select={'name':name},session=('p','s'))
 add('home.islands',H,'home_islands_range','read','sc_island_land',['three original normal-generated maps','four original walkers per map','off and same-tile records'],maps='family')
 V='vine_rooms'
 add('vine.traversal',V,'vine_rooms_range','_traversal','sc_vine_contact sc_hollow',['all declared original forms/body/contact/passage regimes'],session=('p','session'))
 for short,target,check,modes in [
  ('twitcher','_lash_run','sc_twitcher',['active','off','young']),('strangler','_strangler_run','sc_strangler',['active','trim_off','off','young','unwrappable']),
  ('rearing','_rearing_run','sc_rearing',['normal','stall','gale','off','young','small']),('hoard','_hoard_run','sc_hoard',['active','gear_off','off','young']),
  ('quench','_quench_run','sc_quench',['active','off','young','out_of_reach']),('lure','_lure_run','sc_lure',['active','fed','unreachable','off','young']),
  ('weeper','_weeper_run','sc_weeper',['active','pollution_off','off','young']),('shedding','_shedding_run','sc_shedding',['active','off'])]:
  for mode in modes:add('vine.'+short+'.'+mode,V,'vine_rooms_range',target,check,[mode],select={'mode':mode},session=('p','session'))
 add('vine.dripping.envelope',V,'vine_rooms_range','_dripping_family','sc_dripping',['UI on/off/on','native process startup false/true','exact original file restoration'],session=('p','session'))
 for index,enabled,apply,name in [(0,True,True,'write_on_first'),(1,False,True,'write_off'),(2,True,True,'write_on_second'),(0,False,False,'startup_off'),(0,True,False,'startup_on')]:
  add('vine.dripping.'+name,V,'vine_rooms_range','_dripping_run','sc_dripping',[name],select={'index':index,'enabled':enabled,'apply_ui':apply},session=('p','session'))
 add('vine.sworn',V,'vine_rooms_range','_sworn_run','sc_sworn',['research','sow','craft','use','player/neutral','expiry','spare off','other form'],session=('p','session'))
 S='sweetline_economy'
 for name,check in [('landmark','sc_tree_landmark'),('scratch','sc_tree_scratch'),('shed','sc_tree_shed'),('healing','sc_tree_healing'),('traces','sc_tree_traces'),('bank','sc_tree_bank'),('comfort','sc_felt_comfort')]:
  add('sweetline.'+name,S,'sweetline_range','_'+name,check,['all original '+name+' arms in actual producer'],maps='family' if name=='landmark' else 'primary')
 F='fire_accountability'
 add('fire.property',F,'fire_accountability_range','run','sc_maker ix_fire_accountability',['humanlike_taking','animal_only','no_los','no_adapter','swapped_actor_tick','expired','fire_only_same_actor'],session=('port','s'))
 for name,checks,regimes in [('maker','sc_maker ix_fire_accountability sc_stamping',['direct','reloaded','no event','continuous movement and pursuit']),('bias','sc_fire_bias',['four native directional rounds','disabled','gale','actual RNG open']),('controls','sc_stamping',['roofed','subthreshold','disabled','overlay'])]:
  add('fire.'+name,F,'fire_family_range',name,checks,regimes,session=('port','s'))
 E='runway_ecology'
 for name,target,check in [('shokka','_ambush','sc_shokka'),('fuzzviper','_ambush','sc_fuzzviper'),('ribbon','_ribbon','sc_ribbon_route'),('pillow','_pillow','sc_pillowmoss'),('crust','_crust','sc_cruststar'),('tangle','_tangle','sc_tanglefuzz'),('arms','_arms','sc_arm_regrowth'),('food','_arm_food','sc_arm_food'),('surrik','_surrik','sc_surrik'),('quill','_quill','sc_thornhold_quill'),('den','_den','sc_thornhold_den'),('roll','_roll','sc_rollbug')]:
  add('ecology.'+name,E,'ecology_range',target,check,['all actual original '+name+' regimes'],select={'family':name} if target=='_ambush' else {})
 add('ecology.ripple',E,'ripple_range','read','sc_concealment sc_lee_reveal',['normal','gale','stall','off','wakes_off','swimmer_off','downed','native hunt and draw'],maps='family')
 for kind,names in check_stall_forms.ARMS.items():
  check=check_stall_forms.SCENES[kind]
  support=kind=='smother_claim'
  add('stall.'+kind+'.envelope',E,'stall_forms_producer','Producer.run',check,names,select={'kind':kind},session=('self','p','session'),maps='stall',support=support)
  for name in names:add('stall.'+kind+'.'+name,E,'stall_forms_producer','Producer.run_arm',check,[name],select={'kind':kind,'name':name},session=('self','p','session'),maps='stall',support=support)
 L='loaded_colony'
 add('loaded.colony',L,'colony_walk_range','read','sc_colony_walk sc_cane_fuel sc_smother_claim floor_runtime',['forty original workers','haul','harvest','craft','claim','bank','all off/on'])
 add('loaded.cycles',L,'persistence_cycles','run','floor_persistence',['thirty original production lifecycle cycles','actual prior base addition'])
 payload=[('payload','floor_payload',False),('native_cast','sc_native_cast',False),('persistence','floor_persistence',False),('cuts','sc_cuts sc_removed_save_preservation floor_payload',False),('settings','sc_settings',True),('hatch','sc_proximity_hatch',True),('acoustic','sc_acoustic_payload',True),('visual','floor_visual',True),('recovery','floor_recovery',False),('runtime','floor_runtime',False)]
 for name,checks,look in payload:add('loaded.'+name,L,'loaded_payload_range','collect.measure',checks,['actual '+name+' producer arms and saved originals'],look=look,explicit=True)
 return rows


def make(table,words,root):
 root=Path(root);tests=table['tests'];by={b['id']:b for b in table['bars']};out={}
 for row in declarations():
  checks=[c for c in row['checks'] if c in tests and c not in OWNER_CHECKS]
  if not row['support_only']:checks=[c for c in checks if tests[c].get('range_scene')==row['family']]
  if not checks:raise ValueError('declared phase has no actual check: '+row['id'])
  bars=sorted(b for b in by if b not in OWNER_BARS and set(by[b].get('decides',[]))&set(checks))
  if not bars:raise ValueError('declared phase has no locked bar: '+row['id'])
  path='src/RimMandrake/LeaningScrub/'+row['module']+'.py';source=(root/path).read_bytes();body=ast.parse(source).body
  for component in row['target'].split('.'):
   found=[n for n in body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==component]
   if len(found)!=1:raise ValueError('actual declared producer target missing: '+row['id']+' '+row['target'])
   body=found[0].body
  out[row['id']]=dict(row,regime_sources=[ast.get_source_segment(source.decode(),n.iter) for n in ast.walk(found[0]) if isinstance(n,ast.For)],checks=checks,bars=bars,clauses={b:[words[b]] for b in bars},states=['before','after'],producer=dict(file=path,target=row['target'],sha256=hashlib.sha256(source).hexdigest()))
 return out
