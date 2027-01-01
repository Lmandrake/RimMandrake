"""Native property spine observations for the saved accountability station.

The edge returns facts and the actual TakingEvent receipt. The Python protocol
compares those independent channels; the native edge emits no verdict.

The edge (RM_PropertyEvidenceObservation) is not compiled into RimProperty any more: RimProperty loads without Environmental Hazards. So a
live run of this station answers UNMEASURED. Only the offline readings of this file are in use.
"""
import contextlib
import copy
from collections import Counter
from pathlib import Path
import sys
_utils=Path(__file__).resolve().parent.parent/'Utils'
if str(_utils) not in sys.path:sys.path.insert(0,str(_utils))
from collect_runtime_observers import decoded, capture_start, capture_stop, EXPORT, SETTINGS as SHARED_SETTINGS
from property_witness_protocol import taking

PROPERTY='RimMandrake.Property.RM_PropertyEvidenceObservation'
PROPERTY_SETTINGS='RimMandrake.Property.PropertySettings'
SIZE=(96,96)
DISTURBS=['fire']
INTERFERERS=['hostile','downed','error','weather']
LIMIT=6000  # actual scene contract's per predicate/job phase ceiling
ARMS=('humanlike_taking','animal_only','no_los','no_adapter','swapped_actor_tick','expired','fire_only_same_actor')


class Unmeasured(ValueError):pass


def need(ok,why):
    if not ok:raise Unmeasured(why)


def verdict(outcome,why='',cases=1):
    return dict(outcome=outcome,worst=0 if outcome=='PASS' else None if outcome=='UNMEASURED' else 1,
                limit=0,cases=cases,why=why)


def physical(name,packet):
    """A consistent receipt alone cannot establish that the declared arm occurred."""
    check=taking(packet)
    if check['outcome']!='PASS':return check
    n=packet['native'];observers=n['observers']
    def gates(p,los=True):
        return (p['map']==n['map'] and p['alive'] and p['spawned'] and not p['downed'] and p['awake']
                and p['range_source'] and p['range_actor'] and (not los or (p['los_source'] and p['los_actor'])))
    humans=[p for p in observers if p['humanlike'] and gates(p)]
    if name=='no_adapter':ok=n['property_enabled'] is False and n['shared_enabled'] is True
    elif not(n['property_enabled'] and n['shared_enabled']):ok=False
    elif name=='humanlike_taking':ok=bool(humans)
    elif name=='animal_only':ok=not humans and any(not p['humanlike'] and gates(p) for p in observers)
    elif name=='no_los':ok=not humans and any(p['humanlike'] and gates(p,False) and not(p['los_source'] and p['los_actor']) for p in observers)
    else:ok=False
    return check if ok else verdict('UNMEASURED','declared physical opportunity absent: '+name,len(observers))


def expiry(original,later,deadline):
    try:
        n=original['native'];prior={a['id'] for a in original['before']['acts']}
        added=[a for a in original['after']['acts'] if a['id'] not in prior]
        need(len(added)==1,'expiry needs one original native taking receipt')
        need(later['map']==n['map'] and later['tick']>=deadline,'native expiry clock/map differs')
        act=added[0]['id']
        expired=(not any(a['id']==act for a in later['acts']) and
                 not any(c['act']==act for c in later['contacts']) and
                 not any(t['act']==act for t in later['traces']))
        return verdict('PASS' if expired else 'FAIL','historical receipt retained; current typed act/contact/trace must expire',3)
    except (Unmeasured,KeyError,TypeError,ValueError) as ex:return verdict('UNMEASURED',str(ex),0)


