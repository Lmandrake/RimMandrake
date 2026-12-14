"""Saved native vine rooms. No positive proof helper or read-time cast creation."""
import math
import hashlib
import contextlib
import copy
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
import check_vines as CHECK
from home_workload_range import Port as BasePort
from home_routes_range import _ids

SIZE=(224,224)
DISTURBS=['weather','wind','time','fire']
INTERFERERS=['hostile','downed','error']
READS_NEEDS=True
BASE_BARS=('vine_hazard','vine_contact')
BARS=BASE_BARS+('dripping','dripping_harvest','twitcher','hollow','hollow_passage','crown','crown_mob','rearing','hoard','quench','sworn','shedding','strangler','weeper','lure')
FORM_EDGE='RimMandrake.LeaningScrub.RM_VineFormsObservation'
PROGRESS_EDGE='RimMandrake.LeaningScrub.RM_NativeProgressScope'
EDGE='RimMandrake.LeaningScrub.RM_VineRoomsObservation'
HAZARDS='RimMandrake.EnvironmentalHazards.RM_EnvironmentalHazardsSettings'
SPECIAL=dict(twitcherLashEnabled=False,sleeperEnabled=False,rearingEnabled=False,
    crownMobEnabled=False,stranglerEnabled=False,weeperEnabled=False,lureEnabled=False,
    venomvineCreepEnabled=False,walkingEnabled=False,sheddingEnabled=False)


class Unmeasured(RuntimeError):pass


def need(ok,why):
    if not ok:raise Unmeasured(why)


def numeric(value):return type(value) in (int,float) and math.isfinite(value)


def decay_factor(age,lifetime,scan):
    need(type(scan) is int and 0<scan<6000 and numeric(age) and numeric(lifetime) and 0<=age<lifetime,'actual native filth age/lifetime/cell-scan budget unread')
    # Crossing at the phase's final tick is insufficient: its physical cell
    # still needs the real scheduler visit. Reserve the full measured scan.
    return max(1.,(lifetime-age)/(6000-scan)+1.)


def hungry_level(native,opportunities):
    """Negative input derived from actual need loss; awards no nutrition."""
    need(type(opportunities) is int and opportunities>0,'finite native Lure opportunity count missing')
    maximum,threshold,loss=(native.get(k) for k in ('food_max','food_eat_threshold','food_max_fall'))
    need(all(numeric(v) for v in (maximum,threshold,loss)) and maximum>0 and 0<threshold<=1 and loss>=0,'native hunger profile unread')
    # Native Plant Long=2000ticks; Food.NeedInterval=150. Midpoint between
    # empty and native want-eat threshold supplies a measured safety margin.
    level=threshold/2+loss/maximum*(opportunities*2000+150)
    need(0<level<threshold,'native herbivore cannot keep a hungry non-starving input throughout the declared emission phases')
    return level


def band(body,free,block,enabled):
    need(numeric(body) and body>0,'native body size unread')
    if not enabled or block is None:return 'free'
    need(numeric(free) and numeric(block) and 0<=free<=block,'loaded native thresholds unread')
    return 'blocked' if body>block else 'thread' if body>free else 'free'


def contact_faults(row):
    """Read original native events/health, using loaded effective properties."""
    need(isinstance(row,dict),'native contact row absent')
    required='form plant pawn body growth properties settings before after tick_from tick_to opportunities hits'.split()
    need(all(k in row for k in required),'native contact channels missing')
    p,s,b,a=(row[k] for k in ('properties','settings','before','after'))
    need(all(isinstance(v,dict) for v in (p,s,b,a)),'native contact subchannels unread')
    need(all(k in p for k in ('free','block','min_growth','damage','path')) and p['path'] in ('shared','marked','none'),'loaded effective contact properties missing')
    need(p['path']=='none' or all(numeric(p[k]) and p[k]>=0 for k in ('min_growth','damage')),'loaded native growth/damage properties unread')
    need(all(type(s.get(k)) is bool for k in ('contact','passability','lethal')) and numeric(s.get('multiplier')) and s['multiplier']>=0,'actual contact switches unread')
    need(all(numeric(row[k]) for k in ('body','growth')) and row['body']>0 and 0<=row['growth']<=1,'actual native body/growth unread')
    need(all(k in v for v in (b,a) for k in ('id','grounded','immune','injury','venom','dead')),'original health channels absent')
    need(all(numeric(v[k]) and v[k]>=0 for v in (b,a) for k in ('injury','venom')),'original health numbers unread')
    need(isinstance(row['hits'],list),'original damage stream unread')
    bad=[]
    if b['id']!=row['pawn'] or a['id']!=row['pawn']:bad.append('native contact actor was replaced')
    if b['grounded'] is not True or a['grounded'] is not True:bad.append('native contact would exercise flight')
    if b['dead'] is not False or a['dead'] is not False:bad.append('original contact resident died')
    start,end=row['tick_from'],row['tick_to']
    if not(type(start) is int and type(end) is int and 0<=start<end<=2147483647 and end-start<=6000):bad.append('native contact phase unbounded or unread')
    if type(row['opportunities']) is not int or row['opportunities']<=0:bad.append('no native contact opportunity was observed')
    active=p['path']!='none' and s['contact'] and not b['immune'] and row['growth']>=p['min_growth'] and s['multiplier']>0
    if active:
        if not row['hits']:bad.append('native contact caused no attributed scratch')
        for hit in row['hits']:
            need(isinstance(hit,dict) and all(k in hit for k in ('tick','source','target','amount','requested','damage_def')),'native damage event unread')
            if (hit['source']!=row['plant'] or hit['target']!=row['pawn'] or hit['damage_def']!='RM_VenomvineScratch'
                    or type(hit['tick']) is not int or not start<hit['tick']<=end):bad.append('scratch source, target or tick differs from native contact')
            if not(numeric(hit['requested']) and math.isclose(hit['requested'],p['damage']*s['multiplier'],rel_tol=1e-6,abs_tol=1e-6)):
                bad.append('native requested scratch differs from loaded damage and switch')
        if not a['injury']>b['injury']:bad.append('attributed scratch has no original wound increase')
        if not a['venom']>b['venom']:bad.append('attributed scratch has no original venom increase')
    elif row['hits'] or a['injury']!=b['injury'] or a['venom']!=b['venom']:
        bad.append('excluded native contact caused damage or venom')
    return bad


def traversal_faults(row):
    need(isinstance(row,dict) and all(k in row for k in ('pawn','body','cell','properties','baseline','observed')),'native traversal channels missing')
    p=row['properties'];need(isinstance(p,dict) and 'free' in p and 'block' in p,'loaded physical properties unread')
    expected=band(row['body'],p['free'],p['block'],True);bad=[]
    for key in ('baseline','observed'):
        r=row[key]
        need(isinstance(r,dict) and all(k in r for k in ('pawn','body','path','arrival')),'native traversal branch unread')
        need(isinstance(r['path'],list) and r['path'] and all(isinstance(c,list) and len(c)==2 and all(type(v) is int for v in c) for c in r['path']),'native traversal cell stream unread')
        need(r['arrival'] is None or type(r['arrival']) is int and 0<r['arrival']<=6000,'native traversal arrival outside phase')
        if r['pawn']!=row['pawn'] or r['body']!=row['body']:bad.append(key+': traversal replaced original body or pawn')
    base,actual=row['baseline'],row['observed']
    if base['arrival'] is None or row['cell'] not in base['path']:bad.append('matched passability-off control did not traverse the actual stand')
    if expected=='blocked':
        if actual['arrival'] is not None or row['cell'] in actual['path']:bad.append('blocked native body crossed the stand')
    else:
        if actual['arrival'] is None or row['cell'] not in actual['path']:bad.append('eligible native body did not traverse the stand')
        elif base['arrival'] is not None and (actual['arrival']<base['arrival'] or expected=='thread' and actual['arrival']<=base['arrival']):
            bad.append('native threading has no additional matched travel time')
    return bad


def lash_faults(row):
    """Original successful strikes, the frozen recovery and saved state."""
    need(isinstance(row,dict) and all(k in row for k in ('plant','actor','before','spent','saved','loaded','ready','recovered','packet')),'native lash timeline missing')
    packet=row['packet'];bad=[]
    if packet.get('complete') is not True:bad.append('native lash recorder incomplete')
    frames=[row[k] for k in ('before','spent','loaded','ready','recovered')]
    if row['saved']['tick']!=row['loaded']['tick'] or row['saved']['map']!=row['loaded']['map']:bad.append('reload changed original saved clock/map')
    need(all(type(f.get('tick')) is int and type(f.get('map')) is int for f in frames),'native lash clock/map unread')
    if any(f['map']!=frames[0]['map'] for f in frames):bad.append('native lash map changed')
    if any(b['tick']<a['tick'] for a,b in zip(frames,frames[1:])):bad.append('native lash chronology reversed')
    states=[one(f,'plants',row['plant'])['state']['lash'] for f in frames]
    for frame,state in zip(frames,states):
        original=one(frame,'things',row['actor'])
        if original.get('present') is not True or original.get('dead') is not False or original.get('downed') is not False:bad.append('original lash actor ceased to be a living sentinel')
        if one(frame,'plants',row['plant'])['state'].get('active_pose') is not state['poised']:bad.append('native ready/spent pose data disagrees with saved lash state')
    if states[0]['poised'] is not True:bad.append('original stand was not ready')
    if states[1]['poised'] is not False or not states[1]['ready']>frames[1]['tick']:bad.append('lash did not enter its actual spent clock')
    if states[2]['ready']!=states[1]['ready'] or states[2]['poised'] is not False:bad.append('reload changed frozen lash recovery')
    if frames[3]['tick']<states[1]['ready'] or states[3]['poised'] is not True:bad.append('native recovery not reached')
    if states[4]['poised'] is not False or states[4]['ready']<=frames[4]['tick']:bad.append('recovered stand did not spend another lash')
    strikes=[e for e in packet.get('events',[]) if e.get('kind')=='native_lash' and e.get('struck') is True and e.get('plant')==row['plant']]
    if len(strikes)!=2:bad.append('expected two actual original-stand lashes')
    if not any(e.get('kind')=='native_lash_tick' for e in packet.get('events',[])):bad.append('UNMEASURED no native lash opportunity')
    for event in strikes:
        if event.get('natural') is not True or event.get('victim')!=row['actor']:bad.append('lash not attributed to natural original actor/stand')
    if len(strikes)==2:
        if not frames[0]['tick']<strikes[0]['tick']<=frames[1]['tick'] or not states[1]['ready']<=strikes[1]['tick']<=frames[4]['tick']:bad.append('stand struck while spent or outside original phase')
        if strikes[0]['ready_after']!=states[1]['ready'] or strikes[1]['ready_before']!=states[1]['ready']:bad.append('native strike/recovery edges disagree')
    return bad


def strangler_faults(row):
    """Selected original target, real LongTick damage and persisted trim state."""
    keys='plant worker mode candidates before wrapped saved loaded again packet'.split()
    need(isinstance(row,dict) and all(k in row for k in keys),'native Strangler timeline absent')
    need(row['mode'] in ('active','trim_off','off','young','unwrappable'),'native Strangler regime unread')
    packet=row['packet'];need(isinstance(packet,dict) and isinstance(packet.get('events'),list),'native Strangler event stream absent')
    bad=[]
    if packet.get('complete') is not True:bad.append('native Strangler recording incomplete')
    fs=[row[k] for k in ('before','wrapped','loaded','again')]
    need(all(type(f.get('map')) is int and type(f.get('tick')) is int for f in fs),'native Strangler clock/map unread')
    if any(f['map']!=fs[0]['map'] for f in fs) or any(a['tick']>b['tick'] for a,b in zip(fs,fs[1:])):bad.append('native Strangler map/chronology differs')
    if row['saved']['tick']!=row['loaded']['tick'] or row['saved']['map']!=row['loaded']['map']:bad.append('native Strangler saved clock/map differs')
    ps=[one(f,'plants',row['plant']) for f in fs];states=[p['state']['strangler'] for p in ps]
    for f in fs:
        worker=one(f,'things',row['worker'])
        if worker.get('present') is not True or worker.get('dead') is not False or worker.get('downed') is not False:bad.append('original Strangler worker ceased to be a living sentinel')
    if states[1]!=states[2] or ps[1]['cut']!=ps[2]['cut']:bad.append('reload changed original Strangler target/wrap/trim')
    longs=[e for e in packet['events'] if e.get('kind')=='native_strangler_long' and e.get('plant')==row['plant']]
    if not longs or any(e.get('natural') is not True for e in longs):bad.append('no complete natural original Strangler LongTick opportunity')
    hits=[e for e in packet['events'] if e.get('kind')=='damage' and e.get('source')==row['plant']]
    active=row['mode'] in ('active','trim_off')
    if active:
        target=states[1]['target']
        if target not in row['candidates'] or target!=states[2]['target'] or target!=states[3]['target']:bad.append('Strangler did not retain an original adjacent target')
        if not states[0]['wrap']<states[1]['wrap']<states[3]['wrap']<=1:bad.append('native Strangler wrap did not progress twice')
        if len(longs)<2:bad.append('native Strangler second opportunity missing')
        if target in row['candidates']:
            objects=[one(f,'things',target) for f in fs]
            if any(t.get('compressible') is not False for t in objects):bad.append('Strangler target lacks saved original identity')
            if not objects[0]['hp']>objects[1]['hp']>objects[3]['hp']:bad.append('original selected target lacks native damage')
        if not hits:bad.append('no original Strangler-attributed damage')
        for e in hits:
            if e.get('target')!=target or e.get('damage_def')!='Blunt' or not numeric(e.get('amount')) or e['amount']<=0:bad.append('Strangler damage attribution differs')
            if not any(l.get('tick')==e.get('tick') for l in longs):bad.append('damage did not occur at natural Strangler opportunity')
        for l in longs:
            after=l.get('after',{}).get('strangler',{})
            if after.get('target')==target and after.get('wrap',0)>0 and not any(e.get('tick')==l.get('tick') and e.get('target')==target for e in hits):bad.append('natural wrapping step lacks selected-target damage')
        expected=row['mode']=='active'
        if any(p.get('cut') is not expected or p['state']['strangler'].get('trim_called') is not expected for p in ps[1:]):bad.append('native auto-trim switch/designation differs')
    else:
        if hits or any(s['wrap']!=states[0]['wrap'] or s['target']!=states[0]['target'] for s in states[1:]):bad.append('excluded native Strangler wrapped or damaged')
    return bad


def rearing_faults(row):
    need(isinstance(row,dict) and all(k in row for k in ('plant','actor','mode','before','raised','saved','loaded','revealed','settled','packet')),'native Rearing timeline absent')
    mode=row['mode'];need(mode in ('normal','stall','gale','off','young','small'),'native Rearing regime unread')
    packet=row['packet'];need(isinstance(packet,dict) and isinstance(packet.get('events'),list),'native Rearing events absent')
    fs=[row[k] for k in ('before','raised','loaded','revealed','settled')];bad=[]
    need(all(type(f.get('tick')) is int and type(f.get('map')) is int for f in fs),'native Rearing clock/map unread')
    if packet.get('complete') is not True:bad.append('native Rearing capture incomplete')
    if any(f['map']!=fs[0]['map'] for f in fs) or any(a['tick']>b['tick'] for a,b in zip(fs,fs[1:])):bad.append('native Rearing map/chronology differs')
    weather='RM_Stall' if mode=='stall' else 'RM_Gale' if mode=='gale' else 'Clear'
    if any(f.get('weather')!=weather for f in fs):bad.append('native Rearing weather did not match its actual arm')
    ps=[one(f,'plants',row['plant']) for f in fs];states=[p['state']['rear'] for p in ps]
    actors=[one(f,'things',row['actor']) for f in fs]
    for actor in actors:
        if actor.get('present') is not True or actor.get('dead') is not False or actor.get('downed') is not False:bad.append('original Rearing actor ceased to be a living sentinel')
    if row['saved']['tick']!=row['loaded']['tick'] or row['saved']['map']!=row['loaded']['map'] or states[1]!=states[2]:bad.append('reload changed frozen Rearing state')
    if any(p['state'].get('active_pose') is not s['active'] for p,s in zip(ps,states)):bad.append('actual Rearing pose disagrees with saved active state')
    events=packet['events'];rears=[e for e in events if e.get('kind')=='native_rear' and e.get('plant')==row['plant']]
    reveals=[e for e in events if e.get('kind')=='native_rearing_reveal' and e.get('plant')==row['plant'] and e.get('actor')==row['actor']]
    messages=[e for e in events if e.get('kind')=='native_rearing_message' and e.get('text','').startswith('A rearing venomvine has stood up:') and e.get('accepted') is True]
    if not any(e.get('kind')=='native_vine_forms_tick' for e in events):bad.append('native Rearing opportunity missing')
    if mode in ('off','young','small'):
        if rears or reveals or messages or any(s['active'] for s in states):bad.append('excluded native Rearing triggered')
        return bad
    if actors[0].get('hidden') is not True or actors[0].get('can_alert') is not True:bad.append('native concealed alert-eligible input missing')
    if states[0]['active'] is not False or states[1]['active'] is not True or states[4]['active'] is not False:bad.append('native Rearing did not raise and settle')
    if fs[4]['tick']<states[4]['until']:bad.append('Rearing settled before its actual scheduled duration')
    duration=250 if mode=='stall' else 125 # Native .05hour minimum*2500, Stall x2.
    if not rears or any(e.get('natural') is not True or e.get('accepted') is not True or e.get('ticks')!=duration for e in rears):bad.append('actual native Rearing acceptance/duration differs from matched weather')
    if rears and rears[0].get('until_after')!=states[1]['until']:bad.append('native raised clock does not match actual Rear event')
    if not any(e.get('natural') is True and e.get('hidden_before') is True and e.get('visible_after')==e.get('tick') and e.get('visible_before')!=e.get('visible_after') for e in reveals):bad.append('no original hidden actor was revealed by native Rearing')
    if actors[3].get('hidden') is not False:bad.append('original actor remained hidden after actual reveal interval')
    if mode=='gale':
        if messages:bad.append('Gale did not mask actual Rearing alert')
    elif not any(e.get('natural') is True and e.get('message_def')=='NeutralEvent' for e in messages):bad.append('native eligible Rearing alert missing')
    return bad


