#!/usr/bin/env python3
"""install.py <StarWarsRaces dir> [<Faces dir>] : the renders of f/ made pictures of the game, and the numbers that the defs need (numbers.json)."""
import cv2,numpy as np,sys,os,json,math
if '-h' in sys.argv or '--help' in sys.argv: sys.exit(print(__doc__))
from scipy import ndimage as nd
import full
CAN=3.0; N=1024
VIEW=dict(east=(-90,12,(-.03,0,.72)),south=(0,12,(0,-.18,.72)),north=(180,13,(0,-.18,.70)))
def L(f):
    i=cv2.imread('f/'+f+'.png',-1).astype(np.float32)/65535; return i
def proj(p,v):
    az,pi,c=VIEW[v]; a,t=math.radians(az),math.radians(pi); q=np.array(p,float)-np.array(c)
    d=np.array([math.cos(a)*math.cos(t),math.sin(a)*math.cos(t),math.sin(t)]); r=np.array([-math.sin(a),math.cos(a),0]); u=np.cross(d,r)
    return float(q@r),float(q@u)
def save(path,i):
    """colour carried past the edge, so that no dark or pale rim is drawn when the game makes it smaller"""
    a=i[...,3]; c=i[...,:3]; w=(a>.35); 
    if not w.any(): cv2.imwrite(path,np.zeros(i.shape,np.uint8)); return
    k=nd.distance_transform_edt(~w,return_distances=False,return_indices=True); c=c[k[0],k[1]]
    out=np.dstack([c,a]); cv2.imwrite(path,(out*255+.5).clip(0,255).astype(np.uint8),[cv2.IMWRITE_PNG_COMPRESSION,9])
def eyes_only(c,f,v): return L(f'eye_{c}_{f}_{v}')
def tidy(m,n): 
    l,k=nd.label(m); 
    if k==0: return m
    s=nd.sum(m,l,range(1,k+1)); return np.isin(l,[j+1 for j in range(k) if s[j]>=n])
