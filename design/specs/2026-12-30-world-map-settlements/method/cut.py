"""raw pictures of the model -> assets/towns, assets/ground, assets/seals: one picture for each people with a clear background"""
import cv2,numpy as np,sys
from scipy import ndimage as nd
from prompts import SH,SH2,G2
A='../assets/'
def save(p,bgr,al): cv2.imwrite(p,np.dstack([bgr,al]).clip(0,255).astype(np.uint8))
def fill(rgb,al):   # colour under the clear parts = nearest painted colour, so that no dark or white rim shows when the picture shrinks
    i=nd.distance_transform_edt(al<200,return_distances=False,return_indices=True); r=rgb[i[0],i[1]]; k=(al/255.)[...,None]; return np.where(al[...,None]>=200,rgb,r*(1-k*.3)+rgb*k*.3)
def square(rgb,al,m=.03):
    y,x=np.where(al>24); y0,y1,x0,x1=y.min(),y.max()+1,x.min(),x.max()+1; s=int(max(y1-y0,x1-x0)*(1+2*m)); o=np.zeros((s,s,4),np.float32); oy,ox=(s-(y1-y0))//2,(s-(x1-x0))//2
    o[oy:oy+y1-y0,ox:ox+x1-x0,:3]=rgb[y0:y1,x0:x1]; o[oy:oy+y1-y0,ox:ox+x1-x0,3]=al[y0:y1,x0:x1]; return o[...,:3],o[...,3]
def noise(n,seed,octs=(6,14,34,80)):
    g=np.random.default_rng(seed); r=0
    for i,o in enumerate(octs): r=r+cv2.resize(g.normal(size=(o,o)).astype(np.float32),(n,n),interpolation=cv2.INTER_CUBIC)*.6**i
    return r/r.std()
def patch(q,al,seed,k):
    m=(al>150).astype(np.uint8); d=cv2.distanceTransform(m,cv2.DIST_L2,5); d/=d.max()   # 0 at the rim, 1 in the middle
    rgb=fill(q[...,:3],np.where(d>.05,255,0).astype(np.float32)); n=noise(1024,seed)
    rgb=cv2.resize(rgb.astype(np.float32),(1024,1024),interpolation=cv2.INTER_CUBIC); d=cv2.resize(d,(1024,1024))
    al2=np.clip((d-.13-.07*n)/.16,0,1); al2=al2*al2*(3-2*al2)*np.clip((d-.03)/.1,0,1); save(A+f'ground/{k}.png',rgb,al2*255)
for i,s in enumerate(SH):
    for kind in('seal','ground'):
        a=cv2.imread(f'raw_{kind}_{i}.png',-1).astype(np.float32); h=a.shape[0]//2; w=a.shape[1]//2
        for j,k in enumerate(s.split()):
            q=a[(j//2)*h:(j//2+1)*h,(j%2)*w:(j%2+1)*w]; al=q[...,3].copy()
            l,n=nd.label(al>40); big=np.argmax(np.bincount(l.ravel())[1:])+1; keep=nd.binary_dilation(l==big,iterations=8); al*=keep
            if kind=='seal':
                rgb,al=square(q[...,:3],al,.02); al=np.clip((al-20)*1.1,0,255); save(A+f'seals/{k}.png',fill(rgb,al),al)
            else: patch(q,al,7*i+j,k)
for n,k in enumerate(G2):   # the second drawing of two grounds
    q=cv2.imread(f'raw_ground_{k}.png',-1).astype(np.float32); al=q[...,3].copy(); l,_=nd.label(al>40); al*=nd.binary_dilation(l==np.argmax(np.bincount(l.ravel())[1:])+1,iterations=8)
    if k=='Hive': q=cv2.resize(q,None,fx=1,fy=1.6); al=cv2.resize(al,None,fx=1,fy=1.6)   # drawn too flat for the town that stands on it
    rgb,al=square(q[...,:3],al,.02)   # its own ragged rim is good: keep it, only soften it
    f=cv2.GaussianBlur(al,(0,0),al.shape[0]*.012); al=np.minimum(al,np.clip((f-60)*1.5,0,255)); rgb=fill(rgb,al)
    if k=='Empire': rgb=cv2.GaussianBlur(rgb,(0,0),1.1)   # sharper than the hills of the map
    save(A+f'ground/{k}.png',cv2.resize(rgb.astype(np.float32),(1024,1024)),cv2.resize(al,(1024,1024)))
a=cv2.imread('raw_seal_3.png',-1).astype(np.float32); h=a.shape[0]//2
for j,k in enumerate(SH2.split()):
    q=a[(j//2)*h:(j//2+1)*h,(j%2)*h:(j%2+1)*h]; al=q[...,3].copy(); l,_=nd.label(al>40); al*=nd.binary_dilation(l==np.argmax(np.bincount(l.ravel())[1:])+1,iterations=8); rgb,al=square(q[...,:3],al,.02); al=np.clip((al-20)*1.1,0,255); save(A+f'seals/{k}.png',fill(rgb,al),al)
def grade(p,f):
    a=cv2.imread(p,-1).astype(np.float32); a[...,:3]=np.clip(f(a[...,:3]),0,255); cv2.imwrite(p,a.astype(np.uint8))
def field(c):   # a darker enamel under the pale sign of the farmers
    l=c.mean(-1,keepdims=True); sat=(c.max(-1,keepdims=True)-c.min(-1,keepdims=True)); m=np.clip((c[...,0:1]-c[...,2:3]-8)/14,0,1); return c*(1-m*np.array([.38,.52,.52],np.float32))
grade(A+'seals/Homestead.png',field)
def dye(t):   # the enamel (the dark part of a seal) takes its own colour, the metal sign stays: four peoples had cold grey seals
    def f(c):
        l=c@np.array([.114,.587,.299],np.float32); m=np.clip((135-l)/60,0,1)[...,None]; return c*(1-m)+m*(l[...,None]*.5+16)*np.array(t,np.float32)
    return f
grade(A+'seals/Helix.png',dye((1.12,.76,1.22))); grade(A+'seals/FreeDroids.png',dye((1.55,1.12,.62)))
def fields(c):  # the green rounds of the farms: dry crop, not billiard cloth
    g=c[...,1:2]; m=np.clip((g-np.maximum(c[...,0:1],c[...,2:3])*.98)/14,0,1); l=c@np.array([.114,.587,.299],np.float32); return c*(1-m*.55)+m*.55*(l[...,None]*np.array([.62,1.0,.95],np.float32)*1.06)
grade(A+'ground/Homestead.png',fields)
for k in ' '.join(SH).split():
    a=cv2.imread(f'raw_town_{k}.png',-1).astype(np.float32); rgb,al=square(a[...,:3],a[...,3]); al=np.clip((al-16)*1.08,0,255); save(A+f'towns/{k}.png',fill(rgb,al),al); print(k,rgb.shape,round(float((al>128).mean()),2))
