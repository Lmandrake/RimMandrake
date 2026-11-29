"""Share run probe: print the map's pawns (player + RM_Flamefang) with position, draft, downed, job, mental state, venom."""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
from rimbridge_client import RimBridge, resolve_endpoint
h, p, tok = resolve_endpoint()
with RimBridge(h, p, tok) as rb:
    r = rb.call("jawa/list_pawns", {"limit": 500, "includeHealth": True})
    rows = r.get("pawns") or []
    if "--keys" in sys.argv and rows:
        print(sorted(rows[0].keys()))
    for q in rows:
        if q.get("isPlayer") or "Flamefang" in str(q.get("def") or q.get("kindDef") or q.get("id")):
            hs = [x.get("def") for x in ((q.get("health") or {}).get("hediffs") or []) if isinstance(x, dict)]
            print(json.dumps({k: q.get(k) for k in ("id", "x", "z", "drafted", "downed", "dead", "job", "curJob", "mentalState", "faction")}), hs)
