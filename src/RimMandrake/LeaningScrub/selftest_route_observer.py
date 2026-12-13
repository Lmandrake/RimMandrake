"""The route instrument must reconstruct good trips and name corrupt evidence."""
import copy
import sys
try:
    from route_observer import offences, fixtures
except ImportError as e:
    print(f'FAIL: route observer absent: {e}')
    sys.exit(1)


def run():
    from route_observer import from_cast
    native = [dict(n=0,rec='open',tick=100),
              dict(n=1,rec='job_start',tick=100,alias='walker',thing=7,job='Haul#12',current=True),
              dict(n=2,rec='track',tick=100,name='walker.job',st='ok',v='Haul#12'),
              dict(n=3,rec='track',tick=100,name='walker.pos',st='ok',v='10,20'),
              dict(n=4,rec='track',tick=101,name='walker.pos',st='ok',v='11,20'),
              dict(n=5,rec='track',tick=102,name='walker.pos',st='ok',v='12,20'),
              dict(n=6,rec='job_end',tick=103,alias='walker',thing=7,job='Haul#12',cond='Succeeded'),
              dict(n=7,rec='close',tick=103,dropped=0,drained=True,rows=7)]
    supplement = dict(recalculations=[],growth=[],damage=[],token=None,
                      reload=dict(pawn='Pawn7',job='Haul#12',token=None))
    observed=from_cast(native,'Pawn7',7,'walker','automatic',supplement,{(10+i,20):dict(hazard=False,task='haul') for i in range(3)})
    assert observed['steps']==[dict(tick=100+i,cell=[10+i,20],job='Haul#12',hazard=False,task='haul') for i in range(3)]
    assert not offences(observed,copy.deepcopy(observed))
    for index in (1,2,3,4,6):
        broken=copy.deepcopy(native);broken.pop(index)
        try:
            got=from_cast(broken,'Pawn7',7,'walker','automatic',supplement,{(10+i,20):dict(hazard=False,task='haul') for i in range(3)})
            assert offences(got,observed), ('native dropped row',index)
        except ValueError:
            pass
    cases = 6
    missed = worst = 0
    for trace, reference in fixtures():
        original = copy.deepcopy((trace, reference))
        bad = offences(trace, reference)
        assert not bad, bad
        assert (trace, reference) == original, 'observer wrote its inputs'
        cases += 1
        def change(edit):
            t, r = copy.deepcopy((trace, reference))
            edit(t, r)
            return t, r
        corruptions = {
            'dropped cell': (lambda t,r: t['steps'].pop(1), 'steps'),
            'swapped job': (lambda t,r: t['steps'][1].update(job='Other#9'), 'steps'),
            'wrong pawn': (lambda t,r: t.update(pawn='OtherPawn'), 'pawn'),
            'endpoints only': (lambda t,r: t.update(steps=[t['steps'][0], t['steps'][-1]]), 'steps'),
            'clock reset': (lambda t,r: t['steps'][1].update(tick=-1), 'steps'),
            'lost recalculation': (lambda t,r: t.update(recalculations=[]), 'recalculations'),
            'lost growth': (lambda t,r: t.update(growth=[]), 'growth'),
            'lost damage': (lambda t,r: t.update(damage=[]), 'damage'),
            'saved link swap': (lambda t,r: t['reload'].update(job='Other#9'), 'reload'),
            'duplicate event': (lambda t,r: t['events'].append(dict(t['events'][0])), 'events'),
            'lost job end': (lambda t,r: t['events'].pop(), 'events'),
            'wrong token': (lambda t,r: t.update(token={'id':'stale'}), 'token'),
            'empty independent cells': (lambda t,r: r.update(steps=[]), 'reference'),
        }
        for label, (edit, expected) in corruptions.items():
            t,r = change(edit)
            got = offences(t,r)
            caught = any(expected in b for b in got)
            missed += not caught
            worst = max(worst, int(not caught))
            assert caught, (label,got)
            cases += 1
    # Stale/overbroad permission is a separate challenge, even if both streams agree.
    for edit in [lambda x: x['token'].update(expires=-1),
                 lambda x: x['token'].update(job='Other#9'),
                 lambda x: x['token'].update(pawn='OtherPawn'),
                 lambda x: x['token'].update(active=False),
                 lambda x: x['token'].update(tasks=[]),
                 lambda x: x['token'].update(destination=[-99,-99]),
                 # routine (automatic) work crossing a hazard cell is never permitted, even with a live token.
                 # Blind challenge LeaningScrub 0.1.0 cycle 1: planted PF_ROUTE_ACCEPTS_AUTOMATIC_ON_HAZARD survived.
                 lambda x: x.update(origin='automatic')]:
        t,r = next((a,b) for a,b in fixtures() if a['origin']=='ordered')
        edit(t); edit(r)
        assert any('permission' in b for b in offences(t,r)), offences(t,r)
        cases += 1
    # Both readers agree but sampled sparsely: the cells skip the interior ("only endpoints hide the dangerous middle").
    # Cast tracks are read once per sample of the run, not once per cell, so a gapped reference is a real production
    # reading. Blind challenge LeaningScrub 0.1.0 cycle 1, lane 1 row R_GAPPED_SAMPLING_REFUSED.
    for origin, keep in (('automatic', (0, 3)), ('automatic', (0, 1, 3)), ('automatic', (0, 2, 3)),
                         ('automatic', (0, 3, 4, 8, 16)), ('ordered', (0, 3)), ('ordered', (0, 2, 3))):
        t, r = next((copy.deepcopy(a), copy.deepcopy(b)) for a, b in fixtures()
                    if b['origin'] == origin and len(b['steps']) > max(keep))
        for x in (t, r):
            x['steps'] = [x['steps'][i] for i in keep]
        assert any('reference' in b and 'interior' in b for b in offences(t, r)), ('gapped sampling accepted', origin, keep, offences(t, r))
        cases += 1
    # A reference step whose cell is not a pair is a malformed observation: an offence, never a crash. The contiguity
    # check of c5c5e43071 indexed cell[1] before any guard, so a one-number cell raised IndexError out of offences().
    for short in ([], [3]):
        t, r = next((copy.deepcopy(a), copy.deepcopy(b)) for a, b in fixtures() if len(b['steps']) >= 3)
        r['steps'][1]['cell'] = short
        t['steps'] = copy.deepcopy(r['steps'])
        got = offences(t, r)
        assert any('reference' in b for b in got), ('a malformed cell gave no offence', short, got)
        cases += 1
    _, canceled = next((t, r) for t, r in fixtures() if r['origin'] == 'ordered' and len(r['steps']) == 4)
    canceled['events'][-1].update(tick=canceled['steps'][1]['tick'], kind='cancel')
    assert any('permission' in b for b in offences(copy.deepcopy(canceled), canceled)), canceled
    cases += 1
    print(f'route observer worst={worst} undetected corruptions; limit=0; cases={cases}; missed={missed}')
    return cases

if __name__ == '__main__':
    run()
