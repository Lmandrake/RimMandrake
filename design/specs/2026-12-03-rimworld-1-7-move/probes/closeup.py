import sys, json
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
host, port, token = resolve_endpoint()
x, z, w, h, root, name = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), float(sys.argv[6]), sys.argv[7]
with RimBridge(host, port, token) as rb:
    r = rb.call("rimworld/screenshot_cell_rect", {"x": x, "z": z, "width": w, "height": h, "paddingCells": 0, "rootSize": root,
        "fileName": name, "suppressMessage": True, "includeTargets": False, "outputDirectory": r"D:\ClaudeWork\scratch\rm17probes\load1"})
    print(r.get("success"), r.get("path"))
