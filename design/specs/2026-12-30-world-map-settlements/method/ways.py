"""The six ways, painted on a real picture of the game. Ground: float BGR picture. Every way takes the ground and a list of places."""
import cv2,numpy as np,functools,os
from PIL import Image,ImageDraw,ImageFont
R='/mnt/d/ClaudeWork/art/world-map-settlements-2026-12-30/'
ICON=os.environ.get('RM_CLONE','/home/mandrake/rm/bench')+'/src/RimUtinni/UtinniPatches/Textures/World/JawaFactions/'   # the faction marks of the game
ICONS=dict(Hutts='HuttCartel',Junkers='Junkers',Tusken='DeepDesertTribes',Moot='JawaTradeMoot',Empire='GalacticEmpire',Hive='GeonosianHive',Homestead='HomesteadLeague',Blackstar='BlackstarCompany',Wildsteam='WildsteamClan',Deepwater='DeepwaterCompact',Helix='AscendantHelix',FreeDroids='FreeDroidEnclaves')
# hologram colours (B,G,R): one cold family, each leaning to its faction
HOLO=dict(Hutts=(120,215,255),Junkers=(90,150,255),Tusken=(150,215,255),Moot=(70,170,255),Empire=(255,235,215),Hive=(110,140,255),Homestead=(255,175,170),Blackstar=(110,90,255),Wildsteam=(150,255,150),Deepwater=(245,235,110),Helix=(255,185,215),FreeDroids=(255,205,140))
# light of each town: kind (many warm windows / few fires / lamps on a grid ...), smoke plumes (grey level, count)
LIGHT=dict(Hutts=((80,160,255),70,(190,2)),Junkers=((40,110,255),26,(60,3)),Tusken=((50,130,255),5,(150,1)),Moot=((70,180,255),95,(170,1)),Empire=((255,240,225),60,None),Hive=((40,110,255),24,(120,3)),
 Homestead=((110,190,255),40,(215,1)),Blackstar=((120,190,255),14,(170,1)),Wildsteam=((70,200,250),45,(205,1)),Deepwater=((245,210,120),45,None),Helix=((255,245,230),30,(200,1)),FreeDroids=((190,235,140),16,(110,1)))
pre=lambda a:np.dstack([a[...,:3]*(a[...,3:]/255.),a[...,3]/255.]).astype(np.float32)
@functools.lru_cache(None)
def asset(kind,k): return pre(cv2.imread(R+f'assets/{kind}/{k}.png',-1).astype(np.float32))
@functools.lru_cache(None)
def sized(kind,k,s): 
    a=asset(kind,k)
    if s<a.shape[0]: a=cv2.resize(a,(s,s),interpolation=cv2.INTER_AREA)
    else: a=cv2.resize(a,(s,s),interpolation=cv2.INTER_CUBIC)
    if s<260:   # small pictures lose their edges: give them back a little local contrast
        b=cv2.GaussianBlur(a,(0,0),1.2); a=np.dstack([np.clip(a[...,:3]+.6*(a[...,:3]-b[...,:3]),0,255*a[...,3:]),a[...,3]])
    return a
def win(img,xy,s,pad=0):
    """slices of the picture and of a square of size s set on xy, cut at the rim"""
    x0,y0=int(round(xy[0]-s/2)),int(round(xy[1]-s/2)); H,W=img.shape[:2]; ax,ay=max(0,-x0),max(0,-y0); bx,by=min(s,W-x0),min(s,H-y0)
    if bx<=ax or by<=ay: return None
    return (slice(y0+ay,y0+by),slice(x0+ax,x0+bx)),(slice(ay,by),slice(ax,bx))