def hoard_faults(row):
    need(isinstance(row,dict) and all(k in row for k in ('plant','worker','corpse','loose','gear','mode','before','seen','saved','loaded','held','released','packet')),'native Hoard timeline absent')
    mode=row['mode'];need(mode in ('active','gear_off','off','young'),'native Hoard regime unread')
    fs=[row[k] for k in ('before','seen','loaded','held','released')];bad=[]
    need(all(type(f.get('tick')) is int and type(f.get('map')) is int for f in fs),'native Hoard clocks unread')
    events=row['packet'].get('events');need(isinstance(events,list),'native Hoard events absent')
    if row['packet'].get('complete') is not True:bad.append('native Hoard stream incomplete')
    if any(f['map']!=fs[0]['map'] for f in fs) or any(a['tick']>b['tick'] for a,b in zip(fs,fs[1:])):bad.append('native Hoard map/chronology differs')
    plants=[one(f,'plants',row['plant']) for f in fs[:4]]
    resources=[p['hoard_resources'] for p in plants]
    if row['saved']['tick']!=row['loaded']['tick'] or row['saved']['map']!=row['loaded']['map'] or resources[1]!=resources[2]:bad.append('reload changed native held items or first-seen clocks')
    originals=[row['loose']]+row['gear'];need(len(originals)==len(set(originals)) and len(row['gear'])==2,'original loose/gear manifest incomplete')
    corpses=[one(f,'things',row['corpse']) for f in fs]
    for f,corpse in zip(fs,corpses):
        worker=one(f,'things',row['worker'])
        if worker.get('present') is not True or worker.get('dead') is not False or worker.get('downed') is not False:bad.append('original Hoard worker ceased to be a living sentinel')
        if corpse.get('spawned') is not True or corpse.get('present') is not True or corpse.get('at')!=corpses[0]['at'] or corpse.get('corpse_pawn')!=corpses[0]['corpse_pawn']:bad.append('original corpse did not stay outside the Hoard')
        for identity in originals:
            original=one(f,'things',identity)
            if original.get('present') is not True or original.get('compressible') is not False or original.get('count')!=1:bad.append('original unique Hoard input lost or identity changed')
    if set(corpses[0]['equipment']+corpses[0]['apparel'])!=set(row['gear']):bad.append('actual corpse did not initially hold its original gear')
    sweeps=[e for e in events if e.get('kind')=='native_hoard' and e.get('plant')==row['plant']]
    if mode in ('off','young'):
        if mode=='young' and not any(e.get('natural') is True for e in sweeps):bad.append('no natural young Hoard opportunity')
        if mode=='off' and not any(e.get('kind')=='native_vine_forms_tick' for e in events):bad.append('no native disabled Hoard opportunity')
        if any(r['held'] or r['clocks'] for r in resources):bad.append('excluded Hoard collected or started clocks')
        if any(set(c['equipment']+c['apparel'])!=set(row['gear']) for c in corpses):bad.append('excluded Hoard removed corpse gear')
        return bad
    if len(sweeps)<2 or any(e.get('natural') is not True or e.get('grow_in')!=125 for e in sweeps):bad.append('Hoard clocks were not driven by actual scheduled sweeps')
    expected=set([row['loose']]+(row['gear'] if mode=='active' else []))
    seen={v['id']:v['first_seen'] for v in resources[1]['clocks']}
    if set(seen)!={row['loose']}|({row['corpse']} if mode=='active' else set()):bad.append('native first-seen clock set differs from eligible original items')
    if sweeps and any(t!=sweeps[0].get('now') for t in seen.values()):bad.append('native first-seen timestamp differs from original opportunity')
    if resources[1]['held']:bad.append('Hoard collected before its real grow-in duration')
    if set(t['id'] for t in resources[3]['held'])!=expected:bad.append('native Hoard did not hold exactly the original eligible items')
    for identity in expected:
        t=one(fs[3],'things',identity)
        if t.get('hoard_holder')!=row['plant'] or t.get('spawned') is not False:bad.append('original item was not actually held by the stand')
    corpse_expected=set() if mode=='active' else set(row['gear'])
    if any(set(c['equipment']+c['apparel'])!=corpse_expected for c in corpses[3:]):bad.append('native corpse gear policy differs')
    releases=[e for e in events if e.get('kind')=='native_hoard_release' and e.get('plant')==row['plant']]
    if len(releases)!=1 or releases[0].get('natural') is not True:bad.append('no unique natural original Hoard release')
    else:
        if set(t['id'] for t in releases[0]['before']['held'])!=expected or releases[0]['after']['held']:bad.append('native release did not empty exactly the original held items')
    starts=[e for e in events if e.get('kind')=='job_start' and e.get('actor')==row['worker'] and e.get('job')=='CutPlant' and e.get('target')==row['plant']]
    if not any(e.get('kind')=='job_end' and e.get('actor')==row['worker'] and e.get('job')=='CutPlant' and e.get('condition')=='Succeeded' and any(s.get('job_id')==e.get('job_id') for s in starts) for e in events):bad.append('Hoard was not cut by the original worker completing a real native job')
    if any(p.get('id')==row['plant'] for p in fs[4]['plants']):bad.append('original cut Hoard remains spawned')
    for identity in expected:
        t=one(fs[4],'things',identity)
        if t.get('spawned') is not True or t.get('hoard_holder') is not None:bad.append('original item did not fall out after native cut')
    return bad


def quench_faults(row):
    need(isinstance(row,dict) and all(k in row for k in ('plant','worker','mode','before','lit','packet')),'native Quench timeline absent')
    mode=row['mode'];need(mode in ('active','off','young','out_of_reach'),'native Quench regime unread')
    events=row['packet'].get('events');need(isinstance(events,list),'native Quench event stream absent');bad=[]
    native_plant=one(row['lit'],'plants',row['plant']);need(numeric(native_plant.get('growth')) and numeric(native_plant.get('quench_min_growth')),'loaded native Quench growth gate unread')
    presented=[f for f in row['lit']['fires'] if f.get('id')==row.get('fire')];need(len(presented)==1,'original Quench input fire absent')
    root=native_plant['state']['at'];at=presented[0]['at'];radius=native_plant['state']['quench']['trigger_radius']
    need(numeric(radius) and radius>=0 and all(type(v) is int for v in root+at),'actual Quench geometry unread')
    distance=sum((a-b)**2 for a,b in zip(root,at))
    need((native_plant['growth']<native_plant['quench_min_growth'])==(mode=='young'),'actual Quench growth input differs from its declared arm')
    need((distance>radius*radius)==(mode=='out_of_reach'),'actual Quench fire reach input differs from its declared arm')
    if row['packet'].get('complete') is not True:bad.append('native Quench stream incomplete')
    bursts=[e for e in events if e.get('kind')=='native_quench' and e.get('plant')==row['plant']]
    if mode!='active':
        need('after' in row,'excluded native Quench interval unread')
        if bursts or one(row['after'],'plants',row['plant'])['state']['quench']!=one(row['before'],'plants',row['plant'])['state']['quench']:bad.append('excluded native Quench burst or changed ready clock')
        if not any(e.get('kind')=='native_vine_forms_tick' for e in events):bad.append('no actual excluded Quench opportunity')
        if not any(f['id']==row['fire'] for f in row['lit']['fires']) or not any(f['id']==row['fire'] for f in row['after']['fires']):bad.append('negative Quench arm lost its actual presented fire')
        return bad
    keys='fire spent_fire recovered_fire recovered_lit foam spent cleaned spent_lit held saved loaded ready again'.split()
    need(all(k in row for k in keys),'native Quench lifecycle channels absent')
    fs=[row[k] for k in ('before','lit','spent','cleaned','spent_lit','held','loaded','ready','again')]
    need(all(type(f.get('tick')) is int and type(f.get('map')) is int for f in fs),'native Quench clock/map unread')
    if any(f['map']!=fs[0]['map'] for f in fs) or any(a['tick']>b['tick'] for a,b in zip(fs,fs[1:])):bad.append('native Quench map/chronology differs')
    states=[one(f,'plants',row['plant'])['state'] for f in fs]
    for f,s in zip(fs,states):
        worker=one(f,'things',row['worker'])
        if worker.get('present') is not True or worker.get('dead') is not False or worker.get('downed') is not False:bad.append('original Quench worker ceased to be a living sentinel')
        if s.get('active_pose') is not s['quench']['ready']:bad.append('actual Quench pose disagrees with its ready state')
    clock=states[2]['quench']['ready_tick']
    if states[0]['quench']['ready'] is not True or any(s['quench']['ready'] is not False or s['quench']['ready_tick']!=clock for s in states[2:7]):bad.append('original Quench spent clock did not remain frozen')
    if row['saved']['tick']!=row['loaded']['tick'] or row['saved']['map']!=row['loaded']['map'] or one(row['saved'],'plants',row['plant'])['state']!=states[6]:bad.append('reload changed original Quench cooldown/pose')
    if states[7]['quench']['ready'] is not True or row['ready']['tick']<clock or states[7]['quench']['ready_tick']!=clock:bad.append('original Quench did not become ready at its actual due clock')
    if states[8]['quench']['ready'] is not False or states[8]['quench']['ready_tick']<=row['again']['tick']:bad.append('recovered Quench did not spend itself again')
    if len(bursts)!=2 or any(e.get('natural') is not True or e.get('accepted') is not True for e in bursts):bad.append('expected two original accepted natural Quench bursts')
    elif bursts[0]['ready_after']!=clock or clock-bursts[0]['tick']!=6000 or bursts[1]['tick']<clock or bursts[1]['ready_after']!=states[8]['quench']['ready_tick']:bad.append('actual Quench burst clocks differ from full scheduled recovery')
    for fire,lit,after,index in ((row['fire'],row['lit'],row['spent'],0),(row['recovered_fire'],row['recovered_lit'],row['again'],1)):
        if lit is not None and not any(f['id']==fire for f in lit['fires']):bad.append('original presented Quench fire absent')
        if any(f['id']==fire for f in after['fires']):bad.append('actual original Quench fire remains')
        hits=[e for e in events if e.get('kind')=='damage' and e.get('source')==row['plant'] and e.get('target')==fire and e.get('damage_def')=='Extinguish' and numeric(e.get('requested')) and e['requested']>0]
        if not hits or len(bursts)>index and not any(bursts[index]['tick']<=e.get('tick',-1)<=after['tick'] for e in hits):bad.append('fire removal lacks native original-plant Extinguish attribution')
    need(isinstance(row['foam'],list) and row['foam'],'actual first-burst foam identities absent')
    for identity in row['foam']:
        t=one(row['spent'],'things',identity)
        if t.get('def')!='Filth_FireFoam' or t.get('present') is not True:bad.append('first native burst has no actual original firefoam')
        if any(t.get('id')==identity for t in row['cleaned']['things']):bad.append('original trigger-cell foam was not cleaned')
        if not any(e.get('kind')=='native_clean_thin' and e.get('actor')==row['worker'] and e.get('item')==identity and e.get('natural') is True and e.get('destroyed') is True for e in events):bad.append('foam disappeared without actual original-worker cleaning')
    starts=[e for e in events if e.get('kind')=='job_start' and e.get('actor')==row['worker'] and e.get('job')=='Clean']
    if not any(e.get('kind')=='job_end' and e.get('actor')==row['worker'] and e.get('job')=='Clean' and e.get('condition')=='Succeeded' and any(s.get('job_id')==e.get('job_id') for s in starts) for e in events):bad.append('original worker did not complete actual native Clean work')
    for frame in (row['spent_lit'],row['held']):
        if not any(f['id']==row['spent_fire'] for f in frame['fires']) or not frame['tick']<clock:bad.append('spent arm did not retain a real fire before due')
    if any(row['spent_lit']['tick']<e['tick']<=row['held']['tick'] for e in bursts):bad.append('original Quench burst while spent')
    if not any(e.get('kind')=='damage' and e.get('source')==row['worker'] and e.get('source_job')=='BeatFire' and e.get('target')==row['spent_fire'] and e.get('damage_def')=='Extinguish' for e in events):bad.append('spent control fire was not removed by the actual worker')
    if row['ready']['fires']:bad.append('ready pose was not read independently of a triggering fire')
    return bad


def lure_faults(row):
    import economy_capture as E
    keys='plant actor berry fruit_def mode before steps released after packet production'.split()
    need(isinstance(row,dict) and all(k in row for k in keys),'native Lure timeline absent')
    mode=row['mode'];need(mode in ('active','fed','unreachable','off','young'),'native Lure regime unread')
    need(isinstance(row['steps'],list) and row['steps'],'native Lure opportunities absent')
    events=row['packet'].get('events');need(isinstance(events,list),'native Lure event stream absent');bad=[]
    if row['packet'].get('complete') is not True:bad.append('native Lure stream incomplete')
    economy=E.evaluate(row['production'])
    if economy['outcome']!='PASS':bad.append('native item stock/flow reconciliation: '+str(economy))
    fs=[row['before']]+row['steps']+[row['released'],row['after']]
    need(all(type(f.get('tick')) is int and type(f.get('map')) is int for f in fs),'native Lure clocks unread')
    if any(f['map']!=fs[0]['map'] for f in fs) or any(a['tick']>b['tick'] for a,b in zip(fs,fs[1:])):bad.append('native Lure map/chronology differs')
    plants=[one(f,'plants',row['plant']) for f in fs];cap=plants[0]['state']['lure']['cap']
    need(type(cap) is int and cap>0,'loaded native Lure cap absent')
    if plants[0]['fruit_nearby']!=0:bad.append('native Lure did not begin empty')
    if any(type(p.get('fruit_nearby')) is not int or not 0<=p['fruit_nearby']<=cap for p in plants):bad.append('actual local native supply exceeded cap')
    actors=[one(f,'things',row['actor']) for f in fs]
    for a in actors:
        if any(a.get(k) is not v for k,v in dict(present=True,dead=False,downed=False,grounded=True,animal=True,predator=False,eats_meat=False).items()):bad.append('original Lure herbivore health/grounded identity differs')
    alternative=one(row['before'],'things',row['berry'])
    if alternative.get('nutrition')!=plants[0].get('fruit_nutrition') or alternative.get('preferability')!=plants[0].get('fruit_preferability'):bad.append('actual ordinary alternative is not equal native food')
    decisions=[e for e in events if e.get('kind')=='native_lure_decision' and e.get('plant')==row['plant']]
    births=[e for e in events if e.get('kind')=='native_lure_fruit' and e.get('plant')==row['plant']]
    if not decisions or any(e.get('natural') is not True or e.get('cap')!=cap for e in decisions):bad.append('native Lure production opportunity absent/incomplete')
    ingests=[e for e in events if e.get('kind')=='native_ingested' and e.get('actor')==row['actor'] and e.get('before',{}).get('def')==row['fruit_def'] and numeric(e.get('nutrition')) and e['nutrition']>0]
    if mode in ('off','young'):
        if births or ingests or any(p['fruit_nearby']!=0 for p in plants) or any(e.get('result') is not False for e in decisions):bad.append('excluded native Lure emitted or fed')
        return bad
    if len(row['steps'])<cap+1 or one(row['steps'][-1],'plants',row['plant'])['fruit_nearby']!=cap:bad.append('actual Lure did not reach and hold its loaded cap')
    if not any(e.get('nearby')==cap and e.get('result') is False for e in decisions):bad.append('no actual capped native production refusal')
    if any(e.get('nearby',-1)>=cap and e.get('result') is not False for e in decisions):bad.append('native Lure emitted at its cap')
    if not births or any(e.get('natural') is not True or e.get('thing',{}).get('def')!=row['fruit_def'] or e.get('thing',{}).get('count')!=1 for e in births):bad.append('no exact actual original-stand fruit birth')
    known={e['thing']['id'] for e in births};sources=set(known);flows=row['production'].get('events',[])
    for e in flows:
        if e.get('kind')!='produce':continue
        reason=e.get('reason','')
        for prefix in ('native split from ','native absorb from '):
            if reason.startswith(prefix) and reason[len(prefix):] in known:known.add(e['id'])
    for decision in decisions:
        if decision.get('tick')>row['released']['tick']:continue
        produced=sum(e['amount'] for e in flows if e.get('kind')=='produce' and e.get('id') in sources and e.get('tick')==decision.get('tick') and (e.get('reason')=='native spawn' or e.get('reason','').startswith('native absorb from ')))
        if produced!=(1 if decision.get('result') is True else 0):bad.append('actual fruit stock births disagree with native production edge')
    actual=one(row['released'],'plants',row['plant']);eligible=[a for a in actual.get('lure_animals',[]) if a.get('id')==row['actor']]
    need(len(eligible)==1 and eligible[0].get('can_eat') is True,'actual original herbivore cannot eat loaded fruit')
    if mode=='fed':
        if one(row['released'],'things',row['actor'])['food']<one(row['released'],'things',row['actor'])['food_eat_threshold'] or ingests:bad.append('fed native control was hungry or ate lure fruit')
        return bad
    if mode=='unreachable':
        local=[r for r in eligible[0]['fruit_reach'] if r.get('id') in sources]
        if not local or any(r.get('reachable') is not False for r in local) or ingests:bad.append('native unreachable control could reach or ingest original fruit')
        return bad
    release_actor=one(row['released'],'things',row['actor']);after_actor=one(row['after'],'things',row['actor'])
    if not release_actor['food']<release_actor['food_eat_threshold']:bad.append('original Lure actor was not actually hungry')
    if after_actor['at']==release_actor['at']:bad.append('original herbivore never actually approached')
    if not after_actor['food']>release_actor['food']:bad.append('actual native eating did not feed original herbivore')
    starts=[e for e in events if e.get('kind')=='job_start' and e.get('actor')==row['actor'] and e.get('job')=='Ingest' and e.get('forced') is False and e.get('source','').startswith('JobGiver_GetFood') and e.get('target') in known]
    finishes=[e for e in events if e.get('kind')=='job_end' and e.get('actor')==row['actor'] and e.get('job')=='Ingest' and e.get('condition')=='Succeeded']
    if not any(e.get('item') in known and e.get('natural') is True and e.get('forced') is False and e.get('job')=='Ingest' and any(s.get('job_id')==e.get('job_id') for s in starts) and any(f.get('job_id')==e.get('job_id') and f.get('tick',-1)>=e.get('tick',0) for f in finishes) for e in ingests):bad.append('no completed autonomous native ingestion of actual emitted fruit lineage')
    return bad


