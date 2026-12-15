#!/usr/bin/env python3
"""Per run of runs.json found on this host: wall (excluding between-run gaps), buckets. JSON lines out."""
import json, os, sys, socket
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "live_test_time_2026-12-14"))  # time_split.py
import time_split as T
runs = json.load(open(sys.argv[1])); host = sys.argv[2]
for mod, lst in runs.items():
    for r in lst:
        if r.get("host") != host: continue
        p = r.get("path")
        if not p or not os.path.exists(p):
            print(json.dumps({"mod": mod, "unit": r.get("unit"), "missing": True})); continue
        c, wall = T.analyze(p)
        print(json.dumps({"mod": mod, "unit": r.get("unit"), "path": p, "wall": wall, "between": c.get(T.BETWEEN, 0),
                          "buckets": {k: round(v, 1) for k, v in c.items()}}))
