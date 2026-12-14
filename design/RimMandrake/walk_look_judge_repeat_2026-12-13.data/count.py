import json,collections,random,sys
ids=json.load(open(__file__.rsplit('/',1)[0]+'/faults.json'))
rows=[]
for l in open(__file__.rsplit('/',1)[0]+'/defects.txt'):
    if l.startswith('#') or not l.strip(): continue
    st,lab,fs=[x.strip() for x in l.split('|')]; rows.append((st,lab,fs.split()))
used={f for _,_,fs in rows for f in fs}
assert used==set(ids), (set(ids)-used, used-set(ids))
main=[r for r in rows if not r[0].endswith('*')]
runs=lambda fs:''.join(sorted({f[0] for f in fs}))
c=collections.Counter(len(runs(fs)) for _,_,fs in main)
print('34 stations: defects', len(main), '3of3',c[3],'2of3',c[2],'1of3',c[1]); print(collections.Counter(runs(fs) for _,_,fs in main))
for k in 'ABC':
    mine=[r for r in main if k in runs(r[2])]; n=collections.Counter(len(runs(r[2])) for r in mine)
    print(k,len(mine),'all3',n[3],'one other',n[2],'alone',n[1])
# per-station set agreement
st=collections.defaultdict(list)
for r in main: st[r[0]].append(runs(r[2]))
single=[r for r in main if len(runs(r[2]))==1]
random.seed(20261213); pick=random.sample(single,10)
json.dump([dict(station=s,label=l,ids=fs) for s,l,fs in pick],open('/dev/null','w'),indent=1)
for s,l,fs in pick: print('PICK',s,l,fs)
