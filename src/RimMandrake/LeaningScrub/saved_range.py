"""Compose real original saved stations; each family retains its own native decider."""
import contextlib
import json
import os
import copy
import subprocess
import uuid
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
for folder in (HERE,HERE.parent/'Utils',HERE.parent/'rimflow'):
    if str(folder) not in sys.path:sys.path.insert(0,str(folder))
import fire_family_protocol as F_PROTOCOL
import fire_family_range as FIRE
import loaded_payload_range as PAYLOAD
import colony_walk_range as COLONY
import cane_heat_range as HEAT
import loaded_map_flights as FLIGHTS

COMMAND='python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <free-game> --scene '
VALUES=('PASS','CAPTURED','LATER','UNMEASURED','FAIL')


def need(ok,why):
    if not ok:raise ValueError(why)


def merge(*parts):
    out={}
    for part in parts:
        for bar,row in part.items():
            need(isinstance(row,dict) and row.get('value') in VALUES and row.get('evidence'),'unread native family result: '+bar)
            if bar in out:
                old=out[bar];out[bar]=dict(value=max((old['value'],row['value']),key=VALUES.index),evidence=[old['evidence'],row['evidence']])
            else:out[bar]=dict(row)
    return out


def complete(scene,readings,bars,split=None):
    """split: the scene's split_read.Split; a bar left unread after a read step raised names that error."""
    out=merge(readings)
    for bar in bars:
        if bar in out:continue
        if split is not None and split.errors:out[bar]=dict(split.unread(bar),command=COMMAND+scene)
        else:out[bar]=dict(value='UNMEASURED',evidence=dict(why='no original native recording decides '+bar,command=COMMAND+scene,bar=bar))
    return {bar:out[bar] for bar in bars}


def deferred_readings(bars,record=None):
    if record is None:record=json.loads((HERE.parents[2]/'design/concepts/LeaningScrub/record.json').read_text())
    inventory={r['id']:r for r in record['inventory']};out={}
    for bar in bars:
        row=inventory.get(bar,{})
        if row.get('scope')=='later':
            source=row.get('scope_source','');need(source.startswith('OWNER:'),'deferred scope lacks its recorded owner authority: '+bar)
            out[bar]=dict(value='LATER',evidence=dict(scope='later',scope_source=source,acceptance=False,record=row))
    return out


OWNER_FLIGHT=dict(crown_mob='sc_crown',crown='sc_crown',runway_bloom='sc_bloom',bloom='sc_bloom',shirrel_glide='sc_shirrel_flight',shirrel_flight_art='sc_shirrel_flight',shirrel_flight='sc_shirrel_flight')


def owner_flight_readings(scene,bars,readings):
    out=dict(readings)
    table=json.loads((HERE.parents[2]/'design/concepts/LeaningScrub/version/test_table.json').read_text())
    tests={r['id']:r for r in table['tests']} if isinstance(table.get('tests'),list) else table.get('tests',{})
    for bar in set(bars)&set(OWNER_FLIGHT):
        check=OWNER_FLIGHT[bar];need(check in tests,'owner flight command absent from actual test table: '+check)
        out[bar]=dict(value='UNMEASURED',evidence=dict(required_act='owner flight observation; this run never advances a flyer',command=tests[check]['command'],check=check,scene=scene,grounded_observations=out.get(bar),acceptance=False))
    return out


def owned_records(native,expected):
    maps=native.get('maps',[]);ids=[r.get('mapId') for r in maps]
    need(all(type(i) is int for i in ids) and len(ids)==len(set(ids)),'native map registry absent or duplicated')
    records=[]
    for slot in expected:
        found=[r for r in maps if r.get('tile')==slot['tile'] and r.get('size')==slot['size']]
        need(len(found)==1,'fresh owned map identity differs from measured slot: '+slot['name'])
        records.append(dict(slot,mapId=found[0]['mapId']))
    return records


