"""Visit 1 experiment on the deep grass-under-ash defect: on the map the grass_seen_under_ash scene left (no reload), read
the live hideAtSnowOrSandDepth of the two grasses, the grown ember grass in frame G, then capture G (artboard, 64 ppc) before
and after jawa/refresh_rect on G. Grass that shows only after the refresh is a stale mesh; grass absent from both with the
plants listed is hidden by the renderer. python.exe <this> <manifest.json (Windows path)> <out dir (Windows path)>"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
import rimbridge_client as R
m = json.load(open(sys.argv[1])); out = sys.argv[2]
G = m["frames"]["G"]; B = m["frames"]["B"]
host, port, token = R.resolve_endpoint()
res = {"G": G, "B": B}
with R.RimBridge(host, port, token, timeout=180) as rb:
    res["defs"] = rb.call("jawa/get_defs", {"defs": "ThingDef/RM_FE_Plant_EmberGrass;ThingDef/RM_FE_Plant_Quickgrass",
                                            "fields": "hideAtSnowOrSandDepth"})
    lt = rb.call("jawa/list_things", {"defName": "RM_FE_Plant_EmberGrass", "rect": "%d,%d,%d,%d" % tuple(G), "limit": 500})
    res["G_grass"] = len(lt.get("things") or [])
    rb.call("jawa/clear_ui", {})
    for tag in ("before", "after"):
        if tag == "after":
            res["refresh"] = rb.call("jawa/refresh_rect", {"rect": "%d,%d,%d,%d" % tuple(G)}).get("success")
            rb.call("jawa/safe_advance", {"ticks": 1})
        for name, r in (("G", G), ("B", B)):
            p = os.path.join(out, "gsua_probe_%s_%s.png" % (name, tag))
            c = rb.call("jawa/artboard_capture", {"x": r[0], "z": r[1], "w": r[2], "h": r[3], "ppc": 64, "path": p})
            res["%s_%s" % (name, tag)] = {k: c.get(k) for k in ("success", "path", "message")}
for k in ("defs",):
    res[k] = json.dumps(res[k])[:800]
print(json.dumps(res, indent=1))
