"""sc_rollbug observation checker and finite live driver.

No direct job-giver call, forced roll job, Bite call or food write is used. The
scripted offline game tests the driver, not RimWorld's production behavior.
"""
import contextlib
import json
import time
import uuid

CONTROLS = ('carrion_off', 'colony_off', 'unreachable')
PHASE_TICKS = 6000             # scenes.json sc_rollbug time_budget


def missing(data):
    phases = {r.get('phase') for r in data.get('rows', [])}
    return sorted({'baseline', 'carrying', 'interrupted', 'reload_carrying',
                   'delivered', 'reload_delivered', 'biting', 'finished'} - phases)


def offences(data, complete=True):
    """Read independently observed identities, production jobs and physical changes."""
    out=[]
    rows=data.get('rows', [])
    if complete and missing(data):out.append('missing phases: '+', '.join(missing(data)))
    corpse, bug, gear = data.get('corpse'), data.get('bug'), data.get('gear', [])
    if not corpse or not bug or not gear:out.append('fixture has no identified bug, corpse or gear')
    ticks=[r.get('tick') for r in rows]
    if any(v is None for v in ticks) or any(b<a for a,b in zip(ticks,ticks[1:])):
        out.append('clock moved backwards or is unreadable')
    for r in rows:
        phase=r.get('phase')
        if r.get('bug')!=bug or r.get('corpse')!=corpse:out.append('fixture identity changed')
        if phase in ('carrying','reload_carrying'):
            if r.get('carried')!=corpse or r.get('corpse_spawned') or r.get('job')!='RM_RollCarrion' or r.get('target')!=corpse:
                out.append('carrying has no attributed production job with the exact corpse')
        if phase=='interrupted' and (r.get('carried') is not None or not r.get('corpse_spawned')):
            out.append('interruption did not safely drop the exact corpse')
        if phase in ('delivered','reload_delivered','biting'):
            at,home=r.get('corpse_at'),r.get('larder')
            if not r.get('corpse_spawned') or at is None or home is None or sum((a-b)**2 for a,b in zip(at,home))>64:
                out.append('corpse did not arrive at the saved larder')
            if sorted(r.get('gear_ground', []))!=sorted(gear):out.append('stripped gear identity/count not conserved')
        if phase=='finished':
            if r.get('corpse_spawned') or r.get('carried') == corpse:
                out.append('finished corpse still exists on the ground or in the carry slot')
            if sorted(r.get('gear_ground',[]))!=sorted(gear):out.append('gear lost after final consumption')
    bites=[r for r in rows if r.get('phase')=='biting']
    if complete and (len({r.get('bites') for r in bites})<2 or any(r.get('bites',0)<=0 for r in bites)):
        out.append('progressive actual Bite body-part losses not observed')
    if complete and bites and rows:
        before=rows[0].get('food')
        if before is None or not any(r.get('food') is not None and r['food']>before for r in bites):
            out.append('actual consumption did not feed the rollbug')
    for name in CONTROLS:
        control=data.get('controls',{}).get(name)
        if not control:out.append('missing control '+name);continue
        if any(r.get('job')=='RM_RollCarrion' or r.get('carried') is not None or not r.get('corpse_spawned') for r in control):
            out.append('excluded corpse collected: '+name)
    return sorted(set(out))


class Unreadable(RuntimeError):
    pass


def _ok(reply, name):
    if not isinstance(reply,dict) or reply.get('success') is False:
        raise Unreadable('%s refused: %r'%(name,reply))
    return reply


def _paths(t, reads):
    """Never interpret an unread or unsupported path as a null value."""
    r=_ok(t.bridge_call('jawa/read_paths', reads=json.dumps(reads)), 'read_paths')
    values=r.get('values')
    if not isinstance(values,list) or len(values)!=len(reads):raise Unreadable('read_paths omitted values')
    for row,want in zip(values,reads):
        if row.get('state')!='ok' or row.get('of')!=want['of'] or row.get('path')!=want['path']:
            raise Unreadable('read_paths unread: %r'%row)
    return r.get('tick'),[r['v'] for r in values]


def _digest(t,V):
    """Save restoration verifies global identity census and live/static values.

    The recovery save restores terrain, roofs, pollution, zones, health, jobs,
    incidents and clocks. The digest adds independent state and identity reads;
    it is not a replacement for the save.
    """
    site=_ok(t.bridge_call('jawa/site_state'),'site_state')
    pawns=_ok(t.bridge_call('jawa/list_pawns',includeHealth=True,includeCorpses=True,limit=10000),'list_pawns')
    if pawns.get('truncated'):raise Unreadable('recovery pawn census truncated')
    tick,things=_paths(t,[{'of':'map','path':'listerThings.AllThings'}])
    settings={k:V._get_setting(t,k) for k in sorted(V.DEFAULTS)}
    return dict(tick=tick,site=site,pawns=pawns,things=sorted(things[0]),settings=settings,
                weather=_ok(t.bridge_call('jawa/weather_get'),'weather_get'),
                map=_ok(t.bridge_call('jawa/map_info'),'map_info'))


