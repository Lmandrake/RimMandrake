"""Captured-observation predicates for contact bands, Walking and Weeper.

Normalized record names are not bridge reflection paths. Range and collection:
version/evidence/vines/{range,live}.md. No staging or gameplay implementation.
"""
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[3]
FORMS=('RM_VenomvineThicket',)+tuple('RM_'+n+'Venomvine' for n in (
    'Dripping','Twitcher','Hollow','Crown','Rearing','Walking','Hoard','Quench','Sworn',
    'Shedding','Strangler','Weeper','Sleeper'))+('RM_SleeperVenomvineAwake','RM_LureVenomvine')
CONTACT_REGIMES=('baseline','young','armed','smothered','immune','airborne','contact_off','pass_off','zero','nonlethal')
WALK_REGIMES=('natural','trim','connected','off','master_off','no_onset','cap','roof','zone','floor','building','plant','edge')
WEEP_REGIMES=('active','off','master_off','young','pollution_off','capped','edge')
BARS={'vine_contact':['vine_contact','vine_hazard'],'walking':['walking'],'weeper':['weeper']}
FIELDS={
    'vine_contact':'form path free block min_growth body growth contact_enabled pass_enabled grounded immune smothered marked multiplier lethal band crossed path_cells lane bare_ticks travel_ticks resident residence_ticks scratch_amount hits wound_delta venom_delta venom_source dead venom_after lethal_severity',
    'walking':'master enabled cap trimmed connected_smother wind steps',
    'weeper':'master enabled pollution_enabled growth center cap before pools pollution opportunities saved loaded reload_tick after post_pools post_opportunities post_pollution cleaned description hazard_source contact_damage large_blocked',
}


class Missing(ValueError):
    """Absent observations do not decide the mod."""


def need(condition, why):
    if not condition:raise ValueError(why)


def fields(row,names):
    if not isinstance(row,dict) or any(k not in row for k in names.split()):raise Missing('missing fields: '+names)


def number(v):return type(v) in (int,float) and math.isfinite(v)
def text(v):return isinstance(v,str) and bool(v.strip())
def close(a,b):return number(a) and number(b) and math.isclose(a,b,rel_tol=1e-6,abs_tol=1e-6)
def cell(v):return isinstance(v,list) and len(v)==2 and all(type(x) is int for x in v)


def numeric(a,names,low=0):
    for k in names.split():need(number(a[k]) and a[k]>=low,'unreadable '+k)


def flags(a,**values):
    for k,v in values.items():need(type(a[k]) is bool and a[k] is v,'wrong '+k+' regime')


def sizes(free,block):
    # The locked common ladder plus near/at/far sides of each effective threshold.
    values={.79,.8,1.,1.5,1.51}
    for threshold in (free,block):
        if threshold is not None:values.update(round(threshold+d,5) for d in (-.00001,0,.00001))
    return sorted(values)


def band(body,free,block,enabled):
    if not enabled or block is None:return 'free'
    return 'blocked' if body>block else 'thread' if body>free else 'free'


