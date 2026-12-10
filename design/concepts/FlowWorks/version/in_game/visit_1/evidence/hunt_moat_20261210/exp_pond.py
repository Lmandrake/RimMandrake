#!/usr/bin/env python3
"""exp_pond.py <root> <out.json>: two brim-full 1.5 m dug bodies (a 1x1 pit and a 3x3 pond), canal film as shipped (on).
After two engine pulses reads each body's litres, the mod's climb depth and the reach answer for a colonist on the bank,
then orders him into the pond's middle, into the 1x1 pit, and back out to dry ground, and says where he ended each time.
Sitting probe for the chest-deep lift (WATERED_PIT_water_that_shows_chest_deep_lifts_the_climb); no row."""
import json, os, sys
ROOT = sys.argv[1]
for p in ("src/RimMandrake/FlowWorks/northstar", "src/RimMandrake/Utils", "src/RimMandrake/Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, *p.split("/")))
import concept_scenes as C
import validation_core as V
import test_site_saves as T
out = sys.argv[2]
B = V.Bridge()
res = {"calls": [], "snaps": [], "legs": []}
def rect(x, z, w, h):
    return [(x + i, z + j) for i in range(w) for j in range(h)]
PIT, POND = rect(100, 100, 1, 1), rect(110, 112, 3, 3)
def tick():
    r = B.call("jawa/vitals", action="status")
    return (r.get("state") or {}).get("tick", r.get("ticksGame"))
try:
    T.load_site(B.call, "calm")
    S = C._Stage(B, res, "exp_pond")
    for cells in (PIT, POND):
        S.dig(cells, 3)
        S.fill(cells, 1.5, C.WATER)
    pid = S.pawn("Colonist", (105, 106), "player")
    n = pid.replace("Human", "")
    def where():
        p = next((q for q in B.call("jawa/site_state").get("pawns") or [] if q.get("id") == pid), {})
        return (p.get("x"), p.get("z")), p.get("job")
    def snap(tag):
        row = {"t": tick(), "tag": tag, "at": where()}
        for name, cells, tgt in (("pit1x1", PIT, PIT[0]), ("pond3x3", POND, (111, 113))):
            dl = [v for v in S.dl(cells) if v is not None]
            pk = S.sc(C.NSP, "ProofClimb", "%d,%d;2" % cells[0])
            row[name] = {"dl_min": min(dl), "dl_max": max(dl), "terrain": [q.get("terrain") for q in S.cells(cells[:1])],
                         "depth": next((x.split("=")[1] for x in pk.split() if x.startswith("depth=")), None),
                         "reach": S.sc(C.WALLREACH, "ProofReachPair", "%s;%d,%d" % (n, tgt[0], tgt[1]))[:70]}
        res["snaps"].append(row); print(json.dumps(row, default=str)[:900]); return row
    snap("staged")
    S.ticks(520); snap("after two pulses")
    def leg(name, to):
        r = S.call("jawa/order_pawn", pawnId=pid, x=to[0], z=to[1], waitTicks=0, draft=True)
        said = C._order_said(r, pid)
        k = 0; at = where()
        while k < 900 and tuple(at[0]) != tuple(to):
            S.ticks(30); k += 30; at = where()
        row = {"leg": name, "to": to, "orderSaid": said, "ended": at, "ticks": k, "arrived": tuple(at[0]) == tuple(to), "t": tick()}
        res["legs"].append(row); print(json.dumps(row, default=str)[:500]); return row
    leg("into the 3x3 pond's middle", (111, 113))
    res["shot"] = B.call("jawa/take_screenshot", fileName=sys.argv[3] if len(sys.argv) > 3 else "HUNT_MOAT_pond")
    leg("out of the pond to dry ground", (105, 106))
    leg("into the 1x1 pit", PIT[0])
    leg("out of the pit to dry ground", (105, 106))
    snap("end")
finally:
    try:
        T.load_site(B.call, "calm")
    except Exception as e:  # noqa: BLE001
        res["reload_error"] = repr(e)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, default=str, indent=1)
