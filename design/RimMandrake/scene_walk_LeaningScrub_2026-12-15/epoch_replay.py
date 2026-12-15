"""Replay the shape of fire.property's first steps through the shipped SavedFamilyHooks with the selftest's
native fixture: Take (property act, tick T) -> save/reload (Scene._load) -> walk (Scene.run, ticks) -> Take.
Arm A: the judge seals (unheld look). Arm B: the judge start is refused (the card_look / mod OFF hold).
Exit 0: the unheld look seals a 0-tick first epoch and then an epoch that plays the clock, and the held look stops
after the first seal with the clock unmoved. Exit 1: either reading differs. Run from the repo root."""
import sys
sys.path.insert(0,'src/RimMandrake/LeaningScrub');sys.path.insert(0,'src/RimMandrake/Utils');sys.path.insert(0,'src/RimMandrake/rimflow')
import selftest_saved_family_hooks as T, saved_family_hooks as H
def shape(s):
    s._look('jawa/static_call',type='RimMandrake.Property.RM_PropertyEvidenceObservation',method='Take',args='x')
    s._load({},'property_positive',None)              # PropertyPort: save + reload at the same tick
    s.run(until=60,limit=60)                           # the observer's walk
    s._look('jawa/static_call',type='RimMandrake.Property.RM_PropertyEvidenceObservation',method='Take',args='y')
seen={}
for arm,fails in (('A unheld',False),('B held',True)):
    with T.fixture() as (s,h):
        s.judge_fails=fails;err=None
        try:
            with h:shape(s)
        except BaseException as e:err=type(e).__name__+': '+str(e)[:80]
        ticks=[sum(r['tick']-r['tick_from'] for r in rec.get('runs',[])) for rec in h.records]
        print(arm,'| judges',sum(e[0]=='judge' for e in s.events),'| records',[(r['kind'],r['reason']) for r in h.records],'| ticks per epoch',ticks,'| clock',s.tick,'| error',err)
        seen[fails]=(ticks,s.tick,err)
unheld,held=seen[False],seen[True]
ok=unheld[0][:1]==[0] and any(n>0 for n in unheld[0][1:]) and unheld[2] is None and held[0]==[] and held[1]==10 and held[2] is not None
print('MET' if ok else 'UNMET');sys.exit(0 if ok else 1)
