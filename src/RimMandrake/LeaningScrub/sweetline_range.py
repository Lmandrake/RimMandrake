"""Original saved Sweetline observations; native callbacks supply all outcomes."""
import copy
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import ecology_range as E
import home_growth_observation as G
import loaded_map_flights as FLIGHTS
import stall_forms_producer as COMMON
import economy_capture as ECONOMY
import check_six as SIX
import check_ecology as ECOLOGY

HERE=Path(__file__).resolve().parent
EDGE='RimMandrake.LeaningScrub.RM_SweetlineObservation'
SIZE=(224,224)
DISTURBS=['weather','wind','time']
INTERFERERS=['fire','hostile','downed','error']
READS_NEEDS=True
TREE='RM_SweetlineTree'
FAMILIES=dict(landmark=('sweetline_landmark','sweetline_canopy','tree_landmark'),shed=('sweetline_shed','tree_shed'),
 scratch=('sweetline_scratching','tree_scratch'),healing=('sweetline_scratching_healing','tree_healing'),
 traces=('sweetline_visits','tree_traces'),bank=('sweetline_felt_bank','tree_bank'),comfort=('felt_comfort',))
BARS=tuple(bar for bars in FAMILIES.values() for bar in bars)
TICKS_PER_YEAR=60*60000 # Actual GenDate.TicksPerYear in the declared1.6 native source.


def packet(frame,map_id=None):
    G.need(isinstance(frame,dict) and frame.get('schema')==1 and frame.get('source')=='native_sweetline','native Sweetline channel unread')
    G.need(frame.get('size')==[250,250] and frame.get('biome')=='RM_LeaningScrub','Sweetline needs actual250x250 Scrub')
    G.need(frame.get('install_errors')==[] and frame.get('flight_capable')==[],'native Sweetline hook incomplete or flyer present')
    G.need(type(frame.get('map')) is int and type(frame.get('tick')) is int and (map_id is None or frame['map']==map_id),'original Sweetline clock/map differs')
    G.need(isinstance(frame.get('base'),dict) and frame['base'].get('map')==frame['map'] and frame['base'].get('tick')==frame['tick'],'independent original pawn channel differs')
    G.need(isinstance(frame.get('objects'),list),'original Sweetline object channel absent')
    return frame


def pulse_rows(event):
    fields='tick actor native source count rate before after'.split()
    G.need(all(k in event for k in fields),'native healing pulse envelope incomplete')
    G.need(event['native'] is True and event['source']=='RM_HediffSweetlineHealing.TickInterval' and isinstance(event['actor'],str) and event['actor'],'native healing provenance unread')
    G.need(isinstance(event['before'],list) and isinstance(event['after'],list),'native before/after disease channels absent')
    before={r['id']:r for r in event['before']};after={r['id']:r for r in event['after']}
    G.need(len(before)==len(event['before']) and len(after)==len(event['after']) and set(before)==set(after),'native pulse changed original disease census')
    rows=[]
    for identity,first in before.items():
        last=after[identity]
        G.need(all(k in first for k in ('def','severity','minimum','immunity')) and all(k in last for k in ('def','severity','immunity','present')),'native removal immunity/state omitted')
        G.need(first['def']==last['def'],'original disease definition changed inside pulse')
        rows.append(dict(tick=event['tick'],actor=event['actor'],condition=identity,source=event['source'],native=event['native'],count=event['count'],rate=event['rate'],minimum=first['minimum'],
            before=first['severity'],after=last['severity'],removed=not last['present'],immunity_before=first['immunity'],immunity_after=last['immunity']))
    return rows


def generation_record(rows,map_id):
    G.need(isinstance(rows,list) and len(rows)==1,'exact original generation event absent or ambiguous')
    row=rows[0];G.need(row.get('native') is True and row.get('map')==map_id and row.get('preexisting')==[],'generation was not the original native fresh-map step')
    G.need(isinstance(row.get('trees'),list) and len({r['id'] for r in row['trees']})==len(row['trees']),'generated tree IDs unread')
    G.need(type(row.get('fits_tested')) is int and type(row.get('fits_accepted')) is int and isinstance(row.get('settings'),dict),'native generation settings/fit exposure unread')
    return row


def harvest_base(events,worker,tree,since,success):
    rows=[e for e in events if e.get('worker')==worker and e.get('tree')==tree and e.get('tick',-1)>=since]
    rolls=[e for e in rows if e.get('kind')=='sweetline_base_yield'];placed=[e for e in rows if e.get('kind')=='sweetline_base_placement']
    if not success:
        G.need(not rolls and not placed,'failed/interrupted harvest executed native base yield');return 0
    G.need(len(rolls)==1 and rolls[0].get('native') is True and type(rolls[0].get('amount')) is int and rolls[0]['amount']>=0,'actual raw native yield absent/ambiguous')
    if rolls[0]['amount']==0:
        G.need(not placed,'zero raw roll was assigned another native placement');return 0
    G.need(len(placed)==1 and placed[0].get('native') is True and type(placed[0].get('amount')) is int and placed[0]['amount']>=0 and placed[0].get('raw_roll')==rolls[0]['amount'],'native post-skill output does not identify actual raw roll')
    return placed[0]['amount']


def _f32(value):return struct.unpack('f',struct.pack('f',value))[0]


def partial_coat(ready,step):
    G.need(type(ready) in (int,float) and type(step) in (int,float) and math.isfinite(ready) and math.isfinite(step) and 0<ready<=1 and step>0,'native coat readiness/growth step unread')
    # All three operations use the shipped C# float representation. Round the
    # partial input upward by one IEEE32 neighbor only if nearest rounding would
    # otherwise require a second native tick. No gameplay threshold is changed.
    boundary=_f32(ready);step=_f32(step);value=_f32(max(0,boundary-step))
    if _f32(value+step)<boundary:
        bits=struct.unpack('I',struct.pack('f',value))[0];value=struct.unpack('f',struct.pack('I',bits+1))[0]
    G.need(0<=value<boundary and _f32(value+step)>=boundary,'native float boundary cannot be staged from this growth step')
    return value


class Port(E.Port):
    def native(self):
        reply=self.call('jawa/static_call',type=EDGE,method='Read',args='')
        try:value=json.loads(reply['result'])
        except (KeyError,TypeError,ValueError) as error:raise G.Unmeasured('Sweetline native export unread: '+str(reply)) from error
        return packet(value)


def _detail(frame,identity,absent=False):return E.detail(frame,identity,absent)
def _actor(frame,identity):return E.actor(frame,identity)
def _tree(frame,identity):
    rows=[r for r in frame['trees'] if r['id']==identity];G.need(len(rows)==1,'original named tree absent/duplicated');return rows[0]
def _at(rect,x,z):return [rect[0]+x,rect[1]+z]
def _rect(rect):return ','.join(map(str,rect))
def _ground(frame,def_name,rect=None):
    return [r for r in frame['ground'] if r['def']==def_name and (rect is None or rect[0]<=r['cell'][0]<rect[0]+rect[2] and rect[1]<=r['cell'][1]<rect[1]+rect[3])]
def _manifest(frame):return [{k:d[k] for k in ('def_name','family','adapter')} for d in frame['manifest']]
def _originals(p,roles,label,manifest):
    p.manifest=manifest;p.s._sweet_common_map=p.native()['map'];return E._begin(p,{},roles,label)
def _finish(p):
    result=E._finish(p)
    if hasattr(p.s,'_sweet_common_map'):del p.s._sweet_common_map
    return result

def _economy_begin(p,label,actors,required):
    p.s._sweet_economy_map=p.native()['map'];return ECONOMY.begin(p.call,label,100000,100000,actors,required)
def _economy_collect(p,label):
    result=ECONOMY.collect(p.call,label)
    if hasattr(p.s,'_sweet_economy_map'):del p.s._sweet_economy_map
    return result

def close_captures(p):
    records={};faults=[]
    for attribute,channel in (('_sweet_common_map','common'),('_sweet_economy_map','economy')):
        map_id=getattr(p.s,attribute,None)
        if map_id is None:continue
        try:
            p.call('jawa/set_current_map',mapId=map_id)
            records[channel]=COMMON.edge(p,'Stop') if channel=='common' else ECONOMY.read(p.call,'Stop')
        except Exception as error:faults.append(channel+': '+str(error))
        else:delattr(p.s,attribute)
    G.need(not faults,'native capture stop incomplete: '+'; '.join(faults))
    return records
def _run(p,m,ticks,poll=30):return E._run(p,m,ticks,poll)
def _order(p,pawn,job,**targets):return E._order(p,pawn,job,**targets)
def _release(p,ids):return E._release(p,ids)
def _pin(p,ids):return E._pin(p,ids)
def _restore(session,m,baseline):
    p=Port(session,m['rect']);p.manifest=m;p.reload(baseline);p.phases=[];G.need(p.native()['map']==m['map'],'original Sweetline map changed');return p


