# the four facings: drawn body and mouth, with the pump's own arm laid back pixel for pixel as the joining stub
from cut import *
import sys
SRC='gen/sheet_2.png'
q=pre(PUMP);p=panels(SRC)
def ss(v,a,b): u=np.clip((v-a)/(b-a),0,1);return u*u*(3-2*u)
def squeeze(a,k,c):          # narrow each row about column c by factor k[row]
    n=a.shape[0];o=np.zeros_like(a);x=np.arange(n)
    for y in range(n):
        if k[y]==1:o[y]=a[y];continue
        xs=c+(x+.5-c)/k[y]-.5
        for i in range(4):o[y,:,i]=np.interp(xs,x,a[y,:,i])
    return o
Y=np.arange(512)[:,None,None].astype(np.float32)
def put(name,d,w):           # w = 1 where the pump's pixels stand
    o=un(d*(1-w)+q*w);o.save(f'pieces/RM_Outlet_{name}.png')
    h=np.broadcast_to(w,(512,512,1))[...,0]>=.9999
    A,B=np.asarray(o),np.asarray(un(q));print(name,o.getbbox(),'stub pixels equal to the pump:',(np.abs(A[h].astype(int)-B[h])<=1).all());return o
P={}
s=warp(p['S'],.955,9.5,0);r=row(s,115);print('S shaft',r);s=squeeze(s,1-(1-71.5/(r[1]-r[0]))*(1-ss(Y[:,0,0],122,142)),256)
P['south']=put('south',s,1-ss(Y,108,122))
n=warp(pre(Image.open('gen/north_2.png')),.97,.5,2)
r=row(n,360);print('N shaft',r);n=squeeze(n,np.where(Y[:,0,0]<290,1,1-(1-71.5/(r[1]-r[0]))*ss(Y[:,0,0],290,352)),(r[0]+r[1])/2)
X=np.arange(512)[None,:,None]                 # only the pump's own front pipe: no drum rim beside it
q0=q;q=np.where((Y<381)&(np.abs(X-255.5)>36),0,q)
P['north']=put('north',n,ss(Y,378,386));q=q0
e=warp(p['E'],.95,13,1.5);t=e.transpose(1,0,2);r=row(t,120);ce=next(x for x in range(120,260) if row(t,x)[1]-row(t,x)[0]>r[1]-r[0]+3);print('E shaft',r,'collar',ce)
e=squeeze(t,np.where(np.arange(512)<ce,71/(r[1]-r[0]),1),(r[0]+r[1])/2).transpose(1,0,2)
P['east']=put('east',e,1-ss(Y.transpose(1,0,2),62,92))
w=P['east'].transpose(0);w.save('pieces/RM_Outlet_west.png');print('west',w.getbbox())
b=Image.new('RGB',(2060,1030),(112,96,78))
sheet=Image.new('RGB',(2060,2060),(112,96,78))
for i,k in enumerate(('south','north','east','west')):
    g=un(warp(pre(Image.open(f'pieces/RM_Outlet_{k}.png')),1,0,0)).resize((1024,1024),3);sheet.paste(g,(i%2*1036,i//2*1036),g)
sheet.save('look.png')
