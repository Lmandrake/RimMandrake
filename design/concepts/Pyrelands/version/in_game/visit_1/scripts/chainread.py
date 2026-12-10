#!/usr/bin/env python3
"""Print each run chain's components and verdicts from visit_1 result JSONs (skipped chains left out)."""
import json, sys, glob, os
E = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidence")
for p in sys.argv[1:] or sorted(glob.glob(os.path.join(E, "pv1_*.json"))):
    p = p if os.path.exists(p) else os.path.join(E, "pv1_%s.json" % p)
    d = json.load(open(p))
    cs = [c for c in d.get("components", []) if not str(c.get("name")).startswith("skipped")]
    print("==", os.path.basename(p), "partial" if d.get("partial") else "")
    for c in cs:
        print("  %-10s %-40s %s" % (c.get("verdict"), c.get("name"), str(c.get("detail") or c.get("evidenceFull") or "")[:300].replace("\n", " ")))
