import cv2,numpy as np,shutil,os
O='../'; os.makedirs(O+'img',exist_ok=True); W,H=2400,1456; K=W/1900
S={'fever':'../shots/feverwood_clean2.png','red':'../shots/red_river_1.png'}
def sv(n,a): cv2.imwrite(f'{O}img/{n}.jpg',a,[cv2.IMWRITE_JPEG_QUALITY,92])
R=lambda a:cv2.resize(a,(W,H),interpolation=cv2.INTER_AREA if a.shape[1]>W else cv2.INTER_CUBIC)
for s,p in S.items():
    shot=R(cv2.imread(p)); sv(f'today_{s}',shot)
    mk=R(cv2.imread(f'marks_{s}.png',-1)).astype(np.float32)
    for l in('sat','relief','lowsun','ink'):
        f=f'paint2/{l}_{s}.png'
        if l=='relief' and s=='fever': f='paint2/relief_fever_b.png'
        a=R(cv2.imread(f)).astype(np.float32); m=mk[...,3:]/255; a=a*(1-m)+mk[...,:3]*m
        x1,y1,y0,x0=int(406*K),int(966*K),int(936*K),int(270*K); e=int(1120*K); a[y1:e,:x1]=shot[y1:e,:x1]; a[y0:y1,x0:x1]=shot[y0:y1,x0:x1]
        sv(f'paint_{l}_{s}',np.clip(a,0,255).astype(np.uint8))
    for l in('sat','lowsun'): sv(f'real_{l}_{s}',R(cv2.imread(f'out_{l}_{s}.png')))
