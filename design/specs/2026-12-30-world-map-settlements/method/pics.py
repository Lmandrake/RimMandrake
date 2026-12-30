"""pics.py [ways] [views]: live/<view>_clean.png + the six ways -> img/. Run from work/."""
import sys,os;sys.path.insert(0,'../method')
from ways import *;from places import on;import json
from concurrent.futures import ProcessPoolExecutor
V=json.load(open('../method/views.json')); H=dict(c='close',m='mid',g='globe')
HOVER=dict(c_moot='The Ore Moot',c_fuel='The Fuel Works',c_umbra='The Cracking Station',m_day='The Unfinished Work',m_dusk='The Fuel Works',m_hutt="Gorga the Immense's Palace",g_edge='The Fuel Works',g_day='Sunspire')
def jpg(p,a): cv2.imwrite(p,a,[cv2.IMWRITE_JPEG_QUALITY,90])
def one(a):
    v,n=a; g=cv2.imread(f'../live/{v}_clean.png'); t,alt=V[v]; b=way(g,n,on(t,alt,(g.shape[1],g.shape[0])),H[v[0]],HOVER.get(v)); jpg(f'../img/{v}_{n}.jpg',b); return a
CROP=dict(Tusken=('c_tusken','The Long Camp'),Hutts=('c_hutt',"Gorga the Immense's Palace"),Junkers=('c_moot','The Claim Jump'),Jawa=('c_moot','The Ore Moot'),Empire=('c_empire','Ashgarrison'),Geonosian=('c_hive','The Unfinished Work'))
def strip(n):
    o=np.zeros((2*620+8,3*800+16,3),np.uint8)+18
    for i,(k,(v,name)) in enumerate(CROP.items()):
        a=cv2.imread(f'../img/{v}_{n}.jpg'); x,y=[p[2] for p in on(*V[v],(a.shape[1],a.shape[0])) if p[1]==name][0]; x0=int(np.clip(x-400,0,a.shape[1]-800)); y0=int(np.clip(y-330,0,a.shape[0]-620)); c=a[y0:y0+620,x0:x0+800].astype(np.float32)
        label(c,k,(70+len(k)*7,48),30,(215,225,235)); r,q=divmod(i,3); o[r*628:r*628+620,q*808:q*808+800]=c.clip(0,255)
    jpg(f'../img/six_{n}.jpg',o)
if __name__=='__main__':
    ns=[int(x) for x in (sys.argv[1] if len(sys.argv)>1 else '123456')]; vs=sys.argv[2].split(',') if len(sys.argv)>2 else list(V)
    vs=[v for v in vs if os.path.exists(f'../live/{v}_clean.png')]
    for v in vs: jpg(f'../img/{v}_0.jpg',cv2.imread(f'../live/{v}_today.png'))
    with ProcessPoolExecutor(5) as ex:
        for r in ex.map(one,[(v,n) for v in vs for n in ns if n]): print(*r,flush=True)
        sn=[n for n in dict.fromkeys([0]+ns) if all(os.path.exists(f'../img/{c[0]}_{n}.jpg') for c in CROP.values())]
        if sn: list(ex.map(strip,sn))
