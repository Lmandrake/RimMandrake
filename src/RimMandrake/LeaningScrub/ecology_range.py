"""Native saved ecology station. No scene reconstruction or product proof helper."""
import contextlib
import copy
import json
import math
from pathlib import Path
import subprocess
import sys
HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
import home_growth_observation as G
import home_routes_protocol as H
from home_workload_range import Port as BasePort,validation,_thing
from home_routes_range import _ids
import stall_forms_producer as COMMON
import economy_capture as ECONOMY
import check_ecology as ECOLOGY
import check_thorns as THORNS
import check_six as SIX
import check_edge_evidence as EDGES
import check_rollbug as ROLL

SIZE=(224,224)
DISTURBS=['weather','wind','time']
INTERFERERS=['fire','hostile','downed','error']
READS_NEEDS=True
EDGE='RimMandrake.LeaningScrub.RM_EcologyObservation'
CB='RimMandrake.CreatureBehaviors.RM_CreatureBehaviorsSettings'
STATIONS=dict(shokka=(4,4,52,48),fuzzviper=(60,4,52,48),ribbon=(116,4,104,48),pillow=(4,60,40,40),
 tangle=(48,60,76,40),crust=(128,60,44,40),vissler=(176,60,44,40),surrik=(4,108,104,108),thorn=(116,108,52,108),roll=(176,108,44,108))
# Ordinary-animal controls use kept defs: Cat is cut on the shipped Cherry Picker list; RSW_Lothcat is on the Scrub roster.
KINDS=('RM_Shokka','RM_Fuzzviper','RM_Ribbonwhip','RM_Fuzzrunner','RM_Vissler','RM_Tikkit','RM_Crustweevil','RM_Surrik','RM_Thornhold','RM_Rollbug','Hare','Muffalo','RSW_Lothcat','Colonist')
FAMILIES=dict(shokka=('shokka_ambush','shokka'),fuzzviper=('fuzzviper_ambush','fuzzviper'),ribbon=('ribbonwhip_canopy_route','ribbon_route'),
 pillow=('pillowmoss_wet_spot','pillowmoss'),tangle=('tanglefuzz_den_ecology','tanglefuzz'),crust=('cruststar_grazing_ecology','cruststar'),
 arms=('vissler_finite_arm_regrowth','arm_regrowth'),food=('vissler_arm_food','arm_food'),surrik=('surrik_crustswim','surrik'),
 quill=('thornhold_quills','thornhold_quill'),den=('thornhold_den_stand','thornhold_den'),roll=('rollbug_carrion','rollbug'))
BARS=tuple(bar for bars in FAMILIES.values() for bar in bars)


def native_frame(value,map_id=None):
    G.need(isinstance(value,dict) and value.get('schema')==1 and value.get('source')=='native_ecology','native ecology schema/source unread')
    G.need(value.get('size')==[250,250] and value.get('biome')=='RM_LeaningScrub','ecology needs actual250x250 Scrub')
    G.need(not value.get('install_errors') and value.get('install_errors')==[],'native ecology hook incomplete')
    G.need(value.get('flight_capable')==[],'ecology range contains a flyer; no tick authorized')
    G.need(type(value.get('tick')) is int and type(value.get('map')) is int and value['tick']>=0,'native ecology clock/map unread')
    G.need(map_id is None or value['map']==map_id,'original ecology map changed')
    G.need(isinstance(value.get('objects'),list) and isinstance(value.get('base'),dict),'independent ecology/common object channels absent')
    G.need(value['base'].get('tick')==value['tick'] and value['base'].get('map')==value['map'],'independent ecology/common clock identity differs')
    return value


def static(p,method,argument=''):
    reply=p.call('jawa/static_call',type=EDGE,method=method,args=argument)
    try:value=json.loads(reply['result'])
    except (KeyError,TypeError,ValueError) as error:raise G.Unmeasured('native ecology refused/unread: '+str(reply)) from error
    return native_frame(value) if method=='Snapshot' else value


def detail(frame,identity,absent=False):
    rows=[r for r in frame['objects'] if r.get('id')==identity]
    G.need(len(rows)==1,'original ecology object absent/duplicated: '+identity)
    G.need(absent or not rows[0].get('absent'),'original ecology object disappeared: '+identity)
    return rows[0]


def actor(frame,identity,absent=False):return COMMON.actor(frame['base'],identity,present=not absent)


def graze_faults(event,after):
    fields='actor plant job forced resource_before resource_after amount food_before'.split()
    G.need(all(k in event for k in fields),'native graze channel missing')
    G.need(after.get('id')==event['actor'],'native grazer identity changed')
    bad=[]
    if event['job']!='RM_GrazeCruststar' or event['forced']:bad.append('graze was not the original autonomous graze job')
    if not(event['amount']>0 and math.isclose(event['resource_before']-event['resource_after'],event['amount'],abs_tol=1e-6)):bad.append('lichen debit does not match actual native amount')
    if not after['food']>event['food_before']:bad.append('native graze did not increase original food need')
    return bad


def traffic_faults(event):
    fields='native caller giver actor prey from_cell to hold before_job after_job target forced eligible visible reachable'.split()
    G.need(all(k in event for k in fields),'native crossing channels absent')
    bad=[]
    if not event['native'] or event['caller']!='RM_MapComponent_AmbushTraffic.Moved' or event['giver']!='RM_CompNativeEcology.NotifyTraffic' or event['forced'] or event['after_job']!='PredatorHunt' or event['target']!=event['prey']:bad.append('crossing did not start the exact original autonomous hunt')
    if not all(event[k] is True for k in ('eligible','visible','reachable')):bad.append('crossing lacked actual native prey/perception/reachability exposure')
    if not isinstance(event['hold'],list):return bad+['no actual held niche']
    square=lambda c:sum((a-b)**2 for a,b in zip(c,event['hold']))
    if not(square(event['from_cell'])>4 and square(event['to'])<=4):bad.append('native path transition did not cross the actual two-cell niche boundary')
    return bad


def arm_delta_faults(before,after):
    G.need(all(isinstance(value.get(k),list) for value in (before,after) for k in ('missing','items')),'arm physical census unread')
    lost=set(after['missing'])-set(before['missing']);prior={r['id']:r['count'] for r in before['items']};now={r['id']:r['count'] for r in after['items']}
    count=sum(now.values())-sum(prior.values())
    return [] if count==len(lost) and count in (0,1) else ['actual arm items and original missing wounds do not conserve one-for-one']


class Port(BasePort):
    def native(self):return native_frame(static(self,'Snapshot'))
    def advance(self,ticks,names=None):
        self.native() # This refusal occurs before an original flyer could tick.
        return super().advance(ticks,names)
    @contextlib.contextmanager
    def foreign_settings(self,type_name,**values):
        old={k:self.call('jawa/mod_settings_field',typeName=type_name,action='get',field=k)['value'] for k in values}
        try:
            for k,v in values.items():self.call('jawa/mod_settings_field',typeName=type_name,action='set',field=k,value=str(v))
            yield
        finally:
            for k,v in old.items():self.call('jawa/mod_settings_field',typeName=type_name,action='set',field=k,value=str(v))


def _rect_text(r):return ','.join(map(str,r))
def _at(rect,dx,dz):return [rect[0]+dx,rect[1]+dz]
def _distance(a,b):return math.sqrt(sum((x-y)**2 for x,y in zip(a,b)))
def _cells(p,points):
    value=static(p,'Cells',';'.join(','.join(map(str,c)) for c in points))
    G.need(isinstance(value,list) and [r.get('cell') for r in value]==points,'original native cell facts unread')
    return value

def _stack_op(kind,cell,count):
    # read_paths answers a stack limit as a float (75.0 on Steve1, 2026-12-13); spawn_batch takes only an integer count.
    G.need(isinstance(count,(int,float)) and not isinstance(count,bool) and count>0 and float(count).is_integer(),'loaded native stack count is not a positive whole number: '+repr(count))
    return kind+':'+','.join(map(str,cell))+','+str(int(count))


