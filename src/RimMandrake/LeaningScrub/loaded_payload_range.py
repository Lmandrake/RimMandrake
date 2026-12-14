"""Original saved loaded-payload station; no legacy destructive callback replay."""
import contextlib
import copy
import json
import math
import os
from pathlib import Path
from loaded_payload_protocol import need,timing_faults,acoustic_faults
import fire_accountability_range as P
import colony_walk_range as C
import loaded_map_flights as FLIGHTS
from collect_runtime_observers import decoded

SIZE=(112,112)
DISTURBS=['wind']
INTERFERERS=['fire','hostile','downed','error','weather']
READS_NEEDS=True
SETTINGS='RimMandrake.LeaningScrub.RM_LeaningScrubSettings'
TIMER='RimMandrake.LeaningScrub.RM_ProductionTimingObservation'
LIMIT=6000


def validation():
    import validation as V
    return V


def boolean(value):
    need(str(value).lower() in ('true','false'),'actual boolean unread: '+str(value));return str(value).lower()=='true'


def hidden(fields):
    # jawa/get_defs answers '(no such field)' for a def type that has no `hidden` field: such a def cannot be hidden.
    value=fields.get('hidden',False)
    return False if value=='(no such field)' else boolean(value)


class Port(P.Port):
    def __init__(self,session,rect):super().__init__(session);self.rect=rect
    def advance(self,ticks,until=None):
        need(type(ticks) is int and 0<ticks<=LIMIT,'payload phase exceeds declared6000tick ceiling')
        result=FLIGHTS.run(self,self.s,until=ticks if until is None else until,limit=ticks,speed='Normal')
        elapsed=result.tick-result.tick_from
        if until is None:
            valid=result.why=='hit' and elapsed==ticks
        else:
            valid=result.why in ('hit','limit') and 0<=elapsed<=ticks
        need(valid,'payload native clock stopped/overran: '+str(result))
        self.phases.append(dict(tick_from=result.tick_from,tick=result.tick,limit=ticks,trace=result.trace,flight_preflight=self.flight_checks[-1]));return result
    def map(self):return self.call('jawa/map_info')
    def rows(self):
        value=self.call('jawa/list_pawns',includeHealth=True,limit=2147483647).get('pawns');need(isinstance(value,list),'native pawn census unread');return {r['id']:r for r in value}
    def things(self,def_,rect=None):
        args=dict(defName=def_,limit=2147483647)
        if rect is not None:args['rect']=','.join(map(str,rect))
        value=self.call('jawa/list_things',**args);need(isinstance(value.get('things'),list),'native thing census unread')
        need(not value.get('truncated',False),'native thing census truncated');return value['things']
    def defs(self,selectors,fields,deep=False):
        out=[]
        for start in range(0,len(selectors),200):
            batch=selectors[start:start+200]
            reply=self.call('jawa/get_defs',defs=';'.join(batch),fields=fields,deep=deep,limit=200)
            need(not reply.get('malformed') and len(reply.get('defs',[]))==len(batch),'native definition probe universe incomplete')
            out+=reply['defs']
        return out
    def static(self,type_,method,args=''):return decoded(self.call('jawa/static_call',type=type_,method=method,args=args))
    def field(self,thing,members):
        r=self.call('jawa/thing_read',thingIds=thing,members=members,limit=1)
        need(r.get('truncated') is False and len(r.get('rows',[]))==1 and not r['rows'][0].get('missing'),'original native thing fields unread: '+thing)
        return r['rows'][0]['values']
    def comp(self,thing,comp,members):
        r=self.call('jawa/comp_read',thing=thing,comp=comp,members=members);need(not r.get('missing'),'native comp field missing: '+str(r.get('missing')));return r['values']
    def walk(self,pawn,cell):
        import scene_cond as c
        self.call('jawa/ordered_job',pawnId=pawn,jobDef='Goto',targetAX=cell[0],targetAZ=cell[1],waitTicks=0)
        self.advance(LIMIT,until=(c.value('thing:'+pawn,'positionInt.x')==cell[0])&(c.value('thing:'+pawn,'positionInt.z')==cell[1]))
        row=self.rows().get(pawn);need(row and [row['x'],row['z']]==list(cell),'original payload actor failed actual arrival');self.pin(pawn)
    def save(self,name):
        sha=C.Port(self.s,self.rect).save(name)
        import game_paths
        folder=self.s._saves
        if os.name!='nt':folder=game_paths.win_to_wsl(folder)
        path=Path(folder)/(name+'.rws');need(path.is_file() and path.stat().st_size>0,'actual saved fixture bytes unread')
        return dict(sha=sha,bytes=path.stat().st_size,path=str(path.resolve()))
    def reload(self,name):return C.Port(self.s,self.rect).reload(name)
    def timer(self,ticks=1200,map_id=None):
        return timing_window(self,ticks,map_id)


@contextlib.contextmanager
def timing_window(port,ticks=1200,map_id=None):
    map_id=port.map()['mapId'] if map_id is None else map_id
    data={};active=False;original=None
    try:
        pre=port.static(TIMER,'ReadTiming');need(pre.get('active') is False,'another production timer is active')
        active=True
        started=port.static(TIMER,'BeginTiming',f'{map_id};{ticks};300')
        need(started.get('active') is True and started.get('coverage')=='ok','native timing hooks did not arm')
        data['started']=started;yield data
        data['window']=port.static(TIMER,'StopTiming');active=False
        data['faults']=timing_faults(data['window'],map_id)
    except BaseException as error:original=error;raise
    finally:
        if active:
            try:port.static(TIMER,'StopTiming')
            except BaseException as error:
                if original is not None:original.add_note('native timing stop failed: '+str(error))
                else:raise


def _identity(info,name):
    need(all(k in info for k in ('mapId','tile','sizeX','sizeZ','mapBiome')),'native generated map identity unread')
    return dict(name=name,mapId=info['mapId'],tile=info['tile'],size=[info['sizeX'],info['sizeZ']],biome=info['mapBiome'])


def _id(value):
    need(getattr(value,'id',None) and getattr(value,'state','ok')=='ok','original stage identity unread');return value.id


