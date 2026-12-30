"""mktex.py <style>: raw drawings -> seamless 2048 px textures (ship/<style>/RM_*.png); relief textures carry a height share in alpha"""
import sys,cv2,numpy as np,os
from scipy.ndimage import gaussian_filter as gf
st=sys.argv[1]; os.makedirs('ship/'+st,exist_ok=True); S=2048; C=1024
def noise(seed,sig):
    a=gf(np.random.default_rng(seed).standard_normal((S,S)),sig,mode='wrap'); return a/a.std()
def flatten(a):   # even out broad light so that no quarter of the picture shows as a patch
    a=a.astype(np.float32); m=np.stack([gf(a[...,i],170,mode='reflect') for i in range(3)],-1); return np.clip(a*(1-.8+.8*a.reshape(-1,3).mean(0)/m),0,255)
def mosaic(vs):
    n=vs[0].shape[0]; ov=(n-C)//2; best=np.full((S,S),-1e9); lab=np.zeros((S,S),int); layers=[]
    for k,(cy,cx) in enumerate(((0,0),(0,C),(C,0),(C,C))):
        yy=(np.arange(n)-ov+cy)%S; xx=(np.arange(n)-ov+cx)%S; d=np.minimum(np.arange(n),n-1-np.arange(n)); D=np.minimum.outer(d,d).astype(np.float32)
        full=np.full((S,S),-1e9); full[np.ix_(yy,xx)]=np.minimum(D,2.2*ov)+ (noise(k,22)*ov*.38)[np.ix_(yy,xx)]-1e6*(D<8); L=np.zeros((S,S,3),np.float32); L[np.ix_(yy,xx)]=vs[k]; layers.append(L)
        m=full>best; best[m]=full[m]; lab[m]=k
    o=0;t=0
    for k in range(4): w=gf((lab==k).astype(np.float32),5,mode='wrap')*(layers[k].sum(-1)>0); o=o+layers[k]*w[...,None]; t=t+w
    return o/t[...,None]
for n in ('FeverWood','Greentide','Contagion','Stillsand','Rockland','Hills','Mountains'):
    p=f'tex/{st}_{n}.png'
    if not os.path.exists(p): continue
    a=cv2.imread(p); a=flatten(a if a.shape[0]==1254 else cv2.resize(a,(1254,1254),interpolation=cv2.INTER_AREA))
    lit=n in('Hills','Mountains') or (st=='lowsun')
    vs=[a,a[::-1],a[:,::-1],a[::-1,::-1]] if not lit else [a,a[::-1],np.roll(a,0,0),a[::-1]]
    if lit: vs=[a,a[::-1],a[::-1],a]
    o=mosaic(vs)
    if n in('Hills','Mountains'):
        g=o.mean(-1); m=gf(g,14,mode='wrap'); sd=np.sqrt(gf((g-m)**2,14,mode='wrap')); lo,hi=np.percentile(sd,[5,95]); h=np.clip((sd-lo)/(hi-lo),0,1)
        o=np.dstack([o,h*255])
    cv2.imwrite(f'ship/{st}/RM_{n}.png',np.clip(o,0,255).astype(np.uint8)); print(st,n,o.shape,o.reshape(-1,o.shape[2]).mean(0)[::-1].round())
