"""Visit 1, RIMMANDRAKE_HUNT_PYRE_FIREHAWK_TOIL_ERROR_LONG_PLAY: make the error on demand. On the reloaded visit site: the
firehawk chain's pad (clear, concrete ring, soil, ember grass, a 4x4 fire), a wild fire-hawk 8 cells off; advance 10 ticks at
a time until the hawk takes RM_FireHawkCarryEmber, then put out every fire on the map, so the hawk reaches a burnt-out
source; advance 900 ticks more. Reads jawa/job_trace (armed and cleared first): out-of-range CurToil reads by the carry
driver. Exit 0 none (the fix holds), 1 one or more (the defect), 2 could not look (no carry job within 6000 ticks).
Flight is read as state only (the owner's flyer rule): nothing is watched or captured."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
import rimbridge_client as R
X, Z = int(os.environ.get("PAD_X", "160")), int(os.environ.get("PAD_Z", "200"))
T = "RimMandrake.Pyrelands.RM_PyrelandsSettings"
out = {"pad": [X, Z]}
h, p, tk = R.resolve_endpoint()
with R.RimBridge(h, p, tk, timeout=120) as rb:
    c = lambda tool, **kw: rb.call(tool, kw)  # noqa: E731
    rect = "%d,%d,24,24" % (X - 12, Z - 12)
    for f, v in (("burnLineEnabled", "True"), ("fireHawkSpreadEnabled", "True")):
        c("jawa/mod_settings_field", typeName=T, action="set", field=f, value=v)
    c("jawa/destroy_batch", rects=rect, categories="All")
    ring = [(X - 16, Z - 16, 32, 4), (X - 16, Z + 12, 32, 4), (X - 16, Z - 12, 4, 24), (X + 12, Z - 12, 4, 24)]
    c("jawa/set_terrain_batch", ops=";".join("Concrete:%d,%d,%d,%d" % r for r in ring), layer="top")
    c("jawa/set_terrain", x=X - 12, z=Z - 12, terrainDef="RM_FE_Ground_Soil", width=24, height=24, layer="top")
    c("jawa/set_plants", ops="RM_FE_Plant_EmberGrass:%s" % rect, growth=1.0)
    c("jawa/job_trace", action="clear"); out["arm"] = c("jawa/job_trace", action="arm").get("armed")
    out["fire"] = c("jawa/map_fire", action="start", rect="%d,%d,4,4" % (X - 2, Z - 2), fireSize=0.5).get("firesStarted")
    sp = c("jawa/spawn_pawn", kindDef="RM_FireHawk", x=X + 8, z=Z, faction="none", count=1)
    hawk = ((sp.get("pawns") or [{}])[0]).get("id")
    for need in ("RM_Thirst", "Food"):
        c("jawa/pawn_need", pawn=hawk, action="need", need=need, level=1.0)
    out["hawk"], taken = hawk, None
    for i in range(600):
        c("jawa/safe_advance", ticks=10)
        row = [q for q in (c("jawa/site_state").get("pawns") or []) if q.get("id") == hawk]   # validation._job_of's read
        j = row[0].get("job") if row else None
        if j == "RM_FireHawkCarryEmber":
            taken = 10 * (i + 1)
            break
    out["carryTakenAfterTicks"] = taken
    if taken is None:
        print(json.dumps(out)); sys.exit(2)
    out["extinguished"] = c("jawa/map_fire", action="extinguish", rect="0,0,250,250").get("firesExtinguished")
    c("jawa/safe_advance", ticks=900)
    tr = c("jawa/job_trace", action="read")
    c("jawa/job_trace", action="disarm")
    rows = [r for r in tr.get("rows") or [] if "FireHawkCarryEmber" in str(r.get("driver"))]
    out["outOfRangeReads"] = len(rows)
    out["rows"] = [{k: r.get(k) for k in ("tick", "pawn", "job", "driver", "index", "count", "isCurDriver", "flight")} for r in rows[:4]]
    c("jawa/map_fire", action="extinguish", rect="0,0,250,250")
print(json.dumps(out, indent=1))
sys.exit(1 if out["outOfRangeReads"] else 0)