def loaded_manifest(port):
    V=validation();model=V._payload_manifest();preservation=V._save_manifest()
    shipped=port.defs(list(V.SHIPPED),'description,label,hidden')
    loaded=port.call('jawa/running_mods',assembly='',details=True,loadedOf='ours')
    need(loaded.get('packageIds'),'actual loaded composition absent')
    fields={r['defName']:r.get('fields',{}) for r in shipped if r.get('found') is True}
    missing=[r['defType']+'/'+r['defName'] for r in shipped if r.get('found') is not True]
    model['texts']={n+'.description':str(r.get('description') or '') for n,r in fields.items() if not hidden(r)}
    model['texts']['About.xml']=V._about_text()
    probes=list(dict.fromkeys([V.ALIAS_CONTROL]+preservation['aliases']+preservation['tombstones']+preservation['products']))
    bans=port.defs(probes,'label')
    found={r['defType']+'/'+r['defName'] for r in bans if r.get('found') is True}
    # Alias types may return their fully-qualified actual defType; match the
    # original probe's exact requested defName, preserving the known universe.
    by_name={r['defName'] for r in bans if r.get('found') is True}
    resolved=lambda keys:[k for k in keys if k.rsplit('/',1)[-1] in by_name]
    alias_control=V.ALIAS_CONTROL.rsplit('/',1)[-1] in by_name
    result=dict(loaded=loaded,shipped=shipped,manifest=model,preservation=preservation,negative_probes=bans,alias_control=alias_control)
    result['faults']=V._payload_offences(model,loaded['packageIds'],missing)
    if not alias_control:result['faults'].append('actual alias type positive control unreadable')
    result['faults']+=V._preservation_offences(resolved(preservation['aliases']),resolved(preservation['tombstones']),preservation['legacy'],resolved(preservation['products']),preservation['products'])
    return result


def acoustic(port,station):
    V=validation();sounder=station['sounder'];target=station.get('target')
    before=port.field(sounder,'lastPulseTick');start=port.map();start_tick=port.call('rimworld/get_game_info')['ticksGame']
    present=lambda:target if target is None or any(t['id']==target for t in port.things(station['target_def'])) or target in port.rows() else None
    original=present();letter_reply=port.call('rimworld/list_letters',limit=2147483647);need(letter_reply.get('truncated') is False,'native letter list truncated');letters=letter_reply['letters']
    port.call('rimworld/clear_selection');port.call('rimworld/click_cell',x=station['cell'][0],z=station['cell'][1])
    try:
        selected=port.call('rimworld/get_selection_semantics');need(('"'+sounder+'"') in json.dumps(selected) or ('"Thing_'+sounder+'"') in json.dumps(selected),'original sounder not selected')
        gizmos=port.call('rimworld/list_selected_gizmos').get('gizmos',[])
        pulse=[g for g in gizmos if str(g.get('label','')).startswith(V.PULSE_LABEL)];need(len(pulse)==1 and not pulse[0].get('disabled'),'actual pulse gizmo missing/disabled')
        gizmo=pulse[0];execute=port.call('rimworld/execute_gizmo',gizmoId=gizmo.get('gizmoId',gizmo.get('id')))
    finally:port.call('rimworld/clear_selection')
    port.advance(10)
    after=port.field(sounder,'lastPulseTick');end=port.map();letter_reply=port.call('rimworld/list_letters',limit=2147483647);need(letter_reply.get('truncated') is False,'native letter list truncated');current=letter_reply['letters']
    identity=lambda l:l['id']
    data=dict(map=start['mapId'],sounder=sounder,target_before=original,target_after=present(),before_tick=start_tick,
              after_tick=port.call('rimworld/get_game_info')['ticksGame'],pulse_before=int(before['lastPulseTick']),pulse_after=int(after['lastPulseTick']),
              gizmo=dict(id=gizmo.get('gizmoId',gizmo.get('id')),label=gizmo['label'],disabled=gizmo.get('disabled',False)),execute=execute,
              letters_before=[identity(l) for l in letters],letters_after=[dict(id=identity(l),label=l.get('label',''),text=l.get('text','')) for l in current])
    need(all(data['letters_before']) and all(l['id'] for l in data['letters_after']),'native letter identities unread')
    data['faults']=acoustic_faults(data,station);return data


def persistence(port,manifest):
    def snapshot():
        rows=port.rows();things=port.call('jawa/list_things',rect=','.join(map(str,manifest['rect'])),includePawns=False,limit=2147483647)['things']
        ids=[t['id'] for t in things]+list(rows)
        census={t['id']:(t['def'],t['x'],t['z'],t.get('stackCount',1)) for t in things}
        census.update({pid:(p.get('kindDef'),p['x'],p['z'],p.get('dead'),p.get('downed')) for pid,p in rows.items()})
        return dict(census=census,ids=ids)
    memory_before=port.call('jawa/texture_memory',packageIds='mandrake.rm.biomes,mandrake.rm.leaningscrub',limit=500)
    cycles=[dict(snapshot(),bytes=None)]
    for i in range(3):
        name=port.s.id+'_payload_cycle_'+str(i);saved=port.save(name);port.reload(name);cycles.append(dict(snapshot(),**saved))
    memory_after=port.call('jawa/texture_memory',packageIds='mandrake.rm.biomes,mandrake.rm.leaningscrub',limit=500)
    inputs=getattr(port.s,'loaded_payload_inputs',{});production=inputs.get('production_cycles');addition=inputs.get('prior_addition')
    from persistence_protocol import series_faults,addition_faults
    faults=validation()._persist_offences(cycles);missing=[]
    if production is None:missing.append('thirty actual compressed native production cycles absent')
    else:
        try:faults+=series_faults(production['cycles'],production['manifest'])
        except (KeyError,TypeError,ValueError) as error:faults.append('actual production lifecycle packet unreadable: '+str(error))
    if addition is None:missing.append('actual genuine prior-base source addition observation absent')
    else:faults+=addition_faults(addition)
    return dict(outcome='UNMEASURED' if missing else 'FAIL' if faults else 'PASS',cycles=cycles,texture_memory_before=memory_before,texture_memory_after=memory_after,
                production_cycles=production,prior_addition=addition,faults=faults,missing=missing,
                remaining=dict(production_lifecycles=dict(outcome='UNMEASURED' if production is None else 'RECORDED',why='thirty actual native job cycles are independently rechecked, never inferred from three reloads',command='python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <free-game> --scene loaded_colony'),
                               prior_unmodded_addition=dict(outcome='UNMEASURED' if addition is None else 'RECORDED',why='actual untouched base source bytes and normal loaded native identities/defaults/logs are independently rechecked',command='prior_save_acquisition.install_source(session, source_record, new_disposable_name); prior_save_acquisition.add_to_loaded_small(session, installed_record, output) during gated preparation before the range baseline')),
                profiler_reading='actual native profiler totals may be null in a release player; null is unmeasured, never zero memory')


