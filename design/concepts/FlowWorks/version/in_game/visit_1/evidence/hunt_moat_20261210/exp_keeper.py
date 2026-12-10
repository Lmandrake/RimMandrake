#!/usr/bin/env python3
"""exp_keeper.py <root> <out.json>: load the keeper save of the failing moment (old build: the colonist stood on the bank
in Wait) on the running build, read the moat and the reach answer, order him across again and watch. Sitting probe."""
import json, os, sys
ROOT = sys.argv[1]
for p in ("src/RimMandrake/FlowWorks/northstar", "src/RimMandrake/Utils", "src/RimMandrake/Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, *p.split("/")))
import concept_scenes as C
import validation_core as V
import test_site_saves as T
out = sys.argv[2]
B = V.Bridge()
res = {"calls": [], "snaps": []}
PROBE = [(66, 60), (67, 60), (68, 60), (69, 60), (66, 61), (66, 63), (68, 63)]
def tick():
    r = B.call("jawa/vitals", action="status")
    return (r.get("state") or {}).get("tick", r.get("ticksGame"))
try:
    rec = T.load_site(B.call, "calm", name="HUNT_MOAT_anchor_stop", check=False)
    res["load"] = {k: rec.get(k) for k in ("verified", "problems", "load_s")}
    print("load", json.dumps(res["load"], default=str)[:400])
    S = C._Stage(B, res, "exp_keeper")
    G = C._moat_geom()
    plot = (G["col"][0], G["col"][1] + 1)
    pawns = [q for q in B.call("jawa/site_state").get("pawns") or [] if q.get("faction") == "PlayerColony" and q.get("x") is not None]
    ed = min(pawns, key=lambda q: abs(q["x"] - 66) + abs(q["z"] - 59))
    res["walker"] = ed
    print("walker", json.dumps(ed)[:300])
    pid = ed["id"]; n = pid.replace("Human", "")
    def snap(tag):
        p = next((q for q in B.call("jawa/site_state").get("pawns") or [] if q.get("id") == pid), {})
        row = {"t": tick(), "tag": tag, "dl": S.dl(PROBE), "at": (p.get("x"), p.get("z")), "job": p.get("job"),
               "in": S.sc(C.WALLREACH, "ProofReachPair", "%s;66,60" % n)[:60], "in68": S.sc(C.WALLREACH, "ProofReachPair", "%s;68,60" % n)[:60],
               "plot": S.sc(C.WALLREACH, "ProofReachPair", "%s;%d,%d" % (n, plot[0], plot[1]))[:60],
               "pocket": S.sc(C.NSP, "ProofClimb", "66,60;2")[:160]}
        if p.get("x") is not None:
            row["swim"] = S.sc(C.SWIMP, "ProofSwim", "%d,%d" % (p["x"], p["z"]))[-110:]
        res["snaps"].append(row)
        print(json.dumps(row, default=str)[:520])
        return row
    snap("loaded")
    S.ticks(70); snap("after70")      # one swim refresh (tick % 60 == 11) on the running build
    r = S.call("jawa/order_pawn", pawnId=pid, x=plot[0], z=plot[1], waitTicks=0, draft=True)
    res["orderSaid"] = C._order_said(r, pid)
    shot = False
    arrived = False
    k = 0
    while k < 900 and not arrived:
        S.ticks(10); k += 10
        row = snap("watch")
        at = row["at"]
        if not shot and at[1] in (61, 62):
            res["shot"] = B.call("jawa/take_screenshot", fileName="HUNT_MOAT_swimmer_fixed")
            shot = True
        arrived = at[0] is not None and C._mw_in_plot(G, tuple(at))
    res["arrived"] = arrived
finally:
    try:
        T.load_site(B.call, "calm")
    except Exception as e:  # noqa: BLE001
        res["reload_error"] = repr(e)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, default=str, indent=1)
    print("SUMMARY", json.dumps({k: res.get(k) for k in ("load", "orderSaid", "arrived", "reload_error")}, default=str)[:600])
