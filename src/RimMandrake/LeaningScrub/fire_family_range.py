"""Saved fire-family adapter. Stage originals once; read drives native events.

No read creates a pawn, building or plant. Reload is the range's original saved
fixture, not a scene re-staging. Native observer results contain facts only.
"""
import contextlib
import copy
import json
from pathlib import Path
import fire_accountability_range as P
import colony_walk_range as C
from fire_family_protocol import maker_offences,property_offences,bias_offences,stamping_offences
from collect_runtime_observers import capture_start,capture_stop,decoded

SIZE=(192,192)
DISTURBS=['fire']
INTERFERERS=['hostile','downed','error','weather']
READS_NEEDS=True
OBSERVER='RimMandrake.LeaningScrub.RM_FireObservation'
SETTINGS='RimMandrake.LeaningScrub.RM_LeaningScrubSettings'
LIMIT=P.LIMIT


def need(ok,why):P.need(ok,why)


class PropertyPort(P.Port):
    """Retain the real first positive receipt across a current-schema reload."""
    def __init__(self,session,rect,manifest):
        super().__init__(session);self.rect=rect;self.manifest=manifest;self.serialization=None;self.actual_settings={};self._taking=False
    def get(self,type_,field):
        value=super().get(type_,field)
        if type_==P.SHARED_SETTINGS and field=='traceHorizon':self.actual_settings['shared_trace_horizon']=int(value)
        return value
    def call(self,tool,**args):
        reply=super().call(tool,**args)
        if (tool=='jawa/static_call' and args.get('type')==P.PROPERTY and args.get('method')=='Take'
                and self.serialization is None and not self._taking):
            packet=decoded(reply)
            if P.physical('humanlike_taking',packet)['outcome']!='PASS':return reply
            self._taking=True
            try:
                fixture=self.manifest['fixtures']['humanlike_taking']
                before=self.snapshot(fixture)
                need(before['store']==packet['after'],'serialization did not begin at the real taking result')
                need(before['native']==packet['native'],'paused taking changed native reporting facts')
                name=self.s.id+'_property_positive'
                C.Port(self.s,self.rect).save(name)
                C.Port(self.s,self.rect).reload(name)
                after=self.snapshot(fixture)
                self.serialization=dict(before=before['store'],after=after['store'],native_before=before['native'],native_after=after['native'])
                need(self.serialization['before']==self.serialization['after'] and self.serialization['native_before']==self.serialization['native_after'],'current-schema property evidence changed through reload')
            finally:self._taking=False
        return reply