def pollution_cells(rows,expected=None):
    need(isinstance(rows,list) and rows,'native pollution footprint absent')
    result={}
    for cell in rows:
        need(isinstance(cell,dict) and isinstance(cell.get('at'),list) and len(cell['at'])==2 and all(type(n) is int for n in cell['at']) and type(cell.get('polluted')) is bool,'native pollution cell unread')
        key=tuple(cell['at']);need(key not in result,'native pollution footprint duplicated');result[key]=cell['polluted']
    need(expected is None or type(expected) is int and len(result)==expected,'native pollution footprint incomplete')
    return result


def weeper_faults(row):
    keys='plants mode before seen saved loaded after packet'.split();need(isinstance(row,dict) and all(k in row for k in keys),'native Weeper timeline absent')
    mode=row['mode'];need(mode in ('active','off','pollution_off','young'),'native Weeper regime unread')
    identities=row['plants'];need(isinstance(identities,list) and identities and len(identities)==len(set(identities)),'original Weeper regional manifest missing')
    frames=[row[k] for k in ('before','seen','loaded','after')];bad=[];events=row['packet'].get('events');need(isinstance(events,list),'native Weeper event stream absent')
    if row['packet'].get('complete') is not True:bad.append('native Weeper stream incomplete')
    need(all(type(f.get('map')) is int and type(f.get('tick')) is int for f in frames),'native Weeper map/clock unread')
    if any(f['map']!=frames[0]['map'] or f.get('biotech') is not True for f in frames) or any(a['tick']>b['tick'] for a,b in zip(frames,frames[1:])):bad.append('actual Weeper map/DLC/chronology differs')
    if row['saved']['tick']!=row['loaded']['tick'] or row['saved']['map']!=row['loaded']['map']:bad.append('reload changed native Weeper clock/map')
    effects=[e for e in events if e.get('kind')=='native_weeper_effect' and e.get('plant') in identities]
    longs=[e for e in events if e.get('kind')=='native_weeper_long' and e.get('plant') in identities]
    decisions=[e for e in events if e.get('kind')=='native_weeper_decision' and e.get('plant') in identities]
    pools=[];increments=0
    for identity in identities:
        plants=[one(f,'plants',identity) for f in frames];states=[p['state']['weeper'] for p in plants]
        grids=[pollution_cells(p['pollution'],p['pollution_expected']) for p in plants]
        cap=states[0]['cap'];need(type(cap) is int and cap>=0,'loaded native pollution cap unread')
        if any(type(s.get('polluted')) is not int or not 0<=s['polluted']<=cap for s in states):bad.append('original cumulative Weeper count exceeded its cap')
        if states[0]['polluted']!=0 or any(grids[0].values()):bad.append('Weeper regional input was not originally clear')
        if states[1]!=states[2] or grids[1]!=grids[2]:bad.append('reload lost original cumulative pollution state')
        native=[e for e in longs if e.get('plant')==identity]
        if len([e for e in native if e.get('tick',-1)<=frames[1]['tick']])<3 or any(e.get('natural') is not True for e in native):bad.append('native regional Weeper opportunities absent')
        previous=0
        for event in native:
            before=event['before']['weeper']['polluted'];after=event['after']['weeper']['polluted']
            if before!=previous or not type(after) is int or not 0<=before<=after<=cap:bad.append('native Weeper cumulative chain/cap differs')
            matching=[e for e in effects if e.get('long_sequence')==event.get('sequence') and e.get('plant')==identity]
            need(len(matching)==1,'native pool/grid effect lost its actual production call')
            effect=matching[0];old=pollution_cells(effect['pollution_before'],plants[0]['pollution_expected']);new=pollution_cells(effect['pollution_after'],plants[0]['pollution_expected'])
            need(set(old)==set(new),'native pollution footprint changed inside its production call')
            changed=sum(not old[c] and new[c] for c in old)
            if after-before!=changed or any(old[c] and not new[c] for c in old):bad.append('cumulative native count disagrees with actual produced pollution')
            if effect.get('natural') is not True:bad.append('pool/grid output was not a native LongTick effect')
            attempt=[e for e in events if e.get('kind')=='native_weeper_pool_attempt' and e.get('plant')==identity and e.get('tick')==event.get('tick')]
            decision=[e for e in decisions if e.get('plant')==identity and e.get('tick')==event.get('tick')]
            need(decision and all(e.get('natural') is True for e in decision),'actual Weeper random decision channel absent')
            positive=any(e.get('result') is True for e in decision)
            if (effect['pools'] or changed) and not positive:bad.append('pool/pollution appeared without an actual eligible native decision')
            if mode in ('off','young') and (positive or changed or effect['pools']):bad.append('excluded Weeper emitted or polluted')
            if mode=='pollution_off' and changed:bad.append('pollution-disabled Weeper changed actual soil')
            if positive and not attempt:bad.append('open original Weeper never attempted actual native pool creation')
            for pool in effect['pools']:
                if pool.get('def')!=states[0]['pool_def'] or pool.get('present') is not True or pool.get('spawned') is not True or not any(a.get('accepted') is True and a.get('natural') is True for a in attempt):bad.append('native pool identity/creation attribution differs')
                pools.append(pool['id'])
            if any(a.get('accepted') is True for a in attempt) and not effect['pools'] and not effect['pools_before']:bad.append('accepted first native pool has no actual created identity')
            increments+=after-before;previous=after
        if native and previous!=states[3]['polluted']:bad.append('independent final pollution count differs from native effects')
    if mode in ('active','pollution_off'):
        if not pools:raise Unmeasured('no actual pool opportunity succeeded in the declared native regional sweep')
        if mode=='active' and increments<=0:raise Unmeasured('no actual cumulative pollution opportunity succeeded in the declared native regional sweep')
    return bad


def living_sentinels(p,identities):
    frame=native(p);return [copy.deepcopy(one(frame,'pawns',identity)) for identity in identities]


def dripping_faults(row):
    """Independent readings of completed native harvests on the same stand."""
    required='plant actor enabled before collected packet delivered destination'.split()
    need(all(k in row for k in required),'actual Dripping channels absent')
    need(row['packet'].get('complete') is True,'native harvest capture incomplete')
    plant,actor=row['plant'],row['actor'];events=row['packet']['events'];bad=[]
    before=one(row['before'],'plants',plant)
    need(before['harvest_def']=='RM_RawVenom' and before['growth']>=before['harvest_min'],'original Dripping stand was not actually harvestable venom')
    harvests=[e for e in events if e.get('kind')=='native_harvest_collection' and e.get('plant')==plant and e.get('actor')==actor]
    wanted=2 if row['enabled'] else 1
    if len(harvests)!=wanted:bad.append('completed original harvest count differs')
    for e in harvests:
        b=e.get('before',{});job=b.get('job_id')
        if e.get('natural') is not True:bad.append('harvest bypassed actual native job tick')
        if not any(x.get('kind')=='job_end' and x.get('actor')==actor and x.get('job')=='Harvest' and x.get('job_id')==job and x.get('condition')=='Succeeded' for x in events):bad.append('harvest job did not successfully complete')
        if e.get('destroyed') is row['enabled']:bad.append('actual one-shot/regrowing result differs')
        if row['enabled'] and (not numeric(b.get('configured_after')) or b['configured_after']<=0 or not numeric(e.get('growth_after')) or abs(e['growth_after']-b['configured_after'])>1e-6):bad.append('retained original did not reset to loaded native growth')
    if row['enabled']:
        for key in ('collected','natural','saved','loaded','mature','second'):one(row[key],'plants',plant)
        cut=one(row['collected'],'plants',plant);natural_step=one(row['natural'],'plants',plant)
        if not natural_step['growth']>cut['growth']:bad.append('original stand had no uncompressed native regrowth')
        saved,loaded=(one(row[k],'plants',plant) for k in ('saved','loaded'))
        if any(saved.get(k)!=loaded.get(k) for k in ('growth','harvest_after','harvest_def')) or row['saved']['tick']!=row['loaded']['tick'] or row['saved']['map']!=row['loaded']['map']:bad.append('original Dripping saved state changed')
        mature,second=(one(row[k],'plants',plant) for k in ('mature','second'))
        if mature['growth']<mature['harvest_min'] or second['growth']>=second['harvest_min']:bad.append('second harvest did not consume regrown maturity')
    elif any(p.get('id')==plant for p in row['collected']['plants']):bad.append('disabled original stand survived one-shot harvest')
    if not row['delivered'] or any(not isinstance(t.get('id'),str) or not numeric(t.get('count')) or t['count']<=0 or t.get('at')!=row['destination'] for t in row['delivered']):bad.append('actual harvested venom was not delivered to the original destination')
    if not any(e.get('kind')=='job_end' and e.get('actor')==actor and e.get('job')=='HaulToCell' and e.get('condition')=='Succeeded' for e in events):bad.append('actual original venom haul did not complete')
    if 'production' in row:
        import economy_capture as E
        if E.evaluate(row['production'])['outcome']!='PASS':bad.append('actual harvested item stock/flow does not reconcile')
    return bad


def marked(frame,actor):
    return [h for h in one(frame,'things',actor)['health'] if h['def']=='RM_SwornSapMarked']


def sworn_faults(row):
    need(all(k in row for k in 'actor plant item other_plant before researched sown used saved loaded expired spared_hits other_hits expired_hits foreign packet'.split()),'actual Sworn workflow channels absent')
    actor,plant,item=(row[k] for k in ('actor','plant','item'));events=row['packet']['events'];bad=[]
    need(row['packet'].get('complete') is True,'actual Sworn capture incomplete')
    if row['before']['research']['finished'] or marked(row['before'],actor):bad.append('Sworn positive started with a granted research/mark')
    research=[e for e in events if e.get('kind')=='native_research' and e.get('project')=='RM_SwornHedgecraft' and e.get('actor')==actor]
    if not research or any(e.get('natural') is not True or not e['after']>e['before'] for e in research) or not any(e.get('finished') is True for e in research) or not row['researched']['research']['finished']:bad.append('actual researcher did not complete the owned project')
    def completed(job,identity):return any(e.get('kind')=='job_end' and e.get('actor')==actor and e.get('job')==job and e.get('job_id')==identity and e.get('condition')=='Succeeded' for e in events)
    sow=[e for e in events if e.get('kind')=='native_work_spawn' and e.get('actor')==actor and e.get('job')=='Sow' and e.get('thing',{}).get('id')==plant]
    if len(sow)!=1 or not completed('Sow',sow[0].get('job_id')) or one(row['sown'],'plants',plant).get('sown') is not True:bad.append('original worker did not complete native sowing')
    craft=[e for e in events if e.get('kind')=='native_work_spawn' and e.get('actor')==actor and e.get('job')=='DoBill' and e.get('recipe')=='RM_Make_SwornSapMark' and e.get('thing',{}).get('id')==item and e.get('thing',{}).get('def')=='RM_SwornSapMark']
    if len(craft)!=1 or not completed('DoBill',craft[0].get('job_id')):bad.append('actual sap recipe did not produce the used original item')
    use=[e for e in events if e.get('kind')=='native_use_item' and e.get('actor')==actor and e.get('item')==item]
    if len(use)!=1:bad.append('actual original sap item was not used once')
    else:
        e=use[0];old=e.get('before',{});health=old.get('health',{}).get('health',[])
        if e.get('natural') is not True or e.get('destroyed') is not True or old.get('job')!='UseItem' or not completed('UseItem',old.get('job_id')) or any(h.get('def')=='RM_SwornSapMarked' for h in health):bad.append('sap mark was injected, repeated or not successfully used')
    used,saved,loaded=(marked(row[k],actor) for k in ('used','saved','loaded'))
    if len(used)!=1 or len(saved)!=1 or len(loaded)!=1 or saved!=loaded or row['saved']['tick']!=row['loaded']['tick'] or row['saved']['map']!=row['loaded']['map']:bad.append('original timed sap mark was not saved unchanged')
    if len(used)==1 and (type(used[0].get('full')) is not int or type(used[0].get('remaining')) is not int or not 0<used[0]['remaining']<=used[0]['full']):bad.append('actual native sap duration/remaining clock invalid')
    if len(used)==1 and len(saved)==1 and not saved[0]['remaining']<used[0]['remaining']:bad.append('no uncompressed native sap countdown was observed')
    if marked(row['expired'],actor):bad.append('native sap expiry did not remove the original condition')
    if row['spared_hits']:bad.append('marked actor was scratched by its Sworn hedge')
    if not any(h.get('source')==plant and h.get('target')==actor and h.get('amount',0)>0 for h in row['expired_hits']):bad.append('expired actor was not scratched by the same grown hedge')
    if not any(h.get('source')==row['other_plant'] and h.get('target')==actor and h.get('amount',0)>0 for h in row['other_hits']):bad.append('sap falsely spared another vine form')
    if row.get('production'):
        import economy_capture as E
        if E.evaluate(row['production'])['outcome']!='PASS':bad.append('actual sap recipe/use economy does not reconcile')
    if 'foreign' in row:
        foreign=row['foreign'];subject=foreign['actor'];used=marked(foreign['used'],subject)
        if one(foreign['used'],'things',subject).get('faction') is not None:bad.append('cross-faction Sworn subject is actually player-owned')
        if marked(foreign['before'],subject) or len(used)!=1:bad.append('cross-faction mark was granted before actual item use')
        uses=[e for e in events if e.get('kind')=='native_use_item' and e.get('actor')==subject and e.get('item')==foreign['item']]
        if len(uses)!=1 or uses[0].get('natural') is not True or uses[0].get('destroyed') is not True or not any(e.get('kind')=='job_end' and e.get('actor')==subject and e.get('job')=='UseItem' and e.get('job_id')==uses[0].get('before',{}).get('job_id') and e.get('condition')=='Succeeded' for e in events):bad.append('cross-faction subject did not complete use of the real second crafted sap item')
        crafted=[e for e in events if e.get('kind')=='native_work_spawn' and e.get('actor')==actor and e.get('job')=='DoBill' and e.get('recipe')=='RM_Make_SwornSapMark' and e.get('thing',{}).get('id')==foreign['item']]
        if len(crafted)!=1 or not completed('DoBill',crafted[0].get('job_id')):bad.append('cross-faction sap was not the second completed actual recipe product')
        if marked(row['saved'],subject)!=marked(row['loaded'],subject) or marked(row['expired'],subject):bad.append('cross-faction timed mark did not persist/expire natively')
        if foreign['spared_hits']:bad.append('marked cross-faction actor was scratched by Sworn')
        for key,source in (('other_hits',row['other_plant']),('off_hits',plant),('expired_hits',plant)):
            if not any(h.get('source')==source and h.get('target')==subject and h.get('amount',0)>0 for h in foreign[key]):bad.append('cross-faction other-form, spare-off or expiry control lacks attributed actual damage')
    for subject in (actor,row['foreign']['actor']):
        original=marked(row['saved'],subject)
        if len(original)!=1 or not any(e.get('kind')=='native_progress_loss' and e.get('id')==original[0]['id'] and e.get('full')==original[0]['full'] and e.get('original',0)>0 and e.get('scaled',0)>=e['original'] for e in events):bad.append('native expiry did not read the original condition/full-duration loss edge')
    return bad


def shedding_faults(row):
    need(all(k in row for k in 'mode actor before deposited saved loaded after litter hits packet'.split()),'actual Shedding channels absent')
    need(row['packet'].get('complete') is True,'native Shedding stream incomplete');bad=[];events=row['packet']['events']
    onsets=[e for e in events if e.get('kind')=='native_shedding'];need(onsets,'no actual native Gale-onset opportunity')
    if row['before'].get('forms_was_gale') is not False:bad.append('weather had no observed quiet-to-Gale onset')
    for e in onsets:
        if e.get('natural') is not True or e.get('weather')!='RM_Gale':bad.append('Shedding bypassed the actual native Gale tick')
        before={t['id'] for t in e['before']};new=[t for t in e['after'] if t['id'] not in before and t.get('def')=='RM_ThornLitter']
        if row['mode']=='off':
            if new:bad.append('disabled Shedding produced new litter')
            continue
        inputs=e['input'];sources=inputs['sources'];direction=inputs['direction']
        need(len(direction)==2 and all(numeric(v) for v in direction) and sum(v*v for v in direction)>0,'actual native downwind vector absent')
        eligible=[p for p in sources if p['growth']>=p['shedding']['min_growth']]
        kernels=[k for k in events if k.get('kind')=='native_shed_cells']
        if any(k.get('natural') is not True or k.get('plant') not in {p['id'] for p in eligible} for k in kernels):bad.append('young or helper Shedding entered native deposition kernel')
        for t in new:
            if not any(sum((v-a)*d for v,a,d in zip(t['at'],p['at'],direction))>0 for p in eligible):bad.append('native litter landed outside every original downwind region')
            if not any(a.get('kind')=='native_shed_attempt' and a.get('natural') is True and a.get('accepted') is True and a.get('def')==t.get('def') and a.get('at')==t.get('at') and any(k.get('plant')==a.get('plant') and t['at'] in k.get('cells',[]) for k in kernels) for a in events):bad.append('new litter lacks its actual shipped decision and accepted native deposition')
        if not new:raise Unmeasured('actual regional Gale sweep made no new original litter')
    if row['mode']=='off':
        if row['litter'] or row['hits']:bad.append('disabled branch has litter/contact products')
        return bad
    need(row['litter'],'no actual original litter identity available')
    for identity in row['litter']:
        deposited=one(row['deposited'],'things',identity);saved=one(row['saved'],'things',identity);loaded=one(row['loaded'],'things',identity)
        if saved!=loaded or row['saved']['map']!=row['loaded']['map'] or row['saved']['tick']!=row['loaded']['tick']:bad.append('original litter saved clock/identity changed')
        if deposited.get('def')!='RM_ThornLitter' or not numeric(deposited.get('lifetime')) or deposited['lifetime']<=0:bad.append('native original litter lifetime unread')
        if any(t.get('id')==identity for t in row['after']['things']):bad.append('original litter did not naturally disappear')
        if not any(e.get('kind')=='native_progress_age' and e.get('id')==identity and e.get('scaled',0)>e.get('full',float('inf')) and e.get('original',-1)>=0 for e in events):bad.append('decay did not pass the actual native age/lifetime edge')
    if not any(e.get('source') in row['litter'] and e.get('target')==row['actor'] and e.get('amount',0)>0 for e in row['hits']):bad.append('original walker had no attributed litter scratch')
    if 'controls' not in row:bad.append('shared litter hazard controls absent')
    else:
        if {control['mode'] for control in row['controls']}!={'contact_off','zero','immune'}:bad.append('shared litter hazard controls missing')
        for control in row['controls']:
            settings=control['after']['settings'];b=one(control['before'],'pawns',control['actor']);a=one(control['after'],'pawns',control['actor'])
            if control['after']['marked_passes']<=control['before']['marked_passes']:bad.append('litter control has no native contact opportunity')
            if control['mode']=='contact_off' and settings['contact'] is not False or control['mode']=='zero' and settings['multiplier']!=0 or control['mode']=='immune' and b['immune'] is not True:bad.append('actual native litter control input differs')
            if control['hits'] or a['injury']>b['injury'] or a['venom']>b['venom'] or a['dead']:bad.append('disabled, zero or immune original received litter harm')
    return bad


