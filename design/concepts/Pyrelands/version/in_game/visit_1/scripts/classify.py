#!/usr/bin/env python3
"""Add `classed` (and class) to this visit's own UNRESOLVED rows once their cause is read: python3 classify.py"""
import json, os
VD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); rp = os.path.join(VD, "rows.jsonl")
BY = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796905958"
WHY = ("the smoke weather declared too thin for Ignition's lung rule: about 0.013 of smoke at head height, under the 0.05 "
       "line where lungs clear; fixed in 57744f672020 (1.0 every 9 cells), the same check PASS on the fixed build")
CLASS = {("sc_smoke_weather_chokes", "swc_r3"): WHY, ("sc_one_ash_one_smoke_harm", "oneash_r2"): WHY}
rows = [json.loads(l) for l in open(rp) if l.strip()]
n = 0
for r in rows:
    k = (r.get("test"), r.get("run"))
    if k in CLASS and r.get("by") == "visit_1/scripts/rows.py" and not r.get("classed"):
        r["classed"] = {"outcome": "MOD FAILURE", "why": CLASS[k], "by": BY}
        r["class"] = "MOD"; n += 1
open(rp, "w").write("".join(json.dumps(r) + "\n" for r in rows))
print("classed", n)