class Port(P.Port):
    def __init__(self,session,manifest):super().__init__(session);self.m=manifest;self.rect=manifest['rect'];self.ids=','.join(manifest['stampers']+[manifest['actor'],manifest['innocent']])
    def native(self,method,argument=''):
        out=decoded(self.call('jawa/static_call',type=OBSERVER,method=method,args=argument))
        need(isinstance(out,dict),'native fire observation unreadable: '+str(out));return out
    def snapshot(self):return self.native('Snapshot',self.ids)
    def begin(self,frames=LIMIT):return self.native('Begin',';'.join((self.ids,str(frames),str(20000),','.join(map(str,self.rect)))))
    def stop(self):return self.native('Stop')
    def save(self,name):return C.Port(self.s,self.rect).save(name)
    def reload(self,name):return C.Port(self.s,self.rect).reload(name)
    def pin(self,pawn):super().pin(pawn)
    def position(self,pawn):
        rows=[p for p in self.snapshot()['pawns'] if p['id']==pawn];need(len(rows)==1,'original fire actor missing');return rows[0]['cell']
    def goto(self,pawn,cell):
        return self.call('jawa/ordered_job',pawnId=pawn,jobDef='Goto',targetAX=cell[0],targetAZ=cell[1],waitTicks=0)
    def walk(self,pawn,cell):
        import scene_cond as c
        if self.position(pawn)!=list(cell):
            self.goto(pawn,cell)
            out=self.run(until=(c.value('thing:'+pawn,'positionInt.x')==cell[0])&(c.value('thing:'+pawn,'positionInt.z')==cell[1]),limit=LIMIT,speed='Normal')
            need(out.why=='hit' and 0<=out.tick-out.tick_from<=LIMIT,'original lighter did not walk to saved fire station')
        need(self.position(pawn)==list(cell),'original actor actual arrival absent');self.pin(pawn)
    @contextlib.contextmanager
    def capture(self,frames=LIMIT):
        active=False;original=None;holder={}
        try:
            need(self.native('Read').get('active') is False,'another native fire capture is active')
            existing=decoded(self.call('jawa/static_call',type=P.EXPORT,method='ReadWitness',args=''))
            need(isinstance(existing,dict) and existing.get('active') is False,'another shared witness capture is active')
            active=True
            self.begin(frames);state=capture_start(self.call,'witness',','.join(self.m['stampers']),frames)
            holder['state']=state;yield holder
            holder['motion']=self.stop();holder['witness']=capture_stop(self.call,state);active=False
        except BaseException as ex:original=ex;raise
        finally:
            if active:
                for type_,method in ((OBSERVER,'Stop'),(P.EXPORT,'StopWitness')):
                    try:
                        stopped=decoded(self.call('jawa/static_call',type=type_,method=method,args=''))
                        need(stopped.get('active') is False,'native tap failed to stop')
                    except BaseException as ex:
                        if original is not None:original.add_note('native fire capture cleanup: '+str(ex))
                        else:raise
    def advance(self,ticks,rand=None):
        need(type(ticks) is int and 0<ticks<=LIMIT,'fire phase exceeds declared6000tick ceiling')
        out=self.run(until=ticks,limit=ticks,speed='Normal',**({} if rand is None else dict(rand=rand)))
        need(out.why=='hit' and out.tick-out.tick_from==ticks,'native fire phase clock stopped or overran')
        if rand is not None:need(self.s._run.get('randWritten') is True,'actual native RNG replay not acknowledged')
        self.phases.append(dict(kind='native_fire_phase',ticks=ticks,limit=LIMIT,trace=out.trace));return out
    def fire(self,rect,size=1.):return self.call('jawa/map_fire',action='start',rect=','.join(map(str,rect)),fireSize=size)
    def release(self):
        for pid in self.m['stampers']:self.call('jawa/stop_job',pawnId=pid,mode='stopall')


def _id(made):
    need(getattr(made,'id',None) and getattr(made,'state','ok')=='ok','stage original identity absent');return made.id


