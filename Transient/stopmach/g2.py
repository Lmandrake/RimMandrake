"""g2.py: reach with table strings ignored. env MODROOT=1 keeps all mod scripts as roots. args: modules to detail"""
import sys; sys.path.insert(0,'/mnt/d/ClaudeWork/scratch/stopmach'); A=sys.argv[1:]; sys.argv=['x']
import os,json
from fr import *
TAB={'role_models':{'ROLE_CLI','ROLES','_GATE','copies','check','main'},'work_starters':None,'control':{'FAMILIES','NOT_PIPELINE','BOOKKEEPING','PIPELINE'},'run_mutation':None,'verified_pointer':{'RULES_OF'},'steering_numbers':None,'launch_permissions':{'FOLLOWED'},'handoff_record':{'WRITER_OF_COMPONENT'},'time_budget_lint':None,'control_settings':{'DECLARATIONS','RULES'},'refusal_contract':None,'style_door':None,'timer_cost':None,'ops_clocks':None,'account_end_mutants':None,'follow_through_mutants':None}
import ast,re
def defs_only(k):
    b=os.path.basename(k[0])[:-3]
    return b in TAB and (TAB[b] is None or k[1] in TAB[b])
E2={}
for k,v in edges.items():
    if defs_only(k): v={g for g in v if not (g[1] in('main','') and g[0]!=k[0])}
    E2[k]=v
CUT=set(tuple(x.split(':')) for x in open('/tmp/cutfn').read().split()) if os.path.exists('/tmp/cutfn') else set()
def run(mods=os.environ.get('MODROOT')=='1'):
    rs=[]
    for f in R|usedf:
        if f in GO: continue
        inp=f.startswith((P+'rimflow/',P+'Utils/','infrastructure/stevedesktop/'))
        if not inp and not mods and f.startswith('src/') and not f.endswith(('/validation.py','/northstar_site.py')): continue
        rs+=[(f,''),(f,'main')]+[(f,n) for n in names[f] if not inp or os.path.basename(f)=='sitecustomize.py']
    seen={};st=[(r,None) for r in rs]
    while st:
        k,p=st.pop()
        if k in seen or k[0] in GO or (os.path.basename(k[0])[:-3],k[1]) in CUT: continue
        seen[k]=p
        for g in E2.get(k,()):
            if g not in seen: st.append((g,k))
    return seen
L=lambda f:sum(1 for _ in open(f,errors='replace'))
if __name__=='__main__':
    seen=run(); c=collections.defaultdict(set)
    for k in seen:
        for g in edges.get(k,()):
            if g[0] in GO: c[k[0]].add(k[1])
    pool=[f for f in py if f.startswith((P+'rimflow/',P+'Utils/','infrastructure/stevedesktop/')) and f not in GO]
    livef={k[0] for k in seen}
    if not A:
        for f in sorted(c,key=lambda f:-L(f)):
            r=sum(span.get(k,0) for k in seen if k[0]==f); print(f.replace(P,''),L(f),'reached',r,'cuts',len(c[f]),' '.join(sorted(c[f]))[:200])
        print('unreached rimflow',' '.join(sorted(os.path.basename(f)[:-3]+'(%d)'%L(f) for f in pool if f not in livef and P+'rimflow/' in f)))
    for a in A:
        for f in pool:
            if os.path.basename(f)[:-3]==a:
                print('##',f,L(f))
                for k in seen:
                    if k[0]==f and k[1] and k in span and (seen[k] is None or seen[k][0]!=f): print('   IN',k[1],'<',chain(seen,seen[k],4))