def lum(a): return a@np.array([.114,.587,.299],np.float32)
NIGHT=[0.]; GAIN=[1.]; LAND=[None]   # how much sun falls on the place that is painted now; set by way()
def sun_gain(h): return float(np.interp(h,[-20,-4,3,14],[.44,.50,.80,1.03]))
COLD=np.array([1.12,1.,.80],np.float32)   # colour of what no sun reaches
TONE=dict(Tusken=1.22,Junkers=1.34,Hive=1.08,Moot=1.06)   # towns that are nearly the colour of their land are painted a step brighter
def night_of(h): return float(np.clip((8-h)/12,0,1))
def noise(n,seed,base=5):
    g=np.random.default_rng(seed); return sum(cv2.resize(g.normal(size=(base*2**i,)*2).astype(np.float32),(n,n),interpolation=cv2.INTER_CUBIC)*.55**i for i in range(4))
def light_here(img,xy,s):
    w=win(img,xy,int(s*1.8)+2)
    if not w: return np.full(3,90.,np.float32),GAIN[0]   # wholly outside the picture
    m=np.median(img[w[0]].reshape(-1,3),0); return m,GAIN[0]
def cast(img,al,xy,s,dx,dy,blur,k):
    """a shadow to the lower right"""
    p=int(s*.5); a=cv2.copyMakeBorder(al,p,p,p,p,cv2.BORDER_CONSTANT); a=cv2.warpAffine(a,np.float32([[1,0,dx*s],[0,1,dy*s]]),a.shape[::-1]); a=cv2.GaussianBlur(a,(0,0),max(.6,blur*s))
    w=win(img,xy,a.shape[0]); 
    if w: img[w[0]]*=1-k*a[w[1]][...,None]*np.array([.92,.97,1.],np.float32)
def lay(img,a,xy,gain,tint=None,tm=0.,op=1.):
    w=win(img,xy,a.shape[0])
    if not w: return
    q=a[w[1]]; c=q[...,:3]*gain
    if tint is not None: l=lum(q[...,:3])[...,None]; c=c*(1-tm)+l*gain*(tint/max(1.,lum(tint[None])[0]))*tm
    img[w[0]]=img[w[0]]*(1-q[...,3:]*op)+c*op
def town(img,k,xy,s,op=1.,bright=1.):
    a=sized('towns',k,int(s)); m,g=light_here(img,xy,s); g*=1.12 if s<130 else 1.03
    cast(img,a[...,3],xy,s,0,0,.05 if s>130 else .07,(.42 if s>130 else .62)*op); cast(img,a[...,3],xy,s,.016,.02,.007,.55*op)
    # the town takes the light and some of the colour of its land; the relief of the ground shows through a little at the rim
    nt=NIGHT[0]; gain=g*bright*TONE.get(k,1.)*(1+(COLD-1)*nt); w=win(img,xy,a.shape[0])
    if w and s>130:   # the slopes under the town still turn it to the light and away from it
        L=cv2.GaussianBlur(lum(LAND[0][w[0]]),(0,0),s*.05); sh=np.ones(a.shape[:2],np.float32); sh[w[1]]=np.clip((L+15)/(np.median(L)+15),.55,1.5)**(.62 if k=='Empire' else .38); gain=(gain*sh[w[1]][...,None]).astype(np.float32)
    lay(img,a,xy,gain,m,.16+.34*nt,op)
@functools.lru_cache(None)
def rough(n,seed):
    """an uneven round rim: no yard may show the square of its picture"""
    yy,xx=(np.mgrid[0:n,0:n].astype(np.float32)+.5)/n-.5; d=np.hypot(xx,yy)+noise(n,seed,4)*.020+noise(n,seed+1,9)*.008; t=np.clip((.475-d)/.085,0,1); return t*t*(3-2*t)
