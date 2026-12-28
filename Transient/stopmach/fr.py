import sys,json,os,collections,re
sys.path.insert(0,'/mnt/d/ClaudeWork/scratch/stopmach')
import fgraph as G
P=G.P
py,names,edges,span,trees,base=G.build()
go=set(json.load(open('/tmp/go.json')))
extra=set((open('/tmp/go_extra').read().split() if os.path.exists('/tmp/go_extra') else []))
GO={f for f in py if f in go or os.path.basename(f)[:-3] in extra}
roots=json.load(open('/mnt/d/ClaudeWork/scratch/stopmach/roots.json'))
GR={'rm-maturation-dispatch','rm-maturation-page','testq-tick','testq-steward-watch','rm-quiet-scan','rm-outside-reviewer-keep','rm-outside-review-land','rm-findings-judge','rm-work-bundle-monitor','rm-list-dispatch','rm-list-effect','rm-work-router-page','rm-selftests-nightly','rm-selftests-nightly-catchup','rm-selftests-weekly','rm-red-dispatch','rm-ops-reds','rm-vv-matrix','rm-guiding-prose','rm-arteval-autojudge','rm-troubleshooter-prod','rm-steve-fault','rm-host-facts','steve-visit-feed','rm-steve-visit-feed','./tweak'}
R=set()
for f,r in roots.items():
    if set(r)-GR and f in names: R.add(f)
used=json.load(open('/tmp/used.json'))
usedf=set()
for k,(n,w) in used.items():
    f=P+k
    if f in names and not G.TEST(f): usedf.add(f)
# every program of a mod or of another tree is a root by itself
for f in py:
    if not f.startswith((P+'rimflow/',P+'Utils/','infrastructure/stevedesktop/')): R.add(f)
def go_run(withused=True):
    rr=R|(usedf if withused else set())
    rs=[]
    for f in rr:
        if f in GO: continue
        rs+= [(f,''),(f,'main')]+[(f,n) for n in names[f] if not f.startswith((P+'rimflow/',P+'Utils/','infrastructure/stevedesktop/')) or os.path.basename(f) in('sitecustomize.py',)]
    # shell and other callers of functions through "python3 -c 'import x; x.f()'" are not seen
    return G.reach(edges,rs,lambda f:f in GO)
def chain(seen,k,n=8):
    o=[]
    while k and len(o)<n: o.append('%s:%s'%(os.path.basename(k[0])[:-3],k[1])); k=seen[k]
    return ' < '.join(o)
if __name__=='__main__':
    seen=go_run()
    pool=[f for f in py if f.startswith((P+'rimflow/',P+'Utils/','infrastructure/stevedesktop/')) and f not in GO]
    L=lambda f:sum(1 for _ in open(f,errors='replace'))
    livef={k[0] for k in seen}
    dead=[(L(f),f) for f in pool if f not in livef]
    print('pool',len(pool),sum(map(L,pool)),'| GO',len(GO),sum(map(L,GO)),'| wholly unreached',len(dead),sum(a for a,_ in dead))
    if 'dead' in sys.argv:
        g=collections.defaultdict(list)
        for a,f in sorted(dead,reverse=True): g[os.path.dirname(f).replace(P,'')].append('%s(%d)'%(os.path.basename(f)[:-3],a))
        for d,x in sorted(g.items(),key=lambda x:-len(x[1])): print('##',d,len(x),' '.join(x))
    if 'part' in sys.argv:
        out=[]
        for f in pool:
            if f in livef:
                dd=[n for n in names[f] if (f,n) not in seen]; s=sum(span.get((f,n),0) for n in dd)
                out.append((s,L(f),f,len(dd)))
        print('unreached lines inside live files',sum(o[0] for o in out))
        for s,l,f,n in sorted(out,reverse=True)[:90]: print(s,'/',l,f.replace(P,''),n)
    if 'cuts' in sys.argv:
        c=collections.defaultdict(set)
        for k in seen:
            for g in edges.get(k,()):
                if g[0] in GO: c[k].add('%s.%s'%(os.path.basename(g[0])[:-3],g[1]))
        byf=collections.defaultdict(list)
        for k,v in c.items(): byf[k[0]].append((k,v))
        for f,x in sorted(byf.items(),key=lambda x:-len(x[1])):
            print('##',f.replace(P,''),len(x))
            for k,v in x[:int(os.environ.get('N','12'))]: print('   ',k[1],'->',' '.join(sorted(y for y in v if not y.endswith('.')))[:110],'| via',chain(seen,seen[k],5))
