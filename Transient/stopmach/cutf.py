"""cutf.py FILE name... : cut named defs (function, class, Class.method or a bare method name) and their mentions in lists and bare calls. Also `L10-20` cuts lines (applied first)."""
import ast,re,sys
p=sys.argv[1]
if not p.startswith('src') and not p.startswith('.claude') and not p.startswith('infra'): p='src/RimMandrake/'+p
s=open(p).read(); want=sys.argv[2:]
L=s.split('\n')
for w in sorted([w for w in want if re.fullmatch(r'L\d+(-\d+)?',w)],key=lambda w:-int(re.findall(r'\d+',w)[0])):
    a,*b=map(int,re.findall(r'\d+',w)); del L[a-1:(b or [a])[0]]
want=[w for w in want if not re.fullmatch(r'L\d+(-\d+)?',w)]
s='\n'.join(L); T=ast.parse(s); U={}
for d in T.body:
    if isinstance(d,(ast.FunctionDef,ast.ClassDef)): U[d.name]=d
    if isinstance(d,ast.ClassDef):
        for q in d.body:
            if isinstance(q,ast.FunctionDef): U[d.name+'.'+q.name]=q; U.setdefault(q.name,q)
    if isinstance(d,ast.Assign) and isinstance(d.targets[0],ast.Name): U.setdefault(d.targets[0].id,d)
for w in want:
    if w not in U: print('NO',w)
cut=sorted({(U[w].lineno,U[w].end_lineno,w.split('.')[-1]) for w in want if w in U},reverse=True)
decs={U[w].lineno:min([U[w].lineno]+[x.lineno for x in getattr(U[w],'decorator_list',[])]) for w in want if w in U}
for a0,b,n in cut:
    a=decs[a0]
    while a>1 and L[a-2].startswith('#'): a-=1
    del L[a-1:b]
s='\n'.join(L); s=re.sub(r'\n{4,}','\n\n\n',s)
for _,_,nm in cut:
    e=re.escape(nm)
    s=re.sub(r'^\s*%s\(\),?\s*(#.*)?\n'%e,'',s,flags=re.M)
    s=re.sub(r'^\s*[\(\[]?["\'][^"\'\n]*["\'],\s*%s[\)\]],?[ \t]*\n'%e,'',s,flags=re.M)
    s=re.sub(r'(?<![\w.])%s\b\s*,\s*'%e,'',s)
    s=re.sub(r',\s*%s\b(?=\s*[\]\)])'%e,'',s)
try: T=ast.parse(s)
except SyntaxError as x: print('SYNTAX',x)
else:
    for d in T.body:
        if isinstance(d,ast.ClassDef) and not d.body: print('EMPTY',d.name)
for _,_,nm in cut:
    m=[(i+1,l.strip()[:120]) for i,l in enumerate(s.split('\n')) if re.search(r'(?<![\w])%s\b'%re.escape(nm),l)]
    if m: print('  STILL',nm,m[:4])
# unused top-level helpers
try:
    T=ast.parse(s)
    un=[d.name for d in T.body if isinstance(d,ast.FunctionDef) and not d.name.startswith(('t_','test')) and len(re.findall(r'\b%s\b'%d.name,s))==1]
    if un: print('  UNUSED',un)
except SyntaxError: pass
open(p,'w').write(s)
