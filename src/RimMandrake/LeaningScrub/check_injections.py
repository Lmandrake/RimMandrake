"""Read-only sc_ruins/sc_camps characterization; never acceptance or camp generation.

Schema verified at JawaBenchTerrainTools.cs ListThings/MapCompRead and
JawaBenchNorthstarTools.cs RunningMods. Def names come from the shipped injection GenStep.
No clock advance, static proof hook, setting write, pawn spawn or raid is permitted here.
No recovery write is needed: the observer performs reads only and records the identity of
what was read, without asserting deployed/source equality. The pass driver checks build match.
"""


import re


def characterize(call,kind):
    if kind not in ('ruins','camps'):
        raise ValueError(kind)
    result={'kind':kind,'acceptance':False,'outcome':'UNMEASURED'}
    identity=call('jawa/running_mods',assembly='',loadedOf='ours',details=True)
    things=call('jawa/list_things',defName='RM_WindVaporatorWreck,RM_WindVaporator,RM_SmotherBlanket',limit=10000)
    result.update(identity=identity,observation=things)
    if not isinstance(identity,dict) or identity.get('success') is not True or not identity.get('packageIds') or not identity.get('loaded'):
        result['why']='running package/loaded-code identity unreadable'
        return result
    if not isinstance(things,dict) or things.get('success') is not True or things.get('isCompleteList') is not True or not isinstance(things.get('things'),list):
        result['why']='fixture census refused, missing or truncated'
        return result
    result['things']=things['things']
    if kind=='camps':
        camps=call('jawa/map_comp_read',comp='RM_MapComponent_ScrubCamps',members='Count')
        result['camp_observation']=camps
        values = camps.get('values') if isinstance(camps, dict) and camps.get('success') is True else None
        count = values.get('Count') if isinstance(values, dict) else None
        if isinstance(count, str) and re.fullmatch(r'[0-9]+', count.strip()):
            try:
                count = int(count)
            except ValueError:
                count = None
        if type(count) is float and count.is_integer():
            count = int(count)
        if type(count) is not int or count < 0:
            result['why']='existing camp count unreadable'
            return result
        result['camp_count'] = count
    result.update(outcome='CHARACTERIZED',why='deferred exploration; presence and absence are observations, never current-version acceptance')
    return result


def run(t,V,kind):
    with V._comp(t,f'{kind}_characterization_only'):
        if V._live(t):
            # Ruins require the separately authorized owner sitting in the locked contract.
            if kind=='ruins' and not V.OWNER_PRESENT:
                V._unmeasured(t,'sc_ruins requires the separately authorized owner sitting; no observation made')
            r=characterize(t.bridge_call,kind)
            V._note(t,kind+' read-only characterization',r)
            V._unmeasured(t,f"{r['outcome']}: {r['why']}; acceptance=False; worst=0 mutations; limit=0; cases=1")
