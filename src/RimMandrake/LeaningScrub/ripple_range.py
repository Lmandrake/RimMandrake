"""Original saved ground-only Ripple and lee; no legacy scene replay."""
import contextlib,math,os
import loaded_payload_range as L
import weather_plain_range as W
import ripple_protocol as P
import loaded_map_flights as FLIGHTS
import stall_forms_producer as SF
from colony_walk import same_setting
from collect_runtime_observers import decoded
Unmeasured=P.Unmeasured
need=P.need
BARS=('ripple','concealment','windbreak_lee','lee_reveal')
SIZE=(1,1)  # The parent primary bay owns a separately recorded250-square auxiliary.
DISTURBS=['weather','wind','downed']
INTERFERERS=['fire','hostile','error']
READS_NEEDS=True
LIMIT=6000  # Existing scene per-predicate ceiling.
OBSERVER='RimMandrake.LeaningScrub.RM_RippleObservation'
SETTINGS=L.SETTINGS
CREATURE='RimMandrake.CreatureBehaviors.RM_CreatureBehaviorsSettings'


def geometry(center,wind,half,wake):
    need(len(wind)==2 and all(P.finite(v) for v in wind) and math.isclose(math.hypot(*wind),1,abs_tol=1e-5),'actual measured unit wind required')
    need(type(half) is int and half>0 and type(wake) is int and wake>0,'actual native pace/wake dimensions required')
    axis=0 if abs(wind[0])>=abs(wind[1]) else 1;side=1 if wind[axis]>=0 else -1;cross=1-axis
    def shift(a,b):
        c=list(center);c[axis]+=side*a;c[cross]+=b;return c
    near=list(center);beyond=shift(wake+2,0)
    # Two perpendicular cells of margin: native rounded one-cell upwind
    # step has a perpendicular displacement of at most one cell.
    wall=[shift(-1,k) for k in range(-half-2,half+3)]
    return dict(axis=axis,side=side,near=near,beyond=beyond,wall=wall,
                reverse_wall=[shift(1,k) for k in range(-half-2,half+3)],
                pace=[shift(0,-half),shift(0,half)],beyond_pace=[shift(wake+2,-half),shift(wake+2,half)],observer=shift(wake+4,0))


class Port(L.Port):
    def __init__(self,session,manifest):super().__init__(session,manifest.get('rect',[0,0,250,250]));self.m=manifest
    def get(self,*args):return super().get(SETTINGS,args[0]) if len(args)==1 else super().get(*args)
    def native(self):
        ids=self.m['ids'];packet=self.static(OBSERVER,'Snapshot',';'.join([ids['observer']]+[v for k,v in ids.items() if k!='observer']))
        need(isinstance(packet,dict) and not packet.get('error'),'native original Ripple facts unread: '+str(packet));return packet
    def roster(self):return self.static(OBSERVER,'Roster')
    @contextlib.contextmanager
    def settings(self,**values):
        with contextlib.ExitStack() as stack:
            for key,value in values.items():stack.enter_context(self.setting(SETTINGS,key,value))
            yield
    def weather(self,name):
        port=W.Port(self.s);out=port.weather(name);self.phases.extend(port.phases);return out
    def position(self,pawn):
        if pawn==self.m['ids']['observer']:return self.native()['observer_cell']
        rows=[p for p in self.native()['pawns'] if p['id']==pawn];need(len(rows)==1,'original Ripple pawn missing');return rows[0]['cell']
    def goto(self,pawn,cell):self.call('jawa/ordered_job',pawnId=pawn,jobDef='Goto',targetAX=cell[0],targetAZ=cell[1],waitTicks=0)
    def walk(self,pawn,cell):
        import scene_cond as c
        if self.position(pawn)!=list(cell):
            self.goto(pawn,cell)
            result=self.advance(LIMIT,until=(c.value('thing:'+pawn,'positionInt.x')==cell[0])&(c.value('thing:'+pawn,'positionInt.z')==cell[1]))
            need(result.why=='hit','original Ripple actor failed ordinary path')
        need(self.position(pawn)==list(cell),'actual original Ripple arrival missing');self.pin(pawn)
    def shot(self,pawn,label):
        at=self.position(pawn);camera=self.native()['camera_size'];need(P.finite(camera) and camera>0,'actual existing camera scale unread')
        r=self.call('rimworld/screenshot_cell_rect',rootSize=camera,x=at[0]-4,z=at[1]-4,width=9,height=9,paddingCells=0,fileName='lscrub_ripple_'+label+'_'+str(self.native()['tick']))
        need(isinstance(r.get('path'),str) and r['path'],'actual ordinary-zoom Ripple capture missing');return r['path']
    def capture(self,method,args=''):return self.static(OBSERVER,method,args)


