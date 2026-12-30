#!/usr/bin/env python3
"""compose.py <shot fever|red> <look> <out.png>: draws a world-map view from the tile data of the user's planet with real
texture files, the way RM_WorldLook/RM_WorldPeaks/RM_WorldPaths put meshes on the globe: textures on tangent-plane UVs,
weights only at mesh vertices (VSTEP px apart), overlay alpha = vertex alpha x texture alpha, quads for landforms,
strips for rivers and roads. The sea, the settlement marks and the panel are the pixels of the user's screenshot."""
import sys,pickle,numpy as np,cv2,os
from collections import defaultdict
from fit import W,V,proj,cam
from views import VIEWS
CAM=pickle.load(open('cam0.pkl','rb')); WD,HT=3032,1840; VSTEP=12
SHOTF={'fever':'../shots/feverwood_clean2.png','red':'../shots/red_river_1.png'}
WATER={'RM_TheScald','RM_TwilightSea','RM_GreySea','RM_TheChill'}
SUN=np.array([1.,0,0])                       # lat 0 lon 0 in worldgeom's frame
rng=np.random.default_rng(5)

# views with no screenshot: a plain sea, no marks. They show the biomes that the two screenshots do not hold
CAM.update({k:[la,lo,CAM['red'][2]*z,0,CAM['red'][4]] for k,(la,lo,z) in dict(VIEWS).items()})
def screen(shot): return cv2.imread(SHOTF[shot]).astype(np.float32) if shot in SHOTF else np.full((HT,WD,3),(74,52,34),np.float32)

# ---------- smooth 3-D noise as a function of the place on the planet (same value from every tile)
class Noise:
    def __init__(s,seed,n=24): s.g=np.random.default_rng(seed).uniform(-1,1,(n,n,n)).astype(np.float32); s.n=n
    def __call__(s,P,freq):
        q=np.asarray(P)*freq+100.; i=np.floor(q).astype(int); f=q-i; f=f*f*(3-2*f); r=0
        for a in(0,1):
            for b in(0,1):
                for c in(0,1):
                    r=r+s.g[(i[...,0]+a)%s.n,(i[...,1]+b)%s.n,(i[...,2]+c)%s.n]*(f[...,0] if a else 1-f[...,0])*(f[...,1] if b else 1-f[...,1])*(f[...,2] if c else 1-f[...,2])
        return r
N1,N2,N3,N4=Noise(1),Noise(2),Noise(3),Noise(4)
TA=0.0262                                     # one tile spacing, radians (set below from data)

def unproj(p,X,Y):
    n,e,u,alt,f=cam(p); d=((X-1516)/f)[...,None]*e-((Y-920)/f)[...,None]*u-n
    A=(d*d).sum(-1); B=2*alt*(d@n); C=alt*alt-1
    t=(-B-np.sqrt(np.maximum(B*B-4*A*C,0)))/(2*A); return n*alt+t[...,None]*d

def tex(path):
    a=cv2.imread(path,cv2.IMREAD_UNCHANGED).astype(np.float32); 
    return a

def sample(t,u,v):
    """repeat-wrapped bilinear with a mip step picked from the scale"""
    h,w=t.shape[:2]; pad=np.pad(t,((0,1),(0,1),(0,0)),mode='wrap')
    return cv2.remap(pad,((u%1)*w).astype(np.float32),((v%1)*h).astype(np.float32),cv2.INTER_LINEAR).astype(np.float32)

def smooth(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)

