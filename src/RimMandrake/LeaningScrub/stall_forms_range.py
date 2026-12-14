"""Saved native Stall/Sleeper/claim range; read never constructs a scene.

Stage LAST. The main baseline has no flyer; its sealed native hunter sidecar
is loaded only for per-tick guarded observations and always restored afterward.
See stall_forms_producer_ranges.md for the independently checked native bound.
"""
import copy
from pathlib import Path
import subprocess
import stall_forms_producer as P
from colony_walk_range import Port,_ids
from colony_walk import Unmeasured as ColonyUnmeasured

SIZE=(96,96)
DISTURBS=['wind','weather']
INTERFERERS=['fire','hostile','downed','error','weather']
READS_NEEDS=True


class NativePort(Port):
    def hunt_until(self,mode,counters,*,actor,prey,limit=6000,target_tick=None):
        from scene import cond as c
        P.require(type(limit) is int and 0<limit<=6000,'grounded phase exceeds6000 ticks')
        root='static:'+P.EDGE
        guard=c.value(root,'Active.HuntGuardOkay')==False
        attempt=c.value(root,'Active.HuntAttempts')>counters.get('hunt_attempts',0)
        conditions={
            'attempt':attempt,
            'attack':(c.value(root,'Active.HuntAttacks')>counters.get('hunt_attacks',0))|(c.value('thing:'+actor,'CurJobDef.defName')!='PredatorHunt'),
            'pass':(c.value(root,'Active.HuntPasses')>counters.get('hunt_passes',0))|attempt,
            'arrival':(c.value('thing:'+prey,'pather.Moving')==False)|attempt,
            'ripple':(c.value(root,'Active.RipplePasses')>counters.get('ripple_passes',0))|attempt,
        }
        if mode=='clock':
            P.require(type(target_tick) is int,'native target clock unread');condition=c.game.tick>=target_tick
        else:
            P.require(mode in conditions,'unknown grounded native predicate');condition=conditions[mode]
        result=self.session.run(until=condition|guard,limit=limit,speed='Normal')
        P.require(result.why in ('hit','limit') and 0<=result.tick-result.tick_from<=limit,'grounded per-tick clock could not decide safely')
        return dict(why=result.why,tick_from=result.tick_from,tick=result.tick,trace=result.trace,mode=mode)


def verify_variant(session,variant):
    P.require(isinstance(variant,dict) and variant.get('save') and variant.get('sha') and variant.get('hunter'),'sealed native hunter variant absent')
    P.require(variant.get('removed_from_main') is True and variant.get('capture_stopped') is True,'hunter variant lifecycle was not sealed')
    # The sidecar was saved before the main range's first baseline. It may
    # inherit the now-registered stage only after its exact bytes and original
    # current map have been verified; this records no new game state.
    try:
        P.require(Port(session).mark_saved_branch(variant['save'],variant['sha'],map_id=variant['map']),'the original range stage is unregistered')
    except ColonyUnmeasured as error:raise P.Unmeasured(str(error)) from error
    return variant


def stage_hunter_variant(session,bay,m):
    import loaded_map_flights as F
    state={};port=NativePort(session,bay['rect']);settings=P.Producer(port,m)
    aliases_before=set(getattr(session,'_aliases',{}));x,z=bay['rect'][:2];hunter_alias='ls_hunt_'+str(x)+'_'+str(z)+'_hunter'
    try:
        settings.setting('modEnabled',True);settings.setting('leanEnabled',True)
        return _stage_hunter_variant(session,bay,m,state)
    finally:
        try:
            # A partial scene.stage can bind a successful hunter before a later
            # cast member refuses. Recover only that newly introduced alias.
            aliases=getattr(session,'_aliases',{})
            if not state.get('hunter') and hunter_alias not in aliases_before:state['hunter']=aliases.get(hunter_alias)
            if state.get('hunter'):
                observed=F.census(port)
                if any(p['id']==state['hunter'] for row in observed['maps'] for p in row['pawns']):
                    P.checked(port,'jawa/pawn_force_incapacitate',pawn=state['hunter'],action='vanish')
                F.require_clear(port)
                for key in [k for k,v in aliases.items() if v==state['hunter']]:del aliases[key]
        finally:settings.restore_settings()


