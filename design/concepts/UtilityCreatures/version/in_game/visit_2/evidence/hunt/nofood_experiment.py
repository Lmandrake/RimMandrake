import sys, json, os
sys.path.insert(0, os.path.join("src","RimMandrake","UtilityCreatures")); sys.path.insert(0, os.path.join("src","RimMandrake","Utils"))
import validation as V
from rimbridge_client import RimBridge, resolve_endpoint
NOFOOD = os.environ.get("NOFOOD", "1") == "1"
h,p,t=resolve_endpoint()
out={}
with RimBridge(h,p,t) as b:
    mi=V._call(b,"jawa/map_info"); out["map"]={k:mi.get(k) for k in ("mapBiome","size","mapSize","width","height") if k in mi}
    digs=[x for x in V._call(b,"jawa/list_pawns",limit=200).get("pawns") or [] if x.get("def")=="RM_UtilityDigger" and x.get("isPlayer")]
    d=digs[0]; sid=d["id"]; nid=int(sid.replace("RM_UtilityDigger","")); out["dig"]=sid
    V.CAST_NIDS.add(str(nid)) if hasattr(V.CAST_NIDS,"add") else None
    st=V._state(b,nid); out["before"]=st
    for need in ("Food","Rest","RM_Thirst"): V._call(b,"jawa/pawn_need",pawn=sid,action="need",need=need,level=1.0)
    if NOFOOD:
        w=int(mi.get("sizeX") or mi.get("width") or 250); hgt=int(mi.get("sizeZ") or mi.get("height") or 250)
        out["paint"]=json.dumps(V._call(b,"jawa/set_terrain_batch",ops="Soil:0,0,%d,%d"%(w,hgt)))[:300]
    x,z=map(int,st["pos"].split(","))
    # a fresh soil cell 3 east of the digger
    out["drag"]=V._drag(b,nid,x+3,z,x+4,z)
    V._advance(b,250)
    V._call(b,"jawa/pawn_need",pawn=sid,action="need",need="Food",level=0.0)
    V._advance(b,600)
    out["after"]=V._state(b,nid)
print(json.dumps(out,default=str)[:3000])
