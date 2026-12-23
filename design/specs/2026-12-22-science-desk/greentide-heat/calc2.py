import math,csv,os
exec(open(__import__("os").path.join(__import__("os").path.dirname(__file__) or ".","calc.py")).read().split('print("check')[0])
print("offset = dry T at reference RH with the same wet-bulb, minus T (fog RH 85)")
for T in (28,34,35.5,40,45.5,50,57.5,64.4):
    w=tw(T,85); print(T,"Tw",round(w,1)," off@RHref30 %.1f @35 %.1f @40 %.1f"%tuple(dry_equiv(w,r)-T for r in (30,35,40)))
print("\ncanopy: air -4.1 (De Frenne max) or -1.7 (mean), same vapour pressure (RH capped at 100): Tw change")
for T in (34,45.5,57.5):
    e=0.85*es(T); Tc=T-4.1
    w0=tw(T,85); w1=tw(Tc,min(100,100*e/es(Tc))); w2=tw(Tc,100)
    print(T,"open Tw %.1f  canopy same-e Tw %.1f (RH %.0f)  canopy saturated Tw %.1f"%(w0,w1,min(100,100*e/es(Tc)),w2))
r=[x for x in csv.DictReader(open(os.path.expanduser('~/ClaudeWork/rimmandrake-wind/repo/world/ASHKARR_WORLDMAP_tiles.csv'))) if x['biome']=='RUT_Greentide']
print("\nGreentide tiles >60C:",sum(float(x['temp_c'])>60 for x in r),"of",len(r))
print("\nphysics canopyRelief r = (felt open - felt canopy)/felt offset; felt = dry T at 40% RH with the same Tw")
for T in (34,45.5,57.5):
    e=0.85*es(T); fo=dry_equiv(tw(T,85),40); off=fo-T
    for d in (4.1,1.7):
        Tc=T-d; fc=dry_equiv(tw(Tc,min(100,100*e/es(Tc))),40)
        print(T,"cool %.1f: felt open %.1f canopy %.1f relief %.1f C share %.2f"%(d,fo,fc,fo-fc,(fo-fc)/off))