# Cage centres in the vissler station: six columns, three rows below the fuzz strip (z 18-27) and two above it.
# Steve1's 24-mod Scrub list loads 29 arm-eaters (2026-12-13); three rows held only 18.
EATER_ROWS=(5,10,15,31,36)
def _eater_cells(count):
    G.need(0<count<=len(EATER_ROWS)*6,'actual arm-eater roster (%d) exceeds the %d declared vissler cages'%(count,len(EATER_ROWS)*6))
    return [(5+i%6*6,EATER_ROWS[i//6]) for i in range(count)]


# A runway bloom needs a disturber standing in fuzz. RM_Fuzz needs fertility 0.25; Sand gives 0.1, so the bloom arms
# lie on Soil, a surrik swim terrain that fuzz grows on (Steve1, 2026-12-13: 390 of 390 fuzz cells refused on Sand).
BLOOM_GROUND='Soil'
def _arm_terrain(name,terrains):
    if name in terrains:return name
    if name=='invalid':return 'Concrete'
    if name.startswith('bloom'):
        G.need(BLOOM_GROUND in terrains,'loaded surrik swim terrains lack fuzz-bearing '+BLOOM_GROUND);return BLOOM_GROUND
    return terrains[0]


def _shell(session,name,rect):
    x,z,w,h=rect;cells=sorted({(a,b) for a in range(x,x+w) for b in (z,z+h-1)}|{(a,b) for a in (x,x+w-1) for b in range(z,z+h)})
    session.stage(things={name:dict(thing='Wall',stuff='BlocksGranite',at=cells)})


def stage(session,bay):
    x,z,w,h=bay['rect'];G.need(w>=SIZE[0] and h>=SIZE[1],'ecology needs declared224x224 closed bay')
    p=Port(session,bay['rect']);frame=p.native();prefix=f'ls_ecology_{x}_{z}_'
    result=dict(name=bay['name'],rect=list(bay['rect']),map=frame['map'],parts={},game=session.game,
        published_sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=HERE.parents[2],text=True).strip(),bay_pawns=[])
    def seed(name,cast,plants=(),things=None,terrain=None):
        offset=STATIONS[name];r=[x+offset[0],z+offset[1],offset[2],offset[3]]
        _shell(session,prefix+name+'_shell',r)
        session.stage(terrain={prefix+name+'_soil':dict(terrain='Soil',rect=(r[0]+1,r[1]+1,r[2]-2,r[3]-2))})
        made=session.stage(cast={prefix+name+'_'+role:dict(kind=kind,at=_at(r,*at),faction=faction) for role,(kind,at,faction) in cast.items()},
            things={prefix+name+'_'+role:dict(info,at=_at(r,*info['at'])) for role,info in (things or {}).items()})
        m=dict(name=name,rect=r,ids={role:_ids(made[prefix+name+'_'+role])[0] for role in list(cast)+list(things or {})},aliases={role:prefix+name+'_'+role for role in cast})
        for role,kind,at in plants:
            c=_at(r,*at);p.call('jawa/set_plants',ops=kind+':'+_rect_text(c+[1,1]),growth=1.,density=1.,clearFirst=False)
            m['ids'][role]=_thing(p,kind,c)['id']
        for role,(kind,_,_) in cast.items():
            pid=m['ids'][role]
            for need in ('Food','Rest'):p.call('jawa/pawn_need',pawn=pid,action='need',need=need,level=.05 if role.startswith('hungry') and need=='Food' else 1.)
            result['bay_pawns'].append(pid)
        if cast:p.call('jawa/pen_pin',pawns=','.join(m['ids'][role] for role in cast),includeHumanlike=True,restore=False,ticks=600000) # jawa/pen_pin accepts 1..600000.
        p.call('jawa/set_forbidden',rect=_rect_text(r),forbidden=False)
        result['parts'][name]=m;return m
    for name,kind in [('shokka','RM_Shokka'),('fuzzviper','RM_Fuzzviper')]:
        m=seed(name,dict(actor=(kind,(14,16),'none'),prey=('Hare',(14,27),'none'),bare=(kind,(40,36),'none'),bare_prey=('Hare',(40,44),'none')))
        r=m['rect'];rect=[r[0]+5,r[1]+(14 if name=='shokka' else 16),18,1 if name=='fuzzviper' else 2]
        p.call('jawa/set_plants',ops='RM_Fuzz:'+_rect_text(rect),growth=1.,density=1.,clearFirst=False);m['canopy_rect']=rect
    m=seed('ribbon',dict(actor=('RM_Ribbonwhip',(12,12),'none'),gap_actor=('RM_Ribbonwhip',(12,34),'none'),bare=('RM_Ribbonwhip',(100,44),'none'),prey=('Hare',(80,12),'none'),gap_prey=('Hare',(80,34),'none'),walker=('Colonist',(5,6),'player')))
    r=m['rect'];m['connected']=[r[0]+4,r[1]+7,92,10];m['left']=[r[0]+4,r[1]+29,36,10];m['right']=[r[0]+44,r[1]+29,52,10]
    for rect in (m['connected'],m['left'],m['right']):p.call('jawa/set_plants',ops='RM_Fuzz:'+_rect_text(rect),growth=1.,density=1.,clearFirst=False)
    seed('pillow',dict(worker=('Colonist',(4,4),'player')),[(role,'RM_Pillowmoss',at) for role,at in [('moss',(16,16)),('roof',(25,25))]])
    m=result['parts']['pillow'];c=_at(m['rect'],25,25);p.call('jawa/set_roof_batch',ops='RoofConstructed:'+_rect_text(c+[1,1]));m['moss_cell']=_at(m['rect'],16,16);m['bare_cell']=_at(m['rect'],20,16);m['edge_cell']=_at(m['rect'],17,16)
    m=seed('tangle',{role:(kind,(10+i*20,12),'none') for i,(role,kind) in enumerate([('runner','RM_Fuzzrunner'),('vissler','RM_Vissler'),('tikkit','RM_Tikkit')])},[(role+'_den','RM_Tanglefuzz',(10+i*20,14)) for i,role in enumerate(('runner','vissler','tikkit'))])
    for i,role in enumerate(('runner','vissler','tikkit')):
        food=_at(m['rect'],22+i*20,12);loaded=p.call('jawa/read_paths',of='def:ThingDef/Kibble',path='stackLimit').get('values',[])
        G.need(len(loaded)==1 and loaded[0].get('state')=='ok','native Kibble stack limit unread')
        p.call('jawa/spawn_batch',ops=_stack_op('Kibble',food,loaded[0].get('v')));m['ids'][role+'_food']=_thing(p,'Kibble',food)['id']
    m['ids']['blocked_den']=None
    c=_at(m['rect'],66,30);_shell(session,prefix+'tangle_blocked_candidate',[c[0]-2,c[1]-2,5,5]);p.call('jawa/set_plants',ops='RM_Tanglefuzz:'+_rect_text(c+[1,1]),growth=1.,density=1.,clearFirst=False);m['ids']['blocked_den']=_thing(p,'RM_Tanglefuzz',c)['id']
    seed('crust',dict(hungry_actor=('RM_Crustweevil',(20,20),'none'),blocked=('RM_Crustweevil',(35,35),'none')),
         [(f'lichen{i}','RM_Cruststar',(24+i%3,19+i//3)) for i in range(9)]+[(f'grass{i}','Plant_Grass',(13+i%3,19+i//3)) for i in range(9)])
    m=result['parts']['crust'];_shell(session,prefix+'crust_control_shell',[_at(m['rect'],32,32)[0],_at(m['rect'],32,32)[1],7,7])
    eaters=frame.get('arm_eaters');G.need(isinstance(eaters,list) and eaters,'loaded ground arm-eater roster absent')
    cast=dict(actor=('RM_Vissler',(22,22),'none'),walker=('Colonist',(6,22),'player'))
    cells=_eater_cells(len(eaters))
    for i,row in enumerate(eaters):cast['hungry_eater'+str(i)]=(row['kind'],cells[i],'none')
    m=seed('vissler',cast);m['eaters']=[dict(row,role='hungry_eater'+str(i),id=m['ids']['hungry_eater'+str(i)]) for i,row in enumerate(eaters)]
    for i,row in enumerate(m['eaters']):
        center=_at(m['rect'],*cells[i]);_shell(session,prefix+'arm_food_cage'+str(i),[center[0]-2,center[1]-2,5,5]);row['gate']=_thing(p,'Wall',[center[0]+2,center[1]])['id']
    p.call('jawa/set_plants',ops='RM_Fuzz:'+_rect_text([m['rect'][0]+4,m['rect'][1]+18,36,10]),growth=1.,density=1.,clearFirst=False)
    terrains=ECOLOGY.terrains();cast={};plant=[]
    for i,name in enumerate(ECOLOGY.ARMS['surrik']):
        at=(12+(i%3)*30,12+(i//3)*30)
        if name.startswith('bloom'):cast['walker'+str(i)]=('Colonist',(at[0]+12,at[1]+6),'player')
        cast['swim'+str(i)]=('RM_Surrik',at,'none');cast['prey'+str(i)]=('Hare',(at[0]+12,at[1]),'none')
    cast['walker']=('Colonist',(80,80),'player');m=seed('surrik',cast);m['arms']={}
    for i,name in enumerate(ECOLOGY.ARMS['surrik']):
        c=_at(m['rect'],12+(i%3)*30,12+(i//3)*30);terrain=_arm_terrain(name,terrains)
        rr=[c[0]-8,c[1]-7,26,15];p.call('jawa/set_terrain_batch',ops=terrain+':'+_rect_text(rr),layer='top');m['arms'][name]=dict(actor='swim'+str(i),prey='prey'+str(i),rect=rr,terrain=terrain,walker='walker'+str(i) if name.startswith('bloom') else 'walker')
        if name in terrains:p.call('jawa/pawn_need',pawn=m['ids']['swim'+str(i)],action='need',need='Food',level=.05)
        if name.startswith('bloom'):p.call('jawa/set_plants',ops='RM_Fuzz:'+_rect_text(rr),growth=1.,density=1.,clearFirst=False)
    m=seed('thorn',dict(actor=('RM_Thornhold',(18,20),'none'),boundary=('RM_Thornhold',(22,20),'none'),far=('RM_Thornhold',(22,21),'none'),
        attacker=('Colonist',(19,20),'player'),passer=('Colonist',(18,26),'player'),quill=('RM_Thornhold',(18,60),'none'),
        victim=('Muffalo',(19,60),'none'),ordinary=('RSW_Lothcat',(18,82),'none'),ordinary_victim=('Muffalo',(19,82),'none'),blocked_victim=('Colonist',(25,60),'player')),
        [('den','RM_VenomvineThicket',(16,20)),('blocked_den','RM_VenomvineThicket',(40,20))])
    c=_at(m['rect'],40,20);_shell(session,prefix+'thorn_blocked_den',[c[0]-2,c[1]-2,5,5])
    # Marine armor is cut on the shipped Cherry Picker list; legendary plasteel plate is kept and at least as hard to a quill.
    p.call('jawa/pawn_gear',pawn=m['ids']['blocked_victim'],action='wear',quality='Legendary',stuff='Plasteel',**{'def':'Apparel_PlateArmor'})
    m=seed('roll',dict(hungry_actor=('RM_Rollbug',(12,20),'none'),body=('Colonist',(21,20),'player'),blocked_body=('Colonist',(32,80),'player')))
    _shell(session,prefix+'roll_inaccessible',[_at(m['rect'],29,77)[0],_at(m['rect'],29,77)[1],7,7])
    m['ids']['actor']=m['ids']['hungry_actor'];m['aliases']['actor']=m['aliases'].pop('hungry_actor')
    for role in ('body','blocked_body'):
        pid=m['ids'][role];p.call('jawa/pawn_gear',pawn=pid,action='wear',stuff='Cloth',**{'def':'Apparel_Parka'})
        p.call('jawa/pawn_gear',pawn=pid,action='equip',stuff='Steel',**{'def':'MeleeWeapon_Knife'})
        p.call('jawa/pawn_force_incapacitate',pawn=pid,action='kill')
        rows=p.call('jawa/list_pawns',includeCorpses=True,includeHealth=True,limit=10000).get('pawns',[])
        old=[v for v in rows if v.get('id')==pid];G.need(old and old[0].get('dead'),'original corpse donor did not actually die')
        corpses=p.call('jawa/list_things',defName='Corpse_Human',rect=_rect_text(m['rect']),limit=10000).get('things',[])
        candidates=[c for c in corpses if [c.get('x'),c.get('z')]==[old[0].get('x'),old[0].get('z')]]
        G.need(len(candidates)==1,'actual original corpse identity ambiguous');m['ids'][role+'_corpse']=candidates[0]['id']
        result['bay_pawns'].remove(pid)
    COMMON.edge(p,'Begin',prefix+'corpse_originals,100000,100000;actor='+m['ids']['actor']+',corpse='+m['ids']['body_corpse'])
    original=p.native();body=detail(original,m['ids']['body_corpse']);m['gear']=[r['id'] for r in body['gear']];m['parts']=len(body['inner_parts']);G.need(m['gear'] and m['parts']>0,'actual corpse gear/anatomy census absent');COMMON.edge(p,'Stop')
    p.call('jawa/map_commit');native_frame(p.native(),result['map']);return result


def _roles(m,*names):return {name:m['ids'][name] for name in names}

def _begin(p,m,roles,label):
    p.roles=roles;p.record=dict(label=label,frames=[],tracks=[],phases=p.phases,roles=roles)
    request=label+',100000,100000;'+','.join(role+'='+identity for role,identity in roles.items())
    COMMON.edge(p,'Begin',request);first=p.native();p.record['frames'].append(first)
    if hasattr(p,'manifest'):p.record['loaded_identity']=COMMON.loaded_identity(p,p.manifest,first['base'])
    return p.record


def _run(p,m,ticks,poll=30):
    G.need(type(ticks) is int and 0<ticks<=6000,'ecology phase must use at most6000 real ticks')
    aliases={identity:alias for role,alias in m.get('aliases',{}).items() for identity in [m['ids'][role]]}
    names={}
    for role,identity in p.roles.items():
        if identity in aliases:
            names[role+'.x']=('thing:'+identity,'Position.x');names[role+'.z']=('thing:'+identity,'Position.z');names[aliases[identity]+'.job']=None
    remaining=ticks
    while remaining:
        step=min(poll,remaining);remaining-=step
        frames=p.advance(step,names) if names else p.advance(step)
        if frames:p.record['tracks'].extend(frames)
        p.record['frames'].append(p.native())
    return p.record['frames'][-1]


def _finish(p):
    p.record['final']=p.native();p.record['native']=COMMON.edge(p,'Stop')
    G.need(p.record['native']['active'] is False,'native ecology recorder not stopped')
    if hasattr(p,'manifest'):COMMON.require_same_identity(p.record['loaded_identity'],COMMON.loaded_identity(p,p.manifest,p.record['final']['base']))
    return p.record


def _events(record,kind):
    return [dict(event.get('data') or {},tick=event['tick'],kind=kind) if 'data' in event else event for event in record['native']['events'] if event.get('kind')==kind]


def _order(p,pawn,job,**target):
    reply=p.call('jawa/ordered_job',pawnId=pawn,jobDef=job,waitTicks=0,**target)
    G.need(reply.get('accepted') is True,'native original job refused: '+job);return reply


def _release(p,ids):p.call('jawa/pen_release',pawns=','.join(ids),includeHumanlike=True)

def _pin(p,ids):p.call('jawa/pen_pin',pawns=','.join(ids),includeHumanlike=True,restore=False,ticks=600000) # jawa/pen_pin accepts 1..600000.


def _branch(session,whole,family,baseline):
    name='vissler' if family in ('arms','food') else 'thorn' if family in ('quill','den') else family
    m=whole['parts'][name];p=Port(session,m['rect']);p.manifest=whole;p.reload(baseline);p.phases=[]
    G.need(p.native()['map']==whole['map'],'original ecology map changed after reload');return p,m


def _pose_rows(record,m,roles):
    result=[];byid={m['ids'][r]:a for r,a in m.get('aliases',{}).items()}
    for frame in record['tracks']:
        row=dict(tick=frame['tick'])
        for role,id_ in roles.items():
            if role+'.x' in frame['values']:
                row[role+'_cell']=[frame['values'][role+'.x'],frame['values'][role+'.z']]
                row[role+'_job']=frame['values'].get(byid.get(id_,'')+'.job')
        result.append(row)
    return result


def _ambush(session,whole,family,baseline):
    arms=[];records=[]
    regimes=EDGES.ARMS['shokka'] if family=='shokka' else ('crossing','no_cover')
    for regime in regimes:
        p,m=_branch(session,whole,family,baseline);role='bare' if regime=='no_cover' else 'actor';prey='bare_prey' if regime=='no_cover' else 'prey';ids=_roles(m,role,prey)
        # Stable role names are identifiers in the observer, not invented jobs.
        roles=dict(actor=ids[role],prey=ids[prey]);_begin(p,m,roles,family+'.'+regime)
        with p.settings(modEnabled=True,shokkaAmbushEnabled=True,fuzzviperAmbushEnabled=True,runwayBloomEnabled=False,stallHuntEnabled=False):
            _release(p,[roles['actor']]);_run(p,m,3000,300)
            held=p.native();state=detail(held,roles['actor'])['ecology'];hold=state['hold']
            if regime!='no_cover':G.need(isinstance(hold,list) and actor(held,roles['actor'])['x']==hold[0] and actor(held,roles['actor'])['z']==hold[1],'original predator never settled in a real niche')
            else:hold=detail(held,roles['actor'])['cell']
            start_tick=held['tick'];start_index=len(p.record['tracks']);_run(p,m,1,1)
            target=[hold[0],hold[1]-8] if regime!='off_edge' else [hold[0]+8,hold[1]-8]
            _release(p,[roles['prey']]);_order(p,roles['prey'],'Goto',targetAX=target[0],targetAZ=target[1]);_run(p,m,5999,30)
        record=_finish(p);records.append(record)
        traffic=[e for e in _events(record,'ecology_traffic') if e['actor']==roles['actor'] and e['prey']==roles['prey'] and e.get('after_job_id')!=e.get('before_job_id') and e.get('after_job')=='PredatorHunt']
        rows=_pose_rows(dict(record,tracks=record['tracks'][start_index:]),m,roles)
        G.need(rows,'independent original predator/prey path stream absent')
        normalized=[dict(tick=start_tick,predator_cell=detail(held,roles['actor'])['cell'],prey_cell=detail(held,roles['prey'])['cell'],job=actor(held,roles['actor']).get('job') or 'null')]+[dict(tick=r['tick'],predator_cell=r['actor_cell'],prey_cell=r['prey_cell'],job=(r['actor_job'] or 'null').split('#')[0]) for r in rows]
        first=traffic[0] if traffic else None
        cross=first['tick'] if first else min(rows,key=lambda r:_distance(r['prey_cell'],target))['tick']
        crossing=first['to'] if first else next(r['prey_cell'] for r in rows if r['tick']==cross)
        actual_cover=_cells(p,[hold]+[[hold[0]+a,hold[1]+b] for a,b in ((0,1),(1,0),(0,-1),(-1,0))])
        jobs=[dict(actor=e['actor'],target=e['target'],job=e['after_job'],forced=e['forced'],giver=e['giver'],caller=e['caller'],native=e['native'],tick=e['tick'],hold=e['hold'],from_cell=e['from_cell'],to=e['to']) for e in traffic]
        damage=[dict(pawn=e['target'],source=e['source'],amount=e['amount'],tick=e['tick']) for e in _events(record,'damage') if e.get('source')==roles['actor'] and e.get('target')==roles['prey'] and e.get('amount',0)>0]
        arms.append(dict(name=regime,predator=roles['actor'],prey=roles['prey'],edge=hold,crossing=crossing,cover=any(v['canopy'] for v in actual_cover),
            crossing_tick=cross,observation_ticks=6000,rows=normalized,jobs=jobs,damage=damage,native_traffic=traffic,physical_cover=actual_cover))
    if family=='shokka':bad=EDGES.offences('shokka',arms)
    else:
        wall,bare=arms;cells=_cells(p,[[m['canopy_rect'][0]+i,m['canopy_rect'][1]] for i in range(m['canopy_rect'][2])]);walls=[tuple(v['cell']) for v in cells if v['canopy']]
        def samples(arm):return [dict(pos=tuple(r['predator_cell']),job=r['job'],prey_hit=any(d['tick']<=r['tick'] for d in arm['damage'])) for r in arm['rows']]
        bad=validation()._viper_offences(samples(wall),samples(bare),walls)
    for arm in arms:
        if arm['name']=='crossing':
            if not arm['native_traffic']:bad.append('no actual native crossing-triggered hunt')
            for e in arm['native_traffic']:bad.extend(traffic_faults(e))
        elif arm['native_traffic']:bad.append('negative niche control triggered an ambush')
    return bad,dict(arms=arms,records=records),True


def _pillow(session,whole,baseline):
    p,m=_branch(session,whole,'pillow',baseline);roles=m['ids'];_begin(p,m,roles,'pillow');readings={};frames=[]
    def sample(weather):
        p.call('jawa/weather_set',weather=weather,lockWeather=True);_run(p,m,6000,300)
        value=_cells(p,[m['moss_cell'],m['bare_cell'],m['edge_cell'],_at(m['rect'],25,25)]);frames.append(value);return [float(r['wet']) for r in value]
    with p.settings(modEnabled=True,pillowmossCondensationEnabled=True):
        fog=sample('RM_ScrubWindFog');readings['fog']=tuple(fog[:2]);readings['edge']=fog[2]
        dry=sample('Clear');readings['dry']=dry[0]
        again=sample('RM_ScrubWindFog')
        _order(p,m['ids']['worker'],'CutPlant',targetAId=m['ids']['moss'])
        for _ in range(20):
            _run(p,m,300,30)
            if detail(p.native(),m['ids']['moss'],absent=True).get('absent'):break
        else:raise G.Unmeasured('original worker did not physically remove moss')
        after=sample('Clear');readings['removed']=(again[0],after[0]);readings['ctl']=dict(clear=dry[3])
    record=_finish(p)
    # Master and feature controls use the exact original saved moss, not a new patch.
    controls=[]
    for name,settings in [('off',dict(modEnabled=False)),('feature_off',dict(pillowmossCondensationEnabled=False))]:
        p,m=_branch(session,whole,'pillow',baseline);_begin(p,m,m['ids'],'pillow.'+name)
        with p.settings(**settings):p.call('jawa/weather_set',weather='RM_ScrubWindFog',lockWeather=True);_run(p,m,6000,300);wet=_cells(p,[m['moss_cell']])[0]['wet']
        controls.append(_finish(p));readings['ctl'][name]=float(wet)
    bad=validation()._pillow_offences(readings)
    if any(frame[3]['wet'] for frame in frames):bad.append('roofed moss condensed exposed-ground fog')
    return bad,dict(readings=readings,physical=frames,record=record,controls=controls),False


def _crust(session,whole,baseline):
    records=[];bad=[];graze=None
    for control in (True,False):
        p,m=_branch(session,whole,'crust',baseline);roles=m['ids'];_begin(p,m,roles,'crust.'+str(control))
        with p.settings(modEnabled=True,cruststarGrazingEnabled=True):
            _release(p,[m['ids']['blocked' if control else 'hungry_actor']]);_run(p,m,6000,30)
            frame=p.native()
        record=_finish(p);records.append(record);events=_events(record,'ecology_graze')
        if control:
            if events:bad.append('walled original grazer debited unreachable lichen')
        else:
            events=[e for e in events if e['actor']==m['ids']['hungry_actor']]
            G.need(events,'no completed autonomous native lichen graze')
            for event in events:
                # The callback debits before its caller adds nutrition. The next
                # independent native frame observes the committed food change.
                later=next((f for f in record['frames'] if f['tick']>event['tick']),record['final'])
                bad.extend(graze_faults(event,actor(later,event['actor'])))
            graze=events[-1];_pin(p,[m['ids']['hungry_actor']]);_begin(p,m,roles,'crust.recovery')
            before=detail(p.native(),graze['plant'])['plant_ecology']['resource'];_run(p,m,6000,300);after=detail(p.native(),graze['plant'])['plant_ecology']['resource'];recovery=_finish(p);records.append(recovery)
            if not after>before:bad.append('actual debited lichen did not recover')
    return bad,dict(records=records,grazes=graze),False


def _tangle(session,whole,baseline):
    arms=[];records=[]
    expected=list(SIX.ARMS['tanglefuzz'][:3])
    for regime in SIX.ARMS['tanglefuzz']:
        p,m=_branch(session,whole,'tangle',baseline);role={'RM_Fuzzrunner':'runner','RM_Vissler':'vissler','RM_Tikkit':'tikkit'}.get(regime,'runner');pid=m['ids'][role]
        den_ids={r:id_ for r,id_ in m['ids'].items() if r.endswith('_den')};roles=dict(actor=pid,**den_ids)
        _begin(p,m,roles,'tangle.'+regime)
        with p.settings(modEnabled=True,tanglefuzzDenEnabled=regime!='off',runwayBloomEnabled=False):
            if regime in ('absent','unreachable'):
                for key,identity in den_ids.items():
                    if regime=='unreachable' and key=='blocked_den':continue
                    p.call('jawa/damage',damageDef='Cut',amount=100000,thingId=identity)
            _run(p,m,3000,300);_release(p,[pid]);_run(p,m,3000,30)
            first=p.native();anchor=detail(first,pid)['ecology']['anchor'];loaded=first['tangle_adapters']
            G.need(set(loaded)==set(expected),'actual loaded Tanglefuzz adapter roster differs')
            candidates=detail(first,pid).get('den_candidates',[])
            if regime=='unreachable':G.need(candidates and not any(c['reachable'] for c in candidates),'original closed Tanglefuzz candidate is not actually unreachable')
            if regime=='absent':G.need(not candidates,'absent control still contains original candidate')
            saved='ls_tangle_'+regime;p.save(saved);p.reload(saved);reload_frame=p.native();reload_anchor=detail(reload_frame,pid)['ecology']['anchor']
            # The original animal's hunger is an explicit scene input. Its real
            # food job, departure and homeward return remain native outcomes.
            p.call('jawa/pawn_need',pawn=pid,action='need',need='Food',level=.05)
            for _ in range(4):_run(p,m,6000,30)
            final=p.native();record=_finish(p);records.append(record);rows=[]
            for frame in record['frames']:
                if frame['tick']<first['tick']:continue
                obj=detail(frame,pid);a=actor(frame,pid)
                at_home=bool(anchor and not detail(frame,anchor,absent=True).get('absent') and _distance(obj['cell'],detail(frame,anchor)['cell'])<=obj['home_radius'])
                rows.append(dict(tick=frame['tick'],actor=pid,job=a['job'] or 'null',forced=a['forced'],anchor=obj['ecology']['anchor'],at_anchor=at_home))
            # Retain all rows; choose a real three-point ordinary-job witness
            # only where the unchanged checker needs that compact ordering.
            compact=rows
            if anchor:
                witness=next(((a,b,c) for ai,a in enumerate(rows) if a['at_anchor'] and not a['forced'] for bi,b in enumerate(rows[ai+1:],ai+1) if not b['at_anchor'] and not b['forced'] and b['job']!=a['job'] for c in rows[bi+1:] if c['at_anchor'] and not c['forced'] and c['job']==a['job']),None)
                G.need(witness,'native ordinary den residence/leave/return cycle not observed');compact=list(witness)
            removed=None;binding=detail(final,pid)['ecology']['anchor'];returned=False
            if anchor:
                old_cell=detail(final,anchor)['cell'];p.call('jawa/damage',damageDef='Cut',amount=100000,thingId=anchor)
                _begin(p,m,dict(actor=pid),'tangle.lost');_run(p,m,6000,300);binding=detail(p.native(),pid)['ecology']['anchor'];loss=_finish(p);records.append(loss);removed=anchor
                returned=any(e.get('home')==old_cell and e.get('job') is not None for e in _events(loss,'ecology_home_job'))
            arms.append(dict(name=regime,actor=pid,tick_from=first['tick'],tick_to=final['tick'],origin='natural',enabled=regime!='off',reachable=regime!='unreachable',anchor_exists=regime!='absent',species=regime if regime in expected else expected[0],
                adapters=loaded,loaded_adapters=loaded,rows=compact,saved_anchor=anchor,reload_anchor=reload_anchor,reload_actor=pid,removed_anchor=removed,binding_after=binding,return_after_removal=returned))
    return SIX.offences('tanglefuzz',arms),dict(arms=arms,records=records),True


def _ribbon(session,whole,baseline):
    records=[];readings={};physical=[]
    for regime in ('ordinary','hunt','gap','bloom'):
        p,m=_branch(session,whole,'ribbon',baseline);a='gap_actor' if regime=='gap' else 'actor';prey='gap_prey' if regime=='gap' else 'prey'
        roles=dict(actor=m['ids'][a],prey=m['ids'][prey],walker=m['ids']['walker'],bare=m['ids']['bare']);_begin(p,m,roles,'ribbon.'+regime)
        with p.settings(modEnabled=True,ribbonCanopyEnabled=True,rippleEnabled=True,runwayBloomEnabled=regime=='bloom'):
            p.call('jawa/weather_set',weather='RM_Gale',lockWeather=True);_run(p,m,60,30)
            if regime in ('hunt','gap'):p.call('jawa/pawn_need',pawn=roles['actor'],action='need',need='Food',level=.05)
            _release(p,[roles['actor']])
            if regime=='bloom':
                center=detail(p.native(),roles['actor'])['cell'];_release(p,[roles['walker']]);_order(p,roles['walker'],'Goto',targetAX=center[0]+8,targetAZ=center[1])
            _run(p,m,6000,30)
        record=_finish(p);records.append(record);rows=_pose_rows(record,m,dict(actor=roles['actor']))
        points=sorted({tuple(row['actor_cell']) for row in rows});facts=_cells(p,[list(v) for v in points]);lookup={tuple(f['cell']):f for f in facts};physical.append(facts)
        bare=sum(not lookup[tuple(r['actor_cell'])]['canopy'] for r in rows)
        starts=[e for e in _events(record,'job_start') if e.get('actor')==roles['actor'] and e.get('job')=='PredatorHunt' and e.get('target')==roles['prey'] and not e.get('forced')]
        if regime=='ordinary':readings['ordinary']=(len(rows),bare)
        elif regime=='hunt':readings['hunt']=(bool(starts),bare)
        elif regime=='gap':
            right=m['right'];crossed=any(right[0]<=r['actor_cell'][0]<right[0]+right[2] and right[1]<=r['actor_cell'][1]<right[1]+right[3] for r in rows)
            readings['gap']=(bare,crossed);readings['readable']='canopy' in detail(record['final'],roles['actor'])['inspect'].lower()
            pairs=[v for v in record['final']['base']['pairs'] if v['actor']==roles['actor'] and v['prey']==roles['prey']]
            G.need(len(pairs)==1 and not pairs[0]['reachable'],'original canopy gap never blocked actual engine reachability')
        else:
            samples=[detail(f,roles['actor'])['bloom'] for f in record['frames']]
            sway=sum(v is not None and v['sway_until']>=f['tick'] and any(abs(x)>0 for x in v['jitter']) for v,f in zip(samples,record['frames']))
            fled=any(e.get('actor')==roles['actor'] and e.get('job') in ('Flee','FleeAndCower') for e in _events(record,'job_start'))
            readings['sway']=(sway,fled)
            readings['hidden']=(any(detail(f,roles['actor'])['ripple_hidden'] for f in record['frames']),any(detail(f,roles['bare'])['ripple_hidden'] for f in record['frames']))
            answers=[e for e in _events(record,'ecology_bloom_answer') if e['actor']==roles['actor'] and e['native']]
            G.need(answers,'no original moving-ground bloom answered the ribbon')
    bad=validation()._ribbon_offences(readings)
    if not readings['hunt'][0]:bad.append('connected original ribbon never started autonomous hunt')
    return bad,dict(readings=readings,records=records,physical=physical),True


def _arm_physical(frame,pid):
    d=detail(frame,pid);part=d['ecology']['shed_part'];parts={p['index'] for p in d['parts'] if p['def']==part}
    G.need(len(parts)==6,'loaded Vissler anatomy does not contain six actual shed parts')
    wounds=[h['id'] for h in actor(frame,pid)['health'] if h['def']=='MissingBodyPart' and h['part'] in parts]
    return dict(missing=wounds,items=frame['items'],part_indices=sorted(parts))


def _disturb_original(p,m):
    #1250 is the shipped RM_CoatKernel.CooldownTicks;1300 is the existing
    #scene's declared spacing. All observations follow real bounded ticks.
    _run(p,m,1300,100);a=detail(p.native(),m['ids']['actor'])['cell'];r=m['rect']
    from scene_names import _cell
    walker=actor(p.native(),m['ids']['walker']);wx=walker['x']
    goal=[min(r[0]+r[2]-3,a[0]+8) if wx<=a[0] else max(r[0]+2,a[0]-8),a[1]]
    _release(p,[m['ids']['walker']]);_order(p,m['ids']['walker'],'Goto',targetAX=goal[0],targetAZ=goal[1]);_run(p,m,480,30)


def _clock_only(p,ticks,why):
    before=p.native();G.need(ticks>=before['tick'],'native edge probe must never move its active clock backwards')
    reply=p.call('jawa/time_set_ticks',ticks=ticks,timeException=True,why=why)
    after=p.native();G.need(reply.get('ticksGameAfter')==ticks and after['tick']==ticks,'declared native clock edge did not read back')
    p.record.setdefault('clock_only',[]).append(dict(before=before['tick'],after=after['tick'],simulated=False,reading=reply,why=why))


def _arms(session,whole,baseline):
    controls=[];bad=[]
    for field in ('runwayBloomEnabled','visslerRegrowthEnabled'):
        p,m=_branch(session,whole,'arms',baseline);_begin(p,m,_roles(m,'actor','walker'),'arms.off.'+field);before=_arm_physical(p.native(),m['ids']['actor'])
        with p.settings(modEnabled=True,**{field:False}):_disturb_original(p,m)
        after=_arm_physical(p.native(),m['ids']['actor']);control=_finish(p);controls.append(control)
        if before!=after:bad.append(field+' off produced arm loss or bait')
    p,m=_branch(session,whole,'arms',baseline);roles=_roles(m,'actor','walker');_begin(p,m,roles,'arms.finite')
    ECONOMY.begin(p.call,'arms.finite',100000,100000,[roles['actor']],['arms']);trail=[]
    with p.settings(modEnabled=True,runwayBloomEnabled=True,visslerRegrowthEnabled=True):
        before=_arm_physical(p.native(),roles['actor']);G.need(not before['missing'],'original Vissler was not anatomically whole')
        # Existing finite-arm scene bound:2*the six physical parts+4 native
        #disturbances. A missing opportunity refuses, never fabricates a loss.
        for _ in range(2*6+4):
            first=_arm_physical(p.native(),roles['actor']);_disturb_original(p,m);last=_arm_physical(p.native(),roles['actor']);bad.extend(arm_delta_faults(first,last));trail.append(dict(before=first,after=last))
            if len(last['missing'])==6:break
        else:raise G.Unmeasured('native disturbances did not exhaust six actual arms in the existing declared window')
        for _ in range(2):
            first=_arm_physical(p.native(),roles['actor']);_disturb_original(p,m);last=_arm_physical(p.native(),roles['actor']);bad.extend(arm_delta_faults(first,last))
            if first!=last:bad.append('exhausted original Vissler produced further bait')
        save='ls_ecology_arms_missing';p.save(save);physical=_arm_physical(p.native(),roles['actor']);p.reload(save)
        if _arm_physical(p.native(),roles['actor'])!=physical:bad.append('original wounds/items changed on reload')
        raw=ECONOMY.read(p.call,'Read');objects=raw['after']['objects'];timers=[o for o in objects if o.get('family')=='arms' and o.get('id','').startswith(roles['actor']+':')]
        G.need(len(timers)==6 and all(type(o.get('due')) is int for o in timers),'shared economy did not expose six original season timers')
        first_due=min(o['due'] for o in timers);last_due=max(o['due'] for o in timers)
        _clock_only(p,first_due-61,'Vissler original saved season timer: clock-only before boundary; no elapsed-season claim')
        _run(p,m,60,30)
        if len(_arm_physical(p.native(),roles['actor'])['missing'])!=6:bad.append('an original arm regrew before its native due boundary')
        _clock_only(p,last_due,'Vissler original saved season timer: clock-only after last boundary; no elapsed-season claim');_run(p,m,60,30)
        regrown=_arm_physical(p.native(),roles['actor'])
        if regrown['missing']:bad.append('original missing parts failed native regrowth at saved due edges')
        for _ in range(2*6+4):
            prior=_arm_physical(p.native(),roles['actor']);_disturb_original(p,m);reshed=_arm_physical(p.native(),roles['actor']);bad.extend(arm_delta_faults(prior,reshed))
            if reshed['missing']:break
        else:raise G.Unmeasured('regrown original Vissler had no native random shed opportunity in the declared window')
    economy=ECONOMY.collect(p.call,'arms.finite');reading=ECONOMY.evaluate(economy);G.need(reading['outcome']=='PASS','shared original arm economy failed reconciliation: '+str(reading))
    record=_finish(p);return bad,dict(record=record,economy=economy,controls=controls,trail=trail,proof_kind='clock-only native saved-timer edge; not15elapsed days'),False


def _arm_food(session,whole,baseline):
    bad=[];records=[]
    for enabled in (True,False):
        for eater in whole['parts']['vissler']['eaters']:
            p,m=_branch(session,whole,'food',baseline);roles=dict(actor=m['ids']['actor'],walker=m['ids']['walker'],eater=eater['id']);_begin(p,m,roles,'armfood.'+str(enabled)+'.'+eater['kind'])
            ECONOMY.begin(p.call,p.record['label'],100000,100000,[roles['actor'],roles['eater']],['arms'])
            with p.settings(modEnabled=True,runwayBloomEnabled=True,visslerRegrowthEnabled=True,visslerArmFoodEnabled=enabled,shokkaAmbushEnabled=False,fuzzviperAmbushEnabled=False):
                for _ in range(2*6+4):
                    _disturb_original(p,m)
                    if p.native()['items']:break
                else:raise G.Unmeasured('no actual original shed arm for food comparison')
                _pin(p,[roles['actor'],roles['walker']]);p.call('jawa/damage',damageDef='Cut',amount=100000,thingId=eater['gate']);first=p.native();arm_ids={v['id'] for v in first['items']};food_before=actor(first,roles['eater'])['food'];_release(p,[roles['eater']])
                for _ in range(20):
                    _run(p,m,300,30);frame=p.native();current=actor(frame,roles['eater'])
                    if current['food']>food_before:break
                econ=ECONOMY.collect(p.call,p.record['label']);record=_finish(p);record['economy']=econ;records.append(record)
            jobs=[e for e in _events(record,'job_start') if e.get('actor')==roles['eater'] and e.get('job')=='Ingest' and e.get('target') in arm_ids and not e.get('forced')]
            consumed=[e for e in econ['events'] if e.get('kind')=='consume' and e.get('id') in arm_ids]
            if enabled:
                if not jobs or not consumed or not actor(record['final'],roles['eater'])['food']>food_before:bad.append('original '+eater['kind']+' did not actually eat shed bait through its native food job')
            elif jobs or consumed:bad.append('arm-food off still fed original '+eater['kind'])
            if ECONOMY.evaluate(econ)['outcome']!='PASS':bad.append('original arm-food economy did not conserve physical resources')
    return bad,dict(records=records,loaded_eaters=whole['parts']['vissler']['eaters']),False


def bloom_edge(answers,pid):
    G.need(len(answers)==1,'exactly one original native Bloom answer is required')
    edge=answers[0];G.need(edge.get('actor')==pid and edge.get('native') is True,'native Bloom source/original actor differs')
    before=edge['prior']['before'];after=edge['after'];swim=after['swim']
    G.need(before['cell']==after['cell'],'Bloom edge changed original position inside its response')
    return dict(tick=edge['tick'],cell=after['cell'],actor=pid,source='RM_RunwayBloom',natural=edge['native'],
        before_submerged=before['swim']['submerged'],after_submerged=swim['submerged'],surfaced_ticks=swim['surfaced_ticks'],surface_until=swim['surface_until'])


def _surrik(session,whole,baseline):
    arms=[];records=[]
    for name in ECOLOGY.ARMS['surrik']:
        p,m=_branch(session,whole,'surrik',baseline);regime=m['arms'][name];pid=m['ids'][regime['actor']];prey=m['ids'][regime['prey']];roles=dict(actor=pid,prey=prey,walker=m['ids'][regime['walker']]);_begin(p,m,roles,'surrik.'+name)
        with p.settings(modEnabled=True,rippleEnabled=True,runwayBloomEnabled=name.startswith('bloom')):
            with p.foreign_settings(CB,sandSwimEnabled=name!='off'):
                _run(p,m,60,30)
                if name=='bloom_up':
                    prior=p.native();G.need(detail(prior,pid)['swim']['submerged'],'native bloom-up control needs actual initial swimmer')
                    p.call('jawa/damage',damageDef='Scratch',amount=1,thingId=pid,instigatorId=roles['walker'])
                    G.need(not detail(p.native(),pid)['swim']['submerged'],'actual external native hit did not surface original control')
                initial=p.native();start=initial['tick'];initial_index=len(p.record['tracks']);holes_before=initial['holes']
                _release(p,[pid])
                if name.startswith('bloom'):
                    at=detail(initial,pid)['cell'];_release(p,[roles['walker']]);_order(p,roles['walker'],'Goto',targetAX=at[0]+6,targetAZ=at[1]-6)
                elif name in ('off','invalid'):
                    at=detail(initial,pid)['cell'];_order(p,pid,'Goto',targetAX=at[0]+6,targetAZ=at[1])
                _run(p,m,6000,30)
            record=_finish(p);records.append(record);changes=[e for e in _events(record,'ecology_swim') if e['actor']==pid and e['tick']>=start]
            native_rows=_pose_rows(dict(record,tracks=record['tracks'][initial_index:]),m,dict(actor=pid));state=detail(initial,pid)['swim']['submerged'];change_at={e['tick']:e for e in changes};rows=[]
            initial_actor=actor(initial,pid);rows.append(dict(tick=start,cell=[initial_actor['x'],initial_actor['z']],submerged=state,ripple_hidden=detail(initial,pid)['ripple_hidden']))
            ripple={f['tick']:detail(f,pid)['ripple_hidden'] for f in record['frames'] if f['tick']>=start};last_ripple=rows[0]['ripple_hidden']
            for row in native_rows:
                if row['tick'] in change_at:state=change_at[row['tick']]['after']
                if row['tick'] in ripple:last_ripple=ripple[row['tick']]
                rows.append(dict(tick=row['tick'],cell=row['actor_cell'],submerged=state,ripple_hidden=last_ripple))
            G.need(state==detail(record['final'],pid)['swim']['submerged'],'native swim transition coverage disagrees with independent final state')
            strike=[dict(source=e['source'],target=e['target'],amount=e['amount'],tick=e['tick'],surfaced=e.get('swim_submerged') is False,job=e['source_job'],forced=e['source_forced']) for e in _events(record,'ecology_damage') if e.get('source')==pid and e.get('target')==prey and e.get('amount',0)>0]
            answers=[e for e in _events(record,'ecology_bloom_answer') if e['actor']==pid and e['native']]
            holes_by_id={h['id']:dict(h,source=pid) for e in answers for h in e['holes_after'] if h['id'] not in {a['id'] for a in e['prior']['holes_before']}};holes=list(holes_by_id.values())
            arms.append(dict(name=name,actor=pid,tick_from=start,tick_to=record['final']['tick'],origin='natural',enabled=name!='off',terrain=detail(initial,pid)['terrain'],ripple=bool(initial['base']['settings']['rippleEnabled']),
                rows=rows,prey=prey,strike=strike,native_answers=answers,native_swim_transitions=changes,bloom_edge=bloom_edge(answers,pid) if name.startswith('bloom') else None,bloom=name.startswith('bloom'),bloom_source='RM_RunwayBloom' if answers else None,holes_before=holes_before,holes_after=holes,terrains_loaded=detail(initial,pid)['swim']['terrains']))
    return ECOLOGY.offences('surrik',arms),dict(arms=arms,records=records),True


def quill_reading(name,event,source,target,start,end,phases,contact):
    fields='tick source target tool damage_def amount injury_before injury_after venom_before venom_after body_size armor source_job source_forced'.split()
    G.need(all(k in event for k in fields),'native quill causal channels absent')
    G.need(event['source']==source and event['target']==target,'native quill original source/target changed')
    G.need(isinstance(event['tool'],list) and isinstance(event['armor'],list),'actual tool/armor observations unread')
    capacity='Scratch' if name=='ordinary' else 'RM_ThornholdQuillLash'
    G.need(capacity in event['tool'],'actual requested melee tool not observed')
    delta=event['venom_after']-event['venom_before']
    return dict(name=name,actor=source,target=target,source=event['source'],tick_from=start,tick_to=end,phases=phases,
        body_size=event['body_size'],armor=max(event['armor'],default=0),hunting=event['source_job']=='PredatorHunt',tool=capacity,
        damage_def=event['damage_def'],damage=event['amount'],wound_delta=event['injury_after']-event['injury_before'],
        venom_before=event['venom_before'],venom_after=event['venom_after'],venom_source=event['source'] if delta>0 else None,
        contact_hits=contact,natural=True,event_tick=event['tick'],actual_job=event['source_job'],actual_forced=event['source_forced'])


def _quill(session,whole,baseline):
    arms=[];records=[]
    for name in THORNS.ARMS['thornhold_quill']:
        p,m=_branch(session,whole,'quill',baseline);source=m['ids']['ordinary' if name=='ordinary' else 'quill'];target=m['ids']['ordinary_victim' if name=='ordinary' else 'blocked_victim' if name=='blocked' else 'victim']
        _begin(p,m,dict(actor=source,prey=target),'quill.'+name);start=p.native()['tick'];chosen=None
        with p.settings(modEnabled=True,runwayBloomEnabled=False,thornholdDenEnabled=False):
            _release(p,[source]);_order(p,source,'PredatorHunt' if name=='hunting' else 'AttackMelee',targetAId=target)
            # Read real tool selection, armor and added hediff inside one native
            # damage call. No verb, damage, armor or venom proof helper is used.
            for _ in range(200):
                _run(p,m,30,30);live=COMMON.edge(p,'Read');partial=dict(native=live)
                matches=[e for e in _events(partial,'ecology_damage') if e.get('source')==source and e.get('target')==target and
                    ('Scratch' if name=='ordinary' else 'RM_ThornholdQuillLash') in (e.get('tool') or []) and
                    ((e.get('amount')==0 and max(e.get('armor') or [0])>0) if name=='blocked' else e.get('amount',0)>0)]
                if matches:
                    chosen=matches[0];_pin(p,[source]);break
                G.need(not actor(p.native(),target).get('dead'),'original melee target died before requested native tool opportunity')
            G.need(chosen is not None,'original melee had no requested real tool/armor opportunity in6000ticks')
            elapsed=p.native()['tick']-start
            if elapsed<6000:_run(p,m,6000-elapsed,30)
        record=_finish(p);records.append(record)
        contact=[e for e in _events(record,'damage') if e.get('damage_def')=='RM_VenomvineScratch' and e.get('target')==target]
        arms.append(quill_reading(name,chosen,source,target,start,record['final']['tick'],[[q['start'],q['end']] for q in p.phases],contact))
    return THORNS.offences('thornhold_quill',arms),dict(arms=arms,records=records),True


def _den_cell_id(frame,pid):
    info=detail(frame,pid);den=info['vine_den']['cell']
    return next((r['id'] for r in info['vine_den']['candidates'] if r['cell']==den),None)


def _home_identity(frame,pid):
    info=detail(frame,pid);home=info['home']
    G.need(isinstance(home,list),'actual native fallback/tether home absent')
    return next((r['id'] for r in info['vine_den']['candidates'] if r['cell']==home),'cell:'+','.join(map(str,home)))


def _den(session,whole,baseline):
    arms=[];records=[]
    for name in THORNS.ARMS['thornhold_den']:
        p,m=_branch(session,whole,'den',baseline);role=name if name in ('boundary','far') else 'actor';pid=m['ids'][role];attacker=m['ids']['attacker'];passer=m['ids']['passer'];roles=dict(actor=pid,attacker=attacker,passer=passer,den=m['ids']['den'],blocked_den=m['ids']['blocked_den'])
        _begin(p,m,roles,'den.'+name)
        # All switch arms first establish the SAME native prior den. Switching
        # off must release a real binding, rather than demonstrate no initial pick.
        with p.settings(modEnabled=True,thornholdDenEnabled=True,thornholdStandEnabled=True,runwayBloomEnabled=False):
            _run(p,m,3000,300);bound=p.native();prior_den=_den_cell_id(bound,pid)
            G.need(prior_den==m['ids']['den'],'original Thornhold did not bind the actual nearest reachable vine')
            if name in ('no_den','blocked'):
                p.call('jawa/damage',damageDef='Cut',amount=100000,thingId=m['ids']['den'])
                if name=='no_den':p.call('jawa/damage',damageDef='Cut',amount=100000,thingId=m['ids']['blocked_den'])
            if name=='tamed':p.call('jawa/set_thing_props',thing=pid,faction='PlayerColony')
            if name=='downed':p.call('jawa/pawn_force_incapacitate',pawn=pid,action='downed')
            with p.settings(modEnabled=name!='master_off',thornholdDenEnabled=name!='den_off',thornholdStandEnabled=name!='off'):
                _run(p,m,3000,300);initial=p.native();start=initial['tick'];initial_phase=len(p.phases);den_id=_den_cell_id(initial,pid);saved_den=den_id
                save='ls_ecology_den_'+name;p.save(save);p.reload(save);loaded=p.native();loaded_den=_den_cell_id(loaded,pid)
                candidates=[dict(id=c['id'],distance=math.sqrt(c['distance_squared']),reachable=c['reachable']) for c in detail(loaded,pid)['vine_den']['candidates']]
                source_event=None
                if name=='passerby':
                    _release(p,[passer]);at=detail(loaded,pid)['cell'];_order(p,passer,'Goto',targetAX=at[0]+1,targetAZ=at[1]+1);_run(p,m,60,30)
                elif name=='nonviolent':
                    # Core Frostbite explicitly has externalViolence=false.
                    # This negative native damage edge is not a stand helper.
                    p.call('jawa/damage',damageDef='Frostbite',amount=1,thingId=pid,instigatorId=attacker);_run(p,m,1,1)
                else:
                    _release(p,[attacker]);_order(p,attacker,'AttackMelee',targetAId=pid)
                    for _ in range(200):
                        _run(p,m,30,30);events=_events(dict(native=COMMON.edge(p,'Read')),'ecology_damage')
                        hits=[e for e in events if e.get('source')==attacker and e.get('target')==pid and e['tick']>start]
                        if hits:source_event=hits[0];break
                    G.need(source_event is not None,'no actual original attacker melee opportunity in6000ticks')
                struck=p.native();info=detail(struck,pid);state=info.get('mental_state');target=info.get('mental_target');hostile=info['hostile_targets']
                if name=='nonviolent':
                    hits=[e for e in _events(dict(native=COMMON.edge(p,'Read')),'ecology_damage') if e.get('source')==attacker and e.get('target')==pid and e['tick']>start]
                    G.need(hits,'native negative Frostbite damage edge absent');source_event=hits[0]
                if name=='reload':
                    p.save(save+'_stand');p.reload(save+'_stand');again=p.native()
                    G.need(detail(again,pid).get('mental_state')==state and detail(again,pid).get('mental_target')==target,'actual saved stand/attacker identity changed')
                if state=='RM_ThornholdStand':
                    # Keep the actual attacker inside native disengage range
                    # while an actual chase creates a return opportunity.
                    den_at=detail(struck,pid)['vine_den']['cell'];_order(p,attacker,'Goto',targetAX=den_at[0]+9,targetAZ=den_at[1]+6);_release(p,[pid])
                    for _ in range(20):
                        _run(p,m,30,30);chasing=p.native()
                        if _distance(detail(chasing,pid)['cell'],detail(chasing,pid)['home'])>detail(chasing,pid)['home_radius']:break
                    struck=p.native()
                if name=='attacker_downed':p.call('jawa/pawn_force_incapacitate',pawn=attacker,action='downed')
                elif name=='despawn':
                    p.call('jawa/pawn_force_incapacitate',pawn=attacker,action='vanish')
                    p.roles={k:v for k,v in p.roles.items() if k!='attacker'}
                elif name=='plant_lost':
                    p.call('jawa/damage',damageDef='Cut',amount=100000,thingId=m['ids']['den']);p.call('jawa/damage',damageDef='Cut',amount=100000,thingId=m['ids']['blocked_den'])
                else:
                    # Native ordered withdrawal, not moving either pawn by a
                    # position setter. It also terminates the attacker's attack.
                    _order(p,attacker,'Goto',targetAX=m['rect'][0]+46,targetAZ=m['rect'][1]+22)
                anchor=detail(struck,pid)['home'];before=_distance(detail(struck,pid)['cell'],anchor)
                # Let the actual stand finish, then observe a native idle tether
                # return. Neither a forced return nor a manual mental recovery.
                _release(p,[pid])
                for _ in range(20):
                    _run(p,m,300,30);now=p.native()
                    if not detail(now,pid).get('mental_state') and _distance(detail(now,pid)['cell'],detail(now,pid)['home'])<before:break
                end=p.native();elapsed=end['tick']-start
                if elapsed<6000:_run(p,m,6000-elapsed,30);end=p.native()
                current=detail(end,pid);record=_finish(p);records.append(record)
                stand_events=[e for e in _events(record,'ecology_stand') if e['actor']==pid and e['tick']>start]
                # Geometric readings come from the exact native damage event,
                # before any resulting chase moves the defender or attacker.
                den_cell=detail(bound,pid)['vine_den']['cell'];actor_cell=source_event['target_cell'] if source_event else detail(loaded,pid)['cell'];attacker_cell=source_event['source_cell'] if source_event else detail(loaded,attacker)['cell']
                settings=loaded['ecology_settings'];initial_actor=actor(loaded,pid)
                arms.append(dict(name=name,actor=pid,tick_from=start,tick_to=end['tick'],phases=[[q['start'],q['end']] for q in p.phases[initial_phase:]],
                    master=settings['modEnabled'],enabled=settings['thornholdStandEnabled'],den_enabled=settings['thornholdDenEnabled'],wild=initial_actor['wild'],standing=not initial_actor['downed'],
                    candidates=candidates,search_radius=info['vine_den']['search_radius'],den=den_id,home=_home_identity(loaded,pid),attacker=attacker,passerby=passer,
                    hit_source=source_event['source'] if source_event else None,external=source_event['external'] if source_event else False,distance=_distance(actor_cell,den_cell),
                    den_cell=den_cell,actor_cell=actor_cell,attacker_cell=attacker_cell,stand_radius=info['vine_den']['stand_radius'],damage_hook=bool(source_event),direct_start=False,
                    state=state,target=target,aggression_targets=hostile,recovery_reason=name if name in ('departure','attacker_downed','despawn','plant_lost') else 'withdrawal',
                    recovered=not current.get('mental_state'),return_before=before,return_after=_distance(current['cell'],current['home']),saved_den=saved_den,loaded_den=loaded_den,
                    released_den=(prior_den is not None and _den_cell_id(end,pid) is None),natural=True,native_stands=stand_events))
    return THORNS.offences('thornhold_den',arms),dict(arms=arms,records=records),True


def roll_reading(frame,fixture,phase):
    bug=fixture['bug'];corpse=fixture['corpse'];b=actor(frame,bug);info=detail(frame,bug);body=detail(frame,corpse,absent=True)
    G.need('carried' in info and isinstance(info.get('larder'),dict),'native carried/larder channels absent')
    G.need(isinstance(frame.get('ground_items'),list) or all(any(x.get('id')==g for x in frame['objects']) for g in fixture['gear']),'independent original gear census unread')
    ground=frame.get('ground_items',[x for x in frame['objects'] if x.get('spawned')]);gear=[x['id'] for x in ground if x['id'] in fixture['gear']]
    return dict(phase=phase,tick=frame['tick'],bug=bug,corpse=corpse,carried=info['carried'],job=b['job'],target=b['target'],
        corpse_spawned=body.get('spawned',False),corpse_at=body.get('cell'),larder=info['larder']['cell'],bites=body.get('bites',0),food=b['food'],gear_ground=gear)


def _roll(session,whole,baseline):
    controls={};records=[];m=whole['parts']['roll'];fixture=dict(bug=m['ids']['actor'],corpse=m['ids']['body_corpse'],gear=m['gear'])
    for name in ROLL.CONTROLS:
        p,m=_branch(session,whole,'roll',baseline);roles=dict(actor=fixture['bug'],corpse=fixture['corpse'],blocked=m['ids']['blocked_body_corpse']);_begin(p,m,roles,'roll.'+name)
        with p.settings(modEnabled=True,rollbugCarrionEnabled=name!='carrion_off',rollbugTakesColonyCorpses=name!='colony_off',runwayBloomEnabled=False):
            if name=='unreachable':
                # The alternative original corpse was sealed before baseline.
                # Destroy the reachable original only in this restored control.
                p.call('jawa/damage',damageDef='Cut',amount=100000,thingId=fixture['corpse']);control_fixture=dict(fixture,corpse=m['ids']['blocked_body_corpse'])
            else:control_fixture=fixture
            _release(p,[fixture['bug']]);rows=[]
            for _ in range(20):_run(p,m,300,30);rows.append(roll_reading(p.native(),control_fixture,name))
        record=_finish(p);records.append(record);controls[name]=rows
    p,m=_branch(session,whole,'roll',baseline);_begin(p,m,dict(actor=fixture['bug'],corpse=fixture['corpse']),'roll.cycle')
    with p.settings(modEnabled=True,rollbugCarrionEnabled=True,rollbugTakesColonyCorpses=True,runwayBloomEnabled=False):
        rows=[roll_reading(p.native(),fixture,'baseline')];_release(p,[fixture['bug']])
        def wait_for(phase,predicate,limit=6000,poll=1):
            # Carry can last fewer than30ticks; actual every-tick capture plus
            # one-tick independent frames preserve that original held identity.
            for _ in range((limit+poll-1)//poll):
                _run(p,m,poll,poll);row=roll_reading(p.native(),fixture,phase)
                if predicate(row):rows.append(row);return row
            raise G.Unmeasured('no actual native Rollbug '+phase+' opportunity in'+str(limit)+'ticks')
        wait_for('carrying',lambda r:r['carried']==fixture['corpse'])
        p.call('jawa/stop_job',pawnId=fixture['bug'],mode='endcurrent',jobCondition='InterruptForced')
        row=roll_reading(p.native(),fixture,'interrupted');rows.append(row)
        G.need(row['carried'] is None and row['corpse_spawned'],'native roll interruption did not drop exact original corpse')
        wait_for('carrying',lambda r:r['carried']==fixture['corpse'])
        p.save('ls_ecology_roll_carry');p.reload('ls_ecology_roll_carry');rows.append(roll_reading(p.native(),fixture,'reload_carrying'))
        wait_for('delivered',lambda r:r['corpse_spawned'] and r['carried'] is None and _distance(r['corpse_at'],r['larder'])<=8 and sorted(r['gear_ground'])==sorted(fixture['gear']))
        p.save('ls_ecology_roll_delivered');p.reload('ls_ecology_roll_delivered');rows.append(roll_reading(p.native(),fixture,'reload_delivered'))
        previous=rows[-1]['bites'];interval=detail(p.native(),fixture['bug'])['larder']['bite_interval']
        # Actual original anatomy bounds the number of native bite opportunities.
        # No private Bite call, corpse health write or food write occurs here.
        for _ in range(m['parts']):
            row=wait_for('biting',lambda r:r['bites']>previous or not r['corpse_spawned'],max(6000,interval+60),30)
            if not row['corpse_spawned']:
                row['phase']='finished';break
            previous=row['bites']
        G.need(rows[-1]['phase']=='finished','actual Rollbug consumption did not finish within original anatomy opportunity bound')
        record=_finish(p);records.append(record)
    data=dict(fixture,rows=rows,controls=controls,measured_parts=m['parts'],native_interval=interval)
    return ROLL.offences(data),dict(reading=data,records=records),True


def evidence_cases(evidence):
    """Count recorded independent states/paths and normalized control rows."""
    records=list(evidence.get('records',[]))
    if isinstance(evidence.get('record'),dict):records.append(evidence['record'])
    return sum(len(r.get('tracks',[]))+len(r.get('frames',[])) for r in records)+len(evidence.get('arms',[]))


def read(session,staged):
    """Read original saved ecology actors; a missing exposure stays UNMEASURED."""
    p=Port(session,staged['rect']);baseline='ls_ecology_original_'+str(staged['map']);p.save(baseline);result={}
    functions=dict(shokka=lambda:_ambush(session,staged,'shokka',baseline),fuzzviper=lambda:_ambush(session,staged,'fuzzviper',baseline),
        ribbon=lambda:_ribbon(session,staged,baseline),pillow=lambda:_pillow(session,staged,baseline),tangle=lambda:_tangle(session,staged,baseline),
        crust=lambda:_crust(session,staged,baseline),arms=lambda:_arms(session,staged,baseline),food=lambda:_arm_food(session,staged,baseline),
        surrik=lambda:_surrik(session,staged,baseline),quill=lambda:_quill(session,staged,baseline),den=lambda:_den(session,staged,baseline),roll=lambda:_roll(session,staged,baseline))
    for family,bars in FAMILIES.items():
        try:
            bad,evidence,look=functions[family]();cases=evidence_cases(evidence)
            evidence.update(faults=bad,worst=len(bad),limit=0,cases=cases,original_map=staged['map'],original_ids=staged['parts']['vissler' if family in ('arms','food') else 'thorn' if family in ('quill','den') else family]['ids'])
            value='UNMEASURED' if bad and all(x.startswith('UNMEASURED') for x in bad) else 'FAIL' if bad else 'CAPTURED' if look else 'PASS'
        except (G.Unmeasured,H.Unmeasured,COMMON.Unmeasured,KeyError,ValueError,TypeError) as error:
            value='UNMEASURED';evidence=dict(why=str(error),worst=None,limit=0,cases=0,original_map=staged['map'])
            try:evidence['unfinished_capture']=COMMON.edge(p,'Stop')
            except Exception as stopped:evidence['stop_fault']=str(stopped)
        # the cause of an unread arm goes on its line: a later SITE stop or lost run record must not erase it (Steve1, 2026-12-15)
        print('ecology '+family+' worst='+str(evidence['worst'])+'; limit=0; cases='+str(evidence['cases'])+('; why='+str(evidence['why'])[:400] if 'why' in evidence else ''),flush=True)
        result.update({bar:dict(value=value,evidence=evidence) for bar in bars})
    return result
