import sys, json, time
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
host, port, token = resolve_endpoint()
OUT = r"D:\ClaudeWork\scratch\rm17probes\load2"
out = []
def rec(k, v):
    s = json.dumps(v, default=str); print(k, s[:500].encode("ascii", "replace").decode()); out.append({"k": k, "v": v})
with RimBridge(host, port, token) as rb:
    c = lambda t, **a: rb.call(t, a)
    T = "RimMandrake.ExplosiveKnockback.RM_KnockbackJournal"
    for f in ("Launches", "ItemMoves"):
        rec("ek_" + f, c("jawa/mod_settings_field", typeName=T, action="get", field=f))
    rec("ek_pawn", c("jawa/pawn_get", pawn="Human42997") )
    for i in range(2):
        r = c("rimworld/screenshot_cell_rect", x=100, z=100, width=8, height=4, paddingCells=0, rootSize=4,
              fileName="pyre_plants", suppressMessage=True, includeTargets=False, outputDirectory=OUT); time.sleep(1.5)
    rec("shot", r.get("path"))
json.dump(out, open(OUT + r"\more.json", "w"), indent=1, default=str)
