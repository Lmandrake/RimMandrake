"""Captured ecology observations, never a game simulation or staging helper.

Collection/range: version/evidence/ecology_checks/{live,range}.md.
Fields describe normalized original observations, never guessed reflection paths.
"""
import functools
import hashlib
import json
import math
import re
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


@functools.lru_cache(maxsize=None)
def _plant_names(mod):
    """-> the PNG paths under the mod's Textures/Things/Plant, relative to the mod: the names git tracks, so a slim clone
    (every PNG tracked, none on disk) reads the same pool as a full one (Steve3 2026-12-14: sweetline_economy faulted at
    staging in a slim helper clone); a folder outside any git checkout reads its disk. Cached: callers ask per row."""
    import subprocess
    try:
        listed=subprocess.run(['git','-C',str(mod),'ls-files','-z','--','Textures/Things/Plant'],capture_output=True,timeout=60)
    except (OSError,subprocess.TimeoutExpired):   # timeout: a hung git; ls-files of one folder took 0.03 s (measured)
        listed=None
    if listed is not None and listed.returncode==0:
        return tuple(Path(n) for n in listed.stdout.decode('utf-8','replace').split('\0') if n)
    return tuple(p.relative_to(Path(mod)) for p in (Path(mod)/'Textures/Things/Plant').rglob('*.png'))


def variants(mod=HERE):
    """Use the actual shipped source graphic pool, matching letters in both split pools (names: _plant_names)."""
    names=_plant_names(Path(mod).resolve())
    def pool(prefix):
        return {n.stem.removeprefix(prefix) for n in names
                if n.suffix=='.png' and n.parent.name==prefix and n.name.startswith(prefix)}
    original=pool('RM_SweetlineTree')
    if not original or pool('RM_SweetlineTrunk')!=original or pool('RM_SweetlineCanopy')!=original:
        raise ValueError('missing/mismatched shipped trunk/canopy pools')
    return sorted(original)


def source_limit(file, expression):
    match=re.search(expression,(HERE/'Source'/file).read_text())
    require(match is not None,'shipped limit unavailable: '+file)
    return float(match.group(1))


def terrains():
    tree=ET.parse(HERE/'Defs/ThingDefs_Races/RM_LeaningScrubFauna.xml')
    race=next(d for d in tree.getroot() if d.findtext('defName')=='RM_Surrik')
    ext=next(e for e in race.find('modExtensions') if e.get('Class','').endswith('.RM_SandSwimExtension'))
    return [e.text for e in ext.find('swimTerrains')]


ARMS={'strangler':('wall','tree','foreign','trim_off','zero','off','master_off','immature','unwrappable'),
      'tree_landmark':('one','zero','off','master_off','ordinary'),
      'tree_bank':('success','failed','interrupted','repeat','zero','off','master_off'),
      'surrik':tuple(terrains())+('off','invalid','bloom_under','bloom_up')}
BARS={'strangler':['strangler'],'tree_landmark':['sweetline_landmark','sweetline_canopy','tree_landmark'],
      'tree_bank':['sweetline_felt_bank','tree_bank'],'surrik':['surrik_crustswim','surrik']}
FIELDS={
    'strangler':'enabled master trim growth damage_factor candidates root target wrap_before wrap_after hp_after damage designations reload_target reload_wrap',
    'tree_landmark':'enabled master chance maps variants',
    'tree_bank':'enabled master bank_before bank_after rubs bank_initial reload_bank reload_after harvest job base_yield items free_shed repeat_bank repeat_items',
    'surrik':'enabled terrain ripple rows prey strike bloom bloom_source bloom_edge holes_before holes_after terrains_loaded',
}


def require(ok, why):
    if not ok:raise ValueError(why)


def number(x):return type(x) in (int,float) and math.isfinite(x)
def text(x):return isinstance(x,str) and bool(x.strip())
def cell(x):return isinstance(x,list) and len(x)==2 and all(type(v) is int for v in x)


def flag(a,key,value):
    require(type(a[key]) is bool and a[key] is value,'wrong '+key+' regime')


