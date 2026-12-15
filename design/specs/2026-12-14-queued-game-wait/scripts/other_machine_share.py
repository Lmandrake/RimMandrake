import json,calendar,time,sys
def T(s): return calendar.timegm(time.strptime(s,"%Y-%m-%dT%H:%M:%SZ"))
def intervals(f, now):
    rows=[json.loads(l) for l in open(f) if l.strip()]
    rows.sort(key=lambda r:T(r["at"]))
    iv=[];cur=None
    for r in rows:
        t=T(r["at"])
        if r["event"]=="take":
            if cur is not None: iv.append((cur,t))   # replaced/broken
            cur=t
        elif r["event"]=="release" and cur is not None:
            iv.append((cur,t)); cur=None
    if cur is not None: iv.append((cur,now))
    return iv, T(rows[0]["at"])
now=time.time()
G={"Steve1":"s1.jsonl","Steve2":"s2.jsonl","Steve3":"s3.jsonl","ArchBig":"arch_ab.jsonl","ArchSmall":"arch_ac.jsonl"}
iv={};start={}
for g,f in G.items(): iv[g],start[g]=intervals(f,now)
t0=max(start.values()); print("common window starts",time.strftime("%m-%d %H:%M",time.localtime(t0)),"hours",round((now-t0)/3600,1)); print({g:time.strftime("%m-%d %H:%M",time.localtime(s)) for g,s in start.items()})
STEP=60
def held(g,t): return any(a<=t<b for a,b in iv[g])
S=["Steve1","Steve2","Steve3"];A=["ArchBig","ArchSmall"]
def calc(M,O,tier_only=False):
    allheld=saved=0
    t=t0
    while t<now:
        if all(held(g,t) for g in M):
            allheld+=STEP
            Oc=[g for g in O if not(tier_only and g=="ArchBig")]
            if any(not held(g,t) for g in Oc): saved+=STEP
        t+=STEP
    return allheld/3600, saved/3600
for name,M,O in (("on Steve, other=Arch",S,A),("on Arch, other=Steve",A,S)):
    for tier in (False,True):
        a,s=calc(M,O,tier); print(name,"tier-only-other" if tier else "any-other","all-local-held h=%.1f"%a,"other free h=%.1f"%s,"share=%.0f%%"%(100*s/a if a else 0))
