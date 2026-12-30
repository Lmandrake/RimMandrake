import pickle,numpy as np
from scipy.optimize import least_squares, linear_sum_assignment
W=pickle.load(open('world.pkl','rb')); V=W['vec']
S=[s for s in W['settlements'] if s['layer']==0]
print(len(S)); 
K=3032/1900
shots={'fever':dict(c=(950*K,577*K),name="Manuel's Collapse",ll=(20.87,-43.49),pts=[(235,28),(413,700),(1360,763),(1832,870),(1808,1082)]),
'red':dict(c=(965*K,575*K),name='Abeneiro Howl',ll=(2.45,-51.29),pts=[(67,150),(993,292),(700,650),(993,645),(810,1043),(1122,1068)])}
SV=np.array([V[s['tile']] for s in S])
def cam(p):
    lat,lon,alt,roll,f=p
    la,lo=np.radians(lat),np.radians(lon)
    n=np.array([np.cos(la)*np.cos(lo),np.sin(la),np.cos(la)*np.sin(lo)])
    e=np.array([-np.sin(lo),0,np.cos(lo)]); u=np.array([-np.sin(la)*np.cos(lo),np.cos(la),-np.sin(la)*np.sin(lo)])
    r=np.radians(roll); return n,e*np.cos(r)+u*np.sin(r),-e*np.sin(r)+u*np.cos(r),alt,f
def proj(p,P):
    n,e,u,alt,f=cam(p); d=alt-P@n
    # image x: east to right
    return np.stack([1516+f*(P@e)/d, 920-f*(P@u)/d],-1)
if __name__=='__main__':
  out={}
  for k,s in shots.items():
    lm=[x for x in W['landmarks'] if s['name'].split("'")[0] in x['name']]; print(k,lm, s['ll'])
    T=np.argmin(((W['lat']-s['ll'][0])**2+(W['lon']-s['ll'][1])**2)); print('tile',T,W['lat'][T],W['lon'][T],W['biome'][T],W['hil'][T])
    pts=np.array(s['pts'])*K
    best=None
    for alt in (1.3,1.6,2,2.5):
      for px in (90,110,130,150,170,190):   # px per tile
        f0=px/np.radians(1.5)/1.0*(alt-1)
        x0=[s['ll'][0]-1,s['ll'][1],alt,0,f0]
        for it in range(8):
            q=proj(x0,SV); vis=(SV@cam(x0)[0])>0.8
            C=np.linalg.norm(pts[:,None]-q[None],axis=2); C[:,~vis]=1e6
            i,j=linear_sum_assignment(np.minimum(C,2000))
            A=np.vstack([SV[j],V[T]]); B=np.vstack([pts[i],s['c']])
            fun=lambda y:np.r_[(proj([y[0],y[1],alt,y[2],y[3]*1000],A)-B).ravel()]
            r=least_squares(fun,[x0[0],x0[1],x0[3],x0[4]/1000],loss='soft_l1',f_scale=20); x0=[r.x[0],r.x[1],alt,r.x[2],r.x[3]*1000]
        e=np.linalg.norm(proj(x0,A)-B,axis=1)
        if best is None or e.mean()<best[0]: best=(e.mean(),x0,e,[S[t]['name'] for t in j])
    print(best); out[k]=best[1]
  pickle.dump(out,open('cam0.pkl','wb'))
