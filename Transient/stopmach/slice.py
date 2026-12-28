"""slice.py mod... : delete from each named live module every top-level def/assign that g2 does not reach (CUT ones too). DRY=1 prints only"""
import sys,os; M=sys.argv[1:]; sys.argv=['x']
sys.path.insert(0,'/mnt/d/ClaudeWork/scratch/stopmach')
import g2,ast,json
seen=g2.run(); json.dump([list(k) for k in seen],open('/tmp/seen.json','w'))
for m in M:
    for f in g2.py:
        if os.path.basename(f)[:-3]!=m or f in g2.GO or not f.startswith((g2.P+'rimflow/',g2.P+'Utils/')): continue
        s=open(f).read(); L=s.split('\n'); T=ast.parse(s); drop=[];names=[]
        for n in T.body:
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)): ks=[n.name]
            elif isinstance(n,(ast.Assign,ast.AnnAssign)): ks=[y.id for x in (n.targets if isinstance(n,ast.Assign) else [n.target]) for y in ast.walk(x) if isinstance(y,ast.Name)]
            else: continue
            if not ks or any((f,k) in seen for k in ks): continue
            a=min([n.lineno]+[d.lineno for d in getattr(n,'decorator_list',[])])-1
            while a>0 and L[a-1].startswith('#') and not L[a-1].startswith('#!'): a-=1
            drop.append((a,n.end_lineno)); names+=ks
        for a,b in reversed(drop):
            while b<len(L) and L[b]=='' : b+=1
            del L[a:b]
        t='\n'.join(L)
        import re; t=re.sub(r'\n{4,}','\n\n\n',t)
        print(f,s.count('\n'),'->',t.count('\n'),len(names),' '.join(names)[:int(os.environ.get('W','300'))])
        if not os.environ.get('DRY'): open(f,'w').write(t)
