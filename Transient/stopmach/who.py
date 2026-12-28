"""who.py mod... : non-GO files that import a module, with the names used (tests listed as count)."""
import ast,json,os,subprocess,sys
R=subprocess.check_output(['git','rev-parse','--show-toplevel'],text=True).strip()
go=json.load(open('/tmp/go.json')); go=set(go if isinstance(go,list) else go.keys())
gb={os.path.basename(g)[:-3] for g in go}|set(open('/tmp/go_extra').read().split())
fs=[f for f in subprocess.check_output(['git','-C',R,'ls-files','*.py'],text=True).split('\n') if f and os.path.exists(os.path.join(R,f)) and not f.startswith('Transient')]
want=set(sys.argv[1:]); out={w:{} for w in want}
for f in fs:
    t=open(os.path.join(R,f),errors='replace').read()
    if not any(w in t for w in want): continue
    try: T=ast.parse(t)
    except SyntaxError: continue
    al={}
    for n in ast.walk(T):
        if isinstance(n,ast.Import):
            for a in n.names:
                b=a.name.split('.')[-1]
                if b in want: al[a.asname or a.name]=b; out[b].setdefault(f,set())
        elif isinstance(n,ast.ImportFrom):
            b=(n.module or '').split('.')[-1]
            if b in want: out[b].setdefault(f,set()).update(a.name for a in n.names)
            for a in n.names:
                if a.name in want: al[a.asname or a.name]=a.name; out[a.name].setdefault(f,set())
        elif isinstance(n,ast.Constant) and isinstance(n.value,str) and len(n.value)<120:
            for w in want:
                if w+'.py' in n.value: out[w].setdefault(f,set()).add('"%s"'%n.value[:60])
    for n in ast.walk(T):
        if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id in al: out[al[n.value.id]][f].add(n.attr)
for w in sys.argv[1:]:
    print('##',w); tests=0
    for f,s in sorted(out[w].items()):
        b=os.path.basename(f)
        if 'selftest' in b or b.startswith('accept_') or '/tests/' in f: tests+=1; continue
        if b[:-3]==w: continue
        print('  ',('GO ' if b[:-3] in gb else '   ')+f.replace('src/RimMandrake/',''),sorted(s)[:14])
    print('   tests',tests)
