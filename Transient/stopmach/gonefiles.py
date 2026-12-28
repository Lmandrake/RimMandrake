"""gonefiles.py [--tests]: string constants in tracked .py that name a file whose basename the branch deleted entirely."""
import ast,subprocess,sys,os,re
sh=lambda *a:subprocess.check_output(a,text=True).split('\n')
now={os.path.basename(p) for p in sh('git','ls-files') if p and os.path.exists(p)}
old={os.path.basename(p) for p in sh('git','ls-tree','-r','--name-only','origin/main') if p}
gone=old-now
tests='--tests' in sys.argv
for f in sh('git','ls-files','src/RimMandrake/rimflow','src/RimMandrake/Utils','.claude','infrastructure','skills'):
    if not f.endswith('.py') or not os.path.exists(f): continue
    if ('selftest' in f)!=tests: continue
    try:T=ast.parse(open(f).read())
    except Exception: continue
    docs=set()
    for n in ast.walk(T):
        if isinstance(n,(ast.Module,ast.FunctionDef,ast.ClassDef)) and n.body and isinstance(n.body[0],ast.Expr): docs.add(id(n.body[0].value))
    for n in ast.walk(T):
        if isinstance(n,ast.Constant) and isinstance(n.value,str) and id(n) not in docs:
            for w in re.findall(r'[\w.\-]+\.(?:json|md|sh|py|service|timer|txt|jsonl)\b',n.value):
                if os.path.basename(w) in gone: print('%s:%d %s | %s'%(f,n.lineno,w,n.value.replace('\n',' ')[:90]))
