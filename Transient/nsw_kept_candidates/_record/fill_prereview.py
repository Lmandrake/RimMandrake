"""Fill the nsw sheet's pre-review record from the three naive judges' verdicts plus the fixes made after them.
Usage: fill_prereview.py <sheet folder>   (edits narrow_back_views_kept*.prereview.json only)"""
import json, sys
from collections import Counter
from pathlib import Path

p = next(Path(sys.argv[1]).glob("narrow_back_views_kept*.prereview.json"))
rec = json.loads(p.read_text())
V = {}
for n in range(3):
    V.update(json.load(open(f"/mnt/d/ClaudeWork/scratch/nsw/prereview_rows/verdicts_{n}.json"))["rows"])
fixed = {
    "RSW_Blixus": "judge flagged: prefill 'redraw' went against his ruling 'No new art!' (x4); prefill now 'keep' citing that ruling",
    "RSW_Hawkbat": "judge flagged: east/south panels read as offered widened views; row text now says they are the same pictures moved onto the widened view's ground line",
    "RSW_Mastmot": "same fix as Hawkbat: row text names the moved (not enlarged) east/south views",
    "RSW_Runyip": "same fix as Hawkbat: row text names the moved (not enlarged) east/south views",
}
for row, e in rec["rows"].items():
    v = V.get(row)
    if row in fixed:
        e["verdict"] = "FIXED"; e["note"] = fixed[row] + (f" | judge saw: {v['note']}" if v else "")
    elif v:
        e["verdict"] = v["verdict"] if v["verdict"] in ("OK", "FLAG") else "FLAG"; e["note"] = v["note"]
for row in ("RM_Grusk", "RM_Gawpsack", "RM_Immu", "RSW_Bantha"):
    e = rec["rows"].get(row)
    if e and e.get("note"):
        e["note"] += " | row text now names the moved (not enlarged) east/south views"
for row in ("RSW_Hrumph", "RM_Doss", "RSW_Gutkurr", "RSW_Jamel"):
    e = rec["rows"][row]; e["note"] += " | row text now says the answer also covers its *Variant north (narrow too, not drawn here)"
rec["dropped"] = [
    {"row": "RUT_EmperorVulture", "why": "the live picture is the Earth vulture he refused ('fails the Terran check. Redo massively alien'); "
                                       "asking about its back view's width is pointless until the redesign"},
    {"row": "RM_Sytheclaw", "why": "the narrow picture is its dessicated (corpse) graphic, which the sheet does not draw; the row showed only "
                                 "the living sets, which are not flagged; he also ruled 'not in this biome'"},
]
rec["caught"] = ("Dropped 2 rows (Ulvassk: the live picture is the vulture he refused; Sytheclaw: the flagged picture is its corpse "
                 "graphic, which the sheet cannot show). Blixus prefill is now keep (his 'No new art!'). Row texts fixed: 83 reasons "
                 "were cut mid-sentence; widen rows now say their east/south are moved, not enlarged; 4 rows say the answer covers "
                 "an undrawn *Variant north.")
rec["looked_by"] = "judge:claude-opus-5-5"
p.write_text(json.dumps(rec, indent=1))
print(Counter(e["verdict"] for e in rec["rows"].values()), "missing:", [r for r in rec["rows"] if r not in V])
