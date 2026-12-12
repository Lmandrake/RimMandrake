"""Runtime collector adversarial cases; no game and no simulated AI verdict.

The fixtures supply separate raw producer rows and native cast/LOS inputs.
A corrupt producer cannot be repaired by copying its projection into expected.
"""
import copy
import json
from pathlib import Path
from collect_runtime_observers import normalize_route,normalize_witness,capture_start,capture_stop


from compiled_static_api import check_static_api


def run_api():
    dll=Path(__file__).resolve().parent.parent/'EnvironmentalHazards/Assemblies/RimMandrake.EnvironmentalHazards.dll'
    return check_static_api(dll,'RimMandrake.EnvironmentalHazards.RM_RuntimeEvidenceExports',
        dict(Read=0,ReadRoute=0,StopRoute=0,ReadWitness=0,StopWitness=0,StartRoute=1,StartWitness=1,ReadRouteState=1))


class FakeBridge:
    def __init__(self):self.calls=[]
    def __call__(self,tool,**kw):
        self.calls.append((tool,kw))
        if tool=='jawa/mod_settings_field':
            values=dict(enabled=True,witnessRadius=24,trailRadius=4,traceHorizon=2500,contactLoss=600,
                        maxEvents=64,modEnabled=True,fireStampEnabled=True)
            assert kw['action']=='get'
            return dict(success=True,value=str(values[kw['field']]))
        assert tool=='jawa/static_call'
        # Native bridge source splits on '|'; separators inside one string
        # would turn a valid exported method into an arity refusal.
        args=kw['args'].split('|') if kw['args'] else []
        counts=dict(StartRoute=1,StartWitness=1,StopRoute=0,StopWitness=0)
        assert len(args)==counts[kw['method']],kw
        if kw['method'].startswith('Start'):return dict(success=True,result='OK capture started')
        return dict(success=True,result=json.dumps(dict(active=False,overflow=False,frames=[],acts=[])))


def route_fixture():
    job='RM_ExpeditionHaul#3'; cells=[[0,0],[1,0],[2,0],[1,0],[0,0]]
    token=dict(pawn='1',map='2',job='3',active=True,phase=0,issued=10,origin=[0,0],destination=[2,0],tasks=['haul'])
    frames=[dict(tick=10+i,pawn='1',map='2',job='3',task='RM_ExpeditionHaul',cell=cell,
                 armed_contact=(i==2),token=copy.deepcopy(token)) for i,cell in enumerate(cells)]
    raw=dict(active=False,overflow=False,events=[dict(tick=10,kind='start',job='3'),dict(tick=15,kind='finish',job='3')],frames=frames)
    native=[dict(rec='job_start',tick=10,thing=1,alias='pawn',job=job,current=True)]
    for i,cell in enumerate(cells):
        native.extend([dict(rec='track',tick=10+i,name='pawn.job',st='ok',v=job),
                       dict(rec='track',tick=10+i,name='pawn.pos',st='ok',v=','.join(map(str,cell)))])
    native.append(dict(rec='job_end',tick=15,thing=1,alias='pawn',job=job,cond='Succeeded'))
    native.append(dict(rec='close',dropped=0,drained=True,rows=len(native)))
    meta=dict(pawn='1',job=job,alias='pawn',origin='ordered',cells=[dict(tick=10+i,cell=cell,hazard=i==2,task='haul') for i,cell in enumerate(cells)],
              recalculations=[],growth=[],damage=[])
    saved=dict(pawn='1',map='2',job='3',token=copy.deepcopy(token))
    return raw,native,meta,saved,copy.deepcopy(saved)


def witness_fixture():
    act=dict(id=1,tick=10,kind='fire',bookkeeping_maker='2',source=[2,0],maker_cell_at_act=[2,0])
    base=dict(tick=10,map='7',acts=[act],traces=[],contacts=[dict(observer='1',act=1,trace=-1,identified=True,justified=10,cell=[2,0])])
    world=dict(observer='1',cell=[0,0],present=True,awake=True,makers=[dict(act=1,maker='2',maker_cell=[2,0],present=True,los=True)],trails=[])
    first=dict(tick=10,production=copy.deepcopy(base),world=[copy.deepcopy(world)])
    second=copy.deepcopy(first);second['tick']=11;second['production']['tick']=11;second['production']['contacts'][0]['justified']=11
    action=dict(tick=10,kind='fire',maker='2',maker_cell=[2,0],maker_present=True,maker_map='7',source=[2,0],map='7',
                observers=[dict(observer='1',cell=[0,0],awake=True,los_source=True,los_maker=True)],production=copy.deepcopy(base))
    return dict(kind='witness',subjects='1',settings=dict(enabled=True,witness_range=24,trail_range=4,trail_age=2500,contact_age=600),
                raw=dict(active=False,overflow=False,acts=[action],frames=[first,second]))


def follow_fixture():
    p=witness_fixture()
    first,second=p['raw']['frames']
    p['raw']['acts'][0]['observers'][0]['los_maker']=False
    p['raw']['acts'][0]['production']['contacts']=[]
    first['production']['contacts']=[]
    first['world'][0]['makers'][0]['los']=False
    tr=dict(act=1,id=1,previous=-1,tick=10,cell=[2,0])
    for frame in (first,second):
        frame['production']['traces']=[copy.deepcopy(tr)]
        frame['world'][0]['trails']=[dict(id=1,cell=[2,0],los=True)]
    second['production']['contacts'][0].update(trace=1,identified=True)
    return p


