# geometry guide: a true orthographic render (the pump's camera, rim ellipse 0.583) of a pipe mouth with a valve; units = texture px of a 512 canvas
import numpy as np
from PIL import Image
S=0.583;C=(1-S*S)**.5;N=640;K=N/512
PUMP=Image.open('fw/Textures/Things/Building/FlowWorks/Machinery/RM_LiquidPump.png').convert('RGBA')
def render(face,back,mouth):
    # axis along +t; world x east, y north, z up; origin on the axis at screen (256,255)
    ax={'S':(0,-1),'N':(0,1),'E':(1,0)}[face]
    px,py=np.meshgrid((np.arange(N)+.5)/K-256,255-(np.arange(N)+.5)/K)
    d=np.array([0,C,-S])                       # view direction: north and down
    up=np.array([0,S,C])
    o=np.stack([px,py*up[1]-d[1]*600,py*up[2]-d[2]*600],-1).astype(np.float32)
    def prof(t):                               # bell outer radius
        u=np.clip((t-(mouth-100))/62,0,1);return 40+24*u*u*(3-2*u)
    def sdf(p):
        t=p[...,0]*ax[0]+p[...,1]*ax[1];s=p[...,0]*ax[1]-p[...,1]*ax[0];z=p[...,2];r=np.hypot(s,z)
        cyl=lambda r0,a,b:np.maximum(r-r0,np.maximum(a-t,t-b))
        parts=[]
        parts.append((cyl(37,back,mouth-60),0))                          # steel pipe
        parts.append((cyl(51,back,back+24),1))                            # joining flange
        parts.append((np.hypot(np.hypot(s,t)*1.0,z*1.05)-70,2))           # valve body
        parts.append((cyl(56,-84,-66),1));parts.append((cyl(56,66,84),3))
        parts.append((np.maximum(np.hypot(s,t)-34,np.maximum(40-z,z-84)),3)) # bonnet
        parts.append((np.maximum(np.hypot(s,t)-9,np.maximum(40-z,z-118)),1)) # stem
        q=np.hypot(s,t);parts.append((np.hypot(q-46,z-116)-7.5,4))       # wheel ring
        parts.append((np.minimum(np.maximum(np.abs(s)-4.5,q-46),np.maximum(np.abs(t)-4.5,q-46)),4))
        parts[-1]=(np.maximum(parts[-1][0],np.abs(z-116)-5),4)
        parts.append((np.maximum(q-13,np.abs(z-118)-9),4))
        bell=np.maximum(r-prof(t),np.maximum(mouth-112-t,t-mouth))*.6
        bell=np.maximum(r-prof(t),np.maximum(mouth-104-t,t-mouth+4))*.7
        fl=cyl(86,mouth-34,mouth-12);lip=np.hypot(r-60,t-mouth+5)-7
        hole=np.maximum(r-54,mouth-44-t)
        an=np.arctan2(z,s);k=np.pi/4;aa=(np.mod(an,k)-k/2)                    # eight bolts
        bolt=np.sqrt((r*np.cos(aa)-74)**2+(r*np.sin(aa))**2+(t-mouth+11)**2)-6.5
        parts+=[(np.maximum(np.minimum(bell,fl),-hole),3),(lip,3),(bolt,1),(np.maximum(r-55,np.maximum(mouth-48-t,t-mouth+43)),5)]
        D=np.stack([a for a,_ in parts]);i=D.argmin(0);return D.min(0),np.array([m for _,m in parts])[i],r,t
    T=np.zeros((N,N),np.float32)
    for _ in range(170):
        dd,_,_,_=sdf(o+T[...,None]*d);T+=np.where(T<1300,dd*.8,0)
    P=o+T[...,None]*d;dd,m,r,t=sdf(P);hit=np.abs(dd)<1.2
    n=np.stack([sdf(P+e)[0]-sdf(P-e)[0] for e in np.eye(3)*.7],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True)+1e-6
    L=np.array([-.15,-.45,.88]);sh=np.clip(n@L,0,1)*.75+.3
    col=np.array([(150,146,142),(178,112,62),(150,66,46),(214,166,70),(205,40,36),(8,6,6)],float)[m]
    inside=(t>mouth-46)&(r<55)&(t<mouth-2)&(m==3);col[inside]=(70,36,26)
    rgb=np.clip(col*sh[...,None],0,255);rgb[m==5]=(8,6,6)
    return Image.fromarray(np.dstack([rgb,hit*255]).astype(np.uint8),'RGBA')
G={'S':render('S',-326,262),'N':render('N',-326,262),'E':render('E',-247,247)}
if __name__=='__main__':
    sheet=Image.new('RGBA',(2048,2048),(0,0,0,0))
    for i,k in enumerate('SNE'):
        G[k].resize((512,512),3).save(f'guide_{k}.png');sheet.paste(G[k].resize((1024,1024),3),((i%2)*1024,(i//2)*1024))
    sheet.paste(PUMP.resize((1024,1024),3),(1024,1024))
    sheet.resize((1248,1248),3).save('guide_sheet.png')
    b=Image.new('RGB',(1248,1248),(112,96,78));g=Image.open('guide_sheet.png');b.paste(g,(0,0),g);b.save('look.png')
