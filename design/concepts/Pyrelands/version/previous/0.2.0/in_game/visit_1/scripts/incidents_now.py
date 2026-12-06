"""Read-only: the bridge's incident journal (last 300) and the current map's weather and game conditions."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
import rimbridge_client as R
h, p, tk = R.resolve_endpoint()
with R.RimBridge(h, p, tk) as rb:
    j = rb.call("jawa/incident_journal", {"limit": 300})
    w = rb.call("jawa/game_condition", {"action": "list"})
    print(json.dumps({"journal": j, "conditions": w}, indent=0)[:12000])
