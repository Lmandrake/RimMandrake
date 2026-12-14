"""Prove the Middenshell is TWENTY cells wide and crawls (WASTELAND_MIDDENSHELL_FOOTPRINT_1).

Run under Windows python.exe from the repo root, with RimMandrake: Wasteland active:
    python.exe src\\RimMandrake\\bridgetools\\prove_middenshell.py
Needs a playing game or starts a debug quicktest. Steps:
  1. defs: RM_Middenshell (size 20x20), RM_MiddenshellArrives, RM_MiddenshellSeam.
  2. Make an RM_Wastes map: set a free world tile's biome, generate its map, switch to it.
  3. Fire RM_MiddenshellArrives there (the real biome-gated path). If jawa/fire_incident is
     compiled out (GM tool) or refuses, fall back to spawning it directly mid-map.
  4. Read it back: list_things position/rotation + inspect_string "Footprint: WxH".
  5. Step ticks and read again: position must change (it crawls), footprint must stay 20x20.
Exit 0 = found on an RM_Wastes map with a 20x20 footprint that moved; 1 for a measured failure; 2 if the target map cannot be verified.
State reads only, no screenshots."""
import sys, json, re, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import proof_exit
sys.path.insert(0, r"src\RimMandrake\Utils")
import rimbridge_client as rb
host, port, token = rb.resolve_endpoint()
S = rb.RimBridge(host=host, port=port, token=token, timeout=600.0); S.connect()

def call(t, **p):
    try:
        r = S.call(t, p) or {}
    except Exception as e:  # a missing tool must read as UNMEASURED, never as absent
        return {"success": False, "error": "call failed: %r" % (e,)}
    if isinstance(r, dict) and r.get("content"):
        try: r = json.loads(r["content"][0]["text"])
        except Exception: pass
    return r

def short(x, n=500): return json.dumps(x)[:n]

# 1. defs
for d in ("ThingDef/RM_Middenshell", "IncidentDef/RM_MiddenshellArrives", "ThingDef/RM_MiddenshellSeam"):
    r = call("jawa/get_defs", defs=d)   # STRING, never a list
    print("get_defs", d, "success=%s found=%s notFound=%s" % (r.get("success"), r.get("foundCount"), r.get("notFound")))

# 0. a game
st = call("rimworld/get_ui_state")
if st.get("programState") != "Playing":
    print("start_debug_game_ready:", short(call("rimworld/start_debug_game_ready", timeoutMs=280000,
                                                readiness="mapData", pauseIfNeeded=True), 300))
    import os as _os
    sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'Utils'))
    from await_lifecycle import await_lifecycle  # noqa: E402
    lc = await_lifecycle(call, "map_ready", 120)
    st = lc.last or {}
    if not lc.ok:  # a failed start leaves the old map: stop before touching it
        proof_exit.could_not_look(lc.reason)
print("programState:", st.get("programState"))

# 2. an RM_Wastes map
home = call("jawa/map_info")
home_tile = home.get("tile")
print("home map_info:", short(home, 300))
# Any tile other than home: world_tile_set makes it flat dry land carrying our biome, so
# whether it neighbours home does not matter.
tile = None if home_tile is None else home_tile + 1
print("wasteland tile:", tile)
map_id = None
if tile is not None:
    print("world_tile_set:", short(call("jawa/world_tile_set", tiles=str(tile), biome="RM_Wastes",
                                        elevation=200.0, hilliness="Flat", readBack=1), 300))
    call("jawa/world_commit")
    g = call("jawa/world_tile_map_generate", tile=tile, suggestedMapParent="Settlement", sizeX=150, sizeZ=150)
    print("world_tile_map_generate:", short(g, 400))
    if g.get("success") is not True or g.get("wasAlreadyGenerated"):
        proof_exit.could_not_look("could not generate a fresh Wasteland map: " + short(g))
    map_id = g.get("mapId")   # Map.uniqueID, what set_current_map takes
    if map_id is not None:
        print("set_current_map:", short(call("jawa/set_current_map", mapId=map_id), 200))
info = call("jawa/map_info")
if map_id is None or info.get("success") is not True or info.get("mapId") != map_id:
    proof_exit.could_not_look("the fresh Wasteland map is not current: " + short(info))
biome = info.get("mapBiome")
print("current map biome:", biome, "mapId:", info.get("mapId"), "size:", info.get("sizeX"), info.get("sizeZ"))

# 3. the real path, then the fallback
fire = call("jawa/fire_incident", incidentDef="RM_MiddenshellArrives")
print("fire_incident:", short(fire, 400))
found = call("jawa/list_things", defName="RM_Middenshell", limit=5)
things = found.get("things") or found.get("results") or []
route = "incident"
if not things:
    route = "direct spawn (incident did not place one: see above)"
    # MIDDENSHELLPROOF_FIX_FALLBACK_SPAWN_ARGS: 'ops' is jawa/spawn_batch's format ('Def:x,z[,count]');
    # rimworld/spawn_thing takes defName/x/z, so the old fallback never placed one.
    print("spawn_batch:", short(call("jawa/spawn_batch", ops="RM_Middenshell:75,75"), 300))
    found = call("jawa/list_things", defName="RM_Middenshell", limit=5)
    things = found.get("things") or found.get("results") or []
print("route:", route, "| list_things:", short(found, 400))

def read(tid=None):
    f = call("jawa/list_things", defName="RM_Middenshell", limit=5)
    th = (f.get("things") or f.get("results") or [])
    tid = tid or (th[0].get("id") if th else None)
    # the footprint of THIS shell (by ThingID), not whichever shell inspect_string lists first
    ins = call("jawa/inspect_string", thingIds=tid) if tid else {"success": False, "error": "no shell to inspect"}
    txt = json.dumps(ins)
    m = re.search(r"Footprint: (\d+)x(\d+)", txt)
    return th, (tuple(map(int, m.groups())) if m else None), txt

th1, fp1, txt1 = read(); t1 = th1[0] if th1 else None
print("read 1:", short(t1, 300), "footprint:", fp1)
call("rimworld/step_game_ticks", ticks=2500)
th2, fp2, txt2 = read(t1.get("id") if t1 else None)
t2 = next((x for x in th2 if t1 and x.get("id") == t1.get("id")), None)   # the SAME shell, not whichever is listed first
print("read 2:", short(t2, 300), "footprint:", fp2)
print("inspect:", txt2[:600])
logs = call("jawa/drain_log", errorsOnly=True)
print("errors:", short(logs, 1500))

# list_things rows carry x/z, not `position`: comparing two absent positions made `moved` False on every run
moved = bool(t1 and t2 and None not in (t1.get("x"), t2.get("x")) and (t1.get("x"), t1.get("z")) != (t2.get("x"), t2.get("z")))
ok = biome == "RM_Wastes" and fp1 == (20, 20) and fp2 == (20, 20) and moved
print("VERDICT biome=%s footprint=%s->%s moved=%s route=%s => %s"
      % (biome, fp1, fp2, moved, route, "PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