def read(session,staged):
    need(isinstance(staged.get('manifest'),dict),'saved original payload manifest absent')
    return collect(session,staged)


def stage_cast(port):
    """Generate/census/retain originals only here, never in read."""
    V=validation();raw=os.environ.get('LSCRUB_CAST_TILES','')
    need(len(raw.split(','))==3 and all(t.strip().isdigit() for t in raw.split(',')),'set three measured map-free LSCRUB_CAST_TILES=a,b,c')
    tiles=list(map(int,raw.split(',')));need(len(set(tiles))==3,'native cast needs three distinct measured tiles')
    home=port.map()['mapId'];samples=[];range_maps=[];cleanup=[];control=None
    roster_row=port.defs(['BiomeDef/RM_LeaningScrub'],'wildPlants,wildAnimals,animalDensity',deep=True)[0]
    control_row=port.defs(['BiomeDef/'+V.CAST_CONTROL_BIOME],'wildPlants',deep=True)[0]
    need(roster_row.get('found') is True and control_row.get('found') is True,'actual loaded cast/control biomes absent')
    roster=V._roster(roster_row['fields']);density=float(roster_row['fields']['animalDensity'])
    def generate(tile,biome,name):
        receipt=port.call('jawa/world_tile_map_generate',tile=tile,biome=biome,sizeX=V.CAST_MAP_SIZE,sizeZ=V.CAST_MAP_SIZE)
        need(receipt.get('wasAlreadyGenerated') is False,'cast input was not map-free: '+str(tile))
        port.call('jawa/set_current_map',mapId=receipt['mapId']);info=port.map();identity=_identity(info,name)
        need(info['mapId']==receipt['mapId'] and info['tile']==tile and info['mapBiome']==biome,'actual generated map differs from request')
        plants={d:port.things(d) for d in roster[0]};pawns=port.rows()
        animals={k:sum(p.get('kindDef')==k and p.get('faction') is None and not p.get('dead') for p in pawns.values()) for k in roster[1]}
        data=dict(tile=tile,biome=biome,map=identity,generation=receipt,plants={d:len(rows) for d,rows in plants.items()},plant_ids={d:[p['id'] for p in rows] for d,rows in plants.items()},animals=animals,pawns=pawns)
        return data
    try:
        # No native clock occurs between fresh census and owned flyer cleanup.
        with port.setting(SETTINGS,'scrubInjectionsEnabled',False):
            first=generate(tiles[0],'RM_LeaningScrub','cast_seed_probe')
            port.call('jawa/set_current_map',mapId=home);port.call('jawa/map_drop',mapIndex=first['generation']['mapIndex'],notifyPlayer=False)
            control=generate(tiles[0],V.CAST_CONTROL_BIOME,'cast_control')
            control['listed']=list(V._roster(control_row['fields'])[0])
            port.call('jawa/set_current_map',mapId=home);port.call('jawa/map_drop',mapIndex=control['generation']['mapIndex'],notifyPlayer=False)
            for i,tile in enumerate(tiles):
                sample=generate(tile,'RM_LeaningScrub','payload_cast_'+str(i))
                sample['flight_cleanup']=FLIGHTS.prune_current(port,sample['map']['mapId'])
                # After the census: a vine reader lifts the global venom hold, and wildlife beside native vines here
                # was downed and killed (Steve1 rehearsal 49, 2026-12-13). The cast check reads the census above.
                wild=port.call('jawa/destroy_bulk',filter='factionlessAnimals',dryRun=False)
                need(wild.get('success') is True and wild.get('dryRun') is False and len(wild.get('destroyed',[]))==wild.get('matchedCount'),'generated cast map wildlife not cleared')
                sample['wild_cleared']=wild.get('matchedCount')
                samples.append(sample);range_maps.append(sample['map']);cleanup.append(sample['flight_cleanup'])
        return dict(roster=roster,density=density,maps=samples,control=control,seed_probe=first,range_maps=range_maps,flight_cleanup=cleanup)
    finally:port.call('jawa/set_current_map',mapId=home)