@contextlib.contextmanager
def _recovery(t,V):
    name='lscrub_rollbug_%d'%time.time_ns()
    before=_digest(t,V)
    V.SCENE_RECORD('scene-begin',V.CONCEPT,'--scene','sc_rollbug','--recovery',
                   'rimworld/load_game_ready saveName='+name+'; restore captured static settings and storyteller')
    _ok(t.bridge_call('rimworld/save_game',saveName=name),'save recovery')
    try:
        if before['pawns'].get('pawns'):
            raise Unreadable('rollbug phases require an empty disposable map; no populated-colony warp')
        yield name
    finally:
        _ok(V._scene_load(t,name),'load recovery')
        for k,v in before['settings'].items():V._set(t,k,v)
        story=before['site'].get('storyteller',{}).get('enabledAfter')
        home=before['site'].get('autoHome',{}).get('after')
        if story is None or home is None:raise Unreadable('captured storyteller or auto-home unreadable')
        _ok(t.bridge_call('jawa/site_state',storyteller='on' if story else 'off',autoHome='on' if home else 'off'),'restore statics')
        after=_digest(t,V)
        if after!=before:raise Unreadable('recovery digest differs; recovery remains open: '+name)
        V.SCENE_RECORD('scene-end',V.CONCEPT,'--scene','sc_rollbug')


def _snapshot(t,V,fixture,phase):
    bug,corpse=fixture['bug'],fixture['corpse']
    # These instance members are read in RM_ScrubDens.cs and bridge Cast.cs.
    # read_paths refuses a non-reviewed getter rather than executing it.
    fields=['CurJobDef','CurJob.targetA.Thing']
    tick,vals=_paths(t,[{'of':'thing:'+bug,'path':p} for p in fields])
    carried=getattr(t,'_rollbug_carried',None)
    rows=_ok(t.bridge_call('jawa/list_pawns',includeCorpses=True,includeHealth=True,limit=10000),'list_pawns').get('pawns',[])
    dead=next((p for p in rows if p.get('id')==fixture['inner']),None)
    bites=sum(h.get('def')=='MissingBodyPart' and h.get('lastInjury')=='Bite'
              for h in ((dead or {}).get('health') or {}).get('hediffs',[]))
    things=_ok(t.bridge_call('jawa/list_things',defName=fixture['corpse_def'],limit=10000),'corpse list').get('things',[])
    ball=next((p for p in things if p.get('id')==corpse),None)
    gear=[]
    for defname in fixture['gear_defs']:
        gear += [r['id'] for r in _ok(t.bridge_call('jawa/list_things',defName=defname,limit=10000),'gear list').get('things',[])
                 if r.get('id') not in fixture.get('prior_gear',[])]
    return dict(tick=tick,phase=phase,bug=bug,corpse=corpse,carried=carried,job=vals[0],target=vals[1],
                corpse_spawned=ball is not None,corpse_at=V._xz(ball),larder=fixture['larder'],
                bites=bites,food=V._food(t,bug),gear_ground=gear)


def _cast(t,V,fixture,limit=1,until=None):
    """Actual every-tick cast tracks read the carry slot, including held Things."""
    from check_scent import observe
    from scene_world import RealWorld
    try:
        rows,_,_=observe(t.session.call,fixture['bug'],None,
            'LeaningScrub.sc_rollbug.'+uuid.uuid4().hex,RealWorld().read_trace,
            limit=limit,until=until,expected_end='hit' if until else 'limit')
    except RuntimeError as ex:
        raise Unreadable(str(ex)) from ex
    from scene_hands import trace_fault
    fault=trace_fault(rows)
    if fault:raise Unreadable('rollbug cast trace incomplete: '+fault)
    closed=rows[-1] if rows else {}
    cast=closed.get('cast') or {}
    if cast.get('members')!=1 or cast.get('reconcile')!=[] or (cast.get('taps') or {}).get('dropped')!=0:
        raise Unreadable('rollbug cast census or taps incomplete')
    if any(r.get('rec') in ('fault','reconcile','link') for r in rows):raise Unreadable('rollbug trace fault or identity replacement')
    if closed.get('rec')!='close' or closed.get('dropped')!=0 or closed.get('drained') is not True:
        raise Unreadable('rollbug cast trace incomplete')
    carried=[r for r in rows if r.get('rec')=='track' and r.get('name')=='animal.carried']
    if not carried or any(r.get('st')!='ok' for r in carried):raise Unreadable('carry track unreadable')
    t._rollbug_carried=carried[-1].get('v')
    return rows