def crown_ground_faults(row):
    need(all(k in row for k in ('plant','residents','idle','busy','frame')),'original Crown ground channels absent')
    data=one(row['frame'],'plants',row['plant'])['crown'];members=data['members'];bad=[]
    expected=set(row['residents']+row['idle']+[row['busy']]);seen={p['id'] for p in members}
    need(type(data['cap']) is int and data['cap']>=2 and len(row['residents'])==data['cap']-2,'native Crown capacity fixture unread')
    if seen!=expected or len(seen)!=len(members):bad.append('original Crown cast missing, replaced or mixed with another flyer')
    if any(p.get('grounded') is not True or p.get('member') is not True for p in members):bad.append('Crown snapshot is not the original grounded native mobber cast')
    if {p['id'] for p in members if p.get('resident')}!=set(row['residents']):bad.append('actual native resident census differs from original physical inputs')
    if any(p.get('heading') is not False for p in members):bad.append('ground snapshot already contains a flight-capable Goto')
    if any(p.get('idle') is not True for p in members if p['id'] in row['idle']):bad.append('declared idle native candidate is actually busy')
    if next((p.get('idle') for p in members if p['id']==row['busy']),None) is not False:bad.append('native Crown idle gate would steal an actual forced Wait')
    return bad


def observation(port,method='Snapshot',argument='',complete=True):
    reply=port.call('jawa/static_call',type=EDGE,method=method,args=argument)
    try:frame=json.loads(reply['result'])
    except (ValueError,TypeError,KeyError) as error:raise Unmeasured('native vine snapshot unread') from error
    need(isinstance(frame,dict),'native vine result is not an observation object')
    if method!='Snapshot':
        need(frame.get('schema')==1 and frame.get('source')=='native_vine_events','native vine event stream unread')
        # complete=False only for the idle check: a finished capture's Failure stays on the map (and in its save) until
        # the next Begin clears it, and says nothing about the capture about to start.
        need(not complete or frame.get('complete') is True,'native vine event stream incomplete: failure='+str(frame.get('failure'))+'; errors='+str(frame.get('errors')))
        return frame
    need(frame.get('schema')==1 and frame.get('source')=='native_vine_rooms' and frame.get('errors')==[],
         'native vine observer missing or incomplete')
    need(frame.get('size')==[250,250] and type(frame.get('map')) is int and type(frame.get('tick')) is int,'native vine geometry/clock unread')
    need(isinstance(frame.get('pawns'),list) and isinstance(frame.get('plants'),list),'native original plant/pawn channels absent')
    return frame


def forms(port,method='Snapshot',argument=''):
    reply=port.call('jawa/static_call',type=FORM_EDGE,method=method,args=argument)
    try:frame=json.loads(reply['result'])
    except (KeyError,ValueError,TypeError) as error:raise Unmeasured('native form snapshot unread') from error
    need(isinstance(frame,dict) and frame.get('schema')==1 and frame.get('source')=='native_vine_forms' and frame.get('errors')==[],'native additional form observer absent/incomplete')
    need(type(frame.get('tick')) is int and type(frame.get('map')) is int and isinstance(frame.get('plants'),list) and isinstance(frame.get('things'),list) and isinstance(frame.get('counts'),dict),'native additional form channels absent')
    return frame


def native(port):return observation(port)


@contextlib.contextmanager
def capture(port,label,identities):
    # Begin may install a recorder and then discover a missing original. Only
    # our own attempted capture is closed on that refusal.
    need(observation(port,'Events',complete=False).get('active') is False,'another native observation is already active')
    try:
        packet=observation(port,'Begin',label+',100000,100000;'+','.join(identities))
        need(packet.get('active') is True and packet.get('capture')==label,'native vine capture identity differs')
        yield
    finally:observation(port,'Stop')

def one(frame,group,identity):
    rows=[r for r in frame[group] if r.get('id')==identity]
    need(len(rows)==1,'original vine-room '+identity+' absent or duplicated')
    return rows[0]


class Port(BasePort):
    def until(self,label,condition):
        import loaded_map_flights as F
        try:flight=F.require_clear(self)
        except F.Unmeasured as error:raise Unmeasured(str(error)) from error
        result=self.session.run(until=condition,limit=6000,speed='Normal')
        need(result.why=='hit' and 0<=result.tick-result.tick_from<=6000,label+' did not decide within6000 actual ticks')
        need(isinstance(result.trace,str) and Path(result.trace).is_file(),'native per-tick condition trace absent')
        self.phases.append(dict(name=label,start=result.tick_from,end=result.tick,limit=6000,trace=result.trace,flight_preflight=flight))
        return result
    def go(self,pawn,cell,label='actual authorized movement'):
        from scene import cond as c
        result=self.session._look('jawa/ordered_job',pawnId=pawn,jobDef='RM_ExpeditionRoute',targetAX=cell[0],targetAZ=cell[1],waitTicks=0)
        need(isinstance(result,dict) and result.get('accepted') is True,'native deliberate movement was not accepted')
        self.until(label,(c.value('thing:'+pawn,'Position.x')==cell[0])&(c.value('thing:'+pawn,'Position.z')==cell[1]))

    @contextlib.contextmanager
    def hazards(self,**values):
        old={k:self.call('jawa/mod_settings_field',typeName=HAZARDS,action='get',field=k)['value'] for k in values}
        try:
            for k,v in values.items():self.call('jawa/mod_settings_field',typeName=HAZARDS,action='set',field=k,value=str(v))
            yield
        finally:
            for k,v in old.items():self.call('jawa/mod_settings_field',typeName=HAZARDS,action='set',field=k,value=str(v))


def _shell(session,name,r):
    x,z,w,h=r
    cells=sorted({(a,b) for a in range(x,x+w) for b in (z,z+h-1)}|{(a,b) for a in (x,x+w-1) for b in range(z,z+h)})
    session.stage(things={name:dict(thing='Wall',stuff='BlocksGranite',at=cells)})


def _plant_at(p,form,cell,growth):
    x,z=cell;p.call('jawa/set_plants',ops=f'{form}:{x},{z},1,1',growth=growth,density=1.,clearFirst=False)
    rows=p.call('jawa/list_things',defName=form,rect=f'{x},{z},1,1').get('things',[])
    need(len(rows)==1 and rows[0].get('id'),'staged native vine identity unread');return rows[0]['id']


def _stage_hoard(session,p,room,tag,lane_name='mature'):
    lane=next(l for l in room['lanes'] if l['name']==lane_name);x,z=lane['cell']
    made=session.stage(things={tag+'_loose':dict(thing='MeleeWeapon_Knife',stuff='Steel',at=(x-1,z))})
    loose=_ids(made[tag+'_loose'])[0]
    made=session.stage(cast={tag+'_dead_input':dict(kind='Colonist',at=(x+1,z),faction='none')})
    dead=_ids(made[tag+'_dead_input'])[0]
    # Vanilla Pawn.Kill drops equipped weapons onto the map (Pawn.DropAndForbidEverything), which leaves them out of
    # corpse.equipment and turns them into loose ground items beside the Hoard. Wear two non-overlapping cloth
    # garments instead so both stay on the corpse after death for hoard_faults in active, gear_off, off and young.
    replies=[p.call('jawa/pawn_gear',pawn=dead,action='clear',clearWhat='all'),
        p.call('jawa/pawn_gear',pawn=dead,action='wear',stuff='Cloth',quality='Normal',**{'def':'Apparel_Pants'}),
        p.call('jawa/pawn_gear',pawn=dead,action='wear',stuff='Cloth',quality='Normal',**{'def':'Apparel_Parka'})]
    p.call('jawa/pawn_force_incapacitate',pawn=dead,action='kill')
    frame=forms(p);corpses=[t for t in frame['things'] if t.get('corpse_pawn')==dead]
    need(len(corpses)==1,'original Hoard corpse identity absent/ambiguous')
    corpse=corpses[0]
    gear=corpse['equipment']+corpse['apparel'];need(len(gear)==2 and len(set(gear))==2,'actual corpse did not retain two distinct original gear inputs: corpse %s; gear replies %s'%({k:corpse.get(k) for k in ('id','at','equipment','apparel')},[{k:r.get(k) for k in ('success','message','thingId','equipped','worn','apparel','equipment')} if isinstance(r,dict) else r for r in replies]))
    for identity in [loose]+gear:
        original=one(frame,'things',identity)
        need(original.get('present') is True and original.get('compressible') is False and original.get('count')==1,'unique Hoard input cannot retain actual saved identity')
    workers=[]
    for candidate in (l['actors']['thread'] for l in room['lanes']):
        answer=session._look('jawa/set_work_priority',pawnId=candidate,workType='PlantCutting',priority=1,manualPriorities=True)
        if answer.get('success') is True and answer.get('readBack')==1:workers.append(candidate)
    need(workers,'native Hoard fixture has no qualified real cutter')
    return dict(loose=loose,corpse=corpse['id'],corpse_pawn=dead,gear=gear,worker=workers[0])


def _stage_quench(session,p,room,tag):
    workers=[]
    for lane in sorted(room['lanes'],key=lambda l:l['name']!='mature'):
        candidate=lane['actors']['thread'];answer=session._look('jawa/set_work_priority',pawnId=candidate,workType='Cleaning',priority=1,manualPriorities=True)
        if answer.get('success') is True and answer.get('readBack')==1:workers.append(candidate)
    need(workers,'native Quench fixture has no qualified actual cleaner');worker=workers[0]
    with capture(p,'vine_cleaner_policy_'+tag,[worker]):
        before=forms(p);policies=one(before,'things',worker).get('work_priorities')
        need(isinstance(policies,list) and policies and any(w.get('def')=='Cleaning' for w in policies),'loaded native work policy unread')
        for policy in policies:
            need(isinstance(policy.get('def'),str) and type(policy.get('priority')) is int,'loaded work-type census malformed')
            p.call('jawa/set_work_priority',pawnId=worker,workType=policy['def'],priority=1 if policy['def']=='Cleaning' else 0,manualPriorities=True)
    p.call('jawa/timetable',pawnId=worker,hour=-1,assignment='Work')
    lane=next(l for l in room['lanes'] if l['name']=='mature');x,z=lane['cell'];outside=[x+6,z]
    session.stage(terrain={tag+'_distant_fire_input':dict(terrain='WoodPlankFloor',rect=(outside[0],outside[1],1,1))})
    p.call('jawa/paint_area',area='home',ops=';'.join(','.join(map(str,l['cell']+[1,1])) for l in room['lanes']),value=True,clearAreaFirst=False)
    return dict(worker=worker,outside_cell=outside)


def _stage_lure(session,p,room,tag):
    x,z,_,_=room['rect'];_shell(session,tag+'_food_plot',[x+27,z+42,15,9]);_shell(session,tag+'_unreachable_plot',[x+43,z+45,3,3])
    plant=_plant_at(p,'RM_LureVenomvine',[x+34,z+46],1.)
    made=session.stage(cast={tag+'_'+role:dict(kind='Muffalo',at=cell,faction='none') for role,cell in (('hungry',(x+32,z+46)),('fed',(x+32,z+48)),('unreachable',(x+44,z+46)))})
    actors={role:_ids(made[tag+'_'+role])[0] for role in ('hungry','fed','unreachable')}
    made=session.stage(things={tag+'_equal_alternative':dict(thing='RawBerries',at=(x+30,z+46))});berry=_ids(made[tag+'_equal_alternative'])[0]
    with capture(p,'vine_lure_input_'+tag,[plant,berry]+list(actors.values())):
        frame=forms(p);plot=one(frame,'plants',plant);props=plot['state']['lure'];cap=props['cap']
        need(type(cap) is int and cap>0 and plot['fruit_nearby']==0,'native Lure cap/empty input absent')
        alternative=one(frame,'things',berry);need(alternative.get('compressible') is False and alternative.get('count')==1,'equal alternative cannot preserve original saved identity')
        levels={}
        for role,identity in actors.items():
            animal=one(frame,'things',identity)
            need(animal.get('animal') is True and animal.get('predator') is False and animal.get('eats_meat') is False and animal.get('grounded') is True,'actual Lure fixture is not a grounded native herbivore')
            levels[role]=1. if role=='fed' else hungry_level(animal,cap+1)
            for need_name,level in (('Food',levels[role]),('Rest',1.)):
                p.call('jawa/pawn_need',pawn=identity,action='need',need=need_name,level=level)
    return dict(plant=plant,actors=actors,berry=berry,opportunities=cap+1,cap=cap,fruit_def=props['fruit'],initial_food=levels)


def _stage_weeper(session,p,room,tag):
    x,z,_,_=room['rect'];plots=[]
    # Open strips precede each of the three original lane walls. Six-cell
    # spacing leaves the native radius2 footprints physically disjoint.
    for dz in (4,20,36):
        for dx in range(4,49,6):plots.append(_plant_at(p,'RM_WeeperVenomvine',[x+dx,z+dz],1.))
    return dict(plots=plots)


def _stage_dripping(session,p,room,tag):
    x,z,_,_=room['rect'];workers=[]
    for lane in sorted(room['lanes'],key=lambda lane:lane['name']!='mature'):
        worker=lane['actors']['thread']
        reply=p.call('jawa/set_work_priority',pawnId=worker,workType='PlantCutting',priority=1,manualPriorities=True)
        if reply.get('readBack')==1:workers.append(worker)
    need(workers,'native Dripping fixture has no qualified actual harvest worker')
    return dict(worker=workers[0],plants=[_plant_at(p,'RM_DrippingVenomvine',[x+dx,z+46],1.) for dx in (20,30,40)],destination=[x+8,z+46])


def _stage_sworn(session,p,room,tag):
    x,z,_,_=room['rect'];candidates=[lane['actors']['thread'] for lane in room['lanes']]
    batch=p.call('jawa/get_pawns_batch',pawns=','.join(candidates));eligible=[]
    for row in batch.get('rows',[]):
        pawn=row.get('pawn') or {};skills={s['skill']:s for s in pawn.get('skills',[])}
        if row.get('ok') and all(s in skills and not skills[s].get('disabled') for s in ('Plants','Crafting','Intellectual')):eligible.append(pawn['thingId'])
    need(eligible,'native Sworn fixture has no actual growing/crafting/research-capable worker');worker=eligible[0]
    # Stage inputs, not outcomes. Native maximum skill20 is also the shared
    # colony-work fixture; research, sow, recipe and use still execute normally.
    for skill in ('Plants','Crafting','Intellectual'):p.call('jawa/set_pawn_skill',pawn=worker,skill=skill,level=20)
    for work in ('Growing','Crafting','Research'):
        reply=p.call('jawa/set_work_priority',pawnId=worker,workType=work,priority=1,manualPriorities=True)
        need(reply.get('readBack')==1,'actual Sworn worker cannot perform '+work)
    made=session.stage(things={tag+'_research':dict(thing='SimpleResearchBench',stuff='WoodLog',faction='player',at=(x+8,z+42)),tag+'_craft':dict(thing='CraftingSpot',faction='player',at=(x+16,z+43)),tag+'_venom_input':dict(thing='RM_RawVenom',at=[(x+19+i,z+43) for i in range(4)])})
    frame=forms(p);research=frame['research'];need(research and research['id']=='RM_SwornHedgecraft','actual owned research definition absent')
    if research['progress']>0:p.call('jawa/research_progress',project='RM_SwornHedgecraft',action='add',amount=-research['progress'])
    subject=session.stage(cast={tag+'_foreign':dict(kind='Colonist',faction='none',at=(x+18,z+46))});foreign=_ids(subject[tag+'_foreign'])[0]
    for need_name in ('Food','Rest'):p.call('jawa/pawn_need',pawn=foreign,action='need',need=need_name,level=1.)
    p.call('jawa/pawn_gear',pawn=foreign,action='clear',clearWhat='all')
    return dict(worker=worker,foreign=foreign,research=_ids(made[tag+'_research'])[0],bench=_ids(made[tag+'_craft'])[0],venom=_ids(made[tag+'_venom_input']),sow_cell=[x+30,z+46],other_plant=_plant_at(p,'RM_VenomvineThicket',[x+35,z+46],1.))