def contact(a):
    n=a['name'];form=a['form']
    numeric(a,'body growth multiplier bare_ticks residence_ticks wound_delta venom_delta venom_after lethal_severity')
    need(form in FORMS and n in CONTACT_REGIMES,'unknown form/regime')
    path='none' if form in ('RM_HollowVenomvine','RM_SleeperVenomvine') else 'marked' if form in ('RM_WalkingVenomvine','RM_SwornVenomvine') else 'shared'
    need(a['path']==path,'wrong effective contact component')
    need(a['block'] is None if form=='RM_SleeperVenomvine' else a['block']==1.5,'wrong barrier component/strict block threshold')
    need(a['free'] is None if form=='RM_SleeperVenomvine' else number(a['free']) and (a['free']>.8 if form=='RM_HollowVenomvine' else close(a['free'],.8)),'wrong effective free band')
    need(a['min_growth'] is None if path=='none' else close(a['min_growth'],.2 if form=='RM_SwornVenomvine' else .5),'wrong arming threshold or absent comp')
    threshold=a['min_growth'] or .5
    need(0<=a['growth']<=1 and (a['growth']<threshold if n=='young' else a['growth']==threshold if n=='armed' else a['growth']>=threshold),'wrong growth regime')
    flags(a,contact_enabled=n!='contact_off',pass_enabled=n!='pass_off',grounded=n!='airborne',immune=n=='immune',
          smothered=n=='smothered',marked=False,lethal=n!='nonlethal',dead=False)
    need(a['multiplier']==(0 if n=='zero' else 1) and a['scratch_amount']==(None if path=='none' else 3),'wrong damage controls')
    expected=band(a['body'],a['free'],a['block'],a['pass_enabled'])
    need(a['band']==expected and type(a['crossed']) is bool and a['crossed']==(expected!='blocked'),'wrong crossing/band')
    need(cell(a['lane']) and isinstance(a['path_cells'],list) and all(cell(c) for c in a['path_cells']),'unreadable actual path')
    if expected=='blocked':
        need(a['lane'] not in a['path_cells'] and a['travel_ticks'] is None,'blocked actor traversed the lane')
    else:
        need(a['lane'] in a['path_cells'] and len(a['path_cells'])>=3,'no actual authorized traversal')
        need(number(a['travel_ticks']) and a['bare_ticks']>0 and a['travel_ticks']>=a['bare_ticks'],'missing matched travel measurement')
        if expected=='thread':need(a['travel_ticks']>a['bare_ticks'],'threading has no movement cost')
    # Residence is separate from crossing, so the blocked-body rows still test contact.
    need(text(a['resident']) and a['resident']!=a['actor'] and a['residence_ticks']>=30,'missing isolated residence opportunity')
    hurts=path!='none' and a['growth']>=a['min_growth'] and n not in ('immune','airborne','contact_off','zero') and not(path=='marked' and n=='smothered')
    need(isinstance(a['hits'],list),'unreadable damage stream')
    if hurts:
        need(len(a['hits'])==1,'missing or repeated initial scratch')
        h=a['hits'][0];fields(h,'source target damage_def amount tick')
        need(h['source']==a['actor'] and h['target']==a['resident'] and h['damage_def']=='RM_VenomvineScratch','wrong scratch attribution')
        need(close(h['amount'],a['scratch_amount']*a['multiplier']) and type(h['tick']) is int and a['tick_from']<h['tick']<=a['tick_to'],'wrong scratch amount/time')
        need(a['wound_delta']>0 and a['venom_delta']>0 and a['venom_source']==a['actor'],'missing attributed wound/venom')
        if n=='nonlethal':need(0<a['venom_after']<a['lethal_severity'],'nonlethal crossing killed or lost venom')
    else:need(not a['hits'] and a['wound_delta']==a['venom_delta']==0 and a['venom_source'] is None,'excluded contact injured actor')


