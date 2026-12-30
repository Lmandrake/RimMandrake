"""mksalt.py: the two drawings of the salt crust -> seamless 1024 px pictures with the height of the salt in alpha.
The drawings are made by draw.sh (Codex, 2026-12-30). Run: python3 mksalt.py <folder of the drawings> <TerminalBiomes/Textures/World/RM_SeaBeds>"""
import sys,os,cv2,numpy as np
from scipy.ndimage import gaussian_filter as gf
SRC,OUT=sys.argv[1:3]
def flatten(a,k):      # even out broad light, so that no part of the picture shows as a patch
    m=np.stack([gf(a[...,i],170,mode='reflect') for i in range(3)],-1); return np.clip(a*(1-k+k*a.reshape(-1,3).mean(0)/m),0,255)
def path(e):           # the cheapest line from top to bottom through an error strip -> 1 to the right of it
    c=(e+e.mean()*.05)*(1+8*np.abs(np.linspace(-1,1,e.shape[1]))**6); c=c.astype(np.float64); h=len(c)
    for y in range(1,h): q=np.pad(c[y-1],1,constant_values=1e18); c[y]+=np.minimum(np.minimum(q[:-2],q[1:-1]),q[2:])
    m=np.zeros(e.shape,np.float32); x=int(c[-1].argmin())
    for y in range(h-1,-1,-1):
        m[y,x:]=1
        if y: lo=max(x-1,0); x=lo+int(c[y-1,lo:x+2].argmin())
    return m
def join(a,ov):        # the right rim is laid over the left rim and cut along the cheapest line
    L,R=a[:,:ov],a[:,-ov:]; k=cv2.GaussianBlur(path(((L-R)**2).sum(-1)),(0,0),1.2)[...,None]; o=a[:,:-ov].copy(); o[:,:ov]=R*(1-k)+L*k; return o
def make(name,out,flat,sat,mean,blur,ov=230):
    a=cv2.imread(f'{SRC}/{name}')[...,:3].astype(np.float32); a=flatten(a,flat); y=a.mean(-1,keepdims=True); a*=np.minimum(1,np.percentile(y,99.3)/np.maximum(y,1))
    o=join(join(a,ov).transpose(1,0,2),ov).transpose(1,0,2); o=cv2.resize(o,(1024,1024),interpolation=cv2.INTER_AREA)
    h=gf(o[...,0]*1.4-o[...,2]*.4,blur,mode='wrap'); lo,hi=np.percentile(h,[4,96]); h=np.clip((h-lo)/(hi-lo),0,1)       # yellow and dark = low
    y=o.mean(-1,keepdims=True); o=y+(o-y)*sat; o*=np.array(mean[::-1],np.float32)*255/o.reshape(-1,3).mean(0)
    o=np.dstack([np.clip(o,0,255),h*255]).round().astype(np.uint8); cv2.imwrite(f'{OUT}/{out}',o); print(out,(o.reshape(-1,4).mean(0)[[2,1,0,3]]/255).round(3))
make('crust_mounds.png','SaltMounds.png',.7,.62,(.73,.715,.66),5)
make('crust_fine.png','SaltCrystals.png',.8,.6,(.70,.685,.625),4)
