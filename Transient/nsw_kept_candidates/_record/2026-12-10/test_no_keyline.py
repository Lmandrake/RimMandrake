"""Test: an east candidate carries no dark edge keyline that the south lacks.
Usage: python3 test_no_keyline.py CANDIDATE SOUTH [ORIGINAL_FOR_IDENTITY]
Fails (exit 1) when the candidate's composited outer ring is darker than the mid ground,
or its mid-alpha edge band is >30 lum darker than the south's."""
import sys
from PIL import Image
import numpy as np
G=np.array([110,120,95.]); GL=0.299*110+0.587*120+0.114*95
def stats(p):
    a=np.array(Image.open(p).convert('RGBA')).astype(float); al=a[:,:,3]
    L=lambda x:0.299*x[...,0]+0.587*x[...,1]+0.114*x[...,2]
    comp=a[:,:,:3]*(al[...,None]/255)+G*(1-al[...,None]/255)
    m=al>8; er=m.copy(); er[1:]&=m[:-1]; er[:-1]&=m[1:]; er[:,1:]&=m[:,:-1]; er[:,:-1]&=m[:,1:]
    ring=L(comp)[m&~er].mean()
    band=(al>=64)&(al<192); bl=L(a[:,:,:3])[band].mean()
    return a,ring,bl
ca,cr,cb=stats(sys.argv[1]); sa,sr,sb=stats(sys.argv[2])
print(f'cand ring {cr:.0f} band {cb:.0f} | south ring {sr:.0f} band {sb:.0f} | ground {GL:.0f}')
ok=cr>=GL and cb>=sb-30
if len(sys.argv)>3:
    oa=np.array(Image.open(sys.argv[3]).convert('RGBA')).astype(float)
    same_alpha=(oa[:,:,3]==ca[:,:,3]).all()
    core=oa[:,:,3]>128
    for _ in range(3):
        c=core.copy(); c[1:]&=core[:-1]; c[:-1]&=core[1:]; c[:,1:]&=core[:,:-1]; c[:,:-1]&=core[:,1:]; core=c
    core_same=(oa[core]==ca[core]).all()
    print('alpha identical',same_alpha,'deep interior identical',core_same)
    ok=ok and same_alpha and core_same
print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
