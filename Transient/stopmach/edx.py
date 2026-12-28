import re
U='src/RimMandrake/Utils/'; R='src/RimMandrake/rimflow/'
def ed(p,*pairs):
    s=open(p).read()
    for a,b in pairs:
        if s.count(a)!=1: print('!!',p,s.count(a),a[:90]); continue
        s=s.replace(a,b)
    open(p,'w').write(s)
def lines(p,*rs):
    L=open(p).read().split('\n')
    for a,b in sorted(rs,reverse=True): del L[a-1:b]
    open(p,'w').write('\n'.join(L))
def cutb(p,a,b,new=''):
    "drop from marker a up to (not including) marker b"
    s=open(p).read()
    if s.count(a)<1: print('!!',p,'no',a[:80]); return
    i=s.index(a); j=s.index(b,i+len(a)); open(p,'w').write(s[:i]+new+s[j:])