def fire_readings(raw):
    e=raw['evidence'];m=e['manifest'];maker=m['maker'];prop=m['property']
    faults=F_PROTOCOL.maker_offences(e['maker'],maker)
    faults['property']=F_PROTOCOL.property_offences(e['property'],prop)
    faults['bias']=F_PROTOCOL.bias_offences(e['bias'],maker)
    faults['stamping']=F_PROTOCOL.stamping_offences(e['maker']['no_event'],e['stamping'],maker)
    parts=dict(bias=('downwind_fire','fire_bias'),stamping=('fire_stamping','stamping'),maker=('fire_maker_witness_trail','maker'))
    out={}
    for family,bars in parts.items():
        keys=('staged','direct','reload','no_event','property')+(('late',) if 'late' in faults else ()) if family=='maker' else (family,)
        need(all(k in faults and isinstance(faults[k],list) for k in keys),'native fire protocol omitted a required decision')
        bad=[f for k in keys for f in faults[k]]
        # The late observer arm that could not ask (no follow step off the trace) is unmeasured, never a pass.
        unread=faults.get('late_unmeasured',[]) if family=='maker' else []
        row=dict(value='FAIL' if bad else 'UNMEASURED' if unread else 'PASS',evidence=dict(family=family,faults=bad,unmeasured=unread,raw=e,worst=len(bad),limit=0,cases=len(keys)))
        out.update({bar:row for bar in bars})
    return out


SCENE_MODULES = {'weather_plain': 'weather_plain_range', 'home_routes_expedition': 'home_scene_range', 'vine_rooms': 'vine_rooms_range', 'sweetline_economy': 'sweetline_range', 'fire_accountability': 'fire_family_range', 'runway_ecology': 'ecology_range', 'loaded_colony': 'loaded_payload_range'}


def _module(name):
    import importlib
    if name not in SCENE_MODULES:
        raise ValueError('unknown original saved scene ' + str(name))
    return importlib.import_module(SCENE_MODULES[name])


def _spec():
    import range_live
    return range_live.config(HERE.parents[2],'LeaningScrub')


def _scene(name):
    rows=[r for r in _spec()['scenes'] if r['name']==name];need(len(rows)==1,'scene is absent or duplicated');return rows[0]


def _aux_stall(session,bay):
    import stall_forms_range as STALL
    import stage_map
    p=COLONY.Port(session,bay['rect']);home=PAYLOAD.Port(session,bay['rect']).map()['mapId']
    raw=os.environ.get('LSCRUB_STALL_TILE','');need(raw.isdigit(),'set measured map-free LSCRUB_STALL_TILE')
    receipt=PAYLOAD.Port(session,bay['rect']).call('jawa/world_tile_map_generate',tile=int(raw),biome='RM_LeaningScrub',sizeX=250,sizeZ=250)
    need(receipt.get('wasAlreadyGenerated') is False and type(receipt.get('mapId')) is int,'Stall auxiliary map was not freshly generated')
    try:
        p.call('jawa/set_current_map',mapId=receipt['mapId'])
        class Client:
            def call(self,tool,args,check=False):return p.call(tool,**args)
        stage_map.empty_map(Client(),250,250,lambda line:None)
        record=PAYLOAD._identity(PAYLOAD.Port(session,bay['rect']).map(),'stall_original')
        sub=dict(bay,name=bay['name']+'.stall',rect=[10,10,*STALL.SIZE])
        result=STALL.stage(session,sub)
        return result,record
    finally:p.call('jawa/set_current_map',mapId=home)


def prepare(session,spec):
    """Gated prior-source load before the driver's original maps exist."""
    import prior_save_acquisition as A
    import uuid
    A._gate()
    inputs=spec['preparation']['inputs'];need(len(inputs)==1,'source preparation needs its one declared original source record')
    record=json.loads((HERE.parents[2]/inputs[0]).read_text())
    folder=Path(session.run_dir);folder.mkdir(parents=True,exist_ok=True)
    installed=A.install_source(session,record,'LSCRUB_Prior_'+uuid.uuid4().hex)
    observed=A.add_to_loaded_small(session,installed,folder/'prior_addition.json')
    return dict(prior_addition=observed)


def _cell(at):
    if isinstance(at,list) and len(at)==2 and all(type(n) is int for n in at):return tuple(at)
    if isinstance(at,list) and all(isinstance(c,(list,tuple)) and len(c)==2 for c in at):return [tuple(c) for c in at]
    return at