def fire_reading(before,after,raw,actor):
    """Independent successful native FireUtility calls must match typed fire acts."""
    try:
        need(raw['active'] is False and raw['overflow'] is False,'fire tap active or overflowed')
        need(before['map']==after['map'],'native fire map changed')
        ticks=[f['tick'] for f in raw['frames']]
        need(ticks and ticks==list(range(before['tick']+1,after['tick']+1)),'fire tap lost native frame coverage')
        events=raw['acts'];need(events,'actual successful native fire call absent')
        prior={a['id'] for a in before['acts']};added=[a for a in after['acts'] if a['id'] not in prior]
        need(added,'actual typed fire event absent')
        native=Counter((a['tick'],a['maker'],tuple(a['source'])) for a in events
                       if a['kind']=='fire' and a['maker_present'] is True and a['map']==before['map'])
        typed=Counter((a['tick'],a['bookkeeping_maker'],tuple(a['source'])) for a in added)
        valid=(all(a['kind']=='fire' and a['bookkeeping_maker']==actor for a in added)
               and all(a['kind']=='fire' and a['maker']==actor and before['tick']<=a['tick']<=after['tick'] for a in events)
               and native==typed)
        return verdict('PASS' if valid else 'FAIL','actual fire calls and typed kinds/actor/time/source compared',len(events)+len(ticks))
    except (Unmeasured,KeyError,TypeError,ValueError) as ex:return verdict('UNMEASURED',str(ex),0)


def take(port,fixture):
    argument=';'.join((fixture['thing'],fixture['actor'],str(fixture['bound']),','.join(fixture['observers'])))
    packet=decoded(port.call('jawa/static_call',type=PROPERTY,method='Take',args=argument))
    native=packet.get('native',{}) if isinstance(packet,dict) else {}
    if native.get('actor')!=fixture['actor'] or native.get('thing')!=fixture['thing']:
        return dict(packet=packet,check=dict(outcome='UNMEASURED',worst=None,limit=0,cases=0,
                    why='original actor/thing identity differs from saved taking opportunity'))
    return dict(packet=packet,check=taking(packet))


def argument(fixture):
    return ';'.join((fixture['thing'],fixture['actor'],str(fixture['bound']),','.join(fixture['observers'])))