def view(shot):
    p=CAM[shot]; g=dict(p=p); gx,gy=np.arange(0,WD+VSTEP,VSTEP),np.arange(0,HT+VSTEP,VSTEP)
    GX,GY=np.meshgrid(gx,gy); g['GV']=unproj(p,GX.astype(float),GY.astype(float)); g['gs']=GX.shape
    X,Y=np.meshgrid(np.arange(WD,dtype=np.float64),np.arange(HT,dtype=np.float64)); g['P']=unproj(p,X,Y).astype(np.float32)
    q=proj(p,V); m=(V@cam(p)[0]>.8)&(q[:,0]>-400)&(q[:,0]<WD+400)&(q[:,1]>-400)&(q[:,1]<HT+400)
    g['T']=np.where(m)[0]; g['q']=q; n=cam(p)[0]
    # one tangent frame for the patch; first axis points along the ground to the sun
    t=SUN-(SUN@n)*n; t/=np.linalg.norm(t); g['f1']=t; g['f2']=np.cross(n,t); g['tpx']=np.median([np.linalg.norm(q[W['nb'][a][0]]-q[a]) for a in g['T'][:80]])
    g['ta']=np.median([np.linalg.norm(V[W['nb'][a][0]]-V[a]) for a in g['T'][:80]])
    return g

def up(g,arr):    # vertex values -> pixels: linear inside each mesh cell, as the GPU does it
    a=arr.astype(np.float32); X,Y=np.meshgrid(np.arange(WD,dtype=np.float32)/VSTEP,np.arange(HT,dtype=np.float32)/VSTEP)
    return cv2.remap(a,X,Y,cv2.INTER_LINEAR)

def tileweights(g,amp,sigma):
    """at each mesh vertex: share of each near tile, seen from a place shifted by noise (ragged borders)"""
    P=g['GV'].reshape(-1,3); ta=g['ta']
    off=np.stack([N(P,1/(ta*1.6))+.55*N(P,1/(ta*.62)) for N in(N1,N2,N3)],-1)*amp*ta
    Q=P+off; T=g['T']; D=np.linalg.norm(Q[:,None]-V[T][None],axis=2); k=np.argsort(D,1)[:,:7]; d=np.take_along_axis(D,k,1)
    w=np.exp(-(d/(sigma*ta))**2); w/=w.sum(1,keepdims=True); return T[k],w

def chains(g,kind):
    """per tile: smooth strips through the edge midpoints (as the game links them), shifted by place noise = bends"""
    L=defaultdict(list)
    for a,b,d in W[kind]: L[a].append((b,d)); L[b].append((a,d))
    out=[]; T=set(g['T'].tolist())
    ta=g['ta']
    for t in T:
        if t not in L: continue
        c=V[t]; ls=[((c+V[b])/2,b,d) for b,d in L[t]]
        def bez(A,B,C,n=14): s=np.linspace(0,1,n)[:,None]; return (1-s)**2*A+2*s*(1-s)*B+s*s*C
        ls.sort(key=lambda x:-WIDTH[kind].get(x[2],1))
        if len(ls)==1: out.append((t,ls[0][1],ls[0][2],bez(ls[0][0],(ls[0][0]+c)/2,c),True))
        else:
            out.append((t,(ls[0][1],ls[1][1]),ls[0][2],bez(ls[0][0],c,ls[1][0],20),False,ls[1][2]))
            j=bez(ls[0][0],c,ls[1][0],3)[1]
            for l in ls[2:]: out.append((t,l[1],l[2],bez(l[0],(l[0]+c)/2,j),False))
    return out
WIDTH={'River':{'Creek':.055,'River':.10,'LargeRiver':.16,'HugeRiver':.25},'Road':{'DirtPath':.036,'DirtRoad':.044,'StoneRoad':.074,'AncientAsphaltRoad':.075,'AncientAsphaltHighway':.09}}

def bend(g,P,amp,seed):
    ta=g['ta']; A,B=(N1,N4) if seed==0 else (N2,N3)
    n=g['f1']*(A(P,1/(ta*.55))[:,None])+g['f2']*(B(P,1/(ta*.55))[:,None])
    m=g['f1']*(B(P,1/(ta*.2))[:,None])+g['f2']*(A(P,1/(ta*.2))[:,None])
    return P+(n*amp+m*amp*.35)*ta

def strip(img,pts,w,col):
    """variable-width strip, colours per point; img float32 HxWxC drawn with antialiasing"""
    s=3
    for i in range(len(pts)-1):
        cv2.line(img,tuple(int(round(v*8)) for v in pts[i]),tuple(int(round(v*8)) for v in pts[i+1]),tuple(float(c) for c in (col[i]+col[i+1])/2),max(1,int(round((w[i]+w[i+1])/2))),cv2.LINE_AA,3)

