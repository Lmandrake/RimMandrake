import json,collections,datetime as dt,subprocess
exec(open('/home/mandrake/rm/runs/clones/RIMMANDRAKE_ADD_STEVE3_AND_MEASURE_HELD_GAME_USE.det/Transient/measure_held/join.py').read().split('# readings')[0])
# idle split: testq vs driver
for g in ['Steve1','Steve2']:
    tqm=set()
    for h in H['testq']:
        if h['game']==g: tqm|=set(range(max(m0,int(h['start']//60)),min(m1,int(h['end']//60)+1)))
    drv=held[g]-tqm
    print(g,'testq held %.1f idle(no calls) %.1f | driver-only held %.1f idle %.1f | overlap testq&driver %.1f'%(len(tqm)/60,len(tqm-work[g])/60,len(drv)/60,len(drv-work[g])/60,
        len(tqm&set().union(*[set(range(int(h['start']//60),int(h['end']//60)+1)) for h in H['holds'] if h['game']==g]))/60))
ph=collections.Counter()
for h in H['testq']:
    for k,v in (h.get('phase_s') or {}).items(): ph[k]+=v
print('testq phase hours',{k:round(v/3600,1) for k,v in ph.items()})
# LeaningScrub hold gaps
g='Steve1'; s=ep('2026-12-13T18:27:00Z'); e=T1
ms=range(int(s//60),int(e//60)); idle=[m for m in ms if m not in work[g]]
runs=[];r=[]
for m in idle:
    if r and m!=r[-1]+1: runs.append(r); r=[]
    r.append(m)
runs.append(r)
print('LeaningScrub Steve1 gaps>=10min:',[(p(x[0]*60),len(x)) for x in runs if len(x)>=10])
print('work bursts:',[(p(x*60)) for x in ms if x in work[g] and (x-1) not in work[g]][:30])
