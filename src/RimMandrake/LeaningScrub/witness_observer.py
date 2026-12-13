"""Read-only witness ledger reconstruction. Schema/range: evidence/wind_witness/range.md.

This is an observation instrument, not a production witness implementation. It
consumes independent perception/trace events, never a globally known target.
The caller compares debug/saved projections against these derived evidence edges.
"""
import copy
import math

# Starting adapter bounds from plan.md §Fire maker; configurable recorded settings.
DEFAULTS = dict(witness_range=24, trail_range=4, trail_age=2500, contact_age=600, enabled=True)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def point(p):
    require(isinstance(p, list) and len(p)==2 and all(type(x) is int for x in p), 'unreadable cell')
    return p


def visible(e, cell, map_id, radius):
    require(type(e['awake']) is bool and type(e['los']) is bool, 'unreadable perception')
    origin=point(e['cell']); target=point(cell)
    return e['awake'] and e['los'] and e['map']==map_id and math.dist(origin,target)<=radius


def reconstruct(events, settings=None):
    """Project each event without changing events or supplying game knowledge.

    seq is contiguous, tick nondecreasing. observe_act/contact supply independently
    observed maker cell/map. follow supplies the actual local physical trace and
    predecessor ID. reload supplies the actual saved target/evidence clock. A
    guessed maker is explicitly labeled and grants no justified target.
    """
    s=dict(DEFAULTS if settings is None else settings)
    require(set(s)==set(DEFAULTS) and type(s['enabled']) is bool, 'missing settings')
    require(all(type(s[k]) in (int,float) and math.isfinite(s[k]) and s[k]>=0 for k in s if k!='enabled'), 'invalid settings')
    require(isinstance(events,list) and bool(events), 'missing event channel')
    states={}; samples={}; out=[]; clock=-1
    for seq,e in enumerate(events):
        require(isinstance(e,dict) and type(e['seq']) is int and e['seq']==seq, 'lost/duplicated event')
        tick=e['tick']; observer=e['observer']; map_id=e['map']; kind=e['kind']
        require(type(tick) is int and tick>=0 and tick>=clock, 'invalid event clock')
        require(all(isinstance(v,str) and v for v in (observer,map_id,kind)), 'missing identity')
        clock=tick
        st=states.setdefault(observer,dict(status='lost',target=None,evidence_tick=None,map=map_id,link=None,maker=None,seen=None))
        if st['map']!=map_id or (st['evidence_tick'] is not None and tick-st['evidence_tick']>s['contact_age']) or not s['enabled']:
            st.update(status='lost',target=None,evidence_tick=None,link=None,maker=None,map=map_id,seen=None)
        if kind in ('observe_act','contact','sight'):
            maker=e['maker']; require(isinstance(maker,str) and maker and maker!=observer, 'invalid maker')
            seen=visible(e,e['maker_cell'],e['maker_map'],s['witness_range']) and s['enabled']
            if kind=='contact':
                seen=seen and st['status']=='trailed' and st['maker']==maker
            if kind=='sight':
                seen=seen and st['status'] in ('witnessed','trailed') and st['target']==maker
            if seen:
                if kind=='observe_act' and st['maker']!=maker:
                    st['link']=None
                status=st['status'] if kind=='sight' else 'witnessed' if kind=='observe_act' else 'trailed'
                st.update(status=status,target=maker,evidence_tick=tick,maker=maker,seen=point(e['maker_cell']))
        elif kind in ('follow','follow_contact'):
            tr=e['trace']
            require(isinstance(tr,dict) and isinstance(tr['id'],str) and bool(tr['id']) and
                    isinstance(tr['maker'],str) and bool(tr['maker']) and type(tr['tick']) is int and
                    0<=tr['tick']<=tick and isinstance(tr['map'],str), 'unreadable physical trace')
            point(tr['cell'])
            require(tr['id'] not in samples or samples[tr['id']]==tr, 'trace identity changed')
            previous=samples.get(st['link'])
            continuous=(st['link'] is None or (tr['prev']==st['link'] and previous is not None and
                        previous['maker']==tr['maker'] and previous['map']==tr['map'] and
                        0<=tr['tick']-previous['tick'] and math.dist(tr['cell'],previous['cell'])<=s['trail_range']))
            fresh=tick-tr['tick']<=s['trail_age']
            local=visible(e,tr['cell'],tr['map'],s['trail_range'])
            if continuous and fresh and local and s['enabled']:
                # The first trace after a sighting carries the identity only where the maker was seen (within the
                # local trail range): one isolated endpoint after a gap names nobody (plan.md witness bounds).
                joins=st['link'] is not None or (st['seen'] is not None and math.dist(st['seen'],tr['cell'])<=s['trail_range'])
                known=st['target'] if st['maker']==tr['maker'] and joins else None
                st.update(status='trailed',target=known,evidence_tick=tick,link=tr['id'],maker=tr['maker'])
                if kind=='follow_contact':
                    require(e['maker']==tr['maker'], 'contact actor differs from followed physical trail')
                    contact=dict(e,los=e['contact_los'])
                    require(visible(contact,e['maker_cell'],e['maker_map'],s['trail_range'])
                            and math.dist(point(e['maker_cell']),tr['cell'])<=1,
                            'identified maker without actual local contact')
                    st.update(target=e['maker'],seen=point(e['maker_cell']))
            else:
                st.update(status='lost',target=None,evidence_tick=None,link=None,maker=None,seen=None)
            samples[tr['id']]=copy.deepcopy(tr)
        elif kind=='guess':
            require(isinstance(e['maker'],str) and bool(e['maker']), 'missing guessed ID')
            if st['evidence_tick'] is None:st.update(status='guessed')
        elif kind in ('depart','evict'):
            st.update(status='lost',target=None,evidence_tick=None,link=None,maker=None,seen=None)
        elif kind=='reload':
            require(e['saved']=={k:st[k] for k in ('target','evidence_tick','link','maker','map','status')}, 'reload lost identity/clock/link')
        elif kind!='wait':
            raise ValueError('unknown event kind')
        out.append(dict(seq=seq,tick=tick,observer=observer,map=map_id,status=st['status'],target=st['target'],
                        evidence_tick=st['evidence_tick'],age=None if st['evidence_tick'] is None else tick-st['evidence_tick']))
    return out


def offences(events, display, settings=None):
    try:
        expected=reconstruct(events,settings)
        require(isinstance(display,list) and len(display)==len(expected), 'missing display stream')
        return [f'event {i}: debug ID/status/age disagrees with independent evidence' for i,(a,b) in enumerate(zip(expected,display)) if a!=b]
    except (ValueError,KeyError,TypeError,IndexError,OverflowError) as exc:
        return ['unreadable witness evidence: '+str(exc)]
