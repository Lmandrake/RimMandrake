"""Collect native saved-range observations for check_stall_forms.

No expectation-derived observation fields or positive verdicts belong here.
"""
import copy
import hashlib
import json
import math
from pathlib import Path
import check_stall_forms as CHECK
import economy_capture as ECONOMY
from colony_walk import Unmeasured,checked,require,setting_true,same_setting,start_bill

EDGE='RimMandrake.LeaningScrub.RM_StallFormsObservation'
SETTINGS='RimMandrake.LeaningScrub.RM_LeaningScrubSettings'
HAZARDS='RimMandrake.EnvironmentalHazards.RM_EnvironmentalHazardsSettings'
PERIOD={'stall_wait':600,'stall_predation':6000,'ix_conceal_hunt':6000,'sleeper':6000,'smother_claim':6000}
FEATURE={'stall_wait':'stallFreezeEnabled','stall_predation':'stallHuntEnabled','ix_conceal_hunt':'stallHuntEnabled','sleeper':'sleeperEnabled','smother_claim':'smotherCraftEnabled'}
STATES=('before','action','control','reload')
# Measured metadata of the exact native sources in the grounded contract.
NATIVE_HUNT_SOURCES={'1.6.4871':'61e41735-6189-4da4-9d21-0260257b5097',
                     '1.7.5028':'6f7d697f-4f6a-4a0f-8b3d-f49f2df13554'}


def edge(port,method,argument=''):
    result=checked(port,'jawa/static_call',type=EDGE,method=method,args=argument)
    value=result.get('result');require(isinstance(value,str),'native observer result text absent')
    try:packet=json.loads(value)
    except (TypeError,ValueError):raise Unmeasured('native observer refused: '+str(value))
    require(packet.get('schema')==1 and packet.get('source')=='native_stall_forms','wrong native observation channel')
    require(packet.get('complete') is True and not packet.get('install_errors'),'native recorder incomplete: '+str(packet.get('failure') or packet.get('install_errors')))
    return packet


def loaded_identity(port,manifest,frame):
    """Use the judge's existing deployed/loaded comparison over this transport."""
    import sys
    root=Path(__file__).resolve().parents[3]
    for directory in (root/'src/RimMandrake/rimflow',root/'src/RimMandrake/Utils'):
        if str(directory) not in sys.path:sys.path.insert(0,str(directory))
    import judge_beside as J
    require(manifest.get('published_sha') and manifest.get('game'),'published commit and named game absent')
    receipt=checked(port,'jawa/running_mods',assembly='RimMandrake.LeaningScrub',details=True,loadedOf='ours')
    assembly=receipt.get('assembly') or {};matches=assembly.get('matches') or []
    require(assembly.get('matchCount')==1 and len(matches)==1 and matches[0].get('mvid')==frame.get('assembly_mvid'),'native observer does not match the unique loaded mod assembly')
    class SharedBridge:
        def call(self,tool,args):return port.call(tool,**args)
    evidence=J.LiveEvidence(str(root),'LeaningScrub',manifest['game'],{},None,SharedBridge(),manifest['published_sha'])
    try:build,fingerprint=evidence.identity()
    except (J.CouldNotLook,J.Refused) as error:raise Unmeasured('loaded identity refused: '+str(error))
    return dict(build=build,mod_list_hash=fingerprint,receipt=receipt,published_sha=manifest['published_sha'],game=manifest['game'])


def require_same_identity(before,after):
    for field in ('build','mod_list_hash','published_sha','game'):
        require(before.get(field) and before[field]==after.get(field),'loaded identity changed during observation: '+field)


def actor(frame,identity,present=True):
    rows=[r for r in frame.get('objects',[]) if r.get('id')==identity]
    require(len(rows)==1,'original object census absent or duplicated: '+str(identity))
    if present:require(rows[0].get('present') is True,'original object absent: '+identity)
    return rows[0]


def grounded_preflight(frame,identity,prey):
    """Verify observations required by the source-proved grounded chamber."""
    version=str(frame.get('game_version','')).split(' ')[0]
    require(version in NATIVE_HUNT_SOURCES and frame.get('game_assembly_mvid')==NATIVE_HUNT_SOURCES[version],'native source identity is outside the checked grounded contract')
    defs=frame.get('job_defs');require(isinstance(defs,list),'loaded native job flags unread')
    jobs={row.get('def'):row for row in defs};require(len(jobs)==len(defs),'loaded job-def identities duplicate')
    for name in ('Wait','Wait_Wander','PredatorHunt','Ingest','Flee','FleeAndCower','LayDown'):
        require(name in jobs and jobs[name].get('try_start_flying') is False and jobs[name].get('keep_flying') is False,'loaded native job can start/retain flight: '+name)
    for name in ('AttackMelee','GotoWander'):
        require(jobs.get(name,{}).get('try_start_flying') is True,'native unsafe-job positive control missing: '+name)
    require(jobs['Wait'].get('idle') is True and jobs['Wait_Wander'].get('idle') is False and jobs['PredatorHunt'].get('never_flee') is True,'loaded native queue/hunt policy differs')
    h,p=actor(frame,identity),actor(frame,prey)
    require(h.get('def')=='RM_Zellik' and h.get('stall_hunter') is True and h.get('predator') is True and h.get('flight_capable') is True,'original native Stall hunter identity/marker absent')
    for row in (h,p):
        require(row.get('wild') is True and row.get('animal') is True and row.get('grounded') is True and row.get('dead') is False and row.get('downed') is False and row.get('mental') is False and row.get('awake') is True,'wild, healthy, grounded original cast prerequisite absent')
        require(row.get('health')==[],'native grounded bound requires an independently healthy cast: '+str(row.get('id'))+' carries '+str([(h.get('def'),h.get('severity')) for h in (row.get('health') or []) if isinstance(h,dict)]))
        rect=row.get('occupied');require(isinstance(rect,list) and len(rect)==4 and all(type(v) is int for v in rect) and rect[2:]==[1,1],'native occupied geometry is outside the one-cell chamber contract')
    require(p.get('flight_capable') is False,'prey must be a native ground animal')
    require(h.get('mood_need_present') is False and h.get('food_category')=='Fed' and h.get('rest_category')=='Rested','native hunter is outside healthy fed/rested non-mood regime')
    year=frame.get('ticks_per_year');age=h.get('biological_ticks');rate=h.get('biological_rate')
    require(type(year) is int and year>0 and type(age) is int and age>=0 and type(rate) in (int,float) and math.isfinite(rate) and rate>=0,'native biological clock unreadable')
    require(year-age%year>rate*(2*6000)+1,'biological birthday can enter acquisition/attack phases')
    require(h.get('job')=='Wait_Wander' and h.get('job_tag')=='Misc' and h.get('mind_idle') is False,'initial native nonidle Wait_Wander/Misc was not read back')
    require(h.get('job_try_start_flying') is False and h.get('job_keep_flying') is False and h.get('job_flying') is False,'initial actual job is not grounded')
    expiry=h.get('job_expiry');start=h.get('job_start')
    require(type(expiry) is int and type(start) is int and (expiry==-1 or expiry-(frame['tick']-start)>6000),'initial standing job can expire during the bounded phase')
    gaps=[]
    for axis in (0,1):
        a,b=h['occupied'][axis],p['occupied'][axis];gaps.append(max(0,a-(b+p['occupied'][axis+2]-1),b-(a+h['occupied'][axis+2]-1)))
    # Two native movers at one cell per tick plus Touch adjacency: three.
    require(max(gaps)>3,'initial occupied-rectangle gap permits first-tick attack/completion')
    return dict(actor=identity,prey=prey,version=version,mvid=frame['game_assembly_mvid'],gap=max(gaps),limit=3)