def cleared(img,k,xy,s,op=1.):
    a=sized('ground',k,int(s)); w=win(img,xy,a.shape[0]); m,g=light_here(img,xy,s)
    if not w: return
    base=img[w[0]]; L=lum(base); soft=cv2.GaussianBlur(L,(0,0),max(1.5,s*.02)); relief=np.clip((L+12)/(soft+12),.72,1.3)[...,None]   # keep the fine relief of the true ground
    q=a[w[1]]; col=q[...,:3]*g; l=lum(q[...,:3])[...,None]*g; t=OWN.get(k,.22)+.30*NIGHT[0]; col=col*(1-t)+l*(m/max(1.,lum(m[None])[0]))*t   # trodden land keeps much of the colour of the land round it
    lm=float(lum(m[None])[0]); lq=float(np.median(l[q[...,3]>.8])) if (q[...,3]>.8).any() else lm
    col*=float(np.clip((lm*STEP.get(k,1.)/max(1.,lq))**.6,.6,1.7))
    f=cv2.GaussianBlur(a[...,3],(0,0),max(1.,s*.045)); f=np.clip((f-.30)/.62,0,1); f=(f*f*(3-2*f))[w[1]][...,None]; e=q[...,3:]*f*rough(a.shape[0],sum(map(ord,k)))[w[1]][...,None]*op*.94
    bl=cv2.GaussianBlur((base[...,0]-base[...,2]).astype(np.float32),(0,0),2.)-15; water=np.clip(bl/12,0,1)[...,None]*(NIGHT[0]<.6); e=e*(1-.85*water)   # a river runs on through the yard
    img[w[0]]=base*(1-e)+col/np.maximum(q[...,3:],.02)*e*(relief**.6)
