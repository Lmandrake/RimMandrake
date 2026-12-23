import math
# Tetens (Monteith & Unsworth via Wikipedia), kPa; psychrometric constant FAO-56 eq 8 at P=101.3 kPa
es=lambda T:0.61078*math.exp(17.27*T/(T+237.3))
G=0.665e-3*101.3
def tw(T,RH):
    e=RH/100*es(T); lo,hi=-20.0,T
    for _ in range(80):
        m=(lo+hi)/2
        if es(m)-G*(T-m)>e: hi=m
        else: lo=m
    return (lo+hi)/2
def hi_nws(Tc,RH):
    T=Tc*9/5+32
    s=0.5*(T+61+(T-68)*1.2+RH*0.094)
    if (s+T)/2>=80:
        s=-42.379+2.04901523*T+10.14333127*RH-.22475541*T*RH-.00683783*T*T-.05481717*RH*RH+.00122874*T*T*RH+.00085282*T*RH*RH-.00000199*T*T*RH*RH
        if RH>85 and 80<=T<=87: s+=((RH-85)/10)*((87-T)/5)
    return (s-32)*5/9
def dry_equiv(twv,RHref):  # dry-bulb at RHref with the same wet-bulb
    lo,hi=0.0,120.0
    for _ in range(80):
        m=(lo+hi)/2
        if tw(m,RHref)>twv: hi=m
        else: lo=m
    return (lo+hi)/2
print("check tw(20,50)=%.2f (psychrometric chart ~13.7)"%tw(20,50), "tw(35,75)=%.2f"%tw(35,75))
print("Vecellio humid crit Tw 30.55: RH needed at 36/38/40/42 C:",[next(r for r in range(1,101) if tw(T,r)>=30.55) for T in (36,38,40,42)])
print("\nT  RH  Tw  HI  dryEq@30%  dryEq@40%")
for T in (28,31,34,36,40,45.5,50,57.5,64.4):
    for RH in (70,85,95):
        w=tw(T,RH); print(T,RH,round(w,1),round(hi_nws(T,RH),1) if T<=45 else '-',round(dry_equiv(w,30),1),round(dry_equiv(w,40),1))
# game clock (bridge port, testenv_guards.py; constants 6.45e-5 & 0.000375 found as ldc.r4 in Assembly-CSharp.dll)
P=((0,0),(25,25),(50,40),(100,60),(200,80),(400,100),(4000,1000))
def cur(x):
    for (a,b),(c,d) in zip(P,P[1:]):
        if x<=c: return b+(d-b)*(x-a)/(c-a)
def hours(air,safe,target):
    if air<=safe: return None
    per=max(cur(air-safe)*6.45e-5,0.000375); return target/per*60/2500
print("\ngame hours to downed(0.62)/dead(1.0); safe max 36 naked, 46 [guess] clothed")
for air in (36.5,40,46,50,57.5,64.4,76.4,87):
    r=[]
    for s in (36,46):
        d=hours(air,s,0.62); k=hours(air,s,1.0); r.append("safe%d: %s/%s"%(s,'-' if d is None else round(d,1),'-' if k is None else round(k,1)))
    print(air,' | '.join(r))
