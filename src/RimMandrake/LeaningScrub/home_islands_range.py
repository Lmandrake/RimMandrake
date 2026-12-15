"""Untouched normal generation, original saved exit walkers, no mapgen in read."""
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
import home_growth_observation as G
import loaded_map_flights as FLIGHTS
from home_workload_range import Port,validation
from home_routes_range import _ids

BARS=('vine_islands','island_land')


def tiles(bay):
    value=bay.get('world_tiles')
    if value is None:
        text=os.environ.get('LSCRUB_ISLAND_TILES','')
        try:value=[int(n) for n in text.split(',') if n.strip()]
        except ValueError as exc:raise G.Unmeasured('island tiles must name actual map-free integer world tiles') from exc
    G.need(isinstance(value,list) and len(value)==3 and len(set(value))==3 and all(type(n) is int and n>=0 for n in value),'three distinct actual map-free world tiles are required')
    return value


def actual_start(frame):
    start=frame.get('start')
    G.need(frame.get('start_valid') is True and isinstance(start,list) and len(start)==2 and all(type(n) is int and 0<=n<250 for n in start),'actual generator start was not captured; no center substitute')
    return start


def layout(frame):return sorted((tuple(p['at']),p['def']) for p in frame['plants'])


def _generate(p,tile):
    r=p.call('jawa/world_tile_map_generate',tile=tile,suggestedMapParent='Settlement',faction='Player',biome='RM_LeaningScrub',sizeX=250,sizeZ=250,_rimBridgeTimeoutMs=600000)
    G.need(r.get('wasAlreadyGenerated') is False and type(r.get('mapId')) is int,'island generation input already had a map or returned no stable map identity')
    p.call('jawa/set_current_map',mapId=r['mapId']);frame=p.native()
    G.need(frame['map']==r['mapId'] and frame['tile']==tile,'native generated map/tile link differs')
    actual_start(frame);return frame


def _drop(p,frame,home):
    p.call('jawa/set_current_map',mapId=frame['map']);G.need(p.native()['map']==frame['map'],'disposable generation map identity changed before drop')
    reply=p.call('jawa/map_drop',notifyPlayer=False)
    G.need(reply.get('removedMap',{}).get('mapId')==frame['map'] and reply.get('mapCountAfter')==reply.get('mapCountBefore',0)-1,'disposable generation drop did not confirm its actual map')
    p.call('jawa/set_current_map',mapId=home)


def stage(session,bay):
    p=Port(session,bay['rect']);home=p.native()['map'];chosen=tiles(bay);records=[]
    V=validation();thicket,defs,rooms=V._island_defs()
    cfg=dict(share=float(p.get('venomvineIslandShare')),clearance=float(p.get('venomvineStartClearance')),
             min_cells=V.ISLAND_MIN_CELLS,rooms=rooms,thicket=thicket)
    try:
        with p.settings(modEnabled=True,venomvineIslandsEnabled=True):first=_generate(p,chosen[0])
        _drop(p,first,home)
        with p.settings(modEnabled=True,venomvineIslandsEnabled=False):off=_generate(p,chosen[0])
        _drop(p,off,home)
        with p.settings(modEnabled=True,venomvineIslandsEnabled=True):
            for tile in chosen:
                frame=_generate(p,tile);start=actual_start(frame)
                flight_cleanup=FLIGHTS.prune_current(p,frame['map'])
                physical=p.native()
                G.need(physical['plants']==frame['plants'] and actual_start(physical)==start and physical['tick']==frame['tick'],'native flyer cleanup changed original generated flora/start/clock')
                cast={f'ls_island_{tile}_{direction}':dict(kind='Colonist',faction='player',at=tuple(start)) for direction in ('north','south','east','west')}
                made=session.stage(cast=cast)
                walkers={direction:_ids(made[f'ls_island_{tile}_{direction}'])[0] for direction in ('north','south','east','west')}
                for pid in walkers.values():
                    for need in ('Food','Rest'):p.call('jawa/pawn_need',pawn=pid,action='need',need=need,level=1.)
                    p.call('jawa/set_draft',pawnId=pid,drafted=True)
                p.call('jawa/pen_pin',pawns=','.join(walkers.values()),includeHumanlike=True,restore=False,ticks=600000)
                records.append(dict(frame=frame,walkers=walkers,flight_cleanup=flight_cleanup,flight_preflight=FLIGHTS.require_clear(p)))
    finally:p.call('jawa/set_current_map',mapId=home)
    # Reproducibility is part of the island bar: read() scores a changed same-tile layout as FAIL. Staging keeps the
    # measured difference as evidence and never turns that reading into an UNRUN range (Steve1, 2026-12-13).
    a,b=layout(first),layout(records[0]['frame'])
    from collections import Counter
    gone,new=sorted(set(a)-set(b)),sorted(set(b)-set(a))
    regeneration=dict(same=a==b,first_plants=len(a),second_plants=len(b),only_first=len(gone),only_second=len(new),
        only_first_defs=dict(Counter(d for _,d in gone)),only_second_defs=dict(Counter(d for _,d in new)),
        only_first_cells=[list(c) for c,_ in gone[:40]],only_second_cells=[list(c) for c,_ in new[:40]])
    return dict(home=home,rect=list(bay['rect']),regeneration=regeneration,first=first,off=off,maps=records,cfg=cfg,world_tiles=chosen,
        range_maps=[dict(name='home.island.'+str(r['frame']['tile']),mapId=r['frame']['map'],tile=r['frame']['tile'],size=r['frame']['size'],biome=r['frame']['biome']) for r in records],bay_pawns=[pid for r in records for pid in r['walkers'].values()])