def stage(session,bay):
    V=validation();x,z,w,h=bay['rect'];need(w>=SIZE[0] and h>=SIZE[1],'payload bay smaller than declared112x112')
    port=Port(session,bay['rect']);info=port.map();at=lambda a,b:(x+a,z+b)
    # Complete physical preparation precedes actors. Optional absent engines
    # produce actual composition records, not invented operational fixtures.
    session.stage(terrain=dict(payload_soil=dict(terrain='Soil',rect=(x+1,z+1,w-2,h-2))))
    loaded=port.call('jawa/running_mods',assembly='',details=True)
    scanner=port.call('jawa/running_mods',assembly='RimMandrake.AcousticScanner',details=True)
    assembly=scanner.get('assembly') or {};need(assembly.get('matchCount',0)<=1,'duplicate scanner assembly')
    present=assembly.get('matchCount')==1
    if present:need(len(assembly['matches'][0].get('claimedBy',[]))==1,'scanner assembly provider ambiguous')
    centres=[at(20,20),at(64,20),at(20,64),at(64,64)];labels=['something under the root crust','sweetline tree','hollow venomvine',None]
    sounders={f'payload_sounder_{i}':dict(thing=V.SOUNDER,at=c) for i,c in enumerate(centres)} if present else {}
    buildings=session.stage(things=dict(sounders,payload_vaporator=dict(thing='RM_WindVaporator',at=at(100,16))))
    cast=dict(payload_small=dict(kind=V.RIPPLE_SMALL,at=at(98,30)),payload_fresh=dict(kind=V.RIPPLE_SMALL,at=at(100,30)),
              payload_colonists=dict(kind='Colonist',at=[at(96+i*3,34) for i in range(3)],faction='player'),
              payload_ack=dict(kind='Colonist',at=at(45,107),faction='player'),payload_trigger=dict(kind='Colonist',at=at(90,50),faction='player'),
              recovery_inside=dict(kind=V.RECOVERY_KIND,at=at(102,102)),recovery_outside=dict(kind=V.RECOVERY_KIND,at=at(108,108)))
    if present:cast['payload_surrik']=dict(kind='RM_Surrik',at=at(30,20))
    made=session.stage(cast=cast);ids={k:([_id(v) for v in value] if isinstance(value,list) else _id(value)) for k,value in made.items()}
    all_pawns=[pid for value in ids.values() for pid in (value if isinstance(value,list) else [value])]
    for pid in all_pawns:
        for n in ('Food','Rest'):port.call('jawa/pawn_need',pawn=pid,action='need',need=n,level=1.)
        port.pin(pid)
    for pid in ids['payload_colonists']+[ids['payload_ack'],ids['payload_trigger']]:port.call('jawa/set_draft',pawnId=pid,drafted=True)
    plants={}
    def plant(key,def_,cell):
        port.call('jawa/set_plants',ops=f'{def_}:{cell[0]},{cell[1]},1,1',growth=1.,density=1.,clearFirst=False)
        rows=port.things(def_,[*cell,1,1]);need(len(rows)==1,'original payload plant missing: '+key);plants[key]=dict(id=rows[0]['id'],def_=def_,cell=list(cell))
    if present:
        plant('acoustic_tree',V.TREE,at(74,20));plant('acoustic_hollow','RM_HollowVenomvine',at(30,64))
    for i,(_,def_) in enumerate(V.VISUAL_SUBJECTS):plant('visual_'+def_,def_,at(20+i*16,100))
    for dx in (98,100):plant('fuzz_'+str(dx),'RM_Fuzz',at(dx,30))
    hatch_defs=port.defs(['ThingDef/'+V.HATCH_EGG,'ThingDef/'+V.HATCH_INFERTILE],'comps',deep=True)
    hatch=next(r for r in hatch_defs if r['defName']==V.HATCH_EGG)['fields']['comps']
    props=[c for c in hatch if isinstance(c,dict) and c.get('hatcherPawn')]
    need(len(props)==1 and props[0]['hatcherPawn']==V.HATCH_PAWN and float(props[0]['hatcherDaystoHatch'])>0,'actual native hatcher properties unread')
    days=float(props[0]['hatcherDaystoHatch']);eggs={}
    proximity=[c for c in hatch if isinstance(c,dict) and 'triggerRadius' in c]
    need(len(proximity)==1,'actual loaded proximity extension absent')
    multiplier=float(port.get(V.HATCH_SETTINGS,'radiusMultiplier'))
    effective_radius=float(port.static('RimMandrake.ProximityHatch.RM_ProximityHatchKernel','Radius',str(proximity[0]['triggerRadius'])+'|'+str(multiplier)))
    need(0<effective_radius<8,'SITE: actual proximity radius requires a more separated saved station: '+str(effective_radius))
    for key,def_,cell in [('near',V.HATCH_EGG,at(98,50)),('far',V.HATCH_EGG,at(98,86)),('infertile',V.HATCH_INFERTILE,at(98,74)),('timer',V.HATCH_EGG,at(98,62))]:
        port.call('jawa/spawn_batch',ops=f'{def_}:{cell[0]},{cell[1]},1')
        rows=port.things(def_,[*cell,1,1]);need(len(rows)==1 and rows[0]['stackCount']==1,'original single egg unread')
        eggs[key]=dict(id=rows[0]['id'],def_=def_,cell=list(cell))
    progress=1-7200/(days*60000);need(0<progress<1,'native three-day timer too short for declared boundary fixture')
    port.call('jawa/comp_set',thing=eggs['timer']['id'],comp='CompHatcher',member='gestateProgress',value=str(progress))
    actual=port.comp(eggs['timer']['id'],'CompHatcher','gestateProgress,TemperatureDamaged')
    need(not boolean(actual['TemperatureDamaged']) and 0<float(actual['gestateProgress'])<1,'native staged timer egg damaged/unread')
    for i in range(4 if present else 0):
        sid=_id(buildings['payload_sounder_'+str(i)])
        port.call('jawa/set_thing_props',thing=sid,faction='Player')
        powered=port.call('jawa/power_net',thing=sid,forcePowerOn=True);need(powered.get('powerOnAfter') is True,'native staged sounder unpowered')
    actual_pawns=port.rows()
    for name in ('near','far','timer'):
        e=eggs[name]
        need(all(math.dist((p['x'],p['z']),e['cell'])>effective_radius for p in actual_pawns.values() if not p['dead']),'SITE: another original pawn already triggers a saved egg before null/read')
    cast_data=stage_cast(port)
    quiet,targets=V._payload();stations=[]
    if present:
        targetids=[ids['payload_surrik'],plants['acoustic_tree']['id'],plants['acoustic_hollow']['id'],None]
        targetdefs=['RM_Surrik',V.TREE,'RM_HollowVenomvine',None]
        stations=[dict(sounder=_id(buildings['payload_sounder_'+str(i)]),target=targetids[i],target_def=targetdefs[i],label=labels[i],cell=list(centres[i]),map=info['mapId'],quiet=quiet,targets=targets) for i in range(4)]
    port.call('jawa/map_commit')
    manifest=dict(rect=list(bay['rect']),map=_identity(info,bay['name']),ids=ids,plants=plants,vaporator=_id(buildings['payload_vaporator']),acoustic=dict(present=present,assembly=scanner,stations=stations),
                  hatch=dict(eggs=eggs,days=days,pawn=V.HATCH_PAWN,radius=effective_radius,trigger=ids['payload_trigger'],map=info['mapId'],initial_timer=actual,loaded_props=props[0],proximity_props=proximity[0],radius_multiplier=multiplier),cast=cast_data)
    return dict(name=bay['name'],rect=list(bay['rect']),manifest=manifest,bay_pawns=all_pawns,range_maps=cast_data['range_maps'])


def hatch_snapshot(port,manifest):
    eggs=[]
    for row in manifest['eggs'].values():
        actual=[t for t in port.things(row['def_'],[*row['cell'],1,1]) if t['id']==row['id']]
        if not actual:continue
        state=dict(id=row['id'],cell=[actual[0]['x'],actual[0]['z']],count=actual[0]['stackCount'],progress=None,damaged=False)
        if row['def_']==validation().HATCH_EGG:
            comp=port.comp(row['id'],'CompHatcher','gestateProgress,TemperatureDamaged')
            state.update(progress=float(comp['gestateProgress']),damaged=boolean(comp['TemperatureDamaged']))
        eggs.append(state)
    info=port.map();tick=port.call('rimworld/get_game_info')['ticksGame']
    pawns=[dict(id=pid,kind=p['kindDef'],cell=[p['x'],p['z']],dead=p['dead']) for pid,p in port.rows().items()]
    return dict(map=info['mapId'],tick=tick,eggs=eggs,pawns=pawns)


