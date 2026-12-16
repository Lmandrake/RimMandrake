"""Offline checks of water_one_surface_live.py's verdicts against planted census readings (no bridge; WSL python3)."""
import copy
import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.modules.setdefault("rimbridge_client", types.SimpleNamespace(RimBridge=None, resolve_endpoint=None))
sys.path.insert(0, HERE)
import water_one_surface_live as W  # noqa: E402

fails = []


def check(name, ok):
    print(("ok    " if ok else "FAIL  ") + name)
    if not ok:
        fails.append(name)


def draw(layer, q, colours=(), mixed=0.0, area=1.0, amin=255, shader="Custom/Vertex Color", material="x", drawn=True):
    return {"layer": layer, "renderQueue": q, "drawn": drawn, "colours": [{"rgba": list(c), "area": a} for c, a in colours],
            "mixedArea": mixed, "area": area, "aMin": amin, "shader": shader, "material": material}


def census(*draws):
    return {"success": True, "draws": list(draws), "colours": True}


SHEET = (19, 41, 76, 172)
good_wet = census(draw(W.WALLS, 2449, [(SHEET, 1.0), (tuple(W.OUTLINE), 0.08)]))
good_dry = census(draw("SectionLayer_Terrain", 2392, material="water_RM_WaterThin", shader="Custom/Terrain"),
                  draw(W.WALLS, 2440, shader="Custom/Terrain fade", area=1.0))
gate_half = census(draw(W.WALLS, 2449, [(SHEET, 0.5), (tuple(W.OUTLINE), 0.08)]))
gate_full = census(draw(W.WALLS, 2449, [(SHEET, 1.0)]))


def world(wet_read=good_wet, dry_read=good_dry, gate_read=gate_half, extra=None):
    reads, wet = {}, {}
    for sq in W.WET:
        reads[sq], wet[sq] = copy.deepcopy(wet_read), True
    for st, row in W.SLUICE_ROWS.items():
        g = W.GATES[st]
        for sq in row:
            drained = (sq[0] > g[0]) if st == 7 else (sq[0] < g[0]) if st == 8 else (sq[1] > g[1]) if st == 9 else (sq[1] < g[1])
            if sq == g:
                reads[sq], wet[sq] = copy.deepcopy(gate_read), True
            elif drained:
                reads[sq], wet[sq] = copy.deepcopy(dry_read), False
            else:
                reads[sq], wet[sq] = copy.deepcopy(wet_read), True
    if extra:
        extra(reads, wet)
    return W.verdicts(reads, wet)


v = world()
check("clean: every rule PASS", all(s == "PASS" for s, _ in v.values()))
terrain_only = census(draw("SectionLayer_Terrain", 2392, shader="Custom/Terrain"))
v = world(extra=lambda r, w: r.__setitem__(W.WET[0], terrain_only))
check("can-fail: one wet floor square drawing only terrain -> ONE_SHEET FAIL", v["ONE_SHEET_PER_WET_SQUARE"][0] == "FAIL")
v = world(wet_read=census(draw(W.WALLS, 2449, [((24, 52, 96, 136), 0.5), ((24, 52, 96, 100), 0.25)])))
check("can-fail: two sheet alphas on a wet square -> ONE_SHEET FAIL", v["ONE_SHEET_PER_WET_SQUARE"][0] == "FAIL")


def tri_draw(flat, graded, layer=None, q=2449):
    """A census draw built the way jawa/cell_draw_census builds one (JawaBenchDrawCensusTools.Clip): `flat` is
    [(rgba, area)] of one-colour triangles, `graded` is [((rgba, rgba, rgba), area)] of triangles whose vertices differ.
    colours[] groups the flat ones, mixedArea sums the graded ones, aMin/aMax/aMean/rgbMean read every vertex of both."""
    verts = [c for c, _ in flat for _ in range(3)] + [v for vs, _ in graded for v in vs]
    groups = {}
    for c, a in flat:
        groups[tuple(c)] = groups.get(tuple(c), 0.0) + a
    n = len(verts)
    return {"layer": layer or W.WALLS, "renderQueue": q, "drawn": True, "shader": "Custom/Vertex Color", "material": "x",
            "colours": [{"rgba": list(c), "area": a} for c, a in groups.items()], "mixedArea": sum(a for _, a in graded),
            "area": sum(a for _, a in flat) + sum(a for _, a in graded), "aMin": min(v[3] for v in verts),
            "aMax": max(v[3] for v in verts), "aMean": sum(v[3] for v in verts) / n,
            "rgbMean": [sum(v[i] for v in verts) / n for i in range(3)]}


