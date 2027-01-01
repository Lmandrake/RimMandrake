#!/usr/bin/env python3
"""icons.py <StarWarsRaces dir> : the signs of the people and of its body gene, from the same pictures: the whole Hutt, tinted as the game tints it, his eyes in their own colour."""
import cv2,numpy as np,sys
if '-h' in sys.argv or '--help' in sys.argv: sys.exit(print(__doc__))
D=sys.argv[1]+'/Textures/RimMandrakeSW/'; C=np.array([96,168,169])/255.
for v,out in(('south','Icons/Xenotypes/Xeno_Hutt'),('east','Icons/Genes/Gene_HuttHead')):
    b,e=(cv2.imread(f'{D}Hutt/{n}_{v}.png',-1).astype(np.float32)/255 for n in('Hutt','HuttEyes'))
    c=np.clip(b[...,:3]*C*1.35,0,1)*(1-e[...,3:])+e[...,:3]*e[...,3:]; a=b[...,3]; p=np.dstack([c*a[...,None],a])
    ys,xs=np.nonzero(a>.1); p=p[ys.min():ys.max()+1,xs.min():xs.max()+1]; f=124/max(p.shape[:2]); q=cv2.resize(p,None,fx=f,fy=f,interpolation=cv2.INTER_AREA)
    o=np.zeros((128,128,4),np.float32); y,x=(128-q.shape[0])//2,(128-q.shape[1])//2; o[y:y+q.shape[0],x:x+q.shape[1]]=q; o[...,:3]/=np.maximum(o[...,3:],1e-3)
    cv2.imwrite(f'{D}{out}.png',(o*255+.5).clip(0,255).astype(np.uint8),[cv2.IMWRITE_PNG_COMPRESSION,9])
