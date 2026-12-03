"""Build one row per detached run (Archmagi) from dispatcher/detached/<unit>.json + .out.json,
and join WORK BUNDLE ENDED lines of the Conductor log for members."""
import json, glob, os, re, sys, statistics as st
D="/mnt/d/ClaudeWork/rimmandrake/dispatcher/detached"
L="/mnt/d/ClaudeWork/rimmandrake/conductor/log.md"
rows=[]; bad=0
for p in glob.glob(D+"/*.json"):
    if p.endswith(".out.json") or p.endswith(".alive.json"): continue
    try: j=json.load(open(p))
    except Exception: bad+=1; continue
    if not isinstance(j,dict) or "unit" not in j: continue
    env=j.get("env") or {}
    r=dict(unit=j["unit"], item=j.get("item"), bundle=env.get("RM_WORK_BUNDLE",""), at=j.get("at"),
           ended=j.get("ended"), tokens=j.get("tokens"), result=j.get("result"), model=j.get("model"),
           model_s=j.get("model_seconds"), tool_s=j.get("tool_seconds"), session=j.get("session"),
           clone=j.get("clone"))
    o=j.get("out")
    if o and os.path.exists(o):
        try:
            oj=json.load(open(o))
            if isinstance(oj,dict):
                r["turns"]=oj.get("num_turns"); r["dur_ms"]=oj.get("duration_ms")
        except Exception: pass
    rows.append(r)
# bundle members from ENDED lines
mem={}
for line in open(L,errors="replace"):
    m=re.search(r"WORK BUNDLE: work bundle (WB-\S+) \(([^)]+)\) ENDED: every member has an outcome: (.*)$",line)
    if m:
        ms=[x.strip() for x in m.group(3).split(",")]
        mem[m.group(1)]=dict(home=m.group(2), members=[x.rsplit(" ",1) for x in ms if " " in x], ended=line[:20])
json.dump(dict(rows=rows,bundles=mem),open("runs.json","w"))
print("runs",len(rows),"unreadable",bad,"bundles ended",len(mem))
