#!/usr/bin/env python3
"""hutt_mesh.py <pose json> <out.npz> [cell] : the solid of hutt_sdf.py as a mesh with folds and colours."""
import sys,json,numpy as np
if '-h' in sys.argv or '--help' in sys.argv: sys.exit(print(__doc__))
from skimage import measure
from scipy.ndimage import map_coordinates
from hutt_sdf import *
def build(pose,h=.0075,box=None):
    P=dict(REST); P.update(pose)
    box=box or (((-1.52,1.50),(-1.10,1.10),(-.01,1.56)) if P['tail']=='east' else ((-.86,1.50),(-1.52,1.10),(-.01,1.56)))
    V,o=grid(P,box,h)
    v,f,_,_=measure.marching_cubes(V,0.,spacing=(h,h,h)); v=v+np.array(o)
    # normals from the field
    g=[map_coordinates(np.gradient(V,h,axis=i),((v-np.array(o))/h).T,order=1,mode='nearest') for i in range(3)]
    n=np.stack(g,1); n/=np.linalg.norm(n,axis=1)[:,None]+1e-9
    x,y,z=v.T.astype(F)
    P0=(-.42,1.42); th=np.arctan2(z-P0[1],x-P0[0]); R=np.hypot(x-P0[0],z-P0[1]); phi=np.unwrap(th) if 0 else th     # 0 ahead, -pi/2 down
    if P['tail']!='east':      # behind the trunk the rings follow the curled tail
        T=tail(P); d2=((v[:,None,:]-T[None,:,:3])**2).sum(2) if len(v)<1 else None
        best=np.full(len(v),9.); s=np.zeros(len(v)); L=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(T[:,:3],axis=0),axis=1))])
        for i,t in enumerate(T):
            q=((v-t[:3])**2).sum(1); m=q<best; best[m]=q[m]; s[m]=L[i]
        w=np.clip((-.05-x)/.25,0,1)
        from scipy.ndimage import gaussian_filter1d
        # a smooth way along: weighted mean over the nearest knots
        W=0;S=0
        for i,t in enumerate(T):
            k=np.exp(-((v-t[:3])**2).sum(1)/.012-0); W=W+k; S=S+k*L[i]
        s=np.where(W>1e-12,S/np.maximum(W,1e-12),s)
        phi=phi*(1-w)+(-1.30-s*1.15)*w
    Td=tail(P); rad=np.full(len(v),1.,F); bb=np.full(len(v),9.,F)
    for t in Td:
        q=((v-t[:3])**2).sum(1); m=q<bb; bb[m]=q[m]; rad[m]=t[3]
    thin=np.where(x<.05,np.clip(rad/.30,.12,1),1.)
    calm=(1-.75/(1+np.exp(-(z-1.24)/.05)))
    warp=.06*noise(x*2.2,y*2.2,z*2.2)
    ring=(phi+warp)
    under=1/(1+np.exp((z-.12)/.03))
    dx=0.
    def add(amp,f1,f2,width,off,mask=1.):
        nonlocal dx
        c=crease(noise(ring*f1+off,y*f2+off*1.7,R*f2*.6+off*.3),width); dx=dx-amp*c*mask
        # the swell between two folds
        dx=dx+amp*.55*np.exp(-((np.abs(noise(ring*f1+off,y*f2+off*1.7,R*f2*.6+off*.3))-width*2.2)/(width*1.3))**2)*mask
    zc=mouth_z(x,y,P); headm=1/(1+np.exp(-(z-.97)/.05))*1/(1+np.exp(-(x-.35)/.10)); body=(1-headm)*thin*calm
    paunch=1-.50/(1+np.exp(-(x-.55)/.10))/(1+np.exp((z-.74)/.05)); body=body*paunch     # the belly is taut and smooth, the back lies in few broad folds
    add(.0125,3.6,.8,.15,3.1,body); add(.0066,8.,1.3,.17,9.4,.35*headm+body); add(.0026,22.,3.,.20,21.,thin*calm*paunch)
    # throat: folds that hang like garlands under the lips and run on into the belly
    low=np.clip(zc-z,0,1); thr=np.exp(-((low-.17)/.13)**2)*(1/(1+np.exp(-(x-.55)/.08)))
    g1=low+.055*noise(y*3.3,x*3,z*2.5)+.30*(np.abs(y)/.52)**2
    va=np.clip(.75+.7*noise(y*3+4,x*2,z*3),.25,1.2); dx=dx-.019*va*thr*crease(np.sin(g1*2*np.pi/.125),.40)+.007*thr-.006*thr*va*crease(np.sin(g1*2*np.pi/.047+2*noise(y*6,x*6,z*6)),.4)
    # round the eyes and over the brows
    for s,c,nn,u,vv in (() if P.get('noface') else eyes(P)):
        r=np.linalg.norm(v-c,axis=1); q=(v-c)@nn; lid=(r<EYE_R+.055)&(q>-.02)
        E1=np.exp(-((r-.20)/.075)**2)
        dx=dx-.0075*E1*np.clip(.7+.9*noise(x*6,y*6+3,z*6),.15,1.5)*crease(np.sin((r+.030*noise(x*8,y*8,z*8))*2*np.pi/.050),.42)
        # a shut lid has a seam where the two meet
        U=((v-c)@u)/EYE_R; VV=((v-c)@vv)/EYE_R
        near=np.exp(-np.maximum(r-(EYE_R+.03),0)/.02)*(q>0)
        seam=.04-P['lidL']*np.clip(1-VV**2,0,1) if P['lidU']+P['lidL']<=.05 else None
        if P['lidU']+P['lidL']<=.05: dx=dx-.019*near*np.exp(-((U+.30-.22*VV**2)/.060)**2)+.006*near*np.exp(-((U-.25)/.35)**2)*(np.abs(VV)<1.05)
        for k in (.72,.98): dx=dx-.0045*near*np.exp(-((U-k+.25*VV**2)/.05)**2)
    # between the brows: upright furrows when he frowns
    if P['frown']: dx=dx-.016*P['frown']*np.exp(-((np.abs(y)-.032)/.012)**2)*np.exp(-((z-1.30)/.07)**2)*(x>.8)
    # upper lip and cheeks: fine lines that run with the mouth
    up=np.clip(z-zc,0,1); dx=dx-.0055*np.exp(-((up-.11)/.06)**2)*(x>.45)*crease(np.sin((up+.03*noise(x*5,y*5,z*5))*2*np.pi/.037),.45)*(np.abs(y)>.12)
    ay=np.abs(y); ln=z-(1.165-.62*(ay-.07)-.25*ay**2); dx=dx-.017*np.exp(-(ln/.017)**2)*(x>.7)/(1+np.exp(-(ay-.10)/.012))/(1+np.exp((ay-.40)/.03))      # from the nose down round the corners of the mouth
    # pebbled hide
    dx=dx+.0022*fbm(x*24,y*24,z*24,3)
    inside=field((x,y,z),P,body_only=True) if 0 else None
    # the cave of the mouth: everything the slit cut out
    m=np.abs(y)/.56; corner=np.clip(1-m**4,0,1)
    o_=P['open']*.10+P['wide']*.17; gape=o_*np.clip(1-(np.abs(y)/.54)**2.4,0,1)/(1+np.exp(-(x-.72)/.05))
    inm=(np.abs(z-(zc-gape*.5))<gape*.5+.0062)&(corner>.03)&(x>.5)&((np.abs(n[:,2])>.80)|(o_>0))
    back=(np.abs(z-(zc-gape*.5))<gape*.5+.001)&(corner>.03)&(x>.5)
    dx=np.where(inm,dx*.1,dx)
    arm=arms((x,y,z),P); hand=np.exp(-np.maximum(arm,0)/.012)*(1/(1+np.exp(-(x-.98)/.05))); limb=np.exp(-np.maximum(arm,0)/.012)
    dx=dx*(1-.35*limb)*(1-.80*hand)*float(P.get('dry',1))
    if P.get('tongue'): dx=np.where(tongue((x,y,z),P)<.006,dx*.12,dx)
    v2=v+n*dx[:,None]
    # colour: back dark, belly light, a broken band between; near grey, the game lays the hue on
    facing_up=n[:,2]; 
    tl_=np.clip((.10-x)/.2,0,1)
    vent=( .95*np.clip((x-.28)/.62,0,1) + .28*np.clip(-n[:,2],0,1)+.40*np.clip(n[:,0],-.3,1) -.55*np.clip((z-1.20)/.20,0,1)*np.clip(1.06-x,0,1)*2.2 -.18*np.abs(y)/.6)
    tl=np.clip((-.1-x)/.4,0,1) if P['tail']=='east' else np.clip((-.1-x)/.3,0,1)
    vent=vent-1.2*np.clip(.15-n[:,0],0,1)*(z>1.0)+.50*np.clip((x-.06)/.75+.12*noise(x*5,y*5,z*5),0,1)*np.clip((.98-z)/.25,0,1)*np.clip(1-tl_,0,1)
    vent=vent+tl*(.55*np.clip((.16-z)/.16,0,1))
    vent=vent+.20*fbm(x*3.2,y*3.2,z*3.2,4)+.16*noise(x*17,y*17,z*17)
    k=1/(1+np.exp(-(vent-.56)/.15))
    k=k*(1-.85*np.exp(-np.maximum(arm,0)/.016))
    dark=np.array([.300,.335,.275]); light=np.array([.84,.69,.51])
    col=dark+(light-dark)*k[:,None]
    sp=crease(noise(x*9+5,y*9,z*9),.18)*.16+.20*np.clip(fbm(x*6,y*6,z*6+9,3),-.5,.8); col=col*(1-sp[:,None]*(.9-.45*k[:,None]))
    col=col*(1-np.clip(-dx/.016,0,1)[:,None]*.38)                         # dirt and shade in the folds
    col=col*(1-.42*np.exp(-((arm-.045)/.038)**2)*(z<.95))[:,None]          # the shade beside the arm: it stands out from the belly
    lips=np.exp(-((np.abs(z-(zc-gape*.5))-gape*.5)/.030)**2)*(corner>.05)*(x>.55); col=col*(1-.16*lips[:,None])
    deep=field((x,y,z),P,nomouth=True)                                     # how far inside the flesh, as if the mouth were shut
    w=np.clip((-deep-.014)/.030,0,1)*(x>.45)*(np.abs(z-(zc-gape*.5))<gape*.5+.07)
    flesh=np.array([.34,.135,.115])*(1-.80*np.clip((-deep-.03)/.13,0,1))[:,None]
    col=col*(1-w[:,None])+flesh*w[:,None]
    col[inm]=np.array([.060,.030,.028])
    if P.get('tongue'):
        w=tongue((x,y,z),P)<.006
        col[w]=np.array([.50,.22,.20])
    if P['slump']:                                                            # the mass sinks: asleep a little, dead wholly, the head forward and aside
        a=P['slump']; X,Y,Z=v2.T; t=np.clip(Z/1.5,0,1); fr=1/(1+np.exp(-(X+.15)/.26))
        q=np.clip(Z/.52,0,1); q=q*q*(3-2*q);                                    # the belly gives way, the head keeps its shape and comes down
        Z2=Z*(1-.06*a)-a*.17*q*fr; X2=X+a*.07*q*fr*(0 if P.get('back') else 1); Y2=Y*(1+a*.10*np.sin(np.pi*np.clip(Z/1.0,0,1))*fr)
        if not P.get('back'):                                                 # asleep: the head nods forward
            q=np.clip((Z-.55)/.6,0,1); q=q*q*(3-2*q)*fr; b=-np.radians(11)*q; px,pz=.35,.50; c,sn=np.cos(b),np.sin(b); X2,Z2=px+(X2-px)*c-(Z2-pz)*sn,pz+(X2-px)*sn+(Z2-pz)*c
        if P.get('back'):                                                     # dead: he lies back on his own bulk, the head aside
            q=np.clip((Z2-.25)/.75,0,1); q=q*q*(3-2*q)*fr
            b=np.radians(P['back'])*q; px,pz=.20,.30; c,sn=np.cos(b),np.sin(b); X3=px+(X2-px)*c-(Z2-pz)*sn; Z3=pz+(X2-px)*sn+(Z2-pz)*c; X2=np.where(q>0,X3,X2); Z2=np.where(q>0,Z3,Z2)
            b=np.radians(P['loll'])*q; c,sn=np.cos(b),np.sin(b); Y3=Y2*c-(Z2-.35)*sn; Z3=.35+Y2*sn+(Z2-.35)*c; Y2,Z2=np.where(q>0,Y3,Y2),np.where(q>0,Z3,Z2)
        if P['tail']!='east':
            tl=1/(1+np.exp(-(np.abs(Y)-.60)/.035))*(Y<0)/(1+np.exp((np.sqrt(bb)-rad*1.25)/.03)); X2=X2+(X-X2)*tl; Y2=Y2+(Y-Y2)*tl; Z2=Z2+(Z-Z2)*tl
        v2=np.stack([X2,Y2,Z2],1)
    return v2.astype(F),f.astype(np.int32),np.clip(col,0,1).astype(F)
if __name__=='__main__':
    pose=json.loads(sys.argv[1]); h=float(sys.argv[3]) if len(sys.argv)>3 else .0075
    v,f,c=build(pose,h); np.savez(sys.argv[2],v=v,f=f,c=c,pose=json.dumps(pose)); print(len(v),len(f))
