"""WATER ONE SURFACE live check (RIMMANDRAKE_DRILL_FLOWWORKS_WATER_LAYERS_HE_SAW_STACKED_BLUE).

Owner, walk 2026-11-25: "Station 6 still shows odd pit walls under water", the drained side of a sluice "That cannot stand",
and of station 22 "I suspect you're applying multiple layers over each other instead of calculating a single one". This reads
the walk save's stations through jawa/cell_draw_census (every section-layer draw on one square, its colours and their areas)
and decides by counts and the census's colour readings; a colour reading between its PASS and FAIL readings goes
to a look:

  ONE_SHEET_PER_WET_SQUARE   every dug square holding liquid draws ONE sheet (the walls layer's queue-2449 draw, the rim
                             outline's opaque black excluded) in the liquid's one colour. Its alpha may grade by depth:
                             since 9e1f95e899 (2026-12-14) the drowned wall pieces taper the sheet paler toward the rim, so
                             the paler walls show faintly at the rim and fade smoothly to the solid sheet toward the middle;
                             the owner passed that look at the live sitting of 2026-12-15 ("Looks right."). What a player
                             sees, and the reading of each, square by square:
                               PASS  one body of water: one sheet draw; at most one flat tone (the sheet at full depth); a
                                     graded part whose vertex colours all lie on that one colour (rgbMean's hue within a
                                     third of the way from 0 degrees to the hue a second colour on a fifth of the
                                     vertices gives, SECOND_COLOUR_SHARE); cover (flat + graded area)
                                     within a third of the way from 1.0 (one sheet) to 2.0 (a second sheet over the square).
                               FAIL  stacked or second water, as he reported on 2026-11-25 ("multiple layers over each
                                     other"): a second sheet draw; two flat tones on one square (a second sheet colour, or a
                                     hard step of alpha between two flat parts); a graded part of another colour (hue past
                                     two thirds of the way to that second-colour hue); cover past 1.667.
                               UNDECIDED  a hue or cover reading between the two (two_readings.py): the look decides it,
                                     a capture of the square beside the sheet's PASS look and a fresh judge.
                             Not read: a seam inside the graded part (two vertex colours meeting at one point); the census
                             reports no vertex positions, so his look holds that case.
  NO_SECOND_WATER_LAYER      no dug square draws SectionLayer_RMDeepWaterTint or SectionLayer_RMWetWallBand.
  DRAINED_SQUARE_DRAWS_DRY   a dug square holding no liquid draws no sheet, and where vanilla's terrain layer fades a liquid
                             over it, the walls layer prints the square's floor opaque over the whole square.
  SLUICE_SHEET_ON_WET_HALF   a shut sluice square with one drained side carries its sheet on more than 0 and at most 0.6 of the square.

Kind A (deterministic): one valid run decides. A square the census cannot read is UNMEASURED, never PASS.
Run on the walk save (FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957 or a copy), on the game you hold:

  python.exe src/RimMandrake/FlowWorks/northstar/water_one_surface_live.py <out.json> [--save FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957] [--drain]

--drain first drains, by the dev "Drain liquid... drain ALL" act a player uses (RM_GodLiquid.DrainAll), the east side of
station 7, the west side of station 8, the north side of station 9 and the south side of station 10.
Exit 0 every rule PASS; 1 a FAIL; 2 a rule UNMEASURED; 3 a rule UNDECIDED (and none FAIL or UNMEASURED).
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "Utils"))
from rimbridge_client import RimBridge, resolve_endpoint  # noqa: E402
import two_readings  # noqa: E402

# the walk save's stations (signs read from the save 2026-11-25): 6 wet spikes pit, 22 the 5 m pit, sluices 7 to 10
WET = [(33, 110), (34, 110), (35, 110), (33, 109), (34, 109), (35, 108),       # station 6 (3x3, 2 m deep)
       (55, 136), (56, 136), (57, 136), (55, 135), (56, 135), (57, 134)]      # station 22 (3x3, 5 m)
SLUICE_ROWS = {7: [(x, 119) for x in range(28, 33)], 8: [(x, 119) for x in range(35, 40)],
               9: [(43, z) for z in range(116, 121)], 10: [(50, z) for z in range(116, 121)]}
GATES = {7: (30, 119), 8: (37, 119), 9: (43, 118), 10: (50, 118)}
DRAIN_AT = [(32, 119), (35, 119), (43, 120), (50, 116)]
DRAIN_SETTLE_TICKS = 240
SECOND_LAYERS = ("SectionLayer_RMDeepWaterTint", "SectionLayer_RMWetWallBand")
WALLS = "SectionLayer_RMExcavationWalls"
SHEET_QUEUE = 2449
OUTLINE = [0, 0, 0, 255]


def sheet_colours(census):
    """The sheet's colours on a square (the walls layer's queue-2449 draws, the rim outline excluded) and their mixed area."""
    cols, mixed = {}, 0.0
    for d in census.get("draws", []):
        if d.get("layer") != WALLS or d.get("renderQueue") != SHEET_QUEUE or not d.get("drawn"):
            continue
        mixed += d.get("mixedArea") or 0.0
        for c in d.get("colours") or []:
            if c["rgba"] != OUTLINE:
                cols[tuple(c["rgba"])] = cols.get(tuple(c["rgba"]), 0.0) + c["area"]
    return cols, mixed


# The hue reading's FAIL end: the graded part's vertex mean when a fifth of the square's sheet vertices carry a second
# colour, the brown of SectionLayer_RMWetWallBand that he saw over the drowned walls before 2026-11-25's fix (6 to 7
# degrees off the water's blue). Danger it guards: a second-coloured patch on the drowned wall passing as the taper.
# Evidence: the taper's own vertices all lie on the sheet colour's line (WallSheetColors: rgb = body x share), so it reads
# under 1 degree with byte rounding (the taper fixture of selftest_water_one_surface_live.py: 0.3); the census gives the
# mean of every vertex on the square, never a vertex by itself, so a smaller patch is diluted toward the sheet colour.
WET_BAND_RGB = (48, 34, 24)
SECOND_COLOUR_SHARE = 0.2
LOOK = ("a capture of the square at the walk save's station beside the PASS look of 2026-12-15, and a fresh judge "
        "(judge_beside.py)")


def hue_deg(a, b):
    """The angle in degrees between two rgb colours as directions: 0 when one is the other scaled (one colour, any share)."""
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    if na <= 0 or nb <= 0:
        return None
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)) / (na * nb)))))


def sheet_reading(census):
    """One wet square's sheet: the walls layer's drawn queue-2449 draws that carry sheet area (the rim outline excluded),
    their flat tones {rgba: area}, the graded area (triangles whose vertex colours differ), cover (flat + graded: 1.0 is
    one sheet over the whole square, 2.0 a second sheet stacked over it) and the graded draw's rgbMean."""
    tones, graded, draws, rgb = {}, 0.0, 0, None
    for d in census.get("draws", []):
        if d.get("layer") != WALLS or d.get("renderQueue") != SHEET_QUEUE or not d.get("drawn"):
            continue
        mixed = d.get("mixedArea") or 0.0
        flat = {tuple(c["rgba"]): c["area"] for c in d.get("colours") or [] if c["rgba"] != OUTLINE}
        if mixed <= 1e-4 and not flat:
            continue
        draws += 1
        graded += mixed
        for k, a in flat.items():
            tones[k] = tones.get(k, 0.0) + a
        if mixed > 1e-4:
            rgb = d.get("rgbMean")
    return {"draws": draws, "tones": tones, "graded": graded, "cover": sum(tones.values()) + graded, "rgbMean": rgb}


