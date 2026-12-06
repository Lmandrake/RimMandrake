"""Visit 1 experiment: does the furnace-beast hole the roof of the room it heats? Builds a 7x7 steel room (no door) on
the furnace_room pad, reads the room's openRoofCount before the beast, at spawn, and after 60/600/3000 ticks; reads the
beast's modExtensions (deep) for RM_TitanicExtension.sparesRoofs. python.exe, repo root, ArchSmall env."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
import rimbridge_client as R
X, Z = 160 - 9 + int(os.environ.get("DX", "0")), 90 - 3
host, port, token = R.resolve_endpoint()
out = {}
with R.RimBridge(host, port, token, timeout=120) as rb:
    def room():
        r = rb.call("jawa/room_get", {"x": X + 3, "z": Z + 3}) or {}
        rr = (r.get("rooms") or [{}])[0]
        return {k: rr.get(k) for k in ("openRoofCount", "usesOutdoorTemperature", "temperature", "cellCount")}
    d = rb.call("jawa/get_defs", {"defs": "ThingDef/RM_FurnaceBeast", "fields": "modExtensions", "deep": True})
    out["defs"] = json.dumps(d)[:3000]
    if os.environ.get("CLEAR"):
        h = int(os.environ["CLEAR"]) // 2
        out["things_before_clear"] = [(q.get("def"), q.get("x"), q.get("z")) for q in (rb.call("jawa/list_things", {"rect": "%d,%d,%d,%d" % (160 - h, 90 - h, 2 * h, 2 * h), "limit": 400}).get("things") or []) if q.get("def") not in ("RM_FE_Plant_EmberGrass",)][:80]
    out["clear"] = rb.call("jawa/destroy_batch", {"rects": "%d,%d,%d,%d" % (160 - h, 90 - h, 2 * h, 2 * h), "categories": "All"}).get("message")
    if os.environ.get("SETTLE"):
        rb.call("jawa/safe_advance", {"ticks": int(os.environ["SETTLE"])})
    out["room_build"] = rb.call("jawa/make_empty_room", {"rect": "%d,%d,7,7" % (X, Z), "stuffDef": "Steel", "doorDef": "Wall"}).get("success")
    out["before"] = room()
    sp = {} if os.environ.get("NOBEAST") else rb.call("jawa/spawn_pawn", {"kindDef": "RM_FurnaceBeast", "x": X + int(os.environ.get("BX", "3")), "z": Z + int(os.environ.get("BZ", "3")), "faction": "none", "count": 1})
    out["spawn"] = [(p.get("id"), p.get("x"), p.get("z")) for p in (sp.get("pawns") or [])]
    out["at_spawn"] = room()
    for n in (60, 540, 2400):
        rb.call("jawa/safe_advance", {"ticks": n})
        out["after_%d" % n] = room()
    rb_cells = rb.call("jawa/get_roof_batch", {"rects": "%d,%d,7,7" % (X, Z)})
    out["roof_cells"] = json.dumps(rb_cells)[:2500]
    pw = rb.call("jawa/list_pawns", {"rect": "%d,%d,7,7" % (X, Z), "limit": 20})
    out["pawns_in_room"] = [(q.get("id"), q.get("x"), q.get("z")) for q in (pw.get("pawns") or [])]
print(json.dumps(out, indent=1))
