#!/usr/bin/env python3
"""exp_film.py <root> <out.json> [--film on|off] [--water M] [--delay N] [--watch T] [--step K] [--shot PATH] [--save NAME]
The sc_moat_walkers raised-leaf crossing staged as the scene stages it, ONE thing changed per run. Before the walker is
spawned the clock runs --delay ticks (so he arrives after the first engine pulse); every --step ticks the ring's litres, the
mod's own reach answer bank->water and water->plot, and the walker's square and job are read. Sitting probe; no row."""
import json, os, sys
ROOT = sys.argv[1]
for p in ("src/RimMandrake/FlowWorks/northstar", "src/RimMandrake/Utils", "src/RimMandrake/Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, *p.split("/")))
import concept_scenes as C
import validation_core as V
import test_site_saves as T

out = sys.argv[2]
def opt(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default
film, water = opt("--film"), opt("--water")
delay, watch, step = int(opt("--delay", "0")), int(opt("--watch", "700")), int(opt("--step", "10"))
B = V.Bridge()
res = {"calls": [], "film": film, "water": water, "delay": delay, "snaps": []}
PROBE = [(66, 60), (67, 60), (68, 60), (69, 60), (66, 61), (66, 63), (68, 63)]
def tick():
    r = B.call("jawa/vitals", action="status")
    return (r.get("state") or {}).get("tick", r.get("ticksGame"))
try:
    loaded = T.load_site(B.call, "calm")
    res["site"] = loaded.get("verified")
    S = C._Stage(B, res, "exp_film")
    if water:
        C.MOAT_WATER_M = float(water)
    if film:
        S.setting("canalFilmEnabled", film == "on", C.SHEET_SET)
    res["filmSetting"] = B.call("jawa/mod_settings_field", typeName=C.SHEET_SET, field="canalFilmEnabled", action="get").get("value")
    G = C._moat_stage(S, raised=True, raiders=False)
    bank, plot = G["raiders_at"][0], (G["col"][0], G["col"][1] + 1)
    ref = G["colonist"]                                  # any person (K=2) for the reach reads before the walker exists
    res["rowkeys"] = sorted((S.cells([PROBE[0]])[0] or {}).keys())
    res["pocket"] = S.sc(C.NSP, "ProofClimb", "66,60;2")
    res["mask"] = S.sc(C.NSP, "ProofClimb", "mask:66,60;2")
    w = [None]
    def snap(tag):
        t = tick()
        dl = S.dl(PROBE)
        pid = w[0]
        row = {"t": t, "tag": tag, "dl": dl}
        if pid:
            n = pid.replace("Human", "")
            row["in"] = S.sc(C.WALLREACH, "ProofReachPair", "%s;66,60" % n)[:60]        # bank -> water
            row["in68"] = S.sc(C.WALLREACH, "ProofReachPair", "%s;68,60" % n)[:60]
            row["plot"] = S.sc(C.WALLREACH, "ProofReachPair", "%s;%d,%d" % (n, plot[0], plot[1]))[:60]
            p = next((q for q in B.call("jawa/site_state").get("pawns") or [] if q.get("id") == pid), {})
            row["at"], row["job"] = (p.get("x"), p.get("z")), p.get("job")
            if p.get("x") is not None:
                row["swim"] = S.sc(C.SWIMP, "ProofSwim", "%d,%d" % (p["x"], p["z"]))[-110:]
        row["pocket"] = S.sc(C.NSP, "ProofClimb", "66,60;2")[:160]
        res["snaps"].append(row)
        print(json.dumps(row, default=str)[:560])
    snap("staged")
    k = 0
    while k < delay:
        S.ticks(step); k += step
        snap("pre")
    w[0] = S.pawn("Colonist", bank, "player")
    reach = []
    def open_():
        reach.append(S.sc(C.WALLREACH, "ProofReachPair", "%s;%d,%d" % (w[0].replace("Human", ""), plot[0], plot[1])))
        return "canReach=True" in reach[-1]
    res["reachAfter"] = C._poll_ticks(S, open_, C.MW_REACH_TICKS, step=30)
    res["reach"] = reach[-1] if reach else None
    r = S.call("jawa/order_pawn", pawnId=w[0], x=plot[0], z=plot[1], waitTicks=0, draft=True)
    res["orderSaid"] = C._order_said(r, w[0])
    snap("ordered")
    k = 0
    arrived = False
    while k < watch and not arrived:
        S.ticks(step); k += step
        snap("watch")
        arrived = C._mw_in_plot(G, tuple(res["snaps"][-1].get("at") or (None, None))) if res["snaps"][-1].get("at", (None,))[0] is not None else False
    res["arrived"] = arrived
    res["final"] = res["snaps"][-1]
    if opt("--shot"):
        res["windows"] = B.call("jawa/window_list_close", action="list")
        res["shot"] = B.call("jawa/take_screenshot", fileName=opt("--shot"))
    if opt("--save"):
        res["save"] = B.call("rimworld/save_game", saveName=opt("--save"))
    S.restore_settings()
finally:
    if "--keep" not in sys.argv:
        try:
            T.load_site(B.call, "calm")
        except Exception as e:  # noqa: BLE001
            res["reload_error"] = repr(e)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, default=str, indent=1)
    print("SUMMARY", json.dumps({k: res.get(k) for k in ("film", "filmSetting", "water", "delay", "reachAfter", "reach", "orderSaid", "arrived", "rowkeys", "pocket", "mask")}, default=str)[:900])
