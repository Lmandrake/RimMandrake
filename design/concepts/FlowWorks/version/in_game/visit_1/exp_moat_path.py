#!/usr/bin/env python3
"""exp_moat_path.py <out.json> [--lowered]: the sc_moat_walkers crossing staged as the scene stages it (calm site, the
raised leaf, no raiders), one colonist ordered from the south bank to the plot, then his job, destination, next cell and
planned path read with jawa/read_paths every 300 ticks while he stands. Visit 1 experiment (2026-12-07): does the pather
route him over the RAISED drawbridge (he waits at its hinge square, 68,59), or into the water? Not a check; no row."""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 6))
NS = os.path.join(ROOT, "src", "RimMandrake", "FlowWorks", "northstar")
for p in (NS, os.path.join(ROOT, "src", "RimMandrake", "Utils"), os.path.join(ROOT, "src", "RimMandrake", "Utils", "modcheck")):
    sys.path.insert(0, p)
import concept_scenes as C  # noqa: E402
import validation_core as V  # noqa: E402
import test_site_saves as T  # noqa: E402

out = sys.argv[1]
raised = "--lowered" not in sys.argv
B = V.Bridge()
res = {"calls": [], "raised": raised, "reads": []}
try:
    loaded = T.load_site(B.call, "calm")
    res["site"] = loaded.get("verified")
    S = C._Stage(B, res, "exp_moat_path")
    G = C._moat_stage(S, raised=raised, raiders=False)
    bank, plot = G["raiders_at"][0], (G["col"][0], G["col"][1] + 1)
    if "--leaf-column" in sys.argv:     # start and target in the leaf's own column (x of G['deck'])
        bank, plot = (G["deck"][0], bank[1]), (G["deck"][0], plot[1])
    res["bank"], res["plot"] = bank, plot
    w = S.pawn("Colonist", bank, "player")
    res["leaf"] = S.sc(C.DPROOF, "ProofLeaf", "%d,%d" % G["deck"])
    # as _mw_cross: ordered once the mod's reach labels say he can reach the plot (else the Goto is dropped)
    reach = []

    def open_():
        reach.append(S.sc(C.WALLREACH, "ProofReachPair", "%s;%d,%d" % (w.replace("Human", ""), plot[0], plot[1])))
        return "canReach=True" in reach[-1]
    res["reachAfter"] = C._poll_ticks(S, open_, C.MW_REACH_TICKS, step=30)
    res["reach"] = reach[-1] if reach else None
    res["order"] = S.call("jawa/order_pawn", pawnId=w, x=plot[0], z=plot[1], waitTicks=0, draft=True)
    fields = ["Position", "jobs.curJob.def", "pather.destination", "pather.nextCell", "pather.moving",
              "pather.curPath.nodes", "pather.curPath.curNodeIndex", "pather.lastPathedTargetPosition"]
    for k in range(8):
        S.ticks(300)
        r = B.call("jawa/read_paths", reads=json.dumps([{"of": "thing:%s" % w, "path": f} for f in fields]))
        vals = {v.get("path"): (v.get("state"), str(v.get("v"))[:400]) for v in (r.get("values") or [])}
        res["reads"].append({"tick": (k + 1) * 300, "vals": vals})
        print((k + 1) * 300, json.dumps(vals)[:900])
    res["cells"] = S.cells([(68, 59), (68, 60), (68, 61), (67, 59), (69, 59), (67, 60), (69, 60)])
    things = B.call("jawa/list_things", rect="67,58,3,8", limit=40)
    res["things"] = [(t.get("defName"), t.get("x"), t.get("z"), t.get("id")) for t in (things.get("things") or [])]
    print("things", res["things"])
    pr = B.call("jawa/read_paths", rect="68,58,1,8", path="map.pathing.Normal.pathGrid.pathGrid[cell]")
    res["pathcost"] = [(v.get("of"), v.get("state"), v.get("v")) for v in (pr.get("values") or [])]
    print("pathcost", res["pathcost"] or str(pr)[:300])
    S.restore_settings()
finally:
    try:
        T.load_site(B.call, "calm")
    except Exception as e:  # noqa: BLE001
        res["reload_error"] = repr(e)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, default=str, indent=1)