@contextlib.contextmanager
def _tuple_cells(session):
    # The scene library takes a cell only as a tuple (x, z) or a list of tuples, and a rect only as a tuple; the scene
    # modules build cells as lists (Steve1, 2026-12-13: 'at is a cell (x, z) ... not [20, 24]'). One conversion here
    # serves every scene; a value of any other shape is passed on for the library to refuse.
    inner=getattr(session,'stage',None)
    if inner is None:yield;return
    own=vars(session).get('stage') if hasattr(session,'__dict__') else None
    def stage(**kw):
        for group in ('cast','things'):
            if isinstance(kw.get(group),dict):kw[group]={k:(dict(v,at=_cell(v['at'])) if isinstance(v,dict) and 'at' in v else v) for k,v in kw[group].items()}
        if isinstance(kw.get('terrain'),dict):
            kw['terrain']={k:(dict(v,rect=tuple(v['rect'])) if isinstance(v,dict) and isinstance(v.get('rect'),list) else v) for k,v in kw['terrain'].items()}
        return inner(**kw)
    session.stage=stage
    try:yield
    finally:
        if own is not None:session.stage=own
        else:
            try:del session.stage
            except AttributeError:pass


def stage(session,bay):
    with _tuple_cells(session):return _stage(session,bay)


def _stage(session,bay):
    name=bay['name'];module=_module(name)
    # Primary maps have already passed the driver's fresh-generation guard and
    # were emptied before the null. Validate exact native tile/size/ID again.
    import range_maps
    p=PAYLOAD.Port(session,bay['rect']);configured=range_maps.inputs(getattr(session,'range_spec',None) or _spec())
    original_map=PAYLOAD._identity(PAYLOAD.Port(session,bay['rect']).map(),name)
    cleanup=FLIGHTS.prune_owned(p,owned_records(FLIGHTS.census(p),configured))
    if name=='loaded_colony':
        import persistence_cycles
        proof=getattr(session,'range_preparation',{}).get('prior_addition')
        need(isinstance(proof,dict) and proof,'original actual prior-save addition must precede range staging')
        x,z,w,h=bay['rect'];need(w>=224 and h>=128,'payload and original colony need224x128 composite')
        payload=PAYLOAD.stage(session,dict(bay,name=name+'.payload',rect=[x,z,112,112]))
        colony=COLONY.stage(session,dict(bay,name=name+'.colony',rect=[x+120,z,96,96]))
        extension=persistence_cycles.stage_extension(session,colony['manifest'])
        # The cane heat rooms stand in the colony's south-east corner (colony x 64..95, z 3..15): east of the walk's lane
        # walls and expedition stacks (x <= 63), south of the production extension (z >= 26).
        heat=HEAT.stage(session,COLONY.Port(session,[x+120,z,96,96]),(x+120+64,z+2),'ls_heat_'+str(x)+'_'+str(z)+'_')
        result=dict(name=name,rect=list(bay['rect']),parts=dict(payload=payload,colony=colony,persistence=extension,heat=heat),prior_addition=proof,bay_pawns=payload['bay_pawns']+colony['bay_pawns']+list(heat['haulers'].values()),range_maps=payload.get('range_maps',[]))
    else:
        result=module.stage(session,bay)
        if name=='runway_ecology':
            import ripple_range as RIPPLE
            ripple=RIPPLE.stage(session,bay)
            # The sealed hunter variant is a full-world save: nothing stages
            # after it, including the separately measured Ripple auxiliary.
            stall,record=_aux_stall(session,bay)
            result=dict(name=name,rect=list(bay['rect']),parts=dict(ecology=result,ripple=ripple,stall=stall),bay_pawns=result['bay_pawns']+ripple['bay_pawns']+stall['bay_pawns'],range_maps=result.get('range_maps',[])+ripple['range_maps']+[record],stall_map=record)
    result.update(scene=name,flight_cleanup=cleanup,original_map=original_map)
    return result


@contextlib.contextmanager
def _on_stall(session,staged):
    p=PAYLOAD.Port(session,staged['rect']);home=p.map()['mapId'];old=getattr(session,'range_restore_scene',None)
    def restore():
        if callable(old):old()
        p.call('jawa/set_current_map',mapId=staged['stall_map']['mapId'])
    session.range_restore_scene=restore
    try:restore();yield
    finally:
        session.range_restore_scene=old
        if callable(old):old()
        else:p.call('jawa/set_current_map',mapId=home)


