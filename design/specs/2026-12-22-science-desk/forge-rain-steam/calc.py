import math
def es(T): return 0.6108*math.exp(17.27*T/(T+237.3))   # FAO56 eq 11, kPa
def delta(T): return 4098*es(T)/(T+237.3)**2           # FAO56 eq 13
P=101.3*((293-0.0065*1446)/293)**5.26                  # FAO56 eq 7, median Forge elev 1446 m
gam=0.000665*P                                          # FAO56 eq 8
lam=2.45
print("P kPa %.1f gamma %.4f"%(P,gam))
# wet bulb by FAO psychrometer eq: ea = es(Tw) - 0.000662*P*(T-Tw)
def wetbulb(T,RH):
    ea=RH*es(T); lo,hi=-20,T
    for _ in range(60):
        m=(lo+hi)/2
        if es(m)-0.000662*P*(T-m) > ea: hi=m
        else: lo=m
    return m
print("wet-bulb (C) for outdoor air T and RH:")
for T in (19,45,57,64,71,90):
    print(" T=%d"%T, " ".join("RH%.0f%%:%.1f"%(r*100,wetbulb(T,r)) for r in (0.1,0.3,0.6,0.9,1.0)))
# Penman (Wikipedia form) open water, mm/day
print("Penman open-water E mm/day, Rn MJ/m2/day x U2 m/s, RH")
for T in (57,64,71):
  for RH in (0.2,0.5,0.9):
    row=[]
    for Rn in (10,20):
      for U in (2,5):
        de=es(T)*(1-RH)
        m=delta(T)
        E=(m*Rn+gam*6.43*(1+0.536*U)*de)/(lam*(m+gam))
        row.append("Rn%d U%d:%.0f"%(Rn,U,E))
    print(" T=%d RH=%.0f%% "%(T,RH*100)+" ".join(row))
# energy of 15 mm/day
print("15 mm/day = %.1f MJ/m2/day = %.0f W/m2 mean"%(15/0.408,15/0.408*1e6/86400))
# drop thermal relaxation (Ranz-Marshall), 2 mm drop at 6.5 m/s in air 60C
k=0.029; nu=1.9e-5; Pr=0.7; d=2e-3; v=6.5
Re=v*d/nu; Nu=2+0.6*Re**0.5*Pr**(1/3); h=Nu*k/d
tau=1000*4186*d/(6*h)
print("drop d=2mm Re=%.0f Nu=%.1f h=%.0f W/m2K sensible tau=%.1f s (fall %.0f m); evaporation shortens it"%(Re,Nu,h,tau,tau*v))
# scald game numbers
for amt,iv in ((4,60),(2,90)):
    perh=amt*2500/iv
    print("scald %d/%d ticks: %.0f severity/game-hour; human downed(pain0.8,0.01875/sev)~%.0f sev = %.0f hits = %.0f ticks; lethal 150 = %.0f ticks"%(amt,iv,perh,0.8/0.01875,0.8/0.01875/amt,0.8/0.01875/amt*iv,150/amt*iv))
for b in (20,40): print("short burst %d min = %.0f ticks -> %.0f sev at 2/90"%(b,b/60*2500,b/60*2500/90*2))
print("rain 6-9 h at 2/90: %.0f-%.0f sev if never sheltered"%(6*2500/90*2,9*2500/90*2))
# flood
rel=450000/10; cells=711; area=cells*2
print("release %.0f L; bar13 wet 44 kL on %d cells = %.0f m2 -> mean depth %.1f mm"%(rel,cells,area,44000/area))
d=44000/area
for name,lo,hi in (("fresh tephra 1980",2,5),("1981",4,7),("20 yr",9,25),("FlowWorks gravel 1cm/day",10/24,10/24)):
    print(" %s %.2g-%.2g mm/h: soak %.1f mm in %.1f-%.1f h; = %.1f-%.1f cm/day; per 600-tick step %.2f-%.2f mm"%(name,lo,hi,d,d/hi,d/lo,lo*2.4,hi*2.4,lo*600/2500,hi*600/2500))
# rain on lava: radiative loss of a 1100 C surface vs energy to boil violent rain
sig=5.67e-8
for Ts in (1100,800,400,193):
    print("surface %d C radiates %.0f kW/m2"%(Ts,sig*(Ts+273.15)**4/1e3))
for r in (10,50,100):
    q=r/3600*(4186*(100-60)+2.257e6)   # kg/m2/s * J/kg, drop arrives near 60 C
    print("rain %d mm/h needs %.1f kW/m2 to boil off"%(r,q/1e3))
# steam fog condensate: saturated air cooled from Ta to Tb drops out vapour density difference
def rho_v(T): return es(T)*1e3*0.018/(8.314*(T+273.15))
for Ta,Tb in ((71,57),(90,64),(64,45)):
    dr=rho_v(Ta)-rho_v(Tb)
    print("saturated %d->%d C drops %.3f kg/m3; a 2 m deep front leaves %.2f mm, 10 m leaves %.1f mm"%(Ta,Tb,dr,dr*2,dr*10))
