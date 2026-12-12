"""Six Stage 6 observation readers, built offline. No staging or game simulation.

Schema/range and later-pass collection: version/evidence/six_checks/{range,live}.md.
Normalized channels name observations; they are not guessed runtime field names.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ARMS = {
    'sworn': ('marked_owner', 'marked_foreign', 'unmarked_owner', 'unmarked_foreign',
              'expired_owner', 'expired_foreign', 'off'),
    'tree_shed': ('lifecycle', 'sapling', 'off', 'master_off'),
    'tree_scratch': ('wild', 'tame', 'pen_inside', 'pen_outside', 'off', 'station_off',
                     'master_off', 'non_shearable', 'below', 'unreachable', 'roped', 'area'),
    'tree_healing': ('treated', 'healthy', 'no_rub', 'interrupted', 'unreachable', 'roped', 'off', 'zero'),
    'tree_traces': ('camp', 'pilgrim', 'saturated', 'off', 'station_off', 'master_off', 'nonhome', 'sapling'),
    'tanglefuzz': ('RM_Fuzzrunner', 'RM_Vissler', 'RM_Tikkit', 'off', 'absent', 'unreachable'),
}
BARS = {'sworn': ['sworn'], 'tree_shed': ['sweetline_shed', 'tree_shed'],
        'tree_scratch': ['sweetline_scratching', 'tree_scratch'],
        'tree_healing': ['sweetline_scratching_healing', 'tree_healing'],
        'tree_traces': ['sweetline_visits', 'tree_traces'],
        'tanglefuzz': ['tanglefuzz', 'tanglefuzz_den_ecology']}


def station_data():
    tree = ET.parse(HERE/'Defs/ThingDefs_Plants/RM_SweetlineTree.xml')
    return {k: tree.findtext('.//'+k) for k in ('tokenThing', 'woolThing', 'woolCount', 'maxHistory')}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def text(v):
    return isinstance(v, str) and bool(v.strip())


def number(v):
    return type(v) in (int, float) and math.isfinite(v)


def channels(a, *, flags='', nums='', strings='', lists='', nullable=''):
    require(isinstance(a, dict), 'UNMEASURED malformed record')
    for names, valid in ((flags, lambda v: type(v) is bool),
                         (nums, number), (strings, lambda v: isinstance(v, str)),
                         (lists, lambda v: isinstance(v, list)),
                         (nullable, lambda v: v is None or text(v))):
        for key in names.split():
            require(key in a and valid(a[key]), 'UNMEASURED missing/malformed '+key)


def unique(rows, key):
    require(len({r[key] for r in rows}) == len(rows), 'duplicate '+key)


def items(rows, source, def_name):
    for r in rows:
        channels(r, strings='id source def_name', nums='count')
        require(text(r['id']) and r['source'] == source and r['def_name'] == def_name and
                type(r['count']) is int and r['count'] > 0, 'wrong output identity/type/count')
    unique(rows, 'id')
    return sum(r['count'] for r in rows)


def sworn(a):
    channels(a, flags='enabled marked expired crossed pre_sow interrupted_research interrupted_sow expiry_before expiry_after',
             strings='faction hedge mark_origin', lists='chain damage')
    n = a['name']
    require(a['enabled'] == (n != 'off') and a['faction'] == ('owner' if n.endswith('owner') else 'foreign'), 'wrong sparing/faction regime')
    require(a['marked'] == (n.startswith('marked') or n == 'off') and a['expired'] == n.startswith('expired'), 'wrong mark regime')
    require(a['crossed'] and text(a['hedge']) and a['mark_origin'] == 'use_job', 'no natural crossing/use provenance')
    require(not a['pre_sow'] and not a['interrupted_research'] and not a['interrupted_sow'], 'unresearched/interrupted work accepted')
    require(a['expiry_before'] and not a['expiry_after'], 'no observed expiry contrast')
    require(len(a['chain']) == 4, 'UNMEASURED missing work chain')
    for r, kind in zip(a['chain'], ('research', 'sow', 'craft', 'use')):
        channels(r, strings='kind actor target', nums='tick', flags='completed forced')
        require(r['kind'] == kind and text(r['actor']) and r['target'] == a['hedge'] and
                r['completed'] and not r['forced'], 'injected/incomplete work chain')
    ticks = [r['tick'] for r in a['chain']]
    require(all(type(t) is int and a['tick_from'] <= t <= a['tick_to'] for t in ticks) and
            all(x < y for x, y in zip(ticks, ticks[1:])), 'unordered work chain')
    for d in a['damage']:
        channels(d, strings='source target', nums='injury venom')
        require(d['source'] == a['hedge'] and d['target'] == a['actor'] and
                d['injury'] > 0 and d['venom'] > 0, 'unattributed scratch/venom')
    require(bool(a['damage']) == (not n.startswith('marked')), 'mark/faction/off protection wrong')


def tree_shed(a):
    channels(a, flags='enabled master', nums='scratch_count', lists='rows')
    n = a['name']; active = n == 'lifecycle'
    require(a['enabled'] == (n != 'off') and a['master'] == (n != 'master_off'), 'wrong shed switch regime')
    require(a['scratch_count'] == 0, 'scratch contribution contaminates free shed')
    require(len(a['rows']) == 3, 'UNMEASURED missing lifecycle phases')
    all_ids = []
    for r, phase in zip(a['rows'], ('mature', 'harvested', 'reloaded')):
        channels(r, strings='phase tree harvest_job reload_tree', flags='ever_mature harvest_completed reload_ever',
                 nums='growth tick due next_due bank reload_due', lists='before after premature')
        require(r['phase'] == phase and r['tree'] == r['reload_tree'] == a['actor'], 'replacement tree/lifecycle gap')
        require(r['ever_mature'] == r['reload_ever'] == (n != 'sapling'), 'lost/false ever-mature state')
        require(0 <= r['growth'] <= 1 and (r['growth'] == 1 if phase == 'mature' and n != 'sapling' else r['growth'] < 1), 'wrong mature/reduced-growth regime')
        armed=a['enabled'] and a['master']
        require(r['tick'] >= r['due'] and (r['next_due'] > r['tick'] if armed else r['next_due'] == r['due']) and r['reload_due'] == r['next_due'], 'wrong due/reschedule/persistence')
        require(not r['before'] and not r['premature'] and r['bank'] == 0, 'nonfree or premature felt')
        count = items(r['after'], a['actor'], station_data()['woolThing'])
        require(count == (int(station_data()['woolCount']) if active else 0), 'free shed absent or excluded tree shed')
        all_ids += [i['id'] for i in r['after']]
        harvested=phase!='mature' and n!='sapling'
        require(r['harvest_completed']==harvested and r['harvest_job']==('Harvest' if harvested else ''),'missing real harvest or sapling claimed impossible harvest')
    if not(a['enabled'] and a['master']):require(len({r['due'] for r in a['rows']})==1,'disabled station changed its original absolute shed deadline')
    require(len(set(all_ids)) == len(all_ids), 'same felt counted at multiple sheds')
    ticks = [r['tick'] for r in a['rows']]
    require(all(a['tick_from'] <= t <= a['tick_to'] for t in ticks) and all(x < y for x, y in zip(ticks, ticks[1:])), 'unordered shed clock')


def tree_scratch(a):
    channels(a, flags='enabled stations master wild shearable roped allowed reachable forced completed pen_observed',
             nums='ready coat_initial coat_ready coat_after amount share felt bank_before bank_after per_unit cap',
             strings='growth_origin job tree wool_def', lists='path ground')
    n = a['name']; active = n in ('wild', 'tame') or (n.startswith('pen_') and a['completed'])
    for key, expected in dict(enabled=n!='off', stations=n!='station_off', master=n!='master_off',
            wild=n=='wild', shearable=n!='non_shearable', roped=n=='roped', allowed=n!='area',
            reachable=n!='unreachable', pen_observed=n.startswith('pen_')).items():
        if key=='reachable' and n=='pen_outside':continue
        require(a[key] == expected, 'wrong scratch '+key+' regime')
    require(0<a['ready']<=1 and not a['forced'],'unreadable readiness/forced rub')
    if a['shearable']:
        require(0<=a['coat_initial']<a['ready'] and 0<=a['coat_ready']<=1 and 0<=a['coat_after']<=1 and text(a['wool_def']),'unreadable native coat/provider')
        require(a['growth_origin']=='engine_ticks','prefilled rub')
        require((a['coat_ready']>=a['ready'])==(n!='below'),'wrong readiness boundary')
    else:require(a['coat_initial']==a['coat_ready']==a['coat_after']==0 and a['wool_def']=='' and a['growth_origin']=='none','fabricated coat/provider on nonshearable animal')
    if n=='pen_outside' and a['completed']:require(a['reachable'],'blocked pen route nevertheless completed a rub')
    require(text(a['tree']) and 0 <= a['share'] <= 1 and
            a['cap'] >= a['bank_before'] >= 0 and a['per_unit'] >= 0, 'invalid coat/bank settings')
    ground = items(a['ground'], a['actor'], a['wool_def'])
    if active:
        require(a['coat_ready'] > a['coat_initial'] and a['completed'] and a['job'] == 'RM_ScratchOnSweetline' and
                len(a['path']) >= 2 and all(text(v) for v in a['path']) and a['path'][0] != a['path'][-1] and a['coat_after'] == 0,
                'no natural grown-coat trip/completed debit')
        require(type(a['amount']) is int and a['amount'] > 0 and math.isclose(a['felt'], a['amount']*a['share']) and
                math.floor(a['amount']*(1-a['share'])) <= ground <= math.ceil(a['amount']*(1-a['share'])), 'coat ground/felt not conserved')
        expected = min(a['cap'], a['bank_before'] + a['felt']*a['per_unit'])
        require(math.isclose(a['bank_after'], expected), 'wrong felt credit/cap')
    else:
        require(not a['completed'] and not a['job'] and not a['path'] and ground == a['felt'] == a['amount'] == 0 and
                a['bank_after'] == a['bank_before'] and a['coat_after'] == a['coat_ready'], 'excluded animal rubbed/debited/credited')


def healing_trajectory(rows,arm,label):
    require(isinstance(rows,list) and len(rows)>=2,'UNMEASURED missing '+label+' native trajectory')
    for r in rows:
        channels(r,nums='tick severity immunity',flags='present')
        require(type(r['tick']) is int and arm['tick_from']<=r['tick']<=arm['tick_to'] and r['severity']>=0 and 0<=r['immunity']<=1,'unreadable '+label+' native state')
        require(r['present'] or r['severity']==0,'absent condition retains severity')
    require(rows[0]['tick']==arm['tick_from'] and rows[-1]['tick']==arm['tick_to'] and all(x['tick']<y['tick'] for x,y in zip(rows,rows[1:])),'short/unordered '+label+' native trajectory')


def healing_pulses(condition,arm,active):
    rows=condition['pulses'];require(isinstance(rows,list),'UNMEASURED missing attributed healing pulses')
    require(bool(rows) if active else not rows,'missing eligible pulse or excluded actor was healed')
    previous=arm['tick_from']
    for r in rows:
        channels(r,strings='actor condition source',nums='tick count rate minimum before after immunity_before immunity_after',flags='native removed')
        require(r['actor']==condition['actor'] and r['condition']==condition['condition'] and r['source']=='RM_HediffSweetlineHealing.TickInterval' and r['native'],'injected/swapped healing pulse')
        require(type(r['tick']) is int and previous<r['tick']<=arm['tick_to'] and r['tick'] in arm['pulse_ticks'],'unattributed or unordered pulse clock');previous=r['tick']
        require(type(r['count']) is int and r['count']>0 and r['rate']==arm['rate'] and r['rate']>0 and r['minimum']>=0 and r['before']>0 and r['after']>=0,'unreadable native pulse dose')
        require(r['immunity_before']==r['immunity_after'] and 0<=r['immunity_before']<=1,'healing pulse changed immunity')
        next_severity=max(0,r['before']-r['count']*r['rate']);removed=next_severity<=r['minimum']
        require(r['removed']==removed and math.isclose(r['after'],0 if removed else next_severity,rel_tol=1e-6,abs_tol=1e-6),'native pulse has wrong shipped reduction/removal')
        for state in condition['rows']:
            if state['tick']==r['tick']:
                require(math.isclose(state['severity'],r['after'],rel_tol=1e-6,abs_tol=1e-6) and state['present']==(not r['removed']),'independent state disagrees with native healing edge')
    if active:require(rows[-1]['removed'] and rows[-1]['after']==0,'original condition was never explicitly removed by a healing pulse')


def tree_healing(a):
    channels(a, flags='enabled rub_completed rub_forced readable dead',
             nums='rate healing_count age_before age_after remaining_before remaining_after strength_before strength_refresh count_refresh refresh_remaining expired_count post_expiry_change',
             strings='grant_origin reload_actor', lists='medicine loaded_manifest manifest conditions pulse_ticks observation_ticks permanent_before permanent_after')
    n = a['name']; active = n in ('treated', 'healthy')
    require(a['enabled'] == (n != 'off') and (a['rate'] == 0 if n == 'zero' else a['rate'] > 0), 'wrong healing switch/rate')
    require(a['rub_completed'] == (n not in ('no_rub','interrupted','unreachable','roped')) and not a['rub_forced'], 'injected/failed rub')
    require(not a['dead'] and not a['medicine'], 'death/treatment invalidates healing attribution')
    require(a['manifest'] and a['manifest'] == a['loaded_manifest'], 'UNMEASURED incomplete effective disease manifest')
    for d in a['manifest']:
        channels(d, strings='def_name family adapter')
        require(text(d['def_name']) and d['family'] in ('parasite','infectious') and text(d['adapter']), 'unreadable disease adapter')
    unique(a['manifest'], 'def_name')
    require({d['family'] for d in a['manifest']} == {'parasite','infectious'}, 'missing independent parasite/infectious family')
    require(len(a['conditions']) == (0 if n == 'healthy' else len(a['manifest'])), 'UNMEASURED omitted cure group')
    unique(a['conditions'], 'def_name')
    manifest = {d['def_name']: d for d in a['manifest']}
    for c in a['conditions']:
        channels(c, strings='def_name family adapter actor condition control_actor control_condition', flags='removed',
                 nums='initial mid final control_initial control_final immunity_before immunity_after',lists='rows control_rows pulses')
        require(c['def_name'] in manifest and all(c[k] == manifest[c['def_name']][k] for k in ('family','adapter')), 'swapped disease identity/adapter')
        require(all(text(c[k]) for k in ('actor','condition','control_actor','control_condition')) and c['actor']!=c['control_actor'] and c['condition']!=c['control_condition'],'missing distinct matched original disease identities')
        healing_trajectory(c['rows'],a,'treated');healing_trajectory(c['control_rows'],a,'control')
        first,last=c['rows'][0],c['rows'][-1];control_first,control_last=c['control_rows'][0],c['control_rows'][-1]
        require(c['initial']>0 and c['control_initial']==c['initial']==first['severity']==control_first['severity'] and c['control_final']==control_last['severity'] and c['final']==last['severity'],'unmatched original disease trajectory endpoints')
        require(first['immunity']==control_first['immunity']==c['immunity_before'] and c['immunity_after']==last['immunity'] and c['removed']==(not last['present']),'native immunity/presence trajectory disagrees')
        require(any(r['severity']==c['mid'] for r in c['rows'][1:-1]),'UNMEASURED no independent intermediate disease state')
        healing_pulses(c,a,active)
        if active:require(c['mid']>0 and c['final']==0 and c['removed'],'no time-spaced complete cure')
    observations=a['observation_ticks']
    require(len(observations)>=3 and all(type(t) is int and a['tick_from']<t<=a['tick_to'] for t in observations) and all(y-x>=250 for x,y in zip(observations,observations[1:])),'UNMEASURED missing native observation checkpoints') # Shipped RM_HealingKernel.PulseTicks.
    pulses=a['pulse_ticks']
    require((len(pulses)>=3 if active else not pulses) and all(type(t) is int and a['tick_from']<t<=a['tick_to'] for t in pulses) and all(x<y for x,y in zip(pulses,pulses[1:])),'missing eligible native pulses or phantom excluded pulse')
    require(a['healing_count'] == a['count_refresh'] == (1 if active else 0) and a['readable'] == active and
            a['grant_origin'] == ('completed_rub' if active else 'none'), 'missing/injected/stacked healing condition')
    require(a['reload_actor'] == a['actor'], 'lost healing actor identity')
    if active:
        require(a['age_before'] == a['age_after'] >= 0 and
                a['remaining_before'] == a['remaining_after'] > 0, 'lost healing age/remaining duration')
        require(a['strength_before'] == a['strength_refresh'] > 0 and
                a['refresh_remaining'] >= a['remaining_after'], 'refresh stacked or lost duration')
    require(a['expired_count'] == a['post_expiry_change'] == 0, 'expired healing persisted/pulsed')
    require(a['permanent_before'] and a['permanent_after'] == a['permanent_before'], 'permanent condition repaired')


def tree_traces(a):
    channels(a, flags='enabled stations master home ever_mature abstract', strings='branch reload_actor history_entry',
             nums='due tick next_due token_count token_cap visits_before visits_after reload_visits reload_due',
             lists='traces pawns_before pawns_after history_before history_after reload_history')
    n = a['name']; active = n in ('camp','pilgrim','saturated')
    for key, value in dict(enabled=n!='off', stations=n!='station_off', master=n!='master_off',
                           home=n!='nonhome', ever_mature=n!='sapling').items():
        require(a[key] == value, 'wrong trace '+key+' regime')
    require(a['abstract'] and a['pawns_before'] == a['pawns_after'], 'abstract visit claimed an arriving pawn')
    require(type(a['due']) is int and type(a['next_due']) is int and type(a['tick']) is int and a['tick_from']<=a['tick']<=a['tick_to'],'unreadable visit clock')
    if active:
        require(a['branch']==('camp' if n=='camp' else 'pilgrim') and a['tick_from']<=a['due']<=a['tick']<a['next_due'],'wrong actual visit branch/due')
    else:
        require(a['branch']=='' and a['due']>=-1 and a['next_due']==a['due'],'excluded visit drew a branch or changed its absolute deadline')
    require(a['token_cap']>0 and a['token_count']>=0,'unreadable native token store')
    if n in ('pilgrim','saturated'):require((a['token_count']>=a['token_cap'])==(n=='saturated'),'wrong pilgrim saturation regime')
    count = items(a['traces'], a['actor'], 'Filth_Ash' if n == 'camp' else station_data()['tokenThing'])
    require((count > 0) == (active and n != 'saturated'), 'missing/unexpected abstract trace')
    require(all(text(v) for v in a['history_before'] + a['history_after']), 'unreadable History')
    require((text(a['history_entry']) and ('road-party' if a['branch'] == 'camp' else 'pilgrim') in a['history_entry']) if active else a['history_entry'] == '', 'missing/wrong history event')
    expected = (a['history_before'] + ([a['history_entry']] if active else []))[-int(station_data()['maxHistory']):]
    require(a['history_after'] == expected, 'trace/history mismatch')
    require(a['visits_after'] == a['visits_before'] + int(active) and a['reload_visits'] == a['visits_after'] and
            a['reload_actor'] == a['actor'] and a['reload_history'] == a['history_after'] and
            a['reload_due'] == a['next_due'], 'lost abstract visit identity/history/counter/clock')


def tanglefuzz(a):
    channels(a, flags='enabled reachable anchor_exists return_after_removal', strings='species reload_actor',
             nullable='saved_anchor reload_anchor removed_anchor binding_after', lists='loaded_adapters adapters rows')
    n = a['name']; active = n in ARMS['tanglefuzz'][:3]
    require(a['enabled'] == (n != 'off') and a['reachable'] == (n != 'unreachable') and
            a['anchor_exists'] == (n != 'absent'), 'wrong den control')
    require(a['adapters'] == a['loaded_adapters'] and len(set(a['adapters'])) == len(a['adapters']) and
            set(a['adapters']) == set(ARMS['tanglefuzz'][:3]) and a['species'] == (n if active else ARMS['tanglefuzz'][0]), 'UNMEASURED missing/foreign adapter roster')
    rows = a['rows']
    require(len(rows) >= 3, 'UNMEASURED no residence/return trace')
    for r in rows:
        channels(r, strings='actor job', nullable='anchor', nums='tick', flags='at_anchor forced')
        require(r['actor'] == a['actor'] and not r['forced'] and text(r['job']), 'injected/swapped den job')
        require(type(r['tick']) is int and a['tick_from'] <= r['tick'] <= a['tick_to'], 'wrong den clock')
    require(all(x['tick'] < y['tick'] for x, y in zip(rows, rows[1:])), 'unordered den trace')
    anchor = a['saved_anchor']
    if active:
        require(text(anchor) and all(r['anchor'] == anchor for r in rows) and rows[0]['at_anchor'] and
                not rows[1]['at_anchor'] and rows[-1]['at_anchor'] and rows[0]['job'] == rows[-1]['job'] != rows[1]['job'], 'no stable ordinary use/leave/return')
        require(a['removed_anchor'] == anchor, 'anchor removal not exercised')
    else:
        require(anchor is None and a['removed_anchor'] is None and all(r['anchor'] is None and not r['at_anchor'] for r in rows), 'excluded plot acquired residence')
    require(a['reload_actor'] == a['actor'] and a['reload_anchor'] == anchor, 'lost/false saved den identity')
    require(a['binding_after'] != a['removed_anchor'] if a['removed_anchor'] is not None else a['binding_after'] is None, 'removed anchor still bound')
    require(not a['return_after_removal'], 'animal returned to removed anchor')


CHECKS = {k: globals()[k] for k in ARMS}


def offences(kind, arms):
    bad = []
    try:
        require(kind in ARMS and isinstance(arms, list), 'UNMEASURED missing arms')
        require(all(isinstance(a, dict) and text(a.get('name')) for a in arms), 'UNMEASURED malformed arm')
        require(len(arms) == len(ARMS[kind]) and {a['name'] for a in arms} == set(ARMS[kind]), 'UNMEASURED missing/duplicate regimes')
        for a in arms:
            try:
                channels(a, strings='name actor origin', nums='tick_from tick_to')
                require(text(a['actor']) and a['origin'] == 'natural', 'injected observation origin')
                require(type(a['tick_from']) is int and type(a['tick_to']) is int and
                        0 <= a['tick_from'] < a['tick_to'] <= 2147483647, 'unreadable observation clock')
                CHECKS[kind](a)
            except (KeyError, TypeError, IndexError) as ex:
                bad.append(a['name']+': UNMEASURED missing/malformed channel '+str(ex))
            except (ValueError, OverflowError) as ex:
                bad.append(a['name']+': '+str(ex))
    except (KeyError, TypeError, ValueError, IndexError, OverflowError) as ex:
        bad.append('UNMEASURED unreadable: '+str(ex))
    return bad


def sealed_look(kind, packet):
    path = str(ROOT/'src/RimMandrake/rimflow')
    if path not in sys.path:
        sys.path.insert(0, path)
    import judge_beside as J
    bars = set(BARS[kind])
    return any(J.valid_seal(r) and not r.get('void') and r.get('look_id') == packet['look_id'] and
               r.get('kind') == 'live_game' and r.get('scene') == 'sc_'+kind and r.get('scene_fp') == packet['scene_fp'] and
               bars.issubset(r.get('scope') or []) and bars.issubset(
                   {p.get('clause') if isinstance(p, dict) else p for p in r.get('passed') or []}) and
               J.picture_look_valid(r, packet['build'], packet['mod_list_hash'])
               for r in J.read_sealed_verdicts(str(ROOT), 'LeaningScrub'))


def evaluate(kind, path):
    result = dict(outcome='UNMEASURED', worst=None, limit=0, cases=0)
    if not path:
        return dict(result, why='no LSCRUB_SIX_EVIDENCE; gated live observations required')
    try:
        path = Path(path); packet = json.loads(path.read_text())
        require(kind in ARMS and packet['scene'] == 'sc_'+kind, 'wrong scene packet')
        require(all(text(packet[k]) for k in ('build','mod_list_hash','look_id','scene_fp')), 'missing live identity')
        source = (path.parent/packet['observations']).resolve()
        require(source.is_relative_to(path.parent.resolve()) and source != path.resolve(), 'observations escape packet')
        raw = source.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == packet['sha256'], 'changed original observations')
        arms = json.loads(raw); bad = offences(kind, arms)
        result.update(worst=len(bad), cases=len(arms) if isinstance(arms, list) else 0)
        if bad:
            return dict(result, outcome='UNMEASURED' if all('UNMEASURED' in b for b in bad) else 'FAIL', why='; '.join(bad))
        if not sealed_look(kind, packet):
            return dict(result, why='no matching sealed live-game PASS')
        return dict(result, outcome='PASS', why='original observations and sealed look agree')
    except (OSError, UnicodeError, KeyError, TypeError, ValueError, ImportError) as ex:
        return dict(result, why='unreadable evidence: '+str(ex))
