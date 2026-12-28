"""poison.py FILE ALIAS=module ... [--drop name...]: drop statements that use ALIAS.<attr the module lacks>, and those that read a name whose last assignment was dropped"""
import ast,sys,importlib,re
sys.path[:0]=['src/RimMandrake/Utils','src/RimMandrake/rimflow','src/RimMandrake/Utils/perf','src/RimMandrake/Utils/art']
args=sys.argv[1:]; p=args[0]; extra=[]
if '--drop' in args: i=args.index('--drop'); extra=args[i+1:]; args=args[:i]
M={}
for a in args[1:]:
    k,v=a.split('='); M[k]=importlib.import_module(v)
s=open(p).read(); T=ast.parse(s); L=s.split('\n'); poisoned=set(extra); drops=[]
def setattrs(node):
    # attributes that the test itself assigns count as missing too (a patch of a gone name)
    return set()
def missing(node):
    for x in ast.walk(node):
        if isinstance(x,ast.Attribute) and isinstance(x.value,ast.Name) and x.value.id in M and not hasattr(M[x.value.id],x.attr): return '%s.%s'%(x.value.id,x.attr)
        if isinstance(x,ast.Call) and getattr(x.func,'attr',getattr(x.func,'id',''))in('object','getattr','setattr','hasattr') and len(x.args)>1 and isinstance(x.args[0],ast.Name) and x.args[0].id in M and isinstance(x.args[1],ast.Constant) and not hasattr(M[x.args[0].id],str(x.args[1].value)): return 'patch '+str(x.args[1].value)
def comp(node):
    c=set()
    for x in ast.walk(node):
        if isinstance(x,ast.comprehension): c|={y.id for y in ast.walk(x.target) if isinstance(y,ast.Name)}
        if isinstance(x,ast.Lambda): c|={a.arg for a in x.args.args+x.args.kwonlyargs}
    return c
def reads(node): return {x.id for x in ast.walk(node) if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Load)}-comp(node)
def binds(node):
    out=set()
    if isinstance(node,(ast.FunctionDef,ast.ClassDef)): return {node.name}
    for x in ast.walk(node):
        if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Store): out.add(x.id)
    return out-comp(node)
def params(fn): return {a.arg for a in fn.args.args+fn.args.kwonlyargs}
def do(body,poison,top=False):
    n=0
    for st in body:
        why=None
        if isinstance(st,(ast.With,ast.If,ast.Try,ast.For,ast.While)):
            heads=[]
            if isinstance(st,ast.With): heads=[i.context_expr for i in st.items]
            elif isinstance(st,(ast.If,ast.While)): heads=[st.test]
            elif isinstance(st,ast.For): heads=[st.iter]
            for h in heads: why=why or missing(h) or next(iter(reads(h)&poison),None)
            if why: drops.append((st,why)); poison|=binds(st); n+=1; continue
            subs=[getattr(st,'body',[]),getattr(st,'orelse',[]),getattr(st,'finalbody',[])]+[h.body for h in getattr(st,'handlers',[])]
            k0=len(drops); tot=sum(len(x) for x in subs); g=sum(do(x,poison) for x in subs if x)
            if len(subs[0]) and all(any(d[0] is q for d in drops[k0:]) for q in subs[0]):
                del drops[k0:]; drops.append((st,'empty')); n+=1
            continue
        if isinstance(st,ast.FunctionDef):
            if top and st.name.startswith(('t_','test')) or not top or True:
                w=missing(st) or next(iter((reads(st)&poison)-binds(ast.Module(st.body,[]))-params(st)),None)
                if w: drops.append((st,w)); poison.add(st.name); n+=1
                else: poison.discard(st.name)
            continue
        why=missing(st) or next(iter(reads(st)&poison),None)
        if why: drops.append((st,why)); poison|=binds(st); n+=1
        else: poison-=binds(st)
    return n
do(T.body,poisoned,True)
for st,why in drops: print(st.lineno,st.end_lineno,why,'|',L[st.lineno-1][:90])
for a,b in sorted({(min([st.lineno]+[d.lineno for d in getattr(st,'decorator_list',[])]),st.end_lineno) for st,_ in drops},reverse=True):
    pre=next((q for q in reversed(L[:a-1]) if q.strip() and not q.strip().startswith('#')),''); nxt=next((q for q in L[b:] if q.strip()),'')
    ind=len(L[a-1])-len(L[a-1].lstrip()); hole=pre.rstrip().endswith(':') and len(nxt)-len(nxt.lstrip())<ind
    L[a-1:b]=[' '*ind+'pass'] if hole else []
t='\n'.join(L); t=re.sub(r'\n{4,}','\n\n\n',t)
try: compile(t,p,'exec')
except SyntaxError as e: print('SYNTAX',e)
open(p,'w').write(t); print(len(s.split('\n')),'->',t.count('\n'))
