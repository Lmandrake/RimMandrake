"""cut.py <repo> <file with one repo path or fnmatch pattern a line> [--apply] [--keep-test a,b]: delete, then sweep the list rows."""
import ast,sys,os,re,json,fnmatch,subprocess,glob,collections
R=sys.argv[1]; os.chdir(R); APPLY='--apply' in sys.argv
KEEP=set(sys.argv[sys.argv.index('--keep-test')+1].split(',')) if '--keep-test' in sys.argv else set()
tracked=subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.split('\n')
tracked=[t for t in tracked if t and os.path.exists(t)]
pats=[l.strip() for l in open(sys.argv[2]) if l.strip() and not l.startswith('#')]
gone=set()
for p in pats:
    m=[t for t in tracked if t==p] or [t for t in tracked if fnmatch.fnmatch(t,p)] or [t for t in tracked if t.startswith(p.rstrip('/')+'/')]
    if not m: print('NO MATCH',p)
    gone|=set(m)
gonemod={os.path.basename(g)[:-3]:g for g in gone if g.endswith('.py')}
livemod=collections.Counter(os.path.basename(t)[:-3] for t in tracked if t.endswith('.py') and t not in gone)
gm={m for m in gonemod if not livemod[m]}
def imports(f):
    try:t=ast.parse(open(f,encoding='utf-8',errors='replace').read())
    except Exception:return {}
    out=collections.defaultdict(list)
    for n in ast.walk(t):
        if isinstance(n,ast.Import):
            for a in n.names: out[a.name.split('.')[-1]].append(n.lineno); out[a.name.split('.')[0]].append(n.lineno)
        elif isinstance(n,ast.ImportFrom):
            out[(n.module or '').split('.')[-1]].append(n.lineno)
            for a in n.names: out[a.name].append(n.lineno)
        elif isinstance(n,ast.Call) and getattr(n.func,'attr',getattr(n.func,'id',''))in('import_module','__import__','_import','load') and n.args and isinstance(n.args[0],ast.Constant) and isinstance(n.args[0].value,str):
            out[n.args[0].value].append(n.lineno)
    return out
istest=lambda f:os.path.basename(f).startswith(('selftest_','test_')) or '/acceptance/' in f or f.endswith('_accept.py') or f.endswith('_mutants.py')
rx=re.compile(r'\b(%s)\.(py|sh)\b'%'|'.join(sorted(map(re.escape,gm))) if gm else r'(?!)')
hand=[];testgone=set()
for round_ in range(3):
    n0=len(gone)
    for f in tracked:
        if f in gone or not f.endswith('.py'): continue
        im={m:l for m,l in imports(f).items() if m in gm}
        if not im: continue
        if istest(f) and os.path.basename(f) not in KEEP:
            stem=re.sub(r'^(selftest|test)_','',os.path.basename(f)[:-3])
            testgone.add((f,'NAME OF A LIVE MODULE' if livemod.get(stem) else '',','.join(im)))
            gone.add(f)
    if len(gone)==n0: break
for f in tracked:
    if f in gone or not f.endswith(('.py','.sh','.json','.service','.timer','.txt','.toml','.conf')) or f.startswith(('chronicle/','observed/','infrastructure/state/','infrastructure/agents/outside_review','design/','Transient/')): continue
    if f.endswith('.py'):
        for m,l in imports(f).items():
            if m in gm: hand.append((f,l[0],'import '+m))
    try:s=open(f,encoding='utf-8',errors='replace').read()
    except: continue
    for i,ln in enumerate(s.split('\n'),1):
        for m in rx.findall(ln): hand.append((f,i,'names '+m[0]))
print('delete',len(gone),'files; python lines',sum(sum(1 for _ in open(g,errors='replace')) for g in gone if g.endswith('.py')))
print('--- tests deleted with a live module name:'); [print(' ',*t) for t in sorted(testgone) if t[1]]
print('--- other tests deleted by import:',len([t for t in testgone if not t[1]])); [print(' ',t[0].replace('src/RimMandrake/',''),t[2]) for t in sorted(testgone) if not t[1]]
if APPLY: 
    L=sorted(gone)
    for i in range(0,len(L),400): subprocess.run(['git','rm','-q','-f','--']+L[i:i+400],check=True)
    exists=lambda p:bool(glob.glob(p,recursive=True)) if any(c in p for c in '*?[') else os.path.exists(p)
    B='src/RimMandrake/Utils/pipeline_tests.d/'
    rows=0
    for j in glob.glob(B+'tests/*.json'):
        d=json.load(open(j))
        if not os.path.exists(d['test']): os.remove(j); rows+=1; continue
        i=[x for x in d.get('inputs') or [] if exists(x) or not x.startswith(('src/','design/','.claude/','infrastructure/'))]
        if i!=(d.get('inputs') or []):
            d['inputs']=i; open(j,'w').write(json.dumps(d,indent=2,ensure_ascii=False)+'\n'); rows+=1
    for j in glob.glob(B+'pipeline_files/*.json'):
        if not exists(json.load(open(j))['glob']): os.remove(j); rows+=1
    pages=[]
    for j in glob.glob('src/RimMandrake/Utils/boundary_pages.d/*.json'):
        d=json.load(open(j)); t=d.get('tests')
        if t and not os.path.exists(t) and t.split('::')[0] and not os.path.exists(t.split('::')[0]):
            os.remove(j); pages.append(d['page'])
    print('list rows changed',rows,'; pages whose tests are gone:'); [print('  ',p) for p in pages]
    json.dump(pages,open('/mnt/d/ClaudeWork/scratch/stopmach/pages_gone.json','w'))
print('--- hand:',len(hand))
g=collections.defaultdict(list)
for f,i,w in hand: g[f].append('%d:%s'%(i,w.replace('names ','').replace('import ','I:')))
for f,l in sorted(g.items(),key=lambda x:-len(x[1])): print(f.replace('src/RimMandrake/',''),len(l),' '.join(l[:14]))
