import sys, json
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
host, port, token = resolve_endpoint()
want = set(sys.argv[2].split(","))
with RimBridge(host, port, token) as rb:
    tools = rb.list_tools() if hasattr(rb, "list_tools") else rb.call("tools/list", {})
    items = tools.get("tools", tools) if isinstance(tools, dict) else tools
    for t in items:
        if t.get("name") in want:
            print(t["name"], ":", (t.get("description") or "")[:500].encode("ascii","replace").decode())
            print("   ", json.dumps(t.get("inputSchema") or t.get("parameters") or t.get("input_schema"))[:1500].encode("ascii","replace").decode())