def _stage_crown_variant(session,p,room,tag):
    """Seal grounded original inputs without ever advancing a flyer."""
    import loaded_map_flights as F
    import subprocess
    clear=F.require_clear(p);x,z,_,_=room['rect'];plant=_plant_at(p,'RM_CrownVenomvine',[x+30,z+46],1.)
    frame=forms(p);data=one(frame,'plants',plant)['crown'];cap=data['cap'];radius=data['settle_radius']+1.
    need(type(cap) is int and cap>=2 and data['mobber_def'],'loaded native Crown capacity/mobber absent')
    cells=[(x+30+dx,z+46+dz) for dx in range(-math.floor(radius),math.floor(radius)+1) for dz in range(-math.floor(radius),math.floor(radius)+1) if 0<dx*dx+dz*dz<=radius*radius]
    need(len(cells)>=cap-2,'loaded native Crown cap does not fit the declared physical resident region')
    cast={tag+'_flyer_residents':dict(kind=data['mobber_def'],at=cells[:cap-2],faction='none')}
    cast.update({tag+'_flyer_idle_'+str(i):dict(kind=data['mobber_def'],at=(x+40+i*2,z+46),faction='none') for i in range(4)})
    cast[tag+'_flyer_busy']=dict(kind=data['mobber_def'],at=(x+46,z+48),faction='none');identities=[];seal=None;path=None
    try:
        made=session.stage(cast=cast);residents=_ids(made[tag+'_flyer_residents']);idle=[_ids(made[tag+'_flyer_idle_'+str(i)])[0] for i in range(4)];busy=_ids(made[tag+'_flyer_busy'])[0];identities=residents+idle+[busy]
        # The busy mobber is not pinned: vanilla TryTakeOrderedJob keeps a current Wait that JobIsSameAs the ordered
        # Wait and answers true, so a pinned mobber never takes the forced Wait (Steve1, 2026-12-13).
        p.call('jawa/pen_pin',pawns=','.join(residents+idle),restore=False,ticks=600000)
        reply=p.call('jawa/ordered_job',pawnId=busy,jobDef='Wait',waitTicks=0);need(reply.get('accepted') is True,'actual forced grounded Wait was refused')
        with capture(p,'vine_crown_ground_inputs',[plant]+identities):
            row=dict(plant=plant,residents=residents,idle=idle,busy=busy,frame=forms(p));faults=crown_ground_faults(row);need(not faults,'native original Crown ground inputs are invalid: %s; members %s; busy reply job %s'%(faults,[{k:m.get(k) for k in ('id','grounded','member','resident','heading','idle')} for m in one(row['frame'],'plants',plant)['crown']['members']],reply.get('afterJobDef')))
        measured=F.census(p);need(set(F.unsafe(measured))=={(frame['map'],identity) for identity in identities},'Crown sidecar contains another uncontracted loaded flyer')
        p.call('jawa/map_commit');name='RM_Crown_ground_variant_'+str(frame['map']);sha=p.save(name)
        seal=dict(row,save=name,sha=sha,map=frame['map'],tick=frame['tick'],rect=room['rect'],capture_stopped=True,stage_flight_before=clear,stage_flight_cast=measured,published_sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=HERE.parents[2],text=True).strip())
        path=(Path(session.run_dir)/'vine_crown_variant.json').resolve()
        seal['manifest_path']=str(path);seal['owner_command']='python3 src/RimMandrake/LeaningScrub/vine_crown_owner.py --game '+session.game+' --manifest '+str(path)+' --with-owner "<his words that he is present>"'
        return seal
    finally:
        # Recover even a partly staged cast by its newly introduced aliases.
        aliases=getattr(session,'_aliases',{});recover=set(identities)
        for key,value in aliases.items():
            if key.startswith(tag+'_flyer_'):recover.update(value if isinstance(value,list) else [value])
        original_ids={(m['mapId'],pawn['id']) for m in clear['maps'] for pawn in m['pawns']}
        for m in F.census(p)['maps']:
            for pawn in m['pawns']:
                if (m['mapId'],pawn['id']) not in original_ids:recover.add(pawn['id'])
        for identity in sorted(recover):p.call('jawa/pawn_force_incapacitate',pawn=identity,action='vanish')
        for key in [key for key in aliases if key.startswith(tag+'_flyer_')]:del aliases[key]
        after=F.require_clear(p);need(after['tick']==clear['tick'],'Crown staging advanced an actual native flyer')
        if seal is not None:
            seal.update(removed_from_main=True,cleanup_after=after)
            with path.open('x') as stream:json.dump(seal,stream,sort_keys=True,indent=2);stream.write('\n')


def _heal(p,pawn):
    """Heal a cast pawn whole. A generated pawn can carry old wounds and chronic conditions: in rehearsal 52 (Steve1,
    2026-12-14) a frail resident with a bad back went down from one contact pass and the saved range read SITE."""
    out=p.call('jawa/pawn_health',pawn=pawn,action='healAll',confirmDestructive=True)
    need(isinstance(out,dict) and out.get('success') is True,'cast pawn heal refused: '+str(out)[:300])


def stage(session,bay):
    x,z,w,h=bay['rect'];need(w>=SIZE[0] and h>=SIZE[1],'vine rooms require declared224x224 station')
    p=Port(session,bay['rect']);initial=native(p);rooms=[];pawns=[]
    prefix='ls_vines_'+str(x)+'_'+str(z)+'_'
    def plant(form,cell,growth):return _plant_at(p,form,cell,growth)
    for i,form in enumerate(CHECK.FORMS):
        rx,rz=x+4+i%4*54,z+4+i//4*54;r=[rx,rz,52,52];tag=prefix+str(i)
        _shell(session,tag+'_shell',r)
        session.stage(terrain={tag+'_soil':dict(terrain='Soil',rect=(rx+1,rz+1,50,50))})
        reference=plant(form,[rx+20,rz+8],1.)
        props=one(native(p),'plants',reference)['properties']
        threshold=props['min_growth'] if props['min_growth'] is not None else .5
        lanes=[]
        for j,(name,growth) in enumerate((('young',threshold*.9),('armed',threshold),('mature',1.))):
            lz=rz+8+j*16
            pid=reference if j==0 else plant(form,[rx+20,lz],growth)
            if j==0:
                # The young lane plant replaces the reference on its cell before any baseline or observation exists.
                # set_plants refuses an occupied cell without clearFirst (Steve1, 2026-12-13), so the reference is
                # cleared and the young plant's own identity is read back below.
                p.call('jawa/set_plants',ops=f'{form}:{rx+20},{lz},1,1',growth=growth,density=1.,clearFirst=True)
                rows=p.call('jawa/list_things',defName=form,rect=f'{rx+20},{lz},1,1').get('things',[])
                need(len(rows)==1,'young native plant readback ambiguous');pid=rows[0]['id']
            resident=plant(form,[rx+36,lz],growth);immune_plant=plant(form,[rx+43,lz],growth)
            walls=[(a,b) for a in range(rx+2,rx+49) for b in (lz-1,lz+1)]+[(rx+49,b) for b in (lz-1,lz,lz+1)]
            wall_made=session.stage(things={tag+'_lane_'+name:dict(thing='Wall',stuff='BlocksGranite',at=walls,faction='player')})
            wall_ids=_ids(wall_made[tag+'_lane_'+name])
            need(len(wall_ids)==len(walls),'original wall-cell manifest incomplete')
            adjacent=[identity for identity,cell in zip(wall_ids,walls) if max(abs(cell[0]-(rx+20)),abs(cell[1]-lz))<=1]
            cast={tag+'_'+name+'_'+key:dict(kind=kind,at=(rx+8+k*3,lz+4),faction='player')
                for k,(key,kind) in enumerate((('small','Hare'),('thread','Colonist'),('large','Muffalo')))}
            cast[tag+'_'+name+'_resident']=dict(kind='Colonist',at=(rx+36,lz),faction='player')
            cast[tag+'_'+name+'_immune']=dict(kind='RM_Thornhold',at=(rx+43,lz),faction='none')
            made=session.stage(cast=cast);ids={key:_ids(value)[0] for key,value in made.items()}
            cohort={key:ids[tag+'_'+name+'_'+key] for key in ('small','thread','large','resident','immune')}
            # A cast Colonist can generate as a teenager, whose body (0.8 on Steve1, 2026-12-13) equals the free threshold
            # and reads 'free'. The cohort's humans are adults, so each is aged to 30 before the bands are read.
            for key in ('thread','resident'):
                aged=session._look('jawa/set_pawn_age',pawn=cohort[key],biologicalYears=30.)
                # An older adult answers FORWARD-ONLY (DebugSetAge never ages down): already an adult, nothing to change.
                need(aged.get('success') is True or 'FORWARD-ONLY' in str(aged.get('message','')),'cohort adult age refused: '+str(aged)[:300])
            for pawn in cohort.values():
                _heal(p,pawn)
                for need_name in ('Food','Rest'):p.call('jawa/pawn_need',pawn=pawn,action='need',need=need_name,level=1.)
                p.call('jawa/pawn_gear',pawn=pawn,action='clear',clearWhat='all')
            pawns.extend(cohort.values())
            lanes.append(dict(name=name,plant=pid,resident_plant=resident,immune_plant=immune_plant,actors=cohort,
                              start=[rx+5,lz],destination=[rx+27,lz],cell=[rx+20,lz],walls=adjacent))
        room=dict(form=form,rect=r,lanes=lanes,properties=props)
        if form=='RM_TwitcherVenomvine':
            extra=session.stage(cast={tag+'_lash_actor':dict(kind='Elephant',at=(rx+12,rz+46),faction='player')})
            room['lash_actor']=_ids(extra[tag+'_lash_actor'])[0];room['lash_home']=[rx+12,rz+46];pawns.append(room['lash_actor'])
            _heal(p,room['lash_actor'])
            for need_name in ('Food','Rest'):p.call('jawa/pawn_need',pawn=room['lash_actor'],action='need',need=need_name,level=1.)
        if form=='RM_StranglerVenomvine':
            room['unwrappable']=plant(form,[rx+34,rz+46],1.)
            # The same real worker remains in every arm. A disabled generated
            # work type is a refused fixture, never a fabricated successful cut.
            eligible=[]
            for lane in lanes:
                worker=lane['actors']['thread']
                answer=session._look('jawa/set_work_priority',pawnId=worker,workType='PlantCutting',priority=1,manualPriorities=True)
                if answer.get('success') is True and answer.get('readBack')==1:eligible.append(worker)
            need(eligible,'native Strangler room has no actual plant cutter');room['worker']=eligible[0]
        if form=='RM_RearingVenomvine':
            made=session.stage(cast={tag+'_concealed_pusher':dict(kind='Colonist',at=(rx+12,rz+46),faction='none')})
            room['rear_actor']=_ids(made[tag+'_concealed_pusher'])[0];room['rear_home']=[rx+12,rz+46];pawns.append(room['rear_actor'])
            _heal(p,room['rear_actor'])
            for need_name in ('Food','Rest'):p.call('jawa/pawn_need',pawn=room['rear_actor'],action='need',need=need_name,level=1.)
            p.call('jawa/pawn_gear',pawn=room['rear_actor'],action='clear',clearWhat='all')
            # Native Anomaly invisibility has no timed expiry or Ripple-owned
            # hide/show controller. It is solely the declared concealed input.
            p.call('jawa/pawn_health',pawn=room['rear_actor'],action='add',hediff='HoraxianInvisibility')
        if form=='RM_HoardVenomvine':
            for lane in lanes:lane['hoard_inputs']=_stage_hoard(session,p,room,tag+'_'+lane['name'],lane['name'])
        if form=='RM_QuenchVenomvine':room['quench_inputs']=_stage_quench(session,p,room,tag)
        if form=='RM_LureVenomvine':
            room['lure_inputs']=_stage_lure(session,p,room,tag);pawns.extend(room['lure_inputs']['actors'].values())
        if form=='RM_WeeperVenomvine':room['weeper_inputs']=_stage_weeper(session,p,room,tag)
        if form=='RM_DrippingVenomvine':room['dripping_inputs']=_stage_dripping(session,p,room,tag)
        if form=='RM_SwornVenomvine':
            room['sworn_inputs']=_stage_sworn(session,p,room,tag);pawns.append(room['sworn_inputs']['foreign'])
        rooms.append(room)
    p.call('jawa/pen_pin',pawns=','.join(pawns),includeHumanlike=True,restore=False,ticks=600000) # Verified native PenPin maximum.
    crown=next(room for room in rooms if room['form']=='RM_CrownVenomvine')
    crown['crown_variant']=_stage_crown_variant(session,p,crown,prefix+'crown')
    p.call('jawa/map_commit');frame=native(p)
    need(frame['map']==initial['map'],'original vine map changed during stage')
    for room in rooms:
        for lane in room['lanes']:
            props=one(frame,'plants',lane['plant'])['properties']
            immune=one(frame,'pawns',lane['actors']['immune'])
            need(immune['immune'] is True and immune['at']==one(frame,'plants',lane['immune_plant'])['at'],'loaded native immune actor is not an actual resident of its original stand')
            for key,want in (('small','free'),('thread','thread'),('large','blocked')):
                actual=one(frame,'pawns',lane['actors'][key])
                if props['block'] is not None:
                    # Hollow's effective free threshold may put a human in
                    # the free band; record its actual band instead of lying.
                    actual_band=band(actual['body'],props['free'],props['block'],True)
                    need(actual_band==want or key=='thread' and room['form']=='RM_HollowVenomvine','staged native size cohort misses declared band: form %s lane %s actor %s %s body %s free %s block %s band %s want %s'%(room['form'],lane['name'],key,actual.get('id'),actual['body'],props['free'],props['block'],actual_band,want))
    return dict(name=bay['name'],rect=list(bay['rect']),map=frame['map'],rooms=rooms,bay_pawns=pawns)


def _traversal(p,staged,baseline):
    import home_routes_protocol as PROTOCOL
    trials={};raw=[]
    for cohort in ('small','thread','large'):
        for enabled in (False,True):
            p.reload(baseline)
            with p.settings(modEnabled=True,**SPECIAL),p.hazards(contactVenomEnabled=False,bodySizeBarrierEnabled=enabled):
                before=native(p);need(before['map']==staged['map'],'original traversal map replaced')
                names={};selected=[];orders={}
                for room in staged['rooms']:
                    for lane in room['lanes']:
                        pawn=lane['actors'][cohort];selected.append((room,lane,pawn))
                        for axis in ('x','z'):names[pawn+'.'+axis]=('thing:'+pawn,'Position.'+axis)
                with capture(p,'vine_travel_'+cohort+'_'+str(enabled),[r[2] for r in selected]):
                    for room,lane,pawn in selected:
                        p.call('jawa/stop_job',pawnId=pawn,mode='stopall')
                        goal=lane['destination']
                        reply=p.session._look('jawa/ordered_job',pawnId=pawn,jobDef='RM_ExpeditionRoute',targetAX=goal[0],targetAZ=goal[1],waitTicks=0)
                        need(isinstance(reply,dict) and reply.get('accepted') is True and reply.get('requestedJobDef')=='RM_ExpeditionRoute','native deliberate crossing order was not accepted')
                        orders[pawn]=reply
                    stream=p.play(6000,names)
                    frames=PROTOCOL.expand_native(stream['rows'],names,stream['tick_from'],stream['tick'])
                    packet=observation(p,'Events');after=native(p)
                    raw.append(dict(cohort=cohort,enabled=enabled,before=before,after=after,orders=orders,trace=stream['trace'],packet=packet))
                    for room,lane,pawn in selected:
                        events=[e for e in packet['events'] if e.get('kind')=='job_attempt' and e.get('actor')==pawn and e.get('job')=='RM_ExpeditionRoute']
                        need(events,'actual original crossing job attempt was not observed')
                        path=[];arrival=None
                        for f in frames:
                            cell=[int(f['values'][pawn+'.x']),int(f['values'][pawn+'.z'])]
                            if not path or path[-1]!=cell:path.append(cell)
                            if arrival is None and cell==lane['destination']:arrival=f['tick']-stream['tick_from']
                        body=one(before,'pawns',pawn)['body'];key=(room['form'],lane['name'],cohort)
                        pair=trials.setdefault(key,dict(form=room['form'],pawn=pawn,body=body,cell=lane['cell'],properties=one(before,'plants',lane['plant'])['properties']))
                        pair['observed' if enabled else 'baseline']=dict(pawn=pawn,body=body,path=path,arrival=arrival)
    bad=[]
    for key,row in trials.items():bad.extend('/'.join(key)+': '+why for why in traversal_faults(row))
    return list(trials.values()),raw,bad


def _lash_run(p,room,mode):
    from scene import cond as c
    lane=next(l for l in room['lanes'] if l['name']==('young' if mode=='young' else 'mature'))
    plant=lane['plant'];actor=room['lash_actor'];raw=dict(plant=plant,actor=actor,mode=mode)
    with p.settings(modEnabled=True,**SPECIAL),p.hazards(contactVenomEnabled=False):
        # Other original Twitcher residents leave their stands through real
        # deliberate routes before the shared special switch is enabled.
        for l in room['lanes']:
            for cohort,offset in (('resident',36),('immune',43)):
                p.go(l['actors'][cohort],[room['rect'][0]+offset,l['cell'][1]+4],'clear other original lash residents')
        with capture(p,'vine_lash_'+mode,[plant,actor]),p.settings(twitcherLashEnabled=mode!='off'):
            raw['before']=forms(p);start=raw['before']['counts']['lash'];p.go(actor,[lane['cell'][0]-1,lane['cell'][1]],'enter actual lash adjacency')
            if mode=='active':
                p.until('first native lash',c.value('static:'+FORM_EDGE,'LashCount')>start);raw['spent']=forms(p)
                p.advance(30);saved=forms(p);name='LS_vine_lash_recovery';p.save(name);p.reload(name);raw['saved']=saved;raw['loaded']=forms(p)
                need(raw['loaded']['tick']==saved['tick'] and raw['loaded']['map']==saved['map'],'native lash reload changed clock/map')
                p.go(actor,room['lash_home'],'leave original lash range while spent')
                ready=one(raw['spent'],'plants',plant)['state']['lash']['ready'];tick=forms(p)['tick']
                if tick<ready:p.until('native full lash recovery',c.game.tick>=ready)
                raw['ready']=forms(p);p.go(actor,[lane['cell'][0]-1,lane['cell'][1]],'return original recovered lash actor')
                p.until('second native lash',c.value('static:'+FORM_EDGE,'LashCount')>start+1);raw['recovered']=forms(p)
            else:p.advance(60);raw['after']=forms(p)
        raw['packet']=observation(p,'Events')
    if mode=='active':bad=lash_faults(raw)
    else:
        bad=['excluded original stand struck'] if any(e.get('kind')=='native_lash' and e.get('plant')==plant and e.get('struck') is True for e in raw['packet']['events']) else []
        if not any(e.get('kind')=='native_lash_tick' for e in raw['packet']['events']):bad.append('UNMEASURED no native excluded lash opportunity')
    return raw,bad


def hollow_faults(contacts,traversals):
    hollow=[r for r in traversals if r['form']=='RM_HollowVenomvine'];reference=[r for r in traversals if r['form']=='RM_VenomvineThicket'];bad=[]
    need(hollow and reference and any(r['form']=='RM_HollowVenomvine' for r in contacts),'native Hollow/Thicket contact/comparison absent')
    for row in hollow:
        bad.extend(traversal_faults(row))
        if row['properties']['block']!=1.5:bad.append('Hollow lost the locked strict1.5 physical blocker')
        if not row['properties']['free']>reference[0]['properties']['free']:bad.append('Hollow lost its wider native free passage band')
    for row in contacts:
        if row['form']=='RM_HollowVenomvine':
            if row['properties']['path']!='none':bad.append('Hollow acquired contact venom')
            bad.extend(contact_faults(row))
    return bad


