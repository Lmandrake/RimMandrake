"""Decide captured Stage 6 readings. This module never drives a game.

All field names below describe normalized observations, not reflection paths.
The source traces, captures and sealed visual look accompany each live packet.
"""
import hashlib
from functools import lru_cache
import xml.etree.ElementTree as ET
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
ARMS = {
    'shedding': ('onset', 'continued', 'off', 'immature', 'damage_off'),
    'shokka': ('crossing', 'off_edge', 'no_cover'),
    'shirrel_flight': ('home', 'other_tree', 'off', 'no_gale', 'busy', 'cooldown', 'no_tree'),
}
# scenes.json supplies the observation phase and the owner-present twenty-pawn batch.
PHASE_TICKS = 6000
FLIGHT_BATCH = 20


@lru_cache(maxsize=1)
def shipped_limits():
    """Read the shipped defs; normalized evidence cannot choose permissive flight/lifetime limits."""
    mod=Path(__file__).resolve().parent
    def find(file,name):
        return next(d for d in ET.parse(mod/file).getroot() if d.findtext('defName')==name)
    vine=find('Defs/ThingDefs_Plants/RM_VenomvineSixForms.xml','RM_SheddingVenomvine')
    shed=next(c for c in vine.find('comps') if c.get('Class','').endswith('.RM_CompProperties_Shedding'))
    litter=find('Defs/ThingDefs_Items/RM_VenomvineFormSupport.xml','RM_ThornLitter')
    lifetime=tuple(float(n)*60000 for n in litter.findtext('filth/disappearsInDays').split('~'))
    bird=find('Defs/ThingDefs_Races/RM_LeaningScrubFauna.xml','RM_Shirrel')
    glide=next(c for c in bird.find('comps') if c.get('Class','').endswith('.RM_CompProperties_ShirrelGlide'))
    return dict(min_growth=float(shed.findtext('minGrowth')),lifetime=lifetime,
                hop_min=float(glide.findtext('hopMin')),hop_max=float(glide.findtext('hopMax')),
                max_flight_ticks=float(bird.findtext('statBases/MaxFlightTime'))*60)


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def cell(value):
    return isinstance(value, (list, tuple)) and len(value) == 2 and all(number(v) for v in value)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def wind_of(arm):
    wind = arm['wind']
    require(cell(wind) and math.isclose(math.hypot(*wind), 1), 'wind is not a measured unit vector')
    return wind


def rows_of(rows):
    require(isinstance(rows, list) and len(rows) >= 2, 'missing temporal observations')
    ticks = [r['tick'] for r in rows]
    require(all(type(t) is int and t >= 0 for t in ticks) and all(a < b for a,b in zip(ticks,ticks[1:])),
            'unordered or duplicate ticks')
    return rows