def hatch(port,manifest,baseline):
    from loaded_payload_protocol import hatch_faults
    import scene_cond as c
    from home_routes_protocol import expand_native
    result={};actor=manifest['trigger'];V=validation()
    for name in ('near','far','infertile','timer'):
        port.reload(baseline);enabled=name!='timer'
        with port.setting(V.HATCH_SETTINGS,'enabled',enabled),port.setting(V.HATCH_SETTINGS,'aggroEnabled',False):
            cell=manifest['eggs'][name]['cell']
            if name in ('infertile','timer'):port.walk(actor,[cell[0]+1,cell[1]])
            before=hatch_snapshot(port,manifest)
            if name=='near':
                receipt=port.call('jawa/ordered_job',pawnId=actor,jobDef='Goto',targetAX=cell[0]+1,targetAZ=cell[1],waitTicks=0)
                names=['thing:'+actor+'.positionInt.x','thing:'+actor+'.positionInt.z']
                tracks=[c.track('thing:'+actor,'positionInt.x'),c.track('thing:'+actor,'positionInt.z')]
                run=FLIGHTS.run(port,port.s,until=c.map_.count(V.HATCH_EGG,*cell,1,1)==0,limit=LIMIT,speed='Normal',record=tracks)
                need(run.why in ('hit','limit'),'native hatch approach clock unreadable')
                raw=[json.loads(line) for line in Path(run.trace).read_text().splitlines() if line]
                frames=expand_native(raw,names,run.tick_from,run.tick)
                approach=[dict(tick=f['tick'],cell=[f['values'][n] for n in names]) for f in frames]
                after=hatch_snapshot(port,manifest);port.pin(actor)
                # Hold this actual newborn as a counted output, not a fresh
                # fixture. Waiting does not create a hatch or repair its state.
                old={p['id'] for p in before['pawns']}
                for p in after['pawns']:
                    if p['id'] not in old and p['kind']==manifest['pawn']:port.pin(p['id'])
                port.advance(300);later=hatch_snapshot(port,manifest)
                result[name]=dict(before=before,after=after,later=later,enabled=boolean(port.get(V.HATCH_SETTINGS,'enabled')),approach=approach,goto_receipt=receipt,native_trace=raw,trace=run.trace)
            elif name in ('far','infertile'):
                port.advance(300);result[name]=dict(before=before,after=hatch_snapshot(port,manifest),enabled=boolean(port.get(V.HATCH_SETTINGS,'enabled')))
            else:
                port.advance(1500);early=hatch_snapshot(port,manifest)
                port.advance(LIMIT,until=c.map_.count(V.HATCH_EGG,*cell,1,1)==0)
                result[name]=dict(before=before,early=early,after=hatch_snapshot(port,manifest),enabled=boolean(port.get(V.HATCH_SETTINGS,'enabled')),provenance='original near-due progress set only before baseline; actual remaining native interval, not three-day elapsed growth')
    return dict(arms=result,faults=hatch_faults(result,manifest))


def settings_file_roundtrip(port,fields):
    """Real Dialog_ModSettings.PreClose -> WriteSettings -> native disk reload.

    Exact local/native host agreement is established before opening the window;
    the original bytes and static values are restored even on cancellation.
    """
    import hashlib
    import uuid
    V=validation();captured={n:port.get(SETTINGS,n) for n in fields}
    surfaces=port.call('rimworld/list_mod_settings_surfaces',includeWithoutSettings=False)['surfaces']
    matches=[r for r in surfaces if r.get('settingsType')==SETTINGS and r.get('hasSettingsWindow')]
    need(len(matches)==1,'actual LS settings surface missing/ambiguous')
    surface=matches[0]
    folder=str(port.call('jawa/static_call',type='Verse.GenFilePaths',method='get_ConfigFolderPath',args='')['result'])
    filename=str(port.call('jawa/static_call',type='Verse.GenText',method='SanitizeFilename',args='Mod_'+surface['folderName']+'_RM_LeaningScrubMod.xml')['result'])
    native=folder.rstrip('/\\')+('\\' if '\\' in folder else '/')+filename
    local=Path(native)
    if os.name!='nt' and len(native)>2 and native[1]==':':
        import game_paths
        local=Path(game_paths.win_to_wsl(native))
    need(local.parent.is_dir(),'actual native settings folder is not locally accessible')
    token=uuid.uuid4().hex;marker=local.parent/('lscrub_host_'+token+'.probe')
    marker_native=native[:-len(filename)]+marker.name
    try:
        marker.write_text(token)
        exists=port.call('jawa/static_call',type='System.IO.File',method='Exists',args=marker_native)['result']
        need(boolean(exists),'settings file host identity mismatch before mutation')
        read=port.call('jawa/static_call',type='System.IO.File',method='ReadAllText',args=marker_native)['result']
        need(read==token,'settings file host bytes differ before mutation')
    finally:marker.unlink(missing_ok=True)
    existed=local.exists();original=local.read_bytes() if existed else None
    evidence=Path(port.s.run_dir);evidence.mkdir(parents=True,exist_ok=True)
    prefix=evidence/('loaded_settings_'+token)
    backup=dict(original_exists=existed,native_path=native,local_path=str(local.resolve()),sha256=hashlib.sha256(original).hexdigest() if existed else None,
                original_bytes_path=str(prefix.with_suffix('.original').resolve()) if existed else None,captured=captured,modId=surface['modId'])
    if existed:prefix.with_suffix('.original').write_bytes(original)
    prefix.with_suffix('.json').write_text(json.dumps(backup,sort_keys=True,indent=2))
    window=None;original_error=None;faults=[];loaded=None
    try:
        opened=port.call('rimworld/open_mod_settings',modId=surface['modId'],replaceExisting=False)
        need(opened.get('changed') is True,'settings window was already borrowed; no UI mutation performed')
        window=opened['dialog']['windowType']
        field=V.RECOVERY_SETTING;changed=13. if float(captured[field])!=13. else 14.
        port.call('jawa/mod_settings_field',typeName=SETTINGS,field=field,action='set',value=str(changed))
        port.call('rimworld/close_window',windowType=window);window=None
        need(local.is_file() and local.stat().st_size>0,'real settings window did not write settings bytes')
        written_bytes=local.read_bytes();written_sha=hashlib.sha256(written_bytes).hexdigest()
        written_path=prefix.with_suffix('.written').resolve();written_path.write_bytes(written_bytes)
        port.call('jawa/mod_settings_field',typeName=SETTINGS,field=field,action='set',value=str(changed+1))
        port.call('rimworld/reload_mod_settings',modId=surface['modId'])
        loaded={n:port.get(SETTINGS,n) for n in fields};expected=dict(captured,**{field:changed})
        faults=['actual window-written setting did not reload: '+n for n in fields if not V._same(loaded[n],expected[n])]
        return dict(backup=backup,written_sha256=written_sha,written_bytes_path=str(written_path),loaded=loaded,expected=expected,faults=faults,
                    provenance='actual native Dialog_ModSettings.PreClose/WriteSettings and reload_mod_settings; owner first-touch certification remains separate')
    except BaseException as error:original_error=error;raise
    finally:
        errors=[]
        if window is not None:
            try:port.call('rimworld/close_window',windowType=window)
            except BaseException as error:errors.append('close owned settings window: '+str(error))
        for field,value in captured.items():
            try:port.call('jawa/mod_settings_field',typeName=SETTINGS,field=field,action='set',value=str(value))
            except BaseException as error:errors.append('restore '+field+': '+str(error))
        try:
            if existed:local.write_bytes(original)
            else:local.unlink(missing_ok=True)
            need(local.exists()==existed and (not existed or local.read_bytes()==original),'original settings file bytes did not restore')
            need(all(V._same(port.get(SETTINGS,n),captured[n]) for n in captured),'original settings runtime did not restore')
        except BaseException as error:errors.append(str(error))
        if errors:
            message='settings recovery remains open: '+'; '.join(errors)
            if original_error is not None:original_error.add_note(message)
            else:raise RuntimeError(message)


