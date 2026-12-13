"""Independent expected readings and corrupt-stream challenges for witness_observer."""
import copy
import itertools
from witness_observer import offences, reconstruct, DEFAULTS


def event(kind, tick=100, **kw):
    return dict(seq=0,tick=tick,observer='observer',map='map1',kind=kind,**kw)


def sight(kind='observe_act', tick=100, distance=1, **kw):
    return event(kind,tick,cell=[0,0],maker='maker',maker_cell=[distance,0],maker_map='map1',awake=True,los=True,**kw)


def trace(tick=100, age=0, distance=1, ident='trace1', prev=None):
    return event('follow',tick,cell=[0,0],awake=True,los=True,
                 trace=dict(id=ident,prev=prev,maker='maker',tick=tick-age,cell=[distance,0],map='map1'))


def expected(events, readings):
    return [dict(seq=i,tick=e['tick'],observer=e['observer'],map=e['map'],status=status,target=target,
                 evidence_tick=clock,age=None if clock is None else e['tick']-clock)
            for i,(e,(status,target,clock)) in enumerate(zip(events,readings))]


def check(events, readings, settings=None):
    for i,e in enumerate(events):e['seq']=i
    before=copy.deepcopy(events);display=expected(events,readings)
    assert not offences(events,display,settings),(events,readings,offences(events,display,settings))
    assert events==before,'observer mutated independent evidence'
    bad=copy.deepcopy(display);bad[-1]['target']='innocent'
    assert offences(events,bad,settings),'omniscient/swapped display accepted'
    return len(events)+1