def _stage_hunter_variant(session,bay,m,state):
    # Called LAST by the range maker. This sidecar includes every earlier
    # staged bay, and is never left loaded for another scenario's clock.
    import loaded_map_flights as F
    port=NativePort(session,bay['rect']);clear=F.require_clear(port)
    x,z,w,h=bay['rect'];at=lambda dx,dz:(x+dx,z+dz);prefix='ls_hunt_'+str(x)+'_'+str(z)+'_'
    cast=dict(hunter=dict(kind='RM_Zellik',at=at(82,28),faction='none'),
        free_prey=dict(kind='Hare',at=at(82,57),faction='none'),caged_prey=dict(kind='Hare',at=at(70,28),faction='none'))
    made=session.stage(cast={prefix+k:v for k,v in cast.items()},things={})
    ids={key:_ids(made[prefix+key])[0] for key in cast};state['hunter']=ids['hunter']
    for identity in ids.values():
        # A generated animal can carry an old wound (rehearsal 52, Steve1 2026-12-14: a Hare with a Gunshot), which the
        # grounded preflight rightly refuses: the cast is healed whole before any reading.
        P.checked(port,'jawa/pawn_health',pawn=identity,action='healAll',confirmDestructive=True)
        for need in ('Food','Rest'):P.checked(port,'jawa/pawn_need',pawn=identity,action='need',need=need,level=1.)
        P.checked(port,'jawa/ordered_job',pawnId=identity,jobDef='Wait_Wander',jobTag='Misc',waitTicks=0)
    # Scene aliases take letters, digits and _ only: the cage offsets are named 0..2, not -1..1.
    cage={prefix+'cage_'+str(dx+1)+'_'+str(dz+1):dict(thing='Wall',stuff='Steel',at=at(70+dx,28+dz)) for dx in (-1,0,1) for dz in (-1,0,1) if (dx,dz)!=(0,0)}
    session.stage(things=cage)
    roles=dict(actor=ids['hunter'],prey=ids['free_prey'],free_prey=ids['free_prey'],caged_prey=ids['caged_prey'])
    request=prefix+'prerequisite,'+str(m['event_limit'])+','+str(m['object_limit'])+';'+','.join(k+'='+v for k,v in roles.items())
    begun=P.edge(port,'Begin',request)
    try:
        native=begun['frame'];P.grounded_preflight(native,ids['hunter'],ids['free_prey'])
        P.require(native.get('lean_applies') is True,'native map does not carry the locked Lean wind field')
        dx,dz=native['wind_x'],native['wind_z'];P.require(dx*dx+dz*dz>0,'native downwind vector absent')
        import math
        rounded=lambda n:int(math.copysign(math.floor(abs(n)+.5),n))
        wall=at(82-rounded(dx*2),57-rounded(dz*2));tangent=(0,1) if abs(dx)>=abs(dz) else (1,0)
        walls={prefix+'wind_'+str(i+12):dict(thing='Wall',stuff='Steel',at=(wall[0]+i*tangent[0],wall[1]+i*tangent[1])) for i in range(-12,13)}
        session.stage(things=walls)
        blocked={tuple(v['at']) for v in walls.values()}|{tuple(v['at']) for v in cage.values()}
        cover=[(px,pz) for px in range(x+64,x+93) for pz in range(z+36,z+71) if (px,pz) not in blocked]
        P.checked(port,'jawa/set_plants',ops=';'.join(f'RM_Fuzz:{px},{pz},1,1' for px,pz in cover),growth=1.,density=1.,clearFirst=False)
        fooddef=P.actor(native,ids['hunter'])['meat_def'];P.require(isinstance(fooddef,str) and fooddef,'native hunter meat definition unread')
        foods=session.stage(things={prefix+'food':dict(thing=fooddef,at=at(83,28))})
        food=_ids(foods[prefix+'food'])[0]
        food_rows=P.checked(port,'jawa/list_things',defName=fooddef,rect=f'{x+83},{z+28},1,1').get('things',[])
        P.require(len(food_rows)==1 and food_rows[0]['id']==food,'native hunter food identity ambiguous')
        fooddefs=P.checked(port,'jawa/get_defs',defs='ThingDef/'+fooddef,fields='saveCompressible',limit=1).get('defs',[])
        P.require(len(fooddefs)==1 and fooddefs[0].get('found') is True and type(fooddefs[0].get('fields',{}).get('saveCompressible')) is bool,'native food save-compression policy unread')
        food_locator=dict(id=food,def_name=fooddef,cell=list(at(83,28)),count=food_rows[0]['stackCount'],compressible=fooddefs[0]['fields']['saveCompressible'])
        # Exactly two real queue objects behind the native nonidle standing job.
        before=P.edge(port,'Read')['frame']
        for _ in range(2):
            reply=port.call('jawa/ordered_job',pawnId=ids['hunter'],jobDef='Wait',jobTag='Misc',queue=True,waitTicks=0)
            P.require(reply.get('accepted') is True,'grounded variant handoff queue refused')
        after=P.edge(port,'Read')['frame'];P.verify_grounded_queue(before,after,ids['hunter'])
    finally:
        stopped=P.edge(port,'Stop');P.require(stopped.get('active') is False,'sidecar saved with an active native capture')
    P.checked(port,'jawa/map_commit')
    name='RM_StallForms_hunter_variant_'+str(x)+'_'+str(z);digest=port.save(name)
    variant=dict(save=name,sha=digest,hunter=ids['hunter'],map=native['map'],tick=native['tick'],published_sha=m['published_sha'],
        capture_stopped=True,food=food_locator,native_stage_frame=native,queued_frame=after,cases={},before=clear)
    lee=at(82,57);no_wall=(lee[0]+rounded(dx*6),lee[1]+rounded(dz*6));moving=lambda cell:[cell[0]-12*tangent[0],cell[1]-12*tangent[1]]
    for kind in ('stall_predation','ix_conceal_hunt'):
        variant['cases'][kind]={}
        for arm in P.CHECK.ARMS[kind]:
            selected=dict(roles);selected['prey']=ids['caged_prey'] if arm=='unreachable' else ids['free_prey']
            variant['cases'][kind][arm]=dict(roles=selected,safety_rect=[x+52,z+10,61,66],outside_cell=list(at(82,78)),
                bare_cell=list(at(94,57)),lee_cell=list(lee),covered_cell=list(no_wall),no_wall_cell=list(no_wall),food=food,
                wind_targets=dict(lee=moving(lee),no_wall=moving(no_wall),covered_moving=moving(no_wall)))
    before_remove=F.census(port)
    P.require(F.unsafe(before_remove)==[(native['map'],ids['hunter'])],'sidecar acquired another uncontracted loaded flyer')
    P.checked(port,'jawa/pawn_force_incapacitate',pawn=ids['hunter'],action='vanish')
    after_remove=F.require_clear(port)
    old={(r['mapId'],p['id']) for r in before_remove['maps'] for p in r['pawns']};new={(r['mapId'],p['id']) for r in after_remove['maps'] for p in r['pawns']}
    P.require(old-new=={(native['map'],ids['hunter'])} and new<=old and before_remove['tick']==after_remove['tick'],'sidecar cleanup changed another original pawn or clock')
    aliases=getattr(session,'_aliases',{})
    if aliases.get(prefix+'hunter')==ids['hunter']:del aliases[prefix+'hunter']
    variant.update(removed_from_main=True,cleanup_before=before_remove,cleanup_after=after_remove,ground_pawns=[ids['free_prey'],ids['caged_prey']])
    return variant


