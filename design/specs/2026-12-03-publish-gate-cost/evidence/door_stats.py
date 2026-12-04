import json, sys, collections, statistics as st, re
def load(p):
    out=[]
    for l in open(p, errors='replace'):
        try: out.append(json.loads(l))
        except Exception: pass
    return out
def pct(xs,q):
    xs=sorted(xs); 
    return xs[min(len(xs)-1,int(q*len(xs)))] if xs else None
for name in sys.argv[1:]:
    recs=load(name)
    print("=====", name.split('/')[-1], len(recs), "records", recs[0]["start"], "->", recs[-1]["start"])
    tot=sum(r.get("total_s") or 0 for r in recs)
    sw=sum(r.get("slot_wait_s") or 0 for r in recs); tw=sum(r.get("tree_wait_s") or 0 for r in recs)
    cs=sum(c.get("s") or 0 for r in recs for c in r.get("checks",[])); cw=sum(c.get("wait_s") or 0 for r in recs for c in r.get("checks",[]))
    print("total wall h %.1f | slot wait h %.1f | tree wait h %.1f | sum of check seconds h %.1f | sum of check-slot waits h %.1f" % (tot/3600, sw/3600, tw/3600, cs/3600, cw/3600))
    by=collections.defaultdict(list)
    for r in recs: by[r.get("lane")].append(r)
    for lane,rs in by.items():
        ts=[r.get("total_s") or 0 for r in rs]; ns=[len(r.get("checks",[])) for r in rs]; ps=[len(r.get("pipeline_selected") or {}) for r in rs]
        print(" lane %-12s n=%4d wall h %5.1f median s %6.0f p90 %6.0f max %6.0f | checks median %3d max %3d | pipeline tests median %3d max %3d | slot wait h %.1f" % (lane,len(rs),sum(ts)/3600,st.median(ts),pct(ts,.9),max(ts),st.median(ns),max(ns),st.median(ps),max(ps),sum(r.get("slot_wait_s") or 0 for r in rs)/3600))
    res=collections.Counter()
    for r in recs:
        x=str(r.get("result")); res["PUBLISHED" if x.startswith("PUBLISHED") else x.split(":")[0]+": "+x.split(":",1)[-1].strip()[:70]]+=1
    for k,v in res.most_common(12): print("   result %4d  %s" % (v,k))
    wide=[r for r in recs if r.get("lane")=="wide"]
    bad=[r for r in wide if not str(r.get("result")).startswith("PUBLISHED")]
    print(" wide: %d publishes, %d not PUBLISHED, wall of the not-published h %.1f" % (len(wide),len(bad),sum(r.get("total_s") or 0 for r in bad)/3600))
    why=collections.Counter(); 
    for r in recs:
        for t,w in (r.get("pipeline_selected") or {}).items():
            w=str(w); k=re.sub(r"[0-9a-f]{7,40}","<sha>",w); k=re.sub(r"`[^`]*`|'[^']*'|\S+\.(py|json|md|sh|xml|cs)\b","<p>",k)[:60]
            why[k]+=1
    print(" why selected (all publishes):"); 
    for k,v in why.most_common(10): print("   %6d  %s" % (v,k))
    kinds=collections.defaultdict(lambda:[0,0.0])
    tests=collections.defaultdict(lambda:[0,0.0])
    for r in recs:
        for c in r.get("checks",[]):
            kinds[c.get("kind")][0]+=1; kinds[c.get("kind")][1]+=c.get("s") or 0
            tests[c.get("test")][0]+=1; tests[c.get("test")][1]+=c.get("s") or 0
    for k,(n,s) in sorted(kinds.items(), key=lambda x:-x[1][1]): print("   kind %-18s runs %6d  seconds h %.1f  mean s %.1f" % (k,n,s/3600,s/max(n,1)))
    top=sorted(tests.items(), key=lambda x:-x[1][1])[:12]
    tot_s=sum(v[1] for v in tests.values())
    print(" top tests by total seconds (of %.1f h):" % (tot_s/3600))
    for t,(n,s) in top: print("   %5.1f h  runs %4d  mean %6.1f s  %s" % (s/3600,n,s/n,str(t)[-70:]))
    reds=sum(1 for r in recs for c in r.get("checks",[]) if c.get("rc") not in (0,None))
    print(" checks run %d, with rc != 0: %d" % (sum(len(r.get("checks",[])) for r in recs), reds))
    # wide publish: wall vs check seconds
    for r in sorted(wide,key=lambda r:-(r.get("total_s") or 0))[:5]:
        ch=r.get("checks",[])
        print("   wide example: total %5.0f s slot_wait %5.0f tree_wait %4.0f checks %3d sum_s %6.0f max_s %5.0f sum_wait %6.0f result %s" % (r.get("total_s") or 0, r.get("slot_wait_s") or 0, r.get("tree_wait_s") or 0, len(ch), sum(c.get("s") or 0 for c in ch), max([c.get("s") or 0 for c in ch] or [0]), sum(c.get("wait_s") or 0 for c in ch), str(r.get("result"))[:40]))
