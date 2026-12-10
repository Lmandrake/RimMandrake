"""Recolour the 1-2 px dark edge fringe of a sprite from its inner neighbours. Alpha untouched."""
import sys
from PIL import Image
import numpy as np
src,dst=sys.argv[1],sys.argv[2]
a=np.array(Image.open(src).convert('RGBA')).astype(float)
al=a[:,:,3]; m=al>128
core=m.copy()
for _ in range(2):
    c=core.copy(); c[1:]&=core[:-1]; c[:-1]&=core[1:]; c[:,1:]&=core[:,:-1]; c[:,:-1]&=core[:,1:]; core=c
rgb=a[:,:,:3].copy(); filled=core.copy(); target=(al>0)&~core
H,W=al.shape
for _ in range(8):
    acc=np.zeros_like(rgb); n=np.zeros((H,W))
    for dy in (-1,0,1):
        for dx in (-1,0,1):
            if dy==0 and dx==0: continue
            sh=np.roll(np.roll(rgb*filled[...,None],dy,0),dx,1); f=np.roll(np.roll(filled,dy,0),dx,1)
            acc+=sh; n+=f
    new=target&~filled&(n>0)
    rgb[new]=acc[new]/n[new][:,None]; filled|=new
out=a.copy(); out[:,:,:3]=np.where(target[...,None],rgb,a[:,:,:3])
Image.fromarray(out.round().clip(0,255).astype(np.uint8),'RGBA').save(dst)
print('recoloured px',int(target.sum()),'unfilled',int((target&~filled).sum()))