def settings(port,manifest,baseline):
    V=validation();port.reload(baseline);fields,scribed,ui=V._cs_settings()
    captured={name:port.get(SETTINGS,name) for name in fields};toggles=sorted(n for n,(ty,_) in fields.items() if ty=='bool');roundtrips={}
    with contextlib.ExitStack() as guards:
        for field,value in V.DEFAULTS.items():guards.enter_context(port.setting(SETTINGS,field,value))
        live={n:port.get(SETTINGS,n) for n in fields};faults=V._census_offences(fields,scribed,ui,V.DEFAULTS)
        faults+=['native default differs: '+n for n in fields if not V._same(live[n],V._cs_value(*fields[n]))]
        for field in toggles:
            values=[]
            for value in (False,True):
                with port.setting(SETTINGS,field,value):values.append(port.get(SETTINGS,field))
            roundtrips[field]=values
            if [boolean(v) for v in values]!=[False,True]:faults.append('actual toggle did not read back: '+field)
        with contextlib.ExitStack() as off:
            for field in toggles:off.enter_context(port.setting(SETTINGS,field,False))
            before=port.rows();start=port.call('rimworld/get_game_info')['ticksGame'];port.advance(LIMIT);after=port.rows();end=port.call('rimworld/get_game_info')['ticksGame']
            animal=after.get(manifest['ids']['payload_small']);need(animal,'original settings control animal vanished')
            if V._hidden(animal):faults.append('original small animal concealed with every LS switch off')
            for pid in manifest['ids']['payload_colonists']:
                p=after.get(pid)
                if not p or p['dead'] or p['downed'] or V._lash_marks(p):faults.append('all-off original colonist harmed/missing: '+pid)
        port.advance(120);restored=port.rows();fresh=restored.get(manifest['ids']['payload_fresh'])
        if not fresh or not V._hidden(fresh):faults.append('original fresh fuzz control did not regain ripple after defaults restored')
    actual_after={name:port.get(SETTINGS,name) for name in fields}
    if not all(V._same(actual_after[n],captured[n]) for n in fields):faults.append('actual original settings did not restore')
    file_ui=settings_file_roundtrip(port,list(fields));faults+=file_ui['faults']
    return dict(fields=fields,serialized=sorted(scribed),ui=sorted(ui),captured=captured,native_defaults=live,toggles=roundtrips,off=dict(before=before,after=after,tick_from=start,tick=end),reenabled=restored,actual_after=actual_after,faults=faults,file_ui_roundtrip=file_ui)


def cuts(port,manifest,baseline):
    V=validation();port.reload(baseline)
    tree=port.defs(['ThingDef/'+V.TREE],'comps,thingClass')[0];gen=port.defs(['GenStepDef/RM_ScrubInjections'],'genStep',deep=True)[0]
    need(tree.get('found') and gen.get('found'),'actual retained tree/genstep missing')
    defs=port.defs(list(V.SHIPPED),'description,label,hidden');texts={r['defName']:r.get('fields',{}).get('description','') for r in defs if r.get('found') and not hidden(r.get('fields',{}))};texts['About.xml']=V._about_text()
    thing=port.field(manifest['vaporator'],'Position');x,z,w,h=manifest['rect'];rect=f'{x+96},{z+12},9,9'
    before=port.call('jawa/get_terrain_batch',rects=rect);port.advance(LIMIT);after=port.call('jawa/get_terrain_batch',rects=rect)
    faults=V._cut_offences(tree['fields'],gen['fields'],texts,before.get('ops'),after.get('ops'))
    if 'SweetlineStation' not in json.dumps(tree['fields'].get('comps')):faults.append('retained tree station comp missing')
    original=port.field(manifest['vaporator'],'Position')
    need(original==thing,'original vaporator identity/position changed')
    return dict(tree=tree,genstep=gen,texts=texts,terrain_before=before,terrain_after=after,original_vaporator=manifest['vaporator'],faults=faults)


