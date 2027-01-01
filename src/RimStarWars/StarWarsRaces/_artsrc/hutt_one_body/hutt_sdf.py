#!/usr/bin/env python3
"""The Hutt as one solid: a distance field (one body, every part flows into the next), made a mesh, its hide folded, its colours laid.
x forward, y to his left, z up; 1 unit = 1 square of the map (1.52 m). build(pose) -> verts, faces, colours."""
import numpy as np
from concurrent.futures import ProcessPoolExecutor
F=np.float32
def smin(a,b,k):
    h=np.maximum(k-np.abs(a-b),0)/k
    return np.minimum(a,b)-h*h*h*k*(1/6.)
def smax(a,b,k): return -smin(-a,-b,k)
def ell(p,c,r,rot=0.):
    x,y,z=(p[i]-c[i] for i in range(3))
    if rot: ca,sa=np.cos(rot),np.sin(rot); x,z=ca*x+sa*z,-sa*x+ca*z
    q=np.sqrt((x/r[0])**2+(y/r[1])**2+(z/r[2])**2); g=np.sqrt((x/r[0]**2)**2+(y/r[1]**2)**2+(z/r[2]**2)**2)+1e-6
    return q*(q-1)/g
def cone(p,a,b,ra,rb,flat=1.):
    """a limb from a to b with two radii; flat<1: lower than wide"""
    a=np.array(a,F); b=np.array(b,F); d=b-a; L=float(d@d)
    w=[p[i]-a[i] for i in range(3)]
    t=np.clip((w[0]*d[0]+w[1]*d[1]+w[2]*d[2])/L,0,1)
    q=[w[i]-t*d[i] for i in range(3)]
    return np.sqrt(q[0]**2+q[1]**2+(q[2]/flat)**2)-(ra+(rb-ra)*t)
def spline(P,n):
    P=np.array(P,float); out=[]
    Q=np.vstack([2*P[0]-P[1],P,2*P[-1]-P[-2]])
    for i in range(len(P)-1):
        p0,p1,p2,p3=Q[i:i+4]
        for t in np.linspace(0,1,n,endpoint=False):
            out.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
    out.append(P[-1]); return np.array(out)

REST=dict(open=0.,wide=0.,smile=0.,lidU=.20,lidL=.47,brow=0.,frown=.16,slump=0.,tail='east')
EYE_R=.158
def eyes(pose):
    for s in (1,-1):
        a=np.radians(37); n=np.array([np.cos(a),s*np.sin(a),.10]); n/=np.linalg.norm(n)
        v=np.array([-np.sin(a),s*np.cos(a),0.]); u=np.cross(v,n)*s; u=u if u[2]>0 else -u
        yield s,np.array([.845,s*.248,1.222]),n,u,v
def tail(pose):
    if pose['tail']=='east': return spline([(.14,0,.42,.50),(-.20,.0,.335,.41),(-.54,.01,.255,.31),(-.87,.02,.19,.225),(-1.15,.02,.14,.150),(-1.37,0,.10,.085)],5)
    if pose['tail']=='fore':      # seen from before: round his right side and on along the floor beside him, thick and low
        return spline([(.14,0,.38,.44),(-.14,-.20,.29,.36),(-.24,-.58,.22,.27),(-.12,-.92,.18,.215),(.10,-1.14,.145,.170),(.32,-1.27,.118,.127),(.52,-1.37,.095,.085)],5)
    # round to his right side, seen from behind
    return spline([(.10,0,.43,.50),(-.24,-.08,.36,.42),(-.52,-.32,.27,.32),(-.58,-.70,.175,.20),(-.42,-1.00,.125,.135),(-.20,-1.17,.095,.085),(-.08,-1.23,.08,.058)],5)
def mouth_z(x,y,pose):
    """the line of the lips round the front of the head"""
    w=np.abs(y)/.52
    sm=pose['smile']
    return 1.055-.125*w**2+ .03*np.exp(-(y/.07)**2)*(1-sm) + sm*(.205*w**2-.035)
def gape_mid(pose): return (pose['open']*.10+pose['wide']*.17)*.75
def tongue(p,pose):
    zt=1.05-pose['open']*.10-pose['wide']*.17
    q=((p[0]-1.10)*1.9+1.10,p[1],p[2])                                     # broad and flat, it lies on the lower lip
    return np.minimum(np.minimum(cone(p,(.80,-.11,zt+.03),(1.09,-.13,zt+.016),.100,.095,.42),cone(q,(1.10,-.13,zt+.010),(1.20,-.14,zt-.085),.092,.092)),cone(q,(1.20,-.14,zt-.085),(1.20,-.145,zt-.15),.092,.080))*.8
