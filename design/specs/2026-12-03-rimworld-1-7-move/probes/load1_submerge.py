"""Probe 4b (FlowWorks submerge draw) on Steve1, 1.7, today's unchanged FlowWorks DLL. A 7x7 pool of WaterDeep at (2,2);
one colonist spawned in its middle (5,5) and one on dry ground (13,5) as the control. Reads the render tree of each and
takes one close capture. A submerged pawn draws cut at the water line (a render request or material of RM_Submerge),
the dry pawn whole."""
import sys, json, time
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
host, port, token = resolve_endpoint()
out = []
def rec(k, v):
    s = json.dumps(v, default=str); print(k, s[:700].encode("ascii", "replace").decode()); out.append({"k": k, "v": v})
OUT = r"D:\ClaudeWork\scratch\rm17probes\load1"
with RimBridge(host, port, token) as rb:
    c = lambda t, **a: rb.call(t, a)
    rec("pool", c("jawa/set_terrain", x=2, z=2, width=7, height=7, terrainDef="WaterDeep"))
    rec("wet", c("jawa/spawn_pawn", kindDef="Colonist", x=5, z=5, faction="player"))
    rec("dry", c("jawa/spawn_pawn", kindDef="Colonist", x=13, z=5, faction="player"))
    rec("cam", c("rimworld/jump_camera_to_cell", x=9, z=5))
    c("rimworld/set_camera_zoom", rootSize=6)
    for i in range(2):
        r = c("rimworld/screenshot_cell_rect", x=1, z=1, width=16, height=9, paddingCells=0, rootSize=6,
              fileName="submerge_%d" % i, suppressMessage=True, includeTargets=False, outputDirectory=OUT)
        time.sleep(2)
    rec("shot", r)
json.dump(out, open(OUT + r"\submerge_probe.json", "w"), indent=1, default=str)
