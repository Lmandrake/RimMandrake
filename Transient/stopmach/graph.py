"""reachability of repo programs from live roots. Edges: imports (any depth) and '<name>.py' in non-docstring strings."""
import ast,os,re,sys,json,subprocess,glob,collections
R=sys.argv[1]; os.chdir(R)
files=[f for f in subprocess.run(['git','ls-files','*.py','*.sh'],capture_output=True,text=True).stdout.split('\n') if f and (f.startswith('src/') or f.startswith('infrastructure/') or f.startswith('.claude') or f.startswith('skills/')) and os.path.exists(f)]
rootsh=[f for f in subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.split('\n') if f and '/' not in f and os.path.isfile(f) and open(f,'rb').read(2)==b'#!']
stem=collections.defaultdict(list)
for f in files: stem[os.path.basename(f).rsplit('.',1)[0]].append(f)
def modfiles(n):
    return [f for f in stem.get(n.split('.')[-1],[]) if f.endswith('.py')]
NAME=re.compile(r'([A-Za-z0-9_]+\.(?:py|sh))\b')
def base(n):
    return [f for f in stem.get(n.rsplit('.',1)[0],[]) if f.endswith(n)]
E={}
for f in files+rootsh:
    s=open(f,encoding='utf-8',errors='replace').read(); out={}
    if f.endswith('.py') or 'python' in s[:60]:
        try: t=ast.parse(s)
        except Exception: t=None
        if t:
            doc=set()
            for n in ast.walk(t):
                if isinstance(n,ast.Expr) and isinstance(n.value,ast.Constant): doc.add(id(n.value))
            for n in ast.walk(t):
                if isinstance(n,ast.Import):
                    for a in n.names:
                        for g in modfiles(a.name): out.setdefault(g,'import')
                elif isinstance(n,ast.ImportFrom):
                    for g in modfiles(n.module or ''): out.setdefault(g,'import')
                    for a in n.names:
                        for g in modfiles(a.name): out.setdefault(g,'import')
                elif isinstance(n,ast.Constant) and isinstance(n.value,str) and id(n) not in doc:
                    for m in NAME.findall(n.value):
                        for g in base(m): out.setdefault(g,'string')
        E[f]=out; continue
    for ln in s.split('\n'):
        if ln.strip().startswith('#'): continue
        for m in NAME.findall(ln):
            for g in base(m): out.setdefault(g,'string')
    E[f]=out
json.dump({'edges':E,'root':rootsh},open('/mnt/d/ClaudeWork/scratch/stopmach/edges.json','w'))
print(len(files),'files',sum(map(len,E.values())),'edges')
