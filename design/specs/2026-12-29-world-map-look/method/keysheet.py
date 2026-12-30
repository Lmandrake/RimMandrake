"""keysheet.py <style> <Sheet|Sheet2>: a landform sheet whose ground came back near-white gets real alpha -> ship/<style>/RM_<name>.png"""
import sys,cv2,numpy as np
st,n=sys.argv[1:3]; a=cv2.imread(f'tex/{st}_{n}.png',-1); H=a.shape[0]
rgb=a[...,:3].astype(np.float32); al=(a[...,3] if a.shape[2]==4 else np.full(a.shape[:2],255,np.uint8)).astype(np.float32)
c=np.array([al[4,4],al[4,-5],al[-5,4],al[-5,-5]])
if c.max()>20:
    bg0=np.median(np.stack([rgb[4,4],rgb[4,-5],rgb[-5,4],rgb[-5,-5]]),0); near=(np.abs(rgb-bg0).max(-1)<34).astype(np.uint8)
    k,l,s,_=cv2.connectedComponentsWithStats(near,connectivity=4); edge=set(np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-1]]))-{0}
    bg=(np.isin(l,list(edge))).astype(np.uint8); fg=1-bg; fg=cv2.morphologyEx(fg,cv2.MORPH_OPEN,np.ones((5,5),np.uint8)); fg=cv2.erode(fg,np.ones((5,5),np.uint8)).astype(np.float32)
    al=cv2.GaussianBlur(fg,(0,0),3)*255; al=np.clip((al-90)*1.6,0,255)
    # colour under the soft edge comes from inside
    f=(fg>0).astype(np.float32); num=cv2.GaussianBlur(rgb*f[...,None],(0,0),6); den=cv2.GaussianBlur(f,(0,0),6)[...,None]; rgb=np.where(f[...,None]>0,rgb,num/np.maximum(den,1e-3))
cv2.imwrite(f'ship/{st}/RM_{n}.png',np.dstack([np.clip(rgb,0,255),al]).astype(np.uint8)); print(st,n,'corner alpha',c,'cover',(al>128).mean().round(3))
