import csv,sys
rows=list(csv.DictReader(open(sys.argv[1])))
def q(v):
    v=sorted(v); n=len(v); return [round(v[int(p*(n-1))],1) for p in (0,.1,.5,.9,1)]
g=[r for r in rows if r['biome']=='RUT_Greentide']
for k in ('temp_c','rain_mm','elev_m','arc','water','river_flow','swampiness'):
    print(k,q([float(r[k]) for r in g]))
print("rain max all tiles",max(float(r['rain_mm']) for r in rows))
from collections import Counter
print(Counter(r['region'] for r in g).most_common(6))
print("tiles <=36C",sum(float(r['temp_c'])<=36 for r in g),"<=40C",sum(float(r['temp_c'])<=40 for r in g),"of",len(g))
