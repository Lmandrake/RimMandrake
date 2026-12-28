"""restore.py FILE name...: put back into the sliced FILE the named defs of HEAD's version with their closure (names already there stay)"""
import ast,sys,subprocess
f=sys.argv[1]; old=subprocess.check_output(['git','show','HEAD:'+f],text=True); new=open(f).read()
def D(s):
    d={}
    for n in ast.parse(s).body:
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)): d[n.name]=n
        elif isinstance(n,(ast.Assign,ast.AnnAssign)):
            for x in (n.targets if isinstance(n,ast.Assign) else [n.target]):
                for y in ast.walk(x):
                    if isinstance(y,ast.Name): d.setdefault(y.id,n)
    return d
o,n=D(old),D(new); L=old.split('\n'); want=set(); st=list(sys.argv[2:])
while st:
    k=st.pop()
    if k in want or k in n or k not in o: continue
    want.add(k); st+=[y.id for y in ast.walk(o[k]) if isinstance(y,ast.Name)]
nodes=sorted({id(v):v for v in [o[k] for k in want]}.values(),key=lambda x:x.lineno)
order=sorted({id(v):v for v in o.values()}.values(),key=lambda x:x.lineno)
N=new.split('\n')
for x in reversed(nodes):
    a=min([x.lineno]+[d.lineno for d in getattr(x,'decorator_list',[])])-1
    while a>0 and L[a-1].startswith('#') and not L[a-1].startswith('#!'): a-=1
    txt=L[a:x.end_lineno]
    # insert before the next old def that is present in new
    cur=D('\n'.join(N)); pos=None
    for y in order:
        if y.lineno<=x.lineno: continue
        k=[k for k,v in o.items() if v is y][0]
        if k in cur:
            c=cur[k]; pos=min([c.lineno]+[d.lineno for d in getattr(c,'decorator_list',[])])-1
            while pos>0 and N[pos-1].startswith('#'): pos-=1
            break
    if pos is None: pos=len(N)
    N[pos:pos]=txt+['','']
open(f,'w').write('\n'.join(N)); print('restored',sorted(want))
