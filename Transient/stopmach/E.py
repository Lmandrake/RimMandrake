"""edit helpers: with F('rimflow/x.py') as f: f.sub(a,b); f.rmdef('name',...); f.cut(start,end) (end stays)"""
import ast, os
ROOT='/home/mandrake/rm/runs/clones/RIMMANDRAKE_RIMMANDRAKE_STOP_THE_MACHINERY_THE_DIAGNOSIS.det/src/RimMandrake/'
class F:
    def __init__(s,p): s.p=p if p.startswith('/') else ROOT+p; s.t=open(s.p,encoding='utf-8').read(); s.bad=[]
    def __enter__(s): return s
    def __exit__(s,*a):
        if a[0]: return False
        if s.p.endswith('.py'):
            try: compile(s.t,s.p,'exec')
            except SyntaxError as e: s.bad.append('SYNTAX %s'%e)
        open(s.p,'w',encoding='utf-8').write(s.t)
        if s.bad: print(s.p[len(ROOT):], s.bad)
    def sub(s,a,b,n=1):
        c=s.t.count(a)
        if c<1 or (n==1 and c>1): s.bad.append('%dx %r'%(c,a[:90])); return
        s.t=s.t.replace(a,b)
    def cut(s,a,b,to=''):
        i=s.t.find(a)
        if i<0: s.bad.append('no start %r'%a[:80]); return
        j=s.t.find(b,i+len(a)) if b else len(s.t)
        if j<0: s.bad.append('no end %r'%b[:80]); return
        s.t=s.t[:i]+to+s.t[j:]
    def rmdef(s,*names):
        for n in names:
            tr=ast.parse(s.t); L=s.t.split('\n'); hit=False
            for nd in tr.body:
                ns=[nd.name] if hasattr(nd,'name') else [t.id for t in getattr(nd,'targets',[]) if isinstance(t,ast.Name)]
                if n in ns:
                    a=min([nd.lineno]+[d.lineno for d in getattr(nd,'decorator_list',[])])-1; b=nd.end_lineno
                    while a>0 and L[a-1].startswith('#') : a-=1
                    while b<len(L) and not L[b].strip(): b+=1
                    s.t='\n'.join(L[:a]+L[b:]); hit=True; break
            if not hit: s.bad.append('no def %s'%n)
    def lines(s,a,b,to=None):
        L=s.t.split('\n'); L[a-1:b]=[] if to is None else to.split('\n'); s.t='\n'.join(L)
