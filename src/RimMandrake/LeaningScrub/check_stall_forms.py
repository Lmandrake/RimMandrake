"""Read Stage 6 captured observations; never stage, tick or mutate a game.

Range and collection contract: version/evidence/stall_forms_range.md and
version/evidence/stall_forms_live.md. Fields are normalized observations, not
unverified reflection paths. Synthetic selftests prove only this instrument.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
ARMS = {
    'stall_wait': ('small','large','feed','flee','normal','off','master_off','recovery'),
    'stall_predation': ('visible','hidden','unreachable','off','master_off','normal','busy'),
    'ix_conceal_hunt': ('bare','covered_still','covered_moving','lee','no_wall','busy'),
    'sleeper': ('wake','off','master_off','small','airborne','no_traffic','damage_off','zero'),
    'smother_claim': ('default','lower','upper','tuning','interrupted','retry','duplicate','off_new',
                      'master_off','held_due','invalid','overflow','insufficient'),
}
SCENES = {k: ('ix_conceal_hunt' if k=='ix_conceal_hunt' else 'sc_'+k) for k in ARMS}
BARS = {'stall_wait':['stall_freeze','stall_wait'], 'stall_predation':['stall_hunter','stall_predation'],
        'ix_conceal_hunt':['stall_hunter'], 'sleeper':['sleeper'], 'smother_claim':['smother_craft','smother_claim']}
COMMON = 'name actor tick_from tick_to coverage job_events'
FIELDS = {
    'stall_wait': 'enabled master stall eligible busy job_before job_after job_id_before job_id_after distance progress forced blocked',
    'stall_predation': 'enabled master stall idle ripple cover moving lee hidden reachable prey job target source forced distance_before distance_after damage preserved_busy eligible_prey',
    'sleeper': 'reload_tick reload_observed_to enabled master grounded eligible traffic venom_enabled damage_factor growth_before growth_after old_stand awake_stand wake_count reloaded_stand reload_extra_hits natural victims damage',
    'smother_claim': 'start scheduled_duration proof_scale reloaded_start reloaded_scheduled_duration craft_attempt craft_inputs days duration due default_days min_days max_days enabled master material_sufficient harvest_origin craft_origin fiber felt blankets consumed claims stand claim_stand production_job interrupted_before_consume duplicate_order reloaded_duration reloaded_due tuning_after before_due_payouts due_enabled due_payouts reenable_payouts repeat_payouts diagnosed converted invalid_field invalid_value',
}
FIELDS['stall_predation'] += ' job_id_before job_id_after hunt_job_id hunt_start_tick hunt_start_sequence wind_pair'
FIELDS['ix_conceal_hunt'] = FIELDS['stall_predation']


def require(condition, why):
    if not condition: raise ValueError(why)


def number(x):
    return type(x) in (float,int) and math.isfinite(x)


def text(x):
    return isinstance(x,str) and bool(x.strip())


def flag(a, key, expected):
    require(type(a[key]) is bool and a[key] is expected, 'wrong '+key+' regime')


def coverage(kind,a):
    c=a['coverage'];require(isinstance(c,dict) and c.get('source')=='native_stall_forms','UNMEASURED native clock coverage absent')
    phases=c.get('phases');require(isinstance(phases,list) and phases,'UNMEASURED bounded phases absent')
    previous=a['tick_from']
    for p in phases:
        require(text(p.get('name')) and p.get('limit')==6000 and type(p.get('tick_from')) is int and type(p.get('tick_to')) is int and
            p['tick_from']==previous and 0<=p['tick_to']-p['tick_from']<=6000,'unbounded or discontinuous phase')
        previous=p['tick_to']
    require(previous==a['tick_to'],'phase coverage misses observed end')
    source={'stall_wait':'native_job_tick','stall_predation':'native_hunt_tick','ix_conceal_hunt':'native_hunt_tick',
            'sleeper':'native_sleeper_tick','smother_claim':'native_smother_tick'}[kind]
    opportunities=c.get('opportunities');require(isinstance(opportunities,list) and any(isinstance(e,dict) and e.get('kind')==source and
        e.get('actor')==a['actor'] and type(e.get('tick')) is int and a['tick_from']<=e['tick']<=a['tick_to'] for e in opportunities),
        'UNMEASURED no original native decision opportunity')
    require(isinstance(a['job_events'],list),'UNMEASURED native job history absent')


def completed_priority(a):
    ends=[e for e in a['job_events'] if e.get('kind')=='job_end' and e.get('actor')==a['actor'] and e.get('job_id')==a['job_id_before']]
    require(len(ends)<=1 and all(e.get('condition')=='Succeeded' and type(e.get('tick')) is int and
        a['tick_from']<=e['tick']<=a['tick_to'] and type(e.get('sequence')) is int for e in ends),'priority job interrupted')
    require(bool(ends) or a['job_id_before']==a['job_id_after'],'priority job replaced without natural completion')
    return ends[0] if ends else None


def check_arm(kind, a):
    for field in (COMMON+' '+FIELDS[kind]).split():
        require(field in a, 'UNMEASURED missing '+field)
    n=a['name']
    require(text(a['actor']), 'missing actor identity')
    require(type(a['tick_from']) is int and type(a['tick_to']) is int and
            0<=a['tick_from']<a['tick_to']<=2147483647, 'unreadable observation clock')
    coverage(kind,a)
    flag(a,'enabled',n not in ('off','off_new'))
    flag(a,'master',n!='master_off')
    if kind=='stall_wait':
        flag(a,'stall',n not in ('normal','recovery'));flag(a,'eligible',n!='large')
        flag(a,'busy',n in ('feed','flee'));flag(a,'forced',False);flag(a,'blocked',False)
        require(number(a['distance']) and a['distance']>=0 and number(a['progress']), 'unreadable motion/progress')
        require(a['job_before']==(n if a['busy'] else 'wander'), 'wrong initial job')
        require(text(a['job_id_before']) and text(a['job_id_after']), 'missing job identity')
        if a['busy']:
            completed=completed_priority(a)
            require((completed is not None or a['job_after']==n) and a['progress']>0,'priority job replaced or stalled')
            if n=='flee':require(a['distance']>0,'flee control did not move')
        else:
            require(a['job_after']==('wait' if n=='small' else 'wander'),'wait replacement cut wrong job')
            require((a['distance']==0) if n=='small' else a['distance']>0,'wait or moving control failed')
    elif kind in ('stall_predation','ix_conceal_hunt'):
        positive=n in ('visible','bare','covered_moving','lee')
        flag(a,'stall',n!='normal');flag(a,'idle',n!='busy');flag(a,'forced',False)
        flag(a,'ripple',True);flag(a,'cover',n in ('hidden','covered_still','covered_moving','lee','no_wall'))
        flag(a,'moving',n in ('covered_moving','lee'));flag(a,'lee',n=='lee')
        flag(a,'hidden',n in ('hidden','covered_still','no_wall'));flag(a,'reachable',n!='unreachable')
        flag(a,'eligible_prey',True);flag(a,'preserved_busy',n=='busy')
        require(text(a['prey']) and a['prey']!=a['actor'], 'unreadable prey identity')
        require(all(number(a[k]) and a[k]>=0 for k in ('distance_before','distance_after')), 'unreadable approach')
        require(isinstance(a['damage'],list), 'unreadable attack log')
        if n in ('lee','no_wall'):
            pair=a['wind_pair'];require(isinstance(pair,dict) and pair.get('source')=='native_ripple_tick' and pair.get('actor')==a['actor'] and pair.get('prey')==a['prey'] and
                pair.get('weather') not in (None,'RM_Stall') and pair.get('moving') is True and pair.get('cover') is True and pair.get('lee') is (n=='lee') and pair.get('hidden') is (n!='lee') and
                all(pair.get(k) is True for k in ('ripple','lean','windbreak')) and number(pair.get('body_size')) and pair['body_size']>0 and type(pair.get('tick')) is int,'missing matched normal-wind motion witness')
        else:require(a['wind_pair'] is None,'unexpected wind witness')
        completed=completed_priority(a) if n=='busy' else None
        attempts=[e for e in a['job_events'] if e.get('job')=='PredatorHunt' and e.get('kind')=='job_attempt']
        if not positive:require(not attempts or (completed is not None and all(e.get('tick',-1)>completed['tick'] or (e.get('tick')==completed['tick'] and e.get('sequence',-1)>completed['sequence']) for e in attempts)),'excluded natural hunt attempt or cut priority job')
        if positive:
            require(a['job']=='PredatorHunt' and a['target']==a['prey'] and
                    a['source']=='RM_MapComponent_StallHunt', 'no attributed natural Stall hunt')
            require(a['distance_after']<a['distance_before'], 'no approach')
            require(a['damage'] and all(d['source']==a['actor'] and d['target']==a['prey'] and
                    number(d['amount']) and d['amount']>0 and d.get('source_job')=='PredatorHunt' and d.get('source_job_id')==a['hunt_job_id'] and
                    type(d.get('tick')) is int and a['hunt_start_tick']<=d['tick']<=a['tick_to'] and type(d.get('sequence')) is int and d['sequence']>a['hunt_start_sequence'] for d in a['damage']), 'no exact-prey attack')
            require(text(a['hunt_job_id']) and type(a['hunt_start_tick']) is int and a['tick_from']<=a['hunt_start_tick']<=a['tick_to'] and type(a['hunt_start_sequence']) is int,'missing native hunt identity')
        else:
            require((completed is not None if n=='busy' and completed is not None else a['job']==('feed' if n=='busy' else 'Wait')) and a['target'] is None and
                    a['source'] is None and not a['damage'], 'excluded hunt or interrupted priority job')
    elif kind=='sleeper':
        positive=n in ('wake','damage_off','zero')
        for key,value in dict(grounded=n!='airborne',eligible=n!='small',traffic=n!='no_traffic',
                              venom_enabled=n!='damage_off',natural=True).items():flag(a,key,value)
        require(number(a['damage_factor']) and a['damage_factor']==(0 if n=='zero' else 1), 'wrong venom factor')
        require(number(a['growth_before']) and number(a['growth_after']) and
                0<=a['growth_before']<=1 and 0<=a['growth_after']<=1 and (not positive or a['growth_after']==a['growth_before']), 'wake-edge growth was not preserved')
        require(text(a['old_stand']) and type(a['wake_count']) is int and a['wake_count']==int(positive), 'wrong awakening count')
        require((text(a['awake_stand']) and a['awake_stand']!=a['old_stand']) if positive else a['awake_stand'] is None,
                'replacement identity mismatch')
        require(a['reloaded_stand']==(a['awake_stand'] if positive else a['old_stand']) and
                type(a['reload_extra_hits']) is int and a['reload_extra_hits']==0, 'reload repeats wake or loses stand')
        require(type(a['reload_tick']) is int and type(a['reload_observed_to']) is int and a['tick_from']<=a['reload_tick']<a['reload_observed_to']<=a['tick_to'] and
            any(e.get('kind')=='native_sleeper_tick' and e.get('actor')==a['actor'] and a['reload_tick']<e['tick']<=a['reload_observed_to'] for e in a['coverage']['opportunities']),'UNMEASURED no post-reload native watcher opportunity')
        victims=a['victims'];damage=a['damage']
        require(isinstance(victims,list) and victims and isinstance(damage,list), 'missing victim/damage census')
        for v in victims:
            require(text(v['id']) and all(type(v[k]) is bool for k in ('grounded','in_radius','dead')), 'unreadable victim')
        require(len({v['id'] for v in victims})==len(victims), 'duplicate victim')
        expected={v['id'] for v in victims if v['grounded'] and v['in_radius'] and not v['dead']} if n=='wake' else set()
        require(n!='wake' or expected, 'UNMEASURED no eligible wake victim')
        require(len(damage)==len(expected) and {d['target'] for d in damage}==expected, 'missing, extra or duplicate wake hit')
        require(all(d['source']==a['awake_stand'] and d['shared'] is True and number(d['amount']) and d['amount']>0
                    for d in damage), 'wake damage bypassed shared controls or has wrong source')
    else:
        claim=n not in ('interrupted','off_new','master_off','invalid','overflow','insufficient')
        require(all(type(a[k]) is int for k in ('days','duration','due','default_days','min_days','max_days',
                    'fiber','felt','claims','before_due_payouts','due_payouts','reenable_payouts','repeat_payouts')), 'unreadable claim quantities')
        require((a['default_days'],a['min_days'],a['max_days'])==(120,120,600), 'wrong current-schema duration range')
        require(120<=a['days']<=600 and (n=='tuning' or a['days']==(600 if n=='upper' else 120)), 'wrong duration arm')
        require(type(a['start']) is int and type(a['scheduled_duration']) is int and number(a['proof_scale']) and 0<a['proof_scale']<=1,'unreadable native claim schedule')
        if claim:
            require(a['duration']==a['days']*60000 and a['tick_from']<=a['start']<=a['tick_to'] and 0<a['scheduled_duration']<=a['duration'] and
                a['scheduled_duration']==max(1,round(a['duration']*a['proof_scale'])) and a['due']==a['start']+a['scheduled_duration']<=2147483647,'wrong frozen full/scheduled clock')
        else:require((a['start'],a['duration'],a['scheduled_duration'],a['due'])==(-1,0,0,-1),'unclaimed clock was fabricated')
        require(a['harvest_origin']=='harvest' and a['craft_origin']=='tailoring' and (a['fiber'],a['felt'])==(40,15), 'harvest/tailoring chain missing')
        flag(a,'material_sufficient',n!='insufficient');flag(a,'production_job',n!='insufficient')
        if n=='insufficient':
            require(isinstance(a['craft_attempt'],dict) and a['craft_attempt'].get('success') is False and isinstance(a['craft_inputs'],dict) and
                all(type(a['craft_inputs'].get(k)) is int and a['craft_inputs'][k]>=0 for k in ('fiber','felt')) and
                (a['craft_inputs']['fiber']<a['fiber'] or a['craft_inputs']['felt']<a['felt']),'insufficient craft was not independently observed')
        else:require(a['craft_attempt'] is None and a['craft_inputs'] is None,'unexpected failed craft reading')
        flag(a,'interrupted_before_consume',n=='interrupted');flag(a,'duplicate_order',n=='duplicate')
        flag(a,'diagnosed',n in ('invalid','overflow'));flag(a,'converted',False)
        require(a['invalid_field']==('duration' if n=='invalid' else 'due' if n=='overflow' else None), 'invalid-state diagnosis lost')
        if n in ('invalid','overflow'):
            require(type(a['invalid_value']) is int and
                    (a['invalid_value']<0 if n=='invalid' else a['invalid_value']>2147483647), 'invalid raw field was not invalid')
        else:require(a['invalid_value'] is None, 'unexpected invalid raw field')
        blankets=a['blankets'];consumed=a['consumed']
        require(isinstance(blankets,list) and len(blankets)==2 and all(text(v) for v in blankets) and
                len(set(blankets))==2 and isinstance(consumed,list), 'missing exact blanket identities')
        require(consumed==[blankets[0]] if claim else not consumed, 'wrong blanket consumption')
        require(a['claims']==int(claim) and text(a['stand']) and a['claim_stand']==(a['stand'] if claim else None), 'lost or duplicated claim')
        require(a['reloaded_duration']==(a['duration'] if claim else None) and
                a['reloaded_due']==(a['due'] if claim else None) and a['reloaded_start']==(a['start'] if claim else None) and
                a['reloaded_scheduled_duration']==(a['scheduled_duration'] if claim else None),'claim changed on reload/tuning')
        require(type(a['tuning_after']) is int and 120<=a['tuning_after']<=600 and a['tuning_after']!=a['days'], 'no changed-tuning control')
        flag(a,'due_enabled',n!='held_due')
        require(a['before_due_payouts']==0 and a['due_payouts']==int(claim and n!='held_due') and
                a['reenable_payouts']==int(n=='held_due') and a['repeat_payouts']==0, 'early, lost, held or repeated payout')


def offences(kind, arms):
    bad=[]
    try:
        require(kind in ARMS and isinstance(arms,list), 'unknown scene or missing arms')
        require(all(isinstance(a,dict) and text(a.get('name')) for a in arms), 'malformed arms')
        require(len(arms)==len(ARMS[kind]) and set(a['name'] for a in arms)==set(ARMS[kind]), 'UNMEASURED missing or duplicate regimes')
        for a in arms:
            try:check_arm(kind,a)
            except (KeyError,ValueError,TypeError,IndexError,OverflowError) as ex:bad.append(a['name']+': '+str(ex))
    except (KeyError,ValueError,TypeError,IndexError,OverflowError) as ex:bad.append('unreadable: '+str(ex))
    if not bad and kind=='ix_conceal_hunt':
        pair=[next(a for a in arms if a['name']==n)['wind_pair'] for n in ('lee','no_wall')]
        if any(pair[0].get(k)!=pair[1].get(k) for k in ('actor','prey','weather','ripple','lean','windbreak','body_size')):bad.append('lee/no_wall: normal-wind witnesses are not matched')
    return bad


def sealed_look(kind, packet):
    path=str(ROOT/'src/RimMandrake/rimflow')
    if path not in sys.path:sys.path.insert(0,path)
    import judge_beside as J
    bars=set(BARS[kind])
    return any(J.valid_seal(r) and not r.get('void') and r.get('look_id')==packet['look_id'] and
        r.get('kind')=='live_game' and r.get('scene')==SCENES[kind] and r.get('scene_fp')==packet['scene_fp'] and
        bars.issubset(r.get('scope') or []) and bars.issubset(
            {p.get('clause') if isinstance(p,dict) else p for p in r['passed']} if r.get('passed') else r.get('scope') or []) and
        J.picture_look_valid(r,packet['build'],packet['mod_list_hash'])
        for r in J.read_sealed_verdicts(str(ROOT),'LeaningScrub'))


def evaluate(kind, path):
    result=dict(outcome='UNMEASURED',worst=None,limit=0,cases=0)
    if not path:return dict(result,why='no LSCRUB_STALL_FORMS_EVIDENCE packet; gated live pass required')
    try:
        path=Path(path);packet=json.loads(path.read_text())
        require(packet['scene']==SCENES[kind], 'wrong scene packet')
        require(all(text(packet[k]) for k in ('build','mod_list_hash','look_id','scene_fp')), 'missing live identity')
        source=(path.parent/packet['observations']).resolve()
        require(source.is_relative_to(path.parent.resolve()) and source!=path.resolve(), 'observation path escapes packet')
        raw=source.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==packet['sha256'], 'changed original observations')
        arms=json.loads(raw);bad=offences(kind,arms)
        result.update(worst=len(bad),cases=len(arms) if isinstance(arms,list) else 0)
        if bad:return dict(result,outcome='UNMEASURED' if all('UNMEASURED' in b or b.startswith('unreadable:') for b in bad) else 'FAIL',why='; '.join(bad))
        if not sealed_look(kind,packet):return dict(result,why='no matching sealed live-game look')
        return dict(result,outcome='PASS',why='captured observations and sealed look agree')
    except (OSError,UnicodeError,KeyError,TypeError,ValueError,ImportError) as ex:
        return dict(result,why='unreadable evidence: '+str(ex))


def run(t, V, kind):
    import os
    reading=evaluate(kind,getattr(t,'stall_forms_evidence',None) or os.environ.get('LSCRUB_STALL_FORMS_EVIDENCE'))
    print(json.dumps(dict(scene=SCENES[kind],**reading),sort_keys=True),flush=True)
    with V._comp(t,kind+'_captured_observations'):
        if reading['outcome']=='UNMEASURED':V._unmeasured(t,reading['why'])
        if reading['outcome']!='PASS':V._fail(reading['why'])
