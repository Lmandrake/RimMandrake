"""Collect production state and independent world/cast facts for observation bars.

Live start/stop/snapshot commands run only inside the landed live-plan pass,
under its named game lock. They stage no actors, orders, health or evidence.
Route/cast steps and witness LOS facts are independent of the production debug
projection; absent or incomplete inputs refuse rather than filling defaults.
"""
import argparse
import copy
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
EXPORT='RimMandrake.EnvironmentalHazards.RM_RuntimeEvidenceExports'
SETTINGS='RimMandrake.EnvironmentalHazards.RM_WitnessSettings'


def need(ok,why):
    if not ok:raise ValueError(why)


def decoded(reply):
    need(isinstance(reply,dict) and reply.get('success') is True,'bridge read failed')
    value=reply.get('result',reply.get('value'))
    if isinstance(value,dict):return value
    need(isinstance(value,str),'bridge omitted raw result')
    try:return json.loads(value)
    except json.JSONDecodeError:return value


def static(call,method,argument=''):
    return decoded(call('jawa/static_call',type=EXPORT,method=method,args=argument))


def capture_start(call,kind,subjects,frames):
    need(type(frames) is int and frames>0,'declare a positive capture length')
    method='StartRoute' if kind=='route' else 'StartWitness'
    separator=',' if kind=='route' else ';'
    reply=static(call,method,subjects+separator+str(frames))
    need(isinstance(reply,str) and reply.startswith('OK'),'capture start refused: '+str(reply))
    state=dict(kind=kind,subjects=subjects,declared_frames=frames)
    if kind=='witness':
        fields={'enabled':'enabled','witness_range':'witnessRadius','trail_range':'trailRadius',
                'trail_age':'traceHorizon','contact_age':'contactLoss'}
        settings={}
        for key,field in fields.items():
            r=call('jawa/mod_settings_field',typeName=SETTINGS,action='get',field=field)
            need(isinstance(r,dict) and r.get('success') is True and 'value' in r,'missing actual witness setting '+field)
            value=r['value']
            settings[key]=str(value).lower()=='true' if key=='enabled' else float(value)
        for field in ('modEnabled','fireStampEnabled'):
            r=call('jawa/mod_settings_field',typeName='RimMandrake.LeaningScrub.RM_LeaningScrubSettings',action='get',field=field)
            need(isinstance(r,dict) and r.get('success') is True and 'value' in r,'missing actual fire adapter switch '+field)
            settings['enabled']=settings['enabled'] and str(r['value']).lower()=='true'
        capacity=call('jawa/mod_settings_field',typeName=SETTINGS,action='get',field='maxEvents')
        need(isinstance(capacity,dict) and capacity.get('success') is True and 'value' in capacity,'missing actual evidence event capacity')
        settings['enabled']=settings['enabled'] and int(capacity['value'])>0
        state['settings']=settings
    return state


def capture_stop(call,state):
    raw=static(call,'StopRoute' if state['kind']=='route' else 'StopWitness')
    need(isinstance(raw,dict) and raw.get('active') is False and raw.get('overflow') is False,'capture missing, active or overflowed')
    return dict(state,raw=raw)


