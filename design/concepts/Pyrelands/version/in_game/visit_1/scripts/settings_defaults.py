"""Put the five isolation switches of RM_PyrelandsSettings back to their shipped default (True) and read them back.
Visit 1: scripts/scorch_burn_probe.py set them False at ~05:13 PST and did not restore them (an apparatus fault)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
import rimbridge_client as R
T = "RimMandrake.Pyrelands.RM_PyrelandsSettings"
F = ["burnLineEnabled", "fireHawkSpreadEnabled", "fireClockEnabled", "burrowOnFireEnabled", "furnaceThermalEnabled"]
h, p, tk = R.resolve_endpoint()
with R.RimBridge(h, p, tk) as rb:
    for f in F:
        rb.call("jawa/mod_settings_field", {"typeName": T, "action": "set", "field": f, "value": "True"})
    print(json.dumps({f: rb.call("jawa/mod_settings_field", {"typeName": T, "action": "get", "field": f}).get("value") for f in F}))