def uncontested_prey(frame,roles):
    """Scene interference check; eligibility is the shipped kernel's readout."""
    rows=frame.get('candidate_prey');radius=frame.get('hunt_search_radius')
    require(isinstance(rows,list) and type(radius) in (int,float) and math.isfinite(radius) and radius>0,'native whole-map candidate scope unread')
    require(all(isinstance(row,dict) and isinstance(row.get('id'),str) and row['id'] for row in rows) and len({r['id'] for r in rows})==len(rows),'native candidate IDs missing or duplicated')
    require(any(row['id']==roles['prey'] for row in rows),'original native prey missing from map census')
    for row in rows:
        require(all(type(row.get(k)) is bool for k in ('stall_prey','acceptable','reachable')) and type(row.get('distance_squared')) in (int,float) and math.isfinite(row['distance_squared']) and row['distance_squared']>=0,'native candidate decision/facts unread')
    competing=[row['id'] for row in rows if row['id']!=roles['prey'] and row['stall_prey'] and row['acceptable'] and row['reachable'] and row['distance_squared']<radius*radius]
    require(not competing,'competing actual Stall prey in the saved chamber: '+str(competing))


def verify_grounded_queue(before,after,identity):
    require(before['map']==after['map'] and before['tick']==after['tick'],'queueing advanced or changed the game')
    old,new=actor(before,identity),actor(after,identity)
    require(old.get('job') in ('Wait_Wander','PredatorHunt','Ingest') and old.get('job')==new.get('job') and old.get('job_id') and old['job_id']==new.get('job_id'),'queueing replaced the actual current protected job')
    require(new.get('grounded') is True and new.get('job_flying') is False and new.get('job_try_start_flying') is False and new.get('job_keep_flying') is False,'current native job acquired a flight flag')
    queued=new.get('queued');require(isinstance(queued,list) and len(queued)>=2,'native grounded handoff lacks two queued waits')
    ids=[]
    for job in queued:
        require(job.get('job')=='Wait' and job.get('forced') is True and job.get('try_start_flying') is False and job.get('keep_flying') is False,'queued job is not an actual grounded player Wait')
        require(isinstance(job.get('job_id'),str) and job['job_id'] and job['job_id']!=new['job_id'],'queued original job identity unread or aliases current job')
        ids.append(job['job_id'])
    require(len(ids)==len(set(ids)),'queued Wait identities duplicate')
    return ids


def job_family(job):
    if job in ('GotoWander','Wait_Wander'):return 'wander'
    if job=='Ingest':return 'feed'
    if job in ('Flee','FleeAndCower'):return 'flee'
    return job


def movement(frames,identity):
    points=[actor(f,identity) for f in frames]
    return sum(math.hypot(b['x']-a['x'],b['z']-a['z']) for a,b in zip(points,points[1:]))


def events(record,kind):return [e for e in record['edge']['events'] if e.get('kind')==kind]


def material_provenance(source):
    """Read production lineage, independently of a case's requested outcome."""
    require(source.get('economy',{}).get('source')=='production' and ECONOMY.evaluate(source['economy']).get('outcome')=='PASS','real material economy capture did not reconcile')
    recipe=source['recipe'];ingredients=recipe['ingredients'];worker=source['worker']
    require(recipe['def']=='RM_Make_SmotherBlanket' and set(ingredients)=={'RM_FuzzFiber','RM_SweetlineWool'},'loaded blanket recipe inputs differ')
    require(all(type(v) is int and v>0 for v in ingredients.values()),'loaded recipe quantities unread')
    blankets=source['blankets'];require(len(blankets)==2 and len(set(blankets))==2,'two distinct native tailoring product IDs required')
    phases=source['phases'];native=source['native_events']
    require(source['fuzz'] and len(source['trees'])==2 and len(set(source['trees']))==2,'original harvesting cast absent')
    for plant in source['fuzz']+source['trees']:
        require(any(e.get('kind')=='plant_collected' and e.get('plant')==plant and e.get('actor')==worker and e.get('mode')=='Harvest' and e.get('job')=='Harvest' for e in native),'original plant lacks native worker harvest: '+plant)
    fiber=sum(p['after'].get('RM_FuzzFiber',0)-p['before'].get('RM_FuzzFiber',0) for p in phases if p['kind']=='fuzz_harvest')
    require(fiber>=2*ingredients['RM_FuzzFiber'],'actual fuzz harvest did not fund both blankets')
    felt=0
    for tree in source['trees']:
        rub=[p for p in phases if p['kind']=='rub' and p.get('tree')==tree]
        harvest=[p for p in phases if p['kind']=='tree_harvest' and p.get('plant')==tree]
        require(len(rub)==len(harvest)==1 and rub[0]['bank_after']>rub[0]['bank_before'] and harvest[0]['bank_before']>0 and harvest[0]['bank_after']==0,'actual rub, saved felt bank and harvest chain absent: '+tree)
        felt+=harvest[0]['after'].get('RM_SweetlineWool',0)-harvest[0]['before'].get('RM_SweetlineWool',0)
    require(felt>=2*ingredients['RM_SweetlineWool'],'real tree harvest did not fund both blankets')
    for identity in blankets:
        craft=[p for p in phases if p['kind']=='craft' and p.get('product')==identity]
        products=[e for e in native if e.get('kind')=='recipe_product' and e.get('product')==identity]
        require(len(craft)==len(products)==1,'native tailoring product missing or duplicated: '+identity)
        p,e=craft[0],products[0]
        require(e.get('actor')==worker and e.get('def')=='RM_SmotherBlanket' and e.get('count')==1 and e.get('recipe')==recipe['def'] and e.get('job')=='DoBill','product has no real worker tailoring origin')
        require(all(p['before'].get(d,0)-p['after'].get(d,0)==count for d,count in ingredients.items()) and p['after'].get('RM_SmotherBlanket',0)-p['before'].get('RM_SmotherBlanket',0)==1,'tailoring inventory deltas differ from loaded recipe')
    policy=source['policy'];require(all(type(policy.get(k)) is int for k in ('default_days','min_days','max_days')),'native current claim policy unread')
    return dict(harvest_origin='harvest',craft_origin='tailoring',recipe_fiber=ingredients['RM_FuzzFiber'],recipe_felt=ingredients['RM_SweetlineWool'],
        default_days_read=policy['default_days'],min_days_read=policy['min_days'],max_days_read=policy['max_days'],source=source)


def validate_record(record):
    require(isinstance(record,dict) and isinstance(record.get('frames'),list) and len(record['frames'])>=2,'independent native temporal frames absent')
    packet=record.get('edge',{})
    require(packet.get('schema')==1 and packet.get('source')=='native_stall_forms' and packet.get('capture') and packet.get('active') is False and packet.get('complete') is True and not packet.get('failure') and not packet.get('install_errors'),'native capture missing, active, overflowed or incomplete')
    prior=-1;seen_map=None
    for frame in record['frames']:
        require(type(frame.get('tick')) is int and frame['tick']>=prior,'native observation clock went backwards')
        require(frame.get('map') is not None and (seen_map is None or seen_map==frame['map']),'native map identity changed')
        objects=frame.get('objects');require(isinstance(objects,list),'native original object census absent')
        identities=[r.get('id') for r in objects]
        require(all(isinstance(i,str) and i for i in identities) and len(identities)==len(set(identities)),'native object identities missing or duplicated')
        require(set(record['roles'].values())<=set(identities),'original selected object omitted from native census')
        prior=frame['tick'];seen_map=frame['map']
    require(record['frames'][-1]['tick']>record['frames'][0]['tick'],'no temporal observation')
    require(packet.get('roles')==record.get('roles'),'native selected role identities changed')
    require(packet.get('frame',{}).get('tick')==prior and packet.get('frame',{}).get('map')==seen_map,'stopped native capture clock/map differs from final independent frame')
    for sequence,event in enumerate(packet.get('events',[]),1):
        require(event.get('sequence')==sequence and type(event.get('tick')) is int and 0<=event['tick']<=prior and isinstance(event.get('kind'),str) and event['kind'],'native event stream dropped, reordered or outside observed time')


