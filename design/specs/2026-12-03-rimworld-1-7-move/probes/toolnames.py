import sys, json, re
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
host, port, token = resolve_endpoint()
pat = re.compile(sys.argv[2], re.I)
with RimBridge(host, port, token) as rb:
    tools = rb.list_tools() if hasattr(rb, "list_tools") else rb.call("tools/list", {})
    items = tools.get("tools", tools) if isinstance(tools, dict) else tools
    for t in items:
        if pat.search(t.get("name","")):
            print(t["name"], "|", (t.get("description") or "")[:160].replace("\n"," ").encode("ascii","replace").decode())
