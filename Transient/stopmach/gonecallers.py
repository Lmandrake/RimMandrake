"""gonecallers.py FILE...: for each def of main gone in wip, the callers in main that sit in functions still in wip."""
import ast,subprocess,sys,re,os
def main_text(p):
    r=subprocess.run(["git","show","main:"+p],capture_output=True,text=True); return r.stdout if r.returncode==0 else None
def defs(t):
    out={}
    for n in ast.walk(ast.parse(t)):
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)): out.setdefault(n.name,(n.lineno,n.end_lineno))
    return out
live=[f for f in subprocess.run(["git","ls-files","src","skills",".claude"],capture_output=True,text=True).stdout.split() if f.endswith(".py") and "selftest_" not in f and os.path.exists(f)]
cache={}
def info(f):
    if f not in cache:
        t=main_text(f)
        try: cache[f]=(t,defs(t),defs(open(f).read())) if t else None
        except SyntaxError: cache[f]=None
    return cache[f]
for p in sys.argv[1:]:
    t,d,w=info(p); gone=[n for n in d if n not in w]; print("==",p,len(gone))
    names=set(gone)
    hits={}
    grep=subprocess.run(["git","grep","-nwE","|".join(sorted(names)) or "zzz","main","--","src/*.py","skills/*.py",".claude/*.py"],capture_output=True,text=True).stdout
    for l in grep.splitlines():
        _,f,ln,txt=l.split(":",3); ln=int(ln)
        if f not in live or txt.lstrip().startswith("#"): continue
        for n in names:
            if re.search(r"\b%s\b"%re.escape(n),txt):
                i=info(f)
                if not i: continue
                enc=[k for k,(a,b) in i[1].items() if a<=ln<=b]
                if any(k not in i[2] for k in enc): continue   # its caller is gone too
                if not re.search(r"(\.|\b)%s\s*\(|[=(, ]%s\b"%(n,n),txt): continue
                if f!=p and not re.search(r"\.%s\b|import.*\b%s\b"%(n,n),txt): continue
                hits.setdefault(n,[]).append("%s:%d in %s: %s"%(os.path.basename(f),ln,enc[-1] if enc else "-",txt.strip()[:110]))
    for n in gone:
        if hits.get(n):
            print(" ",n); [print("      ",h) for h in hits[n][:5]]