def walking(a):
    n=a['name'];positive=n in ('natural','trim','edge','connected')
    flags(a,master=n!='master_off',enabled=n!='off',trimmed=n=='trim',connected_smother=n=='connected')
    need(type(a['cap']) is int and a['cap']>=0,'invalid cap')
    need(isinstance(a['wind'],list) and len(a['wind'])==2 and all(number(v) for v in a['wind']) and close(sum(v*v for v in a['wind']),1),'unreadable wind')
    need(isinstance(a['steps'],list) and len(a['steps'])==2,'two distinct onsets not observed')
    previous=a['tick_from'];ids=[]
    for s in a['steps']:
        fields(s,'tick was_gale is_gale direct before after spawns tail_trials protected_before protected_after smothered_ids available')
        need(type(s['tick']) is int and previous<s['tick']<=a['tick_to'],'nonmonotone onset clock');previous=s['tick']
        flags(s,was_gale=False,is_gale=n!='no_onset',direct=False,available=True)
        need(all(type(s[k]) is int and s[k]>=0 for k in ('before','after')),'unreadable map census')
        need(isinstance(s['spawns'],list) and isinstance(s['tail_trials'],list),'missing event streams')
        need(isinstance(s['protected_before'],list) and s['protected_before'] and s['protected_before']==s['protected_after'],'developed-ground protection changed')
        need(s['smothered_ids']==(['front'] if n=='connected' else []),'wrong connected claim')
        if positive:need(bool(s['spawns']),'no onset/trim recovery or separate positive stand')
        else:need(not s['spawns'],'excluded stand advanced')
        need(s['before']+len(s['spawns'])<=a['cap'] or not s['spawns'],'new runners exceed cap before tail removal')
        if n=='cap':need(s['before']>=a['cap'],'cap control did not reach cap')
        for spawn in s['spawns']:
            fields(spawn,'id source at from_cell growth')
            need(text(spawn['id']) and text(spawn['source']) and spawn['source'] not in s['smothered_ids'],'connected smother escaped')
            need(cell(spawn['at']) and cell(spawn['from_cell']),'unreadable runner coordinates')
            dx,dz=[x-y for x,y in zip(spawn['at'],spawn['from_cell'])]
            # The shipped RM_LeanKernel.Step rounds both coordinates to cells.
            need(any((dx,dz)==(round(a['wind'][0]*k),round(a['wind'][1]*k)) for k in (1,2)),
                 'runner outside bounded downwind grid step')
            need(close(spawn['growth'],.05),'front not a safe young runner');ids.append(spawn['id'])
        killed=0
        if n in ('natural','trim','edge'):need(bool(s['tail_trials']),'production tail opportunities unobserved')
        for t in s['tail_trials']:
            fields(t,'id growth stand_cells exposed draw destroyed cane')
            numeric(t,'growth draw cane')
            need(text(t['id']) and type(t['stand_cells']) is int and t['stand_cells']>=1 and type(t['exposed']) is bool and 0<=t['draw']<1,'unreadable tail decision')
            dies=positive and t['growth']>=.999 and t['stand_cells']>1 and t['exposed'] and t['draw']<.5
            flags(t,destroyed=dies)
            need(t['cane']==(10 if dies else 0),'tail cane does not match production rule')
            killed+=dies
        need(s['after']==s['before']+len(s['spawns'])-killed,'map census disagrees with runner/tail events')
    need(len(ids)==len(set(ids)),'reused runner identity across onsets')


