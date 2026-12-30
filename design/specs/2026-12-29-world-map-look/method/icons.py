"""the user's settlement marks, cut once from the screenshots -> marks_<shot>.png (RGBA, full size)"""
import cv2,numpy as np
SH={'fever':'../shots/feverwood_clean2.png','red':'../shots/red_river_1.png'}; K=3032/1900
IC={'fever':[(235,28,'mam'),(413,700,'dome'),(1360,763,'leaf'),(1832,870,'dol'),(1808,1082,'comb')],'red':[(67,150,'dol'),(993,292,'leaf'),(700,650,'leaf'),(993,645,'dol'),(810,1043,'temple'),(1122,1068,'helix')]}
P={'mam':[(56,11),(77,11),(81,22),(80,37),(91,44),(95,55),(89,68),(79,67),(75,84),(66,87),(58,80),(55,67),(46,68),(39,57),(42,43),(53,36),(52,22)],
'dome':[(47,36),(62,33),(78,36),(87,46),(96,46),(104,55),(103,78),(92,87),(80,92),(78,101),(71,101),(66,84),(57,84),(53,100),(45,100),(44,93),(30,88),(27,74),(32,60),(36,46)],
'leaf':[(38,32),(50,34),(61,42),(67,58),(71,48),(92,32),(95,39),(88,56),(104,54),(102,70),(86,95),(74,99),(72,92),(67,109),(59,107),(34,89),(26,66),(26,55),(37,55),(45,58),(46,50),(36,39)],
'dol':[(28,48),(62,51),(77,44),(86,55),(101,70),(98,84),(80,89),(52,88),(41,83),(43,72),(50,69),(28,56)],
'temple':[(43,27),(89,27),(89,85),(99,85),(99,97),(107,97),(107,110),(25,110),(25,97),(34,97),(34,85),(43,85)]}
im={s:cv2.imread(f) for s,f in SH.items()}; lib={}
old={s:cv2.imread(f'mask_{s}.png',0) for s in SH}
def crop(a,x,y): x,y=int(x*K)-65,int(y*K)-65; x,y=max(x,0),max(y,0); return a[y:y+130,x:x+130],x,y
for s in SH:
    H,W=im[s].shape[:2]; out=np.zeros((H,W,4),np.uint8)
    for x,y,n in IC[s]:
        c,x0,y0=crop(im[s],x,y)
        if n not in lib:
            if n in P: m=np.zeros(c.shape[:2],np.uint8); cv2.fillPoly(m,[np.int32(np.array(P[n])*16)],255,cv2.LINE_AA,4)
            else: m=crop(old[s],x,y)[0].copy()
            lib[n]=(c.copy(),m)
        t,m=lib[n]; ox=oy=0
        if t.shape==c.shape:
            big=cv2.copyMakeBorder(c,8,8,8,8,cv2.BORDER_REPLICATE); r=cv2.matchTemplate(big,t,cv2.TM_SQDIFF,mask=cv2.merge([m]*3)); _,_,(mx,my),_=cv2.minMaxLoc(r); ox,oy=mx-8,my-8
        print(s,n,ox,oy)
        ys,xs=np.where(m>0); Y,X=ys+y0+oy,xs+x0+ox; ok=(Y>=0)&(X>=0)&(Y<H)&(X<W); out[Y[ok],X[ok],:3]=t[ys[ok],xs[ok]]; out[Y[ok],X[ok],3]=m[ys[ok],xs[ok]]
    er=cv2.erode((out[...,3]>0).astype(np.uint8),np.ones((3,3),np.uint8),iterations=2); ring=(out[...,3]>0)&(er==0); out[ring,:3]=(out[ring,:3]*.25+10).astype(np.uint8)
    cv2.imwrite(f'marks_{s}.png',out)
    row=[]
    for x,y,n in IC[s]: c,_,_=crop(out,x,y); a=c[...,3:]/255.; a=c[...,:3]*a+200*(1-a); row.append(cv2.copyMakeBorder(a.astype(np.uint8),0,130-a.shape[0],0,130-a.shape[1],cv2.BORDER_CONSTANT))
    cv2.imwrite(f'mk_{s}.png',cv2.resize(np.hstack(row),None,fx=2,fy=2))