def _id(value):
    need(getattr(value,'id',None) and getattr(value,'state','ok')=='ok','native original fixture did not read back');return value.id


def stage(session,bay):
    """Every original auxiliary map, wall, plant, actor and designation exists here."""
    import stage_map
    initial=dict(rect=[0,0,250,250]);p=Port(session,initial);home=p.map()['mapId']
    raw=bay.get('world_tile',os.environ.get('LSCRUB_RIPPLE_TILE',''))
    need((type(raw) is int and raw>=0) or (isinstance(raw,str) and raw.isdigit()),'set measured map-free LSCRUB_RIPPLE_TILE; no guessed world tile')
    original=None
    tile=int(raw);receipt=p.call('jawa/world_tile_map_generate',tile=tile,biome='RM_LeaningScrub',sizeX=250,sizeZ=250,_rimBridgeTimeoutMs=600000)
    need(receipt.get('wasAlreadyGenerated') is False and type(receipt.get('mapId')) is int,'Ripple auxiliary tile already generated or stable mapId absent')
    try:
        p.call('jawa/set_current_map',mapId=receipt['mapId'])
        info=p.map();identity=L._identity(info,bay['name']+'.ripple')
        need(identity['mapId']==receipt['mapId'] and identity['tile']==tile and identity['size']==[250,250] and identity['biome']=='RM_LeaningScrub','actual generated Ripple map differs')
        class Client:
            def call(self,tool,args,check=False):return p.call(tool,**args)
        empty=stage_map.empty_map(Client(),250,250,lambda line:None);need(not empty,'generated auxiliary still contains foreign pawns')
        flight=FLIGHTS.prune_current(p,identity['mapId']);roster=p.roster();chosen=P.select_roster(roster)
        swimmers=[r for r in roster['kinds'] if r.get('swimmer') is True and r.get('animal') is True and r.get('flight')==0 and r.get('save_compressible') is False and P.finite(r.get('body')) and 0<r['body']<=roster['max_body']]
        need(swimmers,'actual grounded crust-swimmer within current small body band absent')
        swimmer=sorted(swimmers,key=lambda r:r['kind'])[0]
        centers=dict(small=[45,45],medium=[115,45],designated=[185,45],lee=[45,145],reverse=[115,145],furniture=[185,145],bare=[20,230],tame=[45,230],swimmer=[70,230],mental=[95,230],downed=[120,230])
        cast={'ripple_observer':dict(kind='Colonist',faction='player',at=(220,230))}
        for role,at in centers.items():cast['ripple_'+role]=dict(kind=(swimmer if role=='swimmer' else chosen['medium' if role=='medium' else 'small'])['kind'],faction='player' if role=='tame' else 'none',at=tuple(at))
        made=session.stage(cast=cast,terrain={'ripple_soil':dict(terrain='Soil',rect=(1,1,248,248))})
        ids={role:_id(made['ripple_'+role]) for role in ('observer',*centers)}
        m=dict(name=bay['name']+'.ripple',home=home,rect=[0,0,250,250],map=identity['mapId'],tile=tile,size=[250,250],ids=ids,max_body=roster['max_body'],roster=roster,chosen=chosen,swimmer=swimmer,centers=centers,flight_cleanup=flight,range_maps=[identity],bay_pawns=list(ids.values()))
        p=Port(session,m)
        p.call('jawa/pawn_gear',pawn=ids['observer'],action='equip',**{'def':'Bow_Recurve'}) # The hunter's ranged weapon: every gun of the bolt-action class is cut on the shipped Cherry Picker list.
        for pid in ids.values():
            for field in ('Food','Rest'):p.call('jawa/pawn_need',pawn=pid,action='need',need=field,level=1.)
            p.pin(pid)
        p.call('jawa/set_draft',pawnId=ids['observer'],drafted=True)
        priority=p.call('jawa/set_work_priority',pawnId=ids['observer'],workType='Hunting',priority=1,manualPriorities=True)
        need(priority.get('readBack')==1,'actual Hunting work-tab control did not read back')
        snap=p.native();rows={r['id']:r for r in snap['pawns']}
        need(all(r['flight_capable'] is False and r['flying'] is False for r in rows.values()),'spawned actual candidate can fly; no ticking permitted')
        need(0<rows[ids['small']]['body']<=m['max_body']<rows[ids['medium']]['body']<=2*m['max_body'],'spawned original native sizes do not fill both loaded bands')
        need(all(P.finite(r.get('speed')) and r['speed']>0 for r in rows.values()),'actual spawned speed unread')
        half=math.ceil(max(rows[ids[k]]['speed'] for k in ('small','medium','designated','lee','reverse','furniture'))*roster['check_interval']/60*3)
        need(0<half<=24,'measured four-pass pacing strip does not fit separated auxiliary lanes')
        wind=W.Port(session).native()['wind'];lanes={role:geometry(centers[role],wind,half,roster['wake_length']) for role in ('small','medium','designated','lee','reverse','furniture')}
        walls=lanes['lee']['wall']+lanes['reverse']['reverse_wall']
        p.call('jawa/spawn_batch',ops=';'.join('Wall:%d,%d'%tuple(c) for c in walls),stuff='Steel')
        # A genuine furniture control uses the same upwind cells, but native
        # Stool is passable/non-wind-blocking; actual flags are retained below.
        p.call('jawa/spawn_batch',ops=';'.join('Stool:%d,%d'%tuple(c) for c in lanes['furniture']['wall']),stuff='Steel')
        fuzz=[]
        for role,at in centers.items():
            if role=='bare':continue
            if role in lanes:
                axis=lanes[role]['axis'];r=[at[0]-half-2,at[1]-half-2,2*half+5,2*half+5]
                # Covers the separate original beyond-wake pace as well.
                r[axis]-=roster['wake_length']+2;r[axis+2]+=2*(roster['wake_length']+2)
            else:r=[at[0]-2,at[1]-2,5,5]
            fuzz.append('RM_Fuzz:'+','.join(map(str,r)))
        p.call('jawa/set_plants',ops=';'.join(fuzz),growth=1.,density=1.,clearFirst=False)
        at=centers['designated'];p.call('jawa/designate_batch',action='add',designation='Hunt',rect=f'{at[0]},{at[1]},1,1')
        p.call('jawa/map_commit')
        with p.settings(modEnabled=True,leanWakesEnabled=True):snap=p.native()
        m.update(original_defs={r['id']:r['def'] for r in snap['pawns']},lanes=lanes,half=half,wind=wind,initial=snap,
                 physical=dict(walls=p.things('Wall'),furniture=p.things('Stool'),loaded=p.defs(['ThingDef/Wall','ThingDef/Stool'],'blockWind,passability,saveCompressible')))
        loaded={r['defName']:r.get('fields',{}) for r in m['physical']['loaded'] if r.get('found') is True}
        need(loaded.get('Wall',{}).get('blockWind') is True and loaded['Wall'].get('passability')=='Impassable','actual genuine wall flags are not blockWind+Impassable')
        stool=loaded.get('Stool',{});need('blockWind' in stool and 'passability' in stool and not(stool['blockWind'] is True and stool['passability']=='Impassable'),'actual furniture is a genuine wind blocker or flags unread')
        need(all(r['cover']==(r['id']!=ids['bare']) for r in snap['pawns']),'actual original fuzz/bare staging did not read back')
        need(all(r['lee']==(r['id']==ids['lee']) for r in snap['pawns']),'actual genuine/reverse/furniture lee layout did not read back')
        return m
    except BaseException as error:original=error;raise
    finally:
        try:p.call('jawa/set_current_map',mapId=home)
        except BaseException as error:
            if original is not None:original.add_note('Ripple stage parent-map restoration: '+str(error))
            else:raise