def known_follow_fixture():
    p=witness_fixture()
    tr=dict(act=1,id=1,previous=-1,tick=10,cell=[2,0])
    for frame in p['raw']['frames']:
        frame['production']['traces']=[copy.deepcopy(tr)]
        frame['world'][0]['trails']=[dict(id=1,cell=[2,0],los=True)]
    frame=p['raw']['frames'][1]
    frame['production']['contacts'][0].update(trace=1,identified=True,cell=[2,0])
    frame['world'][0]['makers'][0].update(los=False,maker_cell=[10,0])
    return p


def disabled_fixture(field):
    p=witness_fixture()
    p['settings'][field]=False if field=='enabled' else 0
    for i,frame in enumerate(p['raw']['frames']):
        if field in ('enabled','witness_range') or i==1:frame['production']['contacts']=[]
        if field=='enabled' or (field=='trail_age' and i==1):frame['production']['acts']=[]
    if field in ('enabled','witness_range'):p['raw']['acts'][0]['production']['contacts']=[]
    if field=='enabled':p['raw']['acts'][0]['production']['acts']=[]
    return p


def rejected(fn):
    try:
        result=fn()
        return result.get('outcome')!='PASS'
    except (ValueError,KeyError,IndexError,StopIteration,TypeError):return True


def run():
    cases=run_api();faults=[]
    for kind in ('route','witness'):
        fake=FakeBridge();state=capture_start(fake,kind,'1',3);capture_stop(fake,state);cases+=1
        assert all(t in ('jawa/static_call','jawa/mod_settings_field') for t,_kw in fake.calls)
        assert all(kw.get('action')=='get' for t,kw in fake.calls if t=='jawa/mod_settings_field')
    for offset in (0,19,271):
        args=list(route_fixture())
        # Translation is independent of token or path identity.
        if offset:
            for frame in args[0]['frames']:frame['cell']=[v+offset for v in frame['cell']]
            for fact in args[2]['cells']:fact['cell']=[v+offset for v in fact['cell']]
            for row in args[1]:
                if row.get('name')=='pawn.pos':row['v']=','.join(str(int(v)+offset) for v in row['v'].split(','))
            for token in [r['token'] for r in args[0]['frames']]+[args[3]['token'],args[4]['token']]:
                for field in ('origin','destination'):token[field]=[v+offset for v in token[field]]
        cases+=1
        if normalize_route(*args)['outcome']!='PASS':faults.append('valid route translation')
    mutations=[lambda a:a[0]['frames'][2].update(cell=[99,99]),
               lambda a:a[0]['frames'].pop(2),lambda a:a[0].update(overflow=True),
               lambda a:a[0]['frames'][2]['token'].update(pawn='9'),
               lambda a:a[4]['token'].update(issued=999),lambda a:a[1][2].update(v='Wrong#9'),
               lambda a:a[2]['cells'][2].update(hazard=False),lambda a:a[0]['events'].pop()]
    for mutation in mutations:
        args=list(route_fixture());mutation(args);cases+=1
        if not rejected(lambda:normalize_route(*args)):faults.append('route accepted corrupt independent channel')
    for field in ('enabled','contact_age','trail_age','witness_range'):
        cases+=1
        if normalize_witness(disabled_fixture(field))['outcome']!='PASS':faults.append('valid zero/off '+field)
    packet=witness_fixture();cases+=1
    if normalize_witness(packet)['outcome']!='PASS':faults.append('valid witness refresh')
    cases+=1
    if normalize_witness(follow_fixture())['outcome']!='PASS':faults.append('valid physical trail contact')
    cases+=1
    if normalize_witness(known_follow_fixture())['outcome']!='PASS':faults.append('valid known maker following while occluded')
    for base in (follow_fixture,known_follow_fixture):
        broken=base();broken['raw']['frames'][1]['production']['traces'][0].pop('id');cases+=1
        if not rejected(lambda:normalize_witness(broken)):faults.append('missing shipped physical trace ID accepted')
    for mutate in [lambda p:p['raw']['frames'][1]['production']['traces'][0].update(previous=999),
                   lambda p:p['raw']['frames'][1]['world'][0]['trails'][0].update(los=False),
                   lambda p:p['raw']['frames'][1]['world'][0]['makers'][0].update(maker_cell=[20,0]),
                   lambda p:p['raw']['frames'][1]['production']['traces'][0].update(tick=-2500)]:
        p=follow_fixture();mutate(p);cases+=1
        if not rejected(lambda:normalize_witness(p)):faults.append('accepted impossible physical trail contact')
    mutations=[lambda p:p['raw']['frames'][0]['production']['acts'][0].update(bookkeeping_maker='9'),
               lambda p:p['raw']['acts'][0]['observers'][0].update(los_maker=False),
               lambda p:p['raw']['frames'][1]['production']['contacts'][0].update(justified=999),
               lambda p:p['raw']['frames'][1].update(tick=12),lambda p:p['raw'].update(overflow=True),
               lambda p:p['raw']['frames'][0]['production'].update(contacts=[]),
               lambda p:p['raw'].update(acts=[])]
    for mutation in mutations:
        p=witness_fixture();mutation(p);cases+=1
        if not rejected(lambda:normalize_witness(p)):faults.append('witness accepted corrupt independent channel')
    print('runtime observer collection worst=%d wrong decisions; limit=0; cases=%d; faults=%s'%(len(faults),cases,faults))
    assert not faults,faults
    return cases


if __name__=='__main__':run()
