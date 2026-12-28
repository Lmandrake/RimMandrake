"""ctx.py FILE[:line,line] ... : print the whole smallest top-level def around each line (max N lines)"""
import ast,sys,os
N=int(os.environ.get('N','70'))
for a in sys.argv[1:]:
    f,_,ls=a.partition(':'); f='src/RimMandrake/'+f if not os.path.exists(f) else f
    s=open(f).read(); L=s.split('\n'); T=ast.parse(s); done=set()
    for l in map(int,ls.split(',')):
        for n in T.body:
            b=min([n.lineno]+[d.lineno for d in getattr(n,'decorator_list',[])])
            if b<=l<=n.end_lineno and b not in done:
                done.add(b); e=n.end_lineno
                if e-b<N: r=range(b,e+1)
                else: r=[*range(b,b+6),*range(max(b+6,l-N//3),min(e,l+N//3)+1)]
                print('== %s %d-%d'%(f.replace('src/RimMandrake/',''),b,e)); print('\n'.join('%d %s'%(i,L[i-1]) for i in r)); break
        else: 
            if l not in done: print('== %s:%d'%(f,l)); print('\n'.join(L[max(0,l-3):l+2]))
