# the finished intake and outlet: the drawn drum and top, with the pump's own four arms laid back pixel for pixel
from PIL import Image,ImageDraw,ImageFilter,ImageChops
import numpy as np
P=Image.open('fw/Textures/Things/Building/FlowWorks/Machinery/RM_LiquidPump.png').convert('RGBA')
def small(p): # premultiplied downscale to 512
    a=np.asarray(Image.open(p).convert('RGBA')).astype(np.float32); a[...,:3]*=a[...,3:]/255
    c=[np.asarray(Image.fromarray(a[...,i]).resize((512,512),Image.LANCZOS)) for i in range(4)]
    A=np.clip(c[3],0,255); o=np.dstack([np.clip(np.where(A>0,x*255/np.maximum(A,1e-3),0),0,255) for x in c[:3]]+[A])
    o[A<8]=0; return Image.fromarray(o.round().astype(np.uint8),'RGBA')
m=Image.new('L',(512,512),0);d=ImageDraw.Draw(m)
d.rectangle([0,190,96,330],fill=255);d.rectangle([416,190,512,330],fill=255)   # west, east
d.rectangle([190,0,322,104],fill=255);d.rectangle([190,388,322,512],fill=255)  # north, south
m=m.filter(ImageFilter.GaussianBlur(2)); 
W=np.asarray(m).astype(np.float32)[...,None]/255
hard=np.asarray(m)>250
for n,s in (('RM_PoolIntake','gen/intake_b1.png'),('RM_Outlet','gen/outlet_2.png')):
    g=small(s);G=np.asarray(g).astype(np.float32);Q=np.asarray(P).astype(np.float32)
    best=min(((float(np.abs(np.roll(G,(dy,dx),(0,1))[hard]-Q[hard]).mean()),dy,dx) for dy in range(-4,5) for dx in range(-4,5)))
    G=np.roll(G,best[1:],(0,1))
    a=G[...,3:]*(1-W)+Q[...,3:]*W; rgb=(G[...,:3]*G[...,3:]*(1-W)+Q[...,:3]*Q[...,3:]*W)/np.maximum(a,1e-3)
    o=np.dstack([rgb,a]).round().clip(0,255).astype(np.uint8);o[o[...,3]<8]=0
    out=Image.fromarray(o,'RGBA');out.save('pieces/'+n+'.png')
    print(n,'shift',best,'arms same as pump:',float((np.asarray(out)[hard]==np.asarray(P)[hard]).mean()),out.getbbox(),P.getbbox())