def weeper(a):
    n=a['name'];active=n not in ('off','master_off','young')
    flags(a,master=n!='master_off',enabled=n!='off',pollution_enabled=n!='pollution_off',large_blocked=n!='master_off')
    need(number(a['growth']) and 0<=a['growth']<=1 and (a['growth']<.5 if n=='young' else a['growth']>=.5),'wrong growth regime')
    need(cell(a['center']) and cell(a['cleaned']),'unreadable ground coordinates')
    need(a['cap']==12 and all(type(a[k]) is int and 0<=a[k]<=a['cap'] for k in ('before','saved','loaded','after')),'invalid cumulative budget')
    need(a['saved']==a['loaded'],'reload reset cumulative pollution')
    need(a['before']==(12 if n=='capped' else 0),'wrong initial pollution budget')
    need(type(a['reload_tick']) is int and a['tick_from']<a['reload_tick']<a['tick_to'],'missing reload boundary')
    need(a['hazard_source']==a['actor'] and number(a['contact_damage']) and (a['contact_damage']==0 if n=='young' else a['contact_damage']>0),'shared contact lost, unsafe young contact or misattributed')
    need(text(a['description']) and not re.search(r'safe\s+passage|pass\s+safely|harmless',a['description'],re.I),'description contradicts shared hazards')
    counter=a['before']
    for prefix,start,end in (('',a['tick_from'],a['reload_tick']),('post_',a['reload_tick'],a['tick_to'])):
        opportunities=a[prefix+'opportunities'];pools=a[prefix+'pools'];pollution=a[prefix+'pollution']
        need(isinstance(opportunities,list) and opportunities and isinstance(pools,list) and isinstance(pollution,list),'missing opportunity/output streams')
        expected=[];last=start
        for o in opportunities:
            fields(o,'tick cell in_bounds walkable draw')
            need(type(o['tick']) is int and last<o['tick']<=end,'invalid long-tick observation order');last=o['tick']
            need(cell(o['cell']) and number(o['draw']) and 0<=o['draw']<1 and type(o['in_bounds']) is bool and type(o['walkable']) is bool,'unreadable opportunity')
            need(0<sum((x-y)**2 for x,y in zip(o['cell'],a['center']))<=4,'pool outside radius')
            if active and o['draw']<.1 and o['in_bounds'] and o['walkable']:expected.append(o)
        need(len(pools)==len(expected),'pool output missing or exceeds valid opportunities')
        if active and not expected:raise Missing('no successful natural pool opportunity in declared window')
        for p,o in zip(pools,expected):
            fields(p,'tick cell in_bounds walkable draw filth')
            need(all(p[k]==o[k] for k in ('tick','cell','in_bounds','walkable','draw')) and p['filth']=='RM_VenomPool','pool not tied to a natural opportunity')
        if not active or not a['pollution_enabled'] or counter==a['cap']:
            need(not pollution,'disabled/capped stand added pollution')
        seen=set()
        for p in pollution:
            fields(p,'tick cell was_polluted count')
            need(p['was_polluted'] is False and any(p['tick']==o['tick'] and p['cell']==o['cell'] for o in expected),'pollution without successful clean opportunity')
            key=(p['tick'],tuple(p['cell']))
            need(key not in seen,'duplicate pollution event');seen.add(key)
            counter+=1
            need(counter<=a['cap'] and p['count']==counter,'lifetime pollution cap/count broken')
        if active and a['pollution_enabled'] and counter<a['cap']:
            # All opportunities in these arms target known clean cells; each must spend budget.
            need(len(pollution)==min(len(expected),a['cap']-(a['before'] if not prefix else a['loaded'])),'clean successful opportunities did not pollute')
        need(counter==(a['saved'] if not prefix else a['after']),'recorded count disagrees with output')
    if active and a['pollution_enabled']:need(a['after']==a['cap'],'cumulative cap not exercised through cleanup/reload')


