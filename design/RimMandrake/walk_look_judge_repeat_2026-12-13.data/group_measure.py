#!/usr/bin/env python3
"""group_measure.py - how near walk_look.defects() comes to the hand grouping (defects.txt) on the stored faults.

    python3 design/RimMandrake/walk_look_judge_repeat_2026-12-13.data/group_measure.py [--reader]

Without --reader: station and cell alone (no model). With --reader: the look's own per-station cold reader (one model
call per station that cell alone cannot decide), the judge's route and model, as walk_look.judge runs it. Prints the
defect counts by named_by on the 34 stations that all three passes judged, and the agreement with the hand grouping as
pairs of faults that share a defect (precision: my pairs that the hand grouping also has; recall: the hand pairs that
mine has). Writes group_measure.json beside it with --reader. Line: RIMMANDRAKE_ONE_WALK_LOOK_IS_THREE_JUDGING_PASSES_READ_AS.
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.join(HERE, "..", "..", "..", "src", "RimMandrake", "rimflow")
sys.path[:0] = [RIMFLOW, os.path.join(RIMFLOW, "..", "Utils")]
import walk_look as WL  # noqa: E402

raw = json.load(open(os.path.join(HERE, "faults.json"), encoding="utf-8"))
faults, key_of = [], {}
for k, v in raw.items():
    p, st = "ABC".index(k[0]) + 1, str(v["n"])
    if st == "96":          # pass 1 could not look there (ENOMEM): out of the three-way counts, as on the page
        continue
    faults.append({"station": st, "n": v["n"], "pass": p, "cells": v["cells"], "file": v["tile"], "what": v["what"]})
    key_of[(st, p, v["what"])] = k
doc = {"stations": [{"key": str(n), "n": n, "name": "station %d" % n, "look": ""} for n in sorted({f["n"] for f in faults})]}
hand = []
for line in open(os.path.join(HERE, "defects.txt"), encoding="utf-8"):
    if line.startswith("#") or not line.strip() or line.startswith("96*"):
        continue
    hand.append(line.split("|")[2].split())


def pairs(groups):
    out = set()
    for g in groups:
        g = sorted(set(g))
        out.update((a, b) for i, a in enumerate(g) for b in g[i + 1:])
    return out


reader, t0 = None, time.time()
if "--reader" in sys.argv:
    try:
        routed = WL._route("FlowWorks")
    except Exception as e:  # noqa: BLE001
        sys.exit("no judge route: %s" % e)
    model = routed.get("model") or "opus"
    rooms = WL._rooms()
    os.makedirs(rooms, mode=0o700, exist_ok=True)
    reader = WL._reader(WL._launch, model, routed.get("effort"), WL._malformed_limit(), rooms)
defs, grouping, _ = WL.defects(doc, faults, 3, reader=reader, workers=WL.pool_workers(3))
mine = [[key_of[(d["station"], w["pass"], w["what"])] for w in d["words"]] for d in defs]
ref, got = pairs(hand), pairs(mine)
tp = len(ref & got)
c = WL.counts(defs)
out = {"reader": bool(reader), "defects": len(defs), "named_by": c, "hand": {"defects": len(hand), "3": 54, "2": 38, "1": 50},
       "pairs": {"hand": len(ref), "mine": len(got), "both": tp, "precision": round(tp / max(1, len(got)), 3),
                 "recall": round(tp / max(1, len(ref)), 3)},
       "by_reader": len(grouping["by_reader"]), "by_cells": len(grouping["by_cells"]),
       "by_cells_why": grouping["by_cells_why"], "tokens": grouping["tokens"], "seconds": round(time.time() - t0)}
print(json.dumps(out, indent=1))
if reader:
    json.dump(dict(out, groups=[{"station": d["station"], "thing": d["thing"], "kind": d["kind"], "faults": m}
                                for d, m in zip(defs, mine)]),
              open(os.path.join(HERE, "group_measure.json"), "w", encoding="utf-8"), indent=1)