def _legacy(frame,exits):
    return dict(tile=frame['tile'],open=frame['open'],cells={tuple(p['at']):p['def'] for p in frame['plants']},start=actual_start(frame),exits=exits)


def _walk(p,pawn,target,map_id):
    initial=p.call('jawa/list_pawns',limit=10000).get('pawns',[]);row=next((r for r in initial if r.get('id')==pawn),None)
    G.need(row is not None,'original saved exit walker absent')
    before=[row['x'],row['z']];reply=p.call('jawa/ordered_job',pawnId=pawn,jobDef='Goto',targetAX=target[0],targetAZ=target[1],waitTicks=0)
    G.need(reply.get('accepted') is True,'actual player exit order refused')
    samples=[]
    for elapsed in range(0,6000,96):
        step=min(96,6000-elapsed);p.advance(step)
        rows=p.call('jawa/list_pawns',limit=10000).get('pawns',[]);found=[r for r in rows if r.get('id')==pawn]
        G.need(len(found)==1 and not found[0].get('dead') and not found[0].get('downed'),'original exit walker missing or incapacitated')
        got=found[0];sample=dict(tick=p.native()['tick'],at=[got['x'],got['z']],job=got.get('job'));samples.append(sample)
        if sample['at']==target:
            G.need(sample['at']!=before,'exit positive control never moved')
            return dict(reached=True,from_cell=before,target=target,samples=samples,elapsed=elapsed+step,map=map_id,pawn=pawn)
    return dict(reached=False,from_cell=before,target=target,samples=samples,elapsed=6000,map=map_id,pawn=pawn)


def read(session,staged):
    p=Port(session,staged['rect']);V=validation();evidence=dict(maps=[],regeneration=staged.get('regeneration'),off=staged['off'],first=staged['first'],phases=p.phases)
    try:
        FLIGHTS.require_clear(p)
        for record in staged['maps']:
            original=record['frame'];p.call('jawa/set_current_map',mapId=original['map'])
            loaded=p.native();G.need(loaded['map']==original['map'] and loaded['tile']==original['tile'] and actual_start(loaded)==actual_start(original),'saved generation identity/start changed')
            # The generated layout is read before staging cleanup. Its original
            # snapshot remains the mapgen evidence while natural ticks elapse.
            start=actual_start(original);targets=dict(north=[start[0],244],south=[start[0],5],east=[244,start[1]],west=[5,start[1]])
            walks={direction:_walk(p,record['walkers'][direction],target,original['map']) for direction,target in targets.items()}
            evidence['maps'].append(dict(original=original,loaded=loaded,walks=walks))
        maps=[_legacy(r['original'],{k:v['reached'] for k,v in r['walks'].items()}) for r in evidence['maps']]
        bad=V._island_offences(maps,_legacy(staged['off'],None),staged['cfg'])
        if layout(staged['first'])!=layout(staged['maps'][0]['frame']):bad.append('same-tile positive layout was not reproducible')
        evidence.update(worst=len(bad),limit=0,cases=sum(len(w['samples']) for r in evidence['maps'] for w in r['walks'].values()),faults=bad)
        value='FAIL' if bad else 'CAPTURED'
        evidence['visual_command']='python3 src/RimMandrake/rimflow/judge_beside.py look LeaningScrub live_game --sha <published commit> --scene sc_island_land --restage "<the command that staged this scene>"'
    except (G.Unmeasured,FLIGHTS.Unmeasured,KeyError,ValueError) as exc:value='UNMEASURED';evidence.update(why=str(exc),worst=None,limit=0,cases=sum(ph['ticks'] for ph in p.phases))
    finally:p.call('jawa/set_current_map',mapId=staged['home'])
    print('home islands worst=%s; limit=0; cases=%s'%(evidence.get('worst'),evidence.get('cases')),flush=True)
    return {bar:dict(value=value,evidence=evidence) for bar in BARS}
