# Extra numbers for the inbox: per-visit tree fall at rung 5, wind load on a sandbag wall, arrow drift chance table.
import math
rho=1.2  # air density kg/m3 [sourced, standard sea-level ~1.2]
# visits per haboob implied by the run's own numbers: 1-(1-0.006)^n = 1/14
n=math.log(1-1/14)/math.log(1-0.006); print(f"visits per haboob implied by 0.006 -> 1 in 14: {n:.1f}")
for per_haboob in (1/120,1/60,0.017):
    p=1-(1-per_haboob)**(1/n); print(f"  per-haboob {per_haboob:.4f} -> per-visit {p:.5f}")
for b,pv in (("rung5 0.08",0.08),("rung6 0.12",0.12)): print(f"  branch per haboob at {b}: {1-(1-pv)**n:.2f}")
# sandbag wall: 1 m high, 0.5 m thick, per metre run; bulk density of sand fill 1600 kg/m3 [guess ~70%]
for w in (24.5,32.7,35.4,45.0):
    q=0.5*rho*w*w; F=q*1.3*1.0; M=1600*0.5*1.0
    tip=F*0.5/(M*9.81*0.25)  # overturning moment / restoring moment about the lee toe
    print(f"  sandbag wall at {w} m/s: q={q:.0f} Pa, F={F:.0f} N per m, overturn ratio={tip:.3f} (fails at 1)")
# arrow drift scales ~R^2 at fixed speed: from computed 15 m values at game 2.5/3.75/5.0 (20.9/28.6/35.4 m/s) 0.095/0.131/0.162 m
base={"gale":0.095,"storm":0.131,"rung6":0.162}
print("arrow: drift m (= chance of a 1-cell miss if read as drift/1 cell, capped 1); cases",3*5)
for R in (10,15,20,30,45):
    print(f"  {R:2d} cells: "+"  ".join(f"{k} {min(1,v*(R/15)**2):.2f}" for k,v in base.items()))