def one_sheet(readings):
    """readings: [(square, sheet_reading)] of the wet squares. -> (status, detail) by the PASS / FAIL / UNDECIDED readings of
    the module text; the hue of a square with no flat tone is judged against the largest flat tone of all the wet squares."""
    if not readings:
        return "UNMEASURED", {"squares": 0}
    every = {}
    for _, r in readings:
        for k, a in r["tones"].items():
            every[k] = every.get(k, 0.0) + a
    body = max(every, key=every.get) if every else None
    fails, undecided, blind = [], [], []
    for sq, r in readings:
        why = []
        if r["draws"] != 1:
            why.append("%d sheet draws" % r["draws"])
        if len(r["tones"]) > 1:
            why.append("%d flat tones %s" % (len(r["tones"]), [list(k) for k in r["tones"]]))
        st, at = two_readings.decide(r["cover"], 1.0, 2.0, LOOK, "cover")
        if st is None:
            blind.append([list(sq), at])
        elif st == "FAIL":
            why.append(at)
        elif st == "UNDECIDED":
            undecided.append([list(sq), at])
        if r["graded"] > 1e-4:
            own = max(r["tones"], key=r["tones"].get) if r["tones"] else body
            hue = hue_deg(r["rgbMean"] or (), own[:3]) if own and r["rgbMean"] else None
            far = hue_deg([(1 - SECOND_COLOUR_SHARE) * o + SECOND_COLOUR_SHARE * b for o, b in zip(own[:3], WET_BAND_RGB)],
                          own[:3]) if own else None
            st, at = two_readings.decide(hue, 0.0, far, LOOK, "graded part's hue (degrees off the sheet colour)")
            if st is None:
                blind.append([list(sq), at])
            elif st == "FAIL":
                why.append(at)
            elif st == "UNDECIDED":
                undecided.append([list(sq), at])
        if why:
            fails.append([list(sq), why])
    detail = {"squares": len(readings), "graded_squares": sum(1 for _, r in readings if r["graded"] > 1e-4),
              "bad": fails, "undecided": undecided, "unread": blind}
    if fails:
        return "FAIL", detail
    if blind:
        return "UNMEASURED", detail
    if undecided:
        return "UNDECIDED", detail
    return "PASS", detail