def main():
    T=sys.argv[1]+'/Textures/RimMandrakeSW/Hutt'; os.makedirs(T,exist_ok=True); num={}
    for k,n in (('rest','Hutt'),('sleep','HuttAsleep'),('dead','HuttDead'),('dried','HuttDried')):
        for v in VIEW:
            i=L(f'{k}_{v}')
            if k=='dried':                                                    # old leather: one brown, deep in the folds
                g=i[...,:3].mean(2); g=np.clip((g-.10)/.62,0,1)**1.25; lo=np.array([.055,.075,.10]); hi=np.array([.36,.47,.58]); i=np.dstack([lo+(hi-lo)*g[...,None],i[...,3]]).astype(np.float32)
            save(f'{T}/{n}_{v}.png',i)
    for v in VIEW: save(f'{T}/HuttEyes_{v}.png',eyes_only('amber','open',v) if v!='north' else np.zeros((64,64,4),np.float32))
    import hutt_sdf as S
    P=dict(south=((.45,0,0),(0,-.30)),north=((.45,0,0),(0,-.30)),east=((.30,0,0),(0,-.36)))
    for v in VIEW:
        q,t=P[v]; x,y=proj(q,v); off=(t[0]-x,t[1]-y); fc=proj((.98,0 if v!='east' else -.25,1.12),v)
        a=(L(f'rest_{v}')[...,3]>.5); ys,xs=np.nonzero(a); R=[]
        # the picture as a row of upright strips: near enough for a click
        step=max(1,(xs.max()-xs.min()+1)//7)
        for x0 in range(xs.min(),xs.max(),step):
            col=a[:,x0:x0+step]; r=np.nonzero(col.sum(1)>step*.45)[0]
            if len(r): R.append((round((x0/N-.5)*CAN+off[0],3),round((.5-(r.max()+1)/N)*CAN+off[1],3),round(step/N*CAN,3),round((r.max()+1-r.min())/N*CAN,3)))
        num[v]=dict(off=[round(o,3) for o in off],face=[round(f,3) for f in fc],hold=R)
        num[v]['eyes']={s:[round(c,3) for c in proj(tuple(c0+.11*n0 for c0,n0 in zip(c_,n_)),v)] for s,c_,n_,_,_ in S.eyes(S.REST)}
    json.dump(num,open('numbers.json','w'),indent=1); print(json.dumps(num))
    if len(sys.argv)<3: return
    F=sys.argv[2]+'/Textures/RM_Faces/People/Hutt'; out={}
    for f in os.listdir(F) if os.path.isdir(F) else (): os.remove(F+'/'+f)
    os.makedirs(F,exist_ok=True)
    def patch(part,frames,v,cut,thr=.030,grow=5):
        """frames: name -> render. One frame for all: the box of the union; each picture holds only what differs from the face at rest."""
        b=L('rest_'+v); M={}
        for n,r in frames.items():
            i=L(r); d=np.abs(i[...,:3]*i[...,3:]-b[...,:3]*b[...,3:]).max(2)+np.abs(i[...,3]-b[...,3]); d=nd.gaussian_filter(d,1.2)
            m=tidy(d>thr,60)&cut; m=nd.binary_dilation(m,iterations=grow)&cut; m=nd.binary_fill_holes(m); M[n]=(i,m)
        u=np.any([m for _,m in M.values()],0); ys,xs=np.nonzero(u); x0,x1,y0,y1=xs.min()-2,xs.max()+3,ys.min()-2,ys.max()+3; x0,y0=max(x0,0),max(y0,0); x1,y1=min(x1,N),min(y1,N)
        for n,(i,m) in M.items():
            o=i.copy(); more=np.clip(b[...,3]-i[...,3],0,1)                     # where the face at rest stands out farther (a profile with the mouth moved): the colours of the moved face next to it, blurred and carried out to that edge. Never black: black drew a beak before the lips.
            w=nd.binary_erosion(i[...,3]>.95,iterations=3).astype(np.float32); g=lambda z:nd.gaussian_filter(z,9); k=np.dstack([g(i[...,c]*w) for c in range(3)])/np.maximum(g(w),1e-5)[...,None]
            k*=(1-.55*np.clip(nd.distance_transform_edt(i[...,3]<.5)/16,0,1))[...,None] if n in('open','wide') else 1     # deep in the gap between two open lips it is dark
            s=i[...,3]+more; o[...,:3]=(i[...,:3]*i[...,3:]+k*more[...,None])/np.maximum(s,1e-4)[...,None]; o[...,3]=s*m; save(f'{F}/{part}_{n}_{v}.png',o[y0:y1,x0:x1])
        out[part+'_'+v]=[round((x0+x1)/2/N,5),round((y0+y1)/2/N,5),round((x1-x0)/N,5),round((y1-y0)/N,5)]
    Y,X=np.mgrid[0:N,0:N]
    def px(p,v): x,y=proj(p,v); return (x/CAN+.5)*N,(.5-y/CAN)*N
    for v in('south','east'):
        ey={s:px(tuple(c),v) for s,c,_,_,_ in S.eyes(S.REST)}; my=px((1.07,0,1.06),v)[1]; mx=px((1.0,0,1.06),v)[0]
        up=Y<my-6; down=(Y>ey[1][1]+28)                                          # brows and eyes above, mouth and throat below; they share a strip of cheek that stays still
        patch('brow',{k:'b_'+k+'_'+v for k in full.BROW},v,Y<my-30)
        patch('jaw',{k:'m_'+k+'_'+v for k in full.MOUTH},v,down)
        for s,nm in ((-1,'R'),(1,'L')):
            if v=='east' and s==1: continue
            near=(np.abs(X-ey[s][0])<(70 if v=='south' else 80))&(np.abs(Y-ey[s][1])<70)
            patch('lid'+nm,dict(shut='l_shut_'+v,pained='l_pinch_'+v),v,near)
            for c in full.IRIS:
                I={f:eyes_only(c,f,v) for f in full.EYE}; u=np.any([(i[...,3]>.25)&near for i in I.values()],0); ys,xs=np.nonzero(u); x0,x1,y0,y1=xs.min()-2,xs.max()+3,ys.min()-2,ys.max()+3
                for f,i in I.items(): o=i.copy(); o[...,3]*=near; save(f'{F}/eye{nm}_{c}_{f}_{v}.png',o[y0:y1,x0:x1])
                out[f'eye{nm}_{c}_{v}']=[round((x0+x1)/2/N,5),round((y0+y1)/2/N,5),round((x1-x0)/N,5),round((y1-y0)/N,5)]
            # an eye he lost: the lids grown shut over a hollow, with the scar across it
            i=L('l_pinch_'+v).copy(); ex,eyy=ey[s]; r=((X-ex)/40)**2+((Y-eyy)/26)**2; i[...,:3]*=(1-.42*np.exp(-r))[...,None]
            t=(Y-eyy)*.95+(X-ex)*.30; w=(X-ex)*.95-(Y-eyy)*.30; sc=np.exp(-((w+5*np.sin(t/9))/3.2)**2)*(np.abs(t)<46); i[...,:3]=i[...,:3]*(1-.45*sc[...,None])+.30*sc[...,None]*i[...,:3].max()
            m=(((X-ex)/62)**2+((Y-eyy)/54)**2)<1; i[...,3]*=m; ys,xs=np.nonzero(m); x0,x1,y0,y1=xs.min()-2,xs.max()+3,ys.min()-2,ys.max()+3; save(f'{F}/lost_eye{nm}_gone_{v}.png',i[y0:y1,x0:x1])
            out[f'lost{nm}_{v}']=[round((x0+x1)/2/N,5),round((y0+y1)/2/N,5),round((x1-x0)/N,5),round((y1-y0)/N,5)]
    json.dump(out,open('parts.json','w'),indent=1); print(len(os.listdir(F)),'pictures of the face')
main()
