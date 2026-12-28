import json,collections,os,sys,re,datetime,subprocess
D='/mnt/d/ClaudeWork/scratch/stopmach/'
E=json.load(open(D+'edges.json')); edges=E['edges']; roots=json.load(open(D+'roots.json'))
GOROOT={'rm-maturation-dispatch','rm-maturation-page','testq-tick','testq-steward-watch','rm-quiet-scan','rm-outside-reviewer-keep','rm-outside-review-land','rm-findings-judge','rm-work-bundle-monitor'}|set(sys.argv[1].split(',')if len(sys.argv)>1 else [])
allroots=collections.Counter(r for v in roots.values() for r in v)
CUT=re.compile(r'/(maturation\w*|modledger\w*)\.py$')
def reach(start,cut):
    seen={};st=[(s,None) for s in start]
    while st:
        f,p=st.pop()
        if f in seen or (cut and cut.search(f)): continue
        seen[f]=p
        for g in edges.get(f,{}):
            if 'selftest' in g and 'selftest' not in f: continue
            st.append((g,f))
    return seen
if __name__=='__main__':
    print(sorted(allroots.items(),key=lambda x:-x[1]))
    full=reach(list(roots),None)
    live=reach([f for f,r in roots.items() if set(r)-GOROOT],CUT)
    json.dump(live,open(D+'live.json','w'))
    pool=[f for f in edges if (f.startswith('src/RimMandrake/rimflow/') or f.startswith('src/RimMandrake/Utils/')) and 'selftest' not in f and '/tests/' not in f]
    n=lambda f:sum(1 for _ in open(f,errors='replace')) if os.path.exists(f) else 0
    lost=[f for f in full if f in pool and f not in live]
    never=[f for f in pool if f not in full]
    print('live',len([f for f in pool if f in live]),'lost by retirement',len(lost),sum(map(n,lost)),'never',len(never),sum(map(n,never)))
    for t,l in(('LOST',lost),('NEVER',never)):
        print('==',t)
        g=collections.defaultdict(list)
        for f in l:
            d=os.path.dirname(f).replace('src/RimMandrake/','')
            g[d].append((n(f),os.path.basename(f)))
        for d,x in sorted(g.items(),key=lambda x:-sum(a for a,_ in x[1])):
            print(d,len(x),sum(a for a,_ in x),':',' '.join('%s'%b[:-3] for a,b in sorted(x,reverse=True)[:70]))
