from PIL import Image
import numpy as np
def pre(im):
    a=np.asarray(im.convert('RGBA')).astype(np.float32);a[...,:3]*=a[...,3:]/255;return a
def un(q):
    A=np.clip(q[...,3],0,255);o=np.dstack([np.clip(np.where(A>0,q[...,i]*255/np.maximum(A,1e-3),0),0,255) for i in range(3)]+[A]);o[A<8]=0
    return Image.fromarray(o.round().astype(np.uint8),'RGBA')
def warp(a,k,dx,dy,c=(256,255),n=512):
    # a: premultiplied panel; output px = c + (panel512 - c)*k + d ; supersampled by area (2x then box)
    f=a.shape[0]/512;N=n*2;out=[]
    for i in range(4):
        im=Image.fromarray(a[...,i]);s=f/k/2
        out.append(np.asarray(im.transform((N,N),Image.AFFINE,(s,0,(c[0]-(c[0]+dx)/k)*f,0,s,(c[1]-(c[1]+dy)/k)*f),Image.BICUBIC)).reshape(n,2,n,2).mean((1,3)))
    return np.dstack(out)
PUMP=Image.open('fw/Textures/Things/Building/FlowWorks/Machinery/RM_LiquidPump.png').convert('RGBA')
def panels(p):
    g=pre(Image.open(p));h=g.shape[0]//2
    return dict(S=g[:h,:h],N=g[:h,h:2*h],E=g[h:2*h,:h],P=g[h:2*h,h:2*h])
def row(a,y,x0=0,x1=512):
    xs=np.where(a[y,x0:x1,3]>128)[0];return xs.min()+x0,xs.max()+x0+1
def col(a,x):
    ys=np.where(a[:,x,3]>128)[0];return ys.min(),ys.max()+1