def _value(fixture,path,op,value):
    return {'cmp':[{'p':'value','of':'thing:'+fixture['bug'],'path':path},op,value]}


def _observe(t,V,fixture,phase,predicate):
    traces=[]
    if phase=='carrying':
        traces+=_cast(t,V,fixture,PHASE_TICKS,_value(fixture,'CurJobDef','==','RM_RollCarrion'))
        starts=[r for r in traces if r.get('rec')=='job_start' and r.get('def')=='RM_RollCarrion']
        if not any(r.get('giver')=='RM_JobGiver_RollCarrion' and r.get('current') is True for r in starts):
            raise Unreadable('no natural rollbug giver opportunity in %d ticks'%PHASE_TICKS)
        traces+=_cast(t,V,fixture,PHASE_TICKS,_value(fixture,'jobs.curDriver.CurToilIndex','>=',2))
    elif phase=='delivered':
        traces+=_cast(t,V,fixture,PHASE_TICKS,_value(fixture,'comp<RM_CompCarrionLarder>.ball','==',fixture['corpse']))
    else:
        traces+=_cast(t,V,fixture,PHASE_TICKS)
    row=_snapshot(t,V,fixture,phase)
    if not predicate(row):raise Unreadable('no natural opportunity for %s in %d ticks'%(phase,PHASE_TICKS))
    return row,traces


def _anatomy_parts(t, inner):
    """Count the actual fixture BodyDef tree before death, using fields only.

    RM_ScrubDens.cs reads body.corePart; RM_CompWoundLink.cs traverses
    BodyPartRecord.parts. The base fields def/race/body avoid method getters.
    Every successful bite removes a part, or destroys the core and corpse, so
    the observed part count supplies a finite phase budget without a guessed
    anatomy size. A window without a bite remains UNMEASURED.
    """
    pending=['def.race.body.corePart']
    total=0
    while pending:
        current,pending=pending,[]
        _,counts=_paths(t,[{'of':'thing:'+inner,'path':p+'.parts.Count'} for p in current])
        for path,count in zip(current,counts):
            if not isinstance(count,(int,float)) or count<0 or int(count)!=count:
                raise Unreadable('fixture anatomy child count unreadable')
            total+=1
            pending.extend(path+'.parts[%d]'%i for i in range(int(count)))
    return total


def _stage(t,V):
    """One corpse with a known weapon; only fixtures are killed or moved."""
    x,z=t.anchor
    prior_gear=[r['id'] for r in _ok(t.bridge_call('jawa/list_things',defName='Gun_Revolver',limit=10000),'prior gear').get('things',[])]
    bug=V._spawn(t,'RM_Rollbug',x,z)
    inner=V._spawn(t,'Colonist',x+10,z,faction='player')
    part_count=_anatomy_parts(t,inner)
    _ok(t.bridge_call('jawa/pawn_gear',pawn=inner,action='clear',clearWhat='all'),'clear generated fixture gear')
    _ok(t.bridge_call('jawa/pawn_gear',pawn=inner,action='equip',**{'def':'Gun_Revolver'}),'fixture gear')
    _,items=_paths(t,[{'of':'thing:'+inner,'path':'equipment.Primary'}])
    gear=[items[0]] if items[0] else []
    if not isinstance(gear,list) or not gear:raise Unreadable('no exact fixture gear identities')
    _ok(t.bridge_call('jawa/pawn_force_incapacitate',pawn=inner,action='kill'),'clean fixture death')
    # The corpse def and id are resolved from the real InnerPawn link, never guessed.
    candidates=_ok(t.bridge_call('jawa/thing_read',rect='%d,%d,3,3'%(x+9,z-1),members='InnerPawn'),'corpse identity').get('rows',[])
    corpse_rows=[r for r in candidates if (r.get('values') or {}).get('InnerPawn')==inner]
    corpse=corpse_rows[0]['id'] if len(corpse_rows)==1 else None
    if len(corpse_rows)!=1:raise Unreadable('exact corpse not found after fixture death')
    comp=_ok(t.bridge_call('jawa/comp_read',thing=bug,comp='RM_CompCarrionLarder',members='fallbackLarder'),'larder')
    home=None
    if home is None:
        import re
        match=re.fullmatch(r'\((-?\d+),\s*0,\s*(-?\d+)\)',str((comp.get('values') or {}).get('fallbackLarder')))
        if match:home=(int(match[1]),int(match[2]))
    if not home:raise Unreadable('larder position unreadable')
    return dict(bug=bug,inner=inner,corpse=corpse,corpse_def=corpse_rows[0]['defName'],gear=gear,
                gear_defs=['Gun_Revolver'],larder=home,prior_gear=prior_gear,part_count=part_count)


