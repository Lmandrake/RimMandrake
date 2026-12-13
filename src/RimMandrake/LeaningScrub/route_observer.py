"""Read-only route ledger reconciliation, shared by offline checks and later live capture.

Inputs are normalized evidence, NOT game fields or a permission implementation. A collector
must supply independent cells and IDs at every tick, job lifecycle events, recalculations,
growth/damage and pre/post reload links. Missing channels never mean 'nothing happened'.
The existing bridge cast (JawaBenchCastCore.cs) supplies native job_start/job_end and pos/job
tracks; tokens and saved links require their own production instrument when implemented.
No function here calls the bridge, makes a job, changes a token or fills missing observations.
"""
import copy

CHANNELS = ('pawn', 'origin', 'steps', 'events', 'recalculations', 'growth', 'damage', 'token', 'reload')


def offences(trace, reference):
    """Name mismatches against an independent ledger and invalid permission at hazard cells.

    reference.steps records EVERY traversed cell in order (including stationary observations).
    Exact identity is the promise for pawn, job, tokens and saved links. Tick gaps may vary;
    absolute clocks and the full sequence must agree between the two independent readers.
    """
    bad = []
    if not isinstance(trace, dict) or not isinstance(reference, dict):
        return ['reference/trace must be objects']
    for key in CHANNELS:
        if key not in reference or key not in trace:
            bad.append(f'{key}: missing evidence channel')
        elif trace[key] != reference[key]:
            bad.append(f'{key}: trace disagrees with independent observation')
    steps = reference.get('steps')
    if not isinstance(steps, list) or len(steps) < 3:
        return bad + ['reference: interior cells not independently observed']
    try:
        previous = -1
        for step in steps:
            if step['tick'] < previous or len(step['cell']) != 2 or not step['job']:
                bad.append('reference: invalid tick/cell/job')
            previous = step['tick']
        # Every traversed cell, so consecutive cells touch (8-way). A sparser reading (a cast sampled less often than the
        # pawn moves) leaves cells unobserved where a hazard can hide: refuse it rather than pass the middle unseen.
        for a, b in zip(steps, steps[1:]):
            if max(abs(a['cell'][0] - b['cell'][0]), abs(a['cell'][1] - b['cell'][1])) > 1:
                bad.append('reference: unobserved interior cell between %s and %s' % (a['cell'], b['cell']))
        events = reference['events']
        if not events or events[0]['kind'] != 'start' or events[-1]['kind'] not in ('finish','cancel'):
            bad.append('reference: missing lifecycle endpoints')
        if len({(e['tick'],e['kind'],e['job']) for e in events}) != len(events):
            bad.append('events: duplicate lifecycle event')
        starts = {e['job']: e['tick'] for e in events if e['kind'] == 'start'}
        ends = {}
        for event in events:
            if event['kind'] in ('finish', 'cancel'):
                job, tick = event['job'], event['tick']
                ends[job] = min(ends.get(job, tick), tick)
        for step in steps:
            job, tick = step['job'], step['tick']
            in_lifetime = job in starts and starts[job] <= tick and (job not in ends or tick < ends[job])
            if not in_lifetime:
                bad.append('reference: cell lies outside the observed job lifetime')
            if not step['hazard']:
                continue
            token = reference['token']
            valid = (in_lifetime and reference['origin'] == 'ordered' and isinstance(token,dict)
                     and token.get('active') is True and token.get('pawn') == reference['pawn']
                     and token.get('job') == step['job'] and token.get('issued', step['tick']+1) <= step['tick']
                     <= token.get('expires',-1) and step['task'] in token.get('tasks',[])
                     and token.get('destination') == steps[-1]['cell'])
            if not valid:
                bad.append('permission: hazard cell has stale, foreign or absent chain token')
        saved = reference['reload']
        if saved['pawn'] != reference['pawn'] or saved['job'] not in starts or saved['token'] != reference['token']:
            bad.append('reload: saved pawn/job/token does not match active chain')
    except (KeyError, TypeError, ValueError, IndexError):
        bad.append('reference: malformed observation (no inferred defaults)')
    return bad