def _strangler_run(p,room,mode):
    from scene import cond as c
    lane=next(l for l in room['lanes'] if l['name']==('young' if mode=='young' else 'mature'))
    plant=room['unwrappable'] if mode=='unwrappable' else lane['plant']
    candidates=[] if mode=='unwrappable' else lane['walls']
    row=dict(plant=plant,worker=room['worker'],mode=mode,candidates=candidates)
    try:
        switches=dict(SPECIAL,stranglerEnabled=mode!='off')
        with p.settings(modEnabled=True,**switches,stranglerAutoTrim=mode!='trim_off'),p.hazards(contactVenomEnabled=False):
            with capture(p,'vine_strangler_'+mode,[plant,room['worker']]+candidates):
                row['before']=forms(p);count=row['before']['counts']['strangler']
                p.until('first original natural Strangler LongTick',c.value('static:'+FORM_EDGE,'StrangleCount')>count)
                row['wrapped']=forms(p);row['saved']=copy.deepcopy(row['wrapped'])
                name='LS_vine_strangler_'+mode;p.save(name);p.reload(name);row['loaded']=forms(p)
                need(row['loaded']['tick']==row['saved']['tick'] and row['loaded']['map']==row['saved']['map'],'native Strangler reload changed clock/map')
                p.until('second original natural Strangler LongTick',c.value('static:'+FORM_EDGE,'StrangleCount')>row['wrapped']['counts']['strangler'])
                row['again']=forms(p)
            row['packet']=observation(p,'Events')
        return row,strangler_faults(row)
    except Unmeasured as error:
        error.native_partial=row
        raise


def _rearing_run(p,room,mode):
    from scene import cond as c
    lane=next(l for l in room['lanes'] if l['name']==('young' if mode=='young' else 'mature'))
    plant=lane['plant'];actor=lane['actors']['small'] if mode=='small' else room['rear_actor']
    row=dict(plant=plant,actor=actor,mode=mode)
    try:
        with p.settings(modEnabled=True,**SPECIAL,rearingHours=.05),p.hazards(contactVenomEnabled=False):
            for l in room['lanes']:
                for cohort,offset in (('resident',36),('immune',43)):
                    p.go(l['actors'][cohort],[room['rect'][0]+offset,l['cell'][1]+4],'clear other original Rearing residents')
            weather='RM_Stall' if mode=='stall' else 'RM_Gale' if mode=='gale' else 'Clear'
            p.call('jawa/weather_set',weather=weather,lockWeather=True)
            with capture(p,'vine_rearing_'+mode,[plant,actor]),p.settings(rearingEnabled=mode!='off'):
                row['before']=forms(p);count=row['before']['counts']['rear']
                need(row['before']['weather']==weather,'actual Rearing weather differs')
                p.go(actor,lane['cell'],'original body pushes into Rearing stand')
                if mode in ('normal','stall','gale'):p.until('first natural original Rear',c.value('static:'+FORM_EDGE,'RearCount')>count)
                else:p.advance(60)
                row['raised']=forms(p);row['saved']=copy.deepcopy(row['raised']);name='LS_vine_rearing_'+mode
                p.save(name);p.reload(name);row['loaded']=forms(p)
                need(row['loaded']['tick']==row['saved']['tick'] and row['loaded']['map']==row['saved']['map'],'native Rearing reload changed clock/map')
                p.advance(60);row['revealed']=forms(p)
                home=room['rear_home'] if mode!='small' else [room['rect'][0]+8,lane['cell'][1]+4]
                p.go(actor,home,'original pusher leaves native stand')
                leaving=forms(p);until=one(leaving,'plants',plant)['state']['rear']['until']
                if leaving['tick']<until:p.until('native Rearing duration expires',c.game.tick>=until)
                row['settled']=forms(p)
            row['packet']=observation(p,'Events')
        return row,rearing_faults(row)
    except Unmeasured as error:
        error.native_partial=row
        raise


def _hoard_run(p,room,mode):
    from scene import cond as c
    lane=next(l for l in room['lanes'] if l['name']==('young' if mode=='young' else 'mature'))
    row=dict(lane['hoard_inputs'],plant=lane['plant'],mode=mode)
    try:
        with p.settings(modEnabled=True,**SPECIAL,hoardEnabled=mode!='off',hoardGrowInHours=.05,hoardKeepsDeadGear=mode!='gear_off'),p.hazards(contactVenomEnabled=False):
            ids=[row['plant'],row['worker'],row['corpse'],row['loose']]+row['gear']
            with capture(p,'vine_hoard_'+mode,ids):
                row['before']=forms(p);count=row['before']['counts']['hoard']
                if mode=='off':p.advance(250)
                else:p.until('first natural original Hoard sweep',c.value('static:'+FORM_EDGE,'HoardCount')>count)
                row['seen']=forms(p);row['saved']=copy.deepcopy(row['seen']);name='LS_vine_hoard_'+mode
                p.save(name);p.reload(name);row['loaded']=forms(p)
                need(row['loaded']['tick']==row['saved']['tick'] and row['loaded']['map']==row['saved']['map'],'native Hoard reload changed clock/map')
                if mode=='off':p.advance(250)
                else:p.until('second natural original Hoard sweep',c.value('static:'+FORM_EDGE,'HoardCount')>row['seen']['counts']['hoard'])
                row['held']=forms(p)
                if mode in ('active','gear_off'):
                    release_count=row['held']['counts']['release']
                    answer=p.session._look('jawa/ordered_job',pawnId=row['worker'],jobDef='CutPlant',targetAId=row['plant'],waitTicks=0)
                    row['cut_order']=answer;need(isinstance(answer,dict) and answer.get('accepted') is True,'original cutter did not accept actual CutPlant job')
                    p.until('original worker cuts and releases native Hoard',c.value('static:'+FORM_EDGE,'ReleaseCount')>release_count)
                    p.advance(1) # Finish the same native job's cleanup, not another collection opportunity.
                    row['released']=forms(p)
                else:row['released']=copy.deepcopy(row['held'])
            row['packet']=observation(p,'Events')
        return row,hoard_faults(row)
    except Unmeasured as error:
        error.native_partial=row
        raise


def _ignite(p,cell,before):
    old={f['id'] for f in before['fires']};x,z=cell
    reply=p.call('jawa/map_fire',action='start',rect=f'{x},{z},1,1',fireSize=1.)
    need(reply.get('cellsTried')==1 and reply.get('cellsFailed')==0 and reply.get('firesStarted')==1,'actual fire stimulus was not realized at its original cell')
    after=forms(p);new=[f for f in after['fires'] if f['id'] not in old and f['at']==list(cell)]
    need(len(new)==1,'native fire stimulus identity absent/ambiguous')
    forms(p,'Watch',new[0]['id'])
    return new[0]['id'],after,reply


def _quench_run(p,room,mode):
    from scene import cond as c
    lane=next(l for l in room['lanes'] if l['name']==('young' if mode=='young' else 'mature'))
    plant=lane['plant'];worker=room['quench_inputs']['worker'];cell=room['quench_inputs']['outside_cell'] if mode=='out_of_reach' else lane['cell']
    row=dict(plant=plant,worker=worker,mode=mode,inputs=[])
    try:
        with p.settings(modEnabled=True,**SPECIAL,quenchEnabled=False,quenchRecoveryDays=.1),p.hazards(contactVenomEnabled=False):
            p.call('jawa/weather_set',weather='Clear',lockWeather=True)
            with capture(p,'vine_quench_'+mode,[plant,worker]):
                row['before']=forms(p);need(not row['before']['fires'],'an unrelated fire is already in the native Quench map')
                need(row['before']['tick']<=2147483647-3*6000,'two full native Quench cooldowns and their observed phases cannot be represented')
                row['fire'],row['lit'],reply=_ignite(p,cell,row['before']);row['inputs'].append(reply)
                with p.settings(quenchEnabled=mode!='off'):
                    if mode!='active':p.advance(60);row['after']=forms(p)
                    else:
                        count=row['before']['counts']['quench']
                        p.until('first original native Quench burst',c.value('static:'+FORM_EDGE,'QuenchCount')>count)
                        p.until('first actual original fire extinguished',c.value('static:'+FORM_EDGE,'FireCount')==0)
                        p.advance(60);row['spent']=forms(p)
                        row['foam']=[t['id'] for t in row['spent']['things'] if t.get('def')=='Filth_FireFoam' and t.get('at')==lane['cell']]
                        need(row['foam'],'actual first Quench left no trigger-cell foam to clean')
                        forms(p,'Watch',','.join(row['foam']))
                        clean_count=row['spent']['counts']['clean'];p.advance(600) # Actual native workgiver's minimum age.
                        p.call('jawa/pen_release',pawns=worker,includeHumanlike=True)
                        p.until('original cleaner completes native foam cleaning',c.value('static:'+FORM_EDGE,'CleanCount')>clean_count)
                        p.call('jawa/pen_pin',pawns=worker,includeHumanlike=True,restore=False,ticks=600000)
                        row['cleaned']=forms(p);ready=one(row['spent'],'plants',plant)['state']['quench']['ready_tick']
                        need(row['cleaned']['tick']+60<ready,'natural cleaner did not leave a real spent-fire interval')
                        row['spent_fire'],row['spent_lit'],reply=_ignite(p,lane['cell'],row['cleaned']);row['inputs'].append(reply)
                        p.advance(60);row['held']=forms(p);row['saved']=copy.deepcopy(row['held'])
                        name='LS_vine_quench_spent';p.save(name);p.reload(name);row['loaded']=forms(p)
                        need(row['loaded']['tick']==row['saved']['tick'] and row['loaded']['map']==row['saved']['map'],'native Quench reload changed clock/map')
                        answer=p.session._look('jawa/ordered_job',pawnId=worker,jobDef='BeatFire',targetAId=row['spent_fire'],waitTicks=0)
                        row['beat_order']=answer;need(isinstance(answer,dict) and answer.get('accepted') is True,'original worker could not accept real BeatFire')
                        p.until('original worker beats spent-control fire',c.value('static:'+FORM_EDGE,'FireCount')==0)
                        p.call('jawa/pen_pin',pawns=worker,includeHumanlike=True,restore=False,ticks=600000)
                        # The remaining delay is native time. Nothing writes the due
                        # clock; both saved ready and spent poses remain observable.
                        p.until('original Quench reaches full frozen recovery',c.game.tick>=ready);row['ready']=forms(p)
                        row['recovered_fire'],row['recovered_lit'],reply=_ignite(p,lane['cell'],row['ready']);row['inputs'].append(reply)
                        p.until('recovered original Quench bursts again',c.value('static:'+FORM_EDGE,'QuenchCount')>row['spent']['counts']['quench'])
                        p.until('recovered native burst extinguishes third fire',c.value('static:'+FORM_EDGE,'FireCount')==0)
                        p.advance(60);row['again']=forms(p)
            row['packet']=observation(p,'Events')
        return row,quench_faults(row)
    except Unmeasured as error:
        error.native_partial=row
        raise


def _lure_run(p,room,mode):
    import economy_capture as E
    from scene import cond as c
    fixture=room['lure_inputs'];plant=next(l for l in room['lanes'] if l['name']=='young')['plant'] if mode=='young' else fixture['plant']
    actor=fixture['actors']['fed' if mode=='fed' else 'unreachable' if mode=='unreachable' else 'hungry']
    row=dict(plant=plant,actor=actor,berry=fixture['berry'],fruit_def=fixture['fruit_def'],mode=mode,steps=[])
    items_label='vine_lure_items_'+mode;started=False
    try:
        switches=dict(SPECIAL,lureEnabled=mode!='off')
        with p.settings(modEnabled=True,**switches,hoardEnabled=False,quenchEnabled=False),p.hazards(contactVenomEnabled=False):
            p.call('jawa/weather_set',weather='Clear',lockWeather=True)
            with capture(p,'vine_lure_'+mode,[plant,actor,fixture['berry']]):
                need(E.read(p.call,'Read').get('active') is False,'another production item observer is active')
                try:
                    started=True;E.begin(p.call,items_label,100000,100000,[actor],['items'])
                    row['before']=forms(p);count=row['before']['counts']['lure']
                    for i in range(fixture['opportunities']):
                        p.until('original native Lure opportunity '+str(i+1),c.value('static:'+FORM_EDGE,'LureCount')>count)
                        frame=forms(p);row['steps'].append(frame);count=frame['counts']['lure']
                    row['released']=copy.deepcopy(row['steps'][-1])
                    if mode in ('active','fed','unreachable'):
                        reply=p.call('jawa/pen_release',pawns=actor,includeHumanlike=False);row['release_reply']=reply
                        need(reply.get('released')==1,'original herbivore did not leave its pinned Wait through native AI')
                        if mode=='active':
                            p.until('original herbivore completes actual autonomous fruit ingestion',c.value('static:'+FORM_EDGE,'LureCompletedCount')>row['released']['counts']['eat_complete'])
                        else:p.advance(6000)
                        row['after']=forms(p)
                    else:row['after']=copy.deepcopy(row['released'])
                finally:
                    if started:row['production']=E.collect(p.call,items_label)
            row['packet']=observation(p,'Events')
        return row,lure_faults(row)
    except (Unmeasured,ValueError) as error:
        if not isinstance(error,Unmeasured):error=Unmeasured('native production items: '+str(error))
        error.native_partial=row
        raise error


def _weeper_run(p,room,staged,mode):
    if mode=='young':
        young=next(l for l in room['lanes'] if l['name']=='young');ids=[young['plant'],young['resident_plant'],young['immune_plant']]
    else:ids=room['weeper_inputs']['plots']
    row=dict(plants=ids,mode=mode,sentinel_ids=staged['bay_pawns'])
    try:
        switches=dict(SPECIAL,weeperEnabled=mode!='off')
        with p.settings(modEnabled=True,**switches,weeperPollutes=mode!='pollution_off',hoardEnabled=False,quenchEnabled=False),p.hazards(contactVenomEnabled=False):
            p.call('jawa/weather_set',weather='Clear',lockWeather=True)
            row['sentinels_before']=living_sentinels(p,staged['bay_pawns'])
            with capture(p,'vine_weeper_'+mode,ids):
                row['before']=forms(p);need(row['before']['biotech'] is True,'native Biotech pollution is unavailable')
                for identity in ids:
                    original=one(row['before'],'plants',identity)
                    need(original['state']['weeper']['polluted']==0 and not any(pollution_cells(original['pollution'],original['pollution_expected']).values()),'original regional Weeper input was not clear')
                p.advance(6000);row['seen']=forms(p);row['saved']=copy.deepcopy(row['seen'])
                name='LS_vine_weeper_'+mode;p.save(name);p.reload(name);row['loaded']=forms(p)
                need(row['loaded']['tick']==row['saved']['tick'] and row['loaded']['map']==row['saved']['map'],'native Weeper reload changed clock/map')
                p.advance(2000);row['after']=forms(p)
            row['packet']=observation(p,'Events');row['sentinels_after']=living_sentinels(p,staged['bay_pawns'])
        bad=weeper_faults(row)
        for identity in staged['bay_pawns']:
            before=next(s for s in row['sentinels_before'] if s['id']==identity);after=next(s for s in row['sentinels_after'] if s['id']==identity)
            if before.get('dead') is not False or after.get('dead') is not False or before.get('downed') is not False or after.get('downed') is not False:bad.append('original regional sentinel died or became downed')
        return row,bad
    except Unmeasured as error:
        error.native_partial=row
        raise


def write_dripping(p,enabled,master=True):
    """Actual settings-window close; this is not a direct Apply action."""
    import loaded_payload_range as L
    lp=L.Port(p.session,p.rect);fields=L.validation()._cs_settings()[0]
    for key,value in (('modEnabled',master),('drippingRegrowEnabled',enabled)):
        need(L.boolean(lp.get(L.SETTINGS,key)) is value,'Dripping UI requires its restoring runtime settings scope: '+key)
    proof=L.settings_file_roundtrip(lp,fields)
    need(not proof['faults'],'actual settings UI did not retain the requested Dripping mode')
    return proof


def progress(p,method,argument=''):
    reply=p.call('jawa/static_call',type=PROGRESS_EDGE,method=method,args=argument)
    try:packet=json.loads(reply['result'])
    except (KeyError,TypeError,ValueError) as error:raise Unmeasured('native scoped progress unread') from error
    need(packet.get('schema')==1 and packet.get('source')=='native_progress_scope' and packet.get('complete') is True,'native progress scope refused/incomplete')
    need(packet.get('active') is (method=='Begin'),'native computed-rate scope active state differs')
    return packet


def _dripping_run(p,room,index,enabled,apply_ui=True):
    import economy_capture as E
    from scene import cond as c
    fixture=room['dripping_inputs'];plant=fixture['plants'][index];actor=fixture['worker']
    row=dict(plant=plant,actor=actor,enabled=enabled,destination=fixture['destination'],ui=None)
    label='vine_dripping_'+str(index);items_label=label+'_items';started=False
    try:
        with p.settings(modEnabled=True,drippingRegrowEnabled=enabled):
            if apply_ui:row['ui']=write_dripping(p,enabled)
            switches=dict(SPECIAL,hoardEnabled=False,quenchEnabled=False)
            with p.settings(modEnabled=True,**switches),p.hazards(contactVenomEnabled=False):
                with capture(p,label,[plant,actor]):
                    need(E.read(p.call,'Read').get('active') is False,'another production item observer is active')
                    try:
                        started=True;E.begin(p.call,items_label,100000,100000,[actor],['items'])
                        row['before']=forms(p);before=one(row['before'],'plants',plant)
                        need((before['harvest_after']>0) is enabled,'real UI WriteSettings did not apply native Dripping def')
                        def harvest():
                            frame=forms(p);count=frame['counts']['harvest']
                            reply=p.call('jawa/ordered_job',pawnId=actor,jobDef='Harvest',targetAId=plant,waitTicks=0)
                            need(reply.get('accepted') is True,'actual original worker refused Harvest')
                            p.until('original worker completes native Dripping Harvest',c.value('static:'+FORM_EDGE,'HarvestCount')>count)
                            return forms(p)
                        row['collected']=harvest()
                        if enabled:
                            cut=one(row['collected'],'plants',plant)
                            p.until('uncompressed native Dripping regrowth',c.value('thing:'+plant,'Growth')>cut['growth'])
                            row['natural']=forms(p);row['saved']=copy.deepcopy(row['natural']);name='LS_vine_dripping_'+str(index)
                            p.save(name);p.reload(name);row['loaded']=forms(p)
                            original=one(row['loaded'],'plants',plant);rate=original.get('growth_per_tick')
                            need(numeric(rate) and rate>0,'native uncompressed Dripping growth rate is not positive')
                            factor=max(1.,(original['harvest_min']-original['growth'])/(rate*2000)+1.)
                            row['compression_basis']=dict(remaining_growth=original['harvest_min']-original['growth'],native_rate=rate,native_interval=2000,factor=factor)
                            try:
                                row['scope']=progress(p,'Begin',label+'|growth='+repr(factor)+':'+plant)
                                p.until('same original naturally reaches next harvestability',c.value('thing:'+plant,'HarvestableNow')==True)
                            finally:row['scope_stop']=progress(p,'Stop')
                            row['mature']=forms(p);row['second']=harvest()
                        stock_frame=forms(p);stocks=[t for t in stock_frame['things'] if t.get('def')=='RM_RawVenom' and t.get('spawned') is True and t.get('count',0)>0]
                        produced={e.get('id') for e in E.read(p.call,'Read')['events'] if e.get('kind')=='produce'}
                        stocks=[t for t in stocks if t['id'] in produced]
                        need(stocks,'actual Harvest produced no original native venom stack')
                        haul_count=stock_frame['counts']['haul']
                        for stock in stocks:
                            reply=p.call('jawa/ordered_job',pawnId=actor,jobDef='HaulToCell',targetAId=stock['id'],targetBX=row['destination'][0],targetBZ=row['destination'][1],count=stock['count'],waitTicks=0)
                            need(reply.get('accepted') is True,'actual harvest output haul was refused')
                            p.until('actual original venom haul completes',c.value('static:'+FORM_EDGE,'HaulCount')>haul_count);haul_count+=1
                        row['delivered']=[t for t in forms(p)['things'] if t.get('def')=='RM_RawVenom' and t.get('spawned') is True and t.get('at')==row['destination'] and t.get('count',0)>0]
                    finally:
                        if started:row['production']=E.collect(p.call,items_label)
                row['packet']=observation(p,'Events')
            return row,dripping_faults(row)
    except (Unmeasured,ValueError) as error:
        if not isinstance(error,Unmeasured):error=Unmeasured(str(error))
        error.native_partial=row;raise error


