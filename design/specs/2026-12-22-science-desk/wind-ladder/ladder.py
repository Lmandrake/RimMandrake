import math
MS=[0.0,0.3,5.5,10.8,17.2,24.5,32.7]; G=[0.0,0.1,0.6,1.2,2.0,3.0,4.5]
sl=(G[-1]-G[-2])/(MS[-1]-MS[-2])
def g2ms(g):
    if g>=G[-1]: return MS[-1]+(g-G[-1])/sl
    for i in range(len(G)-1):
        if G[i]<=g<=G[i+1]: return MS[i]+(g-G[i])/(G[i+1]-G[i])*(MS[i+1]-MS[i])
rho=1.2
pts=[("gale lo",2.0),("gale mid",2.5),("storm lo",3.0),("storm mid",3.75),("Stillsand peak",3.84),("rung6 lo",4.5),("HaboobSpeed",5.0)]
print("== wind speeds"); [print(f"{n:15s} game {g:.2f} = {g2ms(g):.1f} m/s") for n,g in pts]
# walker: Pugh 1971: 75 kg at 1.25 m/s, VO2 0.8 -> 3.1 L/min at 18.5 m/s headwind; extra VO2 ~ c*(W+v)^2*v
c=(3.1-0.8)/((18.5+1.25)**2*1.25)
def P(v,W): return 0.3+0.32*v*v + c*(W+v)**2*v   # 0.3+0.32v^2 = 0.8 at 1.25 [guess fit]
def speed(W,Pcap):
    lo,hi=0.0,3.0
    if P(1e-3,W)>Pcap: return 0.0
    for _ in range(60):
        m=(lo+hi)/2
        (lo,hi)=(m,hi) if P(m,W)<=Pcap else (lo,m)
    return lo
print("== walking dead against the wind: time factor (v0/v), v0 = 1.25 m/s still-air pace")
for Pcap in (1.6,2.4):
    print(" sustained VO2 cap",Pcap,"L/min")
    for n,g in pts:
        W=g2ms(g); v=speed(W,Pcap); v0=speed(0,Pcap); v0=min(v0,1.25) if False else 1.25
        print(f"   {n:15s} {W:5.1f} m/s  v={v:.2f}  factor={'inf' if v==0 else round(1.25/v,2)}")
print("== drag force on a walker, Cd 1.15 (1.0-1.3 sourced), A 0.55 m2 [guess], 70 kg")
for n,g in pts:
    W=g2ms(g); F=0.5*rho*1.15*0.55*W*W; print(f"   {n:15s} {W:5.1f} m/s F={F:4.0f} N  F/weight={F/(70*9.81):.2f} lean={math.degrees(math.atan(F/(70*9.81))):.0f} deg")
# projectile crosswind drift: lag rule drift = W*(t - R/V0); integrate 1D drag
def drift(m,d,Cd,V0,R,W):
    A=math.pi*d*d/4; k=0.5*rho*Cd*A/m; x=0;v=V0;t=0;dt=1e-5
    while x<R: v-=k*v*v*dt; x+=v*dt; t+=dt
    return W*(t-R/V0), t
print("== crosswind drift at 15 m (1 cell = 1 m), lag rule")
proj=[("rifle 7.62 9.5g 840m/s Cd.30",0.0095,0.00762,0.30,840),("pistol 9mm 8g 360m/s Cd.25",0.008,0.009,0.25,360),
      ("arrow 25g 8mm 60m/s Cd~2 [guess]",0.025,0.008,2.0,60),("bolt/javelin-ish 60g 10mm 40m/s Cd~2 [guess]",0.06,0.010,2.0,40)]
for n,m,d,Cd,V0 in proj:
    out=[]
    for gn,g in [("gale",2.5),("storm",3.75),("rung6",5.0)]:
        W=g2ms(g); dr,t=drift(m,d,Cd,V0,15,W); out.append(f"{gn} {dr*100:.1f} cm")
    print(f"   {n:42s} "+"; ".join(out))
# a thrown grenade: crosswind push on a slow sphere (not lag rule; it has no fins): lateral accel = 0.5 rho Cd A W^2/m over flight time
for gn,g in [("gale",2.5),("storm",3.75),("rung6",5.0)]:
    W=g2ms(g); A=math.pi*0.06**2/4; a=0.5*rho*0.47*A*W*W/0.4; t=15/14.0
    print(f"   grenade 0.4kg 6cm 14m/s over 15 m, {gn}: ~{0.5*a*t*t*100:.0f} cm (upper bound, no relaxation)")
print("== arrow drift vs range (25 g, 8 mm, 60 m/s, Cd 2 [guess]) and the factor a natural haboob needs to reach rung 6")
for R in (15,30,45):
    print("  ",R,"m:", "; ".join(f"{gn} {drift(0.025,0.008,2.0,60,R,g2ms(g))[0]*100:.0f} cm" for gn,g in [("gale",2.5),("storm",3.75),("rung6",5.0)]))
print("   Benjamin u ~ sqrt(dT*h): to lift the model's top peak 29.1 m/s to rung 6's floor 32.7 needs dT*h x", round((32.7/29.1)**2,2), "; to 35.4 x", round((35.4/29.1)**2,2))
print("   Wikipedia top 100 km/h =",round(100/3.6,1),"m/s = game", round(G[5]+(100/3.6-MS[5])*(G[6]-G[5])/(MS[6]-MS[5]),2))
