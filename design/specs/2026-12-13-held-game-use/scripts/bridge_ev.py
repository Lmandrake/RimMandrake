import json,glob,collections,sys
out=[]
for f in glob.glob('infrastructure/state/ledger/events/*.jsonl'):
    for l in open(f):
        if '"bridge"' not in l: continue
        try: e=json.loads(l)
        except: continue
        if e.get('event')!='bridge': continue
        if e.get('ts','')<'2026-12-10T12:00': continue
        out.append(e)
out.sort(key=lambda e:e['ts'])
json.dump(out,open(sys.argv[1],'w'))
c=collections.Counter((e.get('state'),e.get('host'),e.get('game') or e.get('instance') or e.get('letter')) for e in out)
print(len(out)); 
for k,v in c.most_common(): print(k,v)
print(collections.Counter(k for e in out for k in e))
