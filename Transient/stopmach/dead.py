"""dead.py <repo> <file.py>...: top-level names of each file that no other code of the repo names (iterated within the file)"""
import ast,re,subprocess,sys,os
repo=sys.argv[1]; files=sys.argv[2:]
def blob(ex):
    out=subprocess.run(['git','-C',repo,'grep','-hIow','-E','[A-Za-z_][A-Za-z_0-9]{3,}','--','*.py','*.sh','*.json','.claude','pipe','game','acct','publish','bridge','sound',':!'+ex,':!*selftest*',':!chronicle',':!observed',':!Transient',':!design'],capture_output=True,text=True).stdout
    return set(out.split())
for f in files:
    rel=os.path.relpath(os.path.join(repo,f),repo); s=open(os.path.join(repo,rel),encoding='utf-8').read(); t=ast.parse(s)
    other=blob(rel)
    nodes={}
    rest=set()
    for n in t.body:
        nm=[n.name] if isinstance(n,(ast.FunctionDef,ast.ClassDef)) else [x.id for x in n.targets if isinstance(x,ast.Name)] if isinstance(n,ast.Assign) else []
        uses={x.id for x in ast.walk(n) if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Load)}|{x.attr for x in ast.walk(n) if isinstance(x,ast.Attribute)}|{x.value for x in ast.walk(n) if isinstance(x,ast.Constant) and isinstance(x.value,str) and re.fullmatch(r'\w+',x.value)}
        if nm:
            for k in nm: nodes.setdefault(k,[set(),n.lineno,n.end_lineno]); nodes[k][0]|=uses
        else: rest|=uses
    live=set(k for k in nodes if k in rest or k in other or k in('main',)); todo=list(live)
    while todo:
        for u in nodes[todo.pop()][0]:
            if u in nodes and u not in live: live.add(u); todo.append(u)
    d=[(k,v[1],v[2]) for k,v in nodes.items() if k not in live]
    print(rel,'dead:',sum(b-a+1 for _,a,b in d),'lines'); 
    for k,a,b in sorted(d,key=lambda x:x[1]): print('  ',k,a,b)
