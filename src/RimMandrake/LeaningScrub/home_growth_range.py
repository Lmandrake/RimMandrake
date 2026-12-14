"""Original saved growth station. Natural ticks and native events decide each arm."""
import json
import contextlib
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
import check_vines
import home_growth_observation as G
from home_workload_range import Port,validation,_thing
from home_routes_range import _ids
SIZE=(96,96)
DISTURBS=['weather','wind']
INTERFERERS=['fire','hostile','downed','error']
READS_NEEDS=True
BARS=('vine_creep','vine_growth_exemption','creep','walking')
WALK_REGIMES=check_vines.WALK_REGIMES
WALK='RM_WalkingVenomvine'
THICKET='RM_VenomvineThicket'


def cadence(p):
    for ticks in (6000,6000,3000):p.advance(ticks)


def edge_geometry(size,wind):
    G.need(size==[250,250],'edge control needs actual250 map')
    axis=0 if abs(wind[0])>=abs(wind[1]) else 1;sign=1 if wind[axis]>=0 else -1
    front=[230,230];front[axis]=249 if sign>0 else 0
    stand=[]
    for i in range(3):c=list(front);c[axis]-=sign*i;stand.append(c)
    positive=[]
    for i in range(3):c=list(front);c[axis]-=sign*(8+i);c[1-axis]+=8;positive.append(c)
    all_=stand+positive;lo=[min(c[i] for c in all_) for i in (0,1)];hi=[max(c[i] for c in all_) for i in (0,1)]
    return dict(stand=stand,positive=positive,rect=[lo[0],lo[1],hi[0]-lo[0]+1,hi[1]-lo[1]+1])


def connected_geometry(center,wind):
    positions=[_shift(center,_step(wind,-k)) for k in range(3)]
    perp=[0,6] if abs(wind[0])>=abs(wind[1]) else [6,0]
    positive=[_shift(c,perp) for c in positions]
    pts=positions+positive+[_shift(c,_step(wind,4)) for c in (positions[0],positive[0])]
    lo=[min(center[i]-8,min(c[i] for c in pts)) for i in (0,1)]
    hi=[max(center[i]+8,max(c[i] for c in pts)) for i in (0,1)]
    return dict(positions=positions,positive=positive,rect=[lo[0],lo[1],hi[0]-lo[0]+1,hi[1]-lo[1]+1])


def _step(wind,k):return [round(wind[0]*k),round(wind[1]*k)]
def _shift(at,by):return [at[0]+by[0],at[1]+by[1]]
def _inside(c,r):return r[0]<=c[0]<r[0]+r[2] and r[1]<=c[1]<r[1]+r[3]
def _scope(frame,arm):return {p['id'] for p in frame['plants'] if p['def']==WALK and any(_inside(p['at'],r) for r in arm['regions'])}
def _facts(p,cells):
    out=G.edge(p,'Cells',';'.join(','.join(map(str,c)) for c in cells))
    G.need(isinstance(out,list) and len(out)==len(cells) and [r.get('at') for r in out]==cells,'actual protected cell census incomplete')
    return out

def _plant(p,kind,at,growth=1):
    p.call('jawa/set_plants',ops=f'{kind}:{at[0]},{at[1]},1,1',growth=growth,density=1.,clearFirst=False)
    return _thing(p,kind,at)['id']


def _hold_worker(p,worker):
    """Fed, rested, skilled, pinned, and dressed as staged. The worker's worn apparel is locked: on Steve1 (rehearsal 50,
    2026-12-13) the worker took off its RUT_WickingWrap inside the null interval before the range save, which the
    quiet-range census reads as a new thing."""
    for need in ('Food','Rest'):p.call('jawa/pawn_need',pawn=worker,action='need',need=need,level=1.)
    p.call('jawa/set_pawn_skill',pawn=worker,skill='Plants',level=20)
    p.call('jawa/pen_pin',pawns=worker,includeHumanlike=True,restore=False,ticks=600000)
    lock=p.call('jawa/lock_apparel',pawn=worker,all=True,locked=True)
    items=lock.get('items') if isinstance(lock,dict) else None
    G.need(isinstance(lock,dict) and lock.get('success') is True and isinstance(items,list) and all(i.get('isLockedNow') is True for i in items),
           'staged worker apparel lock did not read back: '+str(lock)[:300])


