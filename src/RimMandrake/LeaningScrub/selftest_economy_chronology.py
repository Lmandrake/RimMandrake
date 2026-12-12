#!/usr/bin/env python3
"""Real economy observer accepts production then consumption, refuses impossible order/counts."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"Utils"))
import validation as V

def main():
    before={'tick':1,'objects':[]};after={'tick':2,'objects':[]}
    produce={'kind':'produce','id':'new','count':1};consume={'kind':'consume','id':'new','count':1}
    cases=[('new item eaten in window',before,after,[produce,consume],False),
           ('consumed before creation',before,after,[consume,produce],True),
           ('consumed twice',before,after,[produce,consume,consume],True),
           ('insufficient production',before,after,[dict(produce,count=0),consume],True)]
    row={'id':'held','def':'RM_VisslerArm','count':2,'owner':None,'due':None,'fraction':None,'fields':['stackCount']}
    cases += [('existing stack consumed',{'tick':1,'objects':[row]},after,[dict(consume,id='held',count=2)],False),
              ('existing stack overconsumed',{'tick':1,'objects':[row]},after,[dict(consume,id='held',count=3)],True)]
    bad=[]
    for name,b,a,events,red in cases:
        faults=V._economy_offences(b,a,events)
        if bool(faults)!=red:bad.append((name,faults))
    print('economy chronology worst=%d wrong outcomes; limit=0; cases=%d'%(len(bad),len(cases)))
    for b in bad:print('FAIL',b)
    return int(bool(bad))
if __name__=='__main__':raise SystemExit(main())
