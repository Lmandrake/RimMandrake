import json,glob,collections,datetime as dt
R='/home/mandrake/rm/runs/clones/RIMMANDRAKE_ADD_STEVE3_AND_MEASURE_HELD_GAME_USE.det'; M=R+'/Transient/measure_held'
T0,T1=1796950800,1797210000; m0,m1=T0//60,T1//60
BG={'rimbridge/get_bridge_status'}; THR=2
PST=dt.timezone(dt.timedelta(hours=-8))
def ep(s):
    if isinstance(s,(int,float)): return float(s)
    return dt.datetime.fromisoformat(str(s).replace('Z','+00:00')).timestamp()
def p(t): return dt.datetime.fromtimestamp(t,PST).strftime('%m-%d %H:%M')
H=json.load(open(M+'/holds.json')); V=json.load(open(M+'/vm_gt.json'))['data']['result']
G=['ArchBig','ArchSmall','Steve1','Steve2']
calls=collections.defaultdict(lambda: collections.Counter())
for s in V:
    g=s['metric'].get('game'); t=s['metric'].get('tool')
    if g not in G or t in BG: continue
    for ts,v in s['values']: calls[g][int(float(ts)//60)]+=float(v)
work={g:{m for m,v in calls[g].items() if v>=THR and m0<=m<m1} for g in G}
allh=H['holds']+H['testq']+H['inferred']
held={g:set() for g in G}; heldsrc={g:collections.Counter() for g in G}
for h in allh:
    if h['game'] not in G: continue
    ms=set(range(max(m0,int(h['start']//60)),min(m1,int(h['end']//60)+1)))
    held[h['game']]|=ms
# readings
prod={g:set() for g in G}; busy_noread={g:set() for g in G}
unit_game={(h['holder']):h['game'] for h in H['holds']+H['inferred']}
job_game={h['holder'][6:]:h['game'] for h in H['testq']}
KEY={'archmagi':'ArchBig','archmagi.b':'ArchSmall','stevedesktop':'Steve1','stevedesktop.b':'Steve2'}
rowc=collections.Counter(); rowsrc=collections.Counter()
def episode(g,t,wall=None):
    if wall: return {m for m in range(int((t-wall)//60),int(t//60)+1) if m in work[g]}
    m=int(t//60)+1; out=set(); gap=0; start=m
    while m>start-45 and gap<=3:
        if m in work[g]: out.add(m); gap=0
        else: gap+=1
        m-=1
    return out
for f in glob.glob(R+'/design/concepts/*/version/in_game/*/rows.jsonl')+glob.glob(R+'/design/concepts/*/version/in_game/early_rows.jsonl'):
    for l in open(f):
        try: r=json.loads(l); t=ep(r['at'])
        except Exception: continue
        if t<T0 or t>T1: continue
        g=r.get('game'); g=g if g in G else (job_game.get(r.get('job')) or unit_game.get(r.get('unit')) or KEY.get(g))
        if g not in G: rowc['nogame']+=1; continue
        v=str(r.get('verdict')).upper()
        ep_=episode(g,t,r.get('wall_s') if isinstance(r.get('wall_s'),(int,float)) else None)
        rowsrc['job' if r.get('job') else 'driver']+=1
        if v in ('PASS','FAIL'): prod[g]|=ep_; rowc[(g,'verdict')]+=1
        else: busy_noread[g]|=ep_; rowc[(g,'noverdict')]+=1
tqn=collections.Counter()
for h in H['testq']:
    if h['game'] not in G: continue
    ms={m for m in range(int(h['start']//60),int(h['end']//60)+1) if m0<=m<m1}
    if any(k.upper() in ('PASS','FAIL') for k in (h.get('counts') or {})): prod[h['game']]|=ms; tqn[(h['game'],'read')]+=1
    else: tqn[(h['game'],'noread')]+=1
res={}
print('game held_h work_in_held_h reading_h(work in held) idle_in_held_h idle% reading% work_outside_held_h | rows')
for g in G:
    hd=held[g]; w=work[g]&hd; pr=prod[g]&hd&work[g]; pr_all=prod[g]&hd
    idle=hd-work[g]
    print(g,round(len(hd)/60,1),round(len(w)/60,1),round(len(pr)/60,1),'(%s incl testq non-call min)'%round(len(pr_all)/60,1),round(len(idle)/60,1),
          '%d%%'%(100*len(idle)/max(1,len(hd))),'%d%%'%(100*len(pr_all)/max(1,len(hd))),round(len(work[g]-hd)/60,1),'|',rowc[(g,'verdict')],rowc[(g,'noverdict')],tqn[(g,'read')],tqn[(g,'noread')])
print(rowc['nogame'],dict(rowsrc))
# per-hold detail
det=[]
for h in H['holds']+H['inferred']:
    g=h['game']
    if g not in G: continue
    ms=set(range(max(m0,int(h['start']//60)),min(m1,int(h['end']//60)+1)))
    if not ms: continue
    w=ms&work[g]; pr=ms&prod[g]; idle=sorted(ms-work[g])
    gaps=[];run=[]
    for m in idle:
        if run and m!=run[-1]+1: gaps.append(run); run=[]
        run.append(m)
    if run: gaps.append(run)
    big=[x for x in gaps if len(x)>=10]
    det.append(dict(g=g,u=h['holder'][-45:],mod=h.get('mod'),s=p(h['start']),e=p(h['end']),held=len(ms)/60,work=len(w)/60,prod=len(pr)/60,idle=len(idle)/60,
        gaps10=len(big),gaps10_h=sum(map(len,big))/60,longest=max(map(len,gaps))/60 if gaps else 0,takes=h.get('takes'),endhow=h.get('endhow'),src=h['src'],purpose=h.get('purpose','')[:60]))
det.sort(key=lambda d:-d['idle'])
json.dump(det,open(M+'/hold_detail.json','w'),indent=0)
tot=sum(d['idle'] for d in det); print('driver-hold idle total h',round(tot,1),'in gaps>=10min',round(sum(d['gaps10_h'] for d in det),1))
for d in det[:14]: print('%s %s-%s %-9s %-18s held %.1f work %.1f prod %.1f idle %.1f gaps>=10m %d(%.1fh) longest %.1fh takes %s %s'%(d['g'],d['s'],d['e'],d['src'][:9],d['mod'],d['held'],d['work'],d['prod'],d['idle'],d['gaps10'],d['gaps10_h'],d['longest'],d['takes'],d['endhow']))
