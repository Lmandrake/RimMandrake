"""ext.py mod : for each top-level def of rimflow/<mod>.py or Utils/<mod>.py: external non-test users, else internal callers"""
import ast,re,subprocess,sys,os
R=subprocess.check_output(['git','rev-parse','--show-toplevel'],text=True).strip(); os.chdir(R)
m=sys.argv[1]
fs=[f for f in subprocess.check_output(['git','ls-files','*.py','pipe','acct','publish','*.sh'],text=True).split() if os.path.exists(f)]
me=[f for f in fs if f.endswith('/%s.py'%m)][0]
src=open(me).read(); T=ast.parse(src)
defs={}
for n in T.body:
    if hasattr(n,'name'): defs[n.name]=n
    elif isinstance(n,ast.Assign):
        for t in n.targets:
            if isinstance(t,ast.Name): defs[t.id]=n
ext={d:set() for d in defs}
for f in fs:
    if f==me or 'selftest' in f or '/acceptance' in f or f.startswith(('design/','Transient','infrastructure')) or '/test' in f: continue
    s=open(f,errors='replace').read()
    if m not in s: continue
    al=set(re.findall(r'(?:import|_import\("?)\s*%s\s+as\s+(\w+)'%m,s))|({m} if re.search(r'import[^\n]*\b%s\b'%m,s) else set())
    al|=set(re.findall(r'(\w+)\s*=\s*\w*import\w*\(["\']%s["\']'%m,s))
    fr=set()
    for x in re.findall(r'from %s import ([^\n]+)'%m,s): fr|=set(re.findall(r'\w+',x))
    for d in defs:
        if d in fr or any(re.search(r'\b%s\.%s\b'%(a,d),s) for a in al): ext[d].add(os.path.basename(f))
calls={}
for d,n in defs.items():
    names={x.id for x in ast.walk(n) if isinstance(x,ast.Name)}
    calls[d]=names&set(defs)-{d}
top=set()
for n in T.body:
    if not hasattr(n,'name') and not isinstance(n,ast.Assign):
        top|={x.id for x in ast.walk(n) if isinstance(x,ast.Name)}&set(defs)
rev={d:[c for c in defs if d in calls[c]] for d in defs}
for d,n in defs.items():
    if len(sys.argv)>2 and sys.argv[2]=='-f' and not isinstance(n,(ast.FunctionDef,ast.ClassDef)): continue
    print('%-28s %4d  %s | %s'%(d,n.end_lineno-n.lineno+1,','.join(sorted(ext[d]))[:110],','.join(rev[d])[:90]+(' TOP' if d in top else '')))
