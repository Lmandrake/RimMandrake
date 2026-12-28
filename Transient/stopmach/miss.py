"""miss.py [--tests] [--str] [path substr...]: imports of gone modules, attributes that a live module no longer has, undefined names (pyflakes)"""
import ast,os,re,subprocess,sys,collections
sys.path.insert(0,'/mnt/d/ClaudeWork/scratch/stopmach'); sys.path.insert(0,'/mnt/d/ClaudeWork/scratch/stopmach/py')
A=[a for a in sys.argv[1:] if not a.startswith('--')]
TE='--tests' in sys.argv; ST='--str' in sys.argv
import fgraph as G
now=G.files(); old=subprocess.run(['git','ls-tree','-r','--name-only','a2445c3aa444~1'],capture_output=True,text=True).stdout.split('\n')
nowp={os.path.basename(f)[:-3] for f in now if f.endswith('.py')}
gone={os.path.basename(f)[:-3] for f in old if f.endswith('.py') and not f.startswith(('design/','chronicle/'))}-nowp
goneany={os.path.basename(f) for f in old if f and not f.startswith(('design/','chronicle/','infrastructure/state'))}-{os.path.basename(f) for f in now}
SK=('chronicle/','observed/','Transient/','design/','infrastructure/state')
py=[f for f in now if f.endswith('.py') and not f.startswith(SK) and (TE or not G.TEST(f))]
byn=collections.defaultdict(list)
for f in now:
    if f.endswith('.py') and not f.startswith(SK): byn[os.path.basename(f)[:-3]].append(f)
top={}
def defs(f):
    if f in top: return top[f]
    s=set(); dynamic=False
    try: T=ast.parse(open(f,errors='replace').read())
    except Exception: top[f]=None; return None
    for n in ast.walk(T):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)): s.add(n.name)
        elif isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store): s.add(n.id)
        elif isinstance(n,(ast.Import,ast.ImportFrom)):
            for a in n.names:
                if a.name=='*': dynamic=True
                s.add((a.asname or a.name).split('.')[0])
        elif isinstance(n,ast.Global): s|=set(n.names)
    if '__getattr__' in s or dynamic: s=None
    top[f]=s; return s
def res(name,frm):
    c=byn.get(name) or []
    if len(c)<=1: return c
    d=os.path.dirname(frm); x=[y for y in c if os.path.dirname(y)==d]
    return x or c
import io,contextlib
from pyflakes import checker as PC, messages as PM
tot=0
for f in sorted(py):
    if A and not any(a in f for a in A): continue
    src=open(f,errors='replace').read()
    try: T=ast.parse(src)
    except SyntaxError as e: print(f,'SYNTAX',e); continue
    out=[]; al={}
    for n in ast.walk(T):
        if isinstance(n,ast.Import):
            for a in n.names:
                b=a.name.split('.')[-1]
                if b in gone and not byn.get(b): out.append((n.lineno,'IMPORT',b))
                elif byn.get(b): al.setdefault(a.asname or a.name,set()).update(res(b,f))
        elif isinstance(n,ast.ImportFrom):
            b=(n.module or '').split('.')[-1]
            if b in gone and not byn.get(b): out.append((n.lineno,'FROM',b))
            elif byn.get(b):
                for a in n.names:
                    ds=[defs(x) for x in res(b,f)]
                    if ds and all(d is not None and a.name not in d for d in ds): out.append((n.lineno,'NAME',b+'.'+a.name))
            for a in n.names:
                if a.name in gone and not byn.get(a.name) and not n.module: out.append((n.lineno,'FROM',a.name))
        elif isinstance(n,ast.Assign) and isinstance(n.value,ast.Call) and n.value.args and isinstance(n.value.args[0],ast.Constant) and isinstance(n.value.args[0].value,str):
            fn=n.value.func.attr if isinstance(n.value.func,ast.Attribute) else getattr(n.value.func,'id','')
            b=n.value.args[0].value
            if fn in('_import','import_module','__import__'):
                if b in gone: out.append((n.lineno,'DYN',b))
                elif byn.get(b) and isinstance(n.targets[0],ast.Name): al.setdefault(n.targets[0].id,set()).update(res(b,f))
        if ST and isinstance(n,ast.Constant) and isinstance(n.value,str) and len(n.value)<3000:
            for m in re.findall(r'[\w.-]+\.(?:py|json|sh|md)\b',n.value):
                if m in goneany: out.append((n.lineno,'STR',m))
    for n in ast.walk(T):
        if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id in al:
            ds=[defs(x) for x in al[n.value.id]]
            if ds and all(d is not None and n.attr not in d for d in ds) and not n.attr.startswith('__'): out.append((n.lineno,'ATTR',n.value.id+'.'+n.attr))
    if not TE or A:
        for m in PC.Checker(T,f).messages:
            if isinstance(m,PM.UndefinedName): out.append((m.lineno,'UNDEF',m.message_args[0]))
    if out:
        tot+=len(out); g=collections.defaultdict(list)
        for l,k,x in sorted(set(out)): g[(k,x)].append(l)
        print('##',f.replace('src/RimMandrake/',''),len(out)); print('   ',' | '.join('%s %s @%s'%(k,x,','.join(map(str,v[:8]))) for (k,x),v in sorted(g.items(),key=lambda z:z[1][0]))[:int(os.environ.get('W','1500'))])
print('total',tot)