def run(t,V):
    """Kind B. Actual autonomous behavior, finite phases, no forced collection."""
    with V._comp(t,'rollbug_autonomous_carrion_identity_and_consumption'):
        if not V._live(t):return
        try:
            V._note(t,'rollbug phase budget',dict(ticks=PHASE_TICKS,
                control_phases=len(CONTROLS),sampling='every tick through cast tracks'))
            with _recovery(t,V) as name:
                # Save precedes pad mutation. Recovery reload restores the entire site.
                V._pad(t,'spawn')
                fixture=_stage(t,V)
                V._note(t,'rollbug measured anatomy phase budget',dict(parts=fixture['part_count'],bite_phases=fixture['part_count']))
                checkpoint=name+'_fixture'
                _ok(t.bridge_call('rimworld/save_game',saveName=checkpoint),'save fixture')
                _cast(t,V,fixture)
                baseline=_snapshot(t,V,fixture,'baseline')
                result=dict(fixture,rows=[baseline],controls={})
                for control in CONTROLS:
                    _ok(V._scene_load(t,checkpoint),'reset control')
                    if control=='unreachable':
                        at=baseline['corpse_at']
                        if at is None:raise Unreadable('baseline corpse position missing')
                        _ok(t.bridge_call('jawa/make_empty_room',rect='%d,%d,3,3'%(at[0]-1,at[1]-1),stuffDef='Steel'),'seal corpse')
                    field='rollbugTakesColonyCorpses' if control=='colony_off' else 'rollbugCarrionEnabled'
                    with V._setting(t,field,control=='unreachable'):
                        trace=_cast(t,V,fixture,PHASE_TICKS)
                        control_rows=[_snapshot(t,V,fixture,control)]
                        if any(r.get('rec')=='track' and r.get('name')=='animal.carried' and r.get('v') is not None for r in trace) or any(r.get('rec')=='job_start' and r.get('def')=='RM_RollCarrion' for r in trace):
                            V._fail('excluded corpse collected: '+control)
                        result['controls'][control]=control_rows
                _ok(V._scene_load(t,checkpoint),'reset collection')
                with V._setting(t,'rollbugCarrionEnabled',True),V._setting(t,'rollbugTakesColonyCorpses',True):
                    row,_=_observe(t,V,fixture,'carrying',lambda r:r['carried']==fixture['corpse'])
                    result['rows'].append(row)
                    _ok(t.bridge_call('jawa/stop_job',pawnId=fixture['bug'],mode='endcurrent',jobCondition='InterruptForced'),'interrupt carrying')
                    _cast(t,V,fixture)
                    result['rows'].append(_snapshot(t,V,fixture,'interrupted'))
                    row,_=_observe(t,V,fixture,'carrying',lambda r:r['carried']==fixture['corpse'])
                    result['rows'].append(row)
                    carrying=name+'_carrying'
                    _ok(t.bridge_call('rimworld/save_game',saveName=carrying),'save carrying')
                    _ok(V._scene_load(t,carrying),'reload carrying')
                    _cast(t,V,fixture)
                    result['rows'].append(_snapshot(t,V,fixture,'reload_carrying'))
                    row,_=_observe(t,V,fixture,'delivered',lambda r:r['corpse_spawned'] and r['carried'] is None and
                                   r['corpse_at'] is not None and V._dist(r['corpse_at'],fixture['larder'])<=8)
                    result['rows'].append(row)
                    delivered=name+'_delivered'
                    _ok(t.bridge_call('rimworld/save_game',saveName=delivered),'save delivered')
                    _ok(V._scene_load(t,delivered),'reload delivered')
                    _cast(t,V,fixture)
                    result['rows'].append(_snapshot(t,V,fixture,'reload_delivered'))
                    previous=row['bites']
                    for _ in range(fixture['part_count']):
                        row,_=_observe(t,V,fixture,'biting',lambda r:r['bites']>previous or not r['corpse_spawned'])
                        if not row['corpse_spawned']:
                            if row['carried'] == fixture['corpse']:
                                V._fail('corpse disappeared from the ground but remains in the carry slot')
                            row['phase']='finished';result['rows'].append(row);break
                        result['rows'].append(row);previous=row['bites']
                    finished=any(r.get('phase')=='finished' for r in result['rows'])
                    bad=offences(result,complete=finished)
                    V._note(t,'rollbug worst/limit/cases',dict(worst=len(bad),limit=0,cases=len(result['rows'])+sum(map(len,result['controls'].values())),offences=bad))
                    if bad:V._fail('; '.join(bad))
                    if not finished:
                        raise Unreadable('consumption observation budget exhausted after %d measured anatomy phases'%fixture['part_count'])
        except Unreadable as ex:
            V._unmeasured(t,str(ex))