def native_common(record,identity):
    first,last=record['frames'][0]['tick'],record['frames'][-1]['tick']
    return dict(coverage=dict(source='native_stall_forms',phases=record.get('phases',[]),opportunities=[e for e in record['edge']['events'] if e.get('kind','').startswith('native_') and first<=e['tick']<=last]),
        job_events=[e for e in record['edge']['events'] if e.get('kind') in ('job_attempt','job_start','job_end') and e.get('actor')==identity and first<=e['tick']<=last])


def priority_complete(record,identity,original):
    ends=[e for e in events(record,'job_end') if e.get('actor')==identity and e.get('job_id')==original and record['frames'][0]['tick']<=e['tick']]
    return len(ends)==1 and ends[0].get('condition')=='Succeeded'


def normalize_wait(name,record):
    validate_record(record);frames=record['frames'];before,after=frames[0],frames[-1];identity=record['roles']['actor']
    first,last=actor(before,identity),actor(after,identity);s=before['settings']
    family=job_family(first['job']);busy=family in ('feed','flee')
    freezes=[e for e in events(record,'wander_decision') if e.get('actor')==identity and e.get('overridden') is True and e.get('natural') is True]
    final_family=job_family(last['job'])
    if last['job']=='Wait_Wander' and any(e.get('job_id')==last['job_id'] for e in freezes):final_family='wait'
    distance=movement(frames,identity)
    progress=distance
    if first['job_id']==last['job_id'] and first.get('toil_index')==last.get('toil_index') and type(first.get('toil_left')) is int and type(last.get('toil_left')) is int:
        progress=max(progress,first['toil_left']-last['toil_left'])
    if busy and priority_complete(record,identity,first['job_id']):progress=max(progress,1)
    return dict(name=name,actor=identity,tick_from=before['tick'],tick_to=after['tick'],
        enabled=s['stallFreezeEnabled'],master=s['modEnabled'],stall=before['weather']=='RM_Stall',
        eligible=first['wild'] and first['animal'] and first['body_size']<=s['stallFreezeMaxBodySize'],busy=busy,
        job_before=family,job_after=final_family,job_id_before=first['job_id'],job_id_after=last['job_id'],
        distance=distance,progress=progress,forced=any(actor(f,identity)['forced'] for f in frames),
        blocked=first['open_neighbors']==0 or first['reachable_neighbors']==0,
        native_job_before=first['job'],native_job_after=last['job'],**native_common(record,identity))


def normalize_hunt(name,record):
    validate_record(record);frames=record['frames'];before,after=frames[0],frames[-1]
    hunter,prey=record['roles']['actor'],record['roles']['prey'];h0=actor(before,hunter);p0=actor(before,prey);s=before['settings']
    pair=next((p for p in before.get('pairs',[]) if p.get('actor')==hunter and p.get('prey')==prey),None)
    require(pair is not None,'native reachability/prey eligibility pair absent')
    starts=[e for e in events(record,'job_start') if e.get('actor')==hunter and e.get('job')=='PredatorHunt']
    natural=[e for e in starts if e.get('natural') is True and e.get('source')=='RM_MapComponent_StallHunt']
    damage=[dict(source=e.get('source'),target=e.get('target'),amount=e.get('amount'),source_job=e.get('source_job'),source_job_id=e.get('source_job_id'),tick=e.get('tick'),sequence=e.get('sequence')) for e in events(record,'damage') if e.get('source')==hunter and e.get('target')==prey]
    distances=[]
    for frame in frames:
        h,p=actor(frame,hunter),actor(frame,prey,present=False)
        if p.get('present') is True:distances.append(math.hypot(p['x']-h['x'],p['z']-h['z']))
    require(distances,'actual hunter/prey distance unread')
    chosen=natural[0] if natural else None
    selections=[e for e in events(record,'hunt_selection') if e.get('actor')==hunter and e.get('prey')==prey and e.get('natural') is True]
    acquisition=selections[0] if selections else p0
    busy=job_family(h0['job'])=='feed'
    structural=record.get('precondition_pair') or pair
    require(structural.get('actor')==hunter and structural.get('prey')==prey,'precondition prey identity differs')
    return dict(name=name,actor=hunter,tick_from=before['tick'],tick_to=after['tick'],
        enabled=s['stallHuntEnabled'],master=s['modEnabled'],stall=before['weather']=='RM_Stall',idle=not busy,
        ripple=s['rippleEnabled'],cover=acquisition['cover'],moving=acquisition['moving'],
        lee=acquisition['lee'],hidden=acquisition['hidden'],reachable=pair['reachable'],prey=prey,
        job=chosen['job'] if chosen else 'Wait' if actor(after,hunter)['job']=='Wait_Wander' else job_family(actor(after,hunter)['job']),
        target=chosen.get('target') if chosen else None,source=chosen.get('source') if chosen else None,
        forced=any(e.get('forced') is True for e in starts),distance_before=distances[0],distance_after=min(distances),damage=damage,
        preserved_busy=busy and (priority_complete(record,hunter,h0['job_id']) or all(actor(f,hunter)['job_id']==h0['job_id'] for f in frames)),eligible_prey=structural['acceptable'],
        native_job_starts=starts,job_id_before=h0['job_id'],job_id_after=actor(after,hunter)['job_id'],
        hunt_job_id=chosen.get('job_id') if chosen else None,hunt_start_tick=chosen.get('tick') if chosen else None,hunt_start_sequence=chosen.get('sequence') if chosen else None,
        wind_pair=record.get('wind_pair'),**native_common(record,hunter))


def normalize_sleeper(name,record):
    validate_record(record);frames=record['frames'];before,after=frames[0],frames[-1];identity=record['roles']['actor'];old=record['roles']['stand']
    p0=actor(before,identity);plant=actor(before,old);s=before['settings']
    wakes=[e for e in events(record,'wake') if e.get('old_stand')==old]
    awake=[v for e in wakes for v in e.get('awake_stands',[])]
    require(len(set(awake))<=1,'multiple actual replacement stand identities')
    new=awake[0] if awake else None
    damage=[dict(target=e['target'],source=e['source'],amount=e['amount'],requested=e['requested'],shared=e['shared'])
        for e in events(record,'damage') if e.get('wake_scope') is True and e.get('source')==new]
    reloaded=record.get('reload')
    require(isinstance(reloaded,dict) and reloaded.get('actual') is True,'actual sleeper reload receipt absent')
    survivor=actor(reloaded['after'],new or old)
    victims=wakes[0]['victims'] if wakes else record.get('victims_before')
    require(isinstance(victims,list) and victims,'actual victim radius census absent')
    final_growth=actor(after,new)['growth'] if new else actor(after,old)['growth']
    initial_growth=plant['growth']
    if wakes:
        require(len(wakes)==1 and len(wakes[0].get('growth_after',[]))==1,'native wake growth edge unreadable')
        growth_before=wakes[0]['growth_before'];growth_after=wakes[0]['growth_after'][0]
    else:growth_before=initial_growth;growth_after=final_growth
    return dict(name=name,actor=identity,tick_from=before['tick'],tick_to=after['tick'],
        enabled=s['sleeperEnabled'],master=s['modEnabled'],grounded=p0['grounded'],
        eligible=p0['body_size']>=record['sleeper_properties']['min_body_size'],traffic=record['traffic_observed'],
        venom_enabled=s['contactVenomEnabled'],damage_factor=s['hazardDamageMultiplier']*s['contactVenomScratchMultiplier'],
        reload_tick=reloaded['tick'],reload_observed_to=reloaded['after']['tick'],growth_before=growth_before,growth_after=growth_after,initial_growth=initial_growth,final_growth=final_growth,old_stand=old,awake_stand=new,wake_count=len(awake),
        reloaded_stand=survivor['id'],reload_extra_hits=len(reloaded.get('wake_damage',[])),natural=bool(events(record,'native_sleeper_tick')) and all(e.get('natural') is True for e in wakes),
        victims=victims,damage=damage,**native_common(record,identity))


