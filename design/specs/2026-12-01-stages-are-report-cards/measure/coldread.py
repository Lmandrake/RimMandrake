import json,re,sys,os,datetime as dt,statistics as st
src=open('design/specs/2026-11-25-sleep-and-resume/measure_pairs.py').read().split("recs = {}")[0]
src=src.replace('os.path.dirname(__file__)','"design/specs/2026-11-25-sleep-and-resume"')
exec(src)
def Pp(s): return dt.datetime.fromisoformat(s)
VERS=[('GimmeSomeSlack','2026-11-23T02:24:00-08:00','2026-11-24T15:02:00-08:00'),
      ('Pyrelands','2026-11-26T13:25:00-08:00','2026-11-29T18:06:00-08:00'),
      ('FlowWorks','2026-11-14T23:49:00-08:00','2026-11-29T15:16:00-08:00')]
BOUND=re.compile(r'-(steward|confirm|route|advance|seal-steward)-')
def role(u):
    if BOUND.search(u): return 'boundary'
    if '-judge-' in u and 'blind' in u: return 'judge'
    if '-drive-' in u: return 'driver'
    return 'work'
for mod,a,b in VERS:
    A,B=Pp(a),Pp(b); rows=[]
    for l in open(f'design/concepts/{mod}/version/run_spend.jsonl'):
        if not l.strip(): continue
        r=json.loads(l); end=Pp(r['at'])
        if end<A or end>B+dt.timedelta(hours=12): continue
        u=r['unit']; rec=None
        try: rec=json.load(open(os.path.join(D,u+'.json')))
        except Exception: pass
        sid=(rec or {}).get('session'); tp=tpath(sid) if sid else None
        s=summary(requests(tp, rec.get('at'))) if tp else None
        rows.append((role(u),u,bool(rec),bool(tp),s,(rec or {}).get('resume_session')))
    print('==',mod,'runs',len(rows),'with record',sum(r[2] for r in rows),'with transcript',sum(r[3] for r in rows),'resumed',sum(1 for r in rows if r[5]))
    for k in ('work','driver','judge','boundary'):
        xs=[r[4] for r in rows if r[0]==k and r[4]]
        fresh=[x for x in xs]
        fw=[x['first_w'] for x in xs]; ba=[x['first_act']['w_before_act'] for x in xs if x['first_act']]; tot=[x['w_total'] for x in xs]
        if xs: print(f'   {k:9} n={len(xs):3} first request median {st.median(fw)/1e3:6.0f}k  to first act median {(st.median(ba)/1e3 if ba else float("nan")):6.0f}k (n={len(ba)})  sum to first act {sum(ba)/1e6:6.1f}M  sum first request {sum(fw)/1e6:5.1f}M  run total {sum(tot)/1e6:6.1f}M')
print('---- context growth and carry')
for mod,a,b in VERS:
    A,B=Pp(a),Pp(b); tot={}
    for l in open(f'design/concepts/{mod}/version/run_spend.jsonl'):
        if not l.strip(): continue
        r=json.loads(l); end=Pp(r['at'])
        if end<A or end>B+dt.timedelta(hours=12): continue
        u=r['unit']
        try: rec=json.load(open(os.path.join(D,u+'.json')))
        except Exception: continue
        tp=tpath(rec.get('session')) if rec.get('session') else None
        if not tp: continue
        rq=requests(tp, rec.get('at'))
        if not rq: continue
        k=role(u); t=tot.setdefault(k,dict(n=0,req=0,ctxsum=0,growth=0,endmax=0,read_w=0.0,w=0.0))
        t['n']+=1; t['req']+=len(rq); t['ctxsum']+=sum(ctx(x['u']) for x in rq); t['growth']+=max(0,ctx(rq[-1]['u'])-ctx(rq[0]['u'])); t['endmax']=max(t['endmax'],ctx(rq[-1]['u']))
        t['read_w']+=sum(0.05*x['u'].get('cache_read_input_tokens',0) for x in rq); t['w']+=sum(w(x['model'],x['u']) or 0 for x in rq)
    print('==',mod)
    for k,t in tot.items(): print(f"   {k:9} runs {t['n']:3} requests {t['req']:5} mean context {t['ctxsum']/t['req']/1e3:5.0f}k  context growth sum {t['growth']/1e6:5.2f}M  largest end context {t['endmax']/1e3:4.0f}k  cache-read share {t['read_w']/t['w']*100:4.0f}%")
