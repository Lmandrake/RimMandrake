"""Loads the planet of the sitting (save dec29b + the sitting's edits) -> world.pkl"""
import sys, os, json, re, pickle, struct
REPO=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../../..'))
sys.path.insert(0, REPO+'/src/RimMandrake/Utils')
import worldmap as wm, worldgeom, glob
SAVE=glob.glob('/mnt/c/Users/*/AppData/LocalLow/Ludeon*/RimWorld*/Saves/dec29b.rws')[0]
g=wm.WorldGrid(SAVE); o=wm.WorldObjects(SAVE); geo=worldgeom.Geometry(g.tiles)
print(sorted(set(re.findall(r'<(tile\w+?)(?:Deflate)?>',g.text))))
biome=[g.biome_by_hash.get(h,'?%d'%h) for h in g.arrays['tileBiome']]
hil=list(g.arrays['tileHilliness']); 
W=dict(biome=biome,hil=hil,vec=geo.vec,lat=geo.lat,lon=geo.lon,nb=geo.nb,settlements=o.settlements(),landmarks=o.landmarks(),
  temp=[wm.DECODE['tileTemperature'][0](x) for x in g.arrays['tileTemperature']], elev=[wm.DECODE['tileElevation'][0](x) for x in g.arrays['tileElevation']])
i=g.text.find('<tileRiver'); print(g.text[i:i+300].replace('\n',' '))
def arr(name,fmt,n):
    raw=g._read_array(name); 
    if raw is None: print('none',name); return []
    return list(struct.unpack('<%d%s'%(len(raw)//n,fmt),raw))
W['raw']={}
for nm,f,n in [('tileRoadOrigins','i',4),('tileRoadAdjacency','B',1),('tileRoadDef','H',2),('tileRiverOrigins','i',4),('tileRiverAdjacency','B',1),('tileRiverDef','H',2)]:
    try: W['raw'][nm]=arr(nm,f,n); print(nm,len(W['raw'][nm]),W['raw'][nm][:5])
    except Exception as e: print(nm,repr(e))
for kind,T in (('River','RiverDef'),('Road','RoadDef')):
    tab=wm.load_hash_table(T)[0]; L=[]
    R=W['raw']
    for a,k,d in zip(R.get('tile%sOrigins'%kind,[]),R.get('tile%sAdjacency'%kind,[]),R.get('tile%sDef'%kind,[])):
        L.append((a,int(geo.nb[a][k]),tab.get(d,'?')))
    W[kind]=L
for l in open(REPO+'/world/map_table/dec29b.jsonl'):
    d=json.loads(l)
    for t,(a,b) in (d.get('tiles') or {}).items() if isinstance(d.get('tiles'),dict) else []:
        t=int(t); p=b.split('|'); W['biome'][t]=p[1]; W['hil'][t]=int(p[3])
        for kind,fi in (('River',9),('Road',10)):
            W[kind]=[x for x in W[kind] if t not in x[:2]]+[(t,int(q.split(':')[0]),q.split(':')[1]) for q in p[fi].split(';') if q]+[x for x in W[kind] if t in x[:2] and any(q.split(':')[0]==str(x[0]+x[1]-t) for q in p[fi].split(';') if q)]
        if not p[12]: W['landmarks']=[x for x in W['landmarks'] if x['tile']!=t]
for kind in('River','Road'): W[kind]=list({tuple(sorted(x[:2])):(min(x[:2]),max(x[:2]),x[2]) for x in W[kind]}.values()); print(kind,len(W[kind]))
pickle.dump(W,open('world.pkl','wb'))
