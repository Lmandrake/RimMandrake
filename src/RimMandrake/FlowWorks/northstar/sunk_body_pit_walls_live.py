#!/usr/bin/env python3
"""sunk_body_pit_walls_live.py -- the in-game check of RIMMANDRAKE_SHIFT_SUNK_BODY_OFF_THE_EAST_PIT_WALL (unrun.jsonl; check
family PIT_LOOK_1114_LIVE): a body lying in a pit's wall column is drawn inside the pit's water squares, never over the wall.

    python.exe src/RimMandrake/FlowWorks/northstar/sunk_body_pit_walls_live.py --out <json>   (bridge held, flowworks_list)

CONTRACT (kind A, two rows; stated before the first run)
  claim     a downed colonist on the east column square of a 3 x 3 pit (4 m dug, 2 m of water) and one on its west column
            square are each drawn with the whole lying picture inside the pit (RM_PitDrawMath.LyingInsideX through
            RM_PitDepthDraw: the picture's end on the pit edge, never past it).
  entry     the calm site's far corner, cleared and Soil; the pit dug by the engine's driver (jawa/flowworks_excavation_drive),
            the water written by RM_SubmergeDraw.ProofFillRect; two colonists spawned (jawa/spawn_pawn) and laid down by
            Anesthetic (no wounds); the mod decides where each is drawn.
  valid     the nine squares read dug with water; each colonist reads lying (RM_SubmergeDraw.ProofPawnCutId lying=True) on its
            square.
  success   per body: its drawn x (jawa/thing_read DrawPos) less and plus the lying half-length (RM_PitDrawMath
            .LyingHalfLength, 0.75) lies within the pit's x span (194.0 .. 197.0), to 0.01.
  forbidden none beyond the success read.
  end       60 ticks after the downing (the draw is read paused).
Before the fix (85d0fb5023's parent) the east body was drawn at its square's centre, 196.5, so its east end, 197.25, lay
over the wall: that row would read FAIL.

Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validation_v2 as V2  # noqa: E402

SUB = "RimMandrake.FlowWorks.RM_SubmergeDraw"
X0, Z0, P = 194, 200, 3                 # the pit: x 194..196, z 200..202
SITE = (X0 - 3, Z0 - 3, P + 6, P + 6)
DEPTH_NOTCHES, WATER_M = 8, 2.0         # 4 m dug (a notch is 0.5 m), 2 m of water
HALF = 0.75                             # RM_PitDrawMath.LyingHalfLength
BODIES = {"east": (X0 + P - 1, Z0 + 1), "west": (X0, Z0 + 1)}


def inside(x, half=HALF, lo=X0, hi=X0 + P, tol=0.01):
    """True when a lying picture centred on x lies within [lo, hi] (pure)."""
    return x - half >= lo - tol and x + half <= hi + tol


def _kv(text):
    return dict(p.split("=", 1) for p in str(text).split() if "=" in p)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-site", action="store_true")
    a = ap.parse_args(argv)
    import test_site_saves as TSS
    B = V2.RealBridge()
    L = V2.Live(B)
    res = {"script": __file__, "started": time.time(), "pit": [X0, Z0, P], "bodies": BODIES}
    try:
        if not a.no_site:
            site = TSS.load_site(B.call, "calm")
            res["site"] = {k: site.get(k) for k in ("save", "verified", "problems")}
            if not site.get("verified"):
                raise V2.Abort("SITE: calm site did not load clean: %s" % site.get("problems"))
        rect = "%d,%d,%d,%d" % SITE
        for p in (B.call("jawa/list_pawns", rect=rect, limit=50) or {}).get("pawns") or []:
            pid = p.get("id") or p.get("thingId") or p.get("pawnId")
            if pid:
                B.call("jawa/pawn_force_incapacitate", pawn=str(pid), action="vanish")
        B.call("jawa/destroy_batch", rects=rect, categories="All")
        B.call("jawa/set_terrain_batch", ops="Soil:" + rect)
        B.call("jawa/set_fog", action="unfog", rect=rect)
        B.call("jawa/weather_set", weather="Clear", lockWeather=True)
        B.call("rimworld/pause_game", pause=True)
        for i in range(P):
            for j in range(P):
                r = B.call("jawa/flowworks_excavation_drive", x=X0 + i, z=Z0 + j, deepenLevels=DEPTH_NOTCHES, setBodyWaterM=-1, fillInLevels=0)
                if not r.get("success"):
                    raise V2.Abort("HARNESS: dig (%d,%d): %s" % (X0 + i, Z0 + j, str(r)[:200]))
        f = B.call("jawa/static_call", type=SUB, method="ProofFillRect", args="%d,%d,%d,%d,%g" % (X0, Z0, P, P, WATER_M)) or {}
        res["fill"] = str(f.get("result") or f)[:300]
        ex = B.call("jawa/flowworks_excavation_rect", x=X0, z=Z0, w=P, h=P) or {}
        cells = ex.get("rows") or []
        res["pit_read"] = cells[:9]
        good = [c for c in cells if c.get("d") == DEPTH_NOTCHES and (c.get("dl") or 0) > 0 and c.get("fluid") == "RM_Fluid_Water"]
        if len(good) != P * P:
            raise V2.Abort("SITE: %d of %d pit squares read dug %d notches with water: %s" % (len(good), P * P, DEPTH_NOTCHES, str(ex)[:300]))
        pids = {}
        for side, (x, z) in BODIES.items():
            r = B.call("jawa/spawn_pawn", kindDef="Colonist", x=x, z=z, faction="player", count=1) or {}
            ids = r.get("pawnIds") or r.get("ids") or [p.get("id") for p in (r.get("pawns") or []) if isinstance(p, dict)]
            pid = (ids or [None])[0] or r.get("pawnId") or r.get("id")
            if not pid:
                raise V2.Abort("SITE: no colonist spawned on the %s column: %s" % (side, str(r)[:200]))
            pids[side] = str(pid)
            B.call("jawa/pawn_health", pawn=str(pid), action="add", hediff="Anesthetic", severity=1.0)
        V2._direct_step(B, 60, 120000, "sunk_body_pit_walls")
        res["pawns"] = {}
        for side, pid in pids.items():
            cut = str((B.call("jawa/static_call", type=SUB, method="ProofPawnCutId", args=pid) or {}).get("result") or "")
            # jawa/pawn_get has no drawPos (its position is the cell): read Pawn.DrawPos itself, through the patched
            # Pawn_DrawTracker.DrawPos getter (jawa/thing_read, live 2026-11-29)
            tr = B.call("jawa/thing_read", members="DrawPos", thingIds=pid) or {}
            got = next((r for r in tr.get("rows") or [] if r.get("id") == pid), {})
            m = re.match(r"\(\s*(-?[\d.]+),\s*(-?[\d.]+),\s*(-?[\d.]+)\)", str((got.get("values") or {}).get("DrawPos") or ""))
            pos = {"x": float(m.group(1)), "z": float(m.group(3))} if m else {}
            cell = {"x": got.get("x"), "z": got.get("z")}
            res["pawns"][side] = {"id": pid, "cut": cut[:300], "drawPos": pos, "position": cell}
            if _kv(cut).get("lying") != "True" or (cell.get("x"), cell.get("z")) != BODIES[side] or "x" not in pos:
                L.row("SB_%s_body_inside_the_pit" % side, False, "SITE", "not a lying body on %s: cut %s, cell %s, drawPos %s" % (
                    BODIES[side], cut[:120], cell, pos), status="UNMEASURED")
                continue
            x = float(pos["x"])
            ok = inside(x)
            L.row("SB_%s_body_inside_the_pit" % side, ok, "MOD", "drawn x %.3f: picture %.3f .. %.3f, pit %d .. %d" % (
                x, x - HALF, x + HALF, X0, X0 + P))
    except V2.Abort as ex:
        L.row("SB_staged", False, "SITE" if str(ex).startswith("SITE") else "HARNESS", str(ex), status="UNMEASURED")
    except Exception as ex:                         # noqa: BLE001 - a crash is a row, never a pass
        L.row("SB_staged", False, "HARNESS", "crash: %r" % ex, status="UNMEASURED")
    finally:
        res["rows"] = L.rows
        res["finished"] = time.time()
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1, default=str)
    st = [r["status"] for r in L.rows]
    return 1 if "FAIL" in st else (2 if (not st or "UNMEASURED" in st) else 0)


if __name__ == "__main__":
    sys.exit(main())
