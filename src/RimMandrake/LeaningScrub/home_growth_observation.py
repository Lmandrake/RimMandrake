"""Normalize original native observations; no growth, haul or permission model."""
import json
import math

EDGE='RimMandrake.LeaningScrub.RM_HomeRoutesObservation'
class Unmeasured(RuntimeError):pass

def need(ok,why):
    if not ok:raise Unmeasured(why)

def snapshot(value,map_id=None):
    need(isinstance(value,dict) and value.get('schema')==1 and value.get('source')=='native_home_routes','native home schema/source absent')
    for key in ('map','tile','tick'):need(type(value.get(key)) is int and value[key]>=0,'native '+key+' unread')
    need(value.get('size')==[250,250] and value.get('biome')=='RM_LeaningScrub','native home map is not250x250 Scrub')
    wind=value.get('wind');need(isinstance(wind,list) and len(wind)==2 and all(type(x) in (float,int) and math.isfinite(x) for x in wind),'native heading unread')
    need(math.isclose(sum(x*x for x in wind),1,abs_tol=1e-5),'native heading not a unit vector')
    need(isinstance(value.get('settings'),dict) and isinstance(value.get('plants'),list) and isinstance(value.get('originals'),list),'native object/settings channels absent')
    ids=[]
    for row in value['plants']:
        need(all(k in row for k in ('id','def','at','growth')) and isinstance(row['at'],list) and len(row['at'])==2,'native plant census malformed')
        need(isinstance(row['id'],str) and row['id'] and type(row['growth']) in (float,int) and 0<=row['growth']<=1,'native plant identity/growth unread')
        ids.append(row['id'])
    need(len(ids)==len(set(ids)),'native plant identity duplicated')
    need(map_id is None or value['map']==map_id,'native map identity changed')
    return value

def packet(value):
    need(isinstance(value,dict) and value.get('schema')==1 and value.get('source')=='native_home_routes','native capture schema/source unread')
    need(value.get('capture') and value.get('active') is False and value.get('complete') is True and value.get('failure') is None and value.get('install_errors')==[],'native capture incomplete, overflowed or uninstalled')
    end=snapshot(value['frame']);events=value.get('events')
    need(isinstance(events,list),'native event sequence absent')
    for sequence,event in enumerate(events,1):
        need(event.get('sequence')==sequence and type(event.get('tick')) is int and event['tick']<=end['tick'],'native event sequence/clock differs')
    return value

def edge(port,method,request=''):
    reply=port.call('jawa/static_call',type=EDGE,method=method,args=request)
    need(isinstance(reply,dict) and reply.get('success') is True,'native home observation bridge refused: '+str(reply))
    try:value=json.loads(reply['result'])
    except (KeyError,TypeError,ValueError) as ex:raise Unmeasured('native home JSON unread: '+str(ex)) from ex
    return snapshot(value) if method=='Snapshot' else value

def walking_step(event,selected):
    need(event.get('kind')=='walking' and isinstance(event.get('data'),dict),'native Walking event absent')
    d=event['data'];need(d.get('natural') is True and d.get('was_gale') is False,'Walking was called directly or without a new natural onset')
    before=snapshot(d['before']);after=snapshot(d['after'],before['map'])
    need(before['tick']<=after['tick']==event['tick'],'Walking frame clocks differ')
    ids=d['ids'];n=len(ids);selected=set(selected)
    need(len(set(ids))==n and all(len(d[k])==n for k in ('x','z','growth','smothered')),'Walking input arrays/identity differ')
    need(type(d['cap']) is int and d['cap']==before['settings']['walking_cap'],'native map-wide Walking cap unread')
    old={p['id']:p for p in before['plants'] if p['def']=='RM_WalkingVenomvine'}
    new={p['id']:p for p in after['plants'] if p['def']=='RM_WalkingVenomvine'}
    need(all(id_ in old for id_ in ids),'native source was not an original pre-kernel plant')
    outputs=[]
    count=len(d['spawn_from']);need(all(len(d[k])==count for k in ('spawn_x','spawn_z','spawn_k')),'Walking output arrays differ')
    for index,x,z in zip(d['spawn_from'],d['spawn_x'],d['spawn_z']):
        need(type(index) is int and 0<=index<n,'Walking source index unread')
        actual=[p for p in new.values() if p['at']==[x,z] and p['id'] not in old]
        need(len(actual)==1,'native runner identity absent, reused or ambiguous')
        if ids[index] in selected:outputs.append(dict(id=actual[0]['id'],source=ids[index],at=[x,z],from_cell=[d['x'][index],d['z'][index]],growth=actual[0]['growth']))
    killed=set(d['kills']);need(all(type(i) is int and 0<=i<n for i in killed),'native tail kill index invalid')
    trials=[]
    for chance in d['chances']:
        i=chance['index'];need(type(i) is int and 0<=i<n,'tail source index unread')
        draws=chance.get('draws');probability=chance.get('probability')
        need(isinstance(draws,list) and len(draws)==1 and 0<=draws[0]<1,'actual native tail draw missing or repeated')
        need(type(probability) in (float,int) and 0<probability<1 and chance['result']==(draws[0]<probability),'native chance result differs from its observed draw')
        need(isinstance(chance.get('stand'),list) and i in chance['stand'] and all(type(k) is int and 0<=k<n for k in chance['stand']),'actual native stand membership unread')
        source=ids[i];dead=source not in new
        need(dead==(i in killed)==chance['result'],'native tail result and actual destruction differ')
        placements=[c for c in d['cane'] if c['source']==source]
        need(len(placements)==(1 if dead else 0),'tail material placement/source absent or repeated')
        cane=sum(c['count'] for c in placements if c['placed'] is True)
        if source in selected:trials.append(dict(id=source,growth=d['growth'][i],stand_cells=len(chance['stand']),exposed=True,draw=draws[0],destroyed=dead,cane=cane))
    # Enforce conservation over the entire actual map as well as the selected
    # regional stand. Unselected simultaneous growth cannot hide a cap excess.
    need(len(old)+count<=d['cap'] or count==0,'native map-wide cap exceeded before tail removal')
    need(len(new)==len(old)+count-len(killed),'map-wide Walking census disagrees with native operations')
    scope_after=(selected & set(new))|{p['id'] for p in outputs}
    return dict(tick=event['tick'],was_gale=d['was_gale'],is_gale=after['weather']=='RM_Gale',direct=False,
        before=len(selected&set(old)),after=len(scope_after),spawns=outputs,tail_trials=trials,
        protected_before=[],protected_after=[],smothered_ids=[id_ for id_,sm in zip(ids,d['smothered']) if sm and id_ in selected],available=True)
