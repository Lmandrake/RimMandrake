"""keep.py FILE root...: keep only top-level defs/assigns reachable from the roots (and from bare top-level statements)"""
import ast,sys,re
p=sys.argv[1]; roots=set(sys.argv[2:]); s=open(p).read(); L=s.split('\n'); T=ast.parse(s)
D={}
for n in T.body:
    if isinstance(n,(ast.FunctionDef,ast.ClassDef)): ks=[n.name]
    elif isinstance(n,(ast.Assign,ast.AnnAssign)): ks=[y.id for x in (n.targets if isinstance(n,ast.Assign) else [n.target]) for y in ast.walk(x) if isinstance(y,ast.Name)]
    else: ks=[]
    for k in ks: D.setdefault(k,[]).append(n)
    if not ks: roots|={x.id for x in ast.walk(n) if isinstance(x,ast.Name)}
seen=set(); st=[r for r in roots]
while st:
    k=st.pop()
    if k in seen or k not in D: continue
    seen.add(k)
    for n in D[k]: st+= [x.id for x in ast.walk(n) if isinstance(x,ast.Name)]
drop=sorted({(min([n.lineno]+[d.lineno for d in getattr(n,'decorator_list',[])]),n.end_lineno,k) for k,v in D.items() if k not in seen for n in v},reverse=True)
for a,b,k in drop:
    while a>1 and L[a-2].startswith('#') and not L[a-2].startswith('#!'): a-=1
    del L[a-1:b]
t=re.sub(r'\n{4,}','\n\n\n','\n'.join(L)); compile(t,p,'exec'); open(p,'w').write(t); print(p,len(s.split('\n')),'->',t.count('\n'),'dropped',[d[2] for d in drop][:40])
