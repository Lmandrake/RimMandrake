import sys, json, time
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
host, port, token = resolve_endpoint()
OUT = r"D:\ClaudeWork\scratch\rm17probes\load2"
out = []
def rec(k, v):
    s = json.dumps(v, default=str); print(k, s[:300].encode("ascii", "replace").decode()); out.append({"k": k, "v": v})
with RimBridge(host, port, token) as rb:
    c = lambda t, **a: rb.call(t, a)
    rec("clear", c("jawa/clear_area", rect="55,55,40,40", dryRun=False))
    rec("ground", c("jawa/set_terrain", x=68, z=70, width=14, height=10, terrainDef="Soil"))
    for i, d in enumerate(["RM_FE_Plant_EmberGrass", "RM_FE_Plant_ScorchFruit", "RM_FE_DeadGrass", "Plant_Grass"]):
        rec("plant_" + d, c("rimworld/spawn_thing", defName=d, x=71 + 2 * i, z=74))
    for i in range(2):
        r = c("rimworld/screenshot_cell_rect", x=69, z=72, width=12, height=5, paddingCells=0, rootSize=4,
              fileName="pyre_plants2", suppressMessage=True, includeTargets=False, outputDirectory=OUT); time.sleep(1.5)
    rec("shot", r.get("path"))
json.dump(out, open(OUT + r"\plants.json", "w"), indent=1, default=str)
