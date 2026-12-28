"""classify tests by /tmp/misst.txt: module-level misses vs function-level. prints DEL / LIVE-MOD / CUT"""
import re,ast,os,subprocess
M={};cur=None
for l in open('/tmp/misst.txt'):
    if l.startswith('## '): cur=l.split()[1]; continue
    if cur and l.startswith('    '):
        M[cur]=[(k,x,[int(n) for n in ln.split(',')]) for k,x,ln in re.findall(r'(\w+) (\S+) @([\d,]+)',l)]
B={};cur=None
for l in open('/tmp/misst_base.txt'):
    if l.startswith('## '): cur=l.split()[1]; continue
    if cur and l.startswith('    '): B.setdefault(cur,set()).update((k,x) for k,x in re.findall(r'(\w+) (\S+) @[\d,]+',l))
M={f:[r for r in m if (r[0],r[1]) not in B.get(f,())] for f,m in M.items()}; M={f:m for f,m in M.items() if m}
tr={x for x in subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.split('\n')}
def full(n):
    for p in ('','src/RimMandrake/'):
        if p+n in tr: return p+n
live={os.path.basename(x)[:-3] for x in tr if x.endswith('.py')}
OK=lambda k,x: k=='NAME' and x.startswith('mock.')
if __name__=='__main__':
    D=[];V=[];C=[]
    for n,m in M.items():
        p=full(n)
        if not p or not os.path.exists(p): continue
        if not re.search(r'(^|/)(selftest_|test_)|/acceptance/',p): continue
        m=[r for r in m if not OK(r[0],r[1])]
        if not m: continue
        T=ast.parse(open(p,errors='replace').read())
        spans=[(d.lineno,d.end_lineno) for d in T.body if isinstance(d,(ast.FunctionDef,ast.ClassDef))]
        fn=lambda l:any(a<=l<=b for a,b in spans)
        ml=[(k,x) for k,x,ls in m if any(not fn(l) for l in ls)]
        nf=len(spans); hit={(a,b) for k,x,ls in m for l in ls for a,b in spans if a<=l<=b}
        base=os.path.basename(p)[:-3]; subj=re.sub(r'^selftest_|^test_|_accept$','',base)
        gi=[x for k,x in ml if k in('IMPORT','FROM','DYN')]
        row=(p.replace('src/RimMandrake/',''),nf,len(hit),gi or ml[:4])
        if gi: (V if subj in live else D).append(row)
        elif ml: V.append(row)
        else: C.append(row)
    for t,r in (('DEL',D),('LOOK',V),('CUT',C)):
        print('=====',t,len(r))
        for x in sorted(r): print(' ',x[0],x[1],x[2],' '.join(str(g) for g in x[3])[:140])