def paths(g,img,kind,look):
    """soft bank under, water/track over. Every value is a colour or a width that the strip code of the mod can take."""
    ss=2; H,Wd=HT*ss,WD*ss; cs=chains(g,kind); tpx=g['tpx']
    mask=np.zeros((H,Wd),np.float32); bank=np.zeros((H,Wd),np.float32); col=np.zeros((H,Wd,3),np.float32); dry=0
    L=look[kind]
    segs=[]
    ends=defaultdict(int)
    for a,b,d in W[kind]: ends[a]+=1; ends[b]+=1
    for c in cs:
        t=c[0]; P=bend(g,c[3],L['bend'],0 if kind=='River' else 1); xy=proj(g['p'],P)
        w0=WIDTH[kind].get(c[2],.1); w1=WIDTH[kind].get(c[5],.1) if len(c)>5 else w0
        w=np.linspace(w0,w1,len(P))*tpx*L.get('wide',1)
        if kind=='River':
            w*=1+.25*N4(P,1/(g['ta']*.3))+L.get('wob',0)*N3(P,1/(g['ta']*.11))
            if c[4]:   # an end: head (thin) or mouth (fans into the sea)
                near=[W['biome'][int(b)] for b in W['nb'][t] if b>=0]
                sea=W['biome'][t] in WATER
                w*=np.linspace(1,1.9,len(P)) if sea else (np.linspace(1,.12,len(P)))
        # colour: that of the tile, sliding to the neighbour's at the shared edge
        def tc(q): return np.array(L['col'].get(W['biome'][q],L['col']['*'])[::-1],np.float32)
        b=c[1] if isinstance(c[1],tuple) else (c[1],None); s=np.linspace(0,1,len(P))[:,None]
        ca=(tc(t)+tc(b[0]))/2; cb=(tc(t)+tc(b[1]))/2 if b[1] is not None else tc(t)
        if 'kindcol' in L: k0=np.array(L['kindcol'].get(c[2],L['col']['*'])[::-1],np.float32); tc=lambda q:k0; ca=cb=k0
        mid=tc(t); cc=np.where(s<.5,ca*(1-2*s)+mid*2*s,mid*(2-2*s)+cb*(2*s-1))
        if L.get('var'): cc=cc*(1+L['var']*N2(P,1/(g['ta']*.45)))[:,None]
        segs.append((xy*ss,w*ss,cc))
    for xy,w,cc in segs:
        strip(bank,xy,w*L['bankw']+L.get('bankpx',4)*ss,np.ones((len(w),1)))
        strip(col,xy,w+10*ss,cc)
    for xy,w,cc in segs: strip(col,xy,w+2*ss,cc)
    for xy,w,cc in segs: strip(mask,xy,w,np.ones((len(w),1)))
    r=lambda a:cv2.resize(a,(WD,HT),interpolation=cv2.INTER_AREA)
    bank=cv2.GaussianBlur(r(bank),(0,0),L['bankblur']); mask=cv2.GaussianBlur(r(mask),(0,0),L.get('blur',.8)); col=r(col)/np.maximum(r((col.sum(-1)>0).astype(np.float32)),1e-3)[...,None]
    land=g['land']
    if 'bank' in L: img=img*(1-(bank*L['banka']*land)[...,None])+np.array(L['bank'][::-1],np.float32)*(bank*L['banka']*land)[...,None]
    # a long soft light down the middle of the water, from distance to the bank
    if kind=='River':
        dt=cv2.distanceTransform((mask>.5).astype(np.uint8),cv2.DIST_L2,3); col=col*(1.0-.22*np.exp(-dt/3.))[...,None]
        g['river']=mask
    if L.get('grain'): col=col*(1+L['grain']*g['grain'])[...,None]
    if L.get('worn'): mask=mask*np.clip(1-L['worn']*.5+L['worn']*.6*g['grain'],.35,1)
    fade=cv2.GaussianBlur(land,(0,0),16) if kind=='River' else land; a=(mask*L.get('alpha',1))[...,None]*(np.clip(fade*1.6-.15,0,1) if kind=='River' else land)[...,None]
    return img*(1-a)+col*a

