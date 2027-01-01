#!/usr/bin/env python3
"""full.py mesh|jobs : all poses of the Hutt at full fineness"""
import json,sys,os,subprocess
if '-h' in sys.argv or '--help' in sys.argv: sys.exit(print(__doc__))
H=float(os.environ.get('CELL','.006')); SIZE=int(os.environ.get('SIZE','1024')); SAM=int(os.environ.get('SAM','160'))
shut=dict(lidU=0,lidL=0,frown=.1)
sleep=dict(shut,slump=.95,doze=1); dead=dict(shut,slump=1.35,back=14,loll=15,open=.85,limp=1)
BODY=dict(rest={},sleep=sleep,dead=dead,dried=dict(shut,slump=1.6,back=10,loll=8,open=1.,dry=1.9,limp=1))
MOUTH=dict(open=dict(open=.75),wide=dict(open=.3,wide=1.),angry=dict(smile=-.45,open=.28),smile=dict(smile=.85),afraid=dict(smile=-.25,open=.5),pained=dict(smile=-.6,open=.45))
BROW=dict(angry=dict(frown=1.,lidU=.24,lidL=.38),afraid=dict(frown=-.25,brow=.45,lidU=.56,lidL=.58),tired=dict(frown=0.,lidU=-.08,lidL=.44),pained=dict(frown=.9,lidU=.10,lidL=.20),smile=dict(frown=.1,lidU=.18,lidL=.26))
LID=dict(shut=dict(shut,frown=.35),pinch=dict(shut,frown=1.))
EYE=dict(open=('rest',0,0),l=('rest',-24,0),r=('rest',24,0),u=('rest',0,13),d=('rest',0,-13),angry=('b_angry',0,0),half=('b_tired',0,-6),wide=('b_afraid',0,0),wl=('b_afraid',-24,0),wr=('b_afraid',24,0),pained=('b_pained',0,0),smile=('b_smile',0,0),sl=('b_smile',-24,0),sr=('b_smile',24,0))
IRIS=dict(amber=(.95,.50,.05),orange=(.93,.27,.02))
P={**BODY,**{'m_'+k:v for k,v in MOUTH.items()},**{'b_'+k:v for k,v in BROW.items()},**{'l_'+k:v for k,v in LID.items()}}
if __name__=='__main__':
    only=sys.argv[2].split(',') if len(sys.argv)>2 else list(P)
    poses=[k for k in only if k!='eyes']
    if sys.argv[1]=='mesh':
        os.makedirs('m',exist_ok=True)
        for k in poses:
            for t,tail in (('e','east'),('s','fore'))+((('n','curl'),) if k in BODY else ()):
                subprocess.run([sys.executable,'hutt_mesh.py',json.dumps(dict(P[k],tail=tail,**(dict(noface=1) if t=='n' else {}))),f'm/{k}_{t}.npz',str(H)],check=True,stdout=subprocess.DEVNULL)
            print(k,flush=True)
    else:
        J=[]; os.makedirs('f',exist_ok=True)
        ir=IRIS['orange']
        for k in poses:
            eyes=k not in('sleep','dead','dried') and not k.startswith('l_')
            for v in ('east','south')+(('north',) if k in BODY else ()):
                J.append(dict(mesh=f"m/{k}_{v[0]}.npz",view=v,out=f'f/{k}_{v}.png',size=SIZE,samples=SAM,eyes=eyes and v!='north',iris=ir,dried=k=='dried'))
        if len(sys.argv)<3 or 'eyes' in only:
            for c,i in IRIS.items():
                for f,(m,a,b) in EYE.items():
                    for v in('east','south'): J.append(dict(mesh=f"m/{m}_{v[0]}.npz",view=v,out=f'f/eye_{c}_{f}_{v}.png',size=SIZE,samples=64,only='eyes',iris=i,look=(a,b)))
        json.dump(J,open('jf.json','w')); print(len(J))
