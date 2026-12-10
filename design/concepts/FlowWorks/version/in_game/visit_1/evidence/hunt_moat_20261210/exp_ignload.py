#!/usr/bin/env python3
"""exp_ignload.py <root> <out.json>: load a save written with Ignition (the keeper of the failing moment), write a new save
on the running build and load that one too; report the game's error entries that name SaveableFromNode or Ignition after
each load. Sitting probe for the Ignition load exception (Map.get_Biome under InitWind under ExposeData)."""
import json, os, sys
ROOT = sys.argv[1]
for p in ("src/RimMandrake/FlowWorks/northstar", "src/RimMandrake/Utils", "src/RimMandrake/Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, *p.split("/")))
import validation_core as V
import test_site_saves as T
B = V.Bridge()
res = {"steps": []}
def errs(tag):
    lg = B.call("rimbridge/list_logs", minimumLevel="error", limit=500)
    logs = lg.get("logs") or []
    hit = [(e.get("Message") or "")[:260] for e in logs if "SaveableFromNode" in (e.get("Message") or "") or "Ignition" in (e.get("Message") or "") or "get_Biome" in (e.get("Message") or "")]
    row = {"tag": tag, "error_entries": len(logs), "ignition_or_saveable_hits": len(hit), "first": hit[:2]}
    res["steps"].append(row); print(json.dumps(row)[:700]); return row
try:
    errs("before any load")
    rec = T.load_site(B.call, "calm", name="HUNT_MOAT_anchor_stop", check=False)
    print("load1", json.dumps({k: rec.get(k) for k in ("verified", "problems", "load_s")}, default=str)[:300])
    errs("after load of HUNT_MOAT_anchor_stop (written with Ignition, old build)")
    r = B.call("rimworld/save_game", saveName="HUNT_MOAT_ign_roundtrip")
    print("save", json.dumps(r, default=str)[:200])
    rec = T.load_site(B.call, "calm", name="HUNT_MOAT_ign_roundtrip", check=False)
    print("load2", json.dumps({k: rec.get(k) for k in ("verified", "problems", "load_s")}, default=str)[:300])
    errs("after load of HUNT_MOAT_ign_roundtrip (written on the repaired build)")
    v = B.call("jawa/vitals", action="status"); res["vitals"] = {k: v.get(k) for k in list(v)[:12]}
finally:
    try:
        T.load_site(B.call, "calm")
    except Exception as e:  # noqa: BLE001
        print("restore EXC", repr(e)[:200])
    json.dump(res, open(sys.argv[2], "w"), indent=1, default=str)
