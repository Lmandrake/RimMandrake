#!/usr/bin/env python3
"""tar_sheet_fire_live.py -- Stage 6 check sc_tar_sheet_fire: a lit tar SHEET (a spill on open ground, not a dug channel)
catches and creeps like dry grass, never in a whoosh (bars canal_fire_burns_back, inv_fire).

    python.exe src/RimMandrake/FlowWorks/northstar/tar_sheet_fire_live.py --out <json>     (bridge held, flowworks_list)

Why: the Conductor's call of 2026-11-27 on polish line RIMMANDRAKE_RECORD_TAR_SHEET_FIRE_UNSEEN_OFFLINE (no check saw the tar
sheet's creeping catch in Source/Sheet/RM_SheetFire.cs; sc_canal_fire stages a channel), and the in-game check owed by
RIMMANDRAKE_SLOW_TAR_FIRE_IT_WENT_UP_IN_A_WHOOSH (owner, his walk 2026-11-25: "Tar burns slowly, catches slowly, like dry
grass").

CONTRACT (stated before the first run)
  claim     a fire beside an unlit tar spill does not light it at once (it catches only when vanilla's spread puts a fire on
            it, at dry grass's chance); a lit tar spill creeps to the tar beside it; and a tar strip's fire reaches its far
            end no sooner than the fire of an equal strip of dry grass.
  entry     the calm site, in its far corner (x 186-203, z 192-212, about 100 squares from its three colonists): plants
            cleared, weather Clear locked, the tar laid with RM_SheetProofs.ProofSheetSpill (the sheet's production entry,
            RM_MapComponent_Sheet.Offer) with sheetOverflowEnabled on for the run (it ships off; restored after), the grass
            with jawa/set_plants at growth 1, the fires with jawa/map_fire (vanilla FireUtility.TryStartFireIn). The mod
            decides every catch.
            strip T: tar, 1 x 10 at (190..199, 196), 500 dL a square (2.5 cm; a 1 cm sheet burns out in about 1,200 ticks,
              before the about 1,500 ticks one square takes to light its neighbour, so its front dies by design half the
              time and the run reads the burn-out, not the catch);
            strip G: Plant_Grass, 1 x 10 at (190..199, 202), 6 squares north of T (the unrun item's layout);
            probe: Plant_Grass on (190, 208) beside one tar square on (191, 208).
  valid     every T square reads fluid RM_Fluid_Tar with dl > 0 and every G square holds grass before the light; the probe
            fire stands on its grass square; the west end of each strip is alight after its light.
  success   (a) right after the probe fire spawns (no tick played) the probe's tar square is not burning;
            (b) within 6,000 ticks T's fire reaches its second square (it creeps);
            (c) T's fire reaches its tenth square no sooner than G's (a strip end not reached in 6,000 ticks is never).
  forbidden (a) failing: the tar beside a fire lit at once.
  end       6,000 ticks after the strips' light, or both far ends reached; read every 250 ticks.
  KIND B (stochastic): every catch of tar and grass is a vanilla-chance roll (RM_SheetFluidMath.CreepingCatchChance, about
            4% a 60-tick check; vanilla Fire.TrySpread), and nothing in the scene can hold a roll still without stepping past
            the decision the scene tests. (b) misses on a healthy build when the first square burns out before its one roll
            lands (about 13% at 2.5 cm: 0.96^50; that run reads UNMEASURED, see verdicts); (c) misses when tar's rolls land fast and grass's slow (rare: tar reaching square 10
            in 6,000 ticks needs 9 rolls in about 100 checks). Budget: 3 runs; one SUCCESS passes, with no MOD FAILURE.
Planted (blind challenge cycle 5, lane2/planted_faults.json, built into a DLL and deployed): PF_SHEETFIRE_TAR_FIRE_BESIDE_
LIGHTS_AT_ONCE must FAIL (a); PF_SHEETFIRE_TAR_CATCHES_EVERY_CHECK must FAIL (c) (tar catches every 60-tick check: about
540 ticks to square 10).

Exit 0 PASS (every row), 1 FAIL (a row read the claim false), 2 UNMEASURED (could not stage or read).
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validation_v2 as V2  # noqa: E402

SHEET = "RimMandrake.FlowWorks.Sheet.RM_SheetProofs"
S_SHEET = "RimMandrake.FlowWorks.Sheet.RM_SheetSettings"
TAR = "RM_Fluid_Tar"
X0, N = 190, 10
TAR_Z, GRASS_Z, PROBE_Z = 196, 202, 208
PROBE_GRASS, PROBE_TAR = (X0, PROBE_Z), (X0 + 1, PROBE_Z)
CLEAR = (X0 - 4, TAR_Z - 4, N + 8, PROBE_Z - TAR_Z + 9)       # the cleared rect: a 4-square margin round the strips
SPILL_DL = 500
RACE_TICKS, READ_EVERY = 6000, 250
COLONIST_FAR = 40                                          # no colonist this near the strips (a firefighter would spoil it)


def tar_cells():
    return [(X0 + k, TAR_Z) for k in range(N)]


def grass_cells():
    return [(X0 + k, GRASS_Z) for k in range(N)]


def front(reached, cells):
    """The index of the farthest cell reached (-1: none). Fire reaches a cell only through its neighbour, so the farthest
    reached cell is the front (pure)."""
    got = [k for k, c in enumerate(cells) if c in reached]
    return max(got) if got else -1


def verdicts(probe_lit, t_reach, g_reach, lit_out=None):
    """The three claims from the readings (pure). probe_lit: the probe tar square read burning right after the fire beside
    it spawned. t_reach / g_reach: {index: first tick a reading saw that cell reached}. lit_out: the first read (ticks after
    the light) that saw the lit first tar square no longer burning while the second was still unreached, or None.
    (b)'s opportunity is the lit square burning while its catch rolls land: a 2.5 cm square burns about 3,000 ticks (500 dL
    at one 10,000 dL notch a day, RM_FireMath.TicksPerCanalLevel), so a healthy build misses all 50 of its 4% rolls in about
    0.96^50 = 13% of runs (FlowWorks visit 2, 2026-12-10: run 1 of three missed). A square that burned out before any catch
    is that spoiled opportunity: UNMEASURED, never PASS. A square still burning at the race's end with no catch: FAIL.
    -> [(id, status, detail)]."""
    out = [("TS_a_fire_beside_tar_not_at_once", "FAIL" if probe_lit else "PASS",
            "probe tar %s right after the fire beside it spawned" % ("BURNING" if probe_lit else "unlit"))]
    said = "tar front reached square %d in %d ticks (square 2 at %s)" % (max(t_reach) + 1 if t_reach else 0, RACE_TICKS,
                                                                       t_reach.get(1))
    if 1 in t_reach:
        out.append(("TS_b_tar_sheet_creeps", "PASS", said))
    elif lit_out is not None:
        out.append(("TS_b_tar_sheet_creeps", "UNMEASURED", "%s; the lit square burned out by tick %d before a catch roll "
                    "landed: the opportunity spoiled (kind B), run the scene again" % (said, lit_out)))
    else:
        out.append(("TS_b_tar_sheet_creeps", "FAIL", "%s; the lit square burned the whole race and never lit its "
                    "neighbour" % said))
    t_end, g_end = t_reach.get(N - 1), g_reach.get(N - 1)
    whoosh = t_end is not None and (g_end is None or t_end < g_end)
    out.append(("TS_c_tar_no_sooner_than_grass", "FAIL" if whoosh else "PASS",
                "square %d: tar at %s, grass at %s (ticks after the light; None = not reached in %d)" % (N, t_end, g_end, RACE_TICKS)))
    return out


def _sheet_cell(B, c):
    ok, kv, txt = V2._proof(B, "ProofSheetCell", "%d,%d" % c, typ=SHEET)
    if not ok:
        return None
    try:
        return {"dl": int(kv.get("dl")), "fluid": kv.get("fluid"), "burning": kv.get("burning") == "True"}
    except (TypeError, ValueError):
        return None


def _grass_at(B, cells):
    return V2._things_at(B, "Plant_Grass", cells)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-site", action="store_true", help="the map is already the calm site, loaded and verified")
    a = ap.parse_args(argv)
    import test_site_saves as TSS
    B = V2.RealBridge()
    L = V2.Live(B)
    res = {"script": __file__, "mode": "live", "started": time.time(), "layout": {"tar": tar_cells(), "grass": grass_cells(),
           "probe": [PROBE_GRASS, PROBE_TAR], "clear": CLEAR, "spill_dl": SPILL_DL}}
    trace = []
    try:
        if not a.no_site:
            site = TSS.load_site(B.call, "calm")
            res["site"] = site
            if not site.get("verified"):
                raise V2.Abort("SITE: calm site did not load clean: %s" % site.get("problems"))
        cols = (B.call("rimworld/list_colonists", currentMapOnly=True) or {}).get("colonists") or []
        near = [(c.get("name"), c.get("position")) for c in cols
                if c.get("position") and abs(c["position"]["x"] - (X0 + N // 2)) + abs(c["position"]["z"] - GRASS_Z) < COLONIST_FAR]
        res["colonists"] = [(c.get("name"), c.get("position")) for c in cols]
        if near:
            raise V2.Abort("SITE: colonists within %d squares of the strips: %s" % (COLONIST_FAR, near))
        B.call("jawa/weather_set", weather="Clear", lockWeather=True)
        L.sset(V2.S_FW, "rainFillsExcavationsEnabled", False)
        L.sset(V2.S_FW, "rainDousesLiquidFireEnabled", False)
        L.sset(S_SHEET, "sheetOverflowEnabled", True)
        L.sset(S_SHEET, "fuelSpillsBurnEnabled", True)
        L.sset(V2.S_FW, "canalFireEnabled", True)
        # the corner is part sand (fertility 0.1: grass refused, live 2026-11-29): Soil under the whole rect, read back
        r = B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % CLEAR) or {}
        if r.get("success") is False:
            raise V2.Abort("HARNESS: set_terrain_batch Soil: %s" % str(r)[:200])
        tb = B.call("jawa/get_terrain_batch", rects="%d,%d,%d,%d" % CLEAR) or {}
        found = sorted({op.split(":", 1)[0].strip() for op in str(tb.get("ops") or "").replace("\n", ";").split(";") if ":" in op})
        res["terrain"] = {"found": found, "cellsRead": tb.get("cellsRead"), "ops": str(tb.get("ops") or tb)[:300]}
        if found != ["Soil"]:
            raise V2.Abort("SITE: the rect is not all Soil after the paint: %s" % res["terrain"])
        # every plant, item (a marble chunk stood on a grass square, live 2026-11-29), filth and building in the rect goes
        r = B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % CLEAR, categories="Plant,Item,Filth,Building") or {}
        if r.get("success") is False:
            raise V2.Abort("HARNESS: destroy_batch: %s" % str(r)[:200])
        res["cleared"] = {k: r.get(k) for k in ("destroyed", "skippedPawns", "skippedUndestroyable")}
        r = B.call("jawa/set_plants", ops="Plant_Grass:%d,%d,%d,1;Plant_Grass:%d,%d,1,1" % (X0, GRASS_Z, N, PROBE_GRASS[0], PROBE_GRASS[1]),
                   growth=1.0, clearFirst=False) or {}
        res["plant"] = {k: r.get(k) for k in ("planted", "rejected", "rejectedCells")}
        g0 = _grass_at(B, grass_cells() + [PROBE_GRASS])
        if g0 is None or not set(grass_cells() + [PROBE_GRASS]) <= g0:
            raise V2.Abort("SITE: grass not on every G square and the probe: read %s, plant %s" % (sorted(g0 or []), res["plant"]))
        for c in tar_cells() + [PROBE_TAR]:
            ok, _, txt = V2._proof(B, "ProofSheetSpill", "%d,%d;%d;Pump;%s" % (c[0], c[1], SPILL_DL, TAR), typ=SHEET)
            if not (ok and txt.startswith("SPILL") and ("accepted=%d" % SPILL_DL) in txt):
                raise V2.Abort("SITE: the tar spill on %s was not taken whole: %s" % (c, txt[:200]))
        t0 = {c: _sheet_cell(B, c) for c in tar_cells() + [PROBE_TAR]}
        bad = [c for c, s in t0.items() if not s or s["fluid"] != TAR or s["dl"] <= 0 or s["burning"]]
        res["tar_before"] = {"%d,%d" % c: s for c, s in t0.items()}
        if bad:
            raise V2.Abort("SITE: tar not read back unlit on %s: %s" % (bad, [t0[c] for c in bad]))
        # (a) the probe: a fire on the grass beside one unlit tar square; read the tar with no tick played
        r = B.call("jawa/map_fire", action="start", rect="%d,%d,1,1" % PROBE_GRASS, fireSize=0.5) or {}
        fires = V2._things_at(B, "Fire", [PROBE_GRASS])
        if fires is None or PROBE_GRASS not in fires:
            raise V2.Abort("SITE: the probe fire did not start on its grass: %s, fires %s" % (str(r)[:200], fires))
        p = _sheet_cell(B, PROBE_TAR)
        if p is None:
            raise V2.Abort("HARNESS: the probe tar square could not be read")
        probe_lit = p["burning"]
        B.call("jawa/map_fire", action="extinguish", rect="%d,%d,3,1" % (PROBE_GRASS[0] - 1, PROBE_Z))
        res["probe"] = {"tar": p, "fire_reply": str(r)[:200]}
        # (b), (c): light the west end of each strip, then read every 250 ticks
        for c in (tar_cells()[0], grass_cells()[0]):
            B.call("jawa/map_fire", action="start", rect="%d,%d,1,1" % c, fireSize=0.5)
        s0 = _sheet_cell(B, tar_cells()[0])
        f0 = V2._things_at(B, "Fire", [grass_cells()[0]])
        if not (s0 and s0["burning"]) or f0 is None or grass_cells()[0] not in f0:
            raise V2.Abort("SITE: a strip's west end did not light: tar %s, grass fire %s" % (s0, f0))
        t_reach, g_reach = {0: 0}, {0: 0}
        lit_out = None                  # (b)'s opportunity: the lit square still burning until the second square catches
        done = 0
        while done < RACE_TICKS:
            V2._direct_step(B, READ_EVERY, 120000, "tar_sheet_fire")
            done += READ_EVERY
            for k, c in enumerate(tar_cells()):
                if k in t_reach:
                    continue
                s = _sheet_cell(B, c)
                if s is None:
                    raise V2.Abort("HARNESS: tar square %s unreadable at tick %d" % (c, done))
                if s["burning"]:      # burning, never "dl fell": the sheet's own spread to the dry squares beside lowers dl
                    t_reach[k] = done   # a 2.5 cm square burns about 3,000 ticks, so no 250-tick read misses one alight
            if 1 not in t_reach and lit_out is None:
                s0 = _sheet_cell(B, tar_cells()[0])
                if s0 is None:
                    raise V2.Abort("HARNESS: the lit tar square %s unreadable at tick %d" % (tar_cells()[0], done))
                if not s0["burning"]:
                    lit_out = done
            fires = V2._things_at(B, "Fire", grass_cells())
            grass = _grass_at(B, grass_cells())
            if fires is None or grass is None:
                raise V2.Abort("HARNESS: the grass strip's fires or grass unreadable at tick %d" % done)
            for k, c in enumerate(grass_cells()):
                if k not in g_reach and (c in fires or c not in grass):
                    g_reach[k] = done
            trace.append((done, max(t_reach), max(g_reach)))
            if N - 1 in t_reach and N - 1 in g_reach:
                break
        res["t_reach"], res["g_reach"], res["lit_out"] = t_reach, g_reach, lit_out
        for cid, st, detail in verdicts(probe_lit, t_reach, g_reach, lit_out):
            L.row(cid, st == "PASS", "MOD" if st == "FAIL" else "", detail, status=st)
    except V2.Abort as ex:
        cls = "SITE" if str(ex).startswith("SITE") else "HARNESS"
        L.row("TS_staged", False, cls, str(ex), status="UNMEASURED")
    except Exception as ex:                         # noqa: BLE001 - a crash is a row, never a pass
        L.row("TS_staged", False, "HARNESS", "crash: %r" % ex, status="UNMEASURED")
    finally:
        try:
            B.call("jawa/map_fire", action="extinguish", rect="%d,%d,%d,%d" % CLEAR)
        except Exception as ex:                     # noqa: BLE001
            res["extinguish_error"] = repr(ex)
        try:
            L.restore_settings()
        except Exception as ex:                     # noqa: BLE001
            res["restore_error"] = repr(ex)
        res["trace"] = trace
        res["rows"] = L.rows
        res["finished"] = time.time()
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, default=str)
    st = [r["status"] for r in L.rows]
    return 1 if "FAIL" in st else (2 if (not st or "UNMEASURED" in st) else 0)


if __name__ == "__main__":
    sys.exit(main())
