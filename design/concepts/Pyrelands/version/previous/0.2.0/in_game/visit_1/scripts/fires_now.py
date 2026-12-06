"""Read-only: every Fire on the current map (count, cells near the colonists) and each colonist's cell and job."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
import rimbridge_client as R
host, port, token = R.resolve_endpoint()
with R.RimBridge(host, port, token, timeout=120) as rb:
    fires = [(f.get("x"), f.get("z")) for f in (rb.call("jawa/list_things", {"defName": "Fire", "limit": 5000}).get("things") or [])]
    cols = [(c.get("name"), (c.get("position") or {}).get("x"), (c.get("position") or {}).get("z"), c.get("currentJob"))
            for c in rb.call("rimworld/list_colonists", {"currentMapOnly": True}).get("colonists") or []]
near = {c[0]: sorted(fires, key=lambda f: (f[0] - c[1]) ** 2 + (f[1] - c[2]) ** 2)[:3] for c in cols}
print(json.dumps({"fires": len(fires), "colonists": cols, "nearestFires": near,
                  "bbox": [min(f[0] for f in fires), min(f[1] for f in fires), max(f[0] for f in fires), max(f[1] for f in fires)] if fires else None}))
