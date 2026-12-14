"""Reconstruct per-game hold intervals over the window. Writes holds.json."""
import json,glob,datetime as dt,sys,os
R='/home/mandrake/rm/runs/clones/RIMMANDRAKE_ADD_STEVE3_AND_MEASURE_HELD_GAME_USE.det'
M=R+'/Transient/measure_held'
T0,T1=1796950800,1797210000
CAP=6*3600
def ep(s):
    if isinstance(s,(int,float)): return float(s)
    return dt.datetime.fromisoformat(str(s).replace('Z','+00:00')).timestamp()
HOST={None:'ArchBig','archmagi':'ArchBig','archmagi.b':'ArchSmall','stevedesktop':'Steve1','stevedesktop.b':'Steve2'}
def rungame(host,inst):
    loc='Steve' if (host or '').lower().startswith('steve') else 'Arch'
    if inst=='a': return 'ArchBig' if loc=='Arch' else 'Steve1'
    if inst=='b': return 'ArchSmall' if loc=='Arch' else 'Steve2'
    return None
# run records (all, not only window, for end times)
runs={}
for f in glob.glob('/mnt/d/ClaudeWork/rimmandrake/dispatcher/detached/rm-*.json'):
    if f.endswith('.alive.json'): continue
    try: d=json.load(open(f))
    except Exception: continue
    if not isinstance(d,dict): continue
    u=d.get('unit')
    if not u: continue
    he=d.get('host_end') or {}
    env=d.get('env') or {}
    end=he.get('ended') or d.get('ended')
    runs[u]=dict(start=d.get('at'),end=end,status=d.get('status'),stage=env.get('RM_CONTROL_STAGE'),mod=env.get('RM_CONTROL_MOD'),
                 game=rungame(d.get('host'),env.get('RM_GAME_INSTANCE')),item=d.get('item'),host=d.get('host'))
ev=json.load(open(M+'/bridge_ev.json'))
# need events from before window too for holds open at T0: reread ledger from T0-12h
evs=[]
for f in glob.glob(R+'/infrastructure/state/ledger/events/*.jsonl'):
    for l in open(f):
        if '"bridge"' not in l: continue
        try: e=json.loads(l)
        except: continue
        if e.get('event')!='bridge' or e.get('state') not in ('taken','released'): continue
        t=ep(e['ts'])
        if t<T0-CAP or t>T1: continue
        evs.append((t,e))
evs.sort(key=lambda x:x[0])
holds=[]  # dict game, holder, start, end, how
cur={}
def close(g,t,how):
    h=cur.pop(g,None)
    if h:
        end=min(t,h['start']+CAP) if h['runend'] is None else min(t,h['runend'])
        h['end']=end; h['endhow']=how if end==t else ('run end' if h['runend'] is not None and end==h['runend'] else 'cap 6h')
        holds.append(h)
for t,e in evs:
    g=HOST.get(e.get('host'),'?'+str(e.get('host')))
    u=e.get('role_unit') or ('seat:'+e['seat'])
    h=cur.get(g)
    if h and h['runend'] is not None and h['runend']<t: close(g,h['runend'],'run end')
    h=cur.get(g)
    if e['state']=='taken':
        if h and h['holder']==u: h['takes']+=1; continue
        if h: close(g,t,'next holder took')
        r=runs.get(u)
        runend=None
        if r: runend=r['end'] if r['end'] else (T1 if r['status']=='running' else None)
        cur[g]=dict(game=g,holder=u,start=t,runend=runend,takes=1,purpose=(e.get('purpose') or '')[:100],src='ledger',
                    mod=(r or {}).get('mod'),stage=(r or {}).get('stage'))
    else:
        if h and (h['holder']==u or not e.get('role_unit')): close(g,t,'released')
        elif h: close(g,t,'released by other')
for g in list(cur): close(g,T1,'window end')
# testq jobs (Steve lane) as holds
tq=[]
for f in glob.glob('/mnt/d/ClaudeWork/rimmandrake/testq/done/*.json'):
    try: d=json.load(open(f))
    except Exception: continue
    if not isinstance(d,dict): continue
    r=d.get('result') or {}
    s,e=r.get('started'),r.get('finished') or d.get('finished')
    if not s or not e: continue
    s,e=ep(s),ep(e)
    if e<T0 or s>T1: continue
    g=HOST.get(r.get('host') or d.get('host'),'?')
    cnt=r.get('counts') or {}
    tq.append(dict(game=g,holder='testq:'+d['job']['id'] if d.get('job') else 'testq',start=s,end=e,src='testq',mod=(d.get('job') or {}).get('mod'),
                   counts=cnt,outcome=r.get('outcome'),phase_s=r.get('phase_s'),purpose=(d.get('job') or {}).get('purpose')))
# runs bound to a game with no ledger take on that game: inferred holds (game_lock.claim writes no ledger event)
ledger_units={(h['holder'],h['game']) for h in holds}
inf=[]
for u,r in runs.items():
    if not r['game'] or r['stage']!='in_game': continue
    s=r['start']; e=r['end'] or (T1 if r['status']=='running' else None)
    if not s or not e or e<T0 or s>T1: continue
    if (u,r['game']) in ledger_units: continue
    inf.append(dict(game=r['game'],holder=u,start=s,end=e,src='run-bound-no-ledger',mod=r['mod'],stage=r['stage']))
json.dump(dict(holds=holds,testq=tq,inferred=inf,runs={u:r for u,r in runs.items() if (r['end'] or T1)>=T0-86400}),open(M+'/holds.json','w'),indent=0)
def clip(a,b): return max(0,min(b,T1)-max(a,T0))
import collections
S=collections.defaultdict(float)
for h in holds: S[(h['game'],'ledger')]+=clip(h['start'],h['end'])
for h in tq: S[(h['game'],'testq')]+=clip(h['start'],h['end'])
for h in inf: S[(h['game'],'inferred')]+=clip(h['start'],h['end'])
for k in sorted(S): print(k,round(S[k]/3600,2),'h')
print('holds',len(holds),'testq',len(tq),'inferred',len(inf))
print(collections.Counter(h['endhow'] for h in holds))
