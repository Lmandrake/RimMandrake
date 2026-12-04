import json, sys, collections, statistics as st, re
def load(p):
    out=[]
    for l in open(p, errors='replace'):
        try: out.append(json.loads(l))
        except Exception: pass
    return out
allr=[]
for name in sys.argv[1:]:
    rs=load(name)
    for r in rs: r["_m"]=name.split('/')[-1][5:-6]
    allr+=rs
def cls(w):
    w=str(w)
    if w.startswith("touched"): return "touched"
    if "another version" in w: return "stale"
    if "cannot see" in w: return "blind"
    if "no record" in w: return "norecord"
    return "other"
# 1. one example of each why string
seen={}
for r in allr:
    for t,w in (r.get("pipeline_selected") or {}).items():
        seen.setdefault(cls(w), str(w)[:230])
for k,v in seen.items(): print("EX", k, "::", v)
# 2. which file does a stale record name
stale=collections.Counter(); touched=collections.Counter()
for r in allr:
    for t,w in (r.get("pipeline_selected") or {}).items():
        w=str(w); m=re.search(r"another version of (\S+)", w)
        if m: stale[m.group(1).strip("`'.,;")]+=1
        m=re.search(r"it read (\S+)", w)
        if m: touched[m.group(1).strip("`'.,;")]+=1
tot=sum(stale.values()); print("STALE selections", tot, "distinct files", len(stale))
acc=0
for f,n in stale.most_common(15):
    acc+=n; print("  %6d  %5.1f%% cum %5.1f%%  %s" % (n,100*n/tot,100*acc/tot,f[-80:]))
tot=sum(touched.values()); print("TOUCHED(it read) selections", tot, "distinct files", len(touched))
for f,n in touched.most_common(8): print("  %6d  %5.1f%%  %s" % (n,100*n/tot,f[-80:]))
# 3. check seconds by why-class, and reds by why-class
sec=collections.Counter(); runs=collections.Counter(); red=collections.Counter()
for r in allr:
    ps=r.get("pipeline_selected") or {}
    for c in r.get("checks",[]):
        if c.get("kind")!="pipeline check": continue
        k=cls(ps.get(c.get("test"),"?nowhy"))
        sec[k]+=c.get("s") or 0; runs[k]+=1
        if c.get("rc") not in (0,None): red[k]+=1
for k in sec: print("CLASS %-9s runs %6d  hours %5.1f  rc!=0 %4d" % (k,runs[k],sec[k]/3600,red[k]))
# 4. refused-for-red publishes: which test was red and why selected
print("REFUSED FOR A RED:")
for r in allr:
    x=str(r.get("result"))
    if x.startswith("REFUSED") and "red after your commit" in x:
        ps=r.get("pipeline_selected") or {}
        bad=[(c.get("test","").split("/")[-1], c.get("kind"), cls(ps.get(c.get("test"),"-")) if c.get("kind")=="pipeline check" else "tree") for c in r.get("checks",[]) if c.get("rc") not in (0,None)]
        print("  %s %s total %5.0fs lane %s n_checks %d red: %s" % (r["_m"], r["start"][11:16], r.get("total_s") or 0, r.get("lane"), len(r.get("checks",[])), bad[:6]))
# 5. tests with rc!=0 most often
rt=collections.Counter()
for r in allr:
    for c in r.get("checks",[]):
        if c.get("rc") not in (0,None): rt[(c.get("test","").split("/")[-1], c.get("rc"))]+=1
print("MOST OFTEN rc!=0:", rt.most_common(8))
# 6. suite size and durations
for m in ("arch","steve"):
    d=collections.defaultdict(list)
    for r in allr:
        if r["_m"]!=m: continue
        for c in r.get("checks",[]):
            if c.get("kind")=="pipeline check": d[c.get("test")].append(c.get("s") or 0)
    means=sorted((st.mean(v) for v in d.values()), reverse=True)
    print("SUITE %s: distinct pipeline tests %d, sum of mean seconds %.0f (%.1f min), tests over 60 s: %d holding %.0f s; over 120 s: %d holding %.0f s" % (m,len(means),sum(means),sum(means)/60,sum(1 for x in means if x>60),sum(x for x in means if x>60),sum(1 for x in means if x>120),sum(x for x in means if x>120)))
# 7. per hour arrivals of wide and runs with repeated publishes
wide=[r for r in allr if r.get("lane")=="wide"]
byrun=collections.Counter(r.get("run") for r in wide)
print("wide publishes %d by %d runs; runs with 3+ wide publishes: %d holding %d publishes" % (len(wide),len(byrun),sum(1 for v in byrun.values() if v>=3),sum(v for v in byrun.values() if v>=3)))
