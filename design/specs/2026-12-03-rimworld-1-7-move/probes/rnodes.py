import sys, json
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
host, port, token = resolve_endpoint()
with RimBridge(host, port, token) as rb:
    for pid in sys.argv[2:]:
        r = rb.call("jawa/pawn_render_nodes", {"pawnId": pid})
        json.dump(r, open(r"D:\ClaudeWork\scratch\rm17probes\load1\rnodes_%s.json" % pid, "w"), indent=1, default=str)
        print(pid, r.get("drawPath"), r.get("zoomRootSize"), [(d.get("node") or d.get("label"), (d.get("material") or {}).get("name") if isinstance(d.get("material"), dict) else d.get("material"), (d.get("material") or {}).get("shader") if isinstance(d.get("material"), dict) else None) for d in (r.get("draws") or r.get("requests") or [])][:12])
        print(" keys", list(r.keys())[:30])
