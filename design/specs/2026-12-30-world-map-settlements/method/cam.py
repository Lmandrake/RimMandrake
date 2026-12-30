"""Where a tile stands on a picture of the world map. Camera: middle tile, altitude from the middle of the planet (radius 100), north up."""
import numpy as np, pickle
W=pickle.load(open('/mnt/d/ClaudeWork/art/world-map-look-2026-12-29/method/world.pkl','rb')); V=np.asarray(W['vec'],float)
FOV=20.
def basis(t):
    n=V[t]; e=np.cross([0,1,0],n); e/=np.linalg.norm(e); return n,e,np.cross(n,e)
def project(tiles,centre,alt,size=(2494,1658),sx=-1):
    n,e,u=basis(centre); P=V[tiles]*100; f=size[1]/2/np.tan(np.radians(FOV/2)); d=alt-P@n
    x=size[0]/2+sx*f*(P@e)/d; y=size[1]/2-f*(P@u)/d; vis=(V[tiles]@n)>100/alt
    return np.stack([x,y],-1),vis,f/d     # f/d: picture points for one unit of the planet; a tile is about TA*100 units
TA=float(np.median([np.linalg.norm(V[W['nb'][a][0]]-V[a]) for a in range(100,3000,7)]))