class TimedColonyPort(COLONY.Port):
    """Time the first real native phase, wholly between saved-game reloads."""
    def __init__(self,session,manifest):
        super().__init__(session,manifest['rect']);self.manifest=manifest;self.timing=None;self.work=None
    def _cast(self):
        ids=self.manifest['colonists'];need(len(ids)==len(set(ids))==40,'timing requires original forty-colonist cast')
        value=self.call('jawa/pawn_census',ids=','.join(ids),includeDead=True,limit=40)
        need(not value.get('truncated') and not value.get('readErrors') and {r.get('id') for r in value.get('pawns',[])}==set(ids),'actual timed original forty-worker census incomplete')
        return value
    def advance(self,ticks):
        if self.timing is not None:return super().advance(ticks)
        p=PAYLOAD.Port(self.session,self.rect);before=self._cast();perf_before=self.call('jawa/time_perf')
        with PAYLOAD.timing_window(p,ticks,p.map()['mapId']) as measured:super().advance(ticks)
        self.timing=measured['window'];self.work=dict(original_colonists=list(self.manifest['colonists']),before=before,after=self._cast(),perf_before=perf_before,perf_after=self.call('jawa/time_perf'),native_phase_ticks=ticks)


def _loaded(session,staged):
    import persistence_cycles
    parts=staged['parts'];old=getattr(session,'loaded_payload_inputs',None);inputs=dict(old or {})
    port=TimedColonyPort(session,parts['colony']['manifest']);inputs['workload_map']=PAYLOAD.Port(session,port.rect).map()['mapId']
    if staged.get('prior_addition') is not None:inputs['prior_addition']=staged['prior_addition']
    session.loaded_payload_inputs=inputs
    try:
        walk=COLONY.read(session,parts['colony'],port=port)['colony_walk']
        if port.timing is not None:inputs.update(busy_timing=port.timing,busy_work=port.work)
        inputs['production_cycles']=persistence_cycles.run(session,parts['colony']['manifest'],parts['persistence'])
        payload=PAYLOAD.read(session,parts['payload'])['loaded_payload']
        heat=HEAT.read(COLONY.Port(session,parts['colony']['manifest']['rect']),parts['heat']) if 'heat' in parts else None
        return loaded_readings(payload,walk,heat)
    finally:
        if old is None:del session.loaded_payload_inputs
        else:session.loaded_payload_inputs=old


def loaded_readings(payload,walk,heat=None):
    rows=payload['evidence']['observations'];out={}
    bindings=dict(native_cast=('biome_cast','native_cast'),cuts=('bark_wardens_removed','farmer_camps_removed','cuts'),settings=('settings',),hatch=('proximity_hatch',),acoustic=('acoustic_payload',),persistence=('save_aliases',))
    for part,bars in bindings.items():
        raw=rows.get(part);need(isinstance(raw,dict) and raw.get('outcome') in VALUES,'actual payload part unread: '+part)
        value='FAIL' if raw.get('faults') else raw['outcome']
        out.update({bar:dict(value=value,evidence=raw) for bar in bars})
    floors={}
    floor_bindings=dict(runtime=('floor_runtime',()),payload=('floor_payload',('cuts','native_cast')),recovery=('floor_recovery',('cuts',)),visual=('floor_visual',()))
    for part,(floor_id,bars) in floor_bindings.items():
        if part not in rows:continue
        raw=rows[part];need(isinstance(raw,dict) and raw.get('outcome') in VALUES,'actual payload floor unread: '+part)
        fval='FAIL' if raw.get('faults') else raw['outcome']
        floors[floor_id]=dict(value=fval,evidence=raw)
        for bar in bars:
            if bar in out:out[bar]=merge({bar:out[bar]},{bar:floors[floor_id]})[bar]
    # The joined walk's complete native transactions decide these overlapping
    # clauses. An unread or failed arm stays unread/failed for every clause.
    for bar in ('colony_walk','gale_turbines','smother_craft','smother_claim','sweetline_felt_bank','dependable_home_routes','ordered_crossing_policy','premium_dead_cane','dead_cane_fuel','cane_fuel'):
        out[bar]=walk
    # The walk reads fuel credit and burn but no heat: the cane heat rooms decide the heat clause of both cane bars.
    if heat is None:
        heat=dict(value='UNMEASURED',evidence=dict(why='saved colony lacks the cane heat rooms; rebuild the range',command=COMMAND+'loaded_colony'))
    for bar in ('cane_fuel','premium_dead_cane'):
        out[bar]=merge({bar:walk},{bar:heat})[bar]
    walk_value=walk['value']
    if 'floor_runtime' in floors:
        walk_value=max((walk_value,floors['floor_runtime']['value']),key=VALUES.index)
    colony_ev=dict(actual_walk=walk['evidence'],loaded_payload=payload['evidence'])
    if floors:colony_ev['floors']=floors
    out['colony_walk']=dict(value=walk_value,evidence=colony_ev)
    return merge(out)