def stage(session,bay):
    x,z,w,h=bay['rect'];P.require(w>=SIZE[0] and h>=SIZE[1],'native ground cast requires the declared96x96 bay')
    at=lambda dx,dz:(x+dx,z+dz)
    port=Port(session,bay['rect']);prefix='ls_stall_'+str(x)+'_'+str(z)+'_'
    # Separation between the wait cohorts prevents the actual human flee
    # precondition from being the nearby threat to every small actor.
    cast=dict(small=dict(kind='Hare',at=at(10,10),faction='none'),
        large=dict(kind='Muffalo',at=at(10,45),faction='none'),
        feed=dict(kind='Hare',at=at(35,10),faction='none'),
        flee=dict(kind='Hare',at=at(35,45),faction='none'),
        threat=dict(kind='Colonist',at=at(38,45),faction='player'),
        worker=dict(kind='Colonist',at=at(17,77),faction='player'),
        visitor=dict(kind='Colonist',at=at(84,80),faction='player'),
        small_visitor=dict(kind='Hare',at=at(79,80),faction='player'),
        outside=dict(kind='Hare',at=at(80,84),faction='player'),
        coat_a=dict(kind='Muffalo',at=at(10,76),faction='player'),
        coat_b=dict(kind='Muffalo',at=at(10,84),faction='player'))
    made=session.stage(cast={prefix+k:v for k,v in cast.items()},
        things={prefix+'bench':dict(thing='HandTailoringBench',stuff='Steel',at=at(21,78))},
        terrain={'soil':dict(terrain='Soil',rect=(x+1,z+1,w-2,h-2))})
    m={key:_ids(made[prefix+key])[0] for key in list(cast)+['bench']}
    m.update(rect=list(bay['rect']),normal_weather='Clear',event_limit=100000,object_limit=100000,
        blanket_cells=[list(at(25,75)),list(at(25,81))],game=session.game,
        published_sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=Path(__file__).resolve().parents[3],text=True).strip())
    def plant(key,kind,cell,growth):
        px,pz=cell;P.checked(port,'jawa/set_plants',ops=f'{kind}:{px},{pz},1,1',growth=growth,density=1.,clearFirst=False)
        rows=P.checked(port,'jawa/list_things',defName=kind,rect=f'{px},{pz},1,1').get('things',[])
        P.require(len(rows)==1 and rows[0].get('id'),'original planted identity unread: '+key)
        m[key]=rows[0]['id'];return m[key]
    # Forty normal source plants supply exactly the two recipes'80 fiber at
    # their loaded2-unit harvest yield; no fiber or blanket item is granted.
    m['fuzz']=[plant('fuzz_'+str(i),'RM_Fuzz',at(5+i%10,65+i//10),1.) for i in range(40)]
    plant('tree_a','RM_SweetlineTree',at(12,76),1.)
    plant('tree_b','RM_SweetlineTree',at(12,84),1.)
    plant('claim_stand','RM_VenomvineThicket',at(30,78),1.)
    plant('sleeper','RM_SleeperVenomvine',at(80,80),.37)
    # Real edible plants, not an ordered or simulated feeding job.
    for i in range(6):plant('forage_'+str(i),'Plant_Grass',at(33+i%3,8+i//3),1.)
    for key in cast:
        for need in ('Food','Rest'):
            P.checked(port,'jawa/pawn_need',pawn=m[key],action='need',need=need,level=.05 if key=='feed' and need=='Food' else 1.)
    for key in ('coat_a','coat_b'):P.checked(port,'jawa/comp_set',thing=m[key],comp='CompShearable',member='fullness',value='1')
    # The skill writes go first: the Port swaps a backstory that disables Plants or Crafting, then the census confirms.
    for skill in ('Plants','Crafting'):P.checked(port,'jawa/set_pawn_skill',pawn=m['worker'],skill=skill,level=20)
    skills=P.checked(port,'jawa/get_pawns_batch',pawns=m['worker']).get('rows',[])
    P.require(len(skills)==1 and skills[0].get('ok'),'real worker skill census absent')
    actual={s.get('skill'):s for s in skills[0]['pawn'].get('skills',[])}
    P.require(all(s in actual and not actual[s].get('disabled') for s in ('Plants','Crafting')),'generated worker cannot perform real harvesting/tailoring')
    for key in ('worker','visitor','threat'):
        priority=P.checked(port,'jawa/set_work_priority',pawnId=m[key],workType='Handling',priority=0)
        P.require(priority.get('readBack')==0,'ordinary Handling policy did not read back')
    pinned=P.checked(port,'jawa/pen_pin',pawns=','.join(m[k] for k in cast),includeHumanlike=True,restore=False,ticks=600000)
    P.require({p.get('pawn') for p in pinned.get('pawns',[]) if p.get('job')=='Wait'}=={m[k] for k in cast},'native ground cast did not take Wait jobs')
    P.checked(port,'jawa/map_commit')
    roles={key:m[key] for key in cast};roles.update(stand=m['sleeper'])
    observer=P.Producer(port,m);first=observer.begin(prefix+'stage',roles)
    packet=P.edge(observer,'Stop');observer.capture=None
    P.require(all(r.get('flight_capable') is False and r.get('grounded') is True for r in first['objects'] if r.get('pawn')),'flight-capable cast refused at staging')
    properties=P.actor(first,m['sleeper'])['sleeper_properties']
    cells={row['id']:(row['x'],row['z']) for row in first['objects'] if row.get('present')}
    sx,sz=cells[m['sleeper']]
    victims=[dict(id=row['id'],grounded=row['grounded'],dead=row['dead'],in_radius=(row['x']-sx)**2+(row['z']-sz)**2<=properties['wake_radius']**2) for row in first['objects'] if row.get('pawn')]
    m['cases']={kind:{} for kind in P.CHECK.ARMS}
    for name in P.CHECK.ARMS['stall_wait']:
        key=name if name in ('large','feed','flee') else 'small'
        m['cases']['stall_wait'][name]=dict(roles=dict(actor=m[key]))
    for name in P.CHECK.ARMS['sleeper']:
        key='small_visitor' if name=='small' else 'visitor'
        m['cases']['sleeper'][name]=dict(roles=dict(actor=m[key],stand=m['sleeper'],small=m['small_visitor'],outside=m['outside']),
            sleeper_properties=properties,victims_before=victims,stand_cell=[sx,sz],traffic_cell=list(at(81,80)))
    for kind in ('stall_predation','ix_conceal_hunt'):
        m['cases'][kind]={name:dict(owner_only=True) for name in P.CHECK.ARMS[kind]}
    m['cases']['smother_claim']={name:dict(roles=dict(actor=m['worker'],stand=m['claim_stand'])) for name in P.CHECK.ARMS['smother_claim']}
    variant=stage_hunter_variant(session,bay,m);m['hunter_variant']=variant
    return dict(name=bay['name'],manifest=m,rect=list(bay['rect']),bay_pawns=[m[k] for k in cast]+variant.get('ground_pawns',[]),stage_frame=first,
        owner_only=dict(airborne='no flyer advancement'),requires_stage_last=True)


def read(session,staged):
    m=copy.deepcopy(staged['manifest']);port=NativePort(session,m['rect']);baseline='RM_StallForms_ground_baseline'
    port.save(baseline);results={}
    for kind in P.CHECK.ARMS:
        port.reload(baseline);manifest=copy.deepcopy(m);producer=None
        try:
            if kind in ('stall_predation','ix_conceal_hunt'):
                variant=verify_variant(session,m.get('hunter_variant'));port.reload(variant['save'])
                require_map=P.edge(port,'Read')['frame'];P.require(require_map['map']==variant['map'],'hunter variant changed original map identity')
                manifest['cases'].update(copy.deepcopy(variant['cases']))
                locator=variant.get('food')
                if locator:
                    fx,fz=locator['cell'];foodrows=P.checked(port,'jawa/list_things',defName=locator['def_name'],rect=f'{fx},{fz},1,1').get('things',[])
                    P.require(len(foodrows)==1 and foodrows[0].get('stackCount')==locator['count'] and (locator['compressible'] or foodrows[0].get('id')==locator['id']),'saved native feeding item differs from its exact declared compression locator')
                    for case in manifest['cases'][kind].values():case['food']=foodrows[0]['id']
            producer=P.Producer(port,manifest);result=producer.run(kind)
        except (P.Unmeasured,ValueError,KeyError,TypeError) as error:
            if producer is not None:producer.restore_settings()
            result=dict(kind=kind,scene=P.CHECK.SCENES[kind],outcome='UNMEASURED',why=str(error),observations=[],raw=[],
                missing=[dict(why=str(error))],commands=P.judge_commands(kind,m.get('published_sha'),m.get('game')))
        finally:
            if kind in ('stall_predation','ix_conceal_hunt'):
                port.reload(baseline)
                import loaded_map_flights as F
                F.require_clear(port)
        result['files']=P.write_record(Path(session.run_dir)/'stall_forms',result)
        for bar in P.CHECK.BARS[kind]:
            previous=results.get(bar)
            # A shared bar retains both independent families; an unmeasured
            # family cannot be hidden by another family's successful result.
            if previous:
                values=(previous['value'],result['outcome'])
                results[bar]=dict(value='FAIL' if 'FAIL' in values else 'UNMEASURED' if 'UNMEASURED' in values else 'PASS',evidence=[previous['evidence'],result])
            else:results[bar]=dict(value=result['outcome'],evidence=result)
    return results