def visual(port,manifest,baseline):
    V=validation();port.reload(baseline);models=V._visual_manifest();textures={};captures={};raw={}
    camera=port.call('rimworld/get_camera_state')
    try:
        port.call('rimworld/clear_selection')
        for i,(_,def_) in enumerate(V.VISUAL_SUBJECTS):
            subject=manifest['plants']['visual_'+def_];reply=port.call('jawa/thing_graphic',thing=subject['id']);things=reply.get('things',[])
            need(len(things)==1 and things[0].get('id')==subject['id'],'original native visual subject unread/substituted')
            row=things[0];textures[def_]='BadTex' if row.get('badTex') else row.get('resolvedPath',row.get('textureName'))
            raw[def_]=reply;shots=[]
            for zi,(_,zoom) in enumerate(V.ZOOMS):
                px,pz=subject['cell'];shot=port.call('rimworld/screenshot_cell_rect',x=px-3,z=pz-3,width=7,height=9,paddingCells=0,rootSize=zoom,fileName=port.s.id+'_payload_'+str(i)+'_'+str(zi))
                need(shot.get('path') and math.isclose(float(shot['appliedRootSize']),zoom),'actual visual capture did not use declared native scale')
                shots.append(shot)
            captures[def_]=shots
        tree=manifest['plants']['visual_'+V.TREE];tx,tz=tree['cell'];size=models[V.TREE]['size'];need(size and size>=3,'actual tree has no overhang to select')
        port.call('rimworld/frame_cell_rect',x=tx-4,z=tz-4,width=9,height=int(size)+8,paddingCells=0,rootSize=24.)
        def selected(x,z):
            port.call('rimworld/clear_selection');port.call('rimworld/click_cell',x=x,z=z);value=json.dumps(port.call('rimworld/get_selection_semantics'))
            return ('"'+tree['id']+'"') in value or ('"Thing_'+tree['id']+'"') in value
        overhang=dict(art_click=selected(tx,tz+3),beyond_click=selected(tx,tz+int(size)+2))
        port.call('rimworld/clear_selection');pawn=manifest['ids']['payload_ack'];x,z=manifest['rect'][:2]
        receipt=port.call('jawa/ordered_job',pawnId=pawn,jobDef='Goto',targetAX=x+55,targetAZ=z+107,waitTicks=0);port.advance(5)
        state=port.call('jawa/site_state');jobs={p['id']:p.get('job') for p in state.get('pawns',[])};overhang.update(ack=jobs.get(pawn),receipt=receipt)
        shape=[f for f in V._visual_offences(models,textures,{},{} ) if 'blind' not in f and 'art evaluation' not in f]
        shape+=V._overhang_offences(overhang)
        return dict(outcome='UNMEASURED',manifest=models,originals={d:manifest['plants']['visual_'+d] for d in models},textures=textures,native_graphics=raw,captures=captures,overhang=overhang,faults=shape,
                    blind=dict(outcome='UNMEASURED',command='python3 src/RimMandrake/LeaningScrub/loaded_payload_protocol.py visual --input <saved-visual-packet.json> --blind <fresh-subject-labels.json> --art <actual-art-evaluations.json>',why='fresh blind labels and actual art evaluations are separate readings of these original captures; no replay is needed'))
    finally:
        port.call('rimworld/clear_selection');port.call('rimworld/set_camera_zoom',rootSize=camera['rootSize'])
        port.call('rimworld/jump_camera_to_cell',x=camera['mapPosition']['x'],z=camera['mapPosition']['z'])


def recovery(port,manifest,baseline):
    import scene_recovery as R
    from scene_log_guard import Guard
    from types import SimpleNamespace
    V=validation();results=[]
    class RecoveryBridge:
        def __init__(self):self.fail_next=False
        def call(self,tool,**args):
            if tool=='rimworld/load_game_ready':
                if self.fail_next:
                    self.fail_next=False
                    return dict(success=False,message='controlled transport refusal before actual restore; recovery must remain open')
                port.reload(args['saveName'])
                # Procedure acknowledgement follows the real session loader's
                # checked native ready/settle/rearm steps, never a game verdict.
                return dict(success=True,saveName=args['saveName'],actual=port.call('rimworld/get_game_info'))
            return port.call(tool,**args)
    for fail in (False,True):
        port.reload(baseline);records=[];notes=[];bridge=RecoveryBridge()
        context=SimpleNamespace(session=bridge,anchor=tuple(manifest['rect'][:2]),_record=lambda *a:notes.append(a))
        checkpoint=R.Checkpoint(context,'payload_recovery_probe',V.CONCEPT,lambda *a:records.append(a),SETTINGS,'immediate')
        checkpoint.log_guard=Guard(context,'payload_recovery_probe')
        before=R._digest(bridge);old=port.get(SETTINGS,V.RECOVERY_SETTING);changed=13. if float(old)!=13. else 14.
        original_error=None
        try:
            port.call('jawa/mod_settings_field',typeName=SETTINGS,field=V.RECOVERY_SETTING,action='set',value=str(changed))
            need(float(port.get(SETTINGS,V.RECOVERY_SETTING))==changed,'actual recovery mutation was not observed')
            pawn=manifest['ids']['payload_ack'];x,z=manifest['rect'][:2]
            port.call('jawa/ordered_job',pawnId=pawn,jobDef='Goto',targetAX=x+55,targetAZ=z+107,waitTicks=0);port.advance(5)
            mutated=R._digest(bridge);need(mutated!=before,'actual recovery probe changed no captured game state')
            checkpoint.finish_observation();bridge.fail_next=fail
            restored=checkpoint.restore();first_records=copy.deepcopy(records);first_error=checkpoint.error
            if fail:
                need(restored is False and first_error and not any(r[0]=='scene-end' for r in first_records),'failed actual restore was closed or silently accepted')
                repaired=checkpoint.restore();need(repaired is True,'controlled failed recovery could not restore actual original save')
            else:
                repaired=restored;need(restored is True,'ordinary actual recovery failed: '+str(checkpoint.error))
            after=R._digest(bridge);need(after==before and any(r[0]=='scene-end' for r in records),'actual exact identity/settings/clock did not return')
            results.append(dict(failure_injected=fail,save=checkpoint.name,before=before,mutated=mutated,after=after,first_restored=restored,first_records=first_records,first_error=first_error,repaired=repaired,records=records,notes=notes,
                                bystanders=[manifest['ids']['recovery_inside'],manifest['ids']['recovery_outside']]))
        except BaseException as error:
            original_error=error;raise
        finally:
            try:
                port.call('jawa/mod_settings_field',typeName=SETTINGS,field=V.RECOVERY_SETTING,action='set',value=str(old))
                need(str(port.get(SETTINGS,V.RECOVERY_SETTING))==str(old),'actual recovery probe setting did not restore its captured prior')
            except BaseException as error:
                if original_error is not None:original_error.add_note('recovery probe setting restore failed: '+str(error))
                else:raise
    return dict(probes=results,faults=[])