def normalize_route(raw,native,metadata,before,after):
    """Native cast supplies cells/job lifetimes; runtime supplies real scope.

    metadata is the scene's independent per-tick cell/damage/growth collection,
    never a copy of the runtime armed_contact field. before/after are actual
    ReadRouteState captures around the save/load action.
    """
    from route_observer import offences
    need(isinstance(raw,dict) and raw.get('overflow') is False and raw.get('active') is False,'route capture incomplete')
    frames=raw['frames']; need(len(frames)>=3,'route has no independently observable interior')
    pawn=metadata['pawn']; job=metadata['job']; alias=metadata['alias']; origin=metadata['origin']
    numeric_job=str(job.rsplit('#',1)[1]); thing=int(pawn)
    runtime=[r for r in frames if r.get('pawn')==pawn and r.get('job')==numeric_job]
    need(len(runtime)>=3,'runtime lost route frames or identity')
    ticks=[r['tick'] for r in runtime]
    need(ticks==list(range(ticks[0],ticks[-1]+1)),'runtime dropped/duplicated a tick')
    facts={r['tick']:r for r in metadata['cells']}
    need(len(facts)==len(metadata['cells']) and set(ticks)<=set(facts),'independent cell channel dropped ticks')
    events=[dict(tick=r['tick'],kind=r['kind'],job=job) for r in raw['events']
            if r.get('job')==numeric_job and r.get('kind') in ('start','finish','cancel')]
    need(events and events[0]['kind']=='start' and events[-1]['kind'] in ('finish','cancel'),'runtime lifecycle missing endpoints')
    native_events=[]; native_cells=[]; native_jobs={}
    need(native and native[-1].get('rec')=='close' and native[-1].get('dropped')==0
         and native[-1].get('drained') is True,'independent cast incomplete')
    need(native[-1].get('rows')==len(native)-1,'independent cast row count changed')
    for r in native:
        need(r.get('rec') not in ('fault','link','reconcile'),'independent cast identity changed')
        if r.get('rec') in ('job_start','job_end') and r.get('alias')==alias and r.get('job')==job:
            need(r.get('thing')==thing,'independent pawn identity changed')
            if r['rec']=='job_start' and r.get('current') is not True:continue
            native_events.append(dict(tick=r['tick'],kind='start' if r['rec']=='job_start' else
                                      'finish' if r.get('cond')=='Succeeded' else 'cancel',job=job))
        if r.get('rec')=='track' and r.get('name')==alias+'.job':
            need(r.get('st')=='ok','independent job read failed')
            native_jobs[r['tick']]=r.get('v')
        if r.get('rec')=='track' and r.get('name')==alias+'.pos' and r.get('tick') in facts:
            need(r.get('st')=='ok','independent position read failed')
            native_cells.append(dict(tick=r['tick'],cell=[int(v) for v in r['v'].split(',')]))
    steps=[]; independent=[]
    cells_by_tick={r['tick']:r for r in native_cells}
    need(set(ticks)<=set(cells_by_tick),'independent cast lost an interior cell')
    for r in runtime:
        tick=r['tick']; fact=facts[tick]
        need(fact['cell']==cells_by_tick[tick]['cell'],'independent cell sample disagrees with native cast')
        need(native_jobs.get(tick)==job,'independent job differs at an interior cell')
        need(type(fact['hazard']) is bool and fact['task'] in ('haul','travel'),'independent physical/task metadata malformed')
        steps.append(dict(tick=tick,cell=r['cell'],job=job,hazard=r['armed_contact'],task=fact['task']))
        independent.append(dict(tick=tick,cell=fact['cell'],job=job,hazard=fact['hazard'],task=fact['task']))
    tokens=[r['token'] for r in runtime if r['token'] is not None]
    token=None
    if tokens:
        t=tokens[0]
        need(all(x['pawn']==pawn and x['job']==numeric_job and x['active'] is True and
                 x['origin']==t['origin'] and x['destination']==t['destination'] and x['tasks']==t['tasks'] for x in tokens),
             'scope changed identity, tasks or destination')
        need(len(tokens)==len(runtime),'permission vanished inside its active chain')
        token=dict(id=':'.join((t['map'],pawn,numeric_job)),pawn=pawn,job=job,active=True,
                   issued=t['issued'],expires=events[-1]['tick'],tasks=t['tasks'],
                   destination=t['origin'],outbound=t['destination'])
    need((origin=='ordered')==(token is not None),'requested order type differs from actual scoped job')
    for snapshot in (before,after):
        need(snapshot['pawn']==pawn and snapshot['job']==numeric_job,'saved pawn/job link changed')
    need(before==after,'saved scope or token clock changed across actual reload')
    if token is not None:
        need(before['token'] is not None and before['token']['pawn']==pawn and before['token']['job']==numeric_job
             and before['token']['origin']==tokens[0]['origin'] and before['token']['destination']==tokens[0]['destination'],
             'saved token differs from actual chain')
    supplemental=dict(recalculations=metadata['recalculations'],growth=metadata['growth'],damage=metadata['damage'],
                      token=token,reload=dict(pawn=pawn,job=job,token=copy.deepcopy(token)))
    reference=dict(pawn=pawn,origin=origin,steps=steps,events=events,**copy.deepcopy(supplemental))
    trace=dict(pawn=pawn,origin=origin,steps=independent,events=native_events,**copy.deepcopy(supplemental))
    bad=offences(trace,reference)
    return dict(trace=trace,reference=reference,outcome='FAIL' if bad else 'PASS',worst=len(bad),limit=0,
                cases=len(steps),faults=bad)


def _actual_display(frame,observer,seq,settings):
    prod=frame['production']; now=frame['tick']; world=next(x for x in frame['world'] if x['observer']==observer)
    acts={a['id']:a for a in prod['acts']}
    cs=[c for c in prod['contacts'] if c['observer']==observer and acts.get(c['act'],{}).get('kind')=='fire']
    need(len(cs)<=1,'more than one active fire pursuit for observer')
    result=dict(seq=seq,tick=now,observer=observer,map=prod['map'],status='lost',target=None,evidence_tick=None,age=None)
    if not cs:return result
    c=cs[0]; acts={a['id']:a for a in prod['acts']}
    need(c['act'] in acts and 0<=c['justified']<=now,'orphan/future production evidence')
    a=acts[c['act']]
    if a['kind']!='fire':return result
    target=next((m for m in world['makers'] if m['act']==a['id']),None)
    if not settings['enabled'] or now-c['justified']>settings['contact_age'] or target is None or not target['present']:
        return result
    result.update(status='trailed' if c['trace']>=0 else 'witnessed',target=a['bookkeeping_maker'] if c['identified'] else None,
                  evidence_tick=c['justified'],age=now-c['justified'])
    return result


