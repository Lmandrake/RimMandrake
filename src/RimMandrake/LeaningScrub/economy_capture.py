"""Collect and reconcile the real, explicitly bounded economy capture.

Live commands belong only to the landed live-plan pass. Begin/collect change
instrument state only; they create no scene, resource, job, setting or clock.
"""
import argparse
import copy
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
for directory in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(directory) not in sys.path:sys.path.insert(0,str(directory))
EXPORT='RimMandrake.LeaningScrub.RM_EconomyCapture'
FIELDS={'items':{'stackCount'},'claims':{'rmSmotherStartTick','rmSmotherDurationTicks','rmSmotherScheduledTicks','rmSmotherDueTick'},
        'coat':{'woolGrowth'},'bank':{'rmSweetlineFeltStore'},
        'fuel':{'fuel','rmMaterialFuelCredits','rmFuelBurnedSinceHeat','rmPremiumBurnedSinceHeat','rmFuelClippedCredit'}}


def need(ok,why):
    if not ok:raise ValueError(why)


def numeric(value,why):
    need(type(value) in (int,float) and math.isfinite(value),why)
    return float(value)


def read(call,method,argument=''):
    response=call('jawa/static_call',type=EXPORT,method=method,args=argument)
    need(isinstance(response,dict) and response.get('success') is True,'economy bridge call failed: '+str(response))
    value=response.get('result')
    need(isinstance(value,str),'economy bridge call omitted result text')
    try:return json.loads(value)
    except json.JSONDecodeError:raise ValueError('economy capture refused: '+value)


def begin(call,identity,event_limit,object_limit,actors,required):
    need(identity and not any(c in identity for c in ',;|'),'capture identity contains a delimiter')
    need(type(event_limit) is int and event_limit>0 and type(object_limit) is int and object_limit>0,'declare positive capture bounds')
    need(actors and all(isinstance(x,str) and x and not any(c in x for c in ',;|') for x in actors),'select actual holder ThingIDs')
    need(set(required)<=set(FIELDS)|{'arms'} and required,'declare supported required families')
    packet=read(call,'Begin',','.join((identity,str(event_limit),str(object_limit)))+';'+','.join(actors)+';'+','.join(required))
    need(packet.get('complete') is True and packet.get('active') is True,'capture begin incomplete: '+str(packet.get('failure')))
    return packet


def collect(call,identity):
    packet=read(call,'Stop')
    need(packet.get('capture')==identity,'capture identity changed')
    return packet