def collect(session,staged):
    m=staged['manifest'];port=Port(session,m['rect']);info=port.map()
    need(_identity(info,m['map']['name'])==m['map'],'original saved payload map changed')
    baseline=session.id+'_payload_original';saved=port.save(baseline);observations={};original=None
    preview=dict(settings_off=dict(count=1,ticks=6000),settings_restore=dict(count=1,ticks=120),cuts=dict(count=1,ticks=6000),hatch=dict(branches=4,phase_limit=6000,early=1500,later=300),visual_ack=dict(count=1,ticks=5),recovery=dict(count=2,ticks=5),runtime_idle=dict(count=1,ticks=1200))
    print('saved loaded payload finite phase preview '+json.dumps(preview,sort_keys=True))
    def measure(name,fn):
        try:
            from saved_phase_runtime import phase
            with phase(session,'loaded.'+name):value=fn()
            faults=value.get('faults',[])
            value['outcome']='FAIL' if faults else value.get('outcome','PASS')
            observations[name]=value
        except (ValueError,P.Unmeasured,FLIGHTS.Unmeasured) as error:
            observations[name]=dict(outcome='UNMEASURED',why=str(error),faults=[],classification='scene_or_check',command='python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <free-game> --scene loaded_colony')
    try:
        measure('payload',lambda:loaded_manifest(port))
        V=validation();cast=m['cast']
        measure('native_cast',lambda:dict(observed=cast,faults=V._cast_offences(cast['roster'],cast['density'],cast['maps'],cast['control'])))
        measure('persistence',lambda:persistence(port,m))
        measure('cuts',lambda:cuts(port,m,baseline))
        measure('settings',lambda:settings(port,m,baseline))
        measure('hatch',lambda:hatch(port,m['hatch'],baseline))
        def acoustic_read():
            port.reload(baseline);r=m['acoustic']
            biome=port.defs(['BiomeDef/RM_LeaningScrub'],'modExtensions')[0]
            has='RM_AcousticPayloadExtension' in json.dumps(biome.get('fields',{}).get('modExtensions'))
            if not r['present']:
                log=port.call('jawa/drain_log',contains='AcousticScanner',errorsOnly=True,limit=2147483647)
                faults=[]
                if has:faults.append('scanner absent but loaded biome refers to acoustic extension')
                if log.get('messages'):faults.append('scanner absent but actual log names its unresolved types')
                return dict(outcome='FAIL' if faults else 'UNMEASURED',present=False,assembly=r['assembly'],biome=biome,log=log,faults=faults,
                            absent_arm='PASS' if not faults else 'FAIL',present_arm=dict(outcome='UNMEASURED',why='Acoustic Scanner is explicitly OFF LIST in the authorized small tier; actual scanner-present composition is required',command='python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <free-game> --scene loaded_colony',required_composition='authorized small tier containing mandrake.rm.acousticscanner',question='Conductor: authorize a scanner-present small tier or resolve the locked two-composition bar against the recorded optional-OFF-LIST policy; bar unchanged'))
            need(has,'scanner actually loaded without biome payload extension');pulses=[]
            with contextlib.ExitStack() as guards:
                for field,value in (('enabled',True),('requireLandedShip',False),('cooldownHours',0.),('rangeCells',20.)):
                    guards.enter_context(port.setting(V.SCANNER_SETTINGS,field,value))
                for station in r['stations']:pulses.append(acoustic(port,station))
            return dict(outcome='UNMEASURED',present=True,assembly=r['assembly'],biome=biome,pulses=pulses,faults=[f for p in pulses for f in p['faults']],absent_arm=dict(outcome='UNMEASURED',why='this actual composition contains scanner; requires separately loaded absent composition'))
        measure('acoustic',acoustic_read)
        measure('visual',lambda:visual(port,m,baseline))
        measure('recovery',lambda:recovery(port,m,baseline))
        def runtime():
            from loaded_payload_protocol import perf_faults,busy_work_faults
            port.reload(baseline)
            captured=getattr(session,'loaded_payload_inputs',{})
            map_id=captured.get('workload_map',m['map']['mapId'])
            perf_before=port.call('jawa/time_perf')
            with port.timer(1200,map_id) as measured:port.advance(1200)
            perf_after=port.call('jawa/time_perf')
            idle=measured['window'];busy=captured.get('busy_timing');work=captured.get('busy_work')
            faults=list(measured['faults'])+perf_faults(perf_before)+perf_faults(perf_after)
            if busy is not None:
                faults+=timing_faults(busy,map_id)
                faults+=V._runtime_refusals(idle,busy)
                if work is not None:faults+=busy_work_faults(work,busy)
            return dict(outcome='FAIL' if faults else 'UNMEASURED' if busy is None or work is None else 'PASS',idle=idle,idle_perf_before=perf_before,idle_perf_after=perf_after,busy=busy,actual_busy_work=work,original_workload_map=map_id,faults=faults,
                        why='actual original forty-colonist native job phase is timed between reloads; post-production calm sample reports native MeanTickTime beside raw component distribution; payload-only work is not that workload',advisory=True,
                        composition='saved joined colony: forty original colonists, actual useful haul/craft/claim work and actual staged map components; no claim of an identical old eight-turbine/twenty-fauna fixture')
        measure('runtime',runtime)
        observations['deferred']=dict(outcome='LATER',scope='later',scope_source='OWNER:1794835478275153823',checks=['sc_ruins','sc_camps'],acceptance=False,why='owner-deferred characterization only; no current-version generation/acceptance or raid staged')
        faults=sum(len(row.get('faults',[])) for row in observations.values());unmeasured=[name for name,row in observations.items() if row.get('outcome')=='UNMEASURED']
        print('saved loaded payload worst=%d native evidence faults limit=0 cases=%d'%(faults,len(observations)))
        evidence=dict(manifest=m,observations=observations,baseline=saved,phase_preview=preview,phases=port.phases,flight_preflights=getattr(port,'flight_checks',[]))
        return dict(loaded_payload=dict(value='FAIL' if faults else 'UNMEASURED' if unmeasured else 'PASS',evidence=evidence))
    except BaseException as error:original=error;raise
    finally:
        try:port.reload(baseline)
        except BaseException as error:
            if original is not None:original.add_note('loaded payload baseline restore failed: '+str(error))
            else:raise
