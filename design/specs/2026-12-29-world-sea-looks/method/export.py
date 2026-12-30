# SEA_WORK=<scratch> python3 export.py <map table dump>: the tiles of the Twilight Sea and the Grey Sea as triangles, as Build() in RM_WorldSeaLooks.cs makes them
import sys,collections,numpy as np,math
import os
W=os.environ['SEA_WORK']+'/'      # a scratch folder; argv[1] = the map table dump of the planet
U=os.path.join(os.path.dirname(os.path.abspath(__file__)),*['..']*4,'src','RimMandrake','Utils')
sys.path[:0]=[U+'/maptable',U]
import planet as P
p=P.read_dump(sys.argv[1])
V=np.asarray(p.geom.vec,float)
def corners(t):
    n=p.near(t); c=V[t]; a=np.cross(c,[0,1,.01]);a/=np.linalg.norm(a);b=np.cross(c,a)
    n=sorted(n,key=lambda k:math.atan2(V[k]@b,V[k]@a))
    out=[];tri=[]
    for i,k in enumerate(n):
        k2=n[(i+1)%len(n)]
        m=V[t]+V[k]+V[k2]; out.append(m/np.linalg.norm(m)); tri.append((k,k2))
    return out,tri
R=100.
rows=[];lens=[]
import json
info={}
for sea in ('RM_TwilightSea','RM_GreySea'):
    T=[t for t in p.tiles if p.tiles[t].biome==sea]
    water=set(t for t in p.tiles if p.tiles[t].biome in P.SEAS)
    m=V[T].sum(0);m/=np.linalg.norm(m)
    ang=max(math.degrees(math.acos(V[t]@m)) for t in T)
    f0=np.cross([0,1,0] if abs(m[1])<.9 else [1,0,0],m);f0/=np.linalg.norm(f0);f1=np.cross(m,f0)
    w=np.mean([np.linalg.norm(V[t]-V[n]) for t in T for n in p.near(t)])*R
    info[sea]=dict(n=len(T),mean=m.tolist(),angle=ang,width=w,edge=[t for t in T][:3])
    coast=[]
    C={}
    for t in T:
        cs,tr=corners(t);C[t]=(cs,tr)
        for c,(a,b) in zip(cs,tr):
            if a not in water or b not in water: coast.append(c)
    # other seas' coast too
    coast=np.array(coast)
    def dist(q): return np.min(np.linalg.norm(coast-q,axis=1))*R/w
    buf=[]
    for t in T:
        cs,tr=C[t]
        def vert(q,share): 
            d=dist(q); return [*(q*(R+.004)),(q@f0)*R/w,(q@f1)*R/w,min(d/4,1),share]
        n=len(cs); c0=vert(V[t],1.)
        # one inner ring
        outer=[vert(c,(1+sum(p.tiles[k].biome==sea for k in ab))/3 if all(k in water for k in ab) else 1.) for c,ab in zip(cs,tr)]
        inner=[vert((V[t]+c)/2,1.) for c in cs]
        for i in range(n):
            j=(i+1)%n
            for v in (c0,inner[i],inner[j],inner[i],outer[i],outer[j],inner[i],outer[j],inner[j]): buf+=v
    np.array(buf,'f4').tofile(W+'%s.bin'%sea)
land=[];cols={}
import random
for t in p.tiles:
    b=p.tiles[t].biome
    if b in P.SEAS: col={'RM_TheScald':(64,118,126),'RM_GreySea':(84,111,130),'RM_TwilightSea':(38,60,86),'RM_TheChill':(13,16,22)}[b]
    else:
        random.seed(b);col=cols.setdefault(b,(random.randint(90,190),random.randint(90,150),random.randint(70,120)))
    if t%1==0:
        cs,_=corners(t)
        for i in range(1,len(cs)-1):
            for q in (cs[0],cs[i],cs[i+1]): land+=[*(q*R),*[x/255 for x in col]]
np.array(land,'f4').tofile(W+'base.bin')
json.dump(info,open(W+'info.json','w'));print(info)
