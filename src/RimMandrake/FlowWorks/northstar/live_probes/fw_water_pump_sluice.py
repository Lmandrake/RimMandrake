"""FLOWWORKS water-fix live check, rows A1 of FLOWWORKS_PUMP_FIX_D1_CANAL_STALLS and FLOWWORKS_SLUICE_FIX_BELOW_SOURCE_LUCK (2026-10-16).

  python.exe src/RimMandrake/FlowWorks/northstar/live_probes/fw_water_pump_sluice.py OUT_DIR [pump|sluice|all] [PUMP_ORIGIN x,z]
  (bridge held; the `river` test site loaded, no colonists needed; time only through jawa/safe_advance, 250-tick chunks)

PUMP: a dry 8-cell D=1 canal (no natural source anywhere near: plot far from the river) with a powered RM_LiquidPump on its
  north side pouring from a Dump tank filled to 100%. Bar: every canal cell reaches F=1 (far end included).
  Old kernel: wet-first inlet held a driver-fed D=1 run at 1,0,0,0 for ever.
SLUICE: a canal dug from the river's east bank (head cell touches river water) east along z=14 then south into the south-edge
  sink band (edge distance <= 9). RM_Sluice (shut) at the middle of the east leg. Bar: every cell ABOVE the gate fills (F=1).
  Control: reading the cells below the gate is recorded, not scored.
Exit 0 = every row PASS; 1 = any FAIL; 2 = any UNMEASURED (or no rows).
"""
import argparse
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
NORTHSTAR = os.path.join(HERE, "..")
if NORTHSTAR not in sys.path:
    sys.path.insert(0, NORTHSTAR)

PROMO = "RimMandrake.FlowWorks.RM_PromotionProofs"
NS_PROOF = "RimMandrake.FlowWorks.RM_NorthstarProofs"


def parse_fluid_row(txt, cells):
    out = {}
    for tok in (txt.split(" ", 3)[3] if txt.count(" ") >= 3 else "").split(";"):
        if ":" not in tok:
            continue
        xz, rest = tok.split(":", 1)
        parts = rest.split("/", 3)
        if len(parts) < 2:
            continue
        try:
            x, z = map(int, xz.split(","))
            out[(x, z)] = (int(parts[0]), int(parts[1]))
        except ValueError:
            continue
    return [out.get(tuple(c), (None, None))[1] for c in cells], [out.get(tuple(c), (None, None))[0] for c in cells]