def composite(shot,look,g=None):
    g=g or view(shot); P=g['P']; ta=g['ta']; n=cam(g['p'])[0]
    u=(P@g['f1'].astype(np.float32))/ta; v=(P@g['f2'].astype(np.float32))/ta     # tile widths along / across the sun line
    T,w=tileweights(g,look['ragged'],look['sigma']); bi=np.array(W['biome'],object); hil=np.array(W['hil'])
    # ---- which pixels are sea: the hex edge of the screenshot, eaten by ragged land
    iswat=np.isin(bi[T],list(WATER)); land=up(g,(w*~iswat).sum(1).reshape(g['gs'])); land=smooth(land,.44,.56)
    from scipy.spatial import cKDTree
    k=cKDTree(V[g['T']]).query(P[::2,::2].reshape(-1,3),workers=-1)[1]; hx=(~np.isin(bi[g['T'][k]],list(WATER))).reshape(HT//2,WD//2).astype(np.uint8)
    hx=cv2.resize(hx,(WD,HT),interpolation=cv2.INTER_NEAREST); hx=cv2.dilate(hx,np.ones((9,9),np.uint8)).astype(np.float32); g['land']=np.maximum(land,cv2.GaussianBlur(hx,(0,0),1.5))
    # ---- ground
    img=np.zeros((HT,WD,3),np.float32); tot=np.zeros((HT,WD),np.float32)
    gr=cv2.cvtColor(sample(look['tex']['Rockland'][0],u/7,v/7).astype(np.uint8),cv2.COLOR_BGR2GRAY).astype(np.float32); g['grain']=(gr-gr.mean())/gr.std()
    macro=1+look['macro']*(N1(P,1/(ta*5.5))+.6*N2(P,1/(ta*2.3)))
    means={}
    for b in sorted(set(bi[T].ravel())-WATER):
        ww=(w*(bi[T]==b)).sum(1); lw=(w*~iswat).sum(1); s=up(g,(ww/np.maximum(lw,1e-3)).reshape(g['gs']))
        if s.max()<.02: continue
        name,tint,mix=look['biomes'][b]; t,scale=look['tex'][name]; c=sample(t[...,:3],u/scale,v/scale)
        c=recolour(c,t,tint,mix); lum=c.mean(-1); lum=(lum-lum.mean())/(lum.std()+1e-3)
        s=np.clip(s,0,1)*np.exp(look.get('bite',.55)*np.clip(lum,-1.5,1.5)*(1-np.abs(2*np.clip(s,0,1)-1)))     # texture alpha: light grains win at a border
        s=s**look['crisp']; img+=c*s[...,None]; tot+=s; means[b]=c.reshape(-1,3)[::997].mean(0)
    img=img/np.maximum(tot,1e-3)[...,None]*macro[...,None]
    # ---- relief: range textures over hilly tiles, alpha = vertex height share x texture alpha
    for name,amount in look['relief']:
        a=np.array([amount.get(int(h),0) for h in hil]); wv=(w*a[T]*~iswat).sum(1)/np.maximum((w*~iswat).sum(1),1e-3); m=up(g,wv.reshape(g['gs']))
        t,scale=look['tex'][name]; c=sample(t,u/scale,v/scale); h=c[...,3]/255; c=c[...,:3]
        al=smooth(m*(1+look['reliefk']*(h-.5)*2),*look.get('reliefcut',(.10,.62)))*look['reliefa']
        veg=np.zeros((HT,WD),np.float32); vt=np.zeros((HT,WD),np.float32)
        for b in means: s=up(g,(w*(bi[T]==b)).sum(1).reshape(g['gs'])); veg+=s*look['veg'].get(b,0); vt+=s
        veg/=np.maximum(vt,1e-3); lu=c.mean(-1); mlu=t[...,:3].mean(); sh=np.clip(lu/mlu,.25,1.9)
        img=img*(1+(sh-1)*(al*veg*look['vegshade']))[...,None]                       # slopes: only light and shadow lie on the canopy
        al=al*(1-veg*(1-look['bare'][name]*smooth(m*(.35+h),.75,1.15)))
        # the rock takes the colour of its ground: material colour per biome
        tone=np.zeros_like(img); tt=np.zeros((HT,WD),np.float32)
        for b in means:
            ww=(w*(bi[T]==b)).sum(1); s=up(g,ww.reshape(g['gs'])); s=np.clip(s,0,1); s=(s*np.exp(look.get('rockbite',0)*(sh-1)*(1-np.abs(2*s-1))))**look.get('rockcrisp',1); rt,k=look['rock'].get(b,(means[b][::-1],.35)); rt=np.array(rt[::-1],np.float32)
            tone+=s[...,None]*((1-k)+k*rt/t[...,:3].reshape(-1,3)[::97].mean(0)); tt+=s
        tone=tone/np.maximum(tt,1e-3)[...,None]; ql=(look.get('crest',0)*smooth(sh,1.05,1.7))[...,None]; tone=tone*(1-ql)+ql*tone.mean(-1,keepdims=True)*1.15; c=c*tone*look['rockgain'].get('*',1)
        shade=cv2.GaussianBlur(al,(0,0),look['footblur']); d=look['footshift']; sd=sun2d(g)
        M=np.float32([[1,0,-sd[0]*d],[0,1,-sd[1]*d]]); shade=cv2.warpAffine(shade,M,(WD,HT))
        fs=(look['foot']*np.clip(shade-al*.7,0,1))[...,None]; img=img*(1-fs)+np.array(look.get('footcol',(0,0,0))[::-1],np.float32)*fs
        img=img*(1-al[...,None])+c*al[...,None]
    if look.get('haze'):      # dust film: one more biome-wide overlay with vertex alpha, thin over high ground
        hz=np.clip(.5+N3(P,1/(ta*3.1))+.6*N1(P,1/(ta*1.3)),0,1); hw=np.array([1 if h<2 else .55 if h==2 else .15 for h in hil]); hm=up(g,(w*hw[T]).sum(1).reshape(g['gs']))
        a=(hz*hm*look['haze'])[...,None]; img=img*(1-a)+np.array(look['hazecol'][::-1],np.float32)*a
    # ---- landforms: one quad per landmark tile
    for l in W['landmarks']:
        if l['tile'] not in set(g['T'].tolist()): continue
        cell=look['land'].get(l['def']); 
        if cell is None or bi[l['tile']] in WATER: continue
        img=stamp(g,img,l['tile'],look['sheets'],cell,look,means.get(bi[l['tile']]))
    img=paths(g,img,'River',look) if False else img
    shotim=screen(shot)
    ld=g['land'][...,None]; om=np.zeros((HT,WD),np.uint8)
    for a,b,d in W['River']+W['Road']:
        if (W['biome'][a] in WATER)!=(W['biome'][b] in WATER):
            s,l=(a,b) if W['biome'][a] in WATER else (b,a); q=proj(g['p'],np.stack([V[s],(V[s]+V[l])/2,V[l]]))
            if (q>-200).all() and (q[:,0]<WD+200).all(): cv2.line(om,tuple(int(z) for z in q[0]),tuple(int(z) for z in q[2]),1,84)
    if om.any():      # the old river ends over the sea: filled from clean sea pixels only
        om=cv2.dilate(om,np.ones((41,41),np.uint8)); ok=((cv2.dilate(hx.astype(np.uint8),np.ones((13,13),np.uint8))==0)&(om==0)).astype(np.float32)[...,None]
        f=cv2.GaussianBlur(shotim*ok,(0,0),30)/np.maximum(cv2.GaussianBlur(ok[...,0],(0,0),30),1e-4)[...,None]
        k2=cv2.GaussianBlur(np.maximum(om,(cv2.dilate(hx.astype(np.uint8),np.ones((5,5),np.uint8))>0)*cv2.dilate(om,np.ones((25,25),np.uint8))).astype(np.float32),(0,0),5)[...,None]; shotim=shotim*(1-k2)+f*k2
    if look.get('beach'):
        bl=cv2.GaussianBlur(g['land'],(0,0),9); e=np.clip(1-np.abs(bl-.62)*4,0,1)*g['land']; img=img*(1-e[...,None]*look['beacha'])+np.array(look['beach'][::-1],np.float32)*e[...,None]*look['beacha']
    img=paths(g,img,'River',look); img=paths(g,img,'Road',look)
    seaedge=cv2.GaussianBlur(g['land'],(0,0),14)[...,None]
    sea=shotim
    img=img*look['gain']*ld+sea*(1-ld)
    if look.get('sharp'): img=img+(img-cv2.GaussianBlur(img,(0,0),1.6))*look['sharp']*ld
    img=grade(img,look,ld); return (marks(img,screen(shot),shot,g) if shot in SHOTF else img),g

def sun2d(g):
    c=cam(g['p'])[0]; a=proj(g['p'],np.stack([c,c+g['f1']*.01])); d=a[1]-a[0]; return d/np.linalg.norm(d)

def recolour(c,t,tint,mix):
    if tint is None: return c
    m=t[...,:3].reshape(-1,3).mean(0); r=np.array(tint[::-1],np.float32); y=c.mean(-1,keepdims=True)/m.mean()*m; q=.65*mix; c=c*(1-q)+y*q; return c*(1-mix+mix*r/m)      # a tint first takes most of the file's own hue away

def stamp(g,img,t,sheets,cell,look,mean):
    G=look.get('grid',3); r=np.random.default_rng(t); i=cell[r.integers(len(cell))]; sheet=sheets[i//G**2]; full=i if G==3 else 18 if i in look['pools'] else 0 if i in look['own'] else 17; i%=G*G; h=sheet.shape[0]//G; s=sheet[(i//G)*h:(i//G+1)*h,(i%G)*h:(i%G+1)*h].astype(np.float32)
    if r.random()<.5: s=s[:,::-1]
    size=g['tpx']*look['landsize']*(r.uniform(.62,1.05) if full>=18 else r.uniform(.85,1.15)); ang=r.uniform(-35,35)+ (180 if G==3 and (i<3 or full>=18 or i in(4,5) and r.random()<.5) else 0)
    c=g['q'][t]+r.uniform(-.1,.1,2)*g['tpx']; M=cv2.getRotationMatrix2D((h/2,h/2),ang,size/h); M[:,2]+=c-np.array([h/2,h/2])
    s=s.copy()
    if mean is not None and look['landtint'] and full<18: k=look['landtint']; mm=np.asarray(mean); s[...,:3]*=(1-k)+k*mm/mm.mean()*np.clip(mm.mean()/105,.6,1.25)
    if look.get('landblend') and full not in(0,1,2,9,10) and full<18:      # dry forms take the colour of the ground that lies under them
        x,y=(int(z) for z in np.clip(c,[0,0],[WD-1,HT-1])); r0=int(size*.5); q=img[max(y-r0,0):y+r0,max(x-r0,0):x+r0]; kb=look['landblend']
        if q.size: al0=s[...,3:]/255; ms=(s[...,:3]*al0).sum((0,1))/al0.sum(); s[...,:3]=(1-kb)*s[...,:3]+kb*s[...,:3].mean(-1,keepdims=True)/ms.mean()*q.reshape(-1,3).mean(0)*1.02
    e=cv2.GaussianBlur(s[...,3],(0,0),h*.03); s[...,3]*=smooth(e,*((40,170) if full>=18 else look.get('landcut',(70,235)))); s[...,:3]*=s[...,3:]/255
    s=cv2.GaussianBlur(s,(0,0),max(.1,h/size*.35)); o=cv2.warpAffine(s,M,(WD,HT),flags=cv2.INTER_LINEAR); a=o[...,3:]/255
    a2=np.clip(a*1.0,0,1)*look['landalpha']; return img*(1-a2)+o[...,:3]*look['landalpha']*look['landgain']

def grade(img,look,ld):
    x=np.clip(img,0,255); g=x.mean(-1,keepdims=True); y=g+(x-g)*look.get('sat',1); y=(y-128)*look.get('contrast',1)+128+look.get('lift',0); y=y*np.array(look.get('cast',(1,1,1))[::-1],np.float32); return y*ld+x*(1-ld)

ICONS={'fever':[(235,30,24),(413,700,28),(1360,763,28),(1832,870,26),(1808,1082,27)],'red':[(67,150,24),(993,292,28),(700,650,28),(993,645,26),(810,1043,30),(1122,1068,28)]}
look_tol={'fever':60,'red':80}
HUE={'fever':[(0,8,150,90),(112,132,60,70),(35,75,80,45),(85,105,110,50),(4,16,120,90)],'red':[(85,105,110,50),(35,75,80,45),(35,75,80,45),(85,105,110,50),(20,50,8,150),(115,140,20,90)]}
def iconmask(shotim,shot):
    """settlement marks: cut from the screenshot along their black outline"""
    m=np.zeros((HT,WD),np.uint8); K=WD/1900
    for x,y,r in ICONS[shot]:
        i3=(x,y,r); x,y,r=int(x*K),int(y*K),int(r*K*1.25); x0,y0=max(x-r-12,0),max(y-r-12,0); sub=shotim[y0:y+r+12,x0:x+r+12].astype(np.uint8)
        yy,xx=np.mgrid[:sub.shape[0],:sub.shape[1]]; d=np.hypot(xx-(x-x0),yy-(y-y0)); hsv=cv2.cvtColor(sub,cv2.COLOR_BGR2HSV)
        lo,hi,smin,vmin=HUE[shot][ICONS[shot].index(i3)]
        core=((hsv[...,0]>=lo)&(hsv[...,0]<=hi)&(hsv[...,1]>=smin)&(hsv[...,2]>=vmin)&(d<r)).astype(np.uint8); core=core*((sub.max(-1)>0)&(np.abs(sub.astype(int)-np.median(sub[(core>0)&(d<r*.45)],0) if ((core>0)&(d<r*.45)).any() else sub.astype(int)).max(-1)<look_tol[shot])).astype(np.uint8); core=cv2.morphologyEx(core,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
        dark=(sub.max(-1)<34).astype(np.uint8); f=core.copy(); el=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(3,3))
        for _ in range(6): f=np.maximum(f,cv2.dilate(f,el)*dark)
        f=cv2.morphologyEx(f,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8)); f=cv2.morphologyEx(f,cv2.MORPH_OPEN,el); m[y0:y+r+12,x0:x+r+12]|=f
    return m
LABEL={'fever':[('Fever Wood',(1012,448),118,0)],'red':[('ew Horn',(560,778),255,0),('Cratercrown',(1087,1045),139,-2),('Sca',(1755,835),205,0)]}
def marks(img,shotim,shot,g):
    from PIL import Image,ImageDraw,ImageFont
    K=WD/1900; im=Image.new('L',(WD,HT),0)
    for s,(x,y),h,a in LABEL[shot]:
        L=Image.new('L',(WD,HT),0); f=ImageFont.truetype('/mnt/c/Windows/Fonts/arial.ttf',int(h*K*1.075)); d=ImageDraw.Draw(L)
        d.text((x*K,y*K),s,font=f,fill=255,anchor='mm'); L=L.rotate(-a,center=(x*K,y*K)); im=Image.fromarray(np.maximum(np.asarray(im),np.asarray(L)))
    a=np.asarray(im).astype(np.float32)[...,None]/255*.42
    if shot=='red': a=a*(np.maximum(g['land'],0)[...,None])        # the sea pixels already carry their part of the label
    img=img*(1-a)+235*a
    mk=cv2.imread(f'marks_{shot}.png',-1).astype(np.float32); m=mk[...,3:]/255; img=img*(1-m)+mk[...,:3]*m
    x1,y1=int(406*K),int(966*K); img[y1:int(1120*K),:x1]=shotim[y1:int(1120*K),:x1]; y0=int(936*K); x0=int(270*K); img[y0:y1,x0:x1]=shotim[y0:y1,x0:x1]
    return img