def shedding(arm):
    name = arm['name']
    limits=shipped_limits()
    wind = wind_of(arm)
    require(text(arm['stand']) and cell(arm['root']), 'stand identity/position missing')
    for field in ('enabled','gale_before','gale_after','contact_enabled'):
        require(type(arm[field]) is bool, 'unreadable '+field)
    for field in ('min_growth','growth','length','lifetime'):
        require(number(arm[field]), 'unreadable '+field)
    require(arm['min_growth']==limits['min_growth'], 'growth threshold disagrees with shipped def')
    require(0 <= arm['growth'] <= 1 and 0 < arm['min_growth'] <= 1 and
            type(arm['length']) is int and arm['length'] > 0, 'unreadable stand growth/length')
    require(type(arm['tick_before']) is int and type(arm['tick_after']) is int and
            arm['tick_after'] > arm['tick_before'], 'no onset clock')
    require(arm['gale_after'] and arm['gale_before'] == (name=='continued') and
            arm['enabled'] == (name!='off') and arm['contact_enabled'] == (name!='damage_off') and
            (arm['growth'] >= arm['min_growth']) == (name!='immature'), 'wrong shedding control regime')
    require(arm['deposition']=='natural', 'litter deposition was forced')
    before, after = arm['before'], arm['after']
    for items in (before, after):
        require(isinstance(items,list), 'litter census missing')
        require(all(text(r['id']) and cell(r['cell']) and type(r['born']) is int for r in items), 'unreadable litter')
        require(len({r['id'] for r in items})==len(items), 'duplicate litter identity')
    # The scene starts litter-free: a hand-spawned before/after survivor proves nothing.
    require(not before, 'positive/control plot was not litter-free')
    positive = name in ('onset','damage_off')
    require(bool(after)==positive, 'Gale onset deposition or quiet control failed')
    if after:
        require(all(arm['tick_before'] < r['born'] <= arm['tick_after'] for r in after), 'stale litter presented as new')
        for item in after:
            dx,dz = (item['cell'][i]-arm['root'][i] for i in (0,1))
            forward = dx*wind[0]+dz*wind[1]
            lateral = -dx*wind[1]+dz*wind[0]
            # ShedCells: integer cells in the V, half-width d/3, with cell-rounding at arbitrary bearings.
            require(0 < forward <= arm['length']+math.sqrt(.5) and
                    abs(lateral) <= forward/3+math.sqrt(.5), 'litter outside downwind fan')
    require(text(arm['pawn']) and cell(arm['contact_cell']), 'passer identity/cell unreadable')
    injuries = arm['damage']
    require(isinstance(injuries,list), 'injury channel missing')
    if name=='onset':
        ids={r['id'] for r in after if r['cell']==arm['contact_cell']}
        require(ids and injuries, 'no contact with naturally deposited litter or no scratch')
        require(all(r['pawn']==arm['pawn'] and r['source'] in ids and number(r['amount']) and r['amount']>0
                    and r['shared_scratch'] is True and type(r['tick']) is int and r['tick']>=arm['tick_after']
                    for r in injuries), 'unattributed or non-shared contact scratch')
    else:
        require(not injuries, 'quiet/damage-off control scratched passer')
    decay=arm['decay']
    require(isinstance(decay,list), 'decay channel missing')
    if after:
        # RM_ThornLitter/filth/disappearsInDays = 3~5, engine 60000 ticks/day.
        require(limits['lifetime'][0] <= arm['lifetime'] <= limits['lifetime'][-1], 'litter lifetime disagrees with shipped def')
        for item in after:
            observed=[r for r in decay if r['id']==item['id']]
            require(any(r['age']==arm['lifetime']-1 and r['present'] is True for r in observed) and
                    any(r['age']==arm['lifetime'] and r['present'] is False for r in observed),
                    'missing just-before/at-expiry litter observations')
    else:
        require(not decay, 'decay observation has no deposited litter')


def shokka(arm):
    name=arm['name']
    require(text(arm['predator']) and text(arm['prey']) and arm['predator']!=arm['prey'], 'predator/prey identity missing')
    require(cell(arm['edge']) and cell(arm['crossing']) and type(arm['cover']) is bool, 'edge geometry unreadable')
    require(arm['cover']==(name!='no_cover'), 'wrong cover control')
    distance2=lambda point:sum((a-b)**2 for a,b in zip(point,arm['edge']))
    require((distance2(arm['crossing'])<=4)==(name!='off_edge'), 'crossing control not inside/outside held niche')
    require(type(arm['crossing_tick']) is int and arm['observation_ticks']==PHASE_TICKS, 'missing full crossing phase')
    rows=rows_of(arm['rows'])
    require(all(cell(r['predator_cell']) and cell(r['prey_cell']) and text(r['job']) for r in rows), 'position/job channel unreadable')
    require(rows[-1]['tick']-rows[0]['tick']>=PHASE_TICKS, 'crossing/control phase shorter than declared')
    held=[r for r in rows if r['tick']<=arm['crossing_tick']]
    require(len(held)>=2 and all(r['predator_cell']==arm['edge'] for r in held), 'no motionless edge hold before crossing')
    before_crossing, crossing = held[-2:]
    require(crossing['tick'] == arm['crossing_tick'] and crossing['prey_cell'] == arm['crossing']
            and distance2(before_crossing['prey_cell'])>4, 'prey did not enter observed crossing cell from outside niche')
    require(any(r['tick']>arm['crossing_tick'] for r in rows), 'no observation after crossing')
    jobs,damage=arm['jobs'],arm['damage']
    require(isinstance(jobs,list) and isinstance(damage,list), 'job/damage channel missing')
    if name=='crossing':
        require(jobs and damage, 'no natural ambush on crossing')
        for job in jobs:
            require(job['actor']==arm['predator'] and job['target']==arm['prey'] and job['forced'] is False
                    and job['job']=='PredatorHunt' and job.get('native') is True
                    and job['giver']=='RM_CompNativeEcology.NotifyTraffic'
                    and job.get('caller')=='RM_MapComponent_AmbushTraffic.Moved' and type(job['tick']) is int
                    and arm['crossing_tick']<=job['tick']<=rows[-1]['tick'], 'ordinary, forced, premature or unrelated hunt')
        first=min(j['tick'] for j in jobs)
        require(all(d['pawn']==arm['prey'] and d['source']==arm['predator'] and number(d['amount']) and d['amount']>0
                    and type(d['tick']) is int and first<=d['tick']<=rows[-1]['tick'] for d in damage), 'ambush injury not attributed')
    else:
        require(not jobs and not damage, 'off-edge/no-cover control triggered ambush')


