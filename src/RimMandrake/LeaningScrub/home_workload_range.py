"""Original forty-colonist work site; native jobs and naturally ticked growers."""
import contextlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
import home_growth_observation as G
import loaded_map_flights as FLIGHTS
import home_routes_protocol as H
from home_routes_range import Port as RoutePort,_ids

SIZE=(72,72)
DISTURBS=['weather','wind']
INTERFERERS=['fire','hostile','downed','error']
READS_NEEDS=True
BARS=('dependable_home_routes','home_routes')
SETTINGS='RimMandrake.LeaningScrub.RM_LeaningScrubSettings'
LIMIT=6000
POLL=250  # Existing workload sampler; native job/position tracks retain every tick.


def validation():
    import validation as V
    return V


def geometry(x,z,wind):
    V=validation();old=V._route_geometry(0,0,1)
    horizontal=abs(wind[0])>=abs(wind[1]);sign=1 if wind[0 if horizontal else 1]>=0 else -1
    def cell(c):
        a,b=c
        return (x+sign*a,z+b) if horizontal else (x-b,z+sign*a)
    def rect(r):
        a,b,w,h=r;cs=[cell((a,b)),cell((a+w-1,b+h-1))]
        return [min(c[0] for c in cs),min(c[1] for c in cs),abs(cs[1][0]-cs[0][0])+1,abs(cs[1][1]-cs[0][1])+1]
    result={}
    for key,value in old.items():
        if key in ('source','stock','a_rect','b_rect','detour_block'):result[key]=rect(value)
        elif key=='inject_block':result[key]=cell(value)
        else:result[key]=[cell(c) for c in value]
    result['craft_at']=cell((16,-13));result['fiber_at']=cell((14,-16));result['felt_at']=cell((16,-16))
    # Forty distinct actual cells, rather than overlapping twenty-four spawns.
    result['crew_at']=[cell((3+i%10,-2+i//10)) for i in range(40)]
    result['source_cells']=[cell((-18+i%4,-3+i//4)) for i in range(20)]
    return result


def reconcile_entries(events,moves):
    observed={(e['tick'],e['data']['pawn'],tuple(e['data']['before']),tuple(e['data']['after'])) for e in events if e.get('kind')=='pawn_entry'}
    for m in moves:
        key=(m['tick'],m['pawn'],tuple(m['before']),tuple(m['after']))
        G.need(key in observed,'independent native worker movement has no production entry observation: '+str(key))


def entry_faults(events,crew):
    bad=[];crew=set(crew)
    for event in events:
        if event.get('kind')!='pawn_entry':continue
        d=event.get('data',{});G.need(all(k in d for k in ('pawn','before','after','target','job','forced','hazards')),'native path entry channels missing')
        if d['pawn'] not in crew:continue
        G.need(all(isinstance(d[k],list) and len(d[k])==2 for k in ('before','after','target')),'native entry geometry unread')
        for h in d['hazards']:
            G.need(all(k in h for k in ('id','growth','min_growth','damage','spared','enabled')),'native hazard threshold/setting/spare unread')
            armed=h['enabled'] and not h['spared'] and h['growth']>=h['min_growth'] and h['damage']>0
            if armed and d['after']==d['target'] and d['before']!=d['after'] and d['job'] not in ('RM_ExpeditionRoute','RM_ExpeditionHaul'):
                bad.append('ordinary original '+d['pawn']+' entered armed hazard '+h['id'])
    return bad


def home_faults(value):return validation()._route_offences(value)


class Port(RoutePort):
    def __init__(self,session,rect):super().__init__(session,rect);self.s=session;self.phases=[]
    def call(self,tool,**args):
        if tool=='jawa/mod_settings_field' and args.get('action')=='set':args['driver']=self.s.id
        result=super().call(tool,**args)
        G.need(isinstance(result,dict) and result.get('success') is True,tool+' refused: '+str(result));return result
    def advance(self,ticks,names=None):
        G.need(type(ticks) is int and 0<ticks<=LIMIT,'declared workload phase exceeds6000 actual ticks')
        if names:
            result=self.play(ticks,names);frames=H.expand_native(result['rows'],names,result['tick_from'],result['tick'])
            self.phases.append(dict(start=result['tick_from'],end=result['tick'],ticks=ticks,limit=LIMIT,trace=result['trace'],flight_preflight=result['flight_preflight']))
            return frames
        try:flight=FLIGHTS.require_clear(self)
        except FLIGHTS.Unmeasured as error:raise G.Unmeasured(str(error)) from error
        result=self.s.run(until=ticks,limit=ticks,speed='Normal')
        G.need(result.why=='hit' and result.tick-result.tick_from==ticks,'workload clock did not finish its declared interval')
        trace=getattr(result,'trace',None)
        G.need(isinstance(trace,str) and Path(trace).is_file(),'native clock trace absent')
        rows=[json.loads(line) for line in Path(trace).read_text().splitlines() if line]
        opened=[r for r in rows if r.get('rec')=='open']
        G.need(len(opened)==1 and isinstance(opened[0].get('rand'),str),'native starting random state unread')
        self.phases.append(dict(start=result.tick_from,end=result.tick,ticks=ticks,limit=LIMIT,trace=trace,rand=opened[0]['rand'],flight_preflight=flight))
        return []
    def native(self):return G.edge(self,'Snapshot')
    def get(self,field):
        r=self.call('jawa/mod_settings_field',typeName=SETTINGS,action='get',field=field);G.need('value' in r,'native setting unread '+field);return r['value']
    @contextlib.contextmanager
    def settings(self,**values):
        old={k:self.get(k) for k in values}
        try:
            for field,value in values.items():self.call('jawa/mod_settings_field',typeName=SETTINGS,action='set',field=field,value=str(value))
            yield
        finally:
            for field,value in old.items():self.call('jawa/mod_settings_field',typeName=SETTINGS,action='set',field=field,value=str(value))


def _thing(port,kind,at):
    x,z=at;rows=port.call('jawa/list_things',defName=kind,rect=f'{x},{z},1,1').get('things',[])
    G.need(len(rows)==1 and rows[0].get('id'),'actual original '+kind+' identity unread');return rows[0]


def stage(session,bay):
    x,z,w,h=bay['rect'];G.need(w>=SIZE[0] and h>=SIZE[1],'home workload bay below declared size')
    p=Port(session,bay['rect']);initial=p.native();G.need(initial['size']==[250,250],'home workload requires actual250x250 map')
    g=geometry(x+36,z+36,initial['wind']);prefix=f'ls_home_work_{x}_{z}_'
    made=session.stage(cast={prefix+'crew':dict(kind='Colonist',faction='player',at=g['crew_at'])},
        things={prefix+'walls':dict(thing='Wall',stuff='Steel',at=g['walls']),
                prefix+'source':dict(thing='WoodLog',at=g['source_cells']),
                prefix+'craft':dict(thing='HandTailoringBench',stuff='Steel',at=g['craft_at'])},
        terrain=dict(soil=dict(terrain='Soil',rect=(x+1,z+1,w-2,h-2)),developed=dict(terrain='WoodPlankFloor',rect=tuple(g['a_rect']))))
    crew=_ids(made[prefix+'crew']);sources=_ids(made[prefix+'source']);craft=_ids(made[prefix+'craft'])[0]
    G.need(len(crew)==40 and len(set(crew))==40 and len(sources)==20 and len(set(sources))==20,'home fixture did not read forty original actors/twenty distinct inputs')
    p.call('jawa/set_roof_batch',ops='RoofConstructed:'+','.join(map(str,g['a_rect'])))
    zone=p.call('jawa/map_zones',action='createZone',zoneType='stockpile',rect=','.join(map(str,g['a_rect'])))
    G.need(zone.get('refusedCount')==0,'developed route zone was not complete')
    p.call('jawa/storage_settings',target=zone['created'],disallowAll=True)
    stock=p.call('jawa/map_zones',action='createZone',zoneType='stockpile',rect=','.join(map(str,g['stock'])))
    G.need(stock.get('refusedCount')==0,'destination stockpile did not read back complete')
    p.call('jawa/storage_settings',target=stock['created'],priority='Critical',disallowAll=True,allow='WoodLog')
    plants=[]
    for kind,cells in [('RM_VenomvineThicket',g['emit_thicket']),('RM_WalkingVenomvine',g['emit_walker'])]:
        for at in cells:
            p.call('jawa/set_plants',ops=f'{kind}:{at[0]},{at[1]},1,1',growth=1.,density=1.,clearFirst=False)
            plants.append(_thing(p,kind,at)['id'])
    materials=[]
    for kind,count,at in [('RM_FuzzFiber',120,g['fiber_at']),('RM_SweetlineWool',45,g['felt_at'])]:
        p.call('jawa/spawn_batch',ops=f'{kind}:{at[0]},{at[1]},{count}')
        r=_thing(p,kind,at);G.need(r.get('stackCount')==count,'actual craft input count differs');materials.append(r['id'])
    p.call('jawa/bill_add',giverId=craft,recipe='RM_Make_SmotherBlanket',repeatMode='repeatcount',repeatCount=2,storeMode='dropfloor')
    capabilities=[];haulers=[];cutters=[];crafters=[]
    # Capability failures are explicit fixture facts. Forty fed colonists need
    # not be forty identical workers; the actual work-tab policy is retained.
    for pid in crew:
        for need in ('Food','Rest'):p.call('jawa/pawn_need',pawn=pid,action='need',need=need,level=1.)
        for work,priority,target in [('Hauling',2,haulers),('PlantCutting',1,cutters),('Tailoring',0,crafters)]:
            r=session._look('jawa/set_work_priority',pawnId=pid,workType=work,priority=priority,manualPriorities=True)
            capabilities.append(dict(pawn=pid,work=work,response=r))
            if r.get('success') is True and r.get('readBack')==priority and priority>0:target.append(pid)
    skills=p.call('jawa/get_pawns_batch',pawns=','.join(crew)).get('rows',[])
    for row in skills:
        pawn=row.get('pawn') or {};values={s.get('skill'):s for s in pawn.get('skills',[])}
        if row.get('ok') and 'Crafting' in values and not values['Crafting'].get('disabled'):crafters.append(pawn['thingId'])
    G.need(len(haulers)>=2 and len(cutters)>=2 and crafters,'generated crew lacks actual work capabilities')
    crafter=crafters[0]
    p.call('jawa/set_pawn_skill',pawn=crafter,skill='Crafting',level=20)
    p.call('jawa/set_work_priority',pawnId=crafter,workType='Tailoring',priority=1,manualPriorities=True)
    for work in ('Hauling','PlantCutting'):p.call('jawa/set_work_priority',pawnId=crafter,workType=work,priority=0,manualPriorities=True)
    p.call('jawa/pen_pin',pawns=','.join(crew),includeHumanlike=True,restore=False,ticks=600000)
    p.call('jawa/set_forbidden',rect=','.join(map(str,bay['rect'])),forbidden=False)
    p.call('jawa/map_commit')
    return dict(name=bay['name'],rect=list(bay['rect']),map=initial['map'],geometry=g,crew=crew,sources=sources,plants=plants,craft=craft,
        crafter=crafter,materials=materials,capabilities=capabilities,aliases=[prefix+'crew['+str(i)+']' for i in range(40)],
        watched=crew+sources+plants+[craft]+materials)


def _cells(rect):
    x,z,w,h=rect;return {(a,b) for a in range(x,x+w) for b in range(z,z+h)}


def _census(p,m):
    now=p.native();G.need(now['map']==m['map'],'home workload changed original map')
    actors=[o for o in now['originals'] if o.get('pawn')]
    G.need({o['id'] for o in actors}==set(m['crew']),'original forty-colonist census incomplete')
    G.need(all(not o['dead'] and not o['downed'] and o['food'] is not None and o['food']>0 for o in actors),'living/fed home sentinel failed')
    things=p.call('jawa/list_things',rect=','.join(map(str,m['rect'])),limit=10000)
    G.need(things.get('isCompleteList') is True,'home resources/cell census truncated')
    now['physical_things']=things['things'];return now


def _reading(frame,g,labor,maintained):
    vines={tuple(p['at']) for p in frame['plants']}
    buildings={(p['x'],p['z']) for p in frame['physical_things'] if p.get('def')=='Wall'}
    stock=_cells(g['stock']);deliveries=sum(p.get('stackCount',0) for p in frame['physical_things'] if p.get('def')=='WoodLog' and (p['x'],p['z']) in stock)
    return dict(requested=20,deliveries=deliveries,developed_invaded=sorted(vines&set(map(tuple,g['a']))),
        dirt_invaded=sorted(vines&set(map(tuple,g['b']))),wild_growth=len(vines&set(map(tuple,g['wild']))),
        blocked=sorted((vines|buildings)&set(map(tuple,g['b']))),maintained=maintained,**labor)


def _phase(p,m,weather,ticks,maintain,totals):
    p.call('jawa/weather_set',weather=weather,lockWeather=True)
    names={alias+'.'+field:None for alias in m['aliases'] for field in ('job','pos')}
    remaining=ticks;samples=[]
    while remaining:
        if maintain:p.call('jawa/designate_batch',action='add',designation='CutPlant',rect=','.join(map(str,m['geometry']['b_rect'])))
        step=min(POLL,remaining);before=p.native();frames=p.advance(step,names);remaining-=step
        previous={a:o['at'] for a,pid in zip(m['aliases'],m['crew']) for o in before['originals'] if o['id']==pid}
        from scene_names import _cell
        moves=[]
        for f in frames:
            for alias,pid in zip(m['aliases'],m['crew']):
                at=_cell(f['values'][alias+'.pos']);G.need(at is not None and alias in previous,'native original worker position unread')
                if list(at)!=list(previous[alias]):moves.append(dict(tick=f['tick'],pawn=pid,before=list(previous[alias]),after=list(at)))
                previous[alias]=list(at)
                job=f['values'][alias+'.job'];name=job.rsplit('#',1)[0] if job else None
                if name and name not in validation()._WANDER_JOBS:
                    totals['busy_samples']+=1;totals['cut_samples']+=name=='CutPlant';totals['other_samples']+=name in ('Research','DoBill')
        after=_census(p,m);samples.append(dict(before=before,after=after,moves=moves,cases=len(frames)*len(m['crew'])))
    return dict(weather=weather,ticks=ticks,maintained=maintain,samples=samples)


def _arm(p,m,maintained):
    start=_census(p,m);labor=dict(cut_samples=0,busy_samples=0,other_samples=0);phases=[]
    # Two settled Clear intervals make two distinct natural Gale onsets. Real
    # ticks also cross the native six-hour creep cadence without time writes.
    for weather,ticks in [('Clear',4200),('RM_Gale',6000),('Clear',4200),('RM_Gale',6000)]:
        phases.append(_phase(p,m,weather,ticks,maintained,labor))
    end=_census(p,m);r=_reading(end,m['geometry'],labor,maintained)
    before_ids={x['id'] for x in start['plants']}
    r['wild_growth']=len([x for x in end['plants'] if x['id'] not in before_ids and tuple(x['at']) in set(map(tuple,m['geometry']['wild']))])
    blankets=sum(x.get('stackCount',0) for x in end['physical_things'] if x.get('def')=='RM_SmotherBlanket')
    return dict(reading=r,phases=phases,before=start,after=end,blankets=blankets)


def read(session,staged):
    p=Port(session,staged['rect']);m=staged;capture=None;evidence=dict(arms=[],phases=p.phases)
    name='RM_LeaningScrub_home_work_'+str(m['rect'][0])+'_'+str(m['rect'][1]);p.save(name)
    try:
        with p.settings(modEnabled=True,venomvineCreepEnabled=True,venomvineCreepDays=.01,venomvineCreepCap=1.,walkingEnabled=True):
            for maintained in (True,False):
                p.reload(name)
                capture='home_work_'+str(maintained)
                begun=G.edge(p,'Begin',capture+',100000,100000;'+','.join(m['watched']))
                G.need(begun.get('active') is True,'native home capture did not begin')
                p.call('jawa/pen_release',pawns=','.join(m['crew']),includeHumanlike=True)
                arm=_arm(p,m,maintained);arm['capture']=G.packet(G.edge(p,'Stop'));capture=None
                moves=[move for phase in arm['phases'] for sample in phase['samples'] for move in sample['moves']]
                G.need(moves,'forty-colonist workload had no independent native movement')
                reconcile_entries(arm['capture']['events'],moves);evidence['arms'].append(arm)
        good,control=evidence['arms'];bad=home_faults(good['reading'])
        for branch in evidence['arms']:bad.extend(entry_faults(branch['capture']['events'],m['crew']))
        if good['blankets']<=0:bad.append('no actual independent crafting product completed')
        if not control['reading']['wild_growth']:bad.append('withheld branch had no new wilderness growth')
        if not control['reading']['dirt_invaded']:bad.append('withheld maintenance never reached the dirt route')
        expected=home_faults(control['reading'])
        if not any('blocked' in x for x in expected):bad.append('withheld/blocked route was accepted from delivery endpoints')
        evidence.update(worst=len(bad),limit=0,cases=sum(x['cases'] for a in evidence['arms'] for phase in a['phases'] for x in phase['samples']),faults=bad)
        value='FAIL' if bad else 'PASS'
    except (G.Unmeasured,H.Unmeasured,KeyError,ValueError) as exc:
        value='UNMEASURED';evidence.update(why=str(exc),worst=None,limit=0,cases=sum(f['ticks'] for f in p.phases)*40)
    finally:
        if capture is not None:
            try:evidence['unfinished_capture']=G.edge(p,'Stop')
            except Exception as exc:evidence['capture_stop_fault']=str(exc)
    print('home workload worst=%s; limit=0; cases=%s'%(evidence.get('worst'),evidence.get('cases')),flush=True)
    return {bar:dict(value=value,evidence=evidence) for bar in BARS}
