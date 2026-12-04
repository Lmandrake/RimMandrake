"""Probe 4 (FlowWorks swim copy) on Steve1, 1.7, today's unchanged FlowWorks DLL. One dry cell flips to deep water; the
swim grid patches that named cell in the same tick; RM_Swim.cs:1042 copies NativeArray<ushort> with the (NativeArray, Allocator)
constructor, which the static read says 1.7's UnityStubs lacks."""
import sys, json
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
P = "RimMandrake.FlowWorks.Swimming.RM_SwimPathing"
CELL = (int(sys.argv[2]), int(sys.argv[3]))
host, port, token = resolve_endpoint()
out = []
def rec(k, v):
    print(k, json.dumps(v, default=str)[:900]); out.append({"k": k, "v": v})
with RimBridge(host, port, token) as rb:
    c = lambda t, **a: rb.call(t, a)
    rec("terrain_before", c("jawa/get_terrain_batch", rects="%d,%d,1,1" % CELL))
    for f in ("FullBuilds", "PatchBuilds", "PatchCells", "NamedBumps"):
        rec("before_" + f, c("jawa/mod_settings_field", typeName=P, action="get", field=f).get("value"))
    rec("deep_count_1", c("jawa/static_call", type=P, method="DeepCount", args="current"))
    rec("full_after_1", c("jawa/mod_settings_field", typeName=P, action="get", field="FullBuilds").get("value"))
    rec("set_deep", c("jawa/set_terrain", x=CELL[0], z=CELL[1], terrainDef="WaterDeep"))
    rec("named_bumps", c("jawa/mod_settings_field", typeName=P, action="get", field="NamedBumps").get("value"))
    rec("deep_count_2", c("jawa/static_call", type=P, method="DeepCount", args="current"))
    for f in ("FullBuilds", "PatchBuilds", "PatchCells"):
        rec("after_" + f, c("jawa/mod_settings_field", typeName=P, action="get", field=f).get("value"))
json.dump(out, open(r"D:\ClaudeWork\scratch\rm17probes\load1\swim_probe.json", "w"), indent=1, default=str)