def arms(p,pose):
    """short, heavy, a hand of three thick fingers on the belly; limp: it lies on the floor beside him"""
    D=None; east=pose['tail']=='east'; limp=pose.get('limp',0)
    def hand(c,tips,r=1.):
        d=ell(p,c,(.112,.088,.090))
        for t in tips:
            a=[c[i]+(t[i]-c[i])*.30 for i in range(3)]; b=[c[i]+(t[i]-c[i])*.66 for i in range(3)]
            d=smin(d,np.minimum(cone(p,a,b,.055,.051),cone(p,b,t,.051,.041)),.012)
        return d
    for s in (1,-1):
        sh=(.54,s*.50,.90); el=(.70,s*.775,.64); wr=(1.05,s*.665,.680); c=(1.145,s*.560,.685); tips=[(1.215,s*.270,.765),(1.235,s*.245,.665),(1.205,s*.300,.570)]
        if east and s>0: continue                                         # from the side the far arm lies behind him
        if east: el=(.62,s*.800,.60); wr=(.99,s*.735,.660); c=(1.110,s*.690,.690); tips=[(1.315,s*.600,.800),(1.345,s*.580,.690),(1.290,s*.600,.585)]
        if pose.get('doze'):                                              # asleep the arms have sunk down the belly
            if east: el=(.62,s*.800,.60); wr=(.96,s*.750,.560); c=(1.070,s*.705,.545); tips=[(1.255,s*.620,.610),(1.280,s*.600,.515),(1.235,s*.620,.425)]
            else: el=(.70,s*.775,.62); wr=(1.06,s*.650,.580); c=(1.155,s*.545,.570); tips=[(1.230,s*.270,.625),(1.245,s*.245,.540),(1.220,s*.300,.455)]
        if limp:                                                          # dead they hang down beside him, the hands on the floor
            el=(.68,s*.860,.600); wr=(.97,s*.870,.430); c=(1.070,s*.820,.345); tips=[(1.215,s*.650,.250),(1.245,s*.735,.190),(1.195,s*.825,.150)]
        d=cone(p,sh,el,.185,.145); d=smin(d,cone(p,el,wr,.141,.102),.03); d=smin(d,hand(c,tips),.035)
        D=d if D is None else np.minimum(D,d)
    return D
def field(p,pose,body_only=False,nomouth=False):
    x,y,z=p
    # the jaw and the throat under the lips go down when he speaks
    o=pose['open']*.10+pose['wide']*.17
    zm=mouth_z(x,y,pose)
    front=1/(1+np.exp(-(x-.72)/.05))
    gape=o*front*np.clip(1-(np.abs(y)/.54)**2.4,0,1)
    if o>0:
        below=np.clip((zm-z)/1.,0,None)
        z2=np.where(z<zm-gape, z+gape*np.exp(-np.maximum(zm-gape-z,0)/.20), np.where(z<zm,zm,z))
        p=(x,y,z2)
    xx,yy,zz=p
    d=smin(ell(p,(.55,0,.45),(.69,.87,.50)),ell(p,(.50,0,.17),(.75,.87,.29)),.42)          # the belly and the seat: the widest place of him
    d=smin(d,ell(p,(.02,0,.40),(.66,.60,.43)),.28)                     # the back runs down into the tail without a step
    d=smin(d,ell(p,(.50,0,.72),(.54,.66,.50)),.25)
    d=smin(d,ell(p,(.53,0,.94),(.50,.55,.36),.10),.22)
    d=smin(d,ell(p,(.63,0,.84),(.48,.55,.32)),.16)                     # shoulders, throat
    d=smin(d,ell(p,(.585,0,1.14),(.475,.475,.27),.04),.18)             # the head, wide and low, out of the mass
    d=smin(d,ell(p,(.61,0,.99),(.485,.575,.25)),.14)                   # jowls: the widest place of the face lies under the mouth
    d=smin(d,ell(p,(.55,0,1.245),(.41,.425,.245),.06),.14)             # a broad low crown, close over the eyes
    T=tail(pose)
    t=None
    for a,b in zip(T[:-1],T[1:]):
        c=cone(p,a[:3],b[:3],a[3],b[3],.86); t=c if t is None else np.minimum(t,c)
    d=smin(d,t,.24)
    # muzzle: a low broad shelf, no ball
    d=smin(d,ell(p,(.93,0,1.085),(.155,.30,.085)),.11)
    # brows
    for s,c,n,u,v in (() if pose.get('noface') else eyes(pose)):
        fr=pose['frown']; br=pose['brow']
        a=c+n*.060+u*(.122+.03*br-.030*fr)-v*s*0; 
        inn=a+np.array([.055,-s*.105,-.012-.045*fr+.03*br]); out=a+np.array([-.10,s*.060,-.040+.01*fr])
        mid=a+np.array([.018,-s*.005,.02-.01*fr])
        d=smin(d,np.minimum(cone(p,inn,mid,.038,.042),cone(p,mid,out,.042,.030)),.085)
        ball=np.sqrt((xx-c[0])**2+(yy-c[1])**2+(zz-c[2])**2)
        d=smin(d,ball-(EYE_R+.020),.07)                                  # the lids over the ball
        lx=[xx-c[0],yy-c[1],zz-c[2]]
        V=sum(lx[i]*v[i] for i in range(3))/EYE_R; U=sum(lx[i]*u[i] for i in range(3))/EYE_R; N=sum(lx[i]*n[i] for i in range(3))
        shape=np.clip(1-(V/1.02)**2,0,1)
        up=pose['lidU']*shape+.04-.16*pose['frown']*(-V)*s*0; lo=-pose['lidL']*shape+.04
        if pose['frown']: up=up+ .30*pose['frown']*np.clip(V,-1,1)*shape      # the inner end of the upper lid goes down
        if pose['lidU']+pose['lidL']>.05:
            opening=np.maximum(np.maximum(U-up,lo-U)*EYE_R+.016*(1-np.clip(shape/.25,0,1)),-N)
            opening=np.maximum(opening,ball-(EYE_R+.09))
            d=smax(d,-opening,.010)
            d=np.maximum(d,-(ball-(EYE_R+.0015)))if False else d
        # the crease where the lids meet, when shut, is laid in the folds
    # nostrils: two slits
    for s in (1,-1):
        d=smax(d,-cone(p,(1.075,s*.036,1.150),(1.020,s*.105,1.128),.026,.017),.016)
    # mouth: the slit and the lips
    surf=d
    m=np.abs(y)/.56
    zc=mouth_z(x,y,pose)
    lip=np.exp(-((z-(zc+.030))/.026)**2)*.033+np.exp(-((z-(zc-gape-.034))/.032)**2)*.046
    corner=np.clip(1-m**4,0,1)*(1/(1+np.exp(-(x-.60)/.05)))
    d=d-lip*corner
    slit=np.maximum(np.abs(z-(zc-gape*.5))-(.0045+gape*.5),0)
    hole=np.maximum(slit-.0, np.maximum(-(surf+.050+1.6*gape),-9))         # deeper when open
    if nomouth: return surf
    hole=np.where(corner>.02,slit-.0045*corner,9.)
    hole=np.maximum(hole,-(surf+.045+min(.22,2.2*o)))
    d=smax(d,-hole,.012)
    if pose.get('tongue'):                                               # it hangs out of a dead mouth
        d=smin(d,tongue((x,y,z),pose),.008)
    if body_only: return d
    d=smin(d,arms(p,pose),.045)
    # flat on the ground
    d=smax(d,-(z-.012),.05)
    return d
