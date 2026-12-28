"""tcut.py [-n]: cut test functions that touch names that are gone (from /tmp/misst.txt), with their callers; report the rest"""
import sys,re,ast,os
import tplan
DRY='-n' in sys.argv; only=[a for a in sys.argv[1:] if a!='-n']
SKIPF=('selftest_validate_patch','selftest_hand_queue','selftest_direct_launch.py','selftest_seat_restart.py','selftest_mod_built','LeaningScrub','FlowWorks','GimmeSomeSlack','Pyrelands','bridgetools','selftest_said.py','selftest_stop_hold','selftest_guiding_prose','selftest_run_alive','selftest_machine_closed')
MAIN={'main','run','check','fixture','setUp','setup'}
tot=0
for n,m in tplan.M.items():
    p=tplan.full(n)
    if not p or not os.path.exists(p) or not re.search(r'(^|/)(selftest_|test_)|/acceptance/',p): continue
    if any(o in p for o in SKIPF): continue
    if only and not any(o in p for o in only): continue
    m=[r for r in m if not tplan.OK(r[0],r[1])]
    if not m: continue
    s=open(p).read(); T=ast.parse(s); L=s.split('\n')
    # units: top-level functions, and methods test_* of classes
    U={}
    for d in T.body:
        if isinstance(d,ast.FunctionDef): U[d.name]=d
        elif isinstance(d,ast.ClassDef):
            for q in d.body:
                if isinstance(q,ast.FunctionDef): U[d.name+'.'+q.name]=q
    lines=[l for k,x,ls in m for l in ls]
    hit={k for k,d in U.items() if any(d.lineno<=l<=d.end_lineno for l in lines)}
    left=[(k,x) for k,x,ls in m if any(not any(U[h].lineno<=l<=U[h].end_lineno for h in U) for l in ls)]
    # callers cascade
    hitm=hit & {h for h in hit if h.split('.')[-1] in MAIN}
    hit-=hitm
    ch=True
    while ch:
        ch=False
        names={h.split('.')[-1] for h in hit}
        for k,d in U.items():
            if k in hit or k.split('.')[-1] in MAIN: continue
            ref={x.id for x in ast.walk(d) if isinstance(x,ast.Name)}|{x.attr for x in ast.walk(d) if isinstance(x,ast.Attribute) and isinstance(x.value,ast.Name) and x.value.id=='self'}
            if ref&names and not all(r.startswith(('t_','test_')) for r in ref&names): hit.add(k); ch=True
    tests=[k for k in U if k.split('.')[-1].startswith(('t_','test'))]
    ht=[h for h in hit if h in tests]
    row='%s tests %d cut %d other %d'%(n,len(tests),len(ht),len(hit)-len(ht))
    if hitm or left: row+=' MANUAL %s %s'%(sorted(hitm),left[:4])
    if tests and len(ht)==len(tests): print('ALL ',row); continue
    if not hit: print('NONE',row); continue
    print('CUT ',row)
    if DRY: continue
    names={h.split('.')[-1] for h in hit}
    for h in sorted(hit,key=lambda h:-U[h].lineno):
        d=U[h]; a=min([d.lineno]+[x.lineno for x in d.decorator_list]); 
        while a>1 and L[a-2].startswith('#') : a-=1
        del L[a-1:d.end_lineno]
    s='\n'.join(L); s=re.sub(r'\n{4,}','\n\n\n',s)
    for nm in names:
        s=re.sub(r'^\s*%s\(\)\s*(#.*)?\n'%re.escape(nm),'',s,flags=re.M)
        s=re.sub(r'(?<![\w.])%s\b\s*,\s*'%re.escape(nm),'',s)
        s=re.sub(r',\s*%s\b(?=\s*[\]\)])'%re.escape(nm),'',s)
    try: ast.parse(s)
    except SyntaxError as e: print('   SYNTAX',e); s=s
    rest=[nm for nm in names if re.search(r'(?<![\w.])%s\b'%re.escape(nm),s)]
    if rest: print('   STILL NAMED',rest[:6])
    open(p,'w').write(s); tot+=len(ht)
print(tot)