import cast_capability as CAP
class Port:
    def __init__(self,session):self.s=session;self.phases=[]
    def run(self,**kwargs):
        import loaded_map_flights
        return loaded_map_flights.run(self,self.s,**kwargs)
    def call(self,tool,**args):
        if tool=='jawa/mod_settings_field' and args.get('action')=='set':args['driver']=self.s.id
        reply=CAP.look(self,self.s,tool,args) # a backstory-disabled skill or work type is repaired once, with evidence
        # A tool with no payload `success` (rimworld/get_game_info) is judged by its completed envelope alone.
        ok=isinstance(reply,dict) and (reply.get('success') is True or ('success' not in reply and isinstance(reply.get('operation'),dict) and reply['operation'].get('Success') is True))
        need(ok,tool+' refused: '+str(reply))
        return reply
    def get(self,type_,field):
        reply=self.call('jawa/mod_settings_field',typeName=type_,action='get',field=field)
        need('value' in reply,'actual setting absent: '+field)
        return reply['value']
    @contextlib.contextmanager
    def setting(self,type_,field,value):
        old=self.get(type_,field);original=None
        try:
            self.call('jawa/mod_settings_field',typeName=type_,action='set',field=field,value=str(value))
            actual=self.get(type_,field)
            need(str(actual).lower()==str(value).lower(),'actual setting readback differs: '+field)
            yield
        except BaseException as ex:original=ex;raise
        finally:
            try:
                self.call('jawa/mod_settings_field',typeName=type_,action='set',field=field,value=str(old))
                need(str(self.get(type_,field)).lower()==str(old).lower(),'actual setting failed restoration: '+field)
            except BaseException as ex:
                if original is not None:original.add_note('setting restoration failed: '+str(ex))
                else:raise
    def snapshot(self,fixture):
        result=decoded(self.call('jawa/static_call',type=PROPERTY,method='Snapshot',args=argument(fixture)))
        need(isinstance(result,dict) and result.get('ok') is True,'original saved property fixture unread: '+str(result))
        native=result.get('native',{})
        need(native.get('actor')==fixture['actor'] and native.get('thing')==fixture['thing']
             and native.get('map')==fixture['map'],'original actor/item/map substituted after save')
        return result
    def position(self,pawn,fixture):
        n=self.snapshot(fixture)['native']
        if pawn==n['actor']:return n['actor_cell']
        found=[p for p in n['observers'] if p['id']==pawn and p['map']==fixture['map'] and p['alive'] and p['spawned']]
        need(len(found)==1,'original saved observer absent or ambiguous: '+pawn)
        return found[0]['cell']
    def pin(self,pawn):
        self.call('jawa/pen_pin',pawns=pawn,includeHumanlike=True,restore=False,ticks=600000)
    def walk(self,pawn,cell,fixture):
        import scene_cond as c
        if self.position(pawn,fixture)!=list(cell):
            self.call('jawa/ordered_job',pawnId=pawn,jobDef='Goto',targetAX=cell[0],targetAZ=cell[1],waitTicks=0)
            result=self.run(until=(c.value('thing:'+pawn,'positionInt.x')==cell[0]) &
                              (c.value('thing:'+pawn,'positionInt.z')==cell[1]),limit=LIMIT,speed='Normal')
            need(result.why=='hit' and 0<=result.tick-result.tick_from<=LIMIT,'original actor did not walk to station')
            self.phases.append(dict(kind='walk',ticks=result.tick-result.tick_from,limit=LIMIT))
        need(self.position(pawn,fixture)==list(cell),'actual station arrival differs from ordered destination')
        self.pin(pawn)
    def advance(self,ticks):
        need(type(ticks) is int and 0<ticks<=LIMIT,'expiry phase exceeds declared ceiling')
        result=self.run(until=ticks,limit=ticks,speed='Normal')
        need(result.why=='hit' and result.tick-result.tick_from==ticks,'native expiry clock stopped or overran')
        self.phases.append(dict(kind='expiry',ticks=ticks,limit=LIMIT))
    def ignite(self,staged,fixture):
        import scene_cond as c
        rect=','.join(map(str,staged['fire_rect']))
        original=self.call('jawa/list_things',defName='Plant_Grass',rect=rect,limit=2147483647).get('things',[])
        need(any(row.get('id')==staged['grass'] for row in original),'original saved ignition target absent')
        fires=self.call('jawa/list_things',defName='Fire',rect=rect,limit=2147483647).get('things')
        need(isinstance(fires,list) and not fires,'fire station already contains fire before original Ignite')
        before=self.snapshot(fixture)['store'];active=True;original_error=None
        try:
            state=capture_start(self.call,'witness',','.join(fixture['observers']),LIMIT)
            receipt=self.call('jawa/ordered_job',pawnId=fixture['actor'],jobDef='Ignite',targetAId=staged['grass'],waitTicks=0)
            result=self.run(until=c.map_.count('Fire',*staged['fire_rect'])>0,limit=LIMIT,speed='Normal')
            need(result.why=='hit' and 0<result.tick-result.tick_from<=LIMIT,'actual original Ignite lit no observed fire within phase')
            capture=capture_stop(self.call,state);active=False
            self.pin(fixture['actor'])
            after=self.snapshot(fixture)['store']
            fires=self.call('jawa/list_things',defName='Fire',rect=rect,limit=2147483647).get('things')
            need(isinstance(fires,list) and fires,'native fire predicate has no independent paused fire read')
            self.phases.append(dict(kind='Ignite',ticks=result.tick-result.tick_from,limit=LIMIT))
            return dict(before=before,after=after,raw=capture['raw'],settings=capture['settings'],job_receipt=receipt,fires=fires)
        except BaseException as ex:
            original_error=ex;raise
        finally:
            if active:
                # Stop even when a start's follow-up setting read or cancellation fails.
                try:
                    stopped=decoded(self.call('jawa/static_call',type=EXPORT,method='StopWitness',args=''))
                    need(isinstance(stopped,dict) and stopped.get('active') is False,'native witness tap did not stop')
                except BaseException as ex:
                    if original_error is not None:original_error.add_note('native witness stop refused: '+str(ex))
                    else:raise


