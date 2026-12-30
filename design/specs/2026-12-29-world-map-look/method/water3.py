import cv2,numpy as np
for s,c in(('sat',(44,94,108)),('lowsun',(98,150,166))):
    t=cv2.imread(f'tex/{s}_Sheet3.png',-1); raw=t[...,:3].astype(np.float32); al=t[...,3].astype(np.float32); b,g,r=[cv2.GaussianBlur(raw[...,i],(0,0),2) for i in range(3)]; l=raw.mean(-1); m0=cv2.GaussianBlur(l,(0,0),3); sd=np.sqrt(np.maximum(cv2.GaussianBlur(l*l,(0,0),3)-m0*m0,0))
    m=((sd<(6 if s=='sat' else 7.5))&(g-r>(0 if s=='sat' else -7))&(g-b<(14 if s=='sat' else 24))&(l>50)&(l<175)&(al>235)).astype(np.uint8)
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((5,5),np.uint8)); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((13,13),np.uint8)); m=cv2.dilate(m,np.ones((5,5),np.uint8)); print(s,m.mean())
    n=np.clip((cv2.GaussianBlur(al,(0,0),1.2)-170)*3.4,0,255); f=(al>235).astype(np.float32); num=cv2.GaussianBlur(raw*f[...,None],(0,0),5); d=cv2.GaussianBlur(f,(0,0),5)[...,None]; rgb=np.where(f[...,None]>0,raw,num/np.maximum(d,1e-3))
    w=cv2.GaussianBlur(m.astype(np.float32),(0,0),2)[...,None]*.88; med=np.median(l[m>0]); wat=np.clip(l/med,.65,1.4)[...,None]*np.array(c[::-1],np.float32); rgb=rgb*(1-w)+wat*w
    near=cv2.GaussianBlur(cv2.dilate(m,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(27,27))).astype(np.float32),(0,0),7); n=n*np.clip(near*1.5-.15,0,1)      # only the water and a narrow wet rim stay
    cv2.imwrite(f'ship/{s}/RM_Sheet3.png',np.dstack([np.clip(rgb,0,255),n]).astype(np.uint8))
A=[cv2.imread(f'ship/{s}/RM_Sheet3.png')[::2,::2] for s in('sat','lowsun')]; cv2.imwrite('s3.png',np.hstack(A))