# how much a patch takes the colour of its land, and how much brighter or darker than the land it is trodden
OWN=dict(Tusken=.72,Moot=.12,Junkers=.12,Hive=.32,Empire=.34); STEP=dict(Tusken=.80,Junkers=.84,Hive=.95,Moot=1.25,Empire=1.08,Hutts=1.12)
@functools.lru_cache(None)
def lamps(k):
    """where the windows are: on bright and warm points of the town, spread out; the same points at every size"""
    a=asset('towns',k); n=a.shape[0]; al=a[...,3]; c=a[...,:3]; g=np.random.default_rng(sum(map(ord,k))); col,cnt,_=LIGHT[k]
    if k in('Hive','Junkers','Moot','Tusken','Wildsteam'): w=np.clip(c[...,2]-c[...,0]*1.1-55,0,200)**1.5*(lum(c)>70)
    elif k in('Deepwater','FreeDroids'): w=np.clip(c[...,1]-c[...,2]-4,0,60)*(lum(c)>60)
    else: w=np.clip(lum(c)-cv2.GaussianBlur(lum(c),(0,0),8)-10,0,80)
    w=cv2.GaussianBlur((w*(al>.9)).astype(np.float32),(0,0),2)+1e-6*(al>.9); pts=[]; gap=.024 if cnt>50 else .04 if cnt>20 else .09; p=w.ravel()/w.sum()
    for i in g.choice(n*n,size=6000,p=p):
        q=np.array([i%n,i//n])/n
        if all(np.hypot(*(q-r))>gap for r in pts): pts.append(q)
        if len(pts)>=cnt: break
    return np.array(pts)
def dot(img,x,y,r,col,k):
    n=int(max(3,r*4)); x0,y0=int(x)-n,int(y)-n; H,W=img.shape[:2]; X0,Y0,X1,Y1=max(0,x0),max(0,y0),min(W,x0+2*n+1),min(H,y0+2*n+1)
    if X1<=X0 or Y1<=Y0: return
    yy,xx=np.mgrid[Y0:Y1,X0:X1]; d=np.exp(-((xx-x)**2+(yy-y)**2)/(2*r*r))[...,None]*k; c=np.array(col,np.float32); b=img[Y0:Y1,X0:X1]; img[Y0:Y1,X0:X1]=b+(c*1.0)*d*(1-b/330.).clip(0,1)
def lights(img,k,xy,s,night,op=1.):
    """night: warm windows and their glow on the ground. day: sparks of sun on the roofs."""
    col,cnt,_=LIGHT[k]; P=lamps(k); x0,y0=xy[0]-s/2,xy[1]-s/2; r=max(.9,s*(.0052+.0016*night)); g=np.random.default_rng(3+len(k))
    if night>0:
        dot(img,xy[0],xy[1],s*.50,col,.30*night*op); m=1 if s>150 else .8
        for i,p in enumerate(P):
            x,y=x0+p[0]*s,y0+p[1]*s; v=g.uniform(.55,1.); dot(img,x,y,r*7,col,.13*night*v*op*m); dot(img,x,y,r*2.8,col,.42*night*v*op*m); dot(img,x,y,r*1.15,[.35*c+165 for c in col],1.*night*v*op*m)
    if night<1:
        d=1-night; a=asset('towns',k); l=lum(a[...,:3]); hot=np.argwhere(l>=np.quantile(l[a[...,3]>.9],.9985)) if s>0 else []
        for q in hot[g.permutation(len(hot))[:16]]:
            x,y=x0+q[1]/a.shape[0]*s,y0+q[0]/a.shape[0]*s; dot(img,x,y,r*1.1,(225,245,255),.50*d*op); dot(img,x,y,r*3.4,(170,215,255),.10*d*op)
        if k in('Junkers','Hive','Tusken','Moot'):
            for p in P[:9]: dot(img,x0+p[0]*s,y0+p[1]*s,r*2.4,col,.32*d*op)
def smoke(img,k,xy,s,night,op=1.):
    sm=LIGHT[k][2]
    if not sm: return
    grey,cnt=sm; P=lamps(k); m,g=light_here(img,xy,s); pick=P[np.argsort(P[:,1]-P[:,0])][:max(1,len(P)//4)][::max(1,len(P)//(4*cnt))][:cnt] if k!='Tusken' else [(.31,.42)]   # chimneys on the lee side: the smoke leaves the town
    n=int(s*1.35); yy,xx=np.mgrid[0:n,0:n].astype(np.float32)/n
    for j,p in enumerate(pick):
        t=((xx-.04)*.86+(.96-yy)*.5); u=((xx-.04)*.5-(.96-yy)*.86)         # the wind blows to the upper right
        nz=noise(n,31*j+len(k),4); u=u+nz*.03*np.clip(t*2.2,0,1)+.035*np.sin(t*9+j)*np.clip(t*2,0,1); wd=.010+.105*np.clip(t,0,1)**1.1
        a=np.exp(-(u/wd)**2)*np.clip(t*40,0,1)*np.clip(1-t/ (.92-.1*j),0,1)**1.25*(.72+.28*np.clip(noise(n,77+j,9)+.6,0,1.4)); a=np.where(t>0,a,0)*.85*op*(1-.5*night)
        c=np.array([grey*1.02,grey,grey*.98],np.float32)*max(g,.3); cx=xy[0]-s/2+p[0]*s+n*.46; cy=xy[1]-s/2+p[1]*s-n*.46
        w=win(img,(cx+.03*s,cy+.05*s),n); 
        if w: img[w[0]]*=1-.30*cv2.GaussianBlur(a.astype(np.float32),(0,0),max(1,s*.012))[w[1]][...,None]
        w=win(img,(cx,cy),n)
        if w: e=a[w[1]][...,None]; img[w[0]]=img[w[0]]*(1-e)+c*e
def seal(img,k,xy,s,op=1.):
    a=sized('seals',k,int(s)); _,g=light_here(img,xy,s); 
    cast(img,a[...,3],xy,s,0,0,.055,.36*op); cast(img,a[...,3],xy,s,.03,.04,.022,.55*op); lay(img,a,xy,float(np.clip(g*1.05,.92,1.06)),op=op)
@functools.lru_cache(None)
def emblem(k,s):
    a=np.asarray(Image.open(ICON+ICONS[k]+'.png').convert('RGBA').resize((512,512),Image.LANCZOS),np.float32); l=a[...,:3].mean(-1)*a[...,3]/255; l=cv2.GaussianBlur(l,(0,0),2); m=np.clip((l-50)/50,0,1)*(.16+.84*np.clip((l-120)/110,0,1)) if k not in('FreeDroids','Homestead','Wildsteam','Moot','Tusken') else np.clip((l-50)/50,0,1)*(.42+.58*np.clip((l-90)/140,0,1))
    return cv2.resize(m,(int(s),int(s)),interpolation=cv2.INTER_AREA).astype(np.float32)
def holo(img,k,xy,s,name=None,op=1.):
    """a ring on the ground, a thin beam, the emblem over it in light with scan lines; the land behind it is dimmed so that light shows on bright sand"""
    s=int(s); c=np.array(HOLO[k],np.float32); up=s*1.25; e=emblem(k,s); ex,ey=xy[0],xy[1]-up; H,W=img.shape[:2]; n=int(s*3.2); L=np.zeros((n,n),np.float32); D=np.zeros((n,n),np.float32); cx,cy=n/2,n*.80; yy,xx=np.mgrid[0:n,0:n].astype(np.float32)
    ox,oy=int(round(xy[0]-cx)),int(round(xy[1]-cy))
    rr=np.hypot((xx-cx),(yy-cy)*1.9); lw=max(1.,s*.014)
    for r,k2 in((.30*s,1.),(.17*s,.6)): L+=k2*np.exp(-((rr-r)/lw)**2)
    t=np.clip((cy-yy)/up,0,1); wd=max(.8,s*.012)+t*0; cone=(yy<cy)&(yy>cy-up+s*.40); L+=cone*np.exp(-((xx-cx)/wd)**2)*.95; L+=cone*np.clip(1-np.abs(xx-cx)/(s*(.05+.36*t)+1),0,1)*.17
    sc=.78+.22*np.cos(np.arange(s)*2*np.pi/max(3.,s/26.)); q=e*sc[:,None]; y0,x0=int(cy-up-s/2),int(cx-s/2); L[y0:y0+s,x0:x0+s]+=q*1.15; em=np.zeros_like(L); em[y0:y0+s,x0:x0+s]=e
    glow=cv2.GaussianBlur(em,(0,0),s*.07)*.75+cv2.GaussianBlur(L,(0,0),max(1,s*.03))*.55; D=np.exp(-(((xx-cx)/(s*.62))**2+((yy-(cy-up))/(s*.62))**2)**1.6)*.62+np.exp(-(rr/(s*.36))**2)*.30
    X0,Y0,X1,Y1=max(0,ox),max(0,oy),min(W,ox+n),min(H,oy+n)
    if X1<=X0 or Y1<=Y0: return
    v=(slice(Y0-oy,Y1-oy),slice(X0-ox,X1-ox)); b=img[Y0:Y1,X0:X1]*(1-np.clip(D[v],0,.8)[...,None]*op)
    li=np.clip(L[v],0,1.4)[...,None]; hot=np.clip(L[v]-.75,0,1)[...,None]
    img[Y0:Y1,X0:X1]=np.clip(b*(1-.7*np.clip(li,0,1)*op)+(c*(li*.95)+glow[v][...,None]*c*.55+hot*90)*op,0,255)
    if name: label(img,name,(xy[0],xy[1]-up-s*.66),int(max(20,s*.23)),HOLO[k])
def label(img,text,xy,px,col):
    f=ImageFont.truetype('/mnt/c/Windows/Fonts/bahnschrift.ttf',px); im=Image.new('L',(int(f.getlength(text))+px*2,px*2)); ImageDraw.Draw(im).text((px,px*.4),text,font=f,fill=255); a=np.asarray(im,np.float32)/255
    h,w=a.shape; x0,y0=int(xy[0]-w/2),int(xy[1]-h*.8); H,W=img.shape[:2]; x0=max(0,min(W-w,x0)); y0=max(0,min(H-h,y0)); b=img[y0:y0+h,x0:x0+w]; sh=np.clip(cv2.GaussianBlur(a,(0,0),px*.22)*1.7,0,1)[...,None]*.62
    g=cv2.GaussianBlur(a,(0,0),px*.12)[...,None]; img[y0:y0+h,x0:x0+w]=np.clip(b*(1-sh)*(1-a[...,None]*.9)+a[...,None]*(np.array(col)*.45+140)+g*np.array(col)*.25,0,255)
def inside(places,shape,m,alt=620):
    """from the whole globe a mark near the rim stands wholly on the planet, not half in space"""
    R=shape[0]/2/np.tan(np.radians(10))*np.tan(np.arcsin(100/alt))-m; c=np.array([shape[1],shape[0]])/2; o=[]
    for p in places:
        v=np.array(p[2])-c; l=np.hypot(*v); o.append((p[0],p[1],tuple(c+v*min(1,R/max(l,1))),p[3],p[4]))
    return o
def spread(places,m,clamp=None):
    """two marks that would lie on each other step apart, as little as needed"""
    P=np.array([p[2] for p in places],float)
    for _ in range(60):
        for i in range(len(P)):
            for j in range(i):
                d=P[i]-P[j]; l=np.hypot(*d)+1e-6
                if l<m: P[i]+=d/l*(m-l)/2; P[j]-=d/l*(m-l)/2
        if clamp is not None:
            c,R=clamp
            for i in range(len(P)):
                v=P[i]-c; l=np.hypot(*v)
                if l>R: P[i]=c+v*(R/l)
    return [(p[0],p[1],tuple(q),p[3],p[4]) for p,q in zip(places,P)]
def way(img,n,places,h,hover=None):
    """places: (people, name, (x,y), tile width in picture points, height of the sun over that place in degrees). h: close, mid, globe."""
    img=img.astype(np.float32).copy(); LAND[0]=img.copy()
    z=img.shape[0]/1658   # the marks keep their share of the screen
    if h=='globe':
        R_disc=img.shape[0]/2/np.tan(np.radians(10))*np.tan(np.arcsin(100/620)); c_disc=np.array([img.shape[1],img.shape[0]],float)/2
        places=inside(places,img.shape,40*z); yy,xx=np.mgrid[0:img.shape[0],0:img.shape[1]]; disc=np.hypot(xx-c_disc[0],yy-c_disc[1])<R_disc
        if n>3: places=spread(places,78*z,(c_disc,R_disc-40*z))
    for k,name,xy,tw,sun in sorted(places,key=lambda p:p[2][1]):
        GAIN[0]=sun_gain(sun); nt=NIGHT[0]=night_of(sun)
        s=max({'close':.86,'mid':1.0,'globe':1.0}[h]*tw,{'close':200,'mid':96*z,'globe':72*z}[h]); m={'close':96,'mid':88,'globe':62}[h]*z
        if n==1: town(img,k,xy,s)
        if n==2: cleared(img,k,xy,s*1.75); town(img,k,xy,s*.8)
        if n==3: town(img,k,xy,s,bright=.9); lights(img,k,xy,s,nt); smoke(img,k,xy,s*(1 if h=='close' else 1.25),nt,1. if h=='close' else 1.15)
        if n==4: seal(img,k,xy,m*(1.25 if h=='close' else 1))
        if n==5: holo(img,k,xy,m*(1.2 if h=='close' else 1))
        if n==6:
            if h=='close': cleared(img,k,xy,s*1.5); town(img,k,xy,s*.92); lights(img,k,xy,s*.92,nt); smoke(img,k,xy,s*.92,nt)
            if h=='mid': cleared(img,k,xy,s*1.5); town(img,k,xy,s*.95); lights(img,k,xy,s*.95,nt); smoke(img,k,xy,s*.95,nt); name==hover or seal(img,k,(xy[0],xy[1]+s*.66),m*.76)
            if h=='globe' and nt>0: old=img.copy(); dot(img,xy[0],xy[1],m*.58,LIGHT[k][0],.55*nt); img[~disc]=old[~disc]   # in the dark the seal stands in the light of its town
            if h=='globe' and name!=hover: seal(img,k,xy,m)
    if n==6 and hover:
        for k,name,xy,tw,sun in places:
            if name==hover: holo(img,k,xy,{'close':125,'mid':104,'globe':84}[h]*z,name=name)
    return np.clip(img,0,255).astype(np.uint8)