def verdicts(reads, wet_of):
    """reads: (x, z) -> census; wet_of: (x, z) -> True holds liquid / False dry / None unread. -> {rule: (status, detail)}."""
    out = {}
    blind = [k for k, v in reads.items() if not v or not v.get("success") or "colours" not in json.dumps(v)]
    one, second, drained, half = [], [], [], []
    # A shut gate's own square is judged by SLUICE_SHEET_ON_WET_HALF, never as a drained floor: 0.2.0's
    # water_reaches_shut_sluice_face draws the wet side's sheet up to the panel, on a gate square that holds 0 dL itself
    # (visit 1 of 0.2.0, ArchBig 2026-12-07: gates 8 and 10, 0.58 of the square).
    gate_squares = set(GATES.values())
    for sq, c in reads.items():
        if sq in blind:
            continue
        cols, mixed = sheet_colours(c)
        wet = wet_of.get(sq)
        if wet:
            one.append((sq, sheet_reading(c)))
        if wet is False and sq not in gate_squares:
            fade = [d for d in c["draws"] if d["layer"] == "SectionLayer_Terrain" and d["drawn"] and "water" in (d["material"] or "").lower()]
            cover = [d for d in c["draws"] if d["layer"] == WALLS and d["drawn"] and d["renderQueue"] >= 2440 and d["renderQueue"] < SHEET_QUEUE
                     and d["area"] >= 0.999 and d["aMin"] == 255 and "Terrain" in (d["shader"] or "")]
            drained.append((sq, len(cols), len(fade), len(cover)))
        second.extend((sq, d["layer"]) for d in c["draws"] if d["layer"] in SECOND_LAYERS and d["drawn"])
    if blind:
        for r in ("ONE_SHEET_PER_WET_SQUARE", "NO_SECOND_WATER_LAYER", "DRAINED_SQUARE_DRAWS_DRY", "SLUICE_SHEET_ON_WET_HALF"):
            out[r] = ("UNMEASURED", {"blind": [list(b) for b in blind]})
        return out
    out["ONE_SHEET_PER_WET_SQUARE"] = one_sheet(one)
    out["NO_SECOND_WATER_LAYER"] = ("FAIL" if second else "PASS", {"found": [[list(s[0]), s[1]] for s in second]})
    badd = [d for d in drained if d[1] != 0 or (d[2] > 0 and d[3] == 0)]
    out["DRAINED_SQUARE_DRAWS_DRY"] = ("UNMEASURED" if not drained else ("FAIL" if badd else "PASS"),
                                       {"squares": len(drained), "bad": [[list(d[0]), "sheetColours", d[1], "waterFades", d[2], "floorCovers", d[3]] for d in badd]})
    for st, g in GATES.items():
        row = SLUICE_ROWS[st]
        sides = [wet_of.get(sq) for sq in row if sq != g]
        if g not in reads or wet_of.get(g) is None or g in blind or not (True in sides and False in sides):
            continue
        area = sum(sheet_colours(reads[g])[0].values())
        half.append((st, area))
    badh = [h for h in half if not 0 < h[1] <= 0.6]
    out["SLUICE_SHEET_ON_WET_HALF"] = ("UNMEASURED" if not half else ("FAIL" if badh else "PASS"), {"gates": [(st, round(area, 4)) for st, area in half]})
    return out


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    out_path = argv[0]
    h, p, t = resolve_endpoint()
    with RimBridge(h, p, t) as B:
        if "--save" in argv:   # the stations are fixed squares of the walk save: load it first (scene walk 2026-12-15)
            import walk_save
            got = walk_save.load(lambda tool, a: B.call(tool, a, check=False), argv[argv.index("--save") + 1])
            print("save: %s" % got)
            if got["problem"]:
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump({"rows": [{"id": "WALK_SAVE_LOADED", "status": "UNMEASURED", "detail": got}]}, f, indent=1)
                return 2
        if "--drain" in argv:
            for x, z in DRAIN_AT:
                r = B.call("jawa/static_call", {"type": "RimMandrake.FlowWorks.RM_GodLiquid", "method": "DrainAll", "args": "%d,%d" % (x, z)},
                           check=False)
                print("drain %d,%d: %s" % (x, z, (r or {}).get("result")))
            # the drain settles in game ticks: 240 of them fast-forwarded, where 4 wall seconds at Normal speed gave the same
            # 240 (scene walk 2026-12-15)
            B.call("jawa/safe_advance", {"ticks": DRAIN_SETTLE_TICKS, "stopOn": "cancel", "timeoutMs": 60000}, check=False)
        squares = list(WET)
        for row in SLUICE_ROWS.values():
            squares += row
        rect = B.call("jawa/flowworks_excavation_rect", {"x": 26, "z": 100, "w": 40, "h": 40, "onlyNonZero": True}, check=False) or {}
        dl = {(r["x"], r["z"]): r["dl"] for r in rect.get("rows", [])}
        wet_of = {sq: (None if sq not in dl else dl[sq] > 0) for sq in squares}
        reads = {}
        for x, z in squares:
            reads[(x, z)] = B.call("jawa/cell_draw_census", {"x": x, "z": z}, check=False)
    v = verdicts(reads, wet_of)
    res = {"item": "RIMMANDRAKE_DRILL_FLOWWORKS_WATER_LAYERS_HE_SAW_STACKED_BLUE", "when": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "rows": [{"id": k, "status": s, "detail": d} for k, (s, d) in v.items()],
           "wet": {"%d,%d" % k: w for k, w in wet_of.items()}}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    for k, (s, d) in v.items():
        print("%-26s %-10s %s" % (k, s, json.dumps(d)[:300]))
    sts = [s for s, _ in v.values()]
    return 1 if "FAIL" in sts else (2 if "UNMEASURED" in sts else (3 if "UNDECIDED" in sts else 0))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