def stage(session,bay):
    x,z,w,h=bay['rect'];need(w>=SIZE[0] and h>=SIZE[1],'accountability bay smaller than declared 96x96 footprint')
    at=lambda dx,dz:(x+dx,z+dz)
    p=Port(session);info=p.call('jawa/map_info');radius=float(p.get(PROPERTY_SETTINGS,'witnessRadius'))
    need(5<=radius<=40,'actual Property radius outside its shipped UI range')
    defs=p.call('jawa/get_defs',defs=';'.join('ThingDef/'+n for n in ('Human','Muffalo','HandTailoringBench','Plant_Grass')),
                fields='saveCompressible',limit=4).get('defs',[])
    need(len(defs)==4 and all(d.get('found') is True and d.get('fields',{}).get('saveCompressible') is False for d in defs),
         'original identity-bearing fixture defs not proven noncompressible')
    # Walls are prepared before any pawn exists. No room helper may clear a saved actor.
    walls=[at(dx,dz) for dx in range(13,16) for dz in range(55,58) if dx in (13,15) or dz in (55,57)]
    session.stage(terrain=dict(soil=dict(terrain='Soil',rect=(x+1,z+1,w-2,h-2))),
                  things=dict(sealed_walls=dict(thing='Wall',stuff='BlocksGranite',at=walls)))
    cast=dict(actor=dict(kind='Colonist',at=at(11,14),faction='player'),
              observer=dict(kind='Colonist',at=at(14,16),faction='player'),
              blocked=dict(kind='Colonist',at=at(14,56),faction='player'),
              animal=dict(kind='Muffalo',at=at(50,16),faction='player'),
              owner=dict(kind='Colonist',at=at(80,80),faction='player'))
    locations=dict(humanlike_taking=at(12,14),animal_only=at(48,14),no_los=at(12,54))
    made=session.stage(cast=cast,things={k:dict(thing='HandTailoringBench',stuff='Steel',at=v) for k,v in locations.items()})
    need(all(getattr(made.get(k),'id',None) and getattr(made[k],'state','ok')=='ok' for k in list(cast)+list(locations)),
         'staging did not return every original identity')
    batch=p.call('jawa/get_pawns_batch',pawns=','.join(made[k].id for k in cast)).get('rows',[])
    need(len(batch)==len(cast) and all(row.get('ok') is True for row in batch),'actual staged pawn identities unread')
    pawns={row['pawn']['thingId']:row['pawn'] for row in batch}
    ids={k:str(pawns[made[k].id]['thingIdNumber']) for k in cast}
    for key,pawn in ids.items():
        for need_name in ('Food','Rest'):p.call('jawa/pawn_need',pawn=pawn,action='need',need=need_name,level=1.)
        if key!='animal':p.call('jawa/set_draft',pawnId=pawn,drafted=True)
        p.pin(pawn)
    census=p.call('jawa/list_pawns',limit=2147483647).get('pawns')
    need(isinstance(census,list) and len(census)>=len(cast),'native observer census absent')
    bound=len(census);fixtures={}
    for key in locations:
        target=made[key].id
        seeded=decoded(p.call('jawa/static_call',type=PROPERTY,method='SeedOwner',args=target+';'+ids['owner']))
        need(seeded.get('ok') is True and seeded.get('thing')==target and seeded.get('owner')==ids['owner'],'actual initial owner assignment differs')
        fixtures[key]=dict(thing=target,actor=ids['actor'],observers=[v for k,v in ids.items() if k!='actor'],bound=bound,map=str(info['mapId']))
    p.call('jawa/set_plants',ops=f'Plant_Grass:{x+48},{z+54},1,1',growth=1.,density=1.,clearFirst=False)
    grass=p.call('jawa/list_things',defName='Plant_Grass',rect=f'{x+48},{z+54},1,1').get('things',[])
    need(len(grass)==1 and grass[0].get('id'),'original ignition grass identity unread')
    p.call('jawa/map_commit')
    return dict(name=bay['name'],rect=list(bay['rect']),map=str(info['mapId']),ids=ids,fixtures=fixtures,radius=radius,
                arms=list(ARMS),human_cell=list(at(11,14)),animal_cell=list(at(47,14)),blocked_cell=list(at(11,54)),
                observer_cell=list(at(14,16)),parking=list(at(70,85)),fire_cell=list(at(47,54)),
                grass=grass[0]['id'],fire_rect=[x+46,z+52,5,5])


