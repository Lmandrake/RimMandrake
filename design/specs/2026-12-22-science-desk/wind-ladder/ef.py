# EF damage-indicator triples (lower bound, expected, upper bound; mph, 3-s gust) from Wikipedia "Enhanced Fujita scale".
# ASSUMPTION: failure speed is lognormal, median = expected, lower bound = 10th percentile.
import math
from statistics import NormalDist
N=NormalDist()
mph=0.44704
DOD={"softwood uprooted":(73,87,113),"hardwood uprooted":(76,91,118),"large branches broken (hard)":(61,74,88),
     "small limbs broken":(48,60,72),"barn: threshold of visible damage":(53,62,78),"barn: roof panels lost":(61,74,91),
     "barn: doors collapse":(68,83,102),"barn: walls collapse":(81,97,119)}
speeds=[("gale 2.5",20.9),("storm 3.0",24.5),("Pyrelands peak 3.60",27.9),("Stillsand peak 3.84",29.1),("rung6 floor 4.5",32.7),("HaboobSpeed 5.0",35.4)]
print("P(the damage happens) at a peak gust; cases read:",len(DOD)*len(speeds))
print(f"{'':36s}"+"".join(f"{n:>21s}" for n,_ in speeds))
for k,(lo,ex,hi) in DOD.items():
    mu=math.log(ex*mph); s=(mu-math.log(lo*mph))/1.2816
    print(f"{k:36s}"+"".join(f"{N.cdf((math.log(w)-mu)/s):21.3f}" for _,w in speeds))