def strangler(a):
    n=a['name'];active=n not in ('off','master_off','immature','unwrappable')
    flag(a,'enabled',n!='off');flag(a,'master',n!='master_off');flag(a,'trim',n!='trim_off')
    require(number(a['growth']) and 0<=a['growth']<=1 and (a['growth']>=source_limit('RM_VenomvineFourForms.cs',r'minGrowth = ([0-9.]+)f'))==(n!='immature'),'wrong growth regime')
    require(number(a['damage_factor']) and a['damage_factor']==(0 if n=='zero' else 1),'wrong damage regime')
    require(cell(a['root']) and isinstance(a['candidates'],list) and a['candidates'],'no target census')
    eligible=[]
    for c in a['candidates']:
        require(text(c['id']) and cell(c['cell']) and c['kind'] in ('wall','tree','other') and number(c['hp']) and c['hp']>0,'unreadable candidate')
        for k in ('player','spawned','destroyed','wrappable'):require(type(c[k]) is bool,'unreadable candidate '+k)
        require(isinstance(c['cells'],list) and c['cells'] and all(cell(v) for v in c['cells']) and c['cell'] in c['cells'], 'unreadable occupied footprint')
        require(len({tuple(v) for v in c['cells']})==len(c['cells']),'duplicate footprint cell')
        distance=min(max(abs(v[i]-a['root'][i]) for i in (0,1)) for v in c['cells'])
        if c['spawned'] and not c['destroyed'] and c['wrappable'] and c['kind']!='other' and distance==1:eligible.append(c)
    require(len({c['id'] for c in a['candidates']})==len(a['candidates']),'duplicate candidate identity')
    require(all(number(a[k]) and 0<=a[k]<=1 for k in ('wrap_before','wrap_after','reload_wrap')),'unreadable wrap')
    damage=a['damage'];require(isinstance(damage,list) and isinstance(a['designations'],list),'no damage/designation channel')
    if active:
        chosen=next((c for c in eligible if c['id']==a['target']),None)
        require(chosen is not None,'selected target not adjacent/wrappable')
        require(not any(c['player'] for c in eligible) or chosen['player'],'player candidate not preferred')
        require(chosen['kind']==('tree' if n=='tree' else 'wall') and chosen['player']==(n!='foreign'),'wrong target regime')
        require(a['wrap_after']>a['wrap_before'],'no natural wrap progress')
        require(number(a['hp_after']) and 0<a['hp_after']<=chosen['hp'],'unreadable target HP')
        expected=chosen['hp']-a['hp_after']
        require((expected>0 and bool(damage)) if n!='zero' else expected==0 and not damage,'no attributed damage or zero-damage control failed')
        require(all(d['source']==a['actor'] and d['target']==a['target'] and number(d['amount']) and d['amount']>0 for d in damage),'wrong damage source/target')
        require(math.isclose(sum(d['amount'] for d in damage),expected),'HP loss disagrees with damage')
        require(a['designations']==([a['actor']] if chosen['player'] and a['trim'] else []),'wrong auto-trim designation')
    else:
        require(a['target'] is None and a['wrap_after']==a['wrap_before']==0 and not damage and not a['designations'],'excluded stand wrapped/damaged/trimmed')
        require(number(a['hp_after']) and a['hp_after']==a['candidates'][0]['hp'],'excluded target lost HP')
    require(a['reload_target']==a['target'] and a['reload_wrap']==a['wrap_after'],'target/wrap lost on reload')


