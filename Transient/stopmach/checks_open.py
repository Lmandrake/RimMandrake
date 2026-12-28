import sys,re,os,collections
sys.path[:0]=['src/RimMandrake/rimflow','src/RimMandrake/Utils']
import model as M
w=M.replay()
c=collections.Counter(); bad=[]
for i,it in w.items.items():
    if it.state in ('done','dropped','superseded'): continue
    texts=[getattr(it,'effect',None)]+[p.get('effect') for p in ((it.shape or {}).get('parts') or []) if isinstance(p,dict)]
    for l in (getattr(it,'live',None),): texts.append(l if isinstance(l,str) else None)
    for t in filter(None,texts):
        c['n']+=1
        for p in set(re.findall(r'(?:src|\.claude|infrastructure|skills|design)/[\w./-]+\.\w+',t)):
            if not os.path.exists(p):
                was=os.system("git cat-file -e origin/main:%s 2>/dev/null"%p)==0
                bad.append((was,i,p,t[:200]))
        if 'list_effect.py' in t: bad.append(('LE',i,'list_effect',t[:200]))
print(c)
for b in sorted(set(bad),key=str): print(b)