def normalize(packet,reload=False):
    need(isinstance(packet,dict) and packet.get('schema')==1 and packet.get('source')=='production','not a production economy packet')
    need(packet.get('capture') and packet.get('complete') is True and packet.get('failure') is None,'economy capture incomplete or overflowed')
    need(packet.get('active') is False,'stop capture before judging')
    scope=packet.get('scope')
    need(isinstance(scope,dict) and scope.get('items')=='all_noncompressible_map_and_held_items','observed item identity scope is absent or unsupported')
    excluded=scope.get('excluded_compressible_defs')
    need(isinstance(excluded,list) and all(isinstance(x,str) and x for x in excluded) and len(excluded)==len(set(excluded)),'native-compressed exclusion manifest unreadable')
    before,after=packet.get('before'),packet.get('after')
    need(isinstance(before,dict) and isinstance(after,dict),'independent snapshots absent')
    need(type(before.get('tick')) is int and type(after.get('tick')) is int and before.get('map')==after.get('map') and before.get('map') is not None,'snapshot map/tick identity absent or changed')
    need(after['tick']>=before['tick'],'clock moved backwards')
    all_rows={};families=set()
    for name,snap in [('before',before),('after',after)]:
        need(isinstance(snap.get('objects'),list),'snapshot objects absent')
        ids=[]
        for row in snap['objects']:
            need(isinstance(row,dict) and isinstance(row.get('id'),str) and row['id'] and row.get('def'),'object identity absent')
            need(row['def'] not in excluded,'an actual observed resource was declared outside the identity scope')
            ids.append(row['id']);numeric(row.get('count'),'object count unreadable')
            need(row['count']>=0 and isinstance(row.get('fields'),list),'negative object or missing saved-field manifest')
            family=row.get('family');families.add(family);all_rows[row['id']]=row
            need(family in set(FIELDS)|{'items','arms'},'unknown resource family')
            need(FIELDS.get(family,set())<=set(row['fields']),'required saved fields absent for '+row['id'])
            meta=row.get('meta');need(isinstance(meta,dict),'actual resource metadata absent')
            if family=='claims':
                need(meta.get('valid') is True and type(meta.get('duration')) is int and meta['duration']>0 and type(row.get('due')) is int,'invalid immutable claim fields')
                need(type(meta.get('start')) is int and meta['start']>=0 and type(meta.get('scheduled_duration')) is int and meta['scheduled_duration']>0 and row['due']==meta['start']+meta['scheduled_duration'],'saved smother schedule is inconsistent')
                need(numeric(meta.get('proof_clock_scale'),'current proof scale unreadable')>0,'invalid current proof scale')
            if family in ('coat','bank','fuel'):numeric(row.get('fraction'),'fraction unreadable')
            if family=='arms' and ':arm:' in row['id']:
                need({'rmShedParts','rmShedAt','rmShedWounds'}<=set(row['fields']),'anatomical timer fields absent')
                need(meta.get('missing') is True and isinstance(meta.get('part'),int) and meta.get('wound') and row['id'].endswith(meta['wound']),'actual missing-part identity absent')
                need(type(meta.get('shed_at')) is int and row.get('due')==meta['shed_at']+15*60000,'arm timer changed from the declared season')
            if family=='fuel':
                need(meta.get('valid') is True and isinstance(meta.get('segments'),list),'material fuel ledger invalid')
                total=0
                for segment in meta['segments']:
                    need(segment.get('material') and type(segment.get('premium')) is bool,'material provenance absent')
                    remain=numeric(segment.get('remaining'),'residual credit unreadable');units=numeric(segment.get('units'),'material value unreadable')
                    need(remain>0 and units>0,'nonpositive fuel segment');total+=remain
                # Same tolerance as the shipped native-fuel ledger's validity check.
                need(total<=row['fraction']+.00001,'material credit exceeds independently read native fuel')
        need(len(ids)==len(set(ids)),'duplicate actual object identity in '+name)
    required=packet.get('required')
    need(isinstance(required,list) and required and set(required)<=set(FIELDS)|{'arms'},'required observation families absent')
    need(set(required)<=families,'required real family not observed: '+','.join(sorted(set(required)-families)))
    b={r['id']:r for r in before['objects']};a={r['id']:r for r in after['objects']}
    for identity in set(b)&set(a):
        need(b[identity]['def']==a[identity]['def'],'original identity changed definition: '+identity)
        if b[identity]['family'] in ('claims','arms'):
            need({k:v for k,v in b[identity]['meta'].items() if k!='proof_clock_scale'}=={k:v for k,v in a[identity]['meta'].items() if k!='proof_clock_scale'},'saved duration/anatomical link changed: '+identity)
        if reload:need(b[identity]['meta']==a[identity]['meta'],'saved material/identity metadata changed during reload: '+identity)
    events=packet.get('events');need(isinstance(events,list),'production events absent')
    normalized=[];previous_tick=before['tick']
    for sequence,event in enumerate(events,1):
        need(event.get('sequence')==sequence,'production event dropped, duplicated or reordered')
        tick=event.get('tick');need(type(tick) is int and previous_tick<=tick<=after['tick'],'event tick outside independent capture');previous_tick=tick
        identity=event.get('id');need(isinstance(identity,str) and identity,'event source identity absent')
        amount=numeric(event.get('amount'),'event quantity unreadable');kind=event.get('kind')
        need(isinstance(event.get('reason'),str) and event['reason'],'event production seam absent')
        if kind in ('produce','consume'):
            need(amount>0,'nonpositive object flow');normalized.append(dict(kind=kind,id=identity,count=amount))
        elif kind=='accrue':normalized.append(dict(kind='accrue',id=identity,delta=amount))
        elif kind=='transfer':normalized.append(dict(kind='transfer',id=identity,owner=event.get('owner')))
        elif kind=='resource_destroy':
            row=json.loads(event['reason']);need(row['id'].startswith(identity+':'),'destroyed resource does not belong to actual source')
            normalized.append(dict(kind='consume',id=row['id'],count=row['count']))
        elif kind=='resource_owner':
            for row_id,row in all_rows.items():
                if row_id.startswith(identity+':'):normalized.append(dict(kind='transfer',id=row_id,owner=event.get('owner')))
        else:raise ValueError('unknown actual production event '+str(kind))
    if reload:
        need(type(packet.get('reloads')) is int and packet['reloads']>0,'no real saved capture reload was observed')
        need(not events,'reload-only check has gameplay mutation events')
    return before,after,normalized


def evaluate(packet,reload=False):
    try:
        before,after,events=normalize(packet,reload)
        from validation import _economy_offences
        faults=_economy_offences(before,after,events,reload=reload)
        return dict(outcome='FAIL' if faults else 'PASS',worst=len(faults),limit=0,
                    cases=len(before['objects'])+len(after['objects'])+len(events),why='; '.join(faults) if faults else 'actual production flows agree with independent saved-resource snapshots')
    except (ValueError,KeyError,TypeError,json.JSONDecodeError) as error:
        return dict(outcome='UNMEASURED',worst=None,limit=0,cases=0,why=str(error))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);commands=p.add_subparsers(dest='action',required=True)
    start=commands.add_parser('begin');start.add_argument('--id',required=True);start.add_argument('--events',type=int,required=True);start.add_argument('--objects',type=int,required=True);start.add_argument('--actors',nargs='+',required=True);start.add_argument('--required',nargs='+',required=True);start.add_argument('--output',type=Path,required=True)
    stop=commands.add_parser('collect');stop.add_argument('--id',required=True);stop.add_argument('--output',type=Path,required=True)
    check=commands.add_parser('check');check.add_argument('packet',type=Path);check.add_argument('--reload',action='store_true')
    args=p.parse_args(argv)
    if args.action=='check':
        verdict=evaluate(json.loads(args.packet.read_text()),args.reload);print(json.dumps(verdict,sort_keys=True));return 0 if verdict['outcome']=='PASS' else 1
    sys.path.insert(0,str(HERE.parent/'Utils'))
    from rimdrive import Session
    with Session(focus=False) as session:
        packet=begin(session.call,args.id,args.events,args.objects,args.actors,args.required) if args.action=='begin' else collect(session.call,args.id)
    args.output.write_text(json.dumps(packet,indent=2,sort_keys=True)+'\n');print(str(args.output.resolve()));return 0
if __name__=='__main__':sys.exit(main())
