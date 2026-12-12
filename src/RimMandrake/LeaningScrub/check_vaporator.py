"""Deferred vaporator characterization via verified read-only bridge schemas.

JawaBenchTerrainTools.cs: ListThings/InspectString; NorthstarTools: RunningMods.
No acceptance verdict follows; a separately authorized sitting supplies the game.
"""
from check_injections import characterize as census


def characterize(call):
    result=census(call,'ruins')
    result['kind']='vaporator'
    result.update(worst=0,limit=0,cases=1)
    if result['outcome']!='CHARACTERIZED':return result
    things=[t for t in result['things'] if t.get('def') in ('RM_WindVaporator','RM_WindVaporatorWreck')]
    ids=[t.get('id') for t in things]
    if any(not isinstance(i,str) or not i for i in ids) or len(set(ids))!=len(ids):
        return dict(result,outcome='UNMEASURED',why='unreadable vaporator identities')
    result['vaporators']=things
    if ids:
        r=call('jawa/inspect_string',thingIds=','.join(ids),limit=len(ids))
        result['inspect_observation']=r
        rows=r.get('things') if isinstance(r,dict) and r.get('success') is True else None
        if (not isinstance(rows,list) or len(rows)!=len(ids)
            or any(not isinstance(t,dict) or not isinstance(t.get('id'),str) or not t['id'] for t in rows)
            or {t['id'] for t in rows}!=set(ids)
            or any(t.get('error') or not isinstance(t.get('inspect'),list) for t in rows)):
            return dict(result,outcome='UNMEASURED',why='existing vaporator inspect unreadable/incomplete')
    return result
