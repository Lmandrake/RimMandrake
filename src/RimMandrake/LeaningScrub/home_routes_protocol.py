"""Original-state route protocol; actual jobs and independently sampled engine fields.

No path, permission, scratch, haul or growth decision is implemented here. The
production export and native world stream remain separate until reconciliation.
"""
import copy
import json
import re

from collect_runtime_observers import capture_start,capture_stop,static,normalize_route

LIMIT=6000  # Existing ordered/home route scene phase ceiling, in game ticks.
POLL=96     # Investigator batching only; native fields are sampled every tick.
BARS=('ordered_crossing_policy','ordered_travel')


class Unmeasured(RuntimeError):pass
class Failed(RuntimeError):pass


def require(condition,why):
    if not condition:raise Unmeasured(why)


def checked(port,tool,**args):
    value=port.call(tool,**args)
    require(isinstance(value,dict) and value.get('success') is True,tool+' refused: '+str(value))
    return value


def expand_native(rows,names,start,end):
    """Expand native sampled-every-tick/change-only tracks within a complete run."""
    require(isinstance(rows,list) and rows,'native trace absent')
    numbers=[r.get('n') for r in rows]
    require(all(type(n) is int for n in numbers) and numbers==list(range(numbers[0],numbers[0]+len(rows))),'native row gap')
    opens=[r for r in rows if r.get('rec')=='open'];ends=[r for r in rows if r.get('rec')=='end']
    close=rows[-1]
    require(len(opens)==len(ends)==1 and ends[0].get('tick')==end,'native run endpoints absent or different')
    require(close.get('rec')=='close' and close.get('drained') is True and close.get('dropped')==0
            and close.get('rows')==len(rows)-1,'native trace not complete and drained')
    require(opens[0].get('tick')==start and close.get('paused') is True and close.get('tickAfter')==end,'native clock ran beyond the declared interval')
    require(not any(r.get('rec') in ('fault','link','reconcile') for r in rows),'native trace fault/identity replacement')
    values={};by_tick={};names=set(names)
    for row in rows:
        if row.get('rec')!='track' or row.get('name') not in names:continue
        require(type(row.get('tick')) is int and start<=row['tick']<=end,'native track outside run')
        state=row.get('st')
        # A null intermediate current job has no id/def/startTick. It remains
        # an explicit null observation, never a replacement job.
        job_field='.jobs.curJob.' in row['name']
        require(state=='ok' or job_field and state=='null','native track unread: '+str(row))
        by_tick.setdefault(row['tick'],[]).append(row)
    result=[]
    for tick in range(start,end+1):
        for row in by_tick.get(tick,[]):values[row['name']]=row.get('v')
        require(names<=values.keys(),'native first value missing: '+','.join(sorted(names-values.keys())))
        if tick>start:result.append(dict(tick=tick,values=copy.deepcopy(values)))
    return result


def reconcile(raw,native,metadata,before,after):
    for frame in raw.get('frames',[]):
        token=frame.get('token')
        if token is not None:
            require(str(token.get('map'))==str(frame.get('map')),'scope foreign map')
            require(str(token.get('pawn'))==str(frame.get('pawn')) and str(token.get('job'))==str(frame.get('job')),'scope foreign pawn/job')
    try:return normalize_route(raw,native,metadata,before,after)
    except (KeyError,ValueError,TypeError,IndexError,StopIteration) as exc:raise Unmeasured(str(exc)) from exc


def cancel_chain_window(raw,native,metadata,tick):
    """The paused command follows the last tick sample at the same clock value.

    The route check uses a half-open job lifetime. Its chain window therefore
    ends before that boundary sample. The caller retains and checks the full
    native/production streams, and the native before/after cancellation reads.
    No boundary observation is deleted from the returned scene evidence.
    """
    require(any(e.get('kind')=='cancel' and e.get('tick')==tick for e in raw['events']),'cancel boundary lacks its actual cleanup event')
    production=copy.deepcopy(raw);facts=copy.deepcopy(metadata)
    production['frames']=[f for f in production['frames'] if f['tick']<tick]
    facts['cells']=[f for f in facts['cells'] if f['tick']<tick]
    require(len(production['frames'])>=3,'cancel chain lacks an independently observed interior')
    return production,native,facts


