"""Visit 1 experiment: who burns in scorchfruit_fire_born? Stages the chain's pad (clear 24, concrete firebreak 4, soil,
ember grass, fire over the 24x24 rect at (190,60)) with the isolation set off, then advances 60 ticks at a time to 900,
reading each colonist's cell, job and burn hediffs, and the fire extent (count, bbox, cells outside the rect+ring)."""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
import rimbridge_client as R
x0, z0, S, W = 190 - 12, 60 - 12, 24, 4
rect = "%d,%d,%d,%d" % (x0, z0, S, S)
host, port, token = R.resolve_endpoint()
out = {"reads": []}
with R.RimBridge(host, port, token, timeout=120) as rb:
    for f in ["burnLineEnabled", "fireHawkSpreadEnabled", "fireClockEnabled", "burrowOnFireEnabled", "furnaceThermalEnabled"]:
        rb.call("jawa/mod_settings_field", {"typeName": "RimMandrake.Pyrelands.RM_PyrelandsSettings", "action": "set", "field": f, "value": "False"})
    rb.call("jawa/destroy_batch", {"rects": rect, "categories": "All"})
    ring = [(x0 - W, z0 - W, S + 2 * W, W), (x0 - W, z0 + S, S + 2 * W, W), (x0 - W, z0, W, S), (x0 + S, z0, W, S)]
    rb.call("jawa/set_terrain_batch", {"ops": ";".join("Concrete:%d,%d,%d,%d" % r for r in ring), "layer": "top"})
    rb.call("jawa/set_plants", {"ops": ";".join("CLEAR:%d,%d,%d,%d" % r for r in ring)})
    rb.call("jawa/set_terrain", {"x": x0, "z": z0, "terrainDef": "RM_FE_Ground_Soil", "width": S, "height": S, "layer": "top"})
    rb.call("jawa/set_plants", {"ops": "RM_FE_Plant_EmberGrass:%s" % rect, "growth": 1.0})
    out["fire"] = rb.call("jawa/map_fire", {"action": "start", "rect": rect, "fireSize": 1.2}).get("firesStarted")
    for i in range(int(os.environ.get("READS", "16"))):
        r = rb.call("jawa/safe_advance", {"ticks": 60})
        cols = rb.call("rimworld/list_colonists", {"currentMapOnly": True}).get("colonists") or []
        fires = rb.call("jawa/list_things", {"defName": "Fire", "limit": 2000}).get("things") or []
        fc = [(f.get("x"), f.get("z")) for f in fires]
        outside = [c for c in fc if not (x0 - W <= c[0] < x0 + S + W and z0 - W <= c[1] < z0 + S + W)]
        out["reads"].append({"t": 60 * (i + 1), "stop": (r or {}).get("state"), "stopBy": str((r or {}).get("stopBy"))[:200],
                             "cols": [(c.get("name"), c.get("position") or (c.get("x"), c.get("z")), c.get("currentJob") or c.get("job")) for c in cols],
                             "fires": len(fc), "outside": outside[:10], "nOutside": len(outside)})
    for f in ["burnLineEnabled", "fireHawkSpreadEnabled", "fireClockEnabled", "burrowOnFireEnabled", "furnaceThermalEnabled"]:
        rb.call("jawa/mod_settings_field", {"typeName": "RimMandrake.Pyrelands.RM_PyrelandsSettings", "action": "set", "field": f, "value": "True"})
print(json.dumps(out))   # visit 1: the first two runs of this probe left the five switches off (fixed after; settings_defaults.py)