def normalize_witness(packet):
    """Independent act/LOS geometry yields events; actual contacts yield display.

    No function writes a target or asks the production observer to refresh one.
    Trail choices may vary; every changed choice still needs the actual local,
    fresh predecessor geometry, and direct acts cannot disappear from the stream.
    """
    from witness_observer import offences,reconstruct
    raw=packet['raw']; settings=packet['settings']
    need(raw.get('active') is False and raw.get('overflow') is False,'witness capture incomplete')
    frames=raw['frames']; need(frames,'missing independent perception frames')
    ticks=[f['tick'] for f in frames]
    need(ticks==list(range(ticks[0],ticks[-1]+1)),'perception frames dropped/duplicated ticks')
    observers=packet['subjects'].split(','); events=[]; display=[]; last_link={}; last_justified={}; last_act={}; last_cell={}
    native=raw['acts']; seen_native=set(); prior_acts={}
    for frame in frames:
        now=frame['tick']; prod=frame['production']; need(prod['tick']==now,'world and debug clocks differ')
        worlds={x['observer']:x for x in frame['world']}
        need(set(worlds)==set(observers),'independent observer census changed')
        acts={a['id']:a for a in prod['acts']}
        prior_acts.update(acts)
        for observer in observers:
            world=worlds[observer]; need(type(world['awake']) is bool and type(world['present']) is bool,'missing independent perception')
            new_native=[(i,a) for i,a in enumerate(native) if a['tick']==now and a['kind']=='fire' and (i,observer) not in seen_native]
            # At most one action per observer/tick is selected by the actual
            # typed store. Nonselected actions still have separate input rows.
            direct=[]
            for index,n in new_native:
                seen_native.add((index,observer))
                observed=next(x for x in n['observers'] if x['observer']==observer)
                matching=[a for a in acts.values() if a['tick']==n['tick'] and a['kind']=='fire' and
                          a['bookkeeping_maker']==n['maker'] and a['source']==n['source']]
                need(type(n['maker_present']) is bool,'missing independent maker presence')
                if settings['enabled'] and settings['trail_age']>=0 and n['maker_present']:
                    need(len(matching)==1,'native act absent, duplicated or swapped in production')
                else:
                    need(not matching,'disabled/absent maker still created production evidence')
                # Only a witnessed actor at the physical act source is an
                # ignition witness; inherited remote spread is not a new act.
                local=max(abs(n['maker_cell'][0]-n['source'][0]),abs(n['maker_cell'][1]-n['source'][1]))<=1
                event=dict(seq=len(events),tick=now,observer=observer,map=prod['map'],kind='observe_act',
                    maker=n['maker'],maker_cell=n['maker_cell'],maker_map=n['maker_map'],cell=observed['cell'],
                    awake=observed['awake'],los=observed['los_source'] and observed['los_maker'] and local and n['maker_present'])
                direct.append((event,n['production']))
            for e,event_projection in direct:
                e['seq']=len(events);events.append(e)
                # The native tap captures the actual debug projection after
                # the act. Never synthesize an intermediate passing display.
                at_event=dict(frame,production=event_projection)
                display.append(_actual_display(at_event,observer,len(events)-1,settings))
            cs=[c for c in prod['contacts'] if c['observer']==observer and acts.get(c['act'],{}).get('kind')=='fire']
            need(len(cs)<=1,'duplicate fire contacts')
            contact=cs[0] if cs else None
            if contact is not None and settings['enabled'] and settings['trail_age']>=0:
                used=acts[contact['act']]
                need(any(a['kind']=='fire' and a['tick']==used['tick'] and a['maker']==used['bookkeeping_maker']
                         and a['source']==used['source'] for a in native),
                     'production pursuit has no independently captured act')
            e=dict(seq=len(events),tick=now,observer=observer,map=prod['map'],kind='wait')
            if not world['present']:e['kind']='depart'
            elif contact is None and last_act.get(observer) in prior_acts and last_act[observer] not in acts:
                old=prior_acts[last_act[observer]]
                need(now-old['tick']>settings['trail_age'], 'fresh event disappeared without expiry evidence')
                e['kind']='evict'
            elif contact is not None:
                act=acts[contact['act']]; actor=next(m for m in world['makers'] if m['act']==act['id'])
                if not actor['present']:e['kind']='depart'
                elif contact['trace']>=0 and (last_link.get(observer)!=contact['trace'] or last_act.get(observer)!=contact['act']):
                    tr=next((t for t in prod['traces'] if t['id']==contact['trace']),None)
                    need(tr is not None and tr['act']==act['id'],'production trail points at another event')
                    if last_link.get(observer) is None or last_link[observer]<0:
                        origin=last_cell.get(observer,act['maker_cell_at_act'])
                        need(tr['previous']<0 and tr['cell']==origin,
                             'first physical trace is a disconnected endpoint')
                    geometry=next(x for x in world['trails'] if x['id']==tr['id'])
                    e.update(kind='follow',cell=world['cell'],awake=world['awake'],los=geometry['los'],
                        trace=dict(id=str(tr['id']),prev=None if tr['previous']<0 else str(tr['previous']),
                            maker=act['bookkeeping_maker'],tick=tr['tick'],map=prod['map'],cell=tr['cell']))
                elif contact['justified']!=last_justified.get(observer) and contact['identified']:
                    e.update(kind='sight',maker=actor['maker'],maker_cell=actor['maker_cell'],maker_map=prod['map'],
                             cell=world['cell'],awake=world['awake'],los=actor['los'])
            prior=reconstruct(events,settings)[-1] if events else None
            events.append(e)
            already_known=prior is not None and contact is not None and prior['target']==acts[contact['act']]['bookkeeping_maker']
            if e['kind']=='follow' and contact['identified'] and not already_known:
                act=acts[contact['act']]; actor=next(m for m in world['makers'] if m['act']==act['id'])
                need(math.dist(actor['maker_cell'],e['trace']['cell'])<=1 and actor['los'],'identified without physical contact')
                e.update(kind='follow_contact',maker=actor['maker'],maker_cell=actor['maker_cell'],maker_map=prod['map'],
                         contact_los=actor['los'])
            # The final output for each actual sample is always the actual
            # production debug record; inferred projections never replace it.
            display.append(_actual_display(frame,observer,len(events)-1,settings))
            if contact is not None:
                last_link[observer]=contact['trace'];last_justified[observer]=contact['justified'];last_act[observer]=contact['act'];last_cell[observer]=contact['cell']
    bad=offences(events,display,settings)
    return dict(events=events,display=display,outcome='FAIL' if bad else 'PASS',worst=len(bad),limit=0,cases=len(display),faults=bad)


