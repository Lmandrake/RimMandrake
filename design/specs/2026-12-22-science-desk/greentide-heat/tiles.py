import csv,sys,statistics as S
rows=list(csv.DictReader(open(sys.argv[1])))
print("tiles",len(rows))
def q(v):
    v=sorted(v); n=len(v); return [round(v[int(p*(n-1))],1) for p in (0,.1,.5,.9,1)]
day=[r for r in rows if float(r['arc'])<90]
print("dayside(arc<90) n",len(day),"temp q0/10/50/90/100",q([float(r['temp_c']) for r in day]))
for lo,hi in ((0,30),(30,60),(60,90),(90,120),(120,180)):
    t=[float(r['temp_c']) for r in rows if lo<=float(r['arc'])<hi]
    print("arc",lo,hi,"n",len(t),"temp q",q(t) if t else "-")
hot=[r for r in rows if float(r['temp_c'])>=28]
print("tiles >=28C",len(hot))
g=[r for r in rows if 28<=float(r['temp_c'])<=60 and 2200<=float(r['rain_mm'])<=6000 and 0<=float(r['elev_m'])<=1200]
print("tiles in Greentide ranges",len(g))
wet=[r for r in rows if float(r['rain_mm'])>=2200]
print("tiles rain>=2200",len(wet),"their temp q",q([float(r['temp_c']) for r in wet]) if wet else "-")
from collections import Counter
print("biomes on rain>=2200",Counter(r['biome'] for r in wet).most_common(8))
print("biomes on >=28C",Counter(r['biome'] for r in hot).most_common(10))
print("max temp",max(float(r['temp_c']) for r in rows))
for b in ('RM_Greentide','AB_FeraliskInfestedJungle','AB_MycoticJungle'):
    t=[float(r['temp_c']) for r in rows if r['biome']==b]; rr=[float(r['rain_mm']) for r in rows if r['biome']==b]
    if t: print(b,len(t),"temp q",q(t),"rain q",q(rr))