def _dripping_family(p,room,baseline):
    """UI write arms and genuine process-start arms never substitute for each other."""
    import loaded_payload_range as L
    import prior_save_acquisition as A
    import vine_startup as S
    lp=L.Port(p.session,p.rect);fields=L.validation()._cs_settings()[0]
    original={key:lp.get(L.SETTINGS,key) for key in fields};file_backup=None;rows=[];missing=[];bad=[]
    try:
        for index,enabled in enumerate((True,False,True)):
            p.reload(baseline)
            try:
                row,errors=_dripping_run(p,room,index,enabled);row['arm']='settings_write';rows.append(row);bad.extend(errors)
                if file_backup is None:file_backup=row['ui']['backup']
            except Unmeasured as error:
                if getattr(error,'native_partial',None):
                    rows.append(error.native_partial)
                    if file_backup is None and error.native_partial.get('ui'):file_backup=error.native_partial['ui']['backup']
                missing.append(dict(arm='settings_write',enabled=enabled,why=str(error)))
        # Every process arm begins from the same saved original, before any
        # UI write in that new process. Native file host agreement was proved
        # by settings_file_roundtrip; install only its actual UI-produced bytes.
        for enabled in (False,True):
            p.reload(baseline)
            with p.settings(modEnabled=True,drippingRegrowEnabled=enabled):profile=write_dripping(p,enabled)
            if file_backup is None:file_backup=profile['backup']
            target=Path(profile['backup']['local_path']);written=Path(profile['written_bytes_path'])
            need(written.is_file() and S.digest(written)==profile['written_sha256'],'actual UI startup profile bytes absent/changed')
            target.write_bytes(written.read_bytes());need(S.digest(target)==profile['written_sha256'],'actual UI profile was not installed for native startup')
            native_path,save_path=A._native_file(p.session,baseline);A._host(p.session,native_path,save_path)
            restart=S.restart(p.session,baseline,save_path)
            reply=p.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_DrippingStartupObservation',method='Snapshot',args='')
            try:stamp=json.loads(reply['result'])
            except (TypeError,KeyError,ValueError) as error:raise Unmeasured('immutable native startup stamp unread') from error
            mvid=(p.session.build.get('dlls',{}).get('RimMandrake.LeaningScrub') or {}).get('mvid')
            need(isinstance(mvid,str) and bool(mvid.strip()),'actual loaded RimMandrake.LeaningScrub assembly identity absent')
            need(not S.startup_faults(stamp,enabled,p.session.pid,mvid),'actual native startup arm refused: '+str(S.startup_faults(stamp,enabled,p.session.pid,mvid)))
            try:
                row,errors=_dripping_run(p,room,0,enabled,apply_ui=False)
                row.update(arm='startup',startup=stamp,restart=restart,profile=profile);rows.append(row);bad.extend(errors)
            except Unmeasured as error:
                if getattr(error,'native_partial',None):rows.append(dict(error.native_partial,arm='startup',startup=stamp,restart=restart,profile=profile))
                missing.append(dict(arm='startup',enabled=enabled,why=str(error)))
        return rows,bad,missing
    finally:
        # Restore every serialized value, then invoke the actual settings UI
        # close once so the global Dripping def also matches its original flag.
        # Native-written profile bytes never replace the user's original file.
        try:
            for key,value in original.items():p.call('jawa/mod_settings_field',typeName=L.SETTINGS,field=key,action='set',value=str(value))
            restored=L.settings_file_roundtrip(lp,fields)
            need(not restored['faults'],'actual settings UI did not restore the original Dripping runtime')
        finally:
            if file_backup is not None:
                target=Path(file_backup['local_path'])
                if file_backup['original_exists']:
                    source=Path(file_backup['original_bytes_path']);need(S.digest(source)==file_backup['sha256'],'original settings backup changed')
                    target.write_bytes(source.read_bytes())
                    need(S.digest(target)==file_backup['sha256'],'original settings file bytes did not restore')
                else:target.unlink(missing_ok=True)


def _sworn_run(p,room):
    import economy_capture as E
    from colony_walk import start_bill
    from scene import cond as c
    f=room['sworn_inputs'];actor=f['worker'];label='vine_sworn';row=dict(actor=actor,other_plant=f['other_plant'],research_steps=[]);started=False
    try:
        with p.settings(modEnabled=True,**dict(SPECIAL,swornSparesMarkedEnabled=True),hoardEnabled=False,quenchEnabled=False),p.hazards(contactVenomEnabled=True,contactVenomLethal=False,contactVenomScratchMultiplier=1.,hazardDamageMultiplier=1.):
            with capture(p,label,[actor,f['foreign'],f['research'],f['bench'],f['other_plant']]+f['venom']):
                need(E.read(p.call,'Read').get('active') is False,'another item observer is active')
                try:
                    started=True;E.begin(p.call,label+'_items',100000,100000,[actor,f['foreign']],['items'])
                    row['before']=forms(p);research=row['before']['research']
                    need(research and research['finished'] is False and research['progress']==0 and row['before']['fast_research'] is False,'owned research must start unfinished at zero with native research rate')
                    original=next(l for l in room['lanes'] if l['name']=='mature')['plant']
                    need(one(row['before'],'plants',original)['sow_available'] is False,'Sworn is already available before its research')
                    p.call('jawa/research_progress',project='RM_SwornHedgecraft',action='set_current')
                    def research_phase():
                        reply=p.call('jawa/ordered_job',pawnId=actor,jobDef='Research',targetAId=f['research'],waitTicks=0)
                        need(reply.get('accepted') is True,'real worker refused native Research')
                        p.advance(6000);frame=forms(p);row['research_steps'].append(frame);return frame
                    frame=research_phase();gain=frame['research']['progress']-research['progress']
                    need(gain>0,'native Research produced no progress in the observed phase')
                    remaining=max(0.,research['cost']-frame['research']['progress'])
                    # First real work phase measures the rate. This bounds a
                    # finite generator of subsequent6000tick phases; no clock
                    # jump or research point is written, and stalls refuse.
                    phases=math.ceil(remaining/gain)+1
                    for _ in range(phases):
                        if frame['research']['finished']:break
                        previous=frame['research']['progress'];frame=research_phase()
                        need(frame['research']['progress']>previous,'native Research stopped making actual progress')
                    need(frame['research']['finished'] is True,'native research did not finish within its measured finite phase range')
                    row['researched']=frame;need(one(frame,'plants',original)['sow_available'] is True,'actual completion did not unlock native sow availability')
                    count=frame['counts']['sow']
                    reply=p.call('jawa/ordered_job',pawnId=actor,jobDef='Sow',plantDef='RM_SwornVenomvine',targetAX=f['sow_cell'][0],targetAZ=f['sow_cell'][1],waitTicks=0)
                    need(reply.get('accepted') is True,'native Sow job was refused')
                    p.until('actual researched worker completes native Sworn sow',c.value('static:'+FORM_EDGE,'SowCount')>count)
                    row['sown']=forms(p);plots=[t for t in row['sown']['plants'] if t['at']==f['sow_cell'] and t['sown'] is True]
                    need(len(plots)==1,'actual completed Sow did not leave exactly one original plant');plant=plots[0]['id'];row['plant']=plant
                    p.until('one uncompressed native sown growth increment',c.value('thing:'+plant,'Growth')>plots[0]['growth'])
                    growing=one(forms(p),'plants',plant);minimum=growing['state']['properties']['min_growth'];rate=growing['growth_per_tick']
                    need(rate>0 and minimum>growing['growth'],'native sown growth/armed boundary absent')
                    factor=max(1.,(minimum-growing['growth'])/(rate*2000)+1.)
                    try:
                        row['growth_scope']=progress(p,'Begin',label+'|growth='+repr(factor)+':'+plant)
                        p.until('same sown original reaches actual thorn maturity',c.value('thing:'+plant,'Growth')>=minimum)
                    finally:row['growth_stop']=progress(p,'Stop')
                    before=forms(p);count=before['counts']['bill'];start_bill(p,actor,f['bench'],'RM_Make_SwornSapMark')
                    p.until('actual raw-venom sap recipe completes',c.value('static:'+FORM_EDGE,'BillCount')>count)
                    frame=forms(p);items=[t for t in frame['things'] if t.get('def')=='RM_SwornSapMark' and t.get('present') is True]
                    need(len(items)==1 and items[0]['count']==1,'actual recipe did not create one original sap item');row['item']=items[0]['id']
                    forms(p,'Watch',row['item']);count=frame['counts']['use']
                    reply=p.call('jawa/ordered_job',pawnId=actor,jobDef='UseItem',targetAId=row['item'],waitTicks=0);need(reply.get('accepted') is True,'native original sap UseItem refused')
                    p.until('actual sap item completes native UseItem',c.value('static:'+FORM_EDGE,'UseCount')>count)
                    row['used']=forms(p);marks=marked(row['used'],actor);need(len(marks)==1,'actual sap use did not add one original timed condition')
                    # The owner's exemption is identity by smell, including
                    # someone outside our faction. A second real recipe/item
                    # feeds a separate original neutral actor; no hediff grant.
                    foreign=dict(actor=f['foreign'],before=forms(p));row['foreign']=foreign
                    need(one(foreign['before'],'things',f['foreign'])['faction'] is None and not marked(foreign['before'],f['foreign']),'foreign Sworn subject is not actually neutral and initially unmarked')
                    count=foreign['before']['counts']['bill'];start_bill(p,actor,f['bench'],'RM_Make_SwornSapMark')
                    p.until('actual second sap recipe completes',c.value('static:'+FORM_EDGE,'BillCount')>count)
                    frame=forms(p);items=[t for t in frame['things'] if t.get('def')=='RM_SwornSapMark' and t.get('present') is True]
                    need(len(items)==1 and items[0]['count']==1,'actual second recipe did not create one original sap item');foreign['item']=items[0]['id'];forms(p,'Watch',foreign['item'])
                    count=frame['counts']['use'];reply=p.call('jawa/ordered_job',pawnId=f['foreign'],jobDef='UseItem',targetAId=foreign['item'],waitTicks=0);need(reply.get('accepted') is True,'neutral original could not use actual sap item')
                    p.until('neutral original completes real sap use',c.value('static:'+FORM_EDGE,'UseCount')>count);foreign['used']=forms(p)
                    p.advance(60);row['saved']=forms(p);condition=marked(row['saved'],actor)
                    need(len(condition)==1 and condition[0]['id']==marks[0]['id'] and condition[0]['remaining']<marks[0]['remaining'],'native uncompressed mark countdown did not decrease')
                    name='LS_vine_sworn_mark';p.save(name);p.reload(name);row['loaded']=forms(p)
                    p.go(actor,f['sow_cell'],'marked original enters its sown hedge');p.advance(60)
                    row['spared_frame']=forms(p);seen=observation(p,'Events')['events'];row['spared_hits']=[e for e in seen if e.get('kind')=='damage' and e.get('source')==plant and e.get('target')==actor and e.get('tick',-1)>=row['loaded']['tick']]
                    other=one(forms(p),'plants',f['other_plant']);start=forms(p)['tick'];p.go(actor,other['at'],'marked original enters another actual hazardous form');p.advance(60)
                    row['other_hits']=[e for e in observation(p,'Events')['events'] if e.get('kind')=='damage' and e.get('source')==f['other_plant'] and e.get('target')==actor and e.get('tick',-1)>=start]
                    p.go(actor,[f['sow_cell'][0]-3,f['sow_cell'][1]],'original marked actor leaves contact during native expiry')
                    start=forms(p)['tick'];p.go(f['foreign'],f['sow_cell'],'marked neutral original enters the same actual sown hedge');p.advance(60)
                    foreign['spared_hits']=[e for e in observation(p,'Events')['events'] if e.get('kind')=='damage' and e.get('source')==plant and e.get('target')==f['foreign'] and e.get('tick',-1)>=start]
                    start=forms(p)['tick']
                    with p.settings(swornSparesMarkedEnabled=False):p.advance(2500)
                    foreign['off_hits']=[e for e in observation(p,'Events')['events'] if e.get('kind')=='damage' and e.get('source')==plant and e.get('target')==f['foreign'] and e.get('tick',-1)>=start]
                    start=forms(p)['tick'];p.go(f['foreign'],other['at'],'marked neutral original enters another actual vine form');p.advance(60)
                    foreign['other_hits']=[e for e in observation(p,'Events')['events'] if e.get('kind')=='damage' and e.get('source')==f['other_plant'] and e.get('target')==f['foreign'] and e.get('tick',-1)>=start]
                    p.go(f['foreign'],[f['sow_cell'][0]-5,f['sow_cell'][1]],'neutral original leaves contact during real expiry')
                    clock=marked(forms(p),actor);need(len(clock)==1 and clock[0]['remaining']>0,'original timed sap condition disappeared before its expiry reading')
                    foreign_clock=marked(forms(p),f['foreign']);need(len(foreign_clock)==1 and foreign_clock[0]['remaining']>0,'neutral original timed sap condition absent before native expiry')
                    entries=['hediff='+repr(mark['remaining']/6000+1.)+':'+mark['id'] for mark in (clock[0],foreign_clock[0])]
                    try:
                        row['expiry_scope']=progress(p,'Begin',label+'|'+';'.join(entries))
                        p.until('original native timed sap condition expires',c.value('static:'+FORM_EDGE,'SwornMarkCount')==0)
                    finally:row['expiry_stop']=progress(p,'Stop')
                    row['expired']=forms(p);start=row['expired']['tick'];p.go(actor,f['sow_cell'],'expired original returns to the same sown hedge');p.advance(2500)
                    row['expired_hits']=[e for e in observation(p,'Events')['events'] if e.get('kind')=='damage' and e.get('source')==plant and e.get('target')==actor and e.get('tick',-1)>=start]
                    p.go(actor,[f['sow_cell'][0]-3,f['sow_cell'][1]],'expired original leaves room for neutral contact control')
                    start=forms(p)['tick'];p.go(f['foreign'],f['sow_cell'],'expired neutral original returns to the same actual sown hedge');p.advance(2500)
                    foreign['expired_hits']=[e for e in observation(p,'Events')['events'] if e.get('kind')=='damage' and e.get('source')==plant and e.get('target')==f['foreign'] and e.get('tick',-1)>=start]
                finally:
                    if started:row['production']=E.collect(p.call,label+'_items')
            row['packet']=observation(p,'Events')
        return row,sworn_faults(row)
    except (Unmeasured,ValueError) as error:
        if not isinstance(error,Unmeasured):error=Unmeasured(str(error))
        error.native_partial=row;raise error


