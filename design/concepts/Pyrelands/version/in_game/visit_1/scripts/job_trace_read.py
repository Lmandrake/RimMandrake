"""Visit 1 hunt RIMMANDRAKE_HUNT_PYRE_FIREHAWK_TOIL_ERROR_LONG_PLAY: jawa/job_trace read (python.exe, ArchSmall env)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7, "src", "RimMandrake", "Utils"))
import rimbridge_client as R
h, p, tk = R.resolve_endpoint()
with R.RimBridge(h, p, tk) as rb:
    if "read" == "arm":
        rb.call("jawa/job_trace", {"action": "clear"})
    r = rb.call("jawa/job_trace", {"action": "read"})
print(json.dumps({k: r.get(k) for k in ("success", "armed", "install", "count", "rows", "message")}, indent=1))