def _load(path):
    return json.loads(Path(path).read_text())


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation',choices=['start','stop','route-state','route-check','witness-check'])
    p.add_argument('--kind',choices=['route','witness']);p.add_argument('--game',default='ArchBig')
    p.add_argument('--subjects');p.add_argument('--frames',type=int);p.add_argument('--state');p.add_argument('--input')
    p.add_argument('--cast');p.add_argument('--metadata');p.add_argument('--before-save');p.add_argument('--after-load');p.add_argument('--out',required=True)
    a=p.parse_args(argv)
    try:
        if a.operation=='witness-check':out=normalize_witness(_load(a.input))
        elif a.operation=='route-check':out=normalize_route(_load(a.input)['raw'],_load(a.cast),_load(a.metadata),_load(a.before_save),_load(a.after_load))
        else:
            sys.path.insert(0,str(HERE.parent/'Utils'))
            from scene_world import bridge
            b=bridge(a.game)
            try:
                call=lambda tool,**kw:b.call(tool,kw)
                if a.operation=='start':out=capture_start(call,a.kind,a.subjects,a.frames)
                elif a.operation=='stop':out=capture_stop(call,_load(a.state))
                else:
                    out=static(call,'ReadRouteState',a.subjects)
                    need(isinstance(out,dict) and 'token' in out,'route state read failed')
            finally:b.close()
        Path(a.out).parent.mkdir(parents=True,exist_ok=True)
        Path(a.out).write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
        if isinstance(out,dict) and 'outcome' in out:
            print('runtime observer worst=%s; limit=0; cases=%s; outcome=%s'%(out['worst'],out['cases'],out['outcome']))
            return 0 if out['outcome']=='PASS' else 1
        print('recorded '+str(Path(a.out).resolve()));return 0
    except (ValueError,KeyError,TypeError,StopIteration,IndexError) as ex:
        Path(a.out).write_text(json.dumps(dict(outcome='UNMEASURED',why=str(ex),worst=None,limit=0,cases=0),indent=2)+'\n')
        print('runtime observer UNMEASURED: '+str(ex));return 1


if __name__=='__main__':sys.exit(main())