def run(B, V, PH, out_dir=".", only="all", pump_origin=(30, 150), take_shots=True):
    os.makedirs(out_dir, exist_ok=True)
    res = {"script": "fw_water_pump_sluice.py", "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": []}
    rows = res["rows"]

    def call(t, **k):
        return B.call(t, **k) or {}

    def row(rid, st, det):
        rows.append({"id": rid, "status": st, "detail": det})
        print(rid, st, json.dumps(det, default=str)[:300], flush=True)

    def adv(n):
        r = call("jawa/safe_advance", ticks=n)
        return bool(r.get("success") and r.get("executed") == n and not r.get("triggers"))

    def tick():
        return call("rimworld/get_game_info").get("ticksGame")

    def fill_row(cells):
        xs, zs = [c[0] for c in cells], [c[1] for c in cells]
        r = call("jawa/static_call", type=PROMO, method="ProofFluidRow",
                 args="%d,%d,%d,%d" % (min(xs), min(zs), max(xs) - min(xs) + 1, max(zs) - min(zs) + 1))
        txt = str(r.get("result") or "") if r.get("success") is not False else ""
        return parse_fluid_row(txt, cells)

    def shot(name, rect, root=9.0):
        if not take_shots:
            return
        call("jawa/clear_ui", all=True)
        cx, cz = rect[0] + rect[2] // 2, rect[1] + rect[3] // 2
        call("rimworld/jump_camera_to_cell", x=cx, z=cz)
        call("rimworld/set_camera_zoom", rootSize=root)
        call("rimworld/jump_camera_to_cell", x=cx, z=cz)
        time.sleep(2.0)
        r = call("jawa/take_screenshot", fileName=name)
        src = r.get("filePath")
        for _ in range(20):
            if src and os.path.exists(src):
                break
            time.sleep(0.5)
        if src and os.path.exists(src):
            dst = os.path.join(out_dir, name + ".png")
            shutil.copyfile(src, dst)
            res.setdefault("shots", []).append(dst)

    def watch(cells, label, n=14, stop_full=True):
        seq = []
        for i in range(n):
            ok = adv(250)
            f, _ = fill_row(cells)
            seq.append({"tick": tick(), "fills": f, "ok": ok})
            print(label, i, seq[-1]["tick"], f, flush=True)
            if stop_full and all(v == 1 for v in f):
                break
        return seq

    def dump():
        with open(os.path.join(out_dir, "pump_sluice_result_%s.json" % (only or "all")), "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, default=str)

    # ============================================================ PUMP
    ox, oz = pump_origin
    canal = [(ox + 2 + k, oz + 6) for k in range(8)]
    pump, battery = (ox + 3, oz + 7), (ox + 4, oz + 7)
    pipes, tank = [(ox + 3, oz + 8), (ox + 3, oz + 9)], (ox + 3, oz + 10)
    rect = (ox - 2, oz, 16, 14)
    if only == "sluice":
        pass
    elif not V.prepare_site(B, rect, rows, "PUMP_site_ready"):
        row("PUMP_canal_fills", "UNMEASURED", {"why": "site not ready"})
    else:
        for c in canal:
            call("jawa/flowworks_excavation_drive", x=c[0], z=c[1], deepenLevels=1, setBodyWaterM=-1)
        ops = ["RM_LiquidPump:%d,%d" % pump, "Battery:%d,%d" % battery] + ["RM_UniversalPipe:%d,%d" % p for p in pipes] + \
              ["RM_LiquidTank:%d,%d" % tank]
        bb = call("jawa/build_batch", ops=";".join(ops), faction="player", wipeExisting=False)
        adv(2)
        lt = call("jawa/list_things", defName="Battery", rect="%d,%d,1,2" % battery, limit=2)
        bid = ((lt.get("things") or [{}])[0]).get("id")
        if bid is not None:
            call("jawa/battery_set", thing=bid, mode="setPct", value=1.0)
        pw = PH._powered(B, pump)
        ft = B.hp("filltank:%d,%d=%s,120000" % (tank + (PH.LIQUID_WATER,))) or {}   # UNITS (10,000 = one world level), not percent: 8 levels needed
        # set the tank to Dump through the real gizmo (as fw_live_checks.set_job)

        def gizmo_to(cell, prefix, want):
            call("rimworld/set_god_mode", enabled=True)
            try:
                call("rimworld/clear_selection")
                call("rimworld/click_cell", x=cell[0], z=cell[1])
                for _ in range(6):
                    gz = (call("rimworld/list_selected_gizmos") or {}).get("gizmos") or []
                    g = next((q for q in gz if str(q.get("label") or "").startswith(prefix)), None)
                    if g is None:
                        return False
                    if g.get("label") == want:
                        return True
                    call("rimworld/execute_gizmo", gizmoId=g.get("gizmoId") or g.get("id"))
                return False
            finally:
                call("rimworld/set_god_mode", enabled=False)
                call("rimworld/clear_selection")

        job_ok = gizmo_to(tank, "Job:", "Job: Dump")
        pr = call("jawa/static_call", type=NS_PROOF, method="ProofPump", args="%d,%d;pour" % pump)
        pour_ok = pr.get("success") is True and "pour=True" in str(pr.get("result") or "")
        res["pump_setup"] = {"build": {k: bb.get(k) for k in ("success", "built", "failed")}, "powered_after": pw,
                             "filltank": ft.get("units"), "job_dump": job_ok, "proof_pour": pr.get("result")}
        f0, d0 = fill_row(canal)
        shot("pump_before", (ox - 2, oz + 2, 16, 10))
        seq = watch(canal, "PUMP", 16)
        shot("pump_after", (ox - 2, oz + 2, 16, 10))
        units = PH._tank(B, tank).get("units")
        res["pump_seq"] = seq
        pre = None if (pw is not None and job_ok and pour_ok and ft.get("success") is True and all(d == 1 for d in d0)) else \
            "precondition: powered %s job %s pour %s filltank %s depth %s" % (pw, job_ok, pour_ok, ft.get("success"), d0)
        full = bool(seq) and all(v == 1 for v in seq[-1]["fills"])
        if pre is None and (not seq or any(v is None for v in seq[-1]["fills"])):
            pre = "fill read returned no value for a canal cell (instrument blind, not a FAIL): %s" % (seq[-1]["fills"] if seq else None)
        if pre is None and not (bb.get("success") and not bb.get("failed")):
            pre = "build_batch did not place the rig cleanly: %s" % {k: bb.get(k) for k in ("success", "built", "failed")}
        row("PUMP_D1_canal_fills_far_end", "UNMEASURED" if pre else ("PASS" if full else "FAIL"),
            {"pre": pre, "start": f0, "end": seq[-1]["fills"] if seq else None, "ticks": len(seq) * 250,
             "tankUnitsAfter": units, "setup": res["pump_setup"]})
    dump()

    if only == "pump":
        res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        dump()
        return V.rows_exit(rows)
    # ============================================================ SLUICE
    srect = (28, 2, 20, 16)
    head = [(30 + k, 14) for k in range(15)]            # x=30..44 along z=14 (river water at x=29)
    leg = [(44, z) for z in range(13, 5, -1)]           # south leg into the edge band (z<=9 is a sink)
    canal2 = head + leg
    GATE = (36, 14)
    call("jawa/clear_area", rect="%d,%d,%d,%d" % srect, dryRun=False)
    call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % srect)
    call("jawa/set_terrain_batch", ops="Soil:30,2,18,16")
    for c in canal2:
        call("jawa/flowworks_excavation_drive", x=c[0], z=c[1], deepenLevels=1, setBodyWaterM=-1)
    cls = call("jawa/flowworks_body_report", x=29, z=14, classify=True)
    res["sluice_body"] = cls.get("body")
    sb = call("jawa/build_batch", ops="RM_Sluice:%d,%d" % GATE, faction="player", stuff="WoodLog", wipeExisting=False)
    adv(2)
    lt = call("jawa/list_things", rect="%d,%d,1,1" % GATE, limit=10, includePawns=False)
    res["sluice_build"] = {"success": sb.get("success"), "failed": sb.get("failed"),
                           "things": [t.get("def") or t.get("defName") for t in lt.get("things") or []]}
    ex = call("jawa/flowworks_excavation_report", x=GATE[0], z=GATE[1])
    res["gate_report"] = ex
    shot("sluice_before", (28, 6, 20, 12), 10.0)
    seq = watch(canal2, "SLUICE", 24, stop_full=False)
    shot("sluice_after", (28, 6, 20, 12), 10.0)
    res["sluice_seq"] = seq
    above = [i for i, c in enumerate(canal2) if c[0] < GATE[0] and c[1] == 14]
    below = [i for i, c in enumerate(canal2) if i not in above and c != GATE]
    last = seq[-1]["fills"] if seq else []
    has_river = bool(res["sluice_body"])
    has_gate = "RM_Sluice" in str(res["sluice_build"]["things"]) or "Sluice" in str(res["sluice_build"]["things"])
    blind = (not last) or any(last[i] is None for i in above)   # an unread cell is UNMEASURED, never a FAIL or PASS
    ok = (not blind) and all(last[i] == 1 for i in above)
    row("SLUICE_above_shut_gate_fills", "UNMEASURED" if (not has_river or not has_gate or blind) else ("PASS" if ok else "FAIL"),
        {"above_cells": [canal2[i] for i in above], "above_fills": [last[i] for i in above] if last else None,
         "below_fills_not_scored": [last[i] for i in below] if last else None,
         "gate_fill": last[canal2.index(GATE)] if last else None, "ticks": len(seq) * 250,
         "has_river": has_river, "build": res["sluice_build"]})
    res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    dump()
    return V.rows_exit(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir", nargs="?", default=".", help="output directory for JSON results and screenshots")
    ap.add_argument("mode", nargs="?", default="all", choices=("pump", "sluice", "all"), help="which check to run")
    ap.add_argument("pump_origin", nargs="?", default="30,150", help="pump site origin X,Z")
    a = ap.parse_args(argv)
    origin = tuple(int(v) for v in a.pump_origin.split(","))
    import proof_hose as PH  # noqa: E402  (bridge-side imports only on a live run)
    return run(PH.PB(), PH.V, PH, out_dir=a.out_dir, only=a.mode, pump_origin=origin)


if __name__ == "__main__":
    sys.exit(main())