def shirrel_flight(arm):
    name=arm['name']
    limits=shipped_limits()
    wind=wind_of(arm)
    require(arm['owner_present'] is True, 'actual flight lacks owner attendance')
    expected=dict(enabled=name!='off',gale=name!='no_gale',idle=name!='busy',cooldown=name=='cooldown',
                  eligible_tree=name!='no_tree',launch_from_any=True)
    require(all(type(arm[k]) is bool and arm[k]==v for k,v in expected.items()), 'wrong flight control regime')
    for field in ('hop_min','hop_max','landing_radius','max_flight_ticks'):
        require(number(arm[field]) and arm[field]>0, 'unreadable '+field)
    require(all(arm[k]==limits[k] for k in ('hop_min','hop_max','max_flight_ticks')), 'flight limits disagree with shipped defs')
    # Launch() uses CellFinder.TryFindRandomCellNear(aim, map, 3); source-backed landing allowance.
    require(arm['landing_radius']==3, 'landing allowance disagrees with Launch')
    require(arm['hop_min']<=arm['hop_max'] and arm['observation_ticks']==PHASE_TICKS, 'missing bounded flight phase')
    actors=arm['actors']
    require(isinstance(actors,list) and len(actors)==FLIGHT_BATCH and len({p['id'] for p in actors})==len(actors),
            'owner flight batch incomplete or duplicate')
    positive=name in ('home','other_tree')
    observed_flights=0
    for actor in actors:
        require(text(actor['id']) and actor['wild'] is True and actor['age_group'] in ('juvenile','adult'), 'wrong/unreadable shirrel')
        home=actor['home']
        require(actor['reloaded_home']==home, 'saved home identity changed')
        require((text(home) and cell(actor['home_cell'])) if name=='home' else home is None and actor['home_cell'] is None,
                'home/other-tree regime not observed')
        rows=rows_of(actor['rows'])
        require(all(cell(r['cell']) and type(r['flying']) is bool for r in rows), 'flight state/position unreadable')
        airborne=[r for r in rows if r['flying']]
        if not positive:
            require(rows[-1]['tick']-rows[0]['tick']>=PHASE_TICKS, 'flight control phase shorter than declared')
            require(not airborne, 'excluded flight control launched')
            continue
        if not airborne:
            continue  # A random launch is not promised for each member of the twenty-pawn batch.
        observed_flights+=1
        require(not rows[0]['flying'] and not rows[-1]['flying'] and len(airborne)>=4, 'takeoff, airborne frames or landing missing')
        first,last=rows.index(airborne[0]),rows.index(airborne[-1])
        takeoff=rows[first-1]
        require(all(r['flying'] for r in rows[first:last+1]) and last+1<len(rows), 'flight interrupted or no landing')
        landing=rows[last+1]
        require(0 < landing['tick']-takeoff['tick'] <= arm['max_flight_ticks'], 'flight exceeded loaded cap')
        dx,dz=(landing['cell'][i]-takeoff['cell'][i] for i in (0,1))
        forward=dx*wind[0]+dz*wind[1]
        lateral=-dx*wind[1]+dz*wind[0]
        require(arm['hop_min']-arm['landing_radius'] <= forward <= arm['hop_max']+arm['landing_radius'] and
                abs(lateral)<=arm['landing_radius'], 'landing outside bounded downwind hop')
        previous=takeoff['cell']
        frames=[]
        facing=max((('east',wind[0]),('west',-wind[0]),('north',wind[1]),('south',-wind[1])),key=lambda x:x[1])[0]
        for row in airborne:
            progress=sum((row['cell'][i]-previous[i])*wind[i] for i in (0,1))
            require(progress>0 and row['facing']==facing and type(row['frame']) is int and 1<=row['frame']<=4,
                    'stationary/upwind flight or wrong directional animation')
            frames.append(row['frame']);previous=row['cell']
        require(set(frames)=={1,2,3,4} and all(b==a%4+1 for a,b in zip(frames,frames[1:])), 'static/incomplete or reversed four-frame flipbook')
        if home:
            require(rows[-1]['cell']==actor['home_cell'] and rows[-1]['tick']>landing['tick'], 'no grounded return to home')

    if positive:
        require(observed_flights>0, 'UNMEASURED no natural launch opportunity observed in owner batch')