def fixtures():
    """96 generated regimes; geometry/clock/ID diversity, no claim about live coverage.

    4 lengths x 2 reflections x 3 translations/clocks x 4 lifecycle/origin arms.
    Numbers are fixture dimensions, not gameplay limits. Path endpoints have a middle.
    """
    for length in (3,4,8,17):
        for sign in (-1,1):
            for shift in (0,19,271):
                for mode in ('automatic','ordered','cancel','recalculate'):
                    pawn, job = f'Pawn{shift}', f'Haul#{length+shift}'
                    start = shift * 100
                    steps = [dict(tick=start+i, cell=[shift+sign*i,shift], job=job,
                                  hazard=(mode=='ordered' and i==length//2), task='haul')
                             for i in range(length)]
                    token = (dict(id=f'Token{shift}', pawn=pawn,job=job,active=True,issued=start,
                                  expires=start+length, tasks=['haul'], destination=steps[-1]['cell'])
                             if mode=='ordered' else None)
                    x = dict(pawn=pawn,origin='ordered' if mode=='ordered' else 'automatic',steps=steps,
                             events=[dict(tick=start,kind='start',job=job),
                                     dict(tick=start+length,kind='cancel' if mode=='cancel' else 'finish',job=job)],
                             recalculations=[dict(tick=start+1,job=job,reason='obstruction')],
                             growth=[dict(tick=start+1,cell=steps[1]['cell'],id='Vine1')],
                             damage=[dict(tick=start+1,pawn=pawn,source='Vine1',amount=1)],
                             token=token,reload=dict(pawn=pawn,job=job,token=copy.deepcopy(token)))
                    yield copy.deepcopy(x),copy.deepcopy(x)


def from_cast(rows, pawn, thing, alias, origin, supplement, cell_meta):
    """Decode real bridge cast tracks/taps; never copy cells from the independent ledger.

    Native keys come from JawaBenchCastCore.cs. Supplement channels are separately
    observed recalculations, growth, damage, permission and saved links. Cell metadata
    is an observed hazard/task census. Missing evidence raises ValueError.
    """
    required = ('recalculations','growth','damage','token','reload')
    if not rows or any(k not in supplement for k in required):
        raise ValueError('missing cast or supplemental production observations')
    seq=[r.get('n') for r in rows]
    if any(type(n) is not int for n in seq) or seq!=list(range(seq[0],seq[0]+len(seq))):
        raise ValueError('cast sequence lost a row')
    close=rows[-1]
    if close.get('rec')!='close' or close.get('dropped')!=0 or close.get('drained') is not True or close.get('rows')!=len(rows)-1:
        raise ValueError('cast incomplete or undrained')
    if any(r.get('rec') in ('fault','reconcile','link') for r in rows):
        raise ValueError('cast fault or identity replacement')
    out=dict(pawn=pawn,origin=origin,steps=[],events=[],**copy.deepcopy(supplement))
    active=None
    for row in rows:
        rec=row.get('rec')
        if rec in ('job_start','job_end') and row.get('alias')==alias:
            if row.get('thing')!=thing or not row.get('job'):
                raise ValueError('cast pawn/job identity unreadable')
            if rec=='job_start':
                if row.get('current') is not True:
                    continue
                active=row['job']
                kind='start'
            else:
                if row['job']!=active:
                    raise ValueError('cast ended a different job')
                kind='finish' if row.get('cond')=='Succeeded' else 'cancel'
            out['events'].append(dict(tick=row['tick'],kind=kind,job=row['job']))
        if rec=='track' and row.get('name')==alias+'.job':
            if row.get('st')!='ok' or row.get('v')!=active:
                raise ValueError('cast job track disagrees with lifecycle')
        if rec=='track' and row.get('name')==alias+'.pos':
            try:
                cell=[int(x) for x in row['v'].split(',')]
                if row.get('st')!='ok' or len(cell)!=2 or active is None:
                    raise ValueError()
                meta=cell_meta[tuple(cell)]
                out['steps'].append(dict(tick=row['tick'],cell=cell,job=active,
                                         hazard=meta['hazard'],task=meta['task']))
            except (KeyError,TypeError,AttributeError,ValueError):
                raise ValueError('cast cell/job observation unreadable') from None
    return out