def _native_metadata(p,roles,label):
    COMMON.edge(p,'Begin',label+',100000,100000;'+','.join(k+'='+v for k,v in roles.items()))
    try:return p.native()
    finally:COMMON.edge(p,'Stop')


def _stack_op(kind,cell,count):return E._stack_op(kind,cell,count)


def _age_adult(p,identity,years):
    # DebugSetAge never ages down: an animal already older than the adult age answers FORWARD-ONLY and is already
    # adult (Steve1, 2026-12-13: a 9-year-old asked for 1.33). Any other refusal stays a fault.
    reply=p.s._look('jawa/set_pawn_age',pawn=identity,biologicalYears=years)
    if isinstance(reply,dict) and reply.get('success') is True:return 'aged'
    G.need(isinstance(reply,dict) and 'FORWARD-ONLY' in str(reply.get('message','')),'adult age refused: '+str(reply)[:300])
    return 'already older'


def stage(session,bay):
    rect=list(bay['rect']);G.need(rect[2]>=224 and rect[3]>=224,'Sweetline needs declared224x224 bay')
    p=Port(session,rect);first=p.native();prefix='ls_sweet_'+str(rect[0])+'_'+str(rect[1])+'_'
    G.need(isinstance(first.get('manifest'),list) and 0<len(first['manifest'])<=64,'loaded native disease manifest must contain1..64original matched conditions')
    m=dict(rect=rect,map=first['map'],home=first['map'],name=bay['name'],game=session.game,
        published_sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=HERE.parents[2],text=True).strip(),ids={},aliases={},scratch={},healing=[],graphics=[],bay_pawns=[])
    # The range walls the bay rect itself (scene_range.wall_cells); a second shell on that ring makes nothing.
    session.stage(terrain={prefix+'soil':dict(terrain='Soil',rect=(rect[0]+1,rect[1]+1,rect[2]-2,rect[3]-2))})
    def cast(role,kind,at,faction='player'):
        alias=prefix+role;made=session.stage(cast={alias:dict(kind=kind,at=at,faction=faction)})
        identity=E._ids(made[alias])[0];m['ids'][role]=identity;m['aliases'][role]=alias;m['bay_pawns'].append(identity)
        for need in ('Food','Rest'):p.call('jawa/pawn_need',pawn=identity,action='need',need=need,level=1.)
        return identity
    def plant(role,cell,growth=1.):
        p.call('jawa/set_plants',ops=TREE+':'+_rect(cell+[1,1]),growth=growth,density=1.,clearFirst=False)
        identity=E._thing(p,TREE,cell)['id'];m['ids'][role]=identity;return identity
    def thing(role,def_name,cell,stuff=None):
        info=dict(thing=def_name,at=cell)
        if stuff:info['stuff']=stuff
        made=session.stage(things={prefix+role:info});identity=E._ids(made[prefix+role])[0];m['ids'][role]=identity;return identity
    for i,_ in enumerate(ECOLOGY.variants()):
        m['graphics'].append(plant('graphic'+str(i),_at(rect,14+(i%4)*20,14+(i//4)*28)))
    m['bank_challenges']=[dict(tree=identity,actor=cast('bank_challenge'+str(i),'Muffalo',_at(rect,10+(i%4)*20,14+(i//4)*28),'none')) for i,identity in enumerate(m['graphics'])]
    for i,name in enumerate(SIX.ARMS['tree_scratch']):
        r=_at(rect,4+(i%6)*36,124+(i//6)*30)+[34,28];E._shell(session,prefix+'scratch_shell'+str(i),r)
        actor=cast('scratch_'+name,'Hare' if name=='non_shearable' else 'Muffalo',_at(r,6,13),'none' if name=='wild' else 'player')
        worker=cast('scratch_worker_'+name,'Colonist',_at(r,4,4));tree=plant('scratch_tree_'+name,_at(r,30 if name=='pen_outside' else 15,13))
        post=thing('scratch_post_'+name,'CaravanPackingSpot',_at(r,8,20))
        if name.startswith('pen_'):
            E._shell(session,prefix+'pen_shell'+str(i),_at(r,1,1)+[20,26]);marker=thing('pen_marker_'+name,'PenMarker',_at(r,9,9))
        if name=='unreachable':E._shell(session,prefix+'unreachable',_at(r,13,11)+[5,5])
        if name=='area':
            area=prefix+'allowed';p.call('jawa/new_allowed_area',label=area);p.call('jawa/paint_area',area=area,ops=_rect(_at(r,2,2)+[8,24]),value=True,clearAreaFirst=True)
            p.call('jawa/set_player_settings',pawnId=actor,area=area)
        m['scratch'][name]=dict(actor=actor,worker=worker,tree=tree,post=post,rect=r)
    G.need(len(first['manifest'])<=8*8,'loaded disease manifest exceeds declared64original matched pens')
    for i,disease in enumerate(first['manifest']):
        r=_at(rect,92+(i%8)*16,4+(i//8)*14)+[16,14];E._shell(session,prefix+'healing_shell'+str(i),r)
        tree=plant('healing_tree'+str(i),_at(r,11,7));treated=cast('healing_actor'+str(i),'Muffalo',_at(r,4,4),'none');control=cast('healing_control'+str(i),'Muffalo',_at(r,4,10),'none')
        gate_cell=_at(r,9,7);cells=sorted({(a,b) for a in range(r[0]+9,r[0]+14) for b in (r[1]+5,r[1]+9)}|{(a,b) for a in (r[0]+9,r[0]+13) for b in range(r[1]+5,r[1]+10)})
        session.stage(things={prefix+'clinical_alcove'+str(i):dict(thing='Wall',stuff='BlocksGranite',at=[c for c in cells if list(c)!=gate_cell])})
        gate=thing('healing_gate'+str(i),'Wall',gate_cell,'BlocksGranite');roper=cast('healing_roper'+str(i),'Colonist',_at(r,7,3));post=thing('healing_post'+str(i),'CaravanPackingSpot',_at(r,7,10))
        m['healing'].append(dict(disease=disease,actor=treated,control=control,tree=tree,rect=r,gate=gate,roper=roper,post=post))
    m['healthy']=cast('healthy','Muffalo',_at(rect,8,204),'none');m['healthy_tree']=plant('healthy_tree',_at(rect,16,204))
    open_workers=[cast('worker' if i==0 else 'worker'+str(i),'Colonist',_at(rect,24+i*2,204)) for i in range(6)]
    m['tree']=plant('lifecycle_tree',_at(rect,40,204));m['sapling']=plant('sapling_tree',_at(rect,60,204),.05)
    m['bank_actor']=cast('bank_actor','Muffalo',_at(rect,74,204),'none');m['bank_tree']=plant('bank_tree',_at(rect,85,204))
    m['felt_seat']=thing('felt_seat','Armchair',_at(rect,109,204),'RM_SweetlineWool');m['cloth_seat']=thing('cloth_seat','Armchair',_at(rect,117,204),'Cloth')
    m['shirt']=thing('shirt','Apparel_BasicShirt',_at(rect,130,204),'RM_SweetlineWool');m['pants']=thing('pants','Apparel_Pants',_at(rect,134,204),'RM_SweetlineWool')
    for seat in (m['felt_seat'],m['cloth_seat']):p.call('jawa/set_thing_props',thing=seat,quality='Normal')
    m['saturated_tree']=plant('saturated_tree',_at(rect,158,204));m['traces_tree']=plant('traces_tree',_at(rect,180,204))
    workers=open_workers+[r['worker'] for r in m['scratch'].values()]
    skill_rows=p.call('jawa/get_pawns_batch',pawns=','.join(open_workers)).get('rows',[]);eligible=[]
    for row in skill_rows:
        skills={s.get('skill'):s for s in (row.get('pawn') or {}).get('skills',[])}
        if row.get('ok') and all(k in skills and not skills[k].get('disabled') for k in ('Plants','Crafting')):eligible.append(row['pawn']['thingId'])
    G.need(eligible,'original cast contains no native plants/craft-capable worker');m['worker']=eligible[0]
    fail=[row['pawn']['thingId'] for row in skill_rows if row.get('ok') and row['pawn']['thingId']!=m['worker'] and any(s.get('skill')=='Plants' and not s.get('disabled') for s in row['pawn'].get('skills',[]))]
    G.need(fail,'original cast contains no separate native failure-control harvester');m['fail_worker']=fail[0];p.call('jawa/set_pawn_skill',pawn=m['fail_worker'],skill='Plants',level=0)
    for skill in ('Plants','Crafting'):p.call('jawa/set_pawn_skill',pawn=m['worker'],skill=skill,level=20) # Actual SkillRecord.MaxLevel.
    p.call('jawa/pawn_gear',pawn=m['worker'],action='clear',clearWhat='apparel')
    for identity in workers:p.call('jawa/set_work_priority',pawnId=identity,workType='Handling',priority=0)
    _pin(p,m['bay_pawns'])
    # Metadata is an actual native read. Only explicit Stage inputs are written.
    roles={k:v for k,v in m['ids'].items() if k in m['aliases']}
    initial=_native_metadata(p,roles,prefix+'initial_inputs');m['initial_coats']={}
    for role,identity in roles.items():
        info=_detail(initial,identity);coat=info.get('coat')
        if coat is None:continue
        _age_adult(p,identity,info['adult_age']+1)
    adult=_native_metadata(p,roles,prefix+'adult_inputs')
    ready=adult['settings']['sweetlineCoatReady'];m['ready']=ready
    treated={r['actor'] for r in m['healing']}|{r['actor'] for r in m['bank_challenges']}|{m['healthy'],m['bank_actor']}
    for role,identity in roles.items():
        coat=_detail(adult,identity).get('coat')
        if coat is None:continue
        # Native CompHasGatherableBodyResource.CompTick rounds the reciprocal
        # before multiplying the measured PawnUtility growth factor.
        step=_f32(_f32(1/(coat['days']*60000))*coat['growth_speed'])
        value=partial_coat(ready,step) if identity in treated or role.startswith('scratch_') and not role.startswith('scratch_worker_') and role!='scratch_below' else 0.
        p.call('jawa/comp_set',thing=identity,comp='CompShearable',member='fullness',value=str(value))
        m['initial_coats'][identity]=dict(origin='explicit_partial_stage_input' if value else 'empty_stage_input',fullness=value,ready=ready,native_step=step,days=coat['days'],growth_speed=coat['growth_speed'])
    for row in m['healing']:
        d=row['disease'];rate=ECOLOGY.source_limit('RM_LeaningScrubMod.cs',r'sweetlineHealingRate = ([0-9.]+)f');severity=max(d['minimum'],min(d['initial'],max(d['minimum']+rate*3,rate*3)))
        G.need(d['lethal']<0 or severity<d['lethal'],'disease native floor prevents safe standing stage exposure: '+d['def_name'])
        for identity in (row['actor'],row['control']):p.call('jawa/pawn_health',pawn=identity,action='add',hediff=d['def_name'],severity=severity)
    for identity in (m['healthy'],m['healing'][0]['actor']):
        part=_detail(adult,identity)['parts'][0]['def'];p.call('jawa/pawn_health',pawn=identity,action='add',hediff='Scratch',bodyPart=part,severity=1.)
        p.call('jawa/pawn_health',pawn=identity,action='permanent',hediff='Scratch',bodyPart=part)
    for row in m['healing']:
        # Native food input, one full loaded stack per matched cage.
        values=p.call('jawa/read_paths',of='def:ThingDef/Kibble',path='stackLimit')['values'];G.need(len(values)==1 and values[0]['state']=='ok','loaded native food stack unread')
        p.call('jawa/spawn_batch',ops=_stack_op('Kibble',_at(row['rect'],7,7),values[0]['v']))
    p.call('jawa/set_forbidden',rect=_rect(rect),forbidden=False);p.call('jawa/map_commit')
    m['native_inputs']=_native_metadata(p,roles,prefix+'ready_inputs')
    saturated=_tree(m['native_inputs'],m['saturated_tree']);p.call('jawa/spawn_batch',ops=saturated['token_def']+':'+','.join(map(str,_at(rect,159,204)))+','+str(saturated['token_cap']))
    m['token_inputs']=[r for r in _ground(p.native(),saturated['token_def']) if E._distance(r['cell'],saturated['cell'])<=5]
    m['generation']=_stage_generation(p,session,bay,m)
    G.need(p.native()['map']==m['home'],'Sweetline stage failed to restore home map')
    return m


def _hold_nonhome(p,frame,gen):
    """Hold the nonhome Camp map for the visit's nonhome trace arm. Vanilla removes a Camp with no free colonist within
    ~900 ticks (measured 2026-12-13 on Steve1: a drafted colonist held one, a player-faction hare did not, the empty
    control Camp went; rehearsal 47 then refused on 'No loaded map has uniqueID 20'). One drafted colonist, walled in at
    the corner farthest from every generated tree, holds it and touches no tree."""
    w,h=frame['size'];trees=[_tree(frame,t['id'])['cell'] for t in gen['trees']]
    corners=[(6,6),(w-7,6),(6,h-7),(w-7,h-7)]
    at=max(corners,key=lambda c:min([E._distance(list(c),t) for t in trees] or [float('inf')]))
    made=p.call('jawa/spawn_pawn',kindDef='Colonist',x=at[0],z=at[1],faction='Player')
    G.need(made.get('success') is True and made.get('spawnedCount')==1 and len(made.get('pawns') or [])==1,'nonhome Camp keeper colonist not spawned')
    keeper=made['pawns'][0];x,z=keeper['x'],keeper['z']
    import scene_cast;scene_cast.fix(p.call,keeper['id']) # the fixed cast: a known-good adult, never a random colonist
    G.need(all(E._distance([x,z],t)>3 for t in trees),'nonhome Camp keeper stands within reach of a generated tree')
    ring=';'.join('Wall:%d,%d'%(x+dx,z+dz) for dx in (-1,0,1) for dz in (-1,0,1) if (dx,dz)!=(0,0))
    G.need(p.call('jawa/build_batch',ops=ring,stuff='Steel',faction='player',wipeExisting=True).get('success') is True,'nonhome Camp keeper walls not built')
    G.need(p.call('jawa/set_draft',pawnId=keeper['id'],drafted=True).get('success') is True,'nonhome Camp keeper not drafted')
    for need in ('Food','Rest'):p.call('jawa/pawn_need',pawn=keeper['id'],action='need',need=need,level=1.)
    return dict(keeper=keeper['id'],cell=[x,z])


def _stage_generation(p,session,bay,m):
    supplied=bay.get('tree_tiles')
    if supplied is None:
        try:supplied=[int(n) for n in os.environ.get('LSCRUB_SWEETLINE_TILES','').split(',') if n.strip()]
        except ValueError as error:raise G.Unmeasured('Sweetline tiles must name actual map-free integer world tiles') from error
    G.need(isinstance(supplied,list) and len(supplied)>=7 and len(set(supplied))==len(supplied) and all(type(n) is int and n>=0 for n in supplied),'five generation controls and at least two ordinary actual world tiles are required')
    records=[];retained=[];ordinary={};default=p.get('sweetlineTreeMapChance')
    try:
        for i,tile in enumerate(supplied):
            name=('one','zero','off','master_off','nonhome')[i] if i<5 else 'ordinary'
            with p.settings(modEnabled=name!='master_off',sweetlineStationsEnabled=name!='off',sweetlineTreeMapChance=0. if name=='zero' else default if name=='ordinary' else 1.):
                made=p.call('jawa/world_tile_map_generate',tile=tile,suggestedMapParent='Camp' if name=='nonhome' else 'Settlement',faction='Player',biome='RM_LeaningScrub',sizeX=250,sizeZ=250,_rimBridgeTimeoutMs=600000)
                G.need(made.get('wasAlreadyGenerated') is False and type(made.get('mapId')) is int,'Sweetline generation tile already had a map')
                map_id=made['mapId'];p.call('jawa/set_current_map',mapId=map_id);cleanup=FLIGHTS.prune_current(p,map_id);frame=p.native()
            G.need(frame['map']==map_id and frame['tile']==tile,'native generated map/tile identity differs')
            try:raw=[json.loads(s) for s in frame['generation']]
            except (ValueError,TypeError) as error:raise G.Unmeasured('native original generation record unread') from error
            gen=generation_record(raw,map_id);record=dict(name=name,frame=frame,generation=gen,flight_cleanup=cleanup);records.append(record)
            keep=name!='ordinary' or bool(gen['trees']) not in ordinary
            if name=='ordinary' and keep:ordinary[bool(gen['trees'])]=record
            if keep:
                retained.append(record);record['wild_cleared']=_clear_wildlife(p)
                if name=='nonhome':
                    G.need(frame['home'] is False and gen['trees'],'native nonhome original named tree absent')
                    record['keeper']=_hold_nonhome(p,frame,gen)
            else:
                dropped=p.call('jawa/map_drop',notifyPlayer=False)
                G.need(dropped.get('removedMap',{}).get('mapId')==map_id,'unretained ordinary generation map did not drop its actual identity')
            p.call('jawa/set_current_map',mapId=m['home'])
            if i>=6 and set(ordinary)=={False,True}:break
        G.need(set(ordinary)=={False,True},'actual ordinary seed range did not contain both planted and empty native maps; more actual unused input tiles are needed')
    finally:p.call('jawa/set_current_map',mapId=m['home'])
    m['range_maps']=[dict(name='sweetline.'+str(r['frame']['tile']),mapId=r['frame']['map'],tile=r['frame']['tile'],size=r['frame']['size'],biome=r['frame']['biome']) for r in retained]
    return dict(records=records,retained=retained,ordinary=ordinary)



def _clear_wildlife(p):
    """A retained generated map keeps no factionless animal: a vine reader lifts the global venom hold, and
    wildlife beside native vines on these maps was downed and killed (Steve1 rehearsal 49, 2026-12-13)."""
    out=p.call('jawa/destroy_bulk',filter='factionlessAnimals',dryRun=False)
    G.need(out.get('success') is True and out.get('dryRun') is False and len(out.get('destroyed',[]))==out.get('matchedCount'),'generated map wildlife not cleared')
    return out.get('matchedCount')

def _history(p,tree_id):
    p.call('jawa/select_things',ids=tree_id,action='select',jumpCamera=False)
    gizmos=p.call('rimworld/list_selected_gizmos').get('gizmos',[]);matches=[g for g in gizmos if str(g.get('label') or g.get('defaultLabel') or '').strip()=='History']
    G.need(len(matches)==1,'original native History command absent or ambiguous')
    p.call('rimworld/execute_gizmo',gizmoId=matches[0].get('gizmoId') or matches[0].get('id'))
    try:
        value=_tree(p.native(),tree_id);G.need(value['history_windows'],'native History window did not actually open');return value
    finally:p.call('rimworld/close_window',windowType='Dialog_MessageBox')


def _landmark(session,m,baseline):
    p=_restore(session,m,baseline);arms=[];recordings=[]
    try:
        render_before=p.native();rendered=[]
        for identity in m['graphics']:
            tree=_tree(render_before,identity);graphics=tree['graphics'];trunk=Path(graphics['trunk']).name.removeprefix('RM_SweetlineTrunk');canopy=Path(graphics['canopy']).name.removeprefix('RM_SweetlineCanopy')
            rendered.append(dict(variant=trunk,trunk=trunk,canopy=canopy,tree=identity,cell=tree['cell'],close=False,colony=False))
        G.need({v['variant'] for v in rendered}==set(ECOLOGY.variants()),'actual original graphic cohort did not cover every loaded letter')
        # Captures, never inferred booleans, are supplied by the fresh look.
        for name in ('one','zero','off','master_off','ordinary'):
            maps=[]
            for record in m['generation']['retained']:
                if record['name']!=name:continue
                original=record['frame'];p.call('jawa/set_current_map',mapId=original['map']);p.manifest=m
                if name=='one':G.need(record['generation']['fits_accepted']>0,'native chance-one map exposed no accepted eligible placement in its actual finite search')
                ids={f'tree{i}':t['id'] for i,t in enumerate(record['generation']['trees'])}
                if ids:_originals(p,ids,'sweetline.generated.'+str(original['tile']),m)
                current=p.native();G.need(current['map']==original['map'],'original generated tree map changed');trees=[]
                for tree in record['generation']['trees']:
                    now=_history(p,tree['id']);save='ls_sweet_tree_'+str(original['tile']);p.save(save);p.reload(save);loaded=_tree(p.native(),tree['id'])
                    trees.append(dict(id=tree['id'],name=tree['name'],history=tree['history'],origin='genstep' if record['generation']['native'] else None,growth=tree['growth'],age_years=tree['age_ticks']/TICKS_PER_YEAR,
                        reload_id=loaded['id'],reload_name=loaded['name'],reload_history=loaded['history'],history_gizmo='History' in now['gizmos'],history_opened=bool(now['history_windows'])))
                maps.append(dict(seed=original['generation_seed'],trees=trees,preexisting=record['generation']['preexisting'],fit_sampled=record['generation']['fits_accepted']>0))
                if ids:recordings.append(_finish(p))
            source=next(r['generation']['settings'] for r in m['generation']['retained'] if r['name']==name)
            arms.append(dict(name=name,actor=m['tree'],tick_from=render_before['tick'],tick_to=p.native()['tick'],origin='natural',enabled=source['sweetlineStationsEnabled'],master=source['modEnabled'],chance=source['sweetlineTreeMapChance'],maps=maps,variants=rendered))
        # Mechanical generation checks do not invent a live visual decision.
        bad=[]
        for arm in arms:
            counts=[len(r['trees']) for r in arm['maps']]
            if arm['name']=='one' and (not counts or any(not 1<=n<=2 for n in counts)):bad.append('native chance-one generation did not produce one or two original trees')
            if arm['name'] in ('zero','off','master_off') and any(counts):bad.append('excluded native map generated a named tree')
            if arm['name']=='ordinary' and not(any(counts) and 0 in counts and all(n<=2 for n in counts)):bad.append('ordinary native seed region lacks planted/empty contrast')
            for row in arm['maps']:
                if not row['preexisting']==[]:bad.append('generation had preexisting authored tree')
                for tree in row['trees']:
                    if tree['name']!=tree['reload_name'] or tree['id']!=tree['reload_id'] or tree['history']!=tree['reload_history'] or not tree['history_opened']:bad.append('original native name/History/reload failed')
                    if tree['growth']!=1 or tree['age_years']<ECOLOGY.source_limit('RM_GenStep_SweetlineTrees.cs',r'ancientAgeYears = ([0-9]+)'):bad.append('native landmark was not fully grown and ancient')
                if len({t['name'] for t in row['trees']})!=len(row['trees']):bad.append('original generated names were not unique')
        return bad,dict(arms=arms,records=recordings,rendered_variants=rendered,look_required='native close and colony canopy/trunk captures per original variant'),True
    finally:p.call('jawa/set_current_map',mapId=m['home'])


def _until(p,m,predicate,budget=6000,poll=30):
    for _ in range((budget+poll-1)//poll):
        frame=_run(p,m,min(poll,budget),poll)
        if predicate(frame):return frame
    raise G.Unmeasured('actual native original opportunity absent in declared'+str(budget)+'tick window')


def _scratch(session,m,baseline):
    arms=[];records=[]
    for name in SIX.ARMS['tree_scratch']:
        p=_restore(session,m,baseline);r=m['scratch'][name];roles=dict(actor=r['actor'],worker=r['worker'],tree=r['tree'],post=r['post']);_originals(p,roles,'sweetline.scratch.'+name,m)
        _economy_begin(p,'sweetline.scratch.'+name,[r['actor'],r['tree']],['coat','bank'] if name!='non_shearable' else ['bank'])
        with p.settings(modEnabled=name!='master_off',sweetlineStationsEnabled=name!='station_off',sweetlineScratchingEnabled=name!='off',sweetlineVisitorsEnabled=False,runwayBloomEnabled=False):
            initial=p.native();start=initial['tick'];first=_detail(initial,r['actor']);first_bank=_tree(initial,r['tree'])['bank']
            if name=='roped':
                _release(p,[r['worker']]);_order(p,r['worker'],'RopeRoamerToHitchingPost',targetAId=r['actor'],targetBId=r['post'])
                _until(p,m,lambda f:_detail(f,r['actor']).get('hitching_spot')==r['post']);_pin(p,[r['worker']])
            _release(p,[r['actor']])
            if name in ('wild','tame','pen_inside'):
                _until(p,m,lambda f:any(e.get('kind')=='sweetline_rub' and e.get('actor')==r['actor'] for e in COMMON.edge(p,'Read')['events']),60000,30)
                _pin(p,[r['actor']])
            else:_run(p,m,6000,30)
            elapsed=p.native()['tick']-start
            if elapsed<6000:_run(p,m,6000-elapsed,30)
            economy=_economy_collect(p,'sweetline.scratch.'+name);record=_finish(p);record['economy']=economy;records.append(record)
        final=record['final'];last=_detail(final,r['actor']);rubs=[e for e in E._events(record,'sweetline_rub') if e['actor']==r['actor']];G.need(len(rubs)<=1,'more than one original rub obscures readiness conservation')
        rub=rubs[0] if rubs else None;source=rub['before'] if rub else None;coat_before=source['actor']['coat']['fullness'] if source else (last.get('coat') or {}).get('fullness',0)
        source_tree=source['tree'] if source else _tree(final,r['tree']);after_tree=rub['after_tree'] if rub else source_tree
        share=final['settings']['sweetlineFeltShare'];per_unit=source_tree['per_coat'];credited=after_tree['bank']-source_tree['bank']
        if rub:G.need(isinstance(rub.get('split'),dict),'actual shipped coat split outputs were not captured')
        amount=rub['split']['amount'] if rub else 0;felt=rub['split']['felted'] if rub else 0
        produced=[e for e in economy['events'] if e['kind']=='produce'];items={v['id']:v for v in economy['after']['objects']};wool=(first.get('coat') or {}).get('wool_def','')
        ground=[dict(id=e['id'],source=r['actor'],def_name=items[e['id']]['def'],count=int(e['amount'])) for e in produced if e['id'] in items and items[e['id']]['def']==wool]
        moves=E._pose_rows(record,m,dict(actor=r['actor']));path=[','.join(map(str,row['actor_cell'])) for row in moves] if rub else []
        access=[a for a in last['tree_access'] if a['tree']==r['tree']];G.need(len(access)==1,'native original candidate access absent')
        native_actor=_actor(initial,r['actor']);settings=initial['settings'];grown=[e for e in economy['events'] if e['kind']=='accrue' and e['id']==r['actor']+':coat' and e['amount']>0]
        if rub:G.need(source['native'] is True and source['job']=='RM_ScratchOnSweetline' and source['forced'] is False and grown,'rub lacked actual native DoneToil, native growth or autonomous job')
        arms.append(dict(name=name,actor=r['actor'],tick_from=start,tick_to=final['tick'],origin='natural',enabled=settings['sweetlineScratchingEnabled'],stations=settings['sweetlineStationsEnabled'],master=settings['modEnabled'],
            wild=native_actor['wild'],shearable=first.get('coat') is not None,roped=last['roped'],allowed=access[0]['allowed'],reachable=access[0]['reachable'],ready=settings['sweetlineCoatReady'],
            coat_initial=(first.get('coat') or {}).get('fullness',0),coat_ready=coat_before,coat_after=rub['after']['coat']['fullness'] if rub else (last.get('coat') or {}).get('fullness',0),
            growth_origin='none' if name=='non_shearable' else 'engine_ticks' if grown else 'unread',job=source['job'] if source else '',forced=source['forced'] if source else False,completed=bool(rub),tree=r['tree'],path=path,wool_def=wool,
            amount=amount,share=share,ground=ground,felt=felt,bank_before=source_tree['bank'],bank_after=after_tree['bank'],per_unit=per_unit,cap=source_tree['cap'],pen_observed=name.startswith('pen_') and bool(last.get('pen')),
            staged_partial=m['initial_coats'].get(r['actor']),actual_native_growth=grown,actual_bank_before=first_bank))
        G.need(ECONOMY.evaluate(economy)['outcome']=='PASS','actual coat/bank economy did not reconcile')
    return SIX.offences('tree_scratch',arms),dict(arms=arms,records=records),True


def _comfort(session,m,baseline):
    p=_restore(session,m,baseline);_originals(p,dict(actor=m['worker'],shirt=m['shirt'],pants=m['pants'],felt=m['felt_seat'],cloth=m['cloth_seat']),'sweetline.comfort',m);raw=[]
    def seats():
        p.call('jawa/stat_cache_bust');values={}
        for name in ('felt','cloth'):
            report=p.call('jawa/stat_explain',subject=m[name+'_seat'],stats='Comfort');raw.append(report);rows=report.get('stats',[]);G.need(len(rows)==1 and type(rows[0].get('value')) in (int,float),'native Comfort stat unread');values[name]=rows[0]
        return values['felt']['value']-values['cloth']['value'],values
    def thoughts():
        result=p.call('jawa/pawn_thoughts',pawn=m['worker']);raw.append(result);G.need(isinstance(result.get('thoughts'),list),'native mood-thought collection absent');return sum(t.get('def')=='RM_SweetlineFeltApparel' for t in result['thoughts'])
    with p.settings(modEnabled=True,sweetlineFeltComfortEnabled=True,sweetlineFeltApparelEnabled=True):
        reading=dict(thoughts={0:thoughts()});delta,explanations=seats();offset=E.validation().FELT_OFFSET
        reading.update(seat_delta=delta,felt_explained=('+%.2f'%offset) in explanations['felt']['explanation'],cloth_explained=('+%.2f'%offset) in explanations['cloth']['explanation'])
        _release(p,[m['worker']])
        for i,identity in enumerate((m['shirt'],m['pants']),1):
            _order(p,m['worker'],'Wear',targetAId=identity);_until(p,m,lambda f:identity in {g['id'] for g in _detail(f,m['worker'])['apparel']});reading['thoughts'][i]=thoughts()
        with p.settings(sweetlineFeltComfortEnabled=False):reading['off_furniture']=dict(seat_delta=seats()[0],thoughts_2=thoughts())
        with p.settings(sweetlineFeltApparelEnabled=False):reading['off_apparel']=dict(seat_delta=seats()[0],thoughts_2=thoughts())
        for identity in (m['shirt'],m['pants']):
            _order(p,m['worker'],'RemoveApparel',targetAId=identity);_until(p,m,lambda f:identity not in {g['id'] for g in _detail(f,m['worker'])['apparel']})
        _pin(p,[m['worker']]);reading['thoughts'][0]=thoughts();record=_finish(p)
    return E.validation()._felt_offences(reading,offset),dict(reading=reading,records=[record],native_reports=raw),True


def _near_felt(frame,tree):
    center=_tree(frame,tree)['cell'];definition=_tree(frame,tree)['wool_def']
    return [r for r in _ground(frame,definition) if E._distance(r['cell'],center)<=5]


def haul_arrived(frame,worker,tree,item,target,prior,count):
    if _actor(frame,worker).get('job')=='HaulToCell' or any(r['id']==item for r in _near_felt(frame,tree)):return False
    definition=_tree(frame,tree)['wool_def'];actual=sum(r['count'] for r in _ground(frame,definition) if r['cell']==target)
    return actual>=prior+count


def _clear_near(p,m,tree):
    moved=[]
    for item in _near_felt(p.native(),tree):
        _release(p,[m['worker']]);target=_at(m['rect'],214,214);definition=_tree(p.native(),tree)['wool_def'];prior=sum(r['count'] for r in _ground(p.native(),definition) if r['cell']==target)
        _order(p,m['worker'],'HaulToCell',targetAId=item['id'],targetBX=target[0],targetBZ=target[1],count=item['count'])
        _until(p,m,lambda f,identity=item['id']:haul_arrived(f,m['worker'],tree,identity,target,prior,item['count']))
        moved.append(dict(id=item['id'],count=item['count'],destination=target))
    _pin(p,[m['worker']]);G.need(not _near_felt(p.native(),tree),'prior real felt was not hauled clear of original trunk');return moved


def _harvest(p,m,tree):
    before=p.native();G.need(_tree(before,tree)['harvestable'],'original tree is not genuinely harvestable')
    _release(p,[m['worker']]);_order(p,m['worker'],'Harvest',targetAId=tree)
    _until(p,m,lambda f:any(e.get('kind')=='plant_collected' and e.get('actor')==m['worker'] and e.get('plant')==tree and e.get('job')=='Harvest' and e.get('mode')=='Harvest' and e['tick']>=before['tick'] for e in COMMON.edge(p,'Read')['events']),60000)
    _pin(p,[m['worker']]);return [e for e in COMMON.edge(p,'Read')['events'] if e.get('kind')=='plant_collected' and e.get('plant')==tree and e['tick']>=before['tick']][-1]


def _shed(session,m,baseline):
    arms=[];records=[]
    for name in SIX.ARMS['tree_shed']:
        p=_restore(session,m,baseline);tree=m['sapling'] if name=='sapling' else m['tree'];_originals(p,dict(tree=tree,worker=m['worker']),'sweetline.shed.'+name,m);hauls=[];rows=[];receipt=None
        # Mature an off-control through its actual due callback before disabling.
        # This proves preservation of a real prior lifecycle, never a flag write.
        if name in ('off','master_off'):
            with p.settings(modEnabled=True,sweetlineStationsEnabled=True,sweetlineVisitorsEnabled=False):
                due=_tree(p.native(),tree)['next_wool'];E._clock_only(p,max(p.native()['tick'],due),'clock-only original Sweetline mature deadline; no five-day elapsed-life claim');_run(p,m,2100,30)
                G.need(_tree(p.native(),tree)['ever_mature'],'native off-control never acquired its original mature history');hauls.extend(_clear_near(p,m,tree))
        with p.settings(modEnabled=name!='master_off',sweetlineStationsEnabled=name!='off',sweetlineVisitorsEnabled=False):
            start=p.native()['tick']
            for phase in ('mature','harvested','reloaded'):
                if phase=='harvested' and name!='sapling':receipt=_harvest(p,m,tree)
                if phase=='reloaded':p.save('ls_sweet_shed_prior');p.reload('ls_sweet_shed_prior')
                hauls.extend(_clear_near(p,m,tree));before=p.native();original=_tree(before,tree);due=original['next_wool'];premature=[]
                if due>before['tick']:
                    E._clock_only(p,due-1,'clock-only original Sweetline just-before deadline; subsequent native Long tick decides output')
                    premature=copy.deepcopy(_near_felt(p.native(),tree));E._clock_only(p,due,'clock-only original Sweetline due boundary; no elapsed growth claimed')
                _run(p,m,2100,30);after=p.native();state=_tree(after,tree);outputs=[dict(id=r['id'],source=tree,def_name=r['def'],count=r['count']) for r in _near_felt(after,tree)]
                save='ls_sweet_shed_'+phase;p.save(save);p.reload(save);loaded=_tree(p.native(),tree)
                rows.append(dict(phase=phase,tree=tree,growth=state['growth'],ever_mature=state['ever_mature'],tick=after['tick'],due=due,next_due=state['next_wool'],
                    before=_near_felt(before,tree),after=outputs,premature=premature,bank=state['bank'],harvest_job=receipt['job'] if receipt else '',harvest_completed=bool(receipt),
                    reload_tree=loaded['id'],reload_ever=loaded['ever_mature'],reload_due=loaded['next_wool']))
            end=p.native();record=_finish(p);records.append(record)
            arms.append(dict(name=name,actor=tree,tick_from=start,tick_to=end['tick'],origin='natural',enabled=end['settings']['sweetlineStationsEnabled'],master=end['settings']['modEnabled'],
                scratch_count=sum(e.get('kind')=='sweetline_rub' and e.get('tree')==tree for e in record['native']['events']),rows=rows,actual_prior_harvest=receipt))
    return SIX.offences('tree_shed',arms),dict(arms=arms,records=records,proof_kind='clock-only saved due boundaries plus actual native Long ticks; no elapsed five-day-life claim'),True


def _quantity(row):
    value=row.get('thickness') if row['def']=='Filth_Ash' else row.get('count')
    G.need(type(value) is int and value>=0,'native physical trace quantity unread');return value


def _trace_delta(before,after,definition,tree):
    center=_tree(after,tree)['cell'];old={r['id']:_quantity(r) for r in _ground(before,definition) if E._distance(r['cell'],center)<=5};rows=[]
    for row in _ground(after,definition):
        if E._distance(row['cell'],center)>5:continue
        delta=_quantity(row)-old.get(row['id'],0)
        if delta>0:rows.append(dict(id=row['id'],source=tree,def_name=definition,count=delta))
    return rows


def _trace_warm(p,m,tree):
    # Keep the visit probe separate from a free-shed history update by first
    # observing that real due callback, rather than changing its saved deadline.
    first=_tree(p.native(),tree);visit=first['next_visit'];wool=first['next_wool']
    if wool<=max(p.native()['tick'],visit)+2100:
        E._clock_only(p,max(p.native()['tick'],wool),'clock-only native free shed before isolated visit edge');_run(p,m,2100,30)


def _traces(session,m,baseline):
    arms=[];records=[]
    for name in SIX.ARMS['tree_traces']:
        p=_restore(session,m,baseline);tree=m['sapling'] if name=='sapling' else m['saturated_tree'] if name=='saturated' else m['traces_tree']
        if name=='nonhome':
            record=next(r for r in m['generation']['retained'] if r['name']=='nonhome');p.call('jawa/set_current_map',mapId=record['frame']['map']);tree=record['generation']['trees'][0]['id']
        _originals(p,dict(tree=tree,worker=m['worker']) if name!='nonhome' else dict(tree=tree),'sweetline.traces.'+name,m)
        try:
            with p.settings(modEnabled=True,sweetlineStationsEnabled=True,sweetlineVisitorsEnabled=True):_run(p,m,2100,30);_trace_warm(p,m,tree)
            settings=dict(modEnabled=name!='master_off',sweetlineStationsEnabled=name!='station_off',sweetlineVisitorsEnabled=name!='off')
            with p.settings(**settings):
                active=name in ('camp','pilgrim','saturated');wanted='camp' if name=='camp' else 'pilgrim';before=None;after=None;branch='';entry='';due=None
                # One native week is a declared observation window, not a reroll
                # or a modified branch probability. Actual random results remain.
                start=p.native()['tick'];end_limit=start+7*60000
                while True:
                    _trace_warm(p,m,tree);before=p.native();old=_tree(before,tree);due=old['next_visit']
                    if due>=before['tick']:E._clock_only(p,due,'clock-only original abstract visit due; no elapsed traveller population claimed')
                    _run(p,m,6000 if due<0 else 2100,30);after=p.native();new=_tree(after,tree)
                    camp=new['camps']-old['camps'];pilgrim=new['pilgrims']-old['pilgrims'];G.need(camp in (0,1) and pilgrim in (0,1) and camp+pilgrim<=1,'ambiguous native abstract visit interval')
                    branch='camp' if camp else 'pilgrim' if pilgrim else '';entry=new['history'][-1] if branch else ''
                    if not active or branch==wanted:break
                    G.need(after['tick']<=end_limit,'actual native week exposed no requested visit branch')
                new=_tree(after,tree);old=_tree(before,tree);traces=_trace_delta(before,after,'Filth_Ash' if branch=='camp' else old['token_def'],tree)
                token_count=sum(r['count'] for r in _ground(before,old['token_def']) if E._distance(r['cell'],old['cell'])<=5)
                saved='ls_sweet_visit_'+name;p.save(saved);p.reload(saved);loaded=_tree(p.native(),tree)
                record=_finish(p);records.append(record)
                arms.append(dict(name=name,actor=tree,tick_from=start,tick_to=after['tick'],origin='natural',enabled=after['settings']['sweetlineVisitorsEnabled'],stations=after['settings']['sweetlineStationsEnabled'],master=after['settings']['modEnabled'],
                    home=after['home'],ever_mature=old['ever_mature'],abstract=True,branch=branch,due=due,tick=after['tick'],next_due=new['next_visit'],token_count=token_count,token_cap=old['token_cap'],
                    traces=traces,pawns_before=before['pawns'],pawns_after=after['pawns'],history_before=old['history'],history_after=new['history'],history_entry=entry,
                    visits_before=old['camps']+old['pilgrims'],visits_after=new['camps']+new['pilgrims'],reload_visits=loaded['camps']+loaded['pilgrims'],reload_actor=loaded['id'],reload_due=loaded['next_visit'],reload_history=loaded['history']))
        finally:p.call('jawa/set_current_map',mapId=m['home'])
    return SIX.offences('tree_traces',arms),dict(arms=arms,records=records,proof_kind='clock-only native due edges, real random branches and physical ash/token changes'),True


def _condition(frame,identity,definition,original=None):
    detail=_detail(frame,identity);matches=[d for d in detail['diseases'] if d['def']==definition]
    G.need(len(matches)<=1,'original biological condition ambiguous')
    native=_actor(frame,identity);health=[h for h in native['health'] if h['def']==definition]
    G.need(len(health)==len(matches) and all(h['id']==d['id'] and math.isclose(h['severity'],d['severity'],abs_tol=1e-6) for h,d in zip(health,matches)),'independent native health and disease channels disagree')
    G.need(definition in detail['immunity'],'original disease immunity channel absent')
    if matches:
        G.need(original is None or matches[0]['id']==original,'original disease was replaced');severity=matches[0]['severity'];present=True;condition=matches[0]['id']
    else:severity=0.;present=False;condition=original
    return dict(tick=frame['tick'],severity=severity,immunity=detail['immunity'][definition],present=present),condition


def _healing_marker(frame,identity):return [h for h in _detail(frame,identity)['health'] if h.get('healing') is not None]
def _permanent(frame,identity):return [dict(id=h['id'],def_name=h['def'],severity=h['severity'],part=h['part']) for h in _detail(frame,identity)['health'] if h.get('permanent') or h['def']=='MissingBodyPart']


def _healing(session,m,baseline):
    arms=[];records=[];pulse=int(ECOLOGY.source_limit('Kernel/RM_HealingKernel.cs',r'PulseTicks = ([0-9]+)'));rate=ECOLOGY.source_limit('RM_LeaningScrubMod.cs',r'sweetlineHealingRate = ([0-9.]+)f')
    duration=4*pulse # Three required observed pulses plus the native expiry edge.
    clock_m=dict(m,aliases={}) # Disease bars need native health/job events, not every actor's per-tick position.
    for name in SIX.ARMS['tree_healing']:
        p=_restore(session,m,baseline);healthy=name=='healthy';primary=m['healthy'] if healthy else m['healing'][0]['actor'];roles=dict(actor=primary,tree=m['healthy_tree'] if healthy else m['healing'][0]['tree'])
        cohort=[] if healthy else m['healing']
        for i,row in enumerate(cohort):
            roles.update({'patient'+str(i):row['actor'],'control'+str(i):row['control'],'roper'+str(i):row['roper'],'tree_for_'+row['actor']:row['tree'],'tree_for_'+row['control']:row['tree'],
                'disease_for_'+row['actor']+'_'+row['disease']['def_name']:row['actor'],'disease_for_'+row['control']+'_'+row['disease']['def_name']:row['control']})
        _originals(p,roles,'sweetline.healing.'+name,m)
        with p.settings(modEnabled=True,sweetlineStationsEnabled=True,sweetlineScratchingEnabled=True,sweetlineHealingEnabled=name!='off',sweetlineHealingRate=0. if name=='zero' else rate,
            sweetlineHealingDays=duration/60000,sweetlineVisitorsEnabled=False,runwayBloomEnabled=False):
            first=p.native();start=first['tick'];manifest=_manifest(first);initial={}
            for row in cohort:
                definition=row['disease']['def_name'];initial[row['actor']]=_condition(first,row['actor'],definition);initial[row['control']]=_condition(first,row['control'],definition)
            if name!='unreachable':
                for row in cohort:p.call('jawa/damage',damageDef='Cut',amount=100000,thingId=row['gate'])
                if cohort:p.call('jawa/map_commit')
            if name=='roped':
                row=cohort[0];_release(p,[row['roper']]);_order(p,row['roper'],'RopeRoamerToHitchingPost',targetAId=primary,targetBId=row['post'])
                _until(p,clock_m,lambda f:_detail(f,primary).get('hitching_spot')==row['post']);_pin(p,[row['roper']]);_release(p,[primary])
            elif name=='interrupted':
                _release(p,[primary]);_until(p,clock_m,lambda f:_actor(f,primary)['job']=='RM_ScratchOnSweetline',60000,30)
                p.call('jawa/stop_job',pawnId=primary,mode='endcurrent',jobCondition='InterruptForced');_pin(p,[primary])
            elif name!='no_rub':
                ids=[primary] if healthy or name=='unreachable' else [r['actor'] for r in cohort];_release(p,ids)
            positive=name in ('treated','healthy')
            def rubs():return [e for e in COMMON.edge(p,'Read')['events'] if e.get('kind')=='sweetline_rub']
            if positive:
                expected={primary} if healthy else {r['actor'] for r in cohort}
                _until(p,clock_m,lambda f:any(e['actor']==primary for e in rubs()),60000,30)
            elif name in ('off','zero'):
                _until(p,clock_m,lambda f:any(e['actor']==primary for e in rubs()),60000,30);_pin(p,[r['actor'] for r in cohort])
            # Actual already-attached Refresh edge inside the completed rub.
            live=COMMON.edge(p,'Read');refresh=[e for e in live['events'] if e.get('kind')=='sweetline_healing_refresh' and e.get('actor')==primary and e.get('native') and e['before']['attached']]
            grant_frames=[f for f in p.record['frames'] if _healing_marker(f,primary)]
            if positive:
                G.need(refresh and grant_frames,'actual native grant/attached refresh absent');granted=grant_frames[0];save='ls_sweet_heal_'+name;p.save(save);saved=p.native();p.reload(save);loaded=p.native()
                saved_marker=_healing_marker(saved,primary);loaded_marker=_healing_marker(loaded,primary)
                G.need(len(saved_marker)==len(loaded_marker)==1,'original native healing expired before reload edge')
                _until(p,clock_m,lambda f:expected.issubset({e['actor'] for e in rubs()}),60000,30);_pin(p,list(expected))
            else:saved=loaded=p.native();saved_marker=loaded_marker=[]
            # The same native condition expires; this is actual interval ticking,
            # not a clock assignment or a private remaining-field write.
            needed=max(6000-(p.native()['tick']-start),duration+pulse)
            while needed>0:step=min(6000,needed);_run(p,clock_m,step,30);needed-=step
            after=p.native();record=_finish(p);records.append(record);all_pulses=E._events(record,'sweetline_healing_pulse');normalized=[r for e in all_pulses for r in pulse_rows(e)];conditions=[]
            for row in cohort:
                definition=row['disease']['def_name'];actor_id=row['actor'];control=row['control'];first_state,condition_id=initial[actor_id];control_state,control_id=initial[control]
                states=[_condition(f,actor_id,definition,condition_id)[0] for f in record['frames'] if f['tick']>=start];controls=[_condition(f,control,definition,control_id)[0] for f in record['frames'] if f['tick']>=start]
                # Save/reload emits repeated equal-clock snapshots. Retain the
                # raw frames, then use the final independent state of each tick.
                states=list({r['tick']:r for r in states}.values());controls=list({r['tick']:r for r in controls}.values())
                intermediate=next((r for r in states[1:-1] if r['present'] and r['severity']>0),None);G.need(intermediate is not None,'no independent intermediate clinical state')
                end=states[-1];control_end=controls[-1]
                conditions.append(dict(def_name=definition,family=row['disease']['family'],adapter=row['disease']['adapter'],actor=actor_id,condition=condition_id,control_actor=control,control_condition=control_id,
                    initial=first_state['severity'],mid=intermediate['severity'],final=end['severity'],removed=not end['present'],control_initial=control_state['severity'],control_final=control_end['severity'],immunity_before=first_state['immunity'],immunity_after=end['immunity'],
                    rows=states,control_rows=controls,pulses=[r for r in normalized if r['actor']==actor_id and r['condition']==condition_id]))
            completed=[e for e in E._events(record,'sweetline_rub') if e['actor']==primary];primary_pulses=[e for e in all_pulses if e['actor']==primary];now_marker=_healing_marker(after,primary)
            observation_ticks=[]
            for f in record['frames']:
                if f['tick']>start and (not observation_ticks or f['tick']-observation_ticks[-1]>=pulse):observation_ticks.append(f['tick'])
            previous_permanent=_permanent(first,primary);final_permanent=_permanent(after,primary)
            expiry_edges=[e['tick'] for e in primary_pulses if e['remaining_after']==0]
            if positive:G.need(expiry_edges,'native healing expiry edge was not observed')
            post_expiry=sum(e['tick']>min(expiry_edges) for e in primary_pulses) if expiry_edges else 0
            receipts=[e for e in record['native']['events'] if e.get('kind')=='job_start' and e.get('job') in ('TendPatient','TendEntity','TendAnimal')]
            held=loaded_marker[0] if loaded_marker else {};old=saved_marker[0] if saved_marker else {};ref=refresh[0] if refresh else {}
            arms.append(dict(name=name,actor=primary,tick_from=start,tick_to=after['tick'],origin='natural',enabled=after['settings']['sweetlineHealingEnabled'],rate=after['settings']['sweetlineHealingRate'],
                rub_completed=bool(completed),rub_forced=completed[0]['before']['forced'] if completed else False,grant_origin='completed_rub' if refresh else 'none',
                healing_count=len(saved_marker),readable=bool(saved_marker and saved_marker[0]['healing']['label']),dead=any(_actor(after,r['actor'])['dead'] for r in cohort) if cohort else _actor(after,primary)['dead'],medicine=receipts,
                manifest=manifest,loaded_manifest=_manifest(after),conditions=conditions,pulse_ticks=[e['tick'] for e in primary_pulses],observation_ticks=observation_ticks,reload_actor=primary,
                age_before=old.get('age',0),age_after=held.get('age',0),remaining_before=(old.get('healing') or {}).get('remaining',0),remaining_after=(held.get('healing') or {}).get('remaining',0),
                strength_before=rate if saved_marker else 0,strength_refresh=ref.get('rate',0),count_refresh=ref.get('count',0),refresh_remaining=ref.get('remaining',0),
                expired_count=len(now_marker),post_expiry_change=post_expiry,
                permanent_before=previous_permanent,permanent_after=final_permanent,native_refresh=refresh,refresh_kind='already-attached edge inside same completed native rub'))
    return SIX.offences('tree_healing',arms),dict(arms=arms,records=records),True


def _bank(session,m,baseline):
    arms=[];records=[];default_share=ECOLOGY.source_limit('RM_LeaningScrubMod.cs',r'sweetlineFeltShare = ([0-9.]+)f')
    for name in ECOLOGY.ARMS['tree_bank']:
        p=_restore(session,m,baseline);worker=m['fail_worker'] if name=='failed' else m['worker'];choices=m['bank_challenges'] if name=='failed' else [dict(actor=m['bank_actor'],tree=m['bank_tree'])]
        roles=dict(worker=worker)
        for i,candidate in enumerate(choices):roles.update({'actor'+str(i):candidate['actor'],'tree_for_'+candidate['actor']:candidate['tree']})
        _originals(p,roles,'sweetline.bank.'+name,m);_economy_begin(p,'sweetline.bank.'+name,[v for c in choices for v in (c['actor'],c['tree'])],['coat','bank']);trials=[];chosen=None
        with p.settings(modEnabled=True,sweetlineStationsEnabled=True,sweetlineScratchingEnabled=True,sweetlineFeltShare=0. if name=='zero' else default_share,sweetlineVisitorsEnabled=False,sweetlineHealingEnabled=False):
            start=p.native()['tick']
            for candidate in choices:
                tree=candidate['tree'];animal=candidate['actor'];initial=p.native();bank_initial=_tree(initial,tree)['bank']
                # Bank transactions reuse the existing Stall material chain's
                # real job-driver route. Autonomy is separately decided above.
                _release(p,[animal]);_order(p,animal,'RM_ScratchOnSweetline',targetAId=tree)
                _until(p,m,lambda f:any(e.get('kind')=='sweetline_rub' and e.get('actor')==animal for e in COMMON.edge(p,'Read')['events']))
                _pin(p,[animal]);rub=next(e for e in reversed(COMMON.edge(p,'Read')['events']) if e.get('kind')=='sweetline_rub' and e.get('actor')==animal)
                G.need(rub['before']['native'] is True and rub.get('split') is not None,'native transaction did not complete shipped DoneToil/split')
                if _tree(p.native(),tree)['next_wool']<=p.native()['tick']+60000:
                    E._clock_only(p,max(p.native()['tick'],_tree(p.native(),tree)['next_wool']),'clock-only original free shed before isolated bank transaction');_run(p,m,2100,30)
                _clear_near(p,dict(m,worker=worker),tree)
                before=p.native();prior=_tree(before,tree);bank_before=prior['bank'];saved='ls_sweet_bank_'+name;p.save(saved);p.reload(saved);reload_bank=_tree(p.native(),tree)['bank']
                with p.settings(modEnabled=name!='master_off',sweetlineStationsEnabled=name!='off'):
                    if name=='interrupted':
                        _release(p,[worker]);order=_order(p,worker,'Harvest',targetAId=tree);_run(p,m,30,30)
                        G.need(_actor(p.native(),worker)['job']=='Harvest','original interrupted harvest never began')
                        p.call('jawa/stop_job',pawnId=worker,mode='endcurrent',jobCondition='InterruptForced');_run(p,m,1,1);receipt=None
                    else:receipt=_harvest(p,dict(m,worker=worker),tree)
                    after=p.native();bank_after=_tree(after,tree)['bank'];outputs=_trace_delta(before,after,prior['wool_def'],tree)
                    yields=[e for e in COMMON.edge(p,'Read')['events'] if e.get('kind')=='sweetline_base_yield' and e.get('tree')==tree and e.get('worker')==worker and e['tick']>=before['tick']]
                    total=sum(r['count'] for r in outputs);classification='interrupted' if name=='interrupted' else 'success' if total>0 else 'failed'
                    trial=dict(tree=tree,animal=animal,bank_initial=bank_initial,rub=rub,before=before,after=after,receipt=receipt,native_yields=yields,outputs=outputs,classification=classification,reload_bank=reload_bank);trials.append(trial)
                    if name=='failed' and classification!='failed':continue
                    G.need(classification==('interrupted' if name=='interrupted' else 'failed' if name=='failed' else 'success'),'requested actual harvest outcome not observed')
                    if name=='interrupted':
                        ended=[e for e in COMMON.edge(p,'Read')['events'] if e.get('kind')=='job_end' and e.get('actor')==worker and e.get('job')=='Harvest' and e.get('condition')=='InterruptForced' and e['tick']>=before['tick']]
                        G.need(ended,'original harvest interruption receipt absent')
                    native_base=harvest_base(COMMON.edge(p,'Read')['events'],worker,tree,before['tick'],classification=='success')
                    payouts=[e for e in COMMON.edge(p,'Read')['events'] if e.get('kind')=='sweetline_bank_payout' and e.get('tree')==tree and e['tick']>=before['tick']]
                    if classification=='success':G.need(len(payouts)==1 and payouts[0]['native'] is True,'actual shipped native bank payout absent/ambiguous')
                    else:G.need(not payouts,'failed/interrupted harvest invoked bank payout')
                    paid=payouts[0]['amount'] if payouts else 0
                    G.need(type(paid) is int and paid>=0,'native bank payout was not an actual whole result')
                    remaining_base=native_base;remaining_bank=int(paid);items=[]
                    for output in outputs:
                        base=min(remaining_base,output['count']);bank=output['count']-base;remaining_base-=base;remaining_bank-=bank
                        items.append(dict(id=output['id'],source=tree,base=base,bank=bank))
                    G.need(remaining_base==remaining_bank==0,'physical native outputs do not reconcile exact base roll and bank debit')
                    p.save(saved+'_after');p.reload(saved+'_after');reload_after=_tree(p.native(),tree)['bank']
                    repeat_before=p.native()
                    if name=='repeat':
                        _release(p,[worker]);_order(p,worker,'Harvest',targetAId=tree);_run(p,m,300,30)
                    else:_run(p,m,300,30)
                    _pin(p,[worker]);repeat=p.native();repeat_items=_trace_delta(repeat_before,repeat,prior['wool_def'],tree)
                    elapsed=repeat['tick']-start
                    if elapsed<6000:_run(p,m,6000-elapsed,30)
                    chosen=dict(name=name,actor=tree,tick_from=start,tick_to=p.native()['tick'],origin='natural',enabled=name!='off',master=name!='master_off',
                        bank_initial=bank_initial,bank_before=bank_before,bank_after=bank_after,reload_bank=reload_bank,reload_after=reload_after,
                        rubs=[dict(id='nativeRub:'+str(rub['sequence']),job=rub['before']['job'],completed=True,credit=rub['after_tree']['bank']-rub['before']['tree']['bank'])],
                        harvest=classification,job=receipt['job'] if receipt else 'Harvest',base_yield=native_base,items=items,free_shed=[],repeat_bank=_tree(repeat,tree)['bank'],repeat_items=repeat_items)
                    break
            G.need(chosen is not None,'original low-skill challenge cohort exposed no actual failed harvest')
            economy=_economy_collect(p,'sweetline.bank.'+name);G.need(ECONOMY.evaluate(economy)['outcome']=='PASS','actual bank transaction economy failed reconciliation')
            record=_finish(p);record.update(trials=trials,economy=economy);records.append(record);arms.append(chosen)
    return ECOLOGY.offences('tree_bank',arms),dict(arms=arms,records=records),True


def read(session,staged):
    """Read the retained originals; no scene is reconstructed here."""
    p=Port(session,staged['rect']);baseline='ls_sweetline_original_'+str(staged['map']);p.save(baseline);result={}
    functions=dict(landmark=_landmark,shed=_shed,scratch=_scratch,healing=_healing,traces=_traces,bank=_bank,comfort=_comfort)
    for family,bars in FAMILIES.items():
        evidence={}
        try:
            G.need(not hasattr(session,'_sweet_common_map') and not hasattr(session,'_sweet_economy_map'),'prior native capture has not stopped; no new family may start')
            bad,evidence,look=functions[family](session,staged,baseline);cases=E.evidence_cases(evidence)
            evidence.update(faults=bad,worst=len(bad),limit=0,cases=cases,original_map=staged['map'])
            value='UNMEASURED' if bad and all('UNMEASURED' in b for b in bad) else 'FAIL' if bad else 'CAPTURED' if look else 'PASS'
        except Exception as error:
            # SPLIT_READ: any error of one family (a bridge error included, not only the listed kinds) loses only that
            # family's bars; a fault that poisons the range still ends the scene
            import split_read as SR
            if SR.stops(error):raise
            known=isinstance(error,(G.Unmeasured,E.H.Unmeasured,COMMON.Unmeasured,KeyError,ValueError,TypeError))
            value='UNMEASURED';evidence=dict(why=str(error) if known else type(error).__name__+': '+str(error),worst=None,limit=0,cases=0,original_map=staged['map'])
            if not known:evidence['read_error']=dict(step='sweetline.'+family,why=evidence['why'])
            try:evidence['unfinished_capture']=close_captures(p)
            except Exception as stopped:evidence['stop_fault']=str(stopped)
        finally:
            if hasattr(session,'_sweet_common_map') or hasattr(session,'_sweet_economy_map'):
                try:evidence['closed_captures']=close_captures(p)
                except G.Unmeasured as stopped:
                    value='UNMEASURED';evidence.update(stop_fault=str(stopped),worst=None)
            p.call('jawa/set_current_map',mapId=staged['home'])
        print('Sweetline '+family+' worst='+str(evidence['worst'])+'; limit=0; cases='+str(evidence['cases']),flush=True)
        result.update({bar:dict(value=value,evidence=evidence) for bar in bars})
    return result