def taper(deep, k, a):
    """A vertex of the depth taper (RM_ExcavationWalls.WallSheetColors): the liquid's one colour scaled by the sheet's body
    share at that depth, byte-rounded, with the paler alpha of that depth."""
    return (int(deep[0] * k + 0.5), int(deep[1] * k + 0.5), int(deep[2] * k + 0.5), a)


OUT = tuple(W.OUTLINE)
DEEP6, DEEP22 = (19, 41, 76, 172), (16, 35, 65, 237)
# station 6 of 2026-12-15 (after 9e1f95e899): the deep sheet at full depth, 0.19 of the square on the drowned wall graded
# toward the rim, the rim outline's black on 0.08
taper6 = census(tri_draw([(DEEP6, 0.73), (OUT, 0.08)],
                         [((DEEP6, taper(DEEP6, 0.55, 120), taper(DEEP6, 0.55, 120)), 0.1),
                          ((taper(DEEP6, 0.55, 120), taper(DEEP6, 0.12, 52), taper(DEEP6, 0.12, 52)), 0.09)]))
# station 22's corner (55,136): 0.73 of the square graded, from the 5 m sheet to the rim
taper22 = census(tri_draw([(DEEP22, 0.27), (OUT, 0.06)],
                          [((DEEP22, taper(DEEP22, 0.6, 190), taper(DEEP22, 0.3, 140)), 0.4),
                           ((taper(DEEP22, 0.3, 140), taper(DEEP22, 0.08, 70), taper(DEEP22, 0.6, 190)), 0.33)]))


def wet_world(read6, read22):
    def put(r, w):
        for sq in W.WET[:6]:
            r[sq] = copy.deepcopy(read6)
        for sq in W.WET[6:]:
            r[sq] = copy.deepcopy(read22)
    return world(extra=put)


v = wet_world(taper6, taper22)
check("the depth taper he passed (2026-12-15): one sheet, alpha graded by depth on the drowned walls -> ONE_SHEET PASS",
      v["ONE_SHEET_PER_WET_SQUARE"][0] == "PASS")
check("the depth taper: the other three rules PASS", all(v[r][0] == "PASS" for r in ("NO_SECOND_WATER_LAYER", "DRAINED_SQUARE_DRAWS_DRY",
                                                                                         "SLUICE_SHEET_ON_WET_HALF")))
BAND = (48, 34, 24, 191)
v = wet_world(census(tri_draw([(DEEP6, 0.73), (OUT, 0.08)], [((DEEP6, BAND, BAND), 0.19)])), taper22)
check("can-fail: a second colour inside the graded part (the wet band's brown) -> ONE_SHEET FAIL", v["ONE_SHEET_PER_WET_SQUARE"][0] == "FAIL")
v = wet_world(census(tri_draw([(DEEP6, 0.81), (OUT, 0.08)], []), tri_draw([((24, 52, 96, 136), 1.0)], [], q=2449)), taper22)
check("can-fail: a second sheet draw on the square (another sheet mesh) -> ONE_SHEET FAIL", v["ONE_SHEET_PER_WET_SQUARE"][0] == "FAIL")
v = wet_world(census(tri_draw([(DEEP6, 1.0), (DEEP6, 1.0), (OUT, 0.08)], [])), taper22)
check("can-fail: the same sheet stacked twice over the square (cover 2.0) -> ONE_SHEET FAIL", v["ONE_SHEET_PER_WET_SQUARE"][0] == "FAIL")
v = wet_world(census(tri_draw([(DEEP6, 0.5), ((19, 41, 76, 90), 0.31), (OUT, 0.08)], [])), taper22)
check("can-fail: a hard step of alpha (two flat tones of the one colour meeting) -> ONE_SHEET FAIL", v["ONE_SHEET_PER_WET_SQUARE"][0] == "FAIL")
v = wet_world(census(tri_draw([(DEEP6, 0.4), ((19, 41, 76, 90), 0.21), (OUT, 0.08)],
                              [((DEEP6, taper(DEEP6, 0.55, 120), taper(DEEP6, 0.55, 120)), 0.2)])), taper22)
check("can-fail: a hard step beside the taper (a second flat tone) -> ONE_SHEET FAIL", v["ONE_SHEET_PER_WET_SQUARE"][0] == "FAIL")
v = wet_world(census(tri_draw([(DEEP6, 1.0), (DEEP6, 0.5)], [])), taper22)
check("a second sheet over half the square (cover 1.5): neither side -> ONE_SHEET UNDECIDED, a look decides",
      v["ONE_SHEET_PER_WET_SQUARE"][0] == "UNDECIDED" and "look" in json.dumps(v["ONE_SHEET_PER_WET_SQUARE"][1]))