def control_faults(r):
    bad=[]
    for key in ('detour_delivered','blocked_source_left','reopened_delivered','haul_delivered'):
        if not isinstance(r.get(key),(int,float)) or r[key]<=0:bad.append(key+': no observed useful/control count')
    for key in ('travel_out','travel_return','cancel_observed','reload_equal','body_free_move','body_above','replanned'):
        if r.get(key) is not True:bad.append(key+': missing positive observation')
    for key in ('unauthorized','after_complete','after_cancel','after_reload','blocked_body','foreign_token','forced_token'):
        if not isinstance(r.get(key),list):bad.append(key+': observation channel absent')
        elif r[key]:bad.append(key+': '+str(r[key][:3]))
    return bad


PAWN_PATHS=('thingIDNumber','Position.x','Position.z','pather.nextCell.x','pather.nextCell.z','pather.curPathJobIsStale',
            'pather.lastPathedTargetPosition.x','pather.lastPathedTargetPosition.z','health.summaryHealth.SummaryHealthPercent')


def native_job_text(text):
    if text=='null':return None
    match=re.match(r'^([A-Za-z_]\w*) \(Job_(\d+)\)(?: |$)',str(text))
    require(match is not None,'native Job.ToString is unread: '+str(text))
    return match[1]+'#'+match[2]


def saved_identity(frame):
    # Pawn_PathFollower.ExposeData does not save lastPathedTargetPosition or
    # the path request. Keep those observations, but compare promised saved
    # actor/job/cell/health/growth identity rather than transient path caches.
    return dict(tick=frame['tick'],values={k:v for k,v in frame['values'].items() if '.pather.' not in k})


