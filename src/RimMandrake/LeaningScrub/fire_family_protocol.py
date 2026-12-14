"""Recheck native fire-family packets; configured labels are never evidence."""
import copy
from collections import Counter

import fire_accountability_range as P
from property_witness_protocol import taking


def require(ok,why):
    if not ok:raise ValueError(why)


def original(packet,fixture,actor):
    n=packet['native']
    require(n['actor']==actor==fixture['actor'] and n['thing']==fixture['thing'] and n['map']==fixture['map'],
            'property packet substituted original actor/item/map')


def property_offences(result,manifest):
    bad=[]
    try:
        rows=result['arms'];require(isinstance(rows,list),'actual property arm packets missing')
        names=[r['name'] for r in rows]
        require(Counter(names)==Counter(P.ARMS),'property consumer did not retain exactly seven arms')
        by={r['name']:r for r in rows};actor=manifest['ids']['actor'];fixtures=manifest['fixtures']
        for name in ('humanlike_taking','animal_only','no_los','no_adapter'):
            row=by[name];fixture=fixtures['no_los' if name=='no_adapter' else name]
            original(row['packet'],fixture,actor)
            check=P.physical(name,row['packet'])
            if check['outcome']!='PASS':bad.append(name+': '+str(check))
        first=by['humanlike_taking']['packet'];controls=by['swapped_actor_tick']['controls']
        require(Counter(c['field'] for c in controls)==Counter(('actor','tick')),'actor/tick corruption controls missing')
        for control in controls:
            field=control['field'];mutant=control['packet']
            baseline=copy.deepcopy(mutant);baseline['event'][field]=first['event'][field]
            require(baseline==first and mutant['event'][field]!=first['event'][field],
                    'corruption control was not solely a copy of the actual observed receipt')
            if taking(mutant)['outcome']!='FAIL':bad.append('swapped_'+field+': corrupt receipt escaped the property consumer')
        expired=by['expired'];original(expired['packet'],fixtures['humanlike_taking'],actor)
        require(P.physical('humanlike_taking',expired['packet'])['outcome']=='PASS','expiry began without an actual humanlike report')
        age=result['actual_settings']['shared_trace_horizon']
        require(type(age) is int and 0<=age<=5000,'actual shared trail horizon unreadable')
        deadline=((expired['packet']['native']['tick']+age)//60+1)*60
        require(expired['deadline']==deadline,'expiry deadline differs from actual horizon and native prune')
        if P.expiry(expired['packet'],expired['later'],deadline)['outcome']!='PASS':bad.append('expired: current evidence survived its actual deadline')
        observed=by['fire_only_same_actor']['observation']
        if P.fire_reading(observed['before'],observed['after'],observed['raw'],actor)['outcome']!='PASS':bad.append('fire_only_same_actor: native fire and typed taking/fire attribution disagree')
        saved=result['serialization'];before=saved['before'];after=saved['after']
        require(before==after,'shared typed events/ages/identity changed through current-schema reload')
        require(saved['native_before']==saved['native_after'],'native property identity/perception/clock changed through reload')
        original(dict(native=saved['native_before']),fixtures['humanlike_taking'],actor)
        require(saved['native_before']==first['native'],'serialized native facts differ from the actual positive receipt')
        for key in ('acts','traces','contacts'):require(isinstance(before[key],list) and before[key],'positive taking serialization omitted actual '+key)
        require(before==first['after'],'serialized packet is not the actual positively witnessed taking result')
        for act in before['acts']:
            require(all(k in act for k in ('id','kind','tick','bookkeeping_maker','source','maker_cell_at_act','direct_observers')),'serialized act omitted native schema fields')
        for trace in before['traces']:
            require(all(k in trace for k in ('act','id','previous','tick','cell')),'serialized trace omitted native schema fields')
        for contact in before['contacts']:
            require(all(k in contact for k in ('observer','act','trace','identified','justified','cell')),'serialized contact omitted native schema fields')
    except (KeyError,TypeError,ValueError,IndexError) as ex:bad.append('property consumer evidence unreadable: '+str(ex))
    return bad


def late_offences(row,manifest):
    """-> (faults, unmeasured). The late observer follows an unidentified trail; identity taken while the maker stands
    more than one cell from the followed trace is a fault (normalize_witness: 'identified without physical contact').
    With no follow step where the maker stood in trail range but off the trace, the arm could not ask: unmeasured."""
    import math
    from collect_runtime_observers import normalize_witness
    try:
        actor=manifest['actor'];observer=row['observer']
        frames={f['tick']:{p['id']:p for p in f['pawns']} for f in row['motion']['frames']}
        radius=row['witness']['settings']['trail_range']
        try:normal=normalize_witness(row['witness'])
        except ValueError as ex:
            return (['late observer: '+str(ex)],[]) if 'identified without physical contact' in str(ex) else ([],['late observer evidence unreadable: '+str(ex)])
        if normal['outcome']!='PASS':return ['late observer: '+str(normal['faults'])],[]
        chances=0
        for e in normal['events']:
            if e.get('observer')!=observer or e.get('kind') not in ('follow','follow_contact') or e['tick'] not in frames:continue
            pawns=frames[e['tick']];maker=pawns[actor]['cell'];seer=pawns[observer]['cell']
            if math.dist(maker,e['trace']['cell'])>1 and math.dist(seer,maker)<=radius:chances+=1
        return [],([] if chances else ['the late observer never followed a trace with the maker in trail range and off the trace'])
    except (KeyError,TypeError,IndexError) as ex:
        return [],['late observer evidence unreadable: '+str(ex)]


def maker_offences(result,manifest):
    """Native fire callers + independent perception + jobs decide pursuit.

    This reads recordings; it never asks the mod which verdict it deserves.
    A Goto without a native successful pursuit is allowed in the no-event blaze
    control: it can be the separate, legitimate fire-convergence behaviour.
    """
    from collect_runtime_observers import normalize_witness
    bad={key:[] for key in ('staged','direct','reload','no_event')}
    try:
        herd=manifest['stampers'];actor=manifest['actor'];innocent=manifest['innocent'];mapid=manifest['map']
        require(len(herd)==3 and len(set(herd+[actor,innocent]))==5,'original maker/innocent/three herd identities missing')
        def motion(packet):
            require(packet['schema']==1 and packet['source']=='native_fire_observation' and packet['map']==mapid,'native fire recording origin/map changed')
            require(packet['active'] is False and packet['overflow'] is False and packet['failure'] is None,'native fire capture incomplete')
            frames=packet['frames'];ticks=[f['tick'] for f in frames]
            require(ticks and ticks==list(range(ticks[0],ticks[-1]+1)),'native movement frames dropped/duplicated')
            require(len(frames)<=P.LIMIT+180 and len(packet['calls'])<=20000,'native fire recording exceeds declared bounds')
            for frame in frames:
                require(frame['map']==mapid,'native movement map changed')
                pawns={p['id']:p for p in frame['pawns']}
                require(set(herd+[actor,innocent])<=set(pawns),'an original actor disappeared from native movement')
            return {f['tick']:f for f in frames}
        def qualified(frame):
            p={p['id']:p for p in frame['pawns']}
            return all(p[x]['kind']==manifest['kind'] and p[x]['marker'] is True and p[x]['wild'] is True and p[x]['alive'] is True and p[x]['awake'] is True and p[x]['downed'] is False and p[x]['mental'] is False for x in herd)
        def pursue(arm,packet,witness,positive):
            fs=motion(packet);normal=normalize_witness(witness)
            require(normal['outcome']=='PASS','native/shared witness disagreement: '+str(normal['faults']))
            wf={f['tick']:f for f in witness['raw']['frames']}
            nativeacts=witness['raw']['acts']
            if positive:
                require(qualified(next(iter(fs.values()))),'the original campaign herd is not available and marker-bound')
                require(any(a['kind']=='fire' and a['maker']==actor and a['map']==mapid and a['maker_present'] for a in nativeacts),'no actual original-maker fire act was captured')
            else:
                require(not nativeacts and all(not f['production']['acts'] and not f['production']['contacts'] for f in wf.values()),'no-event control contains a real event/contact')
                require(any(len(f['fires'])>=5 and all(not x['roofed'] and x['outdoors'] for x in f['fires']) for f in fs.values()),'no-event control never presented an open qualifying blaze')
            seen=set()
            pursuit_calls=[c for c in packet['calls'] if c['event']=='pursue']
            for call in pursuit_calls:
                require(call['event']=='pursue' and call['observer'] in herd and call['tick'] in fs,'pursuit caller is not an original-herd native frame')
                require(call['game_tick'] is True and call['map_tick'] is True,'pursuit called outside native tick/map component')
                require(type(call['returned']) is bool and type(call['destination_returned']) is bool,'pursuit return unreadable')
                if not positive:
                    require(not call['returned'] and not call['destination_returned'],'no-maker blaze pursued a pawn')
                    continue
                if not call['returned']:continue
                require(call['destination_returned'],'successful pursuit lacked actual shared destination')
                prod=wf[call['tick']]['production'];acts={a['id']:a for a in prod['acts']}
                contacts=[c for c in prod['contacts'] if c['observer']==call['observer'] and c['act'] in acts and acts[c['act']]['kind']=='fire']
                require(len(contacts)==1,'native pursuit lacked one actual typed fire contact')
                c=contacts[0];act=acts[c['act']]
                require(act['bookkeeping_maker']==actor and c['identified'] is True,'pursuit attributed the innocent/unknown actor')
                require(call['destination']==c['cell'] and call['visible_maker'] in (actor,None),'pursuit destination differs from actual justified maker location')
                melee=call.get('melee')
                if melee is not None:
                    require(melee['target']==actor==call['visible_maker'] and type(melee['returned']) is bool,'native melee attempt targeted an innocent/unseen actor')
                    require(melee['target_cell']==c['cell'] and max(abs(melee['attacker_cell'][k]-melee['target_cell'][k]) for k in (0,1))<=1,'native melee target was not the adjacent justified maker')
                    pawns={p['id']:p for p in fs[call['tick']]['pawns']}
                    require(all(max(abs(pawns[pid]['cell'][k]-cell[k]) for k in (0,1))<=1 for pid,cell in ((call['observer'],melee['attacker_cell']),(actor,melee['target_cell']))),'native melee positions contradict the independent movement frame')
                else:
                    require(call['job'] in ('Goto','AttackMelee'),'successful pursuit produced no actual movement/attack job')
                    require(call['job_target']==(actor if call['job']=='AttackMelee' else c['cell']),'native job chased the innocent or another destination')
                seen.add(call['observer'])
            require(set(herd)<=seen if positive else len(pursuit_calls)>=len(herd),'not every original herd member produced an actual pursuit/control call')
            if positive:
                import math
                first,last=next(iter(fs.values())),list(fs.values())[-1]
                start={p['id']:p for p in first['pawns']};end={p['id']:p for p in last['pawns']}
                targets={c['observer']:c['destination'] for c in pursuit_calls if c['returned']}
                require(any(math.dist(end[x]['cell'],targets[x])<math.dist(start[x]['cell'],targets[x]) for x in herd),'actual original herd did not move toward the observed pursuit destination')
        initial=motion(result['direct']['motion'])
        original_pawns={p['id']:p for p in next(iter(initial.values()))['pawns']}
        if not all(original_pawns[x]['alive'] and original_pawns[x]['awake'] and not original_pawns[x]['downed'] and not original_pawns[x]['mental'] for x in herd):bad['staged'].append('original three herd actors are unavailable')
        for arm in ('direct','reload','no_event'):
            try:
                row=result[arm]
                if arm=='reload':
                    require(row['before']==row['after'],'current-schema native identities/typed evidence/ages changed through reload')
                    saved=row['before'];require(saved['map']==mapid,'reload selected another map')
                    require(row['motion']['frames'][0]['tick']==saved['tick']+1,'post-reload pursuit was not observed after the saved clock')
                    require(any(c['event']=='pursue' and c['tick']>saved['tick'] and c['returned'] for c in row['motion']['calls']),'no actual resumed pursuit after reload')
                pursue(arm,row['motion'],row['witness'],arm!='no_event')
            except (KeyError,TypeError,ValueError,IndexError,StopIteration) as ex:bad[arm].append(str(ex))
    except (KeyError,TypeError,ValueError,IndexError,StopIteration) as ex:
        for arm in bad:bad[arm].append('maker evidence unreadable: '+str(ex))
    if isinstance(result,dict) and 'late' in result:
        bad['late'],bad['late_unmeasured']=late_offences(result['late'],manifest)
    return bad


def bias_offences(result,manifest):
    """Same statistical decider as the scene, from actual native ignitions."""
    import math
    bad=[]
    try:
        require(len(result['rounds'])==4 and len(set(result['seeds']))==4,'four distinct measured RNG regimes missing')
        require([r['rand'] for r in result['rounds']]==result['seeds'],'paired native RNG regime identities disagree')
        beds=manifest['beds'];require(len(beds)==16 and all(len(b['grass_ids'])==9 for b in beds),'original symmetric sixteen-bed manifest missing')
        counts={k:dict(hits=0,down=0,beds=set()) for k in ('on','off')};wind=None
        for round_ in result['rounds']:
            for arm in ('on','off'):
                v=round_['arms'][arm];native=v['native'];frames=native['frames'];ticks=[f['tick'] for f in frames]
                require(native['schema']==1 and native['source']=='native_fire_observation' and native['map']==manifest['map'],'spread capture native origin/map differs')
                require(native['active'] is False and native['overflow'] is False and native['failure'] is None,'native spread capture unfinished/overflowed')
                require(ticks and ticks==list(range(ticks[0],ticks[-1]+1)) and len(frames)<=6000,'native spread frames lost or exceed phase')
                require(v['actual_enabled'] is (arm=='on'),'actual enabled/disabled spread regimes differ')
                require(v['replay_open']['rec']=='open' and v['replay_open']['rand']==round_['rand'],'actual native replay-open state differs from paired regime')
                now=v['weather']['wind'];require(v['weather']['schema']==1 and str(v['weather']['map'])==manifest['map'],'actual native wind map changed')
                require(len(now)==2 and all(math.isfinite(x) for x in now) and math.hypot(*now)>.99,'actual native direction unreadable')
                if wind is None:wind=now
                require(wind==now,'paired first-neighbour geometry changed heading')
                centers=v['original_centers'];require(len(centers)==16 and set(centers.values())==set(range(16)),'native original-center IDs incomplete or aliased')
                selected=v['first_neighbours'];require(len(selected)==16 and {int(k) for k in selected}==set(range(16)),'not all sixteen original fuel beds produced an observed eligible first ignition')
                first={}
                tick_set=set(ticks)
                for call in native['calls']:
                    if call['event']!='spread' or call['game_tick'] is not True or call['tick'] not in tick_set:continue
                    index=centers.get(call['fire'])
                    if index is None or index in first:continue
                    cell=beds[index]['cell']
                    if call['cell']!=cell:continue
                    candidates={tuple(c['cell']) for c in call['candidates']
                                if type(c['chance']) in (int,float) and math.isfinite(c['chance']) and c['chance']>0}
                    for started in call['starts']:
                        target=started['cell']
                        if (started['returned'] is True and tuple(target) in candidates
                                and max(abs(target[k]-cell[k]) for k in (0,1))==1):
                            first[index]=(call,started)
                            break
                for index,row in selected.items():
                    index=int(index);call=row['call'];started=row['ignition'];cell=beds[index]['cell'];target=started['cell']
                    require(first.get(index)==(call,started),'counted ignition differs from the first eligible native ignition of bed %d' % index)
                    require(type(call['native_body']) is bool and str(call['rand_before']).isdigit() and str(call['rand_after']).isdigit(),'spread caller/RNG observations missing')
                    dx,dz=target[0]-cell[0],target[1]-cell[1]
                    counts[arm]['hits']+=1;counts[arm]['down']+=int(dx*wind[0]+dz*wind[1]>0);counts[arm]['beds'].add(index)
        n_down=sum(dx*wind[0]+dz*wind[1]>0 for dx in (-1,0,1) for dz in (-1,0,1) if dx or dz)
        require(type(result['actual_bias']) in (int,float) and math.isfinite(result['actual_bias']) and 0<=result['actual_bias']<=1,'actual production bias unreadable')
        for row in counts.values():row['beds']=len(row['beds'])
        from validation import _fire_bias_offences
        bad.extend(_fire_bias_offences(counts,n_down,result['actual_bias']))
    except (KeyError,TypeError,ValueError,IndexError) as ex:bad.append('native fire bias evidence unreadable: '+str(ex))
    return bad


def stamping_offences(positive,controls,manifest):
    """Real approach, native stomp and burning-source HP delta, with exclusions."""
    import math
    bad=[]
    try:
        herd=manifest['stampers'];source=manifest['source_numeric'];blaze=manifest['blaze']
        def inside(cell,rect,pad=0):
            x,z,w,h=rect;return x-pad<=cell[0]<x+w+pad and z-pad<=cell[1]<z+h+pad
        def frames(packet):
            n=packet['motion'];fs=n['frames'];ticks=[f['tick'] for f in fs]
            require(n['schema']==1 and n['source']=='native_fire_observation' and n['map']==manifest['map'],'native stamping origin/map differs')
            require(n['active'] is False and n['overflow'] is False and n['failure'] is None,'native stamping capture unfinished/overflowed')
            require(ticks and ticks==list(range(ticks[0],ticks[-1]+1)) and len(fs)<=6000,'stamping native movement frames lost or exceed phase')
            for f in fs:
                require(f['map']==manifest['map'],'stamping native frame changed map')
                pawns={p['id']:p for p in f['pawns']};require(set(herd)<=set(pawns),'original available herd disappeared')
                require(all(pawns[x]['kind']==manifest['kind'] and pawns[x]['marker'] and pawns[x]['wild'] and pawns[x]['alive'] and pawns[x]['awake'] and not pawns[x]['downed'] and not pawns[x]['mental'] for x in herd),'native stampers are unavailable or unbound')
            for a,b in zip(fs,fs[1:]):
                p={p['id']:p for p in a['pawns']};q={p['id']:p for p in b['pawns']}
                require(all(max(abs(p[x]['cell'][k]-q[x]['cell'][k]) for k in (0,1))<=1 for x in herd),'herd teleported between native ticks')
            for c in n['calls']:
                require(c['game_tick'] is True and c['tick'] in ticks,'stamping call outside actual recorded native ticks')
                if c['event'] in ('stomp','pursue'):require(c['map_tick'] is True and c['observer'] in herd,'stamp/pursuit outside native map component/original herd')
            return fs
        fs=frames(positive)
        require(any(len([f for f in row['fires'] if not f['roofed'] and f['outdoors'] and inside(f['cell'],blaze)])>=5 for row in fs),'no actual qualifying open blaze appeared')
        first={p['id']:p for p in fs[0]['pawns']}
        require(all(math.dist(first[x]['cell'],blaze[:2])>8 for x in herd),'approach began with the herd already beside the fire')
        for pid in herd:
            approach=[p for frame in fs for p in frame['pawns'] if p['id']==pid and p['job']=='Goto' and isinstance(p['job_target'],list) and inside(p['job_target'],blaze,6)]
            require(approach and any(math.dist(p['cell'],blaze[:2])<math.dist(first[pid]['cell'],blaze[:2]) for p in approach),'an original distant herd member never walked toward the actual blaze')
        stomps=[c for c in positive['motion']['calls'] if c['event']=='stomp' and c['destroyed'] is True]
        require(stomps,'no native tick stomp destroyed an actual fire')
        require(any(any(p['id']==source and p['hp']>{q['id']:q['hp'] for q in c['after']}.get(source,0) for p in c['before']) for c in stomps),'native stomp never damaged the original burning source')
        for c in stomps:
            earlier=[f for f in fs if f['tick']<c['tick'] and any(x['id']==c['fire'] and x['cell']==c['cell'] for x in f['fires'])]
            require(earlier,'native stomp substituted an unobserved original fire/cell')
            now=next(f for f in fs if f['tick']==c['tick'])
            require(not any(x['id']==c['fire'] for x in now['fires']),'destroyed native fire survived its stomp frame')
        require(set(controls)=={'roofed','subthreshold','disabled','overlay'},'stamping exclusion controls missing')
        for name,row in controls.items():
            fs=frames(row);calls=row['motion']['calls']
            if name=='roofed':require(any(len(f['fires'])>=5 and all(x['roofed'] and not x['outdoors'] and inside(x['cell'],manifest['roofed']) for x in f['fires']) for f in fs),'roof/enclosed control never presented its actual excluded fire cluster')
            elif name=='subthreshold':require(any(len(f['fires'])==4 and all(inside(x['cell'],manifest['subthreshold']) for x in f['fires']) for f in fs) and all(len(f['fires'])<=4 for f in fs),'subthreshold control absent or grew above the threshold')
            elif name=='disabled':require(any(len(f['fires'])>=5 for f in fs),'disabled control never presented a native blaze')
            else:
                require(all(not f['fires'] for f in fs),'overlay control created actual Fire things')
                before,after=row['fuel_before'],row['fuel_after']
                require(before['thing']==after['thing']==manifest['overlay'] and before['hasFuel'] and 0<=after['fuelAfter']<before['fuelAfter'],'original fueled-overlay control did not actually burn fuel')
            require(not any(c['event']=='pursue' and c['returned'] for c in calls),'excluded no-maker control produced a maker pursuit')
            if name!='subthreshold':require(not any(c['event']=='stomp' for c in calls),'roof/off/overlay exclusion produced an actual stomp')
            target=manifest.get(name,blaze)
            if name=='overlay':continue
            require(not any(p['id'] in herd and p['job']=='Goto' and isinstance(p['job_target'],list) and inside(p['job_target'],target,6) for f in fs for p in f['pawns']),'excluded blaze pulled a herd member into its ordinary convergence job')
    except (KeyError,TypeError,ValueError,IndexError,StopIteration) as ex:bad.append('native stamping evidence unreadable: '+str(ex))
    return bad