def offences(kind,arms):
    bad=[]
    try:
        if kind not in BARS or not isinstance(arms,list) or not arms:raise Missing('unknown scene or no observations')
        if kind=='vine_contact':
            required=set();seen=set();metadata={}
            for a in arms:
                fields(a,'form name body free block')
                if (a['free'] is not None and (not number(a['free']) or a['free']<0)) or (a['block'] is not None and not number(a['block'])):raise Missing('unreadable loaded thresholds')
                meta=(a['free'],a['block'])
                if a['form'] in metadata:need(metadata[a['form']]==meta,'inconsistent loaded form thresholds')
                metadata[a['form']]=meta
                # Normalize only the requested matrix label; band comparisons retain actual floats.
                label=round(a['body'],5)
                for threshold in (a['free'],a['block']):
                    if threshold is not None and label==round(threshold,5):
                        need(a['body']==threshold,'threshold equality witness replaced by a neighboring body size')
                key=(a['form'],label,a['name']);need(key not in seen,'duplicate form/size/regime');seen.add(key)
            if set(metadata)!=set(FORMS):raise Missing('not every loaded form observed')
            for form,(free,block) in metadata.items():required.update((form,s,n) for s in sizes(free,block) for n in CONTACT_REGIMES)
            if seen!=required:raise Missing('missing per-form threshold/regime rows')
        else:
            names=WALK_REGIMES if kind=='walking' else WEEP_REGIMES
            if any(not isinstance(a,dict) or not text(a.get('name')) for a in arms):raise Missing('malformed arms')
            if len(arms)!=len(names) or {a['name'] for a in arms}!=set(names):raise Missing('missing or duplicate regimes')
        for a in arms:
            try:
                fields(a,'name actor tick_from tick_to phases natural '+FIELDS[kind])
                need(text(a['actor']),'missing actor identity');flags(a,natural=True)
                if not all(type(a[k]) is int for k in ('tick_from','tick_to')):raise Missing('unreadable phase clock')
                need(0<=a['tick_from']<a['tick_to']<=2147483647,'invalid engine clock')
                if not isinstance(a['phases'],list) or not a['phases']:raise Missing('missing phases')
                cursor=a['tick_from']
                for phase in a['phases']:
                    need(isinstance(phase,list) and len(phase)==2 and all(type(v) is int for v in phase) and phase[0]==cursor and 0<phase[1]-phase[0]<=6000,'gapped/unbounded phase');cursor=phase[1]
                need(cursor==a['tick_to'] and cursor-a['tick_from']>=6000,'truncated observation')
                {'vine_contact':contact,'walking':walking,'weeper':weeper}[kind](a)
            except Missing as ex:bad.append('UNMEASURED '+str(a.get('name'))+': '+str(ex))
            except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError) as ex:bad.append(str(a.get('name'))+': '+str(ex))
    except Missing as ex:bad.append('UNMEASURED '+str(ex))
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError) as ex:bad.append('UNMEASURED unreadable matrix: '+str(ex))
    return bad


def sealed_look(kind,packet):
    path=str(ROOT/'src/RimMandrake/rimflow')
    if path not in sys.path:sys.path.insert(0,path)
    import judge_beside as J
    bars=set(BARS[kind])
    for r in J.read_sealed_verdicts(str(ROOT),'LeaningScrub'):
        passed={p.get('clause') if isinstance(p,dict) else p for p in r.get('passed',[])}
        if (J.valid_seal(r) and not r.get('void') and r.get('look_id')==packet['look_id'] and r.get('kind')=='live_game'
            and r.get('scene')=='sc_'+kind and r.get('scene_fp')==packet['scene_fp'] and bars.issubset(r.get('scope') or [])
            and bars.issubset(passed) and J.picture_look_valid(r,packet['build'],packet['mod_list_hash'])):return True
    return False


def evaluate(kind,path):
    result=dict(outcome='UNMEASURED',worst=None,limit=0,cases=0)
    if not path:return dict(result,why='no LSCRUB_VINES_EVIDENCE packet; gated live pass required')
    try:
        path=Path(path);packet=json.loads(path.read_text())
        need(packet['scene']=='sc_'+kind,'wrong scene packet')
        need(all(text(packet[k]) for k in ('build','mod_list_hash','look_id','scene_fp')),'missing live identity')
        source=(path.parent/packet['observations']).resolve()
        need(source.is_relative_to(path.parent.resolve()) and source!=path.resolve(),'observation path escapes packet')
        raw=source.read_bytes();need(hashlib.sha256(raw).hexdigest()==packet['sha256'],'changed original observations')
        arms=json.loads(raw);bad=offences(kind,arms)
        result.update(worst=len(bad),cases=len(arms) if isinstance(arms,list) else 0)
        if bad:return dict(result,outcome='UNMEASURED' if all(b.startswith('UNMEASURED') for b in bad) else 'FAIL',why='; '.join(bad))
        if not sealed_look(kind,packet):return dict(result,why='no matching sealed live-game look')
        return dict(result,outcome='PASS',why='original observations and explicit sealed bar verdicts agree')
    except (OSError,UnicodeError,ValueError,KeyError,TypeError,AttributeError,ImportError) as ex:return dict(result,why='unreadable evidence: '+str(ex))