v = world(wet_read=census(draw(W.WALLS, 2449, [(SHEET, 1.0)]), draw("SectionLayer_RMDeepWaterTint", 2441, [((21, 30, 49, 144), 1.0)])))
check("can-fail: the deep tint on a dug square -> NO_SECOND FAIL", v["NO_SECOND_WATER_LAYER"][0] == "FAIL")
v = world(wet_read=census(draw(W.WALLS, 2449, [(SHEET, 1.0)]), draw("SectionLayer_RMWetWallBand", 2441, [((48, 34, 24, 191), 0.3)])))
check("can-fail: the wet-wall band -> NO_SECOND FAIL", v["NO_SECOND_WATER_LAYER"][0] == "FAIL")
v = world(dry_read=census(draw("SectionLayer_Terrain", 2392, material="water_RM_WaterThin", shader="Custom/Terrain")))
check("can-fail: a drained square under vanilla's water fade, no reprint -> DRAINED FAIL", v["DRAINED_SQUARE_DRAWS_DRY"][0] == "FAIL")
v = world(dry_read=census(draw(W.WALLS, 2449, [(SHEET, 0.3)])))
check("can-fail: a drained square drawing a sheet -> DRAINED FAIL", v["DRAINED_SQUARE_DRAWS_DRY"][0] == "FAIL")
v = world(gate_read=gate_full)
check("can-fail: the gate's sheet over its drained half -> SLUICE FAIL", v["SLUICE_SHEET_ON_WET_HALF"][0] == "FAIL")
# Visit 1 of 0.2.0 (ArchBig 2026-12-07): gates 8 and 10 hold 0 dL themselves, and 0.2.0's water_reaches_shut_sluice_face
# draws the wet side's sheet up to the panel (0.58 of the square). A shut gate's square is the sluice rule's, never a
# drained floor: both PASS. A drained FLOOR square that draws a sheet still FAILs, and so does a gate sheet past the panel.
def plant_zero_dl_gates(reads, wet):
    for st in (8, 10):
        gate = W.GATES[st]
        wet[gate] = False
        reads[gate] = census(tri_draw([(SHEET, 0.58), (OUT, 0.08)], []))


v = world(extra=plant_zero_dl_gates)
check("0 dL shut gates with 0.58 sheet coverage to the panel: DRAINED and SLUICE PASS",
      v["DRAINED_SQUARE_DRAWS_DRY"][0] == "PASS" and v["SLUICE_SHEET_ON_WET_HALF"][0] == "PASS"
      and len(v["SLUICE_SHEET_ON_WET_HALF"][1]["gates"]) == 4)
v = world(extra=lambda r, w: [w.__setitem__(W.GATES[8], False), r.__setitem__(W.GATES[8], copy.deepcopy(gate_full))])
check("can-fail: a 0 dL gate drawing the sheet over its whole square -> SLUICE FAIL", v["SLUICE_SHEET_ON_WET_HALF"][0] == "FAIL")


def remove_gate_sheet(reads, wet):
    gate = W.GATES[8]
    wet[gate] = False
    reads[gate] = census(draw(W.WALLS, 2440, shader="Custom/Terrain fade"))


v = world(extra=remove_gate_sheet)
check("can-fail: a 0 dL shut gate missing its wet-side sheet -> SLUICE FAIL", v["SLUICE_SHEET_ON_WET_HALF"][0] == "FAIL")
v = world(extra=lambda r, w: [w.__setitem__(W.GATES[10], False), r.__setitem__((50, 117), copy.deepcopy(gate_half))])
check("can-fail: a drained floor beside a 0 dL gate drawing half a sheet -> DRAINED FAIL", v["DRAINED_SQUARE_DRAWS_DRY"][0] == "FAIL")
v = world(extra=lambda r, w: r.__setitem__(W.WET[0], {"success": False}))
check("a square the census cannot read: every rule UNMEASURED", all(s == "UNMEASURED" for s, _ in v.values()))
v = world(extra=lambda r, w: [w.__setitem__(k, True) for k in list(w)])
check("no drained square: DRAINED and SLUICE UNMEASURED, never PASS",
      v["DRAINED_SQUARE_DRAWS_DRY"][0] == "UNMEASURED" and v["SLUICE_SHEET_ON_WET_HALF"][0] == "UNMEASURED")
print("%d FAIL" % len(fails))
sys.exit(1 if fails else 0)
