#!/usr/bin/env python3
"""Share run (ArchBig): append one row to visit_1/rows.jsonl, merged with this run's build_match identity line.
usage: add_row.py '<row json>'   (the row's own keys win over the identity's)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
V = os.path.dirname(HERE)
ROWS = os.path.join(os.path.dirname(V), "visit_1", "rows.jsonl")
ident = json.load(open(os.path.join(V, "evidence", "identity_pyrelands.json")))
row = json.loads(sys.argv[1])
base = {"game": "ArchBig", "site_checked": True, "forbidden": [], "held": [],
        "unit": os.environ.get("RM_ROLE_UNIT") or ident.get("unit"),
        "by": "share run RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_SHARE",
        "site": "NS_Pyrelands_site_1_417df172fdb5_v020v1small (tile 190, RM_Pyrelands, 54.5 C; gate B CLEAN: "
                "design/concepts/Pyrelands/version/in_game/visit_1_share_archbig/evidence/gateB.json)"}
out = dict(ident); out.update(base); out.update(row)
out["game"] = "ArchBig"
for k in ("test", "verdict", "outcome", "command", "evidence"):
    if k not in out:
        sys.exit("row lacks %s" % k)
with open(ROWS, "a") as f:
    f.write(json.dumps(out, sort_keys=True) + "\n")
print("row", out["test"], out["verdict"], out["outcome"])
