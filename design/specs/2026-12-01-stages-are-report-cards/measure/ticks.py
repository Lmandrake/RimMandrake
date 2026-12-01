import json,datetime as dt,collections
D='/mnt/d/ClaudeWork/rimmandrake/dispatcher/maturation/ticks.jsonl'
W={'GimmeSomeSlack':('2026-11-23T02:24:00-08:00','2026-11-24T15:02:00-08:00'),
   'Pyrelands':('2026-11-26T13:25:00-08:00','2026-11-29T18:06:00-08:00'),
   'FlowWorks':('2026-11-14T23:49:00-08:00','2026-11-29T15:16:00-08:00')}
W={k:(dt.datetime.fromisoformat(a).timestamp(),dt.datetime.fromisoformat(b).timestamp()) for k,(a,b) in W.items()}
last={k:None for k in W}; acc={k:collections.Counter() for k in W}; ex={k:{} for k in W}
for l in open(D):
    try: r=json.loads(l)
    except: continue
    t=r.get('at'); dec=r.get('decisions') or {}
    if not isinstance(t,(int,float)): continue
    for mod,(a,b) in W.items():
        if t<a or t>b: continue
        if last[mod] is not None:
            pt,ps=last[mod]; gap=t-pt
            if gap<=900: acc[mod][ps]+=gap
            else: acc[mod]['NO TICK (gap>15m)']+=gap
        v=dec.get(mod); s=v[0] if isinstance(v,list) and v else ('absent' if v is None else str(v))
        last[mod]=(t,s); ex[mod].setdefault(s,v)
for mod in W:
    tot=sum(acc[mod].values())
    print('==',mod,f'{tot/3600:.1f} h covered by ticks')
    for s,v in acc[mod].most_common(): print(f'   {s:28} {v/3600:7.1f} h   e.g. {str(ex[mod].get(s))[:120]}')