CHECKS = {'shedding': shedding, 'shokka': shokka, 'shirrel_flight': shirrel_flight}


def offences(kind, arms):
    """A bad/missing channel is never a permissive default or an unhandled crash."""
    bad=[]
    try:
        require(kind in CHECKS, 'unknown scene')
        require(isinstance(arms,list), 'missing arms')
        require(len(arms)==len(ARMS[kind]) and sorted(a['name'] for a in arms)==sorted(ARMS[kind]), 'missing or duplicate arms')
        for arm in arms:
            try:
                CHECKS[kind](arm)
            except (KeyError,TypeError,ValueError,IndexError,OverflowError) as ex:
                bad.append('%s: %s'%(arm.get('name'),ex))
    except (KeyError,TypeError,ValueError,IndexError,OverflowError) as ex:
        bad.append('unreadable observations: '+str(ex))
    return bad


def sealed_look(packet):
    """Use the existing program's sealed live-game records, including build/list identity."""
    rimflow=str(ROOT/'src/RimMandrake/rimflow')
    if rimflow not in sys.path:
        sys.path.insert(0,rimflow)
    import judge_beside as J
    wanted=packet['scene']
    bars={'sc_shedding':{'shedding'},'sc_shokka':{'shokka','shokka_ambush'},
          'sc_shirrel_flight':{'shirrel_glide','shirrel_flight','shirrel_flight_art'}}[wanted]
    return any(J.valid_seal(r) and not r.get('void') and r.get('look_id')==packet['look_id']
               and r.get('kind')=='live_game' and r.get('scene')==wanted
               and r.get('scene_fp')==packet['scene_fp'] and bars.issubset(r.get('scope') or [])
               and bars.issubset({p.get('clause') if isinstance(p,dict) else p for p in r['passed']}
                                 if r.get('passed') else r.get('scope') or [])
               and J.picture_look_valid(r,packet['build'],packet['mod_list_hash'])
               for r in J.read_sealed_verdicts(str(ROOT),'LeaningScrub'))


def evaluate(kind, path):
    """Read captured evidence. Absent evidence/look is UNMEASURED; observed faults FAIL."""
    result=dict(outcome='UNMEASURED',worst=None,limit=0,cases=0,offences=[])
    if not path:
        return dict(result,why='no LSCRUB_EDGE_EVIDENCE packet; live pass observations required')
    try:
        path=Path(path)
        packet=json.loads(path.read_text())
        require(packet['scene']=='sc_'+kind, 'packet belongs to another scene')
        require(all(text(packet[k]) for k in ('build','mod_list_hash','look_id','scene_fp')), 'missing live identity/look')
        captures=packet['captures']
        require(isinstance(captures,dict) and captures, 'no original captures/source outputs')
        for name,digest in captures.items():
            source=path.parent/name
            require(text(digest) and hashlib.sha256(source.read_bytes()).hexdigest()==digest, 'changed capture '+name)
        bad=offences(kind,packet['arms'])
        result.update(worst=len(bad),cases=len(packet['arms']),offences=bad)
        if bad:
            return dict(result,outcome='UNMEASURED' if all('UNMEASURED' in b for b in bad) else 'FAIL',why='; '.join(bad))
        if not sealed_look(packet):
            return dict(result,why='no matching sealed live-game visual PASS on captured build/list')
        return dict(result,outcome='PASS',why='observations and sealed live-game look agree')
    except (OSError,UnicodeError,ImportError,json.JSONDecodeError,KeyError,TypeError,ValueError) as ex:
        return dict(result,why='unreadable evidence: '+str(ex))