def family_maps(session,staged):
    """Read the original stage registry, never infer ownership from presence."""
    import range_maps as M
    primary=staged.get('original_map');need(isinstance(primary,dict),'saved family lacks original primary map record; rebuild range')
    rows=[copy.deepcopy(primary)]+copy.deepcopy(staged.get('range_maps',[]));ids=[r.get('mapId') for r in rows]
    need(all(type(i) is int for i in ids) and len(ids)==len(set(ids)),'saved family map identities absent/duplicated')
    port=PAYLOAD.Port(session,staged['rect']);info=port.map()
    try:M.verify(primary,info)
    except ValueError as error:raise ValueError('saved original family map differs: '+str(error)) from error
    native=FLIGHTS.census(port);maps={m['mapId']:m for m in native['maps']}
    need(native['current_map']==primary['mapId'],'family reader did not select original primary map')
    for row in rows:
        need(all(key in row for key in ('tile','size','biome')) and maps.get(row['mapId'],{}).get('tile')==row['tile'] and maps.get(row['mapId'],{}).get('size')==row['size'],'retained auxiliary map missing/substituted')
    return rows


def family_flight_check(staged):
    """Keep the native per-tick grounded hunt contract; all other clocks clear."""
    import stall_forms_producer as P
    from scene import cond as c
    variant=staged.get('parts',{}).get('stall',{}).get('manifest',{}).get('hunter_variant') if staged.get('scene')=='runway_ecology' else None
    def check(session,until=None,limit=None,speed='Normal',record=None,rand=None):
        class Port:
            def call(self,tool,**args):return session._look(tool,**args)
        port=Port();native=FLIGHTS.census(port);bad=FLIGHTS.unsafe(native)
        if not bad or variant is None:return FLIGHTS.require_clear(port)
        need(isinstance(variant,dict) and variant.get('removed_from_main') is True and variant.get('capture_stopped') is True and variant.get('save') and variant.get('sha'),'unsafe native actor has no original sealed grounded sidecar')
        actor=variant.get('hunter');map_id=variant.get('map');original=staged.get('stall_map',{})
        need(type(map_id) is int and original.get('mapId')==map_id and native['current_map']==map_id and bad==[(map_id,actor)],'global unsafe census differs from sole original guarded hunter')
        info=port.call('jawa/map_info');need((info.get('mapId'),info.get('tile'),[info.get('sizeX'),info.get('sizeZ')],info.get('mapBiome'))==(map_id,original.get('tile'),original.get('size'),original.get('biome')),'guarded hunter original map changed')
        try:packet=P.edge(port,'Read')
        except P.Unmeasured as error:raise ValueError('native grounded capture unread: '+str(error)) from error
        frame=packet.get('frame',{});objects=frame.get('objects',[]);hunter=[r for r in objects if r.get('id')==actor]
        need(packet.get('active') is True and packet.get('capture') and packet.get('complete') is True and packet.get('failure') is None and packet.get('install_errors')==[] and packet.get('hunt_guard_ok') is True and packet.get('hunt_guard_fault') is None and packet.get('roles',{}).get('actor')==actor,'actual native HuntGuardOkay capture is not active/complete for original actor')
        need(frame.get('map')==map_id and frame.get('tick')==native['tick']==port.call('rimworld/get_game_info').get('ticksGame'),'guarded native map/clock channels differ')
        version=str(frame.get('game_version','')).split(' ')[0]
        need(version in P.NATIVE_HUNT_SOURCES and frame.get('game_assembly_mvid')==P.NATIVE_HUNT_SOURCES[version],'guarded native source identity is outside checked contract')
        need(len(hunter)==1 and hunter[0].get('def')=='RM_Zellik' and hunter[0].get('pawn') is True and hunter[0].get('grounded') is True and hunter[0].get('flight_capable') is True,'original guarded hunter is absent, changed or airborne')
        actual=[p for m in native['maps'] if m['mapId']==map_id for p in m['pawns'] if p['id']==actor]
        need(len(actual)==1 and actual[0].get('flying') is False and actual[0].get('flight_capable') is True,'global original hunter is already airborne or changed')
        need(isinstance(packet.get('events'),list) and not any(e.get('kind')=='flight_start' for e in packet['events']),'native flight violation already observed')
        tree,ticks=c.compile_until(until);guard=c.compile_until(c.value('static:'+P.EDGE,'Active.HuntGuardOkay')==False)[0]
        need(type(limit) is int and 0<limit<=6000 and speed=='Normal' and rand is None and ticks is None and isinstance(tree,dict) and isinstance(tree.get('any'),list) and guard in tree['any'],'clock lacks exact existing per-tick HuntGuardOkay OR stop and6000-tick bound')
        return native
    return check