class Journey:
    def __init__(self,port,manifest):
        self.p,self.m=port,manifest;self.record=[];self.active=None
        require(all(k in manifest for k in ('actors','hazards','alias','rect','source','home','gate','threshold')),'route fixture manifest incomplete')
        self.names={}
        for name,pawn in self.m['actors'].items():
            self.names.update({self.m['alias'][name]+'.'+path:('thing:'+pawn,path) for path in PAWN_PATHS})
            self.names[self.m['alias'][name]+'.job']=None
        for h in self.m['hazards']:
            for path in ('Position.x','Position.z','Growth'):
                self.names[h['alias']+'.'+path]=('thing:'+h['id'],path)

    def native(self):
        reads=[dict(of=pair[0],path=pair[1]) for pair in self.names.values() if pair is not None]
        reply=checked(self.p,'jawa/read_paths',reads=json.dumps(reads))
        wanted={pair:name for name,pair in self.names.items() if pair is not None};values={}
        require(type(reply.get('tick')) is int and reply.get('paused') is True,'native clock is unread or running')
        for row in reply.get('values',[]):
            pair=(row.get('of'),row.get('path'));require(pair in wanted,'unexpected native path')
            name=wanted[pair];state=row.get('state')
            require(state=='ok' or '.jobs.curJob.' in name and state=='null','native path unread: '+str(row))
            values[name]=row.get('v')
        jobs=checked(self.p,'jawa/thing_read',thingIds=','.join(self.m['actors'].values()),members='CurJob')
        rows=jobs.get('rows',[])
        require(not jobs.get('truncated') and {r.get('id') for r in rows}==set(self.m['actors'].values()),'native paused job census incomplete')
        for name,pawn in self.m['actors'].items():
            row=next(r for r in rows if r['id']==pawn)
            require(not row.get('missing') and 'CurJob' in row.get('values',{}),'native current job missing')
            values[self.m['alias'][name]+'.job']=native_job_text(row['values']['CurJob'])
        require(values.keys()==self.names.keys(),'native path census incomplete')
        return dict(tick=reply['tick'],values=values)

    def field(self,frame,actor,path):
        if path=='jobs.curJob.def.defName':
            value=self.job(frame,actor);return None if value is None else value.rsplit('#',1)[0]
        return frame['values'][self.m['alias'][actor]+'.'+path]
    def cell(self,frame,actor):return [int(self.field(frame,actor,'Position.x')),int(self.field(frame,actor,'Position.z'))]
    def job(self,frame,actor):
        return frame['values'][self.m['alias'][actor]+'.job']
    def number(self,frame,actor):
        # jawa/read_paths sends every number as a double; the route export and the job records want the integer.
        value=self.field(frame,actor,'thingIDNumber')
        require(type(value) in (int,float) and not isinstance(value,bool) and value==int(value) and value>0,'native pawn thing number unread: '+repr(value))
        return int(value)
    def scope(self,actor):return static(self.p.call,'ReadRouteState',str(self.number(self.native(),actor)))
    def items(self):
        r=checked(self.p,'jawa/list_things',rect=','.join(map(str,self.m['rect'])),limit=10000)
        require(r.get('isCompleteList') is True,'physical resource census truncated')
        return r.get('things',[])
    def body_sizes(self):
        reply=checked(self.p,'jawa/thing_read',thingIds=','.join(self.m['actors'].values()),members='BodySize')
        rows=reply.get('rows',[])
        require(not reply.get('truncated') and {r.get('id') for r in rows}==set(self.m['actors'].values()),'actual body census incomplete')
        result={}
        for r in rows:
            require(not r.get('missing') and 'BodySize' in r.get('values',{}),'actual BodySize property unread')
            result[r['id']]=float(r['values']['BodySize'])
        return result

    def delivered(self):
        x,z,w,h=self.m['stockpile']
        return sum(r.get('stackCount',0) for r in self.items() if r.get('def')=='Steel' and x<=r['x']<x+w and z<=r['z']<z+h)
    def left(self):
        return sum(r.get('stackCount',0) for r in self.items() if r.get('id')==self.m['source'])
    def gate(self,closed):
        x,z=self.m['gate'];r=checked(self.p,'jawa/set_forbidden',rect=f'{x},{z},1,1',forbidden=closed)
        require(r.get('changed')==1 and r.get('failedVerify')==0,'original detour gate forbid control unread')
        return dict(tick=self.native()['tick'],kind='detour_forbidden',closed=closed,cell=[x,z])

    def play(self,actor,ticks):
        require(type(ticks) is int and ticks>0,'route play requires positive ticks')
        before=self.native();start=before['tick'];result=self.p.play(ticks,self.names)
        require(result['tick_from']==start and result['tick']==start+ticks,'clock discontinuity')
        frames=expand_native(result['rows'],self.names,start,start+ticks)
        require(frames[-1]==self.native(),'native trace differs from independent paused read')
        return frames,result['rows']

    def order(self,actor,job,**args):
        before=self.native()
        r=checked(self.p,'jawa/ordered_job',pawnId=self.m['actors'][actor],jobDef=job,waitTicks=0,**args)
        require(r.get('accepted') is True,'player job was not accepted: '+str(r))
        after=self.native();events=[]
        if self.job(before,actor)!=self.job(after,actor) and self.field(after,actor,'jobs.curJob.def.defName')==job:
            # Actual ordered API readback plus native current-job id/startTick,
            # not the production capture's lifecycle projection.
            stamp=checked(self.p,'jawa/read_paths',of='thing:'+self.m['actors'][actor],path='jobs.curJob.startTick')
            values=stamp.get('values',[])
            require(len(values)==1 and values[0].get('state')=='ok','native job startTick missing')
            events=[dict(rec='job_start',tick=int(values[0]['v']),
                thing=self.number(after,actor),alias=self.m['alias'][actor],job=self.job(after,actor),current=True)]
        return events

    def capture(self,actor):
        require(self.active is None,'previous route capture still active')
        self.active=capture_start(self.p.call,'route',str(self.number(self.native(),actor)),LIMIT+POLL)
    def stop(self):
        require(self.active is not None,'route capture absent')
        r=capture_stop(self.p.call,self.active)['raw'];self.active=None;return r

    def branch(self,name,actor,job=None,target=None,closed=True,reload=False,cancel=False,ordinary=False,obstruct=False,reopen=False,blocked=False):
        self.p.reload(self.m['baseline']);self.gate(closed)
        initial=self.native();initial_home=self.cell(initial,actor);initial_delivery=self.delivered()
        native=[];events=[];segments=[];saved=None;loaded=None;visited=False;returned=False;elapsed=0
        health=checked(self.p,'jawa/list_pawns',rect=','.join(map(str,self.m['rect'])),includeHealth=True,limit=10000)
        require(all(isinstance(p.get('health'),dict) for p in health.get('pawns',[]) if p.get('id') in self.m['actors'].values()),'native health preconditions unread')
        row=dict(name=name,actor=actor,initial=initial,frames=native,controls=[],native_events=events,raw=segments,health_before=health,body_sizes_before=self.body_sizes(),foreign_tokens=[])
        self.record.append(row);self.capture(actor)
        if job:
            args=dict(targetAId=target,count=self.m['count']) if job=='RM_ExpeditionHaul' else dict(targetAX=target[0],targetAZ=target[1])
            events.extend(self.order(actor,job,**args))
        else:
            checked(self.p,'jawa/pen_release',pawns=self.m['actors'][actor],includeHumanlike=True)
        raw_actor=str(self.number(initial,actor));alias=self.m['alias'][actor]
        while elapsed<LIMIT:
            frames,taps=self.play(actor,min(POLL,LIMIT-elapsed));elapsed+=len(frames);native.extend(frames)
            events.extend(r for r in taps if r.get('rec') in ('job_start','job_end') and r.get('alias')==alias)
            last=frames[-1];cell=self.cell(last,actor);state=self.scope(actor)
            require(state.get('pawn')==raw_actor,'route scope read changed original actor')
            if state.get('token') is not None:
                token=state['token'];require(all(str(token.get(k))==str(state.get(k)) for k in ('pawn','map','job')),'active chain scope mismatch')
            destination=(target if target is not None else self.m['source_cell']) if job!='RM_ExpeditionHaul' else self.m['source_cell']
            visited|=any(abs(self.cell(f,actor)[0]-destination[0])+abs(self.cell(f,actor)[1]-destination[1])<=1 for f in frames)
            active=self.field(last,actor,'jobs.curJob.def.defName')
            if job in ('RM_ExpeditionRoute','RM_ExpeditionHaul') and actor=='worker' and state.get('token') is not None and 'foreign_order' not in row:
                row['foreign_order']=dict(tick=last['tick'],native_events=self.order('other','Goto',targetAX=self.m['destination'][0],targetAZ=self.m['destination'][1]))
            if reload and saved is None and state.get('token',{}):
                segments.append(self.stop());saved=dict(native=self.native(),scope=self.scope(actor))
                name_=self.m['baseline']+'_active';self.p.save(name_);self.p.reload(name_)
                loaded=dict(native=self.native(),scope=self.scope(actor))
                row['reload_equal']=saved['scope']==loaded['scope'] and saved_identity(saved['native'])==saved_identity(loaded['native'])
                require(row['reload_equal'],'active saved scope/native clock/identity changed')
                self.capture(actor)
            if obstruct and active=='HaulToCell':
                row['controls'].append(dict(input=self.gate(True),before=last))
                obstruct=False;closed=True
            if reopen and elapsed>=LIMIT//2:
                row['controls'].append(dict(input=self.gate(False),before=last))
                reopen=False;closed=False
            for foreign in self.m['actors']:
                if foreign!=actor:
                    scope=self.scope(foreign)
                    if scope.get('token') is not None:row['foreign_tokens'].append(dict(tick=last['tick'],actor=foreign,scope=scope))
            if cancel and loaded is not None and active==job:
                before=self.native();reply=checked(self.p,'jawa/stop_job',pawnId=self.m['actors'][actor],mode='endcurrent',jobCondition='InterruptForced')
                after=self.native();require(reply.get('beforeJob')==job and self.job(before,actor)!=self.job(after,actor),'cancellation not independently observed')
                events.append(dict(rec='job_end',tick=before['tick'],thing=self.number(before,actor),alias=alias,job=self.job(before,actor),cond='InterruptForced'))
                row['cancel']=dict(before=before,after=after,reply=reply);cancel=False
            ended=job is not None and visited and active!=job
            if blocked and elapsed>=POLL*2:break
            if ended and cell==initial_home:returned=True
            if ordinary and self.delivered()>initial_delivery:break
            if returned or 'cancel' in row:
                # Observe a later native job after the scope ends; no permission
                # is reused for automatic work or an unrelated player's order.
                require(self.scope(actor).get('token') is None,'permission leaked after end/cancel')
                checked(self.p,'jawa/pen_release',pawns=self.m['actors'][actor],includeHumanlike=True)
                later,taps=self.play(actor,min(POLL*4,LIMIT+POLL-elapsed));native.extend(later);elapsed+=len(later)
                events.extend(r for r in taps if r.get('rec') in ('job_start','job_end') and r.get('alias')==alias)
                break
            if ordinary and closed and elapsed>=LIMIT:break
        segments.append(self.stop())
        health_after=checked(self.p,'jawa/list_pawns',rect=','.join(map(str,self.m['rect'])),includeHealth=True,limit=10000)
        items=self.items();home_count=sum(r.get('stackCount',0) for r in items if r.get('def')=='Steel' and [r['x'],r['z']]==initial_home)
        row.update(elapsed=elapsed,visited=visited,returned=returned,health_after=health_after,home_count=home_count,body_sizes_after=self.body_sizes(),
            delivered=self.delivered()-initial_delivery,source_left=self.left(),saved=saved,loaded=loaded,final=self.native(),scope=self.scope(actor))
        row['unsafe']=[]
        for frame in native:
            hazards=[]
            for h in self.m['hazards']:
                prefix=h['alias']+'.';values=frame['values'];require(float(values[prefix+'Growth'])>=1.,'original armed stand is no longer mature')
                hazards.append([int(values[prefix+'Position.x']),int(values[prefix+'Position.z'])])
            for observed in self.m['actors']:
                authorized=not blocked and observed==actor and job in ('RM_ExpeditionRoute','RM_ExpeditionHaul') and self.field(frame,observed,'jobs.curJob.def.defName')==job
                if self.cell(frame,observed) in hazards and not authorized:
                    row['unsafe'].append(dict(tick=frame['tick'],actor=observed,cell=self.cell(frame,observed),job=self.job(frame,observed)))
            if ordinary and self.field(frame,actor,'health.summaryHealth.SummaryHealthPercent')<self.field(initial,actor,'health.summaryHealth.SummaryHealthPercent'):
                row['unsafe'].append(dict(tick=frame['tick'],actor=actor,health='ordinary work lost native health'))
        row['reconciliation']=self.reconcile_branch(row,actor,job,blocked)
        return row

    def reconcile_branch(self,row,actor,job,blocked=False):
        raw=dict(active=False,overflow=any(s.get('overflow') for s in row['raw']),
            frames=[f for s in row['raw'] for f in s['frames']],events=[e for s in row['raw'] for e in s['events']])
        native_by_tick={f['tick']:f for f in row['frames']}
        require(len(native_by_tick)==len(row['frames']) and [f['tick'] for f in raw['frames']]==list(native_by_tick),'native/production tick stream differs')
        actor_number=str(self.number(row['initial'],actor))
        for f in raw['frames']:
            n=native_by_tick[f['tick']];key=self.job(n,actor)
            require(f.get('pawn')==actor_number and f.get('cell')==self.cell(n,actor),'production pawn/cell differs from native stream')
            require(f.get('job')==(None if key is None else key.rsplit('#',1)[1]),'production job differs from native stream')
            hazards=[[int(n['values'][h['alias']+'.Position.x']),int(n['values'][h['alias']+'.Position.z'])] for h in self.m['hazards']]
            require(f.get('armed_contact')==(self.cell(n,actor) in hazards),'production armed-contact differs from independently tracked original stands')
            token=f.get('token')
            if token is not None:
                require(all(str(token.get(k))==str(f.get(k)) for k in ('pawn','map','job')),'foreign production scope')
            if job not in ('RM_ExpeditionRoute','RM_ExpeditionHaul'):require(token is None,'generic work acquired a scoped permission')
        if blocked or job not in ('RM_ExpeditionRoute','RM_ExpeditionHaul'):
            # A refused task need not start a job. Native cells, original stands
            # and empty production scope still decide the negative control.
            return dict(outcome='FAIL' if row['unsafe'] else 'PASS',worst=len(row['unsafe']),limit=0,cases=len(row['frames']),raw=raw)
        starts=[e for e in row['native_events'] if e['rec']=='job_start' and e['job'].split('#')[0]==job]
        require(len(starts)==1,'actual ordered lifecycle start missing or duplicated')
        key=starts[0]['job'];number=key.rsplit('#',1)[1];alias=self.m['alias'][actor]
        # The native recorder writes changes; expand its actual field samples
        # into the native schema consumed by the existing route checker.
        native=[];facts=[]
        for frame in row['frames']:
            if self.job(frame,actor)!=key:continue
            cell=self.cell(frame,actor);native.extend([dict(rec='track',tick=frame['tick'],name=alias+'.job',st='ok',v=key),
                dict(rec='track',tick=frame['tick'],name=alias+'.pos',st='ok',v=','.join(map(str,cell)))])
            hazards=[[int(frame['values'][h['alias']+'.Position.x']),int(frame['values'][h['alias']+'.Position.z'])] for h in self.m['hazards']]
            facts.append(dict(tick=frame['tick'],cell=cell,hazard=cell in hazards,task='haul' if job.endswith('Haul') else 'travel'))
        native.extend(e for e in row['native_events'] if e['job']==key)
        native.sort(key=lambda r:(r['tick'],0 if r['rec']=='job_start' else 1 if r['rec']=='track' else 2))
        native.append(dict(rec='close',dropped=0,drained=True,rows=len(native)))
        saved=row['saved'];require(saved is not None and row.get('reload_equal') is True,'ordered route needs its actual active-chain save/reload')
        meta=dict(pawn=str(self.number(row['initial'],actor)),job=key,alias=alias,origin='ordered',cells=facts,
                  recalculations=copy.deepcopy(row['controls']),growth=[dict(tick=f['tick'],stands=[dict(id=h['id'],growth=f['values'][h['alias']+'.Growth']) for h in self.m['hazards']]) for f in row['frames']],damage=[dict(before=row['health_before'],after=row['health_after'])])
        boundary=None
        if 'cancel' in row:
            boundary=copy.deepcopy(row['cancel'])
            raw,native,meta=cancel_chain_window(raw,native,meta,boundary['before']['tick'])
        result=reconcile(raw,native,meta,saved['scope'],row['loaded']['scope'])
        if boundary is not None:result['paused_cancel_boundary']=boundary
        return result

    def run(self):
        self.m['baseline']='RM_LeaningScrub_route_'+str(self.m['rect'][0])+'_'+str(self.m['rect'][1])
        self.p.save(self.m['baseline']);results={}
        try:
            results['detour']=self.branch('ordinary clear detour','worker',closed=False,ordinary=True)
            results['blocked']=self.branch('ordinary no safe route','worker',closed=True,ordinary=True)
            results['reopened']=self.branch('ordinary reopened detour','worker',closed=True,reopen=True,ordinary=True)
            results['obstruction']=self.branch('detour obstruction during actual haul','worker',closed=False,obstruct=True,ordinary=True)
            results['travel']=self.branch('scoped travel and return','worker','RM_ExpeditionRoute',self.m['destination'],reload=True)
            results['haul']=self.branch('selected stack haul and return','worker','RM_ExpeditionHaul',self.m['source'],reload=True)
            results['cancel']=self.branch('cancel scoped travel','worker','RM_ExpeditionRoute',self.m['destination'],reload=True,cancel=True)
            results['forced']=self.branch('generic forced Goto grants nothing','other','Goto',self.m['destination'])
            results['body_free']=self.branch('large body native free movement','large','Goto',self.m['free_large'],closed=False,blocked=True)
            results['body']=self.branch('large body explicit crossing remains blocked','large','RM_ExpeditionRoute',self.m['destination'],blocked=True)
            summary=dict(detour_delivered=results['detour']['delivered'],blocked_source_left=results['blocked']['source_left'],
                reopened_delivered=results['reopened']['delivered'],haul_delivered=results['haul']['home_count'],
                travel_out=results['travel']['visited'],travel_return=results['travel']['returned'],
                cancel_observed='cancel' in results['cancel'],reload_equal=all(results[k].get('reload_equal') is True for k in ('travel','haul','cancel')),
                body_free_move=results['body_free']['visited'],
                body_above=all(results['body'][key][self.m['actors']['large']]>self.m['threshold'] for key in ('body_sizes_before','body_sizes_after')),
                replanned=bool(results['obstruction']['controls']) and results['obstruction']['source_left']>0 and self.job(results['obstruction']['final'],'worker')!=self.job(results['obstruction']['controls'][0]['before'],'worker'),
                unauthorized=results['detour']['unsafe']+results['blocked']['unsafe']+results['reopened']['unsafe']+results['obstruction']['unsafe'],
                after_complete=results['travel']['unsafe']+results['haul']['unsafe'],after_cancel=results['cancel']['unsafe'],
                after_reload=results['travel']['unsafe']+results['haul']['unsafe'],blocked_body=results['body']['unsafe'],
                foreign_token=[x for r in results.values() for x in r['foreign_tokens']],
                forced_token=[results['forced']['scope']] if results['forced']['scope'].get('token') is not None else results['forced']['unsafe'])
            bad=control_faults(summary)
            for key,row in results.items():
                if row['reconciliation']['outcome']!='PASS':bad.append(key+': route observer refused')
            if results['blocked']['delivered']!=0:bad.append('blocked route supplied the stockpile')
            return dict(outcome='FAIL' if bad else 'PASS',worst=len(bad),limit=0,cases=sum(len(r['frames']) for r in results.values()),
                faults=bad,controls=summary,branches=results)
        finally:
            if self.active is not None:
                try:self.stop()
                except Exception:pass