def normalize_claim(name,record):
    """Expose actual clocks; never fabricate the old checker's hypothetical due."""
    validate_record(record);frames=record['frames'];before,after=frames[0],frames[-1];stand=record['roles']['stand'];identity=record['roles']['actor']
    claims=[actor(f,stand,present=False).get('claim') for f in frames];claims=[c for c in claims if c and c.get('smothered') and c.get('valid')]
    claim=claims[0] if claims else None
    require(record.get('material_provenance'),'actual harvest/tailoring provenance absent')
    provenance=record['material_provenance'];s=before['settings'];reload=record.get('reload')
    reloaded=actor(reload['after'],stand,present=False).get('claim') if reload else None
    payouts=[e for e in events(record,'claim_payout') if e.get('stand')==stand]
    consumed=record.get('consumed_blankets');require(isinstance(consumed,list),'independent original blanket consumption unread')
    raw=actor(before,stand,present=False).get('claim') or {}
    invalid=record.get('invalid_raw')
    return dict(name=name,actor=identity,tick_from=before['tick'],tick_to=after['tick'],
        days=int(s['smotherDays']),duration=claim['duration'] if claim else raw.get('duration'),due=claim['due'] if claim else raw.get('due'),
        start=claim['start'] if claim else raw.get('start'),scheduled_duration=claim['scheduled_duration'] if claim else raw.get('scheduled_duration'),proof_scale=s['proofClockScale'],
        reloaded_start=reloaded.get('start') if reloaded and claim else None,reloaded_scheduled_duration=reloaded.get('scheduled_duration') if reloaded and claim else None,
        craft_attempt=record.get('craft_attempt'),craft_inputs=record.get('craft_inputs'),
        default_days=provenance['default_days_read'],min_days=provenance['min_days_read'],max_days=provenance['max_days_read'],
        enabled=s['smotherCraftEnabled'],master=s['modEnabled'],material_sufficient=record['material_sufficient'],
        harvest_origin=provenance['harvest_origin'],craft_origin=provenance['craft_origin'],fiber=provenance['recipe_fiber'],felt=provenance['recipe_felt'],
        blankets=record['blankets'],consumed=consumed,claims=len({e['stand'] for e in events(record,'claim_start')}),stand=stand,claim_stand=stand if claim else None,
        production_job=any(e.get('job')=='RM_SmotherVenomvine' for e in record['edge']['events'] if e.get('kind') in ('job_start','job_attempt')),
        interrupted_before_consume=record.get('interrupted_before_consume',False),duplicate_order=record.get('duplicate_attempted',False),
        reloaded_duration=reloaded.get('duration') if reloaded and claim else None,reloaded_due=reloaded.get('due') if reloaded and claim else None,
        tuning_after=record.get('tuning_after'),before_due_payouts=sum(e['tick']<claim['due'] for e in payouts) if claim else 0,
        due_enabled=record.get('due_enabled'),due_payouts=record.get('due_payouts'),reenable_payouts=record.get('reenable_payouts'),repeat_payouts=record.get('repeat_payouts'),
        diagnosed=bool(invalid and invalid.get('inspect') and 'invalid claim fields' in invalid['inspect']),converted=bool(invalid and invalid.get('after')!=invalid.get('before')),
        invalid_field=invalid.get('field') if invalid else None,invalid_value=invalid.get('value') if invalid else None,**native_common(record,identity))


NORMALIZE={'stall_wait':normalize_wait,'stall_predation':normalize_hunt,'ix_conceal_hunt':normalize_hunt,'sleeper':normalize_sleeper,'smother_claim':normalize_claim}


def normalize(kind,name,record):
    require(kind in CHECK.ARMS and name in CHECK.ARMS[kind],'unknown locked family/regime')
    return NORMALIZE[kind](name,record)


def collection_offences(kind,rows):
    # A missing owner-only regime must not suppress an independently measured
    # failure in another arm of the same family.
    bad=CHECK.offences(kind,rows)
    for row in rows:
        try:CHECK.check_arm(kind,row)
        except (KeyError,TypeError,ValueError,IndexError,OverflowError) as error:
            message=row.get('name','unreadable')+': '+str(error)
            if message not in bad:bad.append(message)
    return bad