def _slab(a):
    xs,ys,zs,pose=a
    X,Y,Z=np.meshgrid(xs,ys,zs,indexing='ij'); return field((X,Y,Z),pose).astype(F)
def grid(pose,box,h,workers=7):
    xs,ys,zs=(np.arange(lo,hi+h/2,h,dtype=F) for lo,hi in box)
    parts=np.array_split(xs,workers*2)
    with ProcessPoolExecutor(workers) as ex: V=np.concatenate(list(ex.map(_slab,[(q,ys,zs,pose) for q in parts])),0)
    return V,(xs[0],ys[0],zs[0])
# ---- smooth noise
_rng=np.random.default_rng(7); _perm=_rng.permutation(256); _perm=np.concatenate([_perm]*3); _g=_rng.normal(size=(256,3)); _g/=np.linalg.norm(_g,axis=1)[:,None]; _g=_g.astype(F)
def noise(x,y,z):
    xi,yi,zi=(np.floor(a).astype(int) for a in (x,y,z)); xf,yf,zf=x-xi,y-yi,z-zi; xi&=255; yi&=255; zi&=255
    f=lambda t:t*t*t*(t*(t*6-15)+10); u,v,w=f(xf),f(yf),f(zf)
    def g(i,j,k):
        h=_perm[_perm[_perm[xi+i]+yi+j]+zi+k]; G=_g[h]; return G[:,0]*(xf-i)+G[:,1]*(yf-j)+G[:,2]*(zf-k)
    L=lambda a,b,t:a+(b-a)*t
    return L(L(L(g(0,0,0),g(1,0,0),u),L(g(0,1,0),g(1,1,0),u),v),L(L(g(0,0,1),g(1,0,1),u),L(g(0,1,1),g(1,1,1),u),v),w)*1.5
def fbm(x,y,z,n=4):
    r=0; a=1.
    for i in range(n): r=r+a*noise(x*2**i+i*13.7,y*2**i+i*7.1,z*2**i+i*3.3); a*=.5
    return r
def crease(v,w=.16):
    """0 on open hide, towards 1 in a fold: thin valleys where the noise crosses nought"""
    return np.exp(-(v/w)**2)