def run(port,staged):
    arms=[]
    try:
        fixtures=staged['fixtures'];actor=staged['ids']['actor'];observer=staged['ids']['observer']
        def arm(name,f):
            result=take(port,f)
            if result['check']['outcome']=='PASS':result['check']=physical(name,result['packet'])
            arms.append(dict(name=name,**result));return result['packet']
        f=fixtures['humanlike_taking']
        port.walk(actor,staged['human_cell'],f)
        first=arm('humanlike_taking',f)
        # Separate the original reporting human by an actual walk. At radius40
        # an unchanged nearby station could otherwise contaminate animal-only.
        port.walk(observer,staged['parking'],f)
        port.walk(actor,staged['animal_cell'],fixtures['animal_only'])
        arm('animal_only',fixtures['animal_only'])
        port.walk(actor,staged['blocked_cell'],fixtures['no_los'])
        arm('no_los',fixtures['no_los'])
        with port.setting(PROPERTY_SETTINGS,'perceptionEnabled',False):
            arm('no_adapter',fixtures['no_los'])
        controls=[]
        for field,value in (('actor','substituted_actor'),('tick',first['event']['tick']+1)):
            mutant=copy.deepcopy(first);mutant['event'][field]=value
            controls.append(dict(field=field,packet=mutant,check=taking(mutant)))
        arms.append(dict(name='swapped_actor_tick',controls=controls,check=verdict(
            'PASS' if all(c['check']['outcome']=='FAIL' for c in controls) else 'FAIL',
            'copied native receipt faults must be detected without modifying production',len(controls))))
        port.walk(actor,staged['human_cell'],f)
        port.walk(observer,staged['observer_cell'],f)
        fresh=take(port,f)
        check=physical('humanlike_taking',fresh['packet']) if fresh['check']['outcome']=='PASS' else fresh['check']
        need(check['outcome']=='PASS','expiry requires an actual positively witnessed taking opportunity')
        historical=copy.deepcopy(fresh['packet']);port.pin(actor)
        age=int(port.get(SHARED_SETTINGS,'traceHorizon'))
        need(0<=age<=5000,'actual shared trail horizon outside its shipped UI range')
        now=port.snapshot(f)['native']['tick'];deadline=((historical['native']['tick']+age)//60+1)*60
        need(0<deadline-now<=LIMIT,'native expiry deadline not inside declared phase')
        port.advance(deadline-now)
        later=port.snapshot(f)['store']
        arms.append(dict(name='expired',packet=historical,later=later,deadline=deadline,check=expiry(historical,later,deadline)))
        port.walk(actor,staged['fire_cell'],f)
        observed=port.ignite(staged,f)
        arms.append(dict(name='fire_only_same_actor',observation=observed,
                         check=fire_reading(observed['before'],observed['after'],observed['raw'],actor)))
        checks=[a['check'] for a in arms]
        outcome='FAIL' if any(c['outcome']=='FAIL' for c in checks) else 'UNMEASURED' if any(c['outcome']!='PASS' for c in checks) else 'PASS'
        return dict(outcome=outcome,worst=sum(c.get('worst') or 0 for c in checks),limit=0,
                    cases=sum(c['cases'] for c in checks),arms=arms,phases=getattr(port,'phases',[]),whole_fire_bar_acceptance=False)
    except (Unmeasured,KeyError,TypeError,ValueError) as ex:
        return dict(outcome='UNMEASURED',worst=None,limit=0,cases=len(arms),arms=arms,why=str(ex),whole_fire_bar_acceptance=False)


def read(session,staged):
    result=run(Port(session),staged)
    return dict(property_reuse=dict(value=result['outcome'],evidence=result))