def tree_landmark(a):
    n=a['name'];flag(a,'enabled',n!='off');flag(a,'master',n!='master_off')
    require(number(a['chance']) and (a['chance']==0 if n=='zero' else 0<a['chance']<1 if n=='ordinary' else a['chance']==1),'wrong generation chance')
    maps=a['maps'];require(isinstance(maps,list) and maps,'UNMEASURED no fresh maps')
    seeds=[];counts=[]
    for m in maps:
        require(type(m['seed']) is int and isinstance(m['trees'],list),'unreadable seed/tree census')
        flag(m,'fit_sampled',m['fit_sampled'])
        require(isinstance(m['preexisting'],list) and not m['preexisting'],'UNMEASURED map has prior tree fixtures')
        if n=='one':require(m['fit_sampled'],'UNMEASURED no eligible sampled generation site')
        seeds.append(m['seed']);counts.append(len(m['trees']))
        require(len({t['id'] for t in m['trees']})==len(m['trees']),'duplicate tree identity')
        for t in m['trees']:
            require(text(t['id']) and text(t['name']) and isinstance(t['history'],list) and t['history'] and all(text(v) for v in t['history']),'no generated name/history')
            require(t['origin']=='genstep' and number(t['growth']) and t['growth']==1 and number(t['age_years']) and t['age_years']>=source_limit('RM_GenStep_SweetlineTrees.cs',r'ancientAgeYears = ([0-9]+)'),'not a generated mature ancient tree')
            require(t['reload_id']==t['id'] and t['reload_name']==t['name'] and t['reload_history']==t['history'],'saved identity/history changed')
            flag(t,'history_gizmo',True);flag(t,'history_opened',True)
        require(len({t['name'] for t in m['trees']})==len(m['trees']),'nonunique generated names')
    require(len(set(seeds))==len(seeds),'duplicate seed map')
    if n=='one':require(all(1<=c<=2 for c in counts),'chance-one generation failed')
    elif n=='ordinary':require(any(counts) and 0 in counts and all(c<=2 for c in counts),'UNMEASURED ordinary seed range has no planted/empty contrast')
    else:require(not any(counts),'zero/off generation planted tree')
    rows=a['variants'];require(isinstance(rows,list),'UNMEASURED no rendered variants')
    require(len(rows)==len(variants()) and {r['variant'] for r in rows}==set(variants()),'incomplete rendered variant pool')
    for r in rows:
        require(r['trunk']==r['canopy']==r['variant'],'mismatched trunk/canopy')
        flag(r,'close',True);flag(r,'colony',True)


def tree_bank(a):
    n=a['name'];flag(a,'enabled',n!='off');flag(a,'master',n!='master_off')
    for k in ('bank_before','bank_after','bank_initial','reload_bank','reload_after','repeat_bank','base_yield'):
        require(number(a[k]) and a[k]>=0,'unreadable '+k)
    require(isinstance(a['rubs'],list) and a['rubs'],'UNMEASURED no completed rub provenance')
    for r in a['rubs']:
        require(text(r['id']) and r['job']=='RM_ScratchOnSweetline' and r['completed'] is True and number(r['credit']) and r['credit']>=0,'bank not credited by completed rub')
    require(len({r['id'] for r in a['rubs']})==len(a['rubs']),'duplicate rub credit')
    require(math.isclose(a['bank_initial']+sum(r['credit'] for r in a['rubs']),a['bank_before']),'bank credit not conserved')
    if n=='success':
        require(a['bank_initial']<1<=a['bank_before'] and any(r['credit']>0 for r in a['rubs']),
                'no whole bank unit earned by completed rubs')
    require(a['reload_bank']==a['bank_before'],'bank lost before payout reload')
    success=n in ('success','repeat','zero','off','master_off')
    require(a['harvest']==('success' if success else n) and a['job']=='Harvest','not an actual harvest job')
    pay=math.floor(a['bank_before']) if success and a['enabled'] and a['master'] else 0
    require(n!='zero' or a['bank_before']==0,'zero bank control not zero')
    items=a['items'];require(isinstance(items,list) and isinstance(a['free_shed'],list),'missing actual output census')
    ids=[];paid=0;base=0
    for item in items:
        require(text(item['id']) and item['source']==a['actor'] and type(item['bank']) is int and item['bank']>=0 and type(item['base']) is int and item['base']>=0,'unattributed/nonintegral harvest item')
        ids.append(item['id']);paid+=item['bank'];base+=item['base']
    require(len(ids)==len(set(ids)),'duplicate payout item')
    require(not set(ids)&set(a['free_shed']),'free shed counted as harvest')
    require(paid==pay and base==a['base_yield'] and (bool(items) if success else not items),'wrong actual bank/base delivery')
    require(math.isclose(a['bank_after'],a['bank_before']-pay) and a['reload_after']==a['bank_after'],'wrong debit/fraction/reload')
    require(a['repeat_bank']==a['bank_after'] and a['repeat_items']==[],'second payout without new rub')