class Producer:
    def __init__(self,port,manifest):
        self.p=port;self.m=manifest;self.actions=[];self.frames=[];self.capture=None;self.touched={};self.raw=[];self.phases=[];self.in_until=False;self.grounded_hunt=False

    def call(self,tool,**args):
        result=self.p.call(tool,**args);self.actions.append(dict(tool=tool,args=copy.deepcopy(args),result=copy.deepcopy(result)))
        return result

    def setting(self,field,value=None,hazards=False,clock=False):
        typename=HAZARDS if hazards else 'RimMandrake.LeaningScrub.RM_CompSmotherable' if clock else SETTINGS
        result=checked(self,'jawa/mod_settings_field',typeName=typename,action='get',field=field)
        require('value' in result,'actual setting unread: '+field)
        if value is None:return result['value']
        self.touched.setdefault((typename,field),result['value'])
        checked(self,'jawa/mod_settings_field',typeName=typename,action='set',field=field,value=str(value))
        actual=checked(self,'jawa/mod_settings_field',typeName=typename,action='get',field=field)['value']
        require(setting_true(actual)==value if type(value) is bool else same_setting(actual,value),'setting readback differs: '+field)
        return actual

    def weather(self,name):
        checked(self,'jawa/weather_set',weather=name,lockWeather=True)
        frame=edge(self,'Read')['frame'];require(frame['weather']==name,'actual weather did not take the declared regime')

    def begin(self,label,roles):
        require(self.capture is None,'observation already active')
        require(roles and all(isinstance(k,str) and isinstance(v,str) and v for k,v in roles.items()),'actual original role IDs required')
        argument=','.join((label,str(self.m['event_limit']),str(self.m['object_limit'])))+';'+','.join(k+'='+v for k,v in sorted(roles.items()))
        self.capture=label;self.frames=[];self.phases=[]
        try:
            result=edge(self,'Begin',argument);require(result['active'] is True and result['roles']==roles,'native selected role set did not read back')
            return self.sample()
        except Exception:
            # Begin can install a bounded recorder and then discover an
            # incomplete selected census. Stop it even when its evidence is
            # unusable; no subsequent game advance runs under a leaked capture.
            try:edge(self,'Stop')
            except Unmeasured:pass
            self.capture=None
            raise

    def sample(self):
        packet=edge(self,'Read');require(packet.get('capture')==self.capture and packet.get('active') is True,'native capture identity changed')
        frame=packet['frame'];require(type(frame.get('tick')) is int,'actual observation tick absent')
        if self.frames:require(frame['tick']>=self.frames[-1]['tick'] and frame['map']==self.frames[0]['map'],'native time/map changed without a recorded reload')
        # Never advance a flyer. Existing airborne negative records must come
        # from an owner-attended external observation, not this driver.
        if self.grounded_hunt:
            require(packet.get('hunt_guard_ok') is True,'native grounded hunt safety edge: '+str(packet.get('hunt_guard_fault')))
            original=packet['roles']['actor']
            require(all(row.get('grounded') is True and (row.get('flight_capable') is False or row.get('id')==original) for row in frame['objects'] if row.get('pawn')),'uncontracted flyer in grounded native cast')
        else:require(all(row.get('grounded') is not False and row.get('flight_capable') is not True for row in frame['objects'] if row.get('pawn')),'flying or flight-capable actor observed; automatic advancement refused')
        self.frames.append(copy.deepcopy(frame));return frame

    def observe(self,ticks):
        require(type(ticks) is int and 0<ticks<=6000,'phase exceeds the locked observed-tick ceiling')
        opened=self.frames[-1]['tick']
        for delta in range(0,ticks,30):
            step=min(30,ticks-delta);self.p.advance(step);frame=self.sample()
            require(frame['tick']-opened==delta+step,'unobserved game clock advance')
        if not self.in_until:self.phases.append(dict(name='observed',tick_from=opened,tick_to=self.frames[-1]['tick'],limit=6000))
        return self.frames[-1]

    def until(self,label,predicate):
        opened=self.frames[-1]['tick'];elapsed=0;self.in_until=True
        try:
            while not predicate():
                require(elapsed<6000,label+' did not complete within6000 actual ticks')
                step=min(30,6000-elapsed);self.observe(step);elapsed+=step
        finally:
            self.in_until=False
            self.phases.append(dict(name=label,tick_from=opened,tick_to=self.frames[-1]['tick'],limit=6000))
        return elapsed

    def material_snapshot(self):
        packet=ECONOMY.read(self.call,'Read')
        require(packet.get('source')=='production' and packet.get('active') is True and packet.get('complete') is True and packet.get('failure') is None,'native material capture incomplete')
        snapshot=packet['after'];require(snapshot['map']==self.frames[0]['map'] and snapshot['tick']==self.frames[-1]['tick'],'material snapshot clock/map differs')
        return snapshot

    def prepare_materials(self):
        """Complete actual harvesting/rubbing/tailoring before claim baselines."""
        for field in ('modEnabled','sweetlineStationsEnabled','sweetlineScratchingEnabled'):self.setting(field,True)
        m=self.m;roles={key:m[key] for key in ('worker','bench','tree_a','tree_b','coat_a','coat_b','claim_stand')}
        roles.update({'fuzz_'+str(i):identity for i,identity in enumerate(m['fuzz'])})
        self.begin('stall_forms_materials',roles)
        opened=self.frames[0];recipe=opened['blanket_recipe']
        inputs={}
        for ingredient in recipe['ingredients']:
            require(len(ingredient['defs'])==1,'blanket input is not a single loaded resource def')
            count=ingredient['count'];require(float(count).is_integer(),'fractional native blanket input unsupported')
            inputs[ingredient['defs'][0]]=int(count)
        source=dict(worker=m['worker'],fuzz=list(m['fuzz']),trees=[m['tree_a'],m['tree_b']],blankets=[],phases=[],
            recipe={'def':recipe['def'],'ingredients':inputs},policy=opened['claim_policy'])
        capture='stall_forms_materials_economy';economy_active=False
        def counts(snapshot):
            result={}
            for row in snapshot['objects']:
                if row.get('family')=='items':result[row['def']]=result.get(row['def'],0)+row['count']
            return result
        def bank(snapshot,tree):
            rows=[r for r in snapshot['objects'] if r.get('id')==tree+':bank']
            require(len(rows)==1,'native tree bank unread');return rows[0]['fraction']
        def run_phase(kind,request,predicate,**meta):
            before=self.material_snapshot();first=self.frames[-1]['tick'];checked(self,'jawa/ordered_job',waitTicks=0,**request)
            self.until(kind,predicate);after=self.material_snapshot()
            phase=dict(kind=kind,before=counts(before),after=counts(after),tick_from=first,tick_to=self.frames[-1]['tick'],**meta)
            source['phases'].append(phase);return before,after,phase
        try:
            ECONOMY.begin(self.call,capture,m['event_limit'],m['object_limit'],[m[k] for k in ('tree_a','tree_b','coat_a','coat_b')],['coat','bank']);economy_active=True
            require(counts(self.material_snapshot()).get('RM_SmotherBlanket',0)==0,'pre-existing blankets cannot supply this chain')
            for identity in m['fuzz']:
                require(actor(self.frames[-1],identity).get('harvestable') is True,'original fuzz is not harvestable')
                run_phase('fuzz_harvest',dict(pawnId=m['worker'],jobDef='Harvest',targetAId=identity),
                    lambda identity=identity:any(e.get('plant')==identity and e.get('kind')=='plant_collected' for e in edge(self,'Read')['events']),plant=identity)
            for suffix in ('a','b'):
                tree,coat=m['tree_'+suffix],m['coat_'+suffix];before=bank(self.material_snapshot(),tree)
                a,b,phase=run_phase('rub',dict(pawnId=coat,jobDef='RM_ScratchOnSweetline',targetAId=tree),lambda tree=tree,before=before:bank(self.material_snapshot(),tree)>before,tree=tree)
                phase.update(bank_before=bank(a,tree),bank_after=bank(b,tree))
                a,b,phase=run_phase('tree_harvest',dict(pawnId=m['worker'],jobDef='Harvest',targetAId=tree),lambda tree=tree:bank(self.material_snapshot(),tree)==0,plant=tree)
                phase.update(bank_before=bank(a,tree),bank_after=bank(b,tree))
            for index in range(2):
                before=self.material_snapshot();seen={e['product'] for e in edge(self,'Read')['events'] if e.get('kind')=='recipe_product'}
                start_bill(self,m['worker'],m['bench'],recipe['def'])
                self.until('native tailoring',lambda:bool([e for e in edge(self,'Read')['events'] if e.get('kind')=='recipe_product' and e.get('product') not in seen and e.get('actor')==m['worker']]))
                products=[e for e in edge(self,'Read')['events'] if e.get('kind')=='recipe_product' and e.get('product') not in seen and e.get('actor')==m['worker']]
                require(len(products)==1,'tailoring yielded ambiguous product identities');identity=products[0]['product']
                # Observe recipe completion and actual ingredient consumption,
                # not merely a newly allocated but still unplaced product.
                self.until('tailoring resource commit',lambda:counts(self.material_snapshot()).get('RM_SmotherBlanket',0)==index+1 and actor(self.frames[-1],m['worker'])['job']!='DoBill')
                after=self.material_snapshot();source['blankets'].append(identity)
                source['phases'].append(dict(kind='craft',product=identity,before=counts(before),after=counts(after)))
                checked(self,'jawa/ordered_job',pawnId=m['worker'],jobDef='HaulToCell',targetAId=identity,targetBX=m['blanket_cells'][index][0],targetBZ=m['blanket_cells'][index][1],count=1,waitTicks=0)
                self.until('separate original blanket',lambda identity=identity,index=index:actor(self.frames[-1],identity)['x']==m['blanket_cells'][index][0] and actor(self.frames[-1],identity)['z']==m['blanket_cells'][index][1] and actor(self.frames[-1],m['worker'])['job']!='HaulToCell')
            source['economy']=ECONOMY.collect(self.call,capture);economy_active=False
            record=self.finish();source['native_events']=record['edge']['events'];source['native_record']=record
            return material_provenance(source)
        finally:
            if economy_active:ECONOMY.collect(self.call,capture)
            if self.capture is not None:edge(self,'Stop');self.capture=None

    def finish(self):
        packet=edge(self,'Stop');require(packet['capture']==self.capture and packet['active'] is False,'native capture stop did not read back')
        self.capture=None
        record=dict(roles=packet['roles'],frames=copy.deepcopy(self.frames),edge=packet,actions=copy.deepcopy(self.actions),phases=copy.deepcopy(self.phases))
        validate_record(record);self.raw.append(record);return record

    def arm_regime(self,kind,name):
        self.setting('modEnabled',name!='master_off');self.setting(FEATURE[kind],name not in ('off','off_new'))
        if kind in ('stall_wait','stall_predation','ix_conceal_hunt'):
            self.setting('rippleEnabled',True)
            self.weather(self.m['normal_weather'] if name=='normal' else 'RM_Stall')
        if kind=='sleeper':
            self.setting('contactVenomEnabled',name!='damage_off',hazards=True)
            self.setting('hazardDamageMultiplier',0. if name=='zero' else 1.,hazards=True)
            self.setting('contactVenomScratchMultiplier',1.,hazards=True)

    def prepare_natural(self,kind,name,roles):
        if kind=='stall_wait':
            checked(self,'jawa/stop_job',pawnId=roles['actor'],mode='stopall')
            # Read native think-tree outcomes. No ordered Wait, Ingest or Flee.
            for _ in range(200):
                row=actor(self.frames[-1],roles['actor']);family=job_family(row['job'])
                ready=family==name if name in ('feed','flee') else family=='wander'
                if name in ('small','recovery'):ready=ready and row['job']=='Wait_Wander' and not row['moving']
                elif name not in ('feed','flee'):ready=ready and row['moving']
                if ready:return
                self.observe(30)
            raise Unmeasured('native '+name+' job precondition not obtained within6000ticks')
        if kind in ('stall_predation','ix_conceal_hunt') and name=='busy':
            checked(self,'jawa/stop_job',pawnId=roles['actor'],mode='stopall')
            for _ in range(200):
                if job_family(actor(self.frames[-1],roles['actor'])['job'])=='feed':return
                self.observe(30)
            raise Unmeasured('native feeding hunter precondition missing')

    def reload_observation(self,name):
        before=self.sample();count=len(edge(self,'Read')['events']);self.p.save(name);self.p.reload(name)
        packet=edge(self,'Read');require(packet.get('capture')==self.capture and packet.get('reloads',0)>0,'no actual saved native capture reload')
        after=packet['frame']
        # Loading can execute one native tick before the first paused read.
        require(type(after['tick']) is int and after['tick'] in (before['tick'],before['tick']+1) and after['map']==before['map'],'reload changed game clock/map')
        self.frames.append(copy.deepcopy(after))
        if after['tick']>before['tick']:
            self.phases.append(dict(name='native reload',tick_from=before['tick'],tick_to=after['tick'],limit=6000))
        return dict(actual=True,tick=before['tick'],before=before,after=after,wake_damage=[e for e in packet['events'][count:] if e.get('kind')=='damage' and e.get('wake_scope')])

    def queue_grounded_handoff(self,roles):
        before=self.sample()
        for _ in range(2):
            reply=self.call('jawa/ordered_job',pawnId=roles['actor'],jobDef='Wait',jobTag='Misc',queue=True,waitTicks=0)
            require(isinstance(reply,dict) and reply.get('accepted') is True,'actual queued Wait was not accepted')
        after=self.sample();return verify_grounded_queue(before,after,roles['actor'])

    def guarded_step(self,mode,roles,**kw):
        import loaded_map_flights as FLIGHTS
        require(self.grounded_hunt and hasattr(self.p,'hunt_until'),'bounded native-clock transport absent')
        before=edge(self,'Read');frame=self.sample()
        try:global_read=FLIGHTS.census(self)
        except FLIGHTS.Unmeasured as error:raise Unmeasured(str(error)) from error
        require(global_read['current_map']==frame['map'] and global_read['tick']==frame['tick'] and
            FLIGHTS.unsafe(global_read)==[(frame['map'],roles['actor'])],'loaded-map flyer census differs from the single original guarded hunter')
        if frame['weather']=='RM_Stall' and frame['settings']['modEnabled'] and frame['settings']['stallHuntEnabled']:
            uncontested_prey(frame,roles)
        opened=frame['tick'];receipt=self.p.hunt_until(mode,before,actor=roles['actor'],prey=kw.pop('prey',roles['prey']),limit=6000,**kw)
        self.actions.append(dict(native_grounded_run=receipt,global_flights=global_read))
        final=self.sample();require(final['tick']==receipt['tick'] and receipt['tick_from']==opened,'guarded actual clock/readback differs')
        self.phases.append(dict(name='native '+mode,tick_from=opened,tick_to=final['tick'],limit=6000))
        require(receipt['why']=='hit','native grounded predicate exceeded6000 ticks')
        return edge(self,'Read')

    def grounded_move(self,roles,identity,cell):
        row=actor(self.frames[-1],identity)
        if [row['x'],row['z']]==list(cell):return
        checked(self,'jawa/ordered_job',pawnId=identity,jobDef='Goto',targetAX=cell[0],targetAZ=cell[1],waitTicks=0)
        self.sample();self.guarded_step('arrival',roles,prey=identity)
        row=actor(self.frames[-1],identity);require([row['x'],row['z']]==list(cell),'original prey did not reach the physical prerequisite')
        checked(self,'jawa/ordered_job',pawnId=identity,jobDef='Wait',jobTag='Misc',waitTicks=0);self.sample()

    def run_hunt(self,kind,name,case):
        roles=case.get('roles');require(isinstance(roles,dict) and 'actor' in roles and 'prey' in roles,'original pre-staged native hunter variant absent')
        self.grounded_hunt=True
        try:
            self.setting('modEnabled',True);self.setting('stallHuntEnabled',False);self.setting('rippleEnabled',True);self.setting('leanEnabled',True);self.setting('leanWakesEnabled',True)
            self.weather(self.m['normal_weather']);self.begin('stall_forms_'+kind+'_'+name,roles)
            grounded_preflight(self.frames[-1],roles['actor'],roles['prey']);self.queue_grounded_handoff(roles)
            # The full path corridor is an independently censused physical
            # prerequisite. No wall, cover, pawn or replacement is made here.
            rect=case['safety_rect'];near=checked(self,'jawa/list_things',group='AlwaysFlee',includePawns=True,rect=','.join(map(str,rect)),limit=100000)
            require(near.get('isCompleteList') is True and not [r for r in near.get('things',[]) if r.get('id') not in set(roles.values())],'native AlwaysFlee interference in grounded corridor')
            destination=case['outside_cell'] if name=='unreachable' else case['lee_cell'] if name=='lee' else case['covered_cell'] if name in ('hidden','covered_still','covered_moving') else case['no_wall_cell'] if name=='no_wall' else case['bare_cell']
            self.grounded_move(roles,roles['free_prey'],destination)
            self.guarded_step('ripple',roles)
            wind_pair=None
            if name in ('lee','no_wall'):
                checked(self,'jawa/ordered_job',pawnId=roles['prey'],jobDef='Goto',targetAX=case['wind_targets'][name][0],targetAZ=case['wind_targets'][name][1],waitTicks=0)
                packet=self.guarded_step('ripple',roles)
                witnesses=[e for e in packet['events'] if e.get('kind')=='native_ripple_tick' and e.get('prey')==roles['prey'] and e['tick']==self.frames[-1]['tick']]
                require(witnesses,'actual normal-wind Ripple edge absent');wind_pair=copy.deepcopy(witnesses[-1]);wind_pair['source']='native_ripple_tick'
                require(wind_pair['moving'] and wind_pair['cover'] and wind_pair['lee'] is (name=='lee') and wind_pair['hidden'] is (name!='lee'),'normal-wind motion/lee prerequisite absent')
                self.guarded_step('arrival',roles);self.grounded_move(roles,roles['prey'],destination)
            if name=='busy':
                tick=self.frames[-1]['tick'];self.guarded_step('clock',roles,target_tick=(tick//500+1)*500-1)
                checked(self,'jawa/pawn_need',pawn=roles['actor'],action='need',need='Food',level=.5)
                checked(self,'jawa/ordered_job',pawnId=roles['actor'],jobDef='Ingest',targetAId=case['food'],count=1,waitTicks=0)
                self.sample();self.queue_grounded_handoff(roles)
                require(actor(self.frames[-1],roles['actor'])['job']=='Ingest','real native feeding job absent')
            self.arm_regime(kind,name);self.sample()
            if name in ('covered_moving','lee'):
                # Start motion61 ticks before a native500 pass, leaving a
                # real60-tick Ripple opportunity before acquisition.
                tick=self.frames[-1]['tick'];target=((tick+61)//500+1)*500-61
                self.guarded_step('clock',roles,target_tick=target)
                cell=case['wind_targets']['lee' if name=='lee' else 'covered_moving']
                checked(self,'jawa/ordered_job',pawnId=roles['prey'],jobDef='Goto',targetAX=cell[0],targetAZ=cell[1],waitTicks=0);self.sample()
            setup=list(self.frames);self.frames=[self.frames[-1]];self.phases=[]
            initial=edge(self,'Read');self.guarded_step('pass',roles)
            packet=edge(self,'Read');positive=name in ('visible','bare','covered_moving','lee')
            if positive:
                current=actor(self.frames[-1],roles['actor'])
                if packet['hunt_attempts']==initial['hunt_attempts']+1 and current['job']=='PredatorHunt' and current['target']==roles['prey'] and not current['forced']:
                    queued=current['queued'];require(len(queued)>=2 and all(q['job']=='Wait' and q['forced'] for q in queued),'native acquisition lost grounded handoff')
                    self.guarded_step('attack',roles)
                # Wrong/missing acquisition and excluded attempts are measured
                # faults: retain the native events for the checker to refuse.
                # Never turn a observed gameplay failure into a missing arm.
            record=self.finish();record.update(setup_frames=setup,wind_pair=wind_pair)
            return record
        finally:
            self.grounded_hunt=False
            if self.capture is not None:
                try:edge(self,'Stop')
                except Unmeasured:pass
                finally:self.capture=None

    def run_arm(self,kind,name,case):
        if kind in ('stall_predation','ix_conceal_hunt'):return self.run_hunt(kind,name,case)
        require(name!='airborne','airborne negative requires original owner-attended observations; this driver never stages or advances flight')
        self.arm_regime(kind,name);roles=case['roles'];self.begin('stall_forms_'+kind+'_'+name,roles)
        self.prepare_natural(kind,name,roles)
        if kind=='stall_wait' and name=='recovery':
            require(actor(self.frames[-1],roles['actor'])['job']=='Wait_Wander','recovery lacks an actual stalled wait')
            self.weather(self.m['normal_weather'])
            self.until('natural recovery from Stall',lambda:actor(self.frames[-1],roles['actor'])['job']=='GotoWander' and actor(self.frames[-1],roles['actor'])['moving'])
        # Precondition frames stay in raw receipts; the deciding window begins
        # at the real native job, not before its successful setup.
        setup=list(self.frames);self.frames=[self.frames[-1]];self.phases=[]
        if kind=='sleeper':
            if name!='no_traffic':
                # A real controlled visit, not a direct Wake/Sweep call.
                checked(self,'jawa/ordered_job',pawnId=roles['actor'],jobDef='Goto',targetAX=case['traffic_cell'][0],targetAZ=case['traffic_cell'][1],waitTicks=0)
            self.observe(PERIOD[kind]);reload=self.reload_observation('RM_StallForms_'+kind+'_'+name)
            self.observe(30);post=edge(self,'Read');reload['wake_damage'] += [e for e in post['events'] if e.get('kind')=='damage' and e.get('wake_scope') and e['tick']>reload['after']['tick']]
            reload['after']=copy.deepcopy(self.frames[-1])
            record=self.finish();record.update(reload=reload,sleeper_properties=case['sleeper_properties'],victims_before=case['victims_before'],
                traffic_observed=any(e.get('disturber')==roles['actor'] for e in events(record,'wake')) or any(math.hypot(actor(f,roles['actor'])['x']-case['stand_cell'][0],actor(f,roles['actor'])['z']-case['stand_cell'][1])<=case['sleeper_properties']['wake_radius'] for f in record['frames']))
        elif kind=='smother_claim':record=self.run_claim(name,case)
        else:
            self.observe(PERIOD[kind]);record=self.finish()
            if 'precondition_pair' in case:record['precondition_pair']=case['precondition_pair']
        record['setup_frames']=setup;return record

    def run_claim(self,name,case):
        roles=case['roles'];policy=self.frames[-1]['claim_policy'];days=policy['max_days'] if name=='upper' else case['days_read'] if name=='tuning' else policy['min_days']
        self.setting('smotherDays',days);self.setting('ProofClockScale',policy['pass_interval']/(days*60000.),clock=True)
        before=self.sample();self.frames=[before];self.phases=[];blankets=case['blankets'];require(len(set(blankets))==2,'two original actually crafted blankets required')
        require(all(actor(before,identity)['count']==1 for identity in blankets),'original blankets are not distinct one-item products')
        invalid=None;craft_attempt=None;craft_inputs=None;interrupted=False;duplicate=False
        if name in ('invalid','overflow'):
            start=before['tick'] if name=='invalid' else 2147483647-10
            duration=-1 if name=='invalid' else policy['min_days']*60000
            scheduled=1 if name=='invalid' else duration
            for field,value in [('smotherStartTick',start),('smotherDurationTicks',duration),('smotherScheduledTicks',scheduled),('smotherDueTick',start+scheduled)]:
                checked(self,'jawa/comp_set',thing=roles['stand'],comp='RM_CompSmotherable',member=field,value=str(value))
            planted=actor(self.sample(),roles['stand'])['claim']
            require(planted['smothered'] and not planted['valid'],'planted malformed native claim did not read back as invalid')
            invalid=dict(field='duration' if name=='invalid' else 'due',value=planted['duration' if name=='invalid' else 'due'],before=copy.deepcopy(planted),inspect=planted['inspect'])
        request=dict(pawnId=roles['actor'],jobDef='RM_SmotherVenomvine',targetAId=roles['stand'],targetBId=blankets[0],count=1,waitTicks=0)
        if name=='insufficient':
            counts=before['resource_inputs'];craft_inputs=dict(fiber=counts['RM_FuzzFiber'],felt=counts['RM_SweetlineWool'])
            require(craft_inputs['fiber']<case['material_provenance']['recipe_fiber'] or craft_inputs['felt']<case['material_provenance']['recipe_felt'],'loaded map still has enough actual ingredients; insufficient arm precondition absent')
            checked(self,'jawa/bill_add',giverId=self.m['bench'],recipe='RM_Make_SmotherBlanket',repeatMode='repeatcount',repeatCount=1,storeMode='dropfloor')
            craft_attempt=self.call('jawa/do_bill_now',pawnId=roles['actor'],billGiverId=self.m['bench'],workGiverDef='DoBillsWorktable',waitTicks=0)
            require(isinstance(craft_attempt,dict) and craft_attempt.get('success') is False,'third tailoring order did not expose the real exhausted ingredients')
            attempt=None
        else:
            attempt=self.call('jawa/ordered_job',**request)
            require(isinstance(attempt,dict) and (attempt.get('success') is True or (name in ('off_new','master_off','invalid','overflow') and attempt.get('accepted') is True)),'native smother order was not accepted')
        if name in ('interrupted','retry'):
            self.until('real in-progress smother labor',lambda:actor(self.frames[-1],roles['actor'])['job']=='RM_SmotherVenomvine' and (actor(self.frames[-1],roles['actor']).get('toil_left') or 0)>0)
            require(not actor(self.frames[-1],roles['stand'])['claim']['smothered'],'interruption was already after consumption')
            checked(self,'jawa/stop_job',pawnId=roles['actor'],mode='stopall');interrupted=True
            if name=='retry':checked(self,'jawa/ordered_job',**request)
        expected=name not in ('interrupted','off_new','master_off','invalid','overflow','insufficient')
        if expected:
            self.until('completed production smother',lambda:actor(self.frames[-1],roles['stand'])['claim']['valid'])
            if name=='duplicate':
                duplicate_reply=self.call('jawa/ordered_job',**dict(request,targetBId=blankets[1]));require(isinstance(duplicate_reply,dict) and (duplicate_reply.get('success') is True or duplicate_reply.get('accepted') is True),'native duplicate order was not attempted');duplicate=True
        else:self.observe(1500)
        reload=self.reload_observation('RM_StallForms_claim_'+name)
        tuning_after=policy['min_days'] if days!=policy['min_days'] else policy['max_days'];self.setting('smotherDays',tuning_after)
        if name=='held_due':self.setting('smotherCraftEnabled',False)
        self.observe(6000)
        held=list(edge(self,'Read')['events']);due=len([e for e in held if e.get('kind')=='claim_payout' and e.get('stand')==roles['stand']])
        if name=='held_due':self.setting('smotherCraftEnabled',True);self.observe(2500)
        reenabled=list(edge(self,'Read')['events']);reenable=len([e for e in reenabled if e.get('kind')=='claim_payout' and e.get('stand')==roles['stand']])-due
        self.observe(2500);record=self.finish()
        if invalid:invalid['after']=actor(record['frames'][-1],roles['stand'])['claim']
        now={row['id']:row for row in record['edge']['frame']['objects']}
        consumed=[identity for identity in blankets if not now.get(identity,{}).get('present')]
        record.update(reload=reload,blankets=blankets,consumed_blankets=consumed,material_provenance=case['material_provenance'],
            material_sufficient=name!='insufficient' and case['material_sufficient_read'],tuning_after=tuning_after,craft_attempt=craft_attempt,craft_inputs=craft_inputs,invalid_raw=invalid,
            interrupted_before_consume=name=='interrupted' and interrupted and not consumed and attempt.get('success') is True,
            duplicate_attempted=duplicate,due_enabled=name!='held_due',due_payouts=due,reenable_payouts=reenable,
            repeat_payouts=len(events(record,'claim_payout'))-due-reenable)
        return record

    def run(self,kind):
        require(kind in CHECK.ARMS and set(self.m.get('cases',{}).get(kind,{}))==set(CHECK.ARMS[kind]),'complete original-ID case manifest required')
        baseline='RM_StallForms_'+kind+'_baseline';rows=[];raw=[];missing=[];materials=None
        try:
            identity=loaded_identity(self,self.m,edge(self,'Read')['frame'])
            if kind=='smother_claim':
                proof=self.prepare_materials();materials=proof['source']
                # This entry owns production. It cannot accept caller-provided
                # harvest/tailoring labels or two pre-spawned blankets.
                for case in self.m['cases'][kind].values():
                    case.update(material_provenance={k:v for k,v in proof.items() if k!='source'},blankets=list(materials['blankets']),
                        material_sufficient_read=True,days_read=proof['default_days_read'])
                    case['roles'].update({'blanket_'+str(i):identity for i,identity in enumerate(case['blankets'])})
            self.p.save(baseline)
            for index,name in enumerate(CHECK.ARMS[kind]):
                if index:self.p.reload(baseline)
                self.actions=[]
                try:
                    record=self.run_arm(kind,name,self.m['cases'][kind][name]);raw.append(record);rows.append(normalize(kind,name,record))
                except (Unmeasured,KeyError,TypeError,ValueError) as error:
                    missing.append(dict(arm=name,why=str(error),command='bridge: src/RimMandrake/LeaningScrub/validation.py scene_'+kind))
                finally:
                    if self.capture is not None:
                        try:edge(self,'Stop')
                        finally:self.capture=None
            identity_after=loaded_identity(self,self.m,edge(self,'Read')['frame']);require_same_identity(identity,identity_after)
            bad=collection_offences(kind,rows);failed=any('UNMEASURED' not in error and not error.startswith('unreadable:') for error in bad)
            return dict(kind=kind,scene=CHECK.SCENES[kind],identity=identity,identity_after=identity_after,materials=materials,observations=rows,raw=raw,missing=missing,
                checks=bad,outcome='FAIL' if failed else 'UNMEASURED',worst=len(bad),limit=0,cases=len(rows),
                why='; '.join(bad) if failed else 'fresh sealed live look required; original temporal captures are retained',
                commands=judge_commands(kind,self.m.get('published_sha'),self.m.get('game')))
        finally:self.restore_settings()

    def restore_settings(self):
        for (typename,field),value in self.touched.items():
            checked(self,'jawa/mod_settings_field',typeName=typename,action='set',field=field,value=str(value))
            actual=checked(self,'jawa/mod_settings_field',typeName=typename,action='get',field=field).get('value')
            require(setting_true(actual)==setting_true(value) if str(value).lower() in ('true','false') else same_setting(actual,value),'prior actual setting did not restore: '+field)
        self.touched.clear()


def judge_commands(kind,sha=None,game=None):
    scene=CHECK.SCENES[kind];sha=sha or '<published-sha>';game=game or '<held-game>'
    return [f'python3 src/RimMandrake/rimflow/judge_beside.py capture LeaningScrub --sha {sha} --scene {scene} --state {state} --game {game}' for state in STATES]+[
        f'python3 src/RimMandrake/rimflow/judge_beside.py look LeaningScrub live_game --sha {sha} --scene {scene} --game {game}'+' --restage "<the command that staged this scene>"']


def write_record(directory,result):
    directory=Path(directory).resolve();directory.mkdir(parents=True,exist_ok=True)
    stem=result['kind'];paths={}
    for suffix,value in [('observations',result['observations']),('raw',result['raw']),('collection',result)]:
        path=directory/(stem+'.'+suffix+'.json');path.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n');paths[suffix]=str(path)
    return paths


def seal_collection(collection,look_id):
    """Export a packet only for the already sealed, matching live decision."""
    import sys
    root=Path(__file__).resolve().parents[3]
    if str(root/'src/RimMandrake/rimflow') not in sys.path:sys.path.insert(0,str(root/'src/RimMandrake/rimflow'))
    import judge_beside as J
    path=Path(collection).resolve();result=json.loads(path.read_text());kind=result['kind'];identity=result['identity']
    require(kind in CHECK.ARMS and not result['missing'] and not CHECK.offences(kind,result['observations']),'incomplete or failing native collection cannot be sealed')
    matches=[row for row in J.read_sealed_verdicts(str(root),'LeaningScrub') if J.valid_seal(row) and row.get('look_id')==look_id and row.get('kind')=='live_game' and row.get('scene')==CHECK.SCENES[kind] and J.picture_look_valid(row,identity['build'],identity['mod_list_hash'])]
    require(len(matches)==1,'unique matching sealed live look absent')
    observation=path.with_name(kind+'.observations.json')
    require(observation.is_file() and json.loads(observation.read_text())==result['observations'],'original normalized observation file missing or changed')
    packet=dict(scene=CHECK.SCENES[kind],build=identity['build'],mod_list_hash=identity['mod_list_hash'],look_id=look_id,
        scene_fp=matches[0]['scene_fp'],observations=observation.name,sha256=hashlib.sha256(observation.read_bytes()).hexdigest())
    require(CHECK.sealed_look(kind,packet),'sealed look does not pass the exact locked bar scope')
    output=path.with_name(kind+'.packet.json');output.write_text(json.dumps(packet,sort_keys=True,indent=2)+'\n')
    return str(output)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['seal']);parser.add_argument('--collection',required=True);parser.add_argument('--look-id',required=True)
    args=parser.parse_args();print(seal_collection(args.collection,args.look_id))
