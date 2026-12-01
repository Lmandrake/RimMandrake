import json,re,datetime as dt,sys
exec(open(sys.argv[1]).read().split("verbose=")[0])  # reuse P, PST, VERS of measure.py (its path is the argument)
BOUND=re.compile(r'-(steward|confirm|route|advance|seal-steward)-')
def role(u):
    if BOUND.search(u): return 'boundary'
    if '-judge-' in u and 'blind' in u: return 'judge'
    if '-drive-' in u: return 'driver'
    return 'work'
tot={}
for mod,rec,a,b in VERS:
    A,B=P(a),P(b); runs=[]
    for l in open(f'design/concepts/{mod}/version/run_spend.jsonl'):
        if not l.strip(): continue
        r=json.loads(l); end=P(r['at']); m=re.search(r'-(\d{10})$',r['unit'])
        start=dt.datetime.fromtimestamp(int(m.group(1)),PST) if m else end-dt.timedelta(seconds=r['wall_s'])
        if end<A or start>B: continue
        runs.append(dict(u=r['unit'],start=start,end=end,wall=r['wall_s'],tok=(r["tokens"] if isinstance(r["tokens"],(int,float)) else 0),tu=r['token_unit'],role=role(r['unit'])))
    runs.sort(key=lambda r:r['start'])
    d=json.load(open(rec)); moves=[m for m in d['moves'] if A<=P(m['at'])<=B]
    by={}
    for r in runs: by.setdefault(r['role'],[]).append(r)
    print(f'== {mod} {d["version"]}')
    for k,v in by.items():
        print(f'   {k:9} runs {len(v):3}  wall {sum(x["wall"] for x in v)/3600:6.1f} h  tokens {sum(x["tok"] for x in v)/1e6:6.1f} M ({",".join(sorted(set(x["tu"] for x in v)))})')
    # handovers at automated moves (not his walk, not by CONDUCTOR)
    hand=[];rows=[]
    for m in moves:
        t=P(m['at'])
        if m['to'] in ('his_walk','passed') or m['from']=='his_walk' or 'at passed' in m['from']: continue
        prev=[r for r in runs if r['role']!='boundary' and r['end']<=t]
        nxt=[r for r in runs if r['role']!='boundary' and r['start']>=t]
        if not prev or not nxt: rows.append((m['at'][:16],m['from'],m['to'],'UNMEASURED')); continue
        p,n=prev[-1],nxt[0]
        h=(n['start']-p['end']).total_seconds()/60
        bnd=[r for r in runs if r['role']=='boundary' and r['start']>=p['end'] and r['end']<=n['start']]
        hand.append(h); rows.append((m['at'][:16],m['from'],m['to'],round(h),len(bnd),round(sum(r['wall'] for r in bnd)/60)))
    for r in rows: print('   ',r)
    print(f'   handovers measured {len(hand)}, sum {sum(hand)/60:.1f} h, median {sorted(hand)[len(hand)//2] if hand else None:.0f} min')
