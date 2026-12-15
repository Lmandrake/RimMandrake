#!/usr/bin/env python3
"""Live test of TREE_SHADE_BUILD_CROWNS_ON_STILTS: a tree's crown casts shade down-sun in the running game, the cell
readout names the tree, and a felled tree's shade goes (design/RimMandrake/tree_shade_model_2026-10-19.md §6 T1, T4,
live half; T3, the owner's look, is DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME).

Kind A (deterministic): the scene plants one grown tree on cleared ground, so one valid run decides.
  claim         a grown tree's crown shades the disc of radius 0.8 x drawn/2 around the root moved hc x cot E down-sun
                (hc 0.5 x drawn), the cell's cause names the species' canopy, and within 60 ticks of felling the tree
                that shade is gone.
  entry point   the current map of a game with Creature Behaviors and the JawaBench companion of this build (the
                `jawa/shadegrid_read` fields canopy, cause, shadowDirX/Z; null fields = COULD NOT LOOK, an old companion).
  opportunity   the cleared square around --cell is open ground (no shade, no cause: not roofed, not indoors, in no
                other crown's shade; checked after the clear), and the grid casts with a sun vector
                (isDirectional) or without one (the disc under the crown).
  success       every probed cell inside the predicted disc reads canopy >= 0.99 with cause '<label> canopy', the
                mirror cell up-sun reads canopy 0, and after felling every disc cell reads canopy 0.
  forbidden     any red error in the log naming RM_TreeCrown or the shade grid.
  end           the tree is felled and the square is left clear.

Run on the machine that hosts the game, with that game's environment:
    eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"
    python3 src/RimMandrake/CreatureBehaviors/live_tree_crowns.py [--cell 60,60] [--tree Plant_TreeSnagroot --drawn 3]
    (a giant: --tree RM_Veluthar --drawn 11.5 --rf 0.95 --hf 0.78, its factors in Patches/RM_TreeCrowns_Giants.xml)
Exit 0 PASS, 1 FAIL (MOD FAILURE), 2 COULD NOT LOOK (no map, an old companion, a cell that cannot hold the tree).

Measured 2026-11-26 on ArchSmall, tier explosivegrowth_solo, quicktest maps (a day/night world, so no sun vector: the
disc lies under the crown): PASS with Plant_TreePine (1 of 1 disc cell) and RM_Veluthar with its measured factors (69 of
69), each cleared 60 ticks after felling; the clear itself removed a madruka's shade within 60 ticks. One run read FAIL
69/69 with cause "indoors": the site was under mountain roof on a mountainous map, an APPARATUS FAULT (the staging), not
the mod. The pre-check now needs no shade and no cause on the square, and the default tries a grid of cells. The
down-sun offset needs a fixed-sun world; it is the C# selftest's (T1) and DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME's.
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [os.path.join(ROOT, "src", "RimMandrake", "Utils")]

HALF = 20          # the cleared square is (2 HALF + 1) cells wide
RECOMPUTE_WAIT = 2000 + 64 + 6  # planting asks for no recompute; the grid rebuilds every 2000 ticks and swaps 64 slices on
# A felled shade tree asks for a recompute that starts once 30 ticks have passed since the last one
# (RM_MapComponent_ShadeGrid.PlantRecomputeMinTicks) and then spreads over 64 one-tick slices
# (RM_ShadeSweepKernel.DefaultSlices), so the shade is gone within 30 + 64 = 94 ticks: under 2 s at speed 1, which is
# the bar's "promptly". The old 60 was stricter than the mechanism (DirectSun visit 1, Steve2 2026-12-11: the disc cell
# still read canopy at +60 and read open at +75).
FELL_WAIT = 95


def read(s, cells):
    r = s.call("jawa/shadegrid_read", cells=";".join("%d,%d" % c for c in cells)) or {}
    return r, {(c["x"], c["z"]): c for c in r.get("cells") or []}


def leaf_state(s, tree, cx, cz):
    """-> the planted tree's leaf state, read from the game (jawa/thing_read: LeaflessNow, madeLeaflessTick,
    AmbientTemperature), or None when no row came back (an older companion, or no tree on the cell)."""
    r = s.call("jawa/thing_read", members="LeaflessNow,madeLeaflessTick,AmbientTemperature", defName=tree,
               rect="%d,%d,1,1" % (cx, cz)) or {}
    rows = r.get("rows") or []
    if not rows:
        return None
    return dict(rows[0].get("values") or {}, ticksGame=r.get("ticksGame"))


def _cnl(say, why):
    say("COULD NOT LOOK: " + why)
    return {"verdict": "COULD NOT LOOK", "why": why, "fails": []}


def crowns(s, cells, tree="Plant_TreeSnagroot", drawn=3.0, rf=0.8, hf=0.5, keep_tree=False, say=print):
    """The scene on the current map, through any session with `call` (a FastSession, or a modcheck chain's bridge on
    the quiet range: live_direct_sun_scenes.scene_crown_disc_and_felling). -> {"verdict": PASS | FAIL | COULD NOT LOOK,
    "fails", "why"}; keep_tree is the planted fault (no felling, so the check must read FAIL)."""
    g0, _ = read(s, [])
    if not g0.get("present"):
        return _cnl(say, "no shade grid: %s" % json.dumps(g0)[:300])
    defs = s.call("jawa/get_defs", defs="ThingDef/" + tree, fields="label") or {}
    label = next((row.get("label") for row in defs.get("defs") or []
                  if row.get("found") and row.get("defName") == tree), None)
    if not label:
        return _cnl(say, "no in-game label for %s: %s" % (tree, json.dumps(defs)[:240]))
    expected_cause = label + " canopy"
    site = None
    for tok in cells.split(";"):
        cx, cz = (int(v) for v in tok.split(","))
        rect = "%d,%d,%d,%d" % (cx - HALF, cz - HALF, 2 * HALF + 1, 2 * HALF + 1)
        say("clear %s:" % tok, json.dumps(s.call("jawa/set_plants", ops="CLEAR:" + rect))[:160], flush=True)
        # Clearing despawns the square's trees, which asks the grid for a recompute (the despawn patch).
        s.call("jawa/safe_advance", action="start", ticks=FELL_WAIT)
        ring = [(x, z) for x in range(cx - 4, cx + 5) for z in range(cz - 4, cz + 5)]
        _, pre = read(s, ring)
        # Open ground only: no shade of any kind and no cause (a roof, a cave, indoors, another crown).
        shaded = [c for c in ring if (pre.get(c) or {}).get("shade") or (pre.get(c) or {}).get("cause")]
        if shaded:
            say("  %s is not open unshaded ground (%d of %d cells, e.g. %s); next" % (
                tok, len(shaded), len(ring), (pre.get(shaded[0]) or {}).get("cause")), flush=True)
            continue
        r = s.call("jawa/set_plants", ops="%s:%d,%d,1,1" % (tree, cx, cz), growth=1.0) or {}
        say("  plant:", json.dumps(r)[:240], flush=True)
        if r.get("planted"):
            site = (cx, cz)
            break
    if site is None:
        return _cnl(say, "no tried cell took the tree in an unshaded square (%s)" % cells)
    cx, cz = site
    s.call("jawa/safe_advance", action="start", ticks=RECOMPUTE_WAIT)
    leaf = leaf_state(s, tree, cx, cz)
    say("tree leaf state: %s" % (leaf or "UNREAD (jawa/thing_read gave no row)"), flush=True)
    if leaf and leaf.get("LeaflessNow") == "True":
        # The claim is about a crown in leaf ("a leafless one a thin shadow" is another bar's reading): a tree the game
        # made leafless (vanilla Plant.MakeLeafless: cold, poison, fire) gives the claim no opportunity. The 2026-12-14
        # FAIL on ArchBig read canopy 0.3 = RM_SunHeatMath.LeaflessFactor x 1 in every disc cell; it did not come again
        # in 11 runs on Steve2 (6 on the standing map, 5 fresh), so its cause is read here whenever it comes.
        return _cnl(say, "the planted %s is leafless (madeLeaflessTick %s, ambient %s C, tick %s): no crown in leaf "
                         "to read" % (tree, leaf.get("madeLeaflessTick"), leaf.get("AmbientTemperature"),
                                      leaf.get("ticksGame")))
    g, _ = read(s, [])
    sg = g.get("shadeGrid") or {}
    if sg.get("shadowDirX") is None:
        return _cnl(say, "the companion is older than this build (no shadowDirX); deploy it and rerun")
    drawn = float(drawn)
    directional = bool(sg.get("isDirectional"))
    e = sg.get("sunElevationDegrees")
    cot = 1.0 / math.tan(math.radians(max(0.5, min(90.0, e)))) if directional and e else 0.0
    hc, rad = hf * drawn, rf * drawn / 2
    off = min(16.0, hc * cot)
    dx, dz = (sg["shadowDirX"], sg["shadowDirZ"]) if directional else (0.0, 0.0)
    ox, oz = cx + dx * off, cz + dz * off
    inside = [(x, z) for x in range(cx - HALF, cx + HALF + 1) for z in range(cz - HALF, cz + HALF + 1)
              if (x - ox) ** 2 + (z - oz) ** 2 <= (rad - 0.5) ** 2]
    mirror = (int(round(cx - dx * (off + rad + 1))), int(round(cz - dz * (off + rad + 1)))) if directional else None
    probe = inside[:150] + ([mirror] if mirror else [])
    _, cells = read(s, probe)
    say("sun: directional=%s E=%s dir=(%.2f,%.2f); disc centre (%.1f,%.1f) r %.2f; %d cells inside" % (
        directional, e, dx, dz, ox, oz, rad, len(inside)), flush=True)
    fails = []
    if any(cells[c].get("canopy") is None for c in probe if c in cells):
        return _cnl(say, "the companion reads no canopy (old build)")
    for c in inside[:150]:
        row = cells.get(c) or {}
        if (row.get("canopy") or 0) < 0.99 or row.get("cause") != expected_cause:
            fails.append("disc cell %s: canopy %s cause %r, expected %r" % (
                c, row.get("canopy"), row.get("cause"), expected_cause))
    if mirror and (cells.get(mirror) or {}).get("canopy"):
        fails.append("up-sun cell %s is shaded by the crown: %s" % (mirror, cells.get(mirror)))
    say("before felling: %d of %d disc cells wrong" % (len(fails), len(inside[:150])), flush=True)
    if fails:    # where the crown's shade does lie: the cells round the tree that read canopy (a disc read in the wrong place)
        _, near = read(s, [(x, z) for x in range(cx - 6, cx + 7) for z in range(cz - 6, cz + 7)])
        say("tree at (%d,%d); canopy cells: %s" % (cx, cz, sorted(c for c, row in near.items() if (row or {}).get("canopy"))[:24]),
            flush=True)
    if keep_tree:
        say("PLANTED: the tree is not felled (--keep-tree)", flush=True)
    else:
        say("fell:", json.dumps(s.call("jawa/set_plants", ops="CLEAR:%d,%d,1,1" % (cx, cz)))[:200], flush=True)
    w = s.call("jawa/safe_advance", action="start", ticks=FELL_WAIT) or {}
    if int(w.get("executed") or 0) != FELL_WAIT:
        return _cnl(say, "the wait after felling ran %s of %d ticks: %s" % (w.get("executed"), FELL_WAIT,
                                                                          json.dumps(w)[:200]))
    _, after = read(s, inside[:150])
    left = [c for c in inside[:150] if (after.get(c) or {}).get("canopy")]
    if left:
        fails.append("%d disc cells still shaded %d ticks after felling, e.g. %s" % (len(left), FELL_WAIT, left[:3]))
    for f in fails[:20]:
        say("FAIL " + f)
    say("PASS live tree crowns" if not fails else "FAIL live tree crowns (%d)" % len(fails))
    return {"verdict": "PASS" if not fails else "FAIL", "fails": fails, "site": [cx, cz], "E": e,
            "disc": len(inside[:150])}


def main():
    ap = argparse.ArgumentParser()
    grid = ";".join("%d,%d" % (x, z) for x in range(35, 220, 30) for z in range(35, 220, 30))
    ap.add_argument("--cell", default=grid,
                    help="root cells to try, ';'-separated (default: every 30 cells): the first whose cleared square "
                         "is open unshaded ground and takes the tree is used (a mountainous map hides most of them)")
    ap.add_argument("--tree", default="Plant_TreeSnagroot", help="an evergreen plant drawn at least 1.5 cells grown "
                    "(a deciduous tree may be leafless, crown x 0.3)")
    ap.add_argument("--drawn", type=float, default=3.0, help="its drawn size at growth 1 (snagroot, as the cut pine: 1 x 3.0)")
    ap.add_argument("--rf", type=float, default=0.8, help="its crown radius factor (0.8 unless RM_TreeCrownExtension)")
    ap.add_argument("--hf", type=float, default=0.5, help="its crown height factor (0.5 unless RM_TreeCrownExtension)")
    ap.add_argument("--keep-tree", action="store_true", help="planted fault: skip the felling, so the disc must still "
                    "read shade and the check must read FAIL (the repair guard's red reading)")
    ap.add_argument("--fresh-map", action="store_true", help="first drop the earlier test maps and generate a flat "
                    "TemperateForest map at mid sun (live_direct_sun_scenes.map_at), with the sky held clear: a map "
                    "an earlier scene left may be mountainous or smaller than the cell grid (DirectSun visit 1)")
    a = ap.parse_args()
    from northstar_driver.session import FastSession
    with FastSession(strict=False, focus=False) as s:
        if a.fresh_map:
            sys.path.insert(0, HERE)
            import live_direct_sun_angle as A
            import live_direct_sun_scenes as S
            from modcheck import TestContext
            S.drop_maps(s)
            S.bind(TestContext(s))
            mi = S.map_at(s, S.E_MID, "TemperateForest")
            A.hold_sky_clear(s, "crowns")
            size = min(int(mi.get("sizeX") or 120), int(mi.get("sizeZ") or 120))
            if a.cell == grid:
                a.cell = ";".join("%d,%d" % (x, z) for x in range(35, size - 30, 25) for z in range(35, size - 30, 25))
            print("fresh map: tile %s, size %s" % (mi.get("tile"), size), flush=True)
        out = crowns(s, a.cell, a.tree, a.drawn, a.rf, a.hf, a.keep_tree)
        return {"PASS": 0, "FAIL": 1}.get(out["verdict"], 2)


if __name__ == "__main__":
    sys.exit(main())