def family_hooks(session,staged):
    owned=family_maps(session,staged)
    import saved_family_hooks as H
    root=HERE.parents[2];sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    published=H.L.J.published_commit(str(root),sha)
    need(isinstance(session.game,str) and session.game,'actual named Scene game absent')
    folder=Path(session.run_dir)/'saved_family_looks'/staged['scene']/uuid.uuid4().hex
    return H.SavedFamilyHooks(session,root,'LeaningScrub',published,session.game,staged['scene'],staged,folder,owned,flight_check=family_flight_check(staged))


def read(session,staged):
    import saved_look_join as JOIN
    hooks=family_hooks(session,staged)
    with hooks:rows=_read(session,staged)
    return JOIN.join(hooks,rows)


SPLIT_READ={'runway_ecology':'ecology, ripple and stall read apart; a part that raises loses only its own bars',
            'home_routes_expedition':'each part reads from the composite save loaded back; a part that raises loses its bars',
            'weather_plain':'each weather group reads apart; a group that raises loses only its own bars',
            'sweetline_economy':'family by family from the baseline save (sweetline_range.read); a family that raises loses its bars'}
def _takes_split(read):
    """A scene reader that reads in split_read steps names a `split` parameter (home_scene_range, weather_plain_range)."""
    import inspect
    try:return 'split' in inspect.signature(read).parameters
    except (TypeError,ValueError):return False


def _read(session,staged):
    import split_read as SR
    name=staged['scene'];split=SR.Split(keep_on_site=name=='runway_ecology')
    if name=='loaded_colony':rows=_loaded(session,staged)
    elif name=='runway_ecology':
        import stall_forms_range as STALL
        import ripple_range as RIPPLE
        ecology=split.run('ecology',_module(name).read,session,staged['parts']['ecology']) or {}
        ripple=split.run('ripple',RIPPLE.read,session,staged['parts']['ripple']) or {}

        def stall_read():
            with _on_stall(session,staged):return STALL.read(session,staged['parts']['stall'])
        stall=split.run('stall',stall_read) or {}
        if 'ribbon_route' in ecology:ecology['ribbonwhip_wind_concealment']=ecology['ribbon_route']
        rows=merge(ecology,ripple,stall)
        steps={**{b:'ecology' for b in ecology},**{b:'ripple' for b in ripple},**{b:'stall' for b in stall}}
        rows=split.mark(rows,steps)
    else:
        reader=_module(name).read
        rows=reader(session,staged,split=split) if _takes_split(reader) else reader(session,staged)
        if name=='fire_accountability':rows=fire_readings(rows['fire_family'])
    bars=_scene(name)['bars'];rows=merge(rows,deferred_readings(bars))
    rows=owner_flight_readings(name,bars,rows)
    return complete(name,rows,bars,split)
