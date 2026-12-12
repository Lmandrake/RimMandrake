"""Read every loaded map before a native clock; cleanup is stage-only and scoped."""
import json

EDGE='RimMandrake.LeaningScrub.RM_LoadedMapFlights'
class Unmeasured(RuntimeError):pass

def need(value,why):
    if not value:raise Unmeasured(why)


def census(port):
    reply=port.call('jawa/static_call',type=EDGE,method='Read',args='')
    need(isinstance(reply,dict) and reply.get('success') is True,'global no-flight native read refused')
    try:value=json.loads(reply['result'])
    except (KeyError,TypeError,ValueError) as error:raise Unmeasured('global no-flight native JSON unread') from error
    need(value.get('schema')==1 and value.get('source')=='native_loaded_map_flights' and value.get('complete') is True,'global no-flight census incomplete')
    need(type(value.get('tick')) is int and type(value.get('current_map')) is int,'global no-flight clock/current map unread')
    maps=value.get('maps');need(isinstance(maps,list) and maps,'global loaded-map census absent')
    map_ids=[];pawns=[]
    for row in maps:
        need(type(row.get('mapId')) is int and isinstance(row.get('pawns'),list),'loaded map identity/pawn census unread');map_ids.append(row['mapId'])
        for p in row['pawns']:
            need(isinstance(p.get('id'),str) and p['id'] and all(type(p.get(k)) is bool for k in ('flying','flight_capable')),'native pawn flight capability unread')
            pawns.append(p['id'])
    need(len(map_ids)==len(set(map_ids)) and value['current_map'] in map_ids and len(pawns)==len(set(pawns)),'global map/pawn identity duplicated or current map absent')
    return value


def unsafe(value):return [(m['mapId'],p['id']) for m in value['maps'] for p in m['pawns'] if p['flying'] or p['flight_capable']]


def require_clear(port):
    value=census(port);bad=unsafe(value)
    need(not bad,'SITE: loaded map contains a flyer; no automated tick authorized: '+str(bad));return value


def run(port,session,**kwargs):
    """Check the entire loaded world immediately before an ordinary range clock."""
    flight=require_clear(port)
    port.flight_checks=getattr(port,'flight_checks',[])+[flight]
    return session.run(**kwargs)


def prune_current(port,owned_map):
    before=census(port);need(before['current_map']==owned_map,'stage cleanup does not own the selected map')
    bad=unsafe(before);foreign=[row for row in bad if row[0]!=owned_map]
    need(not foreign,'SITE: another loaded map contains a flyer; leave it untouched: '+str(foreign))
    removed=[identity for mid,identity in bad]
    for identity in removed:
        reply=port.call('jawa/pawn_force_incapacitate',pawn=identity,action='vanish')
        need(reply.get('success') is True,'stage could not remove measured native flyer '+identity)
    after=require_clear(port)
    expected={(m['mapId'],p['id']) for m in before['maps'] for p in m['pawns'] if p['id'] not in removed}
    actual={(m['mapId'],p['id']) for m in after['maps'] for p in m['pawns']}
    need(actual==expected and after['current_map']==owned_map and after['tick']==before['tick'],'flight cleanup changed other actors/map/clock or failed readback')
    return dict(before=before,removed=removed,after=after)


def prune_owned(port,owned):
    """Stage-only cleanup after the caller proves each newly generated map's native identity."""
    before=census(port)
    need(isinstance(owned,list) and owned,'stage has no original owned map records')
    ids=[r.get('mapId') for r in owned]
    need(all(type(i) is int for i in ids) and len(ids)==len(set(ids)),'owned map IDs missing or duplicated')
    actual={r['mapId']:r for r in before['maps']}
    for row in owned:
        native=actual.get(row['mapId'])
        need(native is not None and all(key in row and native.get(key)==row[key] for key in ('tile','size')),
             'owned native map tile/size/identity changed')
    bad=unsafe(before)
    need(all(map_id in ids for map_id,pawn in bad),'SITE: a foreign loaded map contains a flyer; leave it untouched')
    selected=before['current_map'];removed=[];original=None
    try:
        for map_id in ids:
            targets=[pawn for owner,pawn in bad if owner==map_id]
            if not targets:continue
            need(port.call('jawa/set_current_map',mapId=map_id).get('success') is True,'owned stage map selection refused')
            for pawn in targets:
                need(port.call('jawa/pawn_force_incapacitate',pawn=pawn,action='vanish').get('success') is True,
                     'owned native flyer cleanup refused: '+pawn)
                removed.append(pawn)
    except BaseException as error:original=error;raise
    finally:
        try:
            need(port.call('jawa/set_current_map',mapId=selected).get('success') is True,'stage cleanup original map restore refused')
        except BaseException as error:
            if original is not None:original.add_note('original map restore failed: '+str(error))
            else:raise
    after=require_clear(port)
    expected={(m['mapId'],p['id']) for m in before['maps'] for p in m['pawns'] if p['id'] not in removed}
    actual_ids={(m['mapId'],p['id']) for m in after['maps'] for p in m['pawns']}
    need(actual_ids==expected and after['current_map']==selected and after['tick']==before['tick'],
         'owned stage cleanup changed other original actors/map/clock')
    return dict(before=before,removed=removed,after=after)