def _shedding_run(p,room,mode):
    from scene import cond as c
    actor=next(l for l in room['lanes'] if l['name']=='mature')['actors']['thread'];plots=[l[k] for l in room['lanes'] for k in ('plant','resident_plant','immune_plant')]
    label='vine_shedding_'+mode;row=dict(actor=actor,mode=mode,litter=[],hits=[])
    try:
        with p.settings(modEnabled=True,**dict(SPECIAL,sheddingEnabled=mode!='off'),hoardEnabled=False,quenchEnabled=False),p.hazards(contactVenomEnabled=True,contactVenomLethal=False,contactVenomScratchMultiplier=1.,hazardDamageMultiplier=1.):
            with capture(p,label,plots+[actor]):
                p.call('jawa/weather_set',weather='Clear',lockWeather=True);p.advance(250)
                row['before']=forms(p);need(row['before']['forms_was_gale'] is False,'native forms latch never observed quiet weather')
                count=row['before']['counts']['shed'];p.call('jawa/weather_set',weather='RM_Gale',lockWeather=True)
                p.until('actual native quiet-to-Gale onset',c.value('static:'+FORM_EDGE,'ShedCount')>count)
                row['deposited']=forms(p);events=observation(p,'Events')['events'];onsets=[e for e in events if e.get('kind')=='native_shedding']
                need(len(onsets)==1,'native Gale onset was missing or repeated');old={t['id'] for t in onsets[0]['before']}
                fresh=[t for t in onsets[0]['after'] if t['id'] not in old and t.get('def')=='RM_ThornLitter'];row['litter']=[t['id'] for t in fresh]
                row['saved']=copy.deepcopy(row['deposited']);name='LS_vine_shedding_'+mode;p.save(name);p.reload(name);row['loaded']=forms(p)
                if mode!='off':
                    need(fresh,'actual Gale produced no litter in its declared regional range')
                    # Walk onto one actual emitted cell. No litter is spawned,
                    # scratched directly, cleaned or destroyed by this driver.
                    target=fresh[0];p.go(actor,target['at'],'original walker enters actual Gale-deposited litter');p.advance(60)
                    row['hits']=[e for e in observation(p,'Events')['events'] if e.get('kind')=='damage' and e.get('source') in row['litter'] and e.get('target')==actor]
                    p.go(actor,[room['rect'][0]+5,room['rect'][1]+46],'original walker leaves litter during natural decay')
                    row['controls']=[];immune=next(l for l in room['lanes'] if l['name']=='mature')['actors']['immune']
                    for mode_ in ('contact_off','zero','immune'):
                        subject=immune if mode_=='immune' else actor
                        with p.hazards(contactVenomEnabled=mode_!='contact_off',contactVenomScratchMultiplier=0. if mode_=='zero' else 1.):
                            before=native(p);p.go(subject,target['at'],'original '+mode_+' litter contact control')
                            p.call('jawa/pen_pin',pawns=subject,includeHumanlike=True,restore=False,ticks=600000)
                            p.advance(60);after=native(p)
                            hits=[e for e in observation(p,'Events')['events'] if e.get('kind')=='damage' and e.get('source') in row['litter'] and e.get('target')==subject and e.get('tick',-1)>=before['tick']]
                            row['controls'].append(dict(mode=mode_,actor=subject,before=before,after=after,hits=hits))
                        p.go(subject,[room['rect'][0]+5,room['rect'][1]+46+(1 if subject==immune else 0)],'original litter control leaves actual filth')
                        p.call('jawa/pen_pin',pawns=subject,includeHumanlike=True,restore=False,ticks=600000)
                    p.advance(60);frame=forms(p);entries=[]
                    for identity in row['litter']:
                        t=one(frame,'things',identity);loaded=one(row['loaded'],'things',identity)
                        need(t['age']>loaded['age'] and t['lifetime']>t['age'],'original litter has no uncompressed positive age/lifetime interval')
                        factor=decay_factor(t['age'],t['lifetime'],frame['filth_scan_ticks']);entries.append('filth='+repr(factor)+':'+identity)
                    try:
                        row['decay_scope']=progress(p,'Begin',label+'|'+';'.join(entries))
                        p.until('all original native litter naturally ages away',c.map_.count('RM_ThornLitter',*p.rect)==0)
                    finally:row['decay_stop']=progress(p,'Stop')
                row['after']=forms(p)
            row['packet']=observation(p,'Events')
        return row,shedding_faults(row)
    except Unmeasured as error:error.native_partial=row;raise


def crown_owner_manifest(session,variant,baseline):
    restore_sha,why=session._fixture_sha(baseline);need(restore_sha,'original full range restore bytes unread: '+str(why))
    owner=copy.deepcopy(variant);owner.update(restore_save=baseline,restore_sha=restore_sha)
    path=(Path(session.run_dir)/'vine_crown_owner_manifest.json').resolve()
    with path.open('x') as stream:json.dump(owner,stream,sort_keys=True,indent=2);stream.write('\n')
    return dict(owner_manifest=str(path),owner_command='python3 src/RimMandrake/LeaningScrub/vine_crown_owner.py --game '+session.game+' --manifest '+str(path)+' --with-owner "<his words that he is present>"')


def _crown_ground_run(p,room,baseline):
    """Read sealed grounded inputs with ZERO native clock advancement."""
    import loaded_map_flights as F
    variant=room['crown_variant'];s=p.session
    need(variant.get('capture_stopped') is True and variant.get('removed_from_main') is True,'original Crown sidecar lifecycle incomplete')
    need(p.mark_saved_branch(variant['save'],variant['sha'],variant['map']),'original Crown saved stage could not be verified')
    try:
        p.call('jawa/calm_profile',action='leave',driver=s.id)
        if s._insession:s._end_hand('close',s.id);s._insession=False
        s._load({'did':[]},variant['save'],s._receipt('vine.crown.ground.load'))
        s._settle({'did':[]},variant['save']);s._arm({'did':[]},s.contract,s._receipt('vine.crown.ground.arm'))
        # This old sealed sidecar may predate casts on later range maps. It
        # is inspected without ticking any map, so no missing cast is replaced
        # or re-pinned. The final main-baseline reload invokes the real common
        # restore callback before control returns to a clock-capable reader.
        with capture(p,'vine_crown_ground_read',[variant['plant']]+variant['residents']+variant['idle']+[variant['busy']]):
            row=dict(plant=variant['plant'],residents=variant['residents'],idle=variant['idle'],busy=variant['busy'],frame=forms(p),seal=variant)
            need(row['frame']['map']==variant['map'] and row['frame']['tick']==variant['tick'],'Crown sidecar original map/clock changed')
            row['packet']=observation(p,'Events');errors=crown_ground_faults(row)
        row.update(crown_owner_manifest(s,variant,baseline))
        return row,errors
    finally:
        p.reload(baseline);F.require_clear(p)


def _special_readings(p,staged,baseline):
    results={};native_rows=[]
    room=next(room for room in staged['rooms'] if room['form']=='RM_TwitcherVenomvine')
    errors=[];missing=[]
    for mode in ('active','off','young'):
        p.reload(baseline)
        try:
            row,bad=_lash_run(p,room,mode);native_rows.append(row);errors.extend(mode+': '+message for message in bad)
        except Unmeasured as error:missing.append(dict(mode=mode,why=str(error)))
    results['twitcher']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=native_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(native_rows),why='Original native lash/spent/reload/recovery; normal-zoom independent look remains required'))
    print('native twitcher worst='+str(len(errors))+'; limit=0; cases='+str(len(native_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_StranglerVenomvine')
    errors=[];missing=[];strangler_rows=[]
    for mode in ('active','trim_off','off','young','unwrappable'):
        p.reload(baseline)
        try:
            row,bad=_strangler_run(p,room,mode);native_rows.append(row);strangler_rows.append(row);errors.extend(mode+': '+message for message in bad)
        except Unmeasured as error:
            if getattr(error,'native_partial',None):native_rows.append(error.native_partial)
            missing.append(dict(mode=mode,why=str(error)))
    results['strangler']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=strangler_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(strangler_rows),why='Original adjacent target chosen and damaged on natural LongTicks; saved wrap and actual auto-trim designation; independent look remains required'))
    print('native Strangler worst='+str(len(errors))+'; limit=0; cases='+str(len(strangler_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_RearingVenomvine')
    errors=[];missing=[];rear_rows=[]
    for mode in ('normal','stall','gale','off','young','small'):
        p.reload(baseline)
        try:
            row,bad=_rearing_run(p,room,mode);native_rows.append(row);rear_rows.append(row);errors.extend(mode+': '+message for message in bad)
        except Unmeasured as error:
            if getattr(error,'native_partial',None):native_rows.append(error.native_partial)
            missing.append(dict(mode=mode,why=str(error)))
    results['rearing']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=rear_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(rear_rows),why='Original native pusher, actual reveal/alert and frozen saved raise/settle state in matched Normal/Stall/Gale; independent look remains required'))
    print('native Rearing worst='+str(len(errors))+'; limit=0; cases='+str(len(rear_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_HoardVenomvine')
    errors=[];missing=[];hoard_rows=[]
    for mode in ('active','gear_off','off','young'):
        p.reload(baseline)
        try:
            row,bad=_hoard_run(p,room,mode);native_rows.append(row);hoard_rows.append(row);errors.extend(mode+': '+message for message in bad)
        except Unmeasured as error:
            if getattr(error,'native_partial',None):native_rows.append(error.native_partial)
            missing.append(dict(mode=mode,why=str(error)))
    results['hoard']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=hoard_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(hoard_rows),why='Original loose/corpse gear, actual first-seen reload clocks, natural grow-in and a real completed cutter job releasing the same goods; independent look remains required'))
    print('native Hoard worst='+str(len(errors))+'; limit=0; cases='+str(len(hoard_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_QuenchVenomvine')
    errors=[];missing=[];quench_rows=[]
    for mode in ('active','off','young','out_of_reach'):
        p.reload(baseline)
        try:
            row,bad=_quench_run(p,room,mode);native_rows.append(row);quench_rows.append(row);errors.extend(mode+': '+message for message in bad)
        except Unmeasured as error:
            if getattr(error,'native_partial',None):native_rows.append(error.native_partial)
            missing.append(dict(mode=mode,why=str(error)))
    results['quench']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=quench_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(quench_rows),why='Actual fires, original native bursts/Extinguish/foam, completed cleaning/BeatFire and saved full recovery; independent ready/spent sequence look remains required'))
    print('native Quench worst='+str(len(errors))+'; limit=0; cases='+str(len(quench_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_LureVenomvine')
    errors=[];missing=[];lure_rows=[]
    for mode in ('active','fed','unreachable','off','young'):
        p.reload(baseline)
        try:
            row,bad=_lure_run(p,room,mode);native_rows.append(row);lure_rows.append(row);errors.extend(mode+': '+message for message in bad)
        except Unmeasured as error:
            if getattr(error,'native_partial',None):native_rows.append(error.native_partial)
            missing.append(dict(mode=mode,why=str(error)))
    results['lure']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=lure_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(lure_rows),why='Original native herbivore, capped production and actual completed autonomous eating with native item lineage; independent look remains required'))
    print('native Lure worst='+str(len(errors))+'; limit=0; cases='+str(len(lure_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_WeeperVenomvine')
    errors=[];missing=[];weeper_rows=[]
    for mode in ('active','pollution_off','off','young'):
        p.reload(baseline)
        try:
            row,bad=_weeper_run(p,room,staged,mode);native_rows.append(row);weeper_rows.append(row);errors.extend(mode+': '+message for message in bad)
        except Unmeasured as error:
            if getattr(error,'native_partial',None):native_rows.append(error.native_partial)
            missing.append(dict(mode=mode,why=str(error)))
    results['weeper']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=weeper_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(weeper_rows),why='Original natural regional pool/pollution production and saved cumulative counters; independent look remains required'))
    print('native Weeper worst='+str(len(errors))+'; limit=0; cases='+str(len(weeper_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_DrippingVenomvine')
    errors=[];missing=[];dripping_rows=[];p.reload(baseline)
    try:
        dripping_rows,errors,missing=_dripping_family(p,room,baseline);native_rows.extend(dripping_rows)
    except (Unmeasured,ValueError) as error:
        missing.append(dict(why=str(error)))
        if getattr(error,'native_partial',None):native_rows.append(error.native_partial)
    results['dripping']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=dripping_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(dripping_rows),why='Actual UI on/off/on harvests and separate fresh-process startup false/true harvests, same-original regrowth/reload and delivered venom; independent look remains required'))
    results['dripping_harvest']=copy.deepcopy(results['dripping'])
    print('native Dripping worst='+str(len(errors))+'; limit=0; cases='+str(len(dripping_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_SwornVenomvine');errors=[];missing=[];sworn_rows=[];p.reload(baseline)
    try:
        row,errors=_sworn_run(p,room);native_rows.append(row);sworn_rows.append(row)
    except Unmeasured as error:
        missing.append(dict(why=str(error)))
        if getattr(error,'native_partial',None):native_rows.append(error.native_partial)
    results['sworn']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=sworn_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(sworn_rows),why='Real research/sow/recipe/use, player and neutral original subjects, same timed marks and actual expired/spare-off/other-form contact; independent look remains required'))
    print('native Sworn worst='+str(len(errors))+'; limit=0; cases='+str(len(sworn_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_SheddingVenomvine');errors=[];missing=[];shedding_rows=[]
    for mode in ('active','off'):
        p.reload(baseline)
        try:
            row,bad=_shedding_run(p,room,mode);native_rows.append(row);shedding_rows.append(row);errors.extend(bad)
        except Unmeasured as error:
            missing.append(dict(mode=mode,why=str(error)))
            if getattr(error,'native_partial',None):native_rows.append(error.native_partial)
    results['shedding']=dict(value='FAIL' if errors else 'UNMEASURED' if missing else 'CAPTURED',evidence=dict(rows=shedding_rows,offences=errors,missing=missing,worst=len(errors),limit=0,cases=len(shedding_rows),why='Actual native Gale onset/deposition, shipped original-root candidate cells, attributed litter contact and native decay; independent temporal look remains required'))
    print('native Shedding worst='+str(len(errors))+'; limit=0; cases='+str(len(shedding_rows)),flush=True)
    room=next(room for room in staged['rooms'] if room['form']=='RM_CrownVenomvine');errors=[];crown_rows=[];p.reload(baseline)
    try:
        row,errors=_crown_ground_run(p,room,baseline);native_rows.append(row);crown_rows.append(row)
        owner_command=row['owner_command'];missing=['Actual Crown gathering/return flight requires his attendance on the sealed original sidecar.']
    except Unmeasured as error:
        owner_command=room.get('crown_variant',{}).get('owner_command');missing=[str(error)]
    results['crown']=dict(value='FAIL' if errors else 'UNMEASURED',evidence=dict(rows=crown_rows,offences=errors,missing=missing,owner_command=owner_command,worst=len(errors),limit=0,cases=len(crown_rows),why='Zero-tick original grounded resident/cap/busy readings plus shipped Crown kernel/caller links; actual flight remains owner-only'))
    results['crown_mob']=copy.deepcopy(results['crown'])
    print('native Crown grounded worst='+str(len(errors))+'; limit=0; cases='+str(len(crown_rows)),flush=True)
    return results,native_rows


def persist_observations(directory,evidence):
    """Retain exact native packets separately from the normalized verdict."""
    directory=Path(directory).resolve();directory.mkdir(parents=True,exist_ok=True);files={}
    groups=dict(raw=dict(map=evidence['map'],contact=evidence['raw'],travel=evidence['travel_raw']),
                observations=dict(rows=evidence['rows'],traversals=evidence['traversals']))
    if evidence.get('forms') is not None:groups['forms']=evidence['forms']
    for key,value in groups.items():
        raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode();digest=hashlib.sha256(raw).hexdigest()
        path=directory/(key+'_'+digest[:16]+'.json')
        if path.exists():need(path.read_bytes()==raw,'original native artifact changed: '+str(path))
        else:
            with path.open('xb') as stream:stream.write(raw)
        files[key]=dict(path=str(path),sha256=digest)
    return files


def read(session,staged):
    p=Port(session,staged['rect']);baseline='LS_vines_'+str(staged['map']);p.save(baseline)
    rows=[];raw=[];bad=[];traversals=[];travel_raw=[];form_rows=[]
    regimes=('baseline','contact_off','zero','nonlethal')
    try:
        for regime in regimes:
            p.reload(baseline)
            with p.settings(modEnabled=True,**SPECIAL),p.hazards(contactVenomEnabled=regime!='contact_off',
                    contactVenomScratchMultiplier=0. if regime=='zero' else 1.,hazardDamageMultiplier=1.,
                    contactVenomLethal=regime!='nonlethal'):
                roles={}
                for i,room in enumerate(staged['rooms']):
                    for j,lane in enumerate(room['lanes']):
                        roles[f'p{i}_{j}']=lane['resident_plant'];roles[f'r{i}_{j}']=lane['actors']['resident']
                        roles[f'ip{i}_{j}']=lane['immune_plant'];roles[f'ir{i}_{j}']=lane['actors']['immune']
                with capture(p,'vine_contact_'+regime,roles.values()):
                    before=native(p);need(before['map']==staged['map'],'original contact map replaced')
                    p.advance(60);after=native(p)
                    need(after['map']==before['map'] and after['tick']-before['tick']==60,'native contact clock/map changed outside phase')
                    packet=observation(p,'Events')
                    raw.append(dict(regime=regime,before=before,after=after,packet=packet))
                    for room in staged['rooms']:
                        for lane in room['lanes']:
                            for cohort,plant_key in (('resident','resident_plant'),('immune','immune_plant')):
                                plant=one(before,'plants',lane[plant_key]);pawn=lane['actors'][cohort]
                                props=plant['properties'];counter='marked_passes' if props['path']=='marked' else 'shared_passes'
                                row=dict(form=room['form'],name=regime+'_'+lane['name']+'_'+cohort,plant=plant['id'],pawn=pawn,
                                    body=one(before,'pawns',pawn)['body'],growth=plant['growth'],properties=props,settings=before['settings'],
                                    before=one(before,'pawns',pawn),after=one(after,'pawns',pawn),tick_from=before['tick'],tick_to=after['tick'],
                                    opportunities=after[counter]-before[counter],hits=[e for e in packet['events'] if e['kind']=='damage' and e.get('source')==plant['id'] and e.get('target')==pawn])
                                need(cohort!='immune' or row['before']['immune'] is True,'native immunity control is not actually immune')
                                faults=contact_faults(row);rows.append(row);bad.extend(row['form']+'/'+row['name']+': '+why for why in faults)
        traversals,travel_raw,travel_bad=_traversal(p,staged,baseline);bad.extend(travel_bad)
        special,form_rows=_special_readings(p,staged,baseline)
        evidence=dict(map=staged['map'],rows=rows,raw=raw,traversals=traversals,travel_raw=travel_raw,forms=form_rows)
        files=persist_observations(Path(session.run_dir)/'vine_rooms'/str(staged['map']),evidence)
        result=dict(value='FAIL' if bad else 'CAPTURED',evidence=dict(files=files,worst=len(bad),limit=0,cases=len(rows)+len(traversals),offences=bad,rows=rows,raw=raw,
            traversals=traversals,travel_raw=travel_raw,why='Original native contacts and matched physical-band travel; visual judgment still required'))
        print(f"native vine contact worst={len(bad)}; limit=0; cases={len(rows)}",flush=True)
        readings={bar:copy.deepcopy(result) for bar in BASE_BARS}
        readings.update(special)
        hollow_bad=hollow_faults(rows,traversals)
        readings['hollow']=dict(value='FAIL' if hollow_bad else 'CAPTURED',evidence=dict(files=files,worst=len(hollow_bad),limit=0,cases=sum(r['form']=='RM_HollowVenomvine' for r in traversals),offences=hollow_bad,why='Loaded wider Hollow band, actual original-body matched passage and no contact; independent galleries look remains required'))
        readings['hollow_passage']=copy.deepcopy(readings['hollow'])
        return readings
    finally:
        try:persist_observations(Path(session.run_dir)/'vine_rooms'/str(staged['map']),dict(map=staged['map'],rows=rows,raw=raw,traversals=traversals,travel_raw=travel_raw,forms=form_rows))
        finally:p.reload(baseline)