def stage(session,bay):
    x,z,w,h=bay['rect'];need(w>=SIZE[0] and h>=SIZE[1],'fire family needs its declared192x192 bay')
    at=lambda dx,dz:(x+dx,z+dz)
    # Every wall/terrain preparation precedes the affected cast. The property
    # stage itself builds its sealed room before its original actors.
    walls=[at(dx,dz) for dx in range(163,170) for dz in range(116,123) if dx in (163,169) or dz in (116,122)] + [at(145,dz) for dz in range(110,164) if dz!=135]
    beds=[at(106+7*(i%4),164+7*(i//4)) for i in range(16)]
    grass=[(bx-1,bz-1,3,3) for bx,bz in beds]+[(x+126,z+116,11,11),(x+164,z+117,5,5),(x+147,z+140,2,2)]
    session.stage(terrain=dict(fire_isolation=dict(terrain='Concrete',rect=(x+1,z+1,w-2,h-2))))
    structural=session.stage(terrain={'fuel_soil_'+str(i):dict(terrain='Soil',rect=r) for i,r in enumerate(grass)},
        things=dict(fire_roof_walls=dict(thing='Wall',stuff='BlocksGranite',at=walls),
                    original_burning_source=dict(thing='HandTailoringBench',stuff='WoodLog',at=at(131,120))))
    overlay=session.stage(things=dict(fueled_control_identity=dict(thing='Campfire',at=at(175,148))))
    # Only the returned original fueled-control identity is prepared. Refuel is
    # stage-only; read merely observes actual fuel consumption and no Fire.
    overlay_id=_id(overlay['fueled_control_identity'])
    pre=P.Port(session).call('jawa/thing_refuel',thingId=overlay_id,amount=0)
    need(pre.get('capacity',0)>0,'native fueled overlay capacity unread')
    filled=P.Port(session).call('jawa/thing_refuel',thingId=overlay_id,amount=pre['capacity'])
    need(filled.get('hasFuel') is True,'native fueled overlay did not retain prepared fuel')
    prop=P.stage(session,dict(bay,rect=[x,z,96,96]))
    made=session.stage(cast=dict(fire_innocent=dict(kind='Colonist',at=at(129,121),faction='player'),
        fire_herd=dict(kind='RM_Thunderstep',at=[at(115,117+4*i) for i in range(3)],faction='none')))
    initial=[_id(made['fire_innocent'])]+[_id(p) for p in made['fire_herd']]
    p=P.Port(session);batch=p.call('jawa/get_pawns_batch',pawns=','.join(initial)).get('rows',[])
    need(len(batch)==4 and all(r.get('ok') is True for r in batch),'actual original herd/innocent unread')
    numbers={r['pawn']['thingId']:str(r['pawn']['thingIdNumber']) for r in batch}
    herd=[numbers[_id(v)] for v in made['fire_herd']];innocent=numbers[_id(made['fire_innocent'])]
    for pid in [innocent]+herd:
        for n in ('Food','Rest'):p.call('jawa/pawn_need',pawn=pid,action='need',need=n,level=1.)
        p.pin(pid)
    p.call('jawa/set_draft',pawnId=innocent,drafted=True)
    # The native schema enumerates the whole map, including the later herd.
    census=p.call('jawa/list_pawns',limit=2147483647).get('pawns');need(isinstance(census,list),'complete native population missing')
    for fixture in prop['fixtures'].values():fixture['bound']=len(census)
    plant_ops=[]
    for gx,gz,gw,gh in grass:
        for px in range(gx,gx+gw):
            for pz in range(gz,gz+gh):
                if x+129<=px<=x+133 and z+119<=pz<=z+121:continue # original burning-source footprint stays unplanted
                plant_ops.append(f'Plant_Grass:{px},{pz},1,1')
    p.call('jawa/set_plants',ops=';'.join(plant_ops),growth=1.,density=1.,clearFirst=False)
    p.call('jawa/set_roof_batch',ops=f'RoofConstructed:{x+164},{z+117},5,5')
    cells=p.call('jawa/list_things',defName='Plant_Grass',rect=f'{x+130},{z+118},1,1').get('things',[])
    need(len(cells)==1 and cells[0].get('id'),'original maker ignition grass missing')
    sub=p.call('jawa/list_things',defName='Plant_Grass',rect=f'{x+147},{z+140},2,2').get('things',[])
    need(len(sub)==4 and all(g.get('id') for g in sub),'native subthreshold grass patch incomplete')
    bed_records=[]
    for bx,bz in beds:
        originals=p.call('jawa/list_things',defName='Plant_Grass',rect=f'{bx-1},{bz-1},3,3').get('things',[])
        need(len(originals)==9 and all(g.get('id') for g in originals),'native symmetric fuel bed incomplete')
        bed_records.append(dict(cell=[bx,bz],grass_ids=sorted(g['id'] for g in originals)))
    m=dict(rect=list(bay['rect']),map=prop['map'],actor=prop['ids']['actor'],innocent=innocent,stampers=herd,kind='RM_Thunderstep',
           ignite=cells[0]['id'],lighter_cell=list(at(129,118)),escape=list(at(154,136)),further=list(at(160,150)),
           blaze=[x+130,z+117,3,4],roofed=[x+164,z+117,3,2],subthreshold=[x+147,z+140,2,2],
           beds=bed_records,overlay=overlay_id,source=_id(structural['original_burning_source']))
    source=p.call('jawa/thing_read',thingIds=m['source'],members='thingIDNumber',limit=1)
    need(source.get('truncated') is False and len(source.get('rows',[]))==1,'original burning source identity lost during stage')
    m['source_numeric']=str(source['rows'][0]['values']['thingIDNumber'])
    port=Port(session,m);native=port.snapshot()
    need(len(native['pawns'])==5 and all(p['kind']=='RM_Thunderstep' and p['marker'] and p['wild'] and p['awake'] and p['alive'] for p in native['pawns'] if p['id'] in herd),'actual saved native herd not marker-bound/available: %d pawns %s'%(len(native['pawns']),[{k:q.get(k) for k in ('id','kind','marker','wild','awake','alive')} for q in native['pawns']]))
    p.call('jawa/map_commit')
    return dict(name=bay['name'],rect=list(bay['rect']),manifest=dict(maker=m,property=prop),bay_pawns=list(prop['ids'].values())+[innocent]+herd)


def _join(before,after):
    joined=copy.deepcopy(before);a=joined['raw'];b=after['raw']
    need(not a['active'] and not b['active'] and not a['overflow'] and not b['overflow'],'shared native capture incomplete')
    need(before['subjects']==after['subjects'] and before['settings']==after['settings'],'shared observer identities/settings changed through reload')
    need(a['frames'] and b['frames'] and a['frames'][-1]['tick']+1==b['frames'][0]['tick'],'native shared frames lost across reload')
    a['frames']+=copy.deepcopy(b['frames']);a['acts']+=copy.deepcopy(b['acts']);return joined


def maker(port,baseline):
    import scene_cond as c
    m=port.m;port.reload(baseline);port.walk(m['actor'],m['lighter_cell']);port.release()
    with port.capture(LIMIT+180) as direct:
        port.call('jawa/ordered_job',pawnId=m['actor'],jobDef='Ignite',targetAId=m['ignite'],waitTicks=0)
        out=port.run(until=c.map_.count('Fire',*m['blaze'])>0,limit=LIMIT,speed='Normal')
        need(out.why=='hit','the actual original lighter lit no observed fire')
        port.goto(m['actor'],m['escape']);port.advance(180)
    before=port.snapshot();mid=port.s.id+'_fire_mid';port.save(mid);port.reload(mid);after=port.snapshot()
    with port.capture() as resumed:
        port.goto(m['actor'],m['further']);port.advance(180)
    reload=dict(before=before,after=after,witness=_join(direct['witness'],resumed['witness']),motion=resumed['motion'])
    port.reload(baseline);port.release()
    with port.capture() as no_event:
        port.fire(m['blaze']);port.advance(1200)
    late=late_observer(port,baseline)
    return dict(direct=dict(witness=direct['witness'],motion=direct['motion']),reload=reload,
                no_event=dict(witness=no_event['witness'],motion=no_event['motion']),late=late)


# PF_GS_WITNESS_IDENTITY_WITHOUT_CONTACT (planted_game_side/README.md): identity from a followed trail needs the maker
# within one cell of the trace being followed. Every herd contact of the other arms is a direct witness, identified at
# Record, so no arm ever follows an unidentified trail. Here the act happens about 60 cells from the herd (beyond the
# 24-cell witness radius); the maker walks LATE_REST cells away and stands; one herd member then comes within the
# 4-cell trail radius of the act's source, acquires the trail unidentified and follows it while the maker stands in
# sight but more than one cell from the trace it follows. normalize_witness names any identity taken there.
LATE_BED=15                 # the bed at (127,185), the farthest from the herd
LATE_REST=4                 # cells west of the lighter's cell
LATE_APPROACH=(-2,-2)       # the observer's cell from the lighter's cell: 2.8 cells from the source and from the rest


def late_cells(m):
    bx,bz=m['beds'][LATE_BED]['cell'];light=[bx-2,bz];source=[bx-1,bz]
    return dict(light=light,source=source,rest=[light[0]-LATE_REST,bz],approach=[light[0]+LATE_APPROACH[0],bz+LATE_APPROACH[1]])


def late_observer(port,baseline):
    import scene_cond as c
    m=port.m;cells=late_cells(m);observer=m['stampers'][0]
    port.reload(baseline)
    port.walk(m['actor'],cells['light'])
    grass=port.call('jawa/list_things',defName='Plant_Grass',rect='%d,%d,1,1'%tuple(cells['source'])).get('things',[])
    need(len(grass)==1 and grass[0].get('id'),'late arm source grass missing')
    bx,bz=m['beds'][LATE_BED]['cell']
    with port.capture() as late:
        port.call('jawa/ordered_job',pawnId=m['actor'],jobDef='Ignite',targetAId=grass[0]['id'],waitTicks=0)
        out=port.run(until=c.map_.count('Fire',bx-1,bz-1,3,3)>0,limit=LIMIT,speed='Normal')
        need(out.why=='hit','the late arm lighter lit no observed fire')
        port.goto(m['actor'],cells['rest'])
        out=port.run(until=(c.value('thing:'+m['actor'],'positionInt.x')==cells['rest'][0])&(c.value('thing:'+m['actor'],'positionInt.z')==cells['rest'][1]),limit=LIMIT,speed='Normal')
        need(out.why=='hit','the late arm maker did not reach its rest cell')
        port.pin(m['actor'])
        port.call('jawa/stop_job',pawnId=observer,mode='stopall');port.goto(observer,cells['approach'])
        out=port.run(until=(c.value('thing:'+observer,'positionInt.x')==cells['approach'][0])&(c.value('thing:'+observer,'positionInt.z')==cells['approach'][1]),limit=LIMIT,speed='Normal')
        need(out.why=='hit','the late observer did not reach the act source')
        port.advance(600)
    return dict(witness=late['witness'],motion=late['motion'],cells=cells,observer=observer)


def _opened(result):
    rows=[json.loads(line) for line in Path(result.trace).read_text().splitlines() if line.strip()]
    opened=[r for r in rows if r.get('rec')=='open']
    need(len(opened)==1 and str(opened[0].get('rand','')).isdigit(),'actual native scene-open RNG state absent')
    return opened[0]


def _recorded_rand(result):return str(_opened(result)['rand'])


def bias(port,baseline):
    """Observe first successful adjacent ignitions, retaining every native call."""
    m=port.m;rounds=[];seeds=[]
    for round_ in range(4):
        seed=_recorded_rand(port.advance(1));need(seed not in seeds,'actual RNG regimes repeated; no independent round claimed');seeds.append(seed)
        paired={}
        for arm,on in (('on',True),('off',False)):
            port.reload(baseline)
            with port.setting(SETTINGS,'fireStampEnabled',False),port.setting(SETTINGS,'leanFireEnabled',on):
                replay=port.advance(1,rand=seed)
                centers={}
                for i,bed in enumerate(m['beds']):
                    bx,bz=bed['cell'];actual=port.call('jawa/list_things',defName='Plant_Grass',rect=f'{bx-1},{bz-1},3,3').get('things',[])
                    need(sorted(p['id'] for p in actual)==bed['grass_ids'],'original symmetric fuel changed before spread phase')
                    port.fire([bx,bz,1,1],1.75)
                    fires=port.call('jawa/list_things',defName='Fire',rect=f'{bx},{bz},1,1').get('things',[])
                    need(len(fires)==1,'actual native center ignition absent');centers[str(fires[0]['id'])]=i
                rows=port.call('jawa/thing_read',thingIds=','.join(centers),members='thingIDNumber',limit=16)
                need(rows.get('truncated') is False and len(rows.get('rows',[]))==16,'native center numeric identities incomplete')
                centers={str(r['values']['thingIDNumber']):centers[r['id']] for r in rows['rows']}
                port.begin();active=True;original=None
                try:
                    selected={}
                    for _ in range(LIMIT//30):
                        port.advance(30);observed=port.native('Read')
                        for call in observed['calls']:
                            if call['event']!='spread':continue
                            # Bridge ThingID prefixes differ from numeric observerIDs.
                            num=call['fire'];index=centers.get(num)
                            if index is None or index in selected:continue
                            at=m['beds'][index]['cell']
                            successful=[s for s in call['starts'] if s['returned'] and max(abs(s['cell'][k]-at[k]) for k in (0,1))==1]
                            if successful:selected[index]=dict(call=copy.deepcopy(call),ignition=copy.deepcopy(successful[0]))
                        if len(selected)==16:break
                    observed=port.stop();active=False
                    weather=decoded(port.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_WeatherObservation',method='Snapshot',args=''))
                    need(isinstance(weather,dict) and weather.get('schema')==1 and 'wind' in weather,'native direction unread for spread candidates')
                    paired[arm]=dict(native=observed,first_neighbours=selected,original_centers=centers,replay_trace=replay.trace,replay_open=_opened(replay),weather=weather,actual_enabled=port.get(SETTINGS,'leanFireEnabled'))
                except BaseException as ex:original=ex;raise
                finally:
                    if active:
                        try:port.stop()
                        except BaseException as ex:
                            if original is not None:original.add_note('native spread stop failed: '+str(ex))
                            else:raise
        rounds.append(dict(index=round_,rand=seed,arms=paired))
    return dict(rounds=rounds,seeds=seeds,actual_bias=float(port.get(SETTINGS,'leanFireBias')))


def controls(port,baseline):
    """Original-room/subthreshold/off controls, observed through real ticks."""
    result={}
    for arm,rect,on in (('roofed',port.m['roofed'],True),('subthreshold',port.m['subthreshold'],True),('disabled',port.m['blaze'],False),('overlay',None,True)):
        port.reload(baseline)
        with port.setting(SETTINGS,'fireStampEnabled',on):
            port.release()
            before=port.call('jawa/thing_refuel',thingId=port.m['overlay'],amount=0) if arm=='overlay' else None
            with port.capture() as captured:
                if rect is not None:port.fire(rect)
                port.advance(1200)
            after=port.call('jawa/thing_refuel',thingId=port.m['overlay'],amount=0) if arm=='overlay' else None
        result[arm]=dict(witness=captured['witness'],motion=captured['motion'],fuel_before=before,fuel_after=after)
    return result


def read(session,staged):
    manifest=staged.get('manifest');need(isinstance(manifest,dict) and all(k in manifest for k in ('maker','property')),'saved original fire/property manifest missing')
    port=Port(session,manifest['maker'])
    horizon=int(port.get(P.SHARED_SETTINGS,'traceHorizon'));need(0<=horizon<=5000,'native trail horizon outside supported scene range')
    preview=dict(property_walks=dict(count=7,max_ticks=LIMIT),property_ignition=dict(count=1,max_ticks=LIMIT),property_expiry=dict(count=1,max_ticks=horizon+60),maker_walk=dict(count=1,max_ticks=LIMIT),maker_ignition=dict(count=1,max_ticks=LIMIT),maker_movement=dict(count=2,max_ticks=180),no_event=dict(count=1,max_ticks=1200),bias=dict(count=8,max_ticks=LIMIT),rng_open=dict(count=12,max_ticks=1),stamping_controls=dict(count=4,max_ticks=1200))
    print('saved fire family finite phase preview '+json.dumps(preview,sort_keys=True))
    baseline=session.id+'_fire_original';baseline_sha=port.save(baseline);original=None
    try:
      with contextlib.ExitStack() as guards:
        for type_,field in ((SETTINGS,'modEnabled'),(SETTINGS,'leanEnabled'),(SETTINGS,'fireStampEnabled'),(P.SHARED_SETTINGS,'enabled'),(P.PROPERTY_SETTINGS,'perceptionEnabled')):
            guards.enter_context(port.setting(type_,field,True))
        p=PropertyPort(session,manifest['maker']['rect'],manifest['property']);property_result=P.run(p,manifest['property'])
        property_result.update(serialization=p.serialization,actual_settings=p.actual_settings)
        maker_result=maker(port,baseline)
        spread=bias(port,baseline);stamp_controls=controls(port,baseline)
        faults=maker_offences(maker_result,manifest['maker']);faults['property']=property_offences(property_result,manifest['property'])
        faults['bias']=bias_offences(spread,manifest['maker'])
        faults['stamping']=stamping_offences(maker_result['no_event'],stamp_controls,manifest['maker'])
        evidence=dict(manifest=manifest,maker=maker_result,property=property_result,bias=spread,stamping=stamp_controls,baseline_sha=baseline_sha,phase_preview=preview,phases=port.phases)
        evidence['faults']=faults
        count=7+sum(len(arm['native']['frames']) for row in spread['rounds'] for arm in row['arms'].values())+sum(len(row['motion']['frames']) for row in stamp_controls.values())
        print('saved fire family worst=%d native evidence faults limit=0 cases=%d'%(sum(map(len,faults.values())),count))
        return dict(fire_family=dict(value='FAIL' if any(faults.values()) else 'PASS',evidence=evidence))
    except BaseException as ex:original=ex;raise
    finally:
        try:port.reload(baseline)
        except BaseException as ex:
            if original is not None:original.add_note('fire family baseline restore failed: '+str(ex))
            else:raise