def run():
    cases=0
    # Explicit oracle, not values produced by reconstruct. Dense neighborhoods of limits.
    for clock,offset,sign in itertools.product((0,100,2000000000),(0,37),(-1,1)):
        for distance,awake,los,same_map in itertools.product((0,23,24,25),(False,True),(False,True),(False,True)):
            e=sight(tick=clock,distance=distance)
            e.update(cell=[offset,offset],maker_cell=[offset+sign*distance,offset],awake=awake,los=los,maker_map='map1' if same_map else 'map2')
            good=awake and los and same_map and distance<=24
            cases+=check([e],[('witnessed','maker',clock) if good else ('lost',None,None)])
    for distance,age,los in itertools.product((0,3,4,5),(0,2499,2500,2501),(False,True)):
        e=trace(tick=5000,age=age,distance=distance);e['los']=los
        good=distance<=4 and age<=2500 and los
        cases+=check([e],[('trailed',None,5000) if good else ('lost',None,None)])
    for age in (599,600,601):
        cases+=check([sight(),event('wait',100+age)], [('witnessed','maker',100),('witnessed','maker',100) if age<=600 else ('lost',None,None)])
    for kind in ('depart','evict'):
        cases+=check([sight(),event(kind,101)],[('witnessed','maker',100),('lost',None,None)])
    cases+=check([event('guess',maker='maker')],[('guessed',None,None)])
    cases+=check([trace(),sight('contact',101)],[('trailed',None,100),('trailed','maker',101)])
    # Eight-way ground motion is valid; a local trace can span the declared acquisition range.
    for destination in ([2,1],[4,0]):
        next_trace=trace(101,ident='trace2',prev='trace1');next_trace['trace']['cell']=destination
        cases+=check([trace(distance=0),next_trace],[('trailed',None,100),('trailed',None,101)])
    for broken in ('gap','jump','maker','map','clock'):
        first=trace();second=trace(101,ident='trace2',prev='trace1',distance=2)
        if broken=='gap':second['trace']['prev']='missing'
        if broken=='jump':second['trace']['cell']=[6,0];second['cell']=[6,0]
        if broken=='maker':second['trace']['maker']='innocent'
        if broken=='map':second['trace']['map']='map2'
        if broken=='clock':first['trace']['tick']=100;second['trace']['tick']=99
        cases+=check([first,second],[('trailed',None,100),('lost',None,None)])
    cases+=check([sight(),trace(101),trace(102,ident='trace2',prev='trace1',distance=2)],
                 [('witnessed','maker',100),('trailed','maker',101),('trailed','maker',102)])
    # One isolated endpoint after a gap cannot carry the witnessed identity (plan.md: "A continuous trail can maintain
    # contact; one isolated endpoint after a gap cannot"). An unlinked trace far from where the maker was seen is
    # followed (trailed) but names nobody. Blind challenge LeaningScrub 0.1.0 cycle 1, row W_ISOLATED_ENDPOINT_AFTER_GAP.
    far=trace(500,ident='trace9');far['cell']=[200,200];far['trace']['cell']=[201,200]
    cases+=check([sight(),far],[('witnessed','maker',100),('trailed',None,500)])
    near=trace(500,ident='trace9',distance=4)
    cases+=check([sight(distance=1),near],[('witnessed','maker',100),('trailed','maker',500)])
    # Anchor spatial gap on maker_cell (not observer cell) at trail_range, expire contact_age on follow,
    # and refuse an unlinked endpoint after an active witnessed trail.
    cases+=check([sight(distance=20),trace(500,ident='trace9',distance=1)],[('witnessed','maker',100),('trailed',None,500)])
    step5=trace(500,ident='trace9');step5['cell']=[2,0];step5['trace']['cell']=[6,0]
    cases+=check([sight(distance=1),step5],[('witnessed','maker',100),('trailed',None,500)])
    cases+=check([sight(tick=100,distance=1),trace(tick=701,ident='trace9',distance=1)],[('witnessed','maker',100),('trailed',None,701)])
    cases+=check([sight(),trace(101),far],[('witnessed','maker',100),('trailed','maker',101),('lost',None,None)])
    new_maker=sight(tick=101);new_maker['maker']='maker2'
    new_trace=trace(102,ident='trace2');new_trace['trace']['maker']='maker2'
    cases+=check([trace(),new_maker,new_trace],
                 [('trailed',None,100),('witnessed','maker2',101),('trailed','maker2',102)])
    other=sight(tick=101);other['maker']='maker2'
    cases+=check([sight(),other],[('witnessed','maker',100),('witnessed','maker2',101)])
    other['observer']='observer2'
    cases+=check([sight(),other,event('wait',102)], [('witnessed','maker',100),('witnessed','maker2',101),('witnessed','maker',100)])
    moved=event('wait',101);moved['map']='map2'
    cases+=check([sight(),moved],[('witnessed','maker',100),('lost',None,None)])
    saved=dict(status='witnessed',target='maker',evidence_tick=100,link=None,maker='maker',map='map1')
    events=[sight(),event('reload',101,saved=saved)]
    cases+=check(events,[('witnessed','maker',100),('witnessed','maker',100)])
    for k,v in dict(target='innocent',evidence_tick=101,link='foreign',maker='other',map='map2',status='guessed').items():
        bad=copy.deepcopy(events);bad[-1]['saved'][k]=v
        assert offences(bad,expected(events,[('witnessed','maker',100)]*2)),k
        cases+=1
    for key in ('seq','tick','map','observer','kind','awake','los','maker','maker_cell','maker_map','cell'):
        e=sight();del e[key]
        display=expected([sight()],[('witnessed','maker',100)]) if key=='seq' else []
        assert offences([e],display),key
        cases+=1
    e=sight();settings=dict(DEFAULTS,enabled=False)
    cases+=check([e],[('lost',None,None)],settings)
    cases+=check([sight(distance=25)],[('witnessed','maker',100)],dict(DEFAULTS,witness_range=25))
    cases+=check([sight(distance=1)],[('lost',None,None)],dict(DEFAULTS,witness_range=0))
    cases+=check([sight(),event('wait',101)],[('witnessed','maker',100),('lost',None,None)],dict(DEFAULTS,contact_age=0))
    for events in ([sight(),sight()], [sight(),dict(sight(),seq=1,tick=99)]):
        display=expected(events,[('witnessed','maker',e['tick']) for e in events])
        assert offences(events,display)
        cases+=1
    print(f'witness_observer worst=0 rejected valid or missed corrupt streams; limit=0; cases={cases}',flush=True)
    return cases


if __name__=='__main__':run()
