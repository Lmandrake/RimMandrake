#!/usr/bin/env python3
"""Live scene (kind A): a shut sluice seals the edge its panel stands on; its own square holds its body's level.

RIMMANDRAKE_SEAL_SLUICE_AT_ITS_PANEL_NOT_ITS_SQUARE (inside RIMMANDRAKE_MEND_FLOWWORKS_LIQUID_RULES_FIVE_OLD_DEFECTS). His look
2026-11-14: "where the Sluice Gate stands, it kept it at water level 0.0 nonsensically"; his walk 2026-11-20: with one side drained
the gate square kept its water. Before the fix a shut sluice sealed its whole square (RM_FlowKernel.sealedCell): no water ever
entered or left it. Now it seals one edge (RM_FlowKernel.sealPanel, RM_PitTrapMath.PanelSealsStep) and its square is a square of
the body behind the panel. Offline: SelfTest FlowKernelFuzz.SluicePanelSealsItsEdge ("Sluice_panel_seals_its_edge_not_its_square");
this scene's own verdicts: selftest_live_sluice_panel_seal.py (a fake bridge, each forbidden effect planted).
Red on the old build: design/concepts/FlowWorks/version/evidence/sluice_panel_seal_20261128 (the gate square read 0.0 between two
1.5 m sides; this scene's SLUICE_gate_square_holds_its_body_level row reads exactly that).

Contract.
- claim: in a 1-wide 2 m north-south trench with a shut sluice in the middle square, (a) the gate square, emptied, takes water
  from one side and stands at that side's level while the other side keeps 1.5 m; (b) that side drained, the gate square drains
  with it while the other side keeps 1.5 m; (c) lifted, the five squares stand at one level.
- entry point: the mod's own flow pulses during each wait (the scene sets water with ProofFillRect and calls nothing in the pulse).
- valid opportunity: five dug squares at depth 4 (2 m) read back, the sluice stands on the middle square and reads lowered
  (ProofSetGate), the fill reads back 1.5 m on the four side squares.
- success: each of (a), (b), (c) within 1 cm (one dL rounding is 0.05 mm).
- forbidden effects: water lost or made beyond TOL_M over the five squares in (a) and (c) (the row FAILs; its detail
  "water" holds the total, the want and the tolerance). An exception from a read is could-not-look: UNMEASURED.
- end: rows written to the out file; the plot reset (ProofResetRect) in finally.

Usage (Windows python, a game in Playing or --fresh-map):
  python.exe src/RimMandrake/FlowWorks/northstar/live_sluice_panel_seal.py <out.json> [--fresh-map | --site-save calm] [--origin X,Z] [--plant nolift]
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (could not look; the reason is in the row).
--plant nolift (or scene_plants.PLANTS holding "sluice_nolift", the red-seen patch): the known-bad state for bar
sluice_drains_on_command (its red: "opening the gate changes its sprite but the moat stays full"): step (c) leaves the sluice
lowered, so the full side keeps 1.5 m and SLUICE_lifted_levels_all_five must FAIL.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))

DEPTH = 4         # notches: 2 m
FULL_M = 1.5
WAIT = 1000       # ticks: four flow pulses at the shipped 250-tick pulse (the five squares settle in one or two)
TOL_M = 0.01
DOORS = "RimMandrake.FlowWorks.RM_FlowDoorRules"


SHEET_SET = "RimMandrake.FlowWorks.Sheet.RM_SheetSettings"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--fresh-map", action="store_true")
    ap.add_argument("--site-save", default=None, help="a clean saved site (test_site_saves.py, e.g. calm) to load first: "
                    "the current map is whatever the last run left (scene walk 2026-12-15: a walk save's stations)")
    ap.add_argument("--origin", default="60,100")
    ap.add_argument("--plant", choices=("nolift",), default=None)
    a = ap.parse_args(argv)
    import scene_plants as SP    # noqa: E402
    if SP.on("sluice_nolift"):
        a.plant = "nolift"
    import proof_hose as PH    # noqa: E402  (bridge-side import on a live run only)
    B = PH.PB()
    rows = []
    res = {"script": "live_sluice_panel_seal.py", "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "plant": a.plant, "rows": rows}

    def save():
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, default=str)

    def row(rid, st, det):
        rows.append({"id": rid, "status": st, "detail": det})
        print("%-44s %-10s %s" % (rid, st, json.dumps(det, default=str)[:500]), flush=True)
        save()

    def call(tool, **kw):
        return B.call(tool, **kw) or {}

    def sc(cls, method, args):
        r = call("jawa/static_call", type=cls, method=method, args=args)
        return str(r.get("result") or r.get("error") or r)

    if a.site_save:
        sys.path.insert(0, os.path.join(HERE, "..", "..", "Utils", "modcheck"))
        import test_site_saves as TSS    # noqa: E402
        loaded = TSS.load_site(B.call, a.site_save)
        res["site_save"] = {k: loaded.get(k) for k in ("site", "save", "load_s", "ready_s", "verified", "problems")}
        if not loaded.get("verified"):
            row("SLUICE_site", "UNMEASURED", {"why": "the saved site did not load clean", "site": res["site_save"]})
            return 2
    if a.fresh_map:
        call("rimworld/go_to_main_menu")
        call("rimworld/start_debug_game_ready", readiness="mapData", pauseIfNeeded=True, timeoutMs=280000)
    import validation_core as V    # noqa: E402
    if not V._wait_playing(B, leave_s=0)[0]:
        row("SLUICE_site", "UNMEASURED", {"why": "no game reached Playing"})
        return 2
    ox, oz = (int(v) for v in a.origin.split(","))
    trench = [(ox, oz + i) for i in range(5)]
    gate = trench[2]
    south, north = trench[:2], trench[3:]
    rect = (ox - 3, oz - 2, 7, 9)

    def fill(cells, m):
        for c in cells:
            sc("RimMandrake.FlowWorks.RM_SubmergeDraw", "ProofFillRect", "%d,%d,1,1,%s" % (c[0], c[1], m))

    def read():
        r = call("jawa/flowworks_excavation_rect", x=ox, z=oz, w=1, h=5, onlyNonZero=False, includeTerrain=True)
        by = {}
        for q in r.get("rows") or []:
            by[(int(q.get("x")), int(q.get("z")))] = q
        return by

    def metres(by, c):
        q = by.get(c) or {}
        if q.get("waterM") is not None:
            return float(q["waterM"])
        if q.get("dl") is not None:
            return int(q["dl"]) * 0.5 / 20000.0
        return None

    def levels():
        by = read()
        return {"south": [metres(by, c) for c in south], "gate": metres(by, gate), "north": [metres(by, c) for c in north],
                "depth": [(by.get(c) or {}).get("d") for c in trench]}

    def same(xs, v):
        return all(x is not None and abs(x - v) <= TOL_M for x in xs)

    def total(lv):
        """The water over the five squares (metres of one square); None when any square did not read."""
        xs = lv["south"] + [lv["gate"]] + lv["north"]
        return None if any(x is None for x in xs) else sum(xs)

    def kept(before, lv):
        """The contract's forbidden effect: water lost or made beyond TOL_M over the five squares."""
        t = total(lv)
        return {"total": t, "want": before, "tol": TOL_M, "kept": t is not None and abs(t - before) <= TOL_M}

    worst = 2
    # HELD for the run: the canal film (bar canal_film_crops_drink) wets the banks from a canal by design, so with it on the
    # five squares' sum is no conservation law: visit 1 2026-12-07 on ArchBig read 5.737 of 6.0 m with the film on and 6.0
    # exactly with it off, every row PASS (SITE-held, never the sluice's claim). The prior value comes back in finally.
    film = None
    try:
        film = call("jawa/mod_settings_field", typeName=SHEET_SET, field="canalFilmEnabled", action="get").get("value")
        call("jawa/mod_settings_field", typeName=SHEET_SET, field="canalFilmEnabled", action="set", value="False")
        res["held"] = ["canal film (canalFilmEnabled off; prior %s)" % film]
        sc("RimMandrake.FlowWorks.RM_NorthstarProofs", "ProofResetRect", "%d;%d;%d;%d" % rect)
        V.open_sky_site(B, rect)
        call("jawa/destroy_batch", rects="%d,%d,%d,%d" % rect, categories="All")
        call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % rect)
        call("rimworld/pause_game")
        for c in trench:
            call("jawa/flowworks_excavation_drive", x=c[0], z=c[1], deepenLevels=DEPTH, setBodyWaterM=-1, fillInLevels=0)
        call("jawa/spawn_batch", ops="RM_Sluice:%d,%d" % gate, stuff="Steel")
        shut = sc(DOORS, "ProofSetGate", "current|%d,%d|false" % gate)
        lv = levels()
        if any(d != DEPTH for d in lv["depth"]) or "lifted=False" not in shut:
            row("SLUICE_site", "UNMEASURED", {"why": "the trench or the shut sluice did not stage", "levels": lv, "gate": shut})
            return 2
        # (a) both sides 1.5 m, the gate square emptied (ProofFillRect writes a sealed square too)
        fill(south + north, FULL_M)
        fill([gate], 0)
        staged = levels()
        if not same(staged["south"] + staged["north"], FULL_M) or not same([staged["gate"]], 0):
            row("SLUICE_site", "UNMEASURED", {"why": "initial fill did not stage", "levels": staged})
            return 2
        call("rimworld/step_game_ticks", ticks=WAIT)
        lv = levels()
        joined = None
        for side, other in (("south", "north"), ("north", "south")):
            if same(lv[other], FULL_M) and lv["gate"] is not None and lv["gate"] > TOL_M and same(lv[side], lv["gate"]):
                joined = side
        water_a = kept(4 * FULL_M, lv)       # four side squares filled, the gate emptied
        ok_a = joined is not None and water_a["kept"]
        row("SLUICE_gate_square_holds_its_body_level", "PASS" if ok_a else "FAIL",
            {"levels": lv, "joined": joined, "water": water_a,
             "want": "the gate square > 0 and level with one side; the other side 1.5 m; no water lost or made"})
        if not ok_a:
            worst = 1
            return 1
        other = "north" if joined == "south" else "south"
        mine = south if joined == "south" else north
        # (b) the gate's own side drained: the gate square drains with it (his walk 2026-11-20: it kept its water)
        before_gate = lv["gate"]
        fill(mine, 0)
        call("rimworld/step_game_ticks", ticks=WAIT)
        lv2 = levels()
        ok_b = same(lv2[other], FULL_M) and lv2["gate"] is not None and lv2["gate"] < before_gate - TOL_M \
            and same(lv2[joined], lv2["gate"])
        row("SLUICE_gate_square_drains_with_its_side", "PASS" if ok_b else "FAIL",
            {"levels": lv2, "gateBefore": before_gate, "want": "the gate square falls level with its drained side; the other 1.5 m"})
        # (c) lifted: one level over the five squares
        before_lift = total(lv2)
        # --plant nolift: the gate stays lowered (the bar's red, staged through the bridge); the row must read FAIL
        lift = "PLANT nolift: gate left lowered" if a.plant == "nolift" else sc(DOORS, "ProofSetGate", "current|%d,%d|true" % gate)
        call("rimworld/step_game_ticks", ticks=WAIT)
        lv3 = levels()
        allv = lv3["south"] + [lv3["gate"]] + lv3["north"]
        water_c = kept(before_lift, lv3) if before_lift is not None else {"total": None, "kept": False}
        ok_c = all(x is not None for x in allv) and max(allv) - min(allv) <= TOL_M and water_c["kept"]
        row("SLUICE_lifted_levels_all_five", "PASS" if ok_c else "FAIL", {"levels": lv3, "gate": lift, "water": water_c})
        worst = 0 if ok_b and ok_c else 1
        return worst
    except Exception as ex:   # a read that threw: could not look
        row("SLUICE_site", "UNMEASURED", {"why": "exception: %s" % ex})
        return 2
    finally:
        try:
            sc("RimMandrake.FlowWorks.RM_NorthstarProofs", "ProofResetRect", "%d;%d;%d;%d" % rect)
        except Exception:
            pass
        if film is not None:
            call("jawa/mod_settings_field", typeName=SHEET_SET, field="canalFilmEnabled", action="set", value=str(film))
        res["exit"] = worst
        save()


if __name__ == "__main__":
    sys.exit(main())