def surrik(a):
    n=a['name'];flag(a,'enabled',n!='off');flag(a,'ripple',True)
    require(a['terrains_loaded']==terrains(),'shared extension terrain list mismatch')
    require(a['terrain']==(terrains()[0] if n=='off' or n.startswith('bloom') else 'Concrete' if n=='invalid' else n),'wrong terrain regime')
    rows=a['rows'];require(isinstance(rows,list) and len(rows)>=2,'UNMEASURED no swim trace')
    for r in rows:
        require(type(r['tick']) is int and a['tick_from']<=r['tick']<=a['tick_to'] and cell(r['cell']),'unreadable swim clock/position')
        require(type(r['submerged']) is bool and type(r['ripple_hidden']) is bool,'unreadable hiding channels')
        require(not r['ripple_hidden'] if a['enabled'] else True,'swimmer double-hidden by ripple')
    require(all(x['tick']<y['tick'] for x,y in zip(rows,rows[1:])) and rows[0]['tick']==a['tick_from'] and rows[-1]['tick']==a['tick_to'],'short/unordered swim trace')
    swim=n not in ('off','invalid','bloom_up')
    require(rows[0]['submerged']==swim,'wrong initial genuine submersion')
    if n in ('off','invalid'):require(not any(r['submerged'] for r in rows),'excluded swim submerged')
    elif swim and not n.startswith('bloom'):
        under=[r for r in rows if r['submerged']]
        require(len(under)>=2 and under[0]['cell']!=under[-1]['cell'],'no observed submerged travel')
    flag(a,'bloom',n.startswith('bloom'))
    require(text(a['prey']) and a['prey']!=a['actor'] and isinstance(a['strike'],list),'unreadable prey/strike')
    if swim and not a['bloom']:
        require(a['strike'],'no natural surface strike')
        require(all(d['source']==a['actor'] and d['target']==a['prey'] and d['surfaced'] is True and d['job']=='PredatorHunt' and d['forced'] is False and
                    type(d['tick']) is int and any(r['tick']==d['tick'] and not r['submerged'] for r in rows) and number(d['amount']) and d['amount']>0 for d in a['strike']),'wrong surface attacker/victim')
    else:require(not a['strike'],'unexpected strike in control')
    require(a['bloom_source']==('RM_RunwayBloom' if a['bloom'] else None),'direct/unattributed surfacing')
    edge=a['bloom_edge']
    if a['bloom']:
        require(isinstance(edge,dict),'UNMEASURED missing exact native bloom answer')
        for field in ('tick','cell','actor','source','natural','before_submerged','after_submerged','surfaced_ticks','surface_until'):
            require(field in edge,'UNMEASURED missing bloom edge '+field)
        require(type(edge['tick']) is int and a['tick_from']<=edge['tick']<a['tick_to'] and cell(edge['cell']),'unreadable bloom answer clock/cell')
        require(edge['actor']==a['actor'] and edge['source']=='RM_RunwayBloom' and edge['natural'] is True,'wrong native bloom actor/caller')
        require(edge['before_submerged'] is (n=='bloom_under') and edge['after_submerged'] is False,'bloom did not surface the original native state')
        require(type(edge['surfaced_ticks']) is int and edge['surfaced_ticks']>0 and
                type(edge['surface_until']) is int and edge['surface_until']==edge['tick']+edge['surfaced_ticks']<=a['tick_to'],'unreadable/unobserved native surface hold')
        hold=[r for r in rows if edge['tick']<=r['tick']<edge['surface_until']]
        require([r['tick'] for r in hold]==list(range(edge['tick'],edge['surface_until'])) and
                all(not r['submerged'] for r in hold),'native swimmer submerged before its original hold ended')
    else:require(edge is None,'bloom answer injected into ordinary swim control')
    before=a['holes_before'];after=a['holes_after']
    require(isinstance(before,list) and isinstance(after,list),'missing hole identity census')
    require(not before,'bloom plot not hole-free')
    if n=='bloom_under':
        require(len(after)==1,'missing bloom surface/exit hole')
        h=after[0];require(text(h['id']) and h['source']==a['actor'] and h['cell']==edge['cell'],'wrong hole source/position')
    else:require(not after,'new exit hole without submerged bloom')