def _samples(p,m,name,weather,mode,roles):
    start=p.native()['tick'];rows=[]
    # Native Ripple runs every60 ticks. Allow its hide/show pass plus the
    # actual native hediff fade (read by the observer) before deciding still.
    if mode=='still':
        p.advance(2*m['roster']['check_interval']+m['roster']['fade_ticks'])
        for _ in range(3):p.advance(m['roster']['check_interval']);rows.append(p.native())
    else:
        role=roles[0];pid=m['ids'][role];lane=m['lanes'][role];pace=lane['beyond_pace'] if name.endswith('_beyond') else lane['pace']
        p.walk(pid,pace[0]);p.advance(2*m['roster']['check_interval']+m['roster']['fade_ticks']);p.goto(pid,pace[1])
        for index in range(LIMIT//m['roster']['check_interval']):
            p.advance(m['roster']['check_interval']);snap=p.native();subject=next(r for r in snap['pawns'] if r['id']==pid)
            if index>=2 and subject['moving']:rows.append(snap)
            if not subject['moving']:break
        p.pin(pid)
    end=p.native()['tick'];out=dict(name=name,mode=mode,subjects=roles,weather=weather,from_tick=start,to_tick=end,snapshots=rows)
    out['faults']=P.offences(m,out);return out



def _snapshots(p,m,name,weather,mode,roles):
    active=False;original=None
    try:
        need(SF.edge(p,'Read').get('active') is False,'another native pass recorder is active')
        active=True
        SF.edge(p,'Begin',f"{p.s.id}_ripple,{LIMIT},2;actor={m['ids']['observer']},prey={m['ids'][roles[0]]}")
        out=_samples(p,m,name,weather,mode,roles)
        packet=SF.edge(p,'Stop');active=False;out['native_passes']=packet
        out['faults']+=P.pass_offences(m,out,packet);return out
    except BaseException as error:original=error;raise
    finally:
        if active:
            try:SF.edge(p,'Stop')
            except BaseException as error:
                if original is not None:original.add_note('native Ripple pass stop failed: '+str(error))
                else:raise

def _natural_hunt(p,m,hidden):
    target=m['ids']['designated'];actor=m['ids']['observer'];out=[];original=None
    # The native think tree runs on releasing the original Wait. This is an
    # action, outside Snapshot; its actual callback is captured passively.
    p.call('jawa/set_draft',pawnId=actor,drafted=False)
    try:
        census=p.call('jawa/pawn_census',ids=actor,includeDead=True,limit=1)
        rows=census.get('pawns',[])
        need(not census.get('truncated') and not census.get('readErrors') and len(rows)==1 and rows[0].get('id')==actor,'original Hunt observer census missing')
        if (rows[0].get('job') or {}).get('def')=='Wait':p.call('jawa/pen_release',pawns=actor,includeHumanlike=True)
        for _ in range(LIMIT//m['roster']['check_interval']):
            packet=p.capture('ReadDraws');need(not packet.get('failure'),'passive Hunt recorder failed: '+str(packet))
            out=[r for r in packet.get('hunts',[]) if r.get('hidden') is hidden]
            if out:break
            p.advance(m['roster']['check_interval'])
        return out
    except BaseException as error:original=error;raise
    finally:
        faults=[]
        for action in (lambda:p.pin(actor),lambda:p.call('jawa/set_draft',pawnId=actor,drafted=True)):
            try:action()
            except BaseException as error:faults.append(str(error))
        if faults:
            why='native Hunt restoration: '+'; '.join(faults)
            if original is not None:original.add_note(why)
            else:raise Unmeasured(why)


def read(session,staged):
    p=Port(session,staged);m=staged;records=[];draws=[];captures=[];hunts=[];baseline=session.id+'_ripple_saved_original';saved=False;active=False;original=None
    try:
        p.call('jawa/set_current_map',mapId=m['map']);native=p.native()
        need((native['map'],native['tile'],native['size'])==(m['map'],m['tile'],m['size']),'saved auxiliary identity changed')
        FLIGHTS.require_clear(p);p.save(baseline);saved=True
        for name,weather,settings in [('normal','Clear',{}),('gale','RM_Gale',{}),('stall','RM_Stall',{}),('off','Clear',{'rippleEnabled':False}),('wakes_off','Clear',{'leanWakesEnabled':False}),('swimmer_off','Clear',{})]:
            p.reload(baseline);p.call('jawa/set_current_map',mapId=m['map'])
            with p.settings(modEnabled=True,rippleEnabled=True,leanWakesEnabled=True):
                with p.settings(**settings),p.setting(CREATURE,'sandSwimEnabled',name!='swimmer_off'):
                    p.weather(weather)
                    roles=list(k for k in m['ids'] if k!='observer')
                    for role in roles:
                        if role=='mental':
                            p.call('jawa/pawn_mental',pawn=m['ids']['mental'],action='start',state='PanicFlee',forced=True,forceWake=True);p.pin(m['ids']['mental'])
                        at=m['centers'][role];observer=m['lanes'][role]['observer'] if role in m['lanes'] else [at[0],at[1]-8]
                        p.walk(m['ids']['observer'],observer)
                        records.append(_snapshots(p,m,name+'_still',weather,'still',[role]))
                    if name in ('normal','gale','stall','wakes_off'):
                        for role in ('small','medium','lee','reverse','furniture'):
                            p.walk(m['ids']['observer'],m['lanes'][role]['observer'])
                            records.append(_snapshots(p,m,name+'_moving',weather,'moving',[role]))
                            if role=='lee' and name=='normal':records.append(_snapshots(p,m,name+'_moving_beyond',weather,'moving',[role]))
                    if name in ('normal','off'):
                        p.walk(m['ids']['observer'],m['lanes']['designated']['observer'])
                        draw_ids=[m['ids']['small'],m['ids']['bare']]
                        # Warm native render trees via actual captures; no Draw method is called.
                        for pid in draw_ids:captures.append(p.shot(pid,name+'_before'))
                        frame=p.native();bound=sum(r['draw_requests'] or 0 for r in frame['pawns'] if r['id'] in draw_ids);need(bound>0,'actual world draw-request bound unread')
                        active=True;armed=p.capture('BeginDraws',';'.join(map(str,[bound,LIMIT,LIMIT,m['ids']['observer'],m['ids']['designated'],*draw_ids])))
                        need(armed.get('active') is True,'actual native draw/Hunt recorder did not arm')
                        try:
                            for pid in draw_ids:captures.append(p.shot(pid,name))
                            hunts+=_natural_hunt(p,m,name=='normal')
                            packet=p.capture('StopDraws');active=False;draws.append(dict(regime=name,packet=packet,ids=draw_ids,faults=P.draw_offences(m,packet,draw_ids,captures)))
                        finally:
                            if active:p.capture('StopDraws');active=False
        # Downed is a real negative input on the original healthy baseline,
        # followed by normal native passes; no heal or replacement is used.
        p.reload(baseline);p.call('jawa/set_current_map',mapId=m['map'])
        with p.settings(modEnabled=True,rippleEnabled=True,leanWakesEnabled=True):
            p.weather('Clear');p.call('jawa/pawn_force_incapacitate',pawn=m['ids']['downed'],action='downed',allowBleedingWounds=False)
            at=m['centers']['downed'];p.walk(m['ids']['observer'],[at[0],at[1]-8]);records.append(_snapshots(p,m,'downed_still','Clear','still',['downed']))
        V=L.validation();lee_checks=[]
        for role,regime,genuine in [('lee','normal',True),('reverse','normal',False),('furniture','normal',False),('lee','wakes_off',False)]:
            samples=P.lee_samples(m,records,role,regime)
            lee_checks.append(dict(role=role,regime=regime,samples=samples,faults=V._lee_offences(samples,genuine=genuine)))
        faults=[b for r in lee_checks for b in r['faults']]+[b for r in records for b in r['faults']]+[b for r in draws for b in r['faults']]+P.hunt_offences(m,hunts)
        evidence=dict(manifest=m,records=records,draws=draws,captures=captures,natural_hunt=hunts,lee_checks=lee_checks,phases=p.phases,flight_checks=p.flight_checks,worst=len(faults),limit=0,cases=sum(len(r['snapshots']) for r in records),faults=faults,visual_acceptance=False,visual_checks=['sc_concealment','sc_lee_reveal'])
        value=('UNMEASURED' if any(b.startswith('UNMEASURED:') for b in faults) else 'FAIL') if faults else 'CAPTURED'
        return {bar:dict(value=value,evidence=evidence) for bar in BARS}
    except BaseException as error:original=error;raise
    finally:
        cleanup=[]
        if active:
            try:p.capture('StopDraws')
            except BaseException as error:cleanup.append('native capture stop: '+str(error))
        if saved:
            try:p.reload(baseline)
            except BaseException as error:cleanup.append('original saved restoration: '+str(error))
        try:p.call('jawa/set_current_map',mapId=m['home'])
        except BaseException as error:cleanup.append('original parent map restoration: '+str(error))
        if cleanup:
            why='; '.join(cleanup)
            if original is not None:original.add_note(why)
            else:raise Unmeasured(why)
