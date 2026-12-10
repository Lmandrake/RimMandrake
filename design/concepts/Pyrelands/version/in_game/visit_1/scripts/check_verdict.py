#!/usr/bin/env python3
"""The verdict of one check on one run of this visit, as an exit code: 0 every named component PASS, 1 one FAIL, 2 else.
python3 check_verdict.py <label> <chain>[,<chain>] [--skip <component>...]   (reads evidence/pv1_<label>.json)"""
import json, os, sys
E = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidence")
a = sys.argv[1:]
skip = a[a.index("--skip") + 1:] if "--skip" in a else []
lab, chains = a[0], a[1].split(",")
cs = [c for c in json.load(open(os.path.join(E, "pv1_%s.json" % lab)))["components"]
      if c.get("chain") in chains and not str(c.get("name")).startswith("skipped") and c.get("name") not in skip]
for c in cs:
    print("%-10s %s" % (c["verdict"], c["name"]))
v = [c["verdict"] for c in cs]
sys.exit(1 if "FAIL" in v else 0 if v and all(x == "PASS" for x in v) else 2)
