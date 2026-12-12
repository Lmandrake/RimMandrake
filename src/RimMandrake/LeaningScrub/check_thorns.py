"""Twitcher/Thornhold observation predicates. No game calls or synthetic live evidence.

Collection contract and declared range: version/evidence/thorns_live.md and
thorns_range.md. Field names below are normalized records, not reflection paths.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
ARMS = {
    'twitcher': ('cycle','off','master_off','young','downed','dead','airborne','outside','edge','multiple','tuned','zero'),
    'thornhold_quill': ('combat','hunting','ordinary','blocked'),
    'thornhold_den': ('near','boundary','off','master_off','den_off','far','passerby','no_den','blocked',
                     'tamed','downed','nonviolent','departure','attacker_downed','despawn','reload','plant_lost'),
}
BARS = {'twitcher':['twitcher'], 'thornhold_quill':['thornhold_quill','thornhold_quills'],
        'thornhold_den':['thornhold_den','thornhold_den_stand']}
FIELDS = {
    'twitcher': 'master enabled growth min_growth recovery_ticks recovery_factor damage_factor at_map_edge grounded alive standing distance victims natural hits states reload_tick saved_ready loaded_ready ready_after',
    'thornhold_quill': 'target body_size armor hunting tool damage_def source damage wound_delta venom_before venom_after venom_source contact_hits natural event_tick',
    'thornhold_den': 'master enabled den_enabled wild standing candidates search_radius den home attacker passerby hit_source external distance den_cell actor_cell attacker_cell stand_radius damage_hook direct_start state target aggression_targets recovery_reason recovered return_before return_after saved_den loaded_den released_den natural',
}


class Missing(ValueError):
    """An absent or unreadable observation never establishes a product failure or pass."""


def need(condition, why):
    if not condition:raise ValueError(why)


def number(value):
    return type(value) in (int,float) and math.isfinite(value)


def text(value):
    return isinstance(value,str) and bool(value.strip())


def close(a,b):
    # Float serialization tolerance; not a permissible gameplay deviation.
    return number(a) and number(b) and math.isclose(a,b,rel_tol=1e-6,abs_tol=1e-6)


def fields(row, names):
    if not isinstance(row,dict) or any(k not in row for k in names.split()):
        raise Missing('missing observation fields: '+names)


def flags(row, **expected):
    for key,value in expected.items():
        need(type(row[key]) is bool and row[key] is value,'wrong '+key+' regime')


def numeric(row, names, low=0):
    for key in names.split():need(number(row[key]) and row[key]>=low,'unreadable '+key)


def twitcher(a):
    n=a['name'];positive=n in ('cycle','edge','multiple','tuned','zero')
    flags(a,master=n!='master_off',enabled=n!='off',grounded=n!='airborne',alive=n!='dead',
          standing=n!='downed',at_map_edge=n=='edge',natural=True)
    numeric(a,'growth min_growth recovery_ticks recovery_factor damage_factor distance')
    need(0<=a['growth']<=1 and a['min_growth']==.5,'wrong growth range/threshold')
    need((a['growth']<a['min_growth']) if n=='young' else a['growth']>=a['min_growth'],'wrong growth regime')
    need(a['recovery_ticks']==2500 and .25<=a['recovery_factor']<=4,'wrong recovery regime')
    need((.25<=a['damage_factor']<=3) if n=='tuned' else a['damage_factor']==(0 if n=='zero' else 1),'wrong damage regime')
    need(a['distance']==(2 if n=='outside' else 1),'wrong contact regime')
    need(isinstance(a['victims'],list) and len(a['victims'])==(2 if n=='multiple' else 1)
         and all(text(v) and v!=a['actor'] for v in a['victims'])
         and len(set(a['victims']))==len(a['victims']),'missing distinct victims')
    need(isinstance(a['hits'],list) and isinstance(a['states'],list),'missing event/state streams')
    need(all(type(a[k]) is int for k in ('saved_ready','loaded_ready','ready_after')),'unreadable recovery clock')
    if not positive:
        need(not a['hits'] and not a['states'] and a['reload_tick'] is None and
             a['saved_ready']==a['loaded_ready']==a['ready_after']==-1,'excluded arm struck or changed clock')
        return
    need(len(a['hits'])==2,'missing recovered lash or repeated spent lash')
    duration=max(60,round(a['recovery_ticks']*a['recovery_factor']))
    first,second=a['hits']
    for hit in a['hits']:
        fields(hit,'tick source target damage_def amount')
        need(type(hit['tick']) is int and a['tick_from']<hit['tick']<=a['tick_to'],'hit outside phase')
        need(hit['source']==a['actor'] and hit['target'] in a['victims'] and
             hit['damage_def']=='RM_VenomvineScratch','unattributed lash damage')
        need(close(hit['amount'],8*a['damage_factor']),'wrong lash amount')
    ready=first['tick']+duration
    need(ready<=second['tick'] and second['tick']-ready<=30,'recovery did not bound the next observed opportunity')
    need(a['saved_ready']==a['loaded_ready']==ready and a['ready_after']==second['tick']+duration,
         'saved/reloaded recovery clock changed')
    need(type(a['reload_tick']) is int and first['tick']<a['reload_tick']<ready,'reload outside spent interval')
    need(len(a['states'])==4,'missing poised/spent/boundary states')
    before,spent,boundary,recovered=a['states']
    for state in a['states']:
        fields(state,'tick ready_tick inspect pose')
        need(type(state['tick']) is int and a['tick_from']<=state['tick']<=a['tick_to'],'state outside phase')
        need(type(state['ready_tick']) is int,'unreadable state clock')
    need(before['tick']<first['tick'] and before['ready_tick']<=before['tick'],'initial stand not ready')
    need(first['tick']<spent['tick']<ready and boundary['tick']==ready-1 and recovered['tick']==ready,
         'missing exact recovery boundary')
    need(all(s['ready_tick']==ready for s in (spent,boundary,recovered)),'state clock disagrees with saved clock')
    for state in (before,recovered):
        need(state['inspect']=='Poised to strike.' and state['pose']=='poised','ready inspect and pose disagree')
    for state in (spent,boundary):
        need(isinstance(state['inspect'],str) and state['inspect'].startswith('Spent, drooping:') and
             state['pose']=='drooping','spent inspect and visible droop disagree')


def quill(a):
    n=a['name']
    numeric(a,'body_size armor damage wound_delta venom_before venom_after')
    need(a['body_size']>0,'invalid body size')
    flags(a,hunting=n=='hunting',natural=True)
    need(text(a['target']) and a['target']!=a['actor'] and a['source']==a['actor'],'wrong melee source/target')
    need(a['tool']==('Scratch' if n=='ordinary' else 'RM_ThornholdQuillLash') and
         a['damage_def']==('Scratch' if n=='ordinary' else 'RM_ThornholdQuill'),'wrong real combat tool/damage path')
    need(type(a['event_tick']) is int and a['tick_from']<a['event_tick']<=a['tick_to'],'no timed melee event')
    need(a['contact_hits']==[],'nearby contact venom confounds quill attribution')
    need(a['damage']==0 if n=='blocked' else a['damage']>0,'wrong penetrated/blocked damage regime')
    need(a['armor']>0 if n=='blocked' else a['armor']==0,'wrong armor regime')
    need(close(a['wound_delta'],a['damage']),'melee event lacks matching wound')
    damage_def=ET.parse(HERE/'Defs/DamageDefs/RM_LeaningScrub_FaunaDamage.xml').getroot()
    definition=next(d for d in damage_def.findall('DamageDef') if d.findtext('defName')=='RM_ThornholdQuill')
    extra=definition.find('additionalHediffs/li')
    need(extra.findtext('hediff')=='RM_VenomvineVenom' and
         extra.findtext('victimSeverityScalingByInvBodySize')=='true' and
         definition.findtext('applyAdditionalHediffsIfHuntingForFood')=='false','unrecognized shipped quill contract')
    rate=float(extra.findtext('severityPerDamageDealt'))
    need(number(rate) and rate>0,'invalid shipped venom rate')
    expected=rate*a['damage']/a['body_size'] if n=='combat' else 0
    need(close(a['venom_after']-a['venom_before'],expected),'quill venom missing, fabricated or wrong dose')
    need(a['venom_source']==(a['actor'] if expected>0 else None),'venom has wrong origin')


def den(a):
    n=a['name'];positive=n in ('near','boundary','departure','attacker_downed','despawn','reload','plant_lost')
    has_den=n not in ('no_den','blocked','den_off','master_off')
    flags(a,master=n!='master_off',enabled=n!='off',den_enabled=n!='den_off',wild=n!='tamed',
          standing=n!='downed',external=n not in ('nonviolent','passerby'),damage_hook=n!='passerby',
          direct_start=False,natural=True,recovered=True,released_den=n in ('plant_lost','master_off','den_off'))
    numeric(a,'search_radius distance stand_radius return_before return_after')
    need(a['search_radius']==30 and a['stand_radius']==6,'wrong shipped den radii')
    for key in ('den_cell','actor_cell','attacker_cell'):
        need(isinstance(a[key],list) and len(a[key])==2 and all(type(v) is int for v in a[key]),'unreadable integer den/attacker cells')
    square=sum((x-y)**2 for x,y in zip(a['den_cell'],a['actor_cell']))
    need(close(a['distance'],math.sqrt(square)),'reported den distance disagrees with actual cells')
    need(square==(36 if n=='boundary' else 37 if n=='far' else 4),'wrong inside/boundary/outside regime')
    need(text(a['attacker']) and text(a['passerby']) and len({a['actor'],a['attacker'],a['passerby']})==3,
         'missing distinct actor/attacker/passerby')
    need(a['hit_source']==(None if n=='passerby' else a['attacker']),'unattributed external hit')
    need(isinstance(a['candidates'],list),'missing den candidate census')
    candidates=[];ids=[]
    for c in a['candidates']:
        fields(c,'id distance reachable')
        need(text(c['id']) and number(c['distance']) and c['distance']>=0 and type(c['reachable']) is bool,
             'unreadable den candidate')
        ids.append(c['id'])
        if c['reachable'] and c['distance']<=a['search_radius']:candidates.append(c)
    need(len(set(ids))==len(ids),'duplicate den candidate')
    need(bool(candidates) if has_den or n in ('den_off','master_off') else not candidates,'wrong reachable-den regime')
    if has_den:
        nearest=min(c['distance'] for c in candidates)
        need(a['den'] in {c['id'] for c in candidates if c['distance']==nearest} and a['home']==a['den'],
             'den/home not nearest reachable vine')
    else:need(a['den'] is None and text(a['home']),'unexpected den or missing fallback home')
    need(a['saved_den']==a['loaded_den']==a['den'],'den lost or changed on reload')
    need(a['state']==('RM_ThornholdStand' if positive else None) and
         a['target']==(a['attacker'] if positive else None) and
         a['aggression_targets']==([a['attacker']] if positive else []),'stand absent, injected or attacks unrelated passerby')
    reason=n if n in ('departure','attacker_downed','despawn','plant_lost') else 'withdrawal'
    need(a['recovery_reason']==reason,'wrong recovery condition')
    if positive:need(a['return_after']<a['return_before'],'pursuit never ends or no return toward home')


def offences(kind, arms):
    """Return named violations; missing evidence is prefixed UNMEASURED."""
    bad=[]
    try:
        if kind not in ARMS or not isinstance(arms,list):raise Missing('unknown scene or missing arms')
        if not all(isinstance(a,dict) and text(a.get('name')) for a in arms):raise Missing('malformed arms')
        if len(arms)!=len(ARMS[kind]) or {a['name'] for a in arms}!=set(ARMS[kind]):
            raise Missing('missing or duplicate regimes')
        for a in arms:
            try:
                fields(a,'name actor tick_from tick_to phases '+FIELDS[kind])
                need(text(a['actor']),'missing actor identity')
                if type(a['tick_from']) is not int or type(a['tick_to']) is not int:
                    raise Missing('unreadable scene phase clock')
                need(0<=a['tick_from']<a['tick_to']<=2147483647,'invalid scene phase clock')
                need(isinstance(a['phases'],list) and a['phases'],'missing observation phases')
                cursor=a['tick_from']
                for phase in a['phases']:
                    need(isinstance(phase,list) and len(phase)==2 and all(type(v) is int for v in phase) and
                         phase[0]==cursor and 0<phase[1]-phase[0]<=6000,'invalid or gapped scene phase')
                    cursor=phase[1]
                need(cursor==a['tick_to'] and a['tick_to']-a['tick_from']>=6000,'incomplete observation phases')
                {'twitcher':twitcher,'thornhold_quill':quill,'thornhold_den':den}[kind](a)
            except Missing as ex:bad.append('UNMEASURED '+a['name']+': '+str(ex))
            except (ValueError,TypeError,KeyError,IndexError,StopIteration,AttributeError,OverflowError) as ex:
                bad.append(a['name']+': '+str(ex))
    except Missing as ex:bad.append('UNMEASURED '+str(ex))
    return bad


def sealed_look(kind, packet):
    path=str(ROOT/'src/RimMandrake/rimflow')
    if path not in sys.path:sys.path.insert(0,path)
    import judge_beside as J
    bars=set(BARS[kind])
    for r in J.read_sealed_verdicts(str(ROOT),'LeaningScrub'):
        passed={p.get('clause') if isinstance(p,dict) else p for p in r.get('passed',[])}
        if (J.valid_seal(r) and not r.get('void') and r.get('look_id')==packet['look_id'] and
            r.get('kind')=='live_game' and r.get('scene')=='sc_'+kind and r.get('scene_fp')==packet['scene_fp'] and
            bars.issubset(r.get('scope') or []) and bars.issubset(passed) and
            J.picture_look_valid(r,packet['build'],packet['mod_list_hash'])):return True
    return False


def evaluate(kind, path):
    result=dict(outcome='UNMEASURED',worst=None,limit=0,cases=0)
    if not path:return dict(result,why='no LSCRUB_THORNS_EVIDENCE packet; gated live pass required')
    try:
        path=Path(path);packet=json.loads(path.read_text())
        need(packet['scene']=='sc_'+kind,'wrong scene packet')
        need(all(text(packet[k]) for k in ('build','mod_list_hash','look_id','scene_fp')),'missing live identity')
        source=(path.parent/packet['observations']).resolve()
        need(source.is_relative_to(path.parent.resolve()) and source!=path.resolve(),'observation path escapes packet')
        raw=source.read_bytes()
        need(hashlib.sha256(raw).hexdigest()==packet['sha256'],'changed original observations')
        arms=json.loads(raw);bad=offences(kind,arms)
        result.update(worst=len(bad),cases=len(arms) if isinstance(arms,list) else 0)
        if bad:return dict(result,outcome='UNMEASURED' if all(b.startswith('UNMEASURED') for b in bad) else 'FAIL',why='; '.join(bad))
        if not sealed_look(kind,packet):return dict(result,why='no matching sealed live-game look')
        return dict(result,outcome='PASS',why='captured observations and explicit sealed bar verdicts agree')
    except (OSError,UnicodeError,ValueError,KeyError,TypeError,AttributeError,ImportError,ET.ParseError) as ex:
        return dict(result,why='unreadable evidence: '+str(ex))
