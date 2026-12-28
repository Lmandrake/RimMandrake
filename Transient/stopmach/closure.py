"""closure.py FILE name... : print the source of the top-level defs reached inside FILE from the names, in file order"""
import ast,sys
f=sys.argv[1]; s=open(f).read(); L=s.split('\n'); T=ast.parse(s)
D={}
for n in T.body:
    if isinstance(n,(ast.FunctionDef,ast.ClassDef)): D[n.name]=n
    elif isinstance(n,(ast.Assign,ast.AnnAssign)):
        for x in (n.targets if isinstance(n,ast.Assign) else [n.target]):
            for y in ast.walk(x):
                if isinstance(y,ast.Name): D.setdefault(y.id,n)
seen=set(); st=list(sys.argv[2:])
while st:
    k=st.pop()
    if k in seen or k not in D: continue
    seen.add(k); st+=[y.id for y in ast.walk(D[k]) if isinstance(y,ast.Name)]
out=[]
for n in sorted({D[k] for k in seen},key=lambda n:n.lineno):
    a=min([n.lineno]+[d.lineno for d in getattr(n,'decorator_list',[])])-1
    while a>0 and L[a-1].startswith('#'): a-=1
    out.append('\n'.join(L[a:n.end_lineno]))
print('\n\n\n'.join(out))