CHECKS={k:globals()[k] for k in ARMS}


def offences(kind,arms):
    bad=[]
    try:
        require(kind in ARMS and isinstance(arms,list),'UNMEASURED missing scene/arms')
        require(all(isinstance(a,dict) and text(a.get('name')) for a in arms),'UNMEASURED malformed arm')
        require(len(arms)==len(ARMS[kind]) and {a['name'] for a in arms}==set(ARMS[kind]),'UNMEASURED missing/duplicate regimes')
        for a in arms:
            try:
                for field in ('name actor tick_from tick_to origin '+FIELDS[kind]).split():require(field in a,'UNMEASURED missing '+field)
                require(text(a['actor']) and a['origin']=='natural','not natural engine observation')
                require(type(a['tick_from']) is int and type(a['tick_to']) is int and 0<=a['tick_from']<a['tick_to']<=2147483647 and a['tick_to']-a['tick_from']>=6000,'unreadable/short observation clock')
                CHECKS[kind](a)
            except (KeyError,TypeError,IndexError) as ex:bad.append(a['name']+': UNMEASURED missing/malformed channel '+str(ex))
            except (ValueError,OverflowError) as ex:bad.append(a['name']+': '+str(ex))
    except (KeyError,ValueError,TypeError,IndexError,OverflowError) as ex:bad.append('UNMEASURED unreadable: '+str(ex))
    return bad


def sealed_look(kind,packet):
    path=str(ROOT/'src/RimMandrake/rimflow')
    if path not in sys.path:sys.path.insert(0,path)
    import judge_beside as J
    bars=set(BARS[kind])
    return any(J.valid_seal(r) and not r.get('void') and r.get('look_id')==packet['look_id'] and
        r.get('kind')=='live_game' and r.get('scene')=='sc_'+kind and r.get('scene_fp')==packet['scene_fp'] and
        bars.issubset(r.get('scope') or []) and bars.issubset(
            {p.get('clause') if isinstance(p,dict) else p for p in r.get('passed') or []}) and
        J.picture_look_valid(r,packet['build'],packet['mod_list_hash'])
        for r in J.read_sealed_verdicts(str(ROOT),'LeaningScrub'))


def evaluate(kind,path):
    result=dict(outcome='UNMEASURED',worst=None,limit=0,cases=0)
    if not path:return dict(result,why='no LSCRUB_ECOLOGY_EVIDENCE; gated live observations required')
    try:
        path=Path(path);packet=json.loads(path.read_text())
        require(kind in ARMS and packet['scene']=='sc_'+kind,'wrong scene packet')
        require(all(text(packet[k]) for k in ('build','mod_list_hash','look_id','scene_fp')),'missing live identity')
        source=(path.parent/packet['observations']).resolve()
        require(source.is_relative_to(path.parent.resolve()) and source!=path.resolve(),'observations escape packet')
        raw=source.read_bytes();require(hashlib.sha256(raw).hexdigest()==packet['sha256'],'changed original observations')
        arms=json.loads(raw);bad=offences(kind,arms)
        result.update(worst=len(bad),cases=len(arms) if isinstance(arms,list) else 0)
        if bad:return dict(result,outcome='UNMEASURED' if all('UNMEASURED' in b for b in bad) else 'FAIL',why='; '.join(bad))
        if not sealed_look(kind,packet):return dict(result,why='no matching sealed live-game PASS')
        return dict(result,outcome='PASS',why='original observations and sealed look agree')
    except (OSError,UnicodeError,KeyError,TypeError,ValueError,ImportError) as ex:return dict(result,why='unreadable evidence: '+str(ex))
