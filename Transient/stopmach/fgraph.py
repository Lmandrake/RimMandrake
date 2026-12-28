"""fgraph.py: function-level reach. nodes (file, name) ; name '' = module body. Usage: import and call build()."""
import ast,os,re,subprocess,sys,json,collections,time
P='src/RimMandrake/'
def files():
    t=[x for x in subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.split('\n') if x and os.path.exists(x)]
    return t
TEST=lambda f:bool(re.match(r'(selftest|mutate|test|accept)_',os.path.basename(f))) or '/acceptance/' in f or '/selftests/' in f or f.endswith(('_accept.py','_mutants.py','_mutate.py'))
SKIP=('chronicle/','observed/','Transient/','design/','infrastructure/state/items','infrastructure/agents/outside')
def build():
    t=files(); py=[x for x in t if x.endswith('.py') and not x.startswith(SKIP) and not TEST(x)]
    bym=collections.defaultdict(list)
    for f in py: bym[os.path.basename(f)[:-3]].append(f)
    def res(name,frm):
        c=bym.get(name) or []
        if len(c)<=1: return c
        d=os.path.dirname(frm)
        s=[x for x in c if os.path.dirname(x)==d]
        if s: return s
        s=[x for x in c if x.startswith((P+'rimflow/',P+'Utils/')) and os.path.dirname(x) in (P+'rimflow',P+'Utils')]
        return s or c
    base={os.path.basename(f):f for f in py}
    names={};edges=collections.defaultdict(set);span={}
    trees={}
    for f in py:
        try: trees[f]=ast.parse(open(f,encoding='utf-8',errors='replace').read())
        except Exception: continue
        d={}
        for n in trees[f].body:
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)): d[n.name]=n
            elif isinstance(n,(ast.Assign,ast.AnnAssign)):
                for x in (n.targets if isinstance(n,ast.Assign) else [n.target]):
                    for y in ast.walk(x):
                        if isinstance(y,ast.Name): d.setdefault(y.id,n)
        names[f]=d
    for f,tr in trees.items():
        d=names[f]
        glob={}   # alias -> files at module level
        gfrom={}
        def imps(node,al,fr):
            for n in ast.walk(node):
                if isinstance(n,ast.Import):
                    for a in n.names:
                        r=res(a.name.split('.')[-1],f)
                        if r: al[a.asname or a.name.split('.')[-1]]=r
                elif isinstance(n,ast.ImportFrom):
                    for a in n.names:
                        r=res(a.name,f)
                        src=res((n.module or '').split('.')[-1],f) if n.module else []
                        if src and any(a.name in names.get(s,{}) for s in src): fr[a.asname or a.name]=[(s,a.name) for s in src]
                        elif r: al[a.asname or a.name]=r
        def dyn(v):
            if isinstance(v,ast.Call) and v.args and isinstance(v.args[0],ast.Constant) and isinstance(v.args[0].value,str):
                fn=v.func.attr if isinstance(v.func,ast.Attribute) else getattr(v.func,'id','')
                if fn in('_import','import_module','__import__','_mod','_load','lazy','_lazy'): return res(v.args[0].value.split('.')[-1],f)
            return None
        _imps=imps
        def imps(node,al,fr):
            _imps(node,al,fr)
            for n in ast.walk(node):
                if isinstance(n,ast.Assign):
                    prs=[(t,n.value) for t in n.targets]
                    for t,v in list(prs):
                        if isinstance(t,ast.Tuple) and isinstance(v,ast.Tuple) and len(t.elts)==len(v.elts): prs+=list(zip(t.elts,v.elts))
                    for t,v in prs:
                        r=dyn(v)
                        if r: al[t.id if isinstance(t,ast.Name) else 'self.'+getattr(t,'attr','?')]=r
        body=[n for n in tr.body if not isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
        for n in body: imps(n,glob,gfrom)
        # imports anywhere bind an alias used through globals (lazy modules): include function-level ones per function
        def add(src,node,al,fr):
            E=edges[src]
            for n in ast.walk(node):
                if isinstance(n,ast.Name):
                    if n.id in fr:
                        for k in fr[n.id]: E.add(k)
                    if n.id in d and n.id not in al: E.add((f,n.id))
                    if n.id in al:
                        for g in al[n.id]: E.add((g,''))
                elif isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id in al:
                    for g in al[n.value.id]:
                        if n.attr in names.get(g,{}): E.add((g,n.attr))
                elif isinstance(n,ast.Attribute) and dyn(n.value):
                    for g in dyn(n.value):
                        E.add((g,''))
                        if n.attr in names.get(g,{}): E.add((g,n.attr))
                elif isinstance(n,ast.Attribute) and isinstance(n.value,ast.Attribute) and 'self.'+n.value.attr in al:
                    for g in al['self.'+n.value.attr]:
                        if n.attr in names.get(g,{}): E.add((g,n.attr))
                elif isinstance(n,ast.Constant) and isinstance(n.value,str) and len(n.value)<4000:
                    for m in re.findall(r'(\w+\.py)\b',n.value):
                        if m in base and base[m]!=f and ' ' not in n.value.strip()[:60].split(m)[0][-1:]+'x' : E.add((base[m],'main'));E.add((base[m],''))
                    if re.fullmatch(r'\w+',n.value) and n.value in bym and n.value not in d and '_' in n.value:
                        pass
        for n in tr.body:
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                al=dict(glob);fr=dict(gfrom); imps(n,al,fr); doc=ast.get_docstring(n)
                nn=n
                if doc is not None and len(n.body)>0:
                    nn=ast.Module(body=[*n.body[1:],*([ast.Expr(x) for x in getattr(n,'decorator_list',[])]),*([ast.Expr(x) for x in n.args.defaults+[k for k in n.args.kw_defaults if k]] if hasattr(n,'args') else [])],type_ignores=[])
                add((f,n.name),nn,al,fr); span[(f,n.name)]=n.end_lineno-n.lineno+1
                edges[(f,n.name)].add((f,''))
            elif isinstance(n,(ast.Assign,ast.AnnAssign)):
                tg=[y.id for x in (n.targets if isinstance(n,ast.Assign) else [n.target]) for y in ast.walk(x) if isinstance(y,ast.Name)]
                for k in tg or ['']: add((f,k),n,glob,gfrom); span[(f,k)]=n.end_lineno-n.lineno+1
            elif isinstance(n,ast.If) and '__main__' in ast.dump(n.test): add((f,'main'),n,glob,gfrom)
            elif isinstance(n,ast.Expr) and isinstance(n.value,ast.Constant): pass
            elif not isinstance(n,(ast.Import,ast.ImportFrom)): add((f,''),n,glob,gfrom)
    return py,names,edges,span,trees,base
def reach(edges,roots,cut):
    seen={};st=[(r,None) for r in roots]
    while st:
        k,p=st.pop()
        if k in seen or cut(k[0]): continue
        seen[k]=p
        for g in edges.get(k,()):
            if g not in seen: st.append((g,k))
    return seen
