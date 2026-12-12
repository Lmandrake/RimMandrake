"""Deferred injections remain read-only characterization, including empty and refused reads."""
import sys
try:
    from check_injections import characterize
except ImportError as e:
    print(f'FAIL: characterization missing: {e}')
    sys.exit(1)

class Bridge:
    def __init__(self,empty=False,broken=None):
        self.empty,self.broken,self.calls = empty,broken,[]
    def __call__(self,name,**kw):
        self.calls.append((name,kw))
        if self.broken==name:return {'success':False,'message':'refused'}
        if name=='jawa/running_mods':return {'success':True,'packageIds':['ludeon.rimworld'],'loaded':{'state':'fixture'}}
        if name=='jawa/list_things':return {'success':True,'scanned':42,'isCompleteList':True,'things':[] if self.empty else [{'id':'Wreck1','def':'RM_WindVaporatorWreck'}]}
        if name=='jawa/map_comp_read':return {'success':True,'values':{'Count':0 if self.empty else 3}}
        raise AssertionError('unexpected write or invented API: '+name)

def run():
    cases=0
    for kind in ('ruins','camps'):
        for empty in (False,True):
            b=Bridge(empty)
            r=characterize(b,kind)
            assert r['outcome']=='CHARACTERIZED' and r['acceptance'] is False,r
            assert r['identity']['loaded']=={'state':'fixture'}
            assert r['things']==([] if empty else [{'id':'Wreck1','def':'RM_WindVaporatorWreck'}])
            assert all(n in ('jawa/running_mods','jawa/list_things','jawa/map_comp_read') for n,_ in b.calls)
            cases+=1
        for name in ('jawa/running_mods','jawa/list_things') + (('jawa/map_comp_read',) if kind=='camps' else ()):
            assert characterize(Bridge(broken=name),kind)['outcome']=='UNMEASURED'
            cases+=1
    class Truncated(Bridge):
        def __call__(self,name,**kw):
            r=super().__call__(name,**kw)
            if name=='jawa/list_things':r['isCompleteList']=False
            return r
    assert characterize(Truncated(),'ruins')['outcome']=='UNMEASURED'
    cases+=1
    print(f'injections characterization worst=0 writes or false acceptance; limit=0; cases={cases}')
if __name__=='__main__':run()