def _sow_neighbor(p,worker,c):
    # ordered_job answers success:false when the pawn's job at tick 0 is not yet Sow (an apparel change ran first on
    # Steve1, 2026-12-13). The order's own answer is accepted; the sown cell is the reading. Re-order each round
    # until the cell reads sown, so a displaced order is given again rather than lost.
    orders=[]
    for _ in range(20):
        reply=p.s._look('jawa/ordered_job',pawnId=worker,jobDef='Sow',targetAX=c[0],targetAZ=c[1],plantDef='Plant_Rice',waitTicks=0)
        G.need(isinstance(reply,dict) and reply.get('accepted') is True,'actual sown-neighbor order refused: '+str(reply))
        orders.append(reply.get('afterJobDef'));p.advance(300)
        fact=_facts(p,[c])[0]
        if fact['sown'] is True:return orders
    rows=[r for r in (p.s._look('jawa/list_pawns',limit=10000) or {}).get('pawns',[]) if r.get('id')==worker]
    raise G.Unmeasured('original worker did not actually sow protected neighbor: cell %s fact %s; jobs after each order %s; worker %s; last reply %s'%(c,fact,orders,rows[:1],str(reply)[:600]))


def stage(session,bay):
    x,z,w,h=bay['rect'];G.need(w>=96 and h>=96,'growth bay below declared96x96 footprint')
    p=Port(session,bay['rect']);base=p.native();wind=base['wind'];edge=edge_geometry(base['size'],wind)
    # The range driver owns this declared auxiliary map-edge footprint. Never
    # silently stage cells outside the contracted bay.
    G.need(bay.get('allow_map_edge') is True,'Walking actual-edge auxiliary footprint not authorized by range contract')
    claim=getattr(session,'range_claim_aux',None);G.need(callable(claim),'range auxiliary ownership API absent')
    claim([edge['rect']])
    # The edge arm stands on the map's own edge, outside the bay's Soil: the natural ground there can be infertile
    # (Granite_Rough at 230,0 on Steve1), so the claimed edge footprint gets the same Soil as the bay.
    p.call('jawa/set_terrain_batch',ops='Soil:'+','.join(map(str,edge['rect'])),layer='top')
    session.stage(terrain=dict(soil=dict(terrain='Soil',rect=(x+1,z+1,w-2,h-2))))
    prefix=f'ls_home_growth_{x}_{z}_';made=session.stage(cast={prefix+'worker':dict(kind='Colonist',faction='player',at=(x+5,z+5))},things={prefix+'blanket':dict(thing='RM_SmotherBlanket',at=(x+6,z+5))})
    worker=_ids(made[prefix+'worker'])[0];blanket=_ids(made[prefix+'blanket'])[0]
    _hold_worker(p,worker)
    arms={};allids=[]
    for i,name in enumerate(WALK_REGIMES):
        center=[x+12+(i%4)*21,z+12+(i//4)*21]
        positions=[_shift(center,_step(wind,-k)) for k in range(3)]
        positive=[];connected=None
        if name=='edge':positions=edge['stand'];positive=edge['positive']
        elif name=='connected':connected=connected_geometry(center,wind);positions=connected['positions'];positive=connected['positive']
        ids=[_plant(p,WALK,c) for c in positions+positive];allids+=ids
        # A young upwind end creates a real negative stand without a mature
        # exposed tail opportunity, rather than hiding tail observations.
        if name not in ('natural','trim','connected','edge'):
            young=_shift(positions[-1],_step(wind,-1));ids.append(_plant(p,WALK,young,.05));allids.append(ids[-1])
        guard=[_shift(positions[0],_step(wind,k)) for k in (1,2)]
        if name in ('roof','zone','floor','building','plant'):
            for c in guard:
                cell=','.join(map(str,c+[1,1]))
                if name=='roof':p.call('jawa/set_roof_batch',ops='RoofConstructed:'+cell)
                elif name=='zone':p.call('jawa/map_zones',action='createZone',zoneType='stockpile',rect=cell)
                elif name=='floor':p.call('jawa/set_terrain_batch',ops='WoodPlankFloor:'+cell,layer='top')
                elif name=='building':session.stage(things={prefix+name+'_%d_%d'%tuple(c):dict(thing='Wall',stuff='Steel',at=tuple(c))})
                else:_plant(p,'Plant_TreeOak',c)
        else:
            # Independent nonempty developed-ground sentinel for each arm.
            guard=[[center[0]+7,center[1]+7]];p.call('jawa/set_roof_batch',ops='RoofConstructed:'+','.join(map(str,guard[0]+[1,1])))
        regions=[edge['rect']] if name=='edge' else [connected['rect']] if connected is not None else [[center[0]-8,center[1]-8,17,18]]
        arms[name]=dict(name=name,ids=ids,front=ids[0],regions=regions,guard=guard,protected=_facts(p,guard))
    emitters=[[x+8+4*k,z+90] for k in range(12)];protected_center=[x+82,z+89]
    emitters.append(protected_center);creepids=[_plant(p,THICKET,c) for c in emitters]
    guards=[_shift(protected_center,[dx,dz]) for dx,dz in zip(validation().CREEP_DX,validation().CREEP_DZ)]
    kinds=validation().CREEP_GUARDS[:5]+('sown',)+validation().CREEP_GUARDS[6:]
    # The sown neighbour is sown before the oak guard beside it is planted: vanilla's adjacent-sow blocker fails an
    # ordered Sow next to a tree at once (Steve1, 2026-12-13). The order of staging changes no guard's reading.
    for c,kind in sorted(zip(guards,kinds),key=lambda pair:pair[1]!='sown'):
        rect=','.join(map(str,c+[1,1]))
        if kind=='roof':p.call('jawa/set_roof_batch',ops='RoofConstructed:'+rect)
        elif kind=='wall':session.stage(things={prefix+'creepwall_%d_%d'%tuple(c):dict(thing='Wall',stuff='Steel',at=tuple(c))})
        elif kind=='zone':p.call('jawa/map_zones',action='createZone',zoneType='stockpile',rect=rect)
        elif kind=='floor':p.call('jawa/set_terrain_batch',ops='WoodPlankFloor:'+rect,layer='top')
        elif kind=='sown':_sow_neighbor(p,worker,c)
        else:_plant(p,'Plant_TreeOak',c)
    p.call('jawa/set_forbidden',rect=','.join(map(str,bay['rect'])),forbidden=False);p.call('jawa/map_commit')
    return dict(name=bay['name'],rect=list(bay['rect']),map=base['map'],wind=wind,arms=arms,emitters=emitters,creep_ids=creepids,creep_guards=guards,
        creep_protected=_facts(p,guards),worker=worker,blanket=blanket,watched=[worker,blanket]+allids+creepids,bay_pawns=[worker],aux_rects=[edge['rect']])


def _hold_growth_needs(p):
    # Growth spans authored eight-day Walking clock. Human nutrition is not a
    # Walking/creep bar; preserve the original job actor with the standard
    # declared needs fixture rather than silently refilling food while reading.
    rows=p.call('jawa/list_pawns',limit=10000).get('pawns')
    G.need(isinstance(rows,list) and all(r.get('id') for r in rows),'growth needs-fixture original pawn census unread')
    p.call('jawa/calm_profile',action='arm',driver=p.s.id,spec=json.dumps(dict(profile='standard',version=1,clear=False,weather='Clear',holdNeeds=','.join(r['id'] for r in rows))))


def _capture(p,m,name):
    reply=G.edge(p,'Begin',name+',20000,20000;'+','.join(m['watched']))
    G.need(reply.get('active') is True and reply.get('complete') is True,'native home capture did not begin')


def _finish(p):return G.packet(G.edge(p,'Stop'))

def _phase(p,weather):p.call('jawa/weather_set',weather=weather,lockWeather=True);p.advance(6000)


def _smother(p,m):
    reply=p.call('jawa/ordered_job',pawnId=m['worker'],jobDef='RM_SmotherVenomvine',targetAId=m['arms']['connected']['front'],targetBId=m['blanket'],waitTicks=0)
    G.need(reply.get('accepted') is True,'real connected-claim job refused')
    for _ in range(20):
        p.advance(300);frame=p.native();claimed=[v for v in frame['plants'] if v['id']==m['arms']['connected']['front']]
        if claimed and claimed[0]['smothered']:return
    raise G.Unmeasured('real blanket job did not claim original connected front')


def _no_step(before,after,protected,ids,weather):
    old={v['id'] for v in before['plants'] if v['def']==WALK};new={v['id'] for v in after['plants'] if v['def']==WALK}
    G.need((old&ids)==(new&ids),'disabled/no-onset original stand changed')
    G.need(not (new-old),'disabled/no-onset arm produced a native runner')
    return dict(tick=after['tick'],was_gale=False,is_gale=weather=='RM_Gale',direct=False,before=len(old&ids),after=len(new&ids),spawns=[],tail_trials=[],protected_before=protected,protected_after=protected,smothered_ids=[],available=True)


def _claimed_component(frame,front):
    plants={p['id']:p for p in frame['plants'] if p['def']==WALK};G.need(front in plants and plants[front]['smothered'],'actual connected claim absent')
    found={front};todo=[front]
    while todo:
        a=plants[todo.pop()]['at']
        for id_,p in plants.items():
            if id_ not in found and max(abs(a[0]-p['at'][0]),abs(a[1]-p['at'][1]))<=1:found.add(id_);todo.append(id_)
    return found


def _mature_actual_runner(p,spawns):
    ids={v['id'] for v in spawns};G.need(ids,'second natural onset lacks original first-onset runner')
    # The shipped front starts at .05 and therefore cannot advance again until
    # real Plant growth crosses .5. Observe that growth; never set it in read.
    # One complete native growing day without any increase is an apparatus
    # finding.60000 is Verse.GenDate.TicksPerDay, not a tuned scene duration.
    while True:
        before={v['id']:v['growth'] for v in p.native()['plants'] if v['id'] in ids}
        G.need(before,'first-onset originals disappeared before natural maturation')
        if any(v>=.5 for v in before.values()):return
        for _ in range(10):p.advance(6000)
        after={v['id']:v['growth'] for v in p.native()['plants'] if v['id'] in ids}
        G.need(any(after.get(k,-1)>g for k,g in before.items()),'original first runner made no growth over one actual game day')


def _walk_arm(p,m,name,baseline):
    p.reload(baseline);_hold_growth_needs(p);arm=m['arms'][name];start=p.native();G.need(start['map']==m['map'],'original growth map changed')
    cap=sum(v['def']==WALK for v in start['plants']) if name=='cap' else int(p.get('walkingMaxCellsPerMap'))
    with p.settings(modEnabled=name!='master_off',walkingEnabled=name!='off',venomvineCreepEnabled=False,walkingMaxCellsPerMap=cap,smotherCraftEnabled=True):
        if name=='connected':_smother(p,m)
        _phase(p,'Clear');p.phases=[];start=p.native();_capture(p,m,'home.walk.'+name);steps=[];captures=[]
        for index in range(2):
            if index:
                _phase(p,'Clear')
                if name in ('natural','connected','edge'):_mature_actual_runner(p,steps[0]['spawns'])
            before=p.native()
            with contextlib.ExitStack() as onset_settings:
                if name=='cap':
                    actual_cap=sum(v['def']==WALK for v in before['plants'])
                    onset_settings.enter_context(p.settings(walkingMaxCellsPerMap=actual_cap))
                    before=p.native()
                protected=_facts(p,arm['guard']);weather='Clear' if name=='no_onset' else 'RM_Gale';_phase(p,weather)
                after=p.native();raw=G.edge(p,'Read');events=[e for e in raw['events'] if e['tick']>before['tick'] and e['kind']=='walking'];captures.append(dict(before=before,after=after,protected_before=protected,protected_after=_facts(p,arm['guard'])))
            if name in ('off','master_off','no_onset'):
                G.need(not events,'disabled/no-onset arm entered native Walking kernel');step=_no_step(before,after,protected,_scope(before,arm),weather)
            else:
                G.need(len(events)==1,'one natural Walking kernel onset not observed');event=events[0];scope=_scope(event['data']['before'],arm)
                step=G.walking_step(event,scope)
                step['native_map_cap']=event['data']['cap'];step['native_map_before']=len([v for v in event['data']['before']['plants'] if v['def']==WALK]);step['selected_before']=len(scope)
                if name=='connected':
                    component=_claimed_component(event['data']['before'],arm['front'])
                    G.need(not any(v['source'] in component for v in step['spawns']),'connected claim component escaped')
                    G.need(set(step['smothered_ids'])=={arm['front']},'connected claim identity changed');step['smothered_ids']=['front']
                step['protected_before']=protected;step['protected_after']=captures[-1]['protected_after']
            steps.append(step)
            if index==0 and name=='trim':
                G.need(step['spawns'],'trim arm lacks actual first runner');target=step['spawns'][0]['id']
                reply=p.call('jawa/ordered_job',pawnId=m['worker'],jobDef='CutPlant',targetAId=target,waitTicks=0);G.need(reply.get('accepted') is True,'real trim order refused')
                for _ in range(20):
                    p.advance(300)
                    if target not in {v['id'] for v in p.native()['plants']}:break
                else:raise G.Unmeasured('actual first runner not cut by original worker')
        capture=_finish(p);end=p.native()
        return dict(name=name,actor=arm['front'],tick_from=start['tick'],tick_to=end['tick'],phases=[[v['start'],v['end']] for v in p.phases],natural=True,
            master=name!='master_off',enabled=name!='off',cap=(steps[0]['before'] if name=='cap' else cap),native_cap=cap,scope='selected original stand region; native full-map conservation retained',trimmed=name=='trim',connected_smother=name=='connected',wind=m['wind'],steps=steps),dict(capture=capture,frames=captures,phases=p.phases)


def _creep(p,m,baseline):
    p.reload(baseline);_hold_growth_needs(p);start=p.native();evidence={};V=validation()
    with p.settings(modEnabled=True,walkingEnabled=False,venomvineCreepEnabled=True,venomvineCreepDays=.01,venomvineCreepCap=1.):
        _capture(p,m,'home.creep');cadence(p);cadence(p);positive=_finish(p)
        sweep=[e for e in positive['events'] if e['kind']=='creep_sweep'];G.need(sweep and all(e['data']['natural'] is True for e in sweep),'native creep sweep absent/direct')
        placements=[e['data']['plant'] for e in positive['events'] if e['kind']=='plant_placed' and e['data']['natural_creep'] and e['data']['plant']['def']==THICKET]
        original={v['id'] for v in start['plants']};G.need(all(v['id'] not in original for v in placements),'creep reused original plant identity')
        regional=[v for v in placements if any(max(abs(v['at'][0]-c[0]),abs(v['at'][1]-c[1]))==1 for c in m['emitters'])]
        G.need(regional,'natural sweeps never reached original emitter region')
        end=p.native();runners={tuple(v['at']):v['growth'] for v in regional};guarded={tuple(c):sum(v['at']==c and v['def']==THICKET for v in end['plants']) for c in m['creep_guards']}
        bad=V._creep_offences(m['emitters'],runners,guarded,m['wind']);evidence['positive']=positive
        evidence['protected_before']=m['creep_protected'];evidence['protected_after']=_facts(p,m['creep_guards'])
        if evidence['protected_before']!=evidence['protected_after']:bad.append('protected creep foundation/identity changed')
        for name,settings in [('off',dict(venomvineCreepEnabled=False)),('cap',dict(venomvineCreepCap=end['creep_vines']/float(end['creep_open']) if end['creep_open'] else -1))]:
            G.need(end['creep_open']>0,'actual creep cap denominator unread')
            with p.settings(**settings):
                before=p.native();_capture(p,m,'home.creep.'+name);cadence(p);raw=_finish(p);after=p.native();evidence[name]=dict(before=before,capture=raw,after=after)
                if any(e['kind']=='plant_placed' and e['data']['natural_creep'] for e in raw['events']):bad.append(name+' native creep created a runner')
                if {v['id'] for v in after['plants'] if v['def']==THICKET}-{v['id'] for v in before['plants'] if v['def']==THICKET}:bad.append(name+' actual thicket census grew')
        defs=p.call('jawa/get_defs',defs=V.EG_ROSTER,fields='exemptPlants,bandExemptPlants',limit=200,deep=False)
        rows=[r for r in defs.get('defs',[]) if r.get('defName')=='RM_LeaningScrub_VenomvineExempt'];G.need(len(rows)==1,'actual loaded growth-exemption roster absent')
        roster=rows[0].get('fields',{});eg=V._eg_offences(roster.get('exemptPlants'),roster.get('bandExemptPlants'));evidence['exemption']=defs
        return bad,eg,evidence


def read(session,staged):
    p=Port(session,staged['rect']);baseline='ls_home_growth_'+str(staged['map']);p.save(baseline);out={};evidence={}
    try:
        bad,eg,raw=_creep(p,staged,baseline);evidence['creep']=raw
        for bar in ('vine_creep','creep'):out[bar]=dict(value='FAIL' if bad else 'PASS',evidence=dict(faults=bad,native=raw,worst=len(bad),limit=0,cases=len(raw['positive']['events'])))
        out['vine_growth_exemption']=dict(value='FAIL' if eg else 'PASS',evidence=dict(faults=eg,loaded=raw['exemption'],worst=len(eg),limit=0,cases=2))
        arms=[];native=[]
        for name in WALK_REGIMES:
            arm,raw=_walk_arm(p,staged,name,baseline);arms.append(arm);native.append(raw)
        bad=check_vines.offences('walking',arms)
        out['walking']=dict(value='FAIL' if bad else 'CAPTURED',evidence=dict(arms=arms,native=native,faults=bad,worst=len(bad),limit=0,cases=sum(len(a['steps']) for a in arms),fresh_judge='sc_walking'))
    except (G.Unmeasured,KeyError,ValueError,TypeError) as exc:
        for bar in BARS:
            if bar not in out:out[bar]=dict(value='UNMEASURED',evidence=dict(why=str(exc),native=evidence,worst=None,limit=0,cases=len(out)))
    finally:
        try:G.edge(p,'Stop')
        finally:p.reload(baseline)
    print('home growth worst=%s; limit=0; cases=%s'%(sum(v['value']=='FAIL' for v in out.values()),sum(v['evidence'].get('cases',0) for v in out.values())),flush=True)
    return out
