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
for arm,fails in (('A unheld',False),('B held',True)):
    with T.fixture() as (s,h):
        s.judge_fails=fails;err=None
        blocked = False
        try:
            with h:shape(s)
        except Exception as e:
            err = type(e).__name__ + ': ' + str(e)[:80]
            # The first seal propagates the fixture refusal. The next load must hit its latch.
            if fails and isinstance(e, ValueError) and h.blocked is e:
                try:
                    s._load({}, 'property_positive', None)
                except H.HookBlocked as refusal:
                    blocked = refusal.__cause__ is e
        judges = sum(event[0] == 'judge' for event in s.events)
        ticks=[sum(r['tick']-r['tick_from'] for r in rec.get('runs',[])) for rec in h.records]
        print(arm,'| judges',judges,'| records',[(r['kind'],r['reason']) for r in h.records],'| ticks per epoch',ticks,'| clock',s.tick,'| error',err)
        if fails:
            held_ok = blocked and judges == 1 and not ticks and s.tick == 10
        else:
            unheld_ok = err is None and ticks[:1] == [0] and any(n > 0 for n in ticks[1:])
ok = unheld_ok and held_ok
print('MET' if ok else 'UNMET');sys.exit(0 if ok else 1)
