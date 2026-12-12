#!/usr/bin/env python3
"""water_surface.py: the offline model of ONE water surface over a dug square (RIMMANDRAKE_DRILL_FLOWWORKS_WATER_LAYERS_HE_SAW_STACKED_BLUE).

Owner, walk of 2026-11-25: "Station 6 still shows odd pit walls under water ... Look at the corners", "I suspect you're applying
multiple layers over each other instead of calculating a single one". The live census (jawa/cell_draw_census) counted, on station
22's corner square, nine sheet pieces at alpha 0..229, a deep-water tint layer and a black tint over 1.29 of the square; and the
drowned walls drawn as plain rectangles in a paler light than the dry pit's.

The rule this model fixes, and Source/Superdeep/RM_ExcavationWalls.cs + RM_PitReliefMath.SheetPieces implement:
  * A square under a clear liquid is drawn as the DRY pit (the plan at level 0: faces, floor, shade, lip bands, cast shadow).
  * Over it lies ONE sheet: one colour and one alpha per square, the same for every square of one body (one level). Its extent is
    the dry pit cut by the waterline on every face: the whole floor, the part of the north face below the line y = W.T (W the
    plan at the liquid's level), the part of each side face beyond W.L / W.R from its edge, the part of each corner piece beyond
    W.CnwW / W.CneW. The pieces never overlap and, with the dry parts above the line, tile the square.
  * A shut sluice whose across-neighbour on one side holds no liquid carries the sheet only on its wet half (the gate parts it).
  * A dry dug square bordering a square whose terrain is a liquid reprints its own floor, so vanilla's terrain edge fade of the
    liquid never lies over it (the drained side of a sluice, stations 7 to 10).

Coordinates: x east, z NORTH (0 at the square's south edge), as the C# draws. Depths in notches (0.5 m).

    python3 src/RimMandrake/FlowWorks/model/water_surface.py          sweep every case; exit 0 all hold, 1 a rule broke (named)
"""
import itertools
import math
import sys
from pathlib import Path

# ── RM_PitReliefMath's plan (the stepped rule under the one drop law): the joins' model, pitedges.py ─────────────────────────
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pitedges as _E  # noqa: E402

hd, wd = _E.hd, _E.wd


def plan(d, n, s, w, e, nw, ne, lv):
    """PlanStep: the sizes (cells) of the faces of a square at depth d whose floor is at de = d - lv (foot wedges included)."""
    return _E.step_plan_new(d, n, w, e, nw, ne, lv)


def floor_rects(ww, ew, h, wnw, hnw, wne, hne):
    """FloorRects, as (x0, z0, x1, z1) rectangles."""
    top = 1.0 - h
    x0, x1 = ww, 1.0 - ew
    if x1 <= x0 or top <= 0:
        return []
    hc = max(hnw, hne)
    if hc <= 0:
        return [(x0, 0.0, x1, top)]
    zc = min(top, 1.0 - hc)
    out = []
    if zc > 0:
        out.append((x0, 0.0, x1, zc))
    ux0, ux1 = max(x0, wnw), min(x1, 1.0 - wne)
    if ux1 > ux0 and top > zc:
        out.append((ux0, zc, ux1, top))
    return out


def rect_poly(r):
    x0, z0, x1, z1 = r
    return [(x0, z0), (x0, z1), (x1, z1), (x1, z0)]


def faces(p):
    """The face polygons of a plan, z up: {'N': ..., 'W': ..., 'E': ..., 'CNW': ..., 'CNE': ...} (absent when 0)."""
    out = {}
    t = p["T"]
    if t > 0:
        yd = [(p["Lt"], 0.0), (1 - p["Rt"], 0.0), (1 - p["Rt"], p["HvR"]), (1 - p["R"], t), (p["L"], t), (p["Lt"], p["HvL"])]
        out["N"] = [(x, 1.0 - y) for x, y in yd]
    for east in (False, True):
        full = p["R"] if east else p["L"]
        if full <= 0:
            continue
        top = p["Rt"] if east else p["Lt"]
        hv = p["HvR"] if east else p["HvL"]
        if t <= 0:
            yd = [(0.0, 1.0), (0.0, 0.0), (full, 0.0), (full, 1.0)]
        else:
            yd = [(0.0, 1.0), (0.0, 0.0), (top, 0.0), (top, hv), (full, t), (full, 1.0)]
        q = [((1.0 - x) if east else x, 1.0 - y) for x, y in yd]
        if east:
            q.reverse()
        out["E" if east else "W"] = q
    for east in (False, True):
        w, h = (p["CneW"], p["CneH"]) if east else (p["CnwW"], p["CnwH"])
        if w <= 0:
            continue
        m = min(w, h)
        if east:
            out["CNE"] = [(1 - w, 1 - h + m), (1 - w, 1.0), (1.0, 1.0), (1.0, 1 - h)]
        else:
            out["CNW"] = [(0.0, 1 - h), (0.0, 1.0), (w, 1.0), (w, 1 - h + m)]
    # the foot wedges (three floors at a corner): a neighbour's taller face carried in (RM_PitReliefMath.WedgePoly)
    t = 1.0 - p["T"]
    if p.get("WgW", 0) > 0:
        out["WGW"] = [(0.0, t), (p["WgW"], t), (0.0, 1.0 - p["WgWh"])]
    if p.get("WgE", 0) > 0:
        out["WGE"] = [(1.0, t), (1.0, 1.0 - p["WgEh"]), (1.0 - p["WgE"], t)]
    if p.get("WgNW", 0) > 0:
        out["WGNW"] = [(p["L"], 1.0), (p["WgNWw"], 1.0), (p["L"], 1.0 - p["WgNW"])]
    if p.get("WgNE", 0) > 0:
        out["WGNE"] = [(1.0 - p["R"], 1.0), (1.0 - p["R"], 1.0 - p["WgNE"]), (1.0 - p["WgNEw"], 1.0)]
    return out


def floor_under_mitres(f):
    """FloorUnderMitres: restore the floor below each sloped corner foot."""
    top = 1.0 - f["T"]
    z0 = min(top, 1.0 - max(f["CnwH"], f["CneH"]))
    for east, w, h in ((False, f["CnwW"], f["CnwH"]), (True, f["CneW"], f["CneH"])):
        if w <= 0 or h <= 0:
            continue
        foot = 1.0 - h
        q = [(0.0, z0), (0.0, foot), (w, foot + min(w, h)), (w, z0)]
        if east:
            q = [(1.0 - x, z) for x, z in reversed(q)]
        yield clip_z_le(clip_x_le(clip_x_ge(q, f["L"]), 1.0 - f["R"]), top)


def floor_pieces(f):
    """The floor of a plan less its foot wedges (RM_PitReliefMath.FloorPieces): each wedge's slope cuts away its corner's side."""
    out = []
    rects = floor_rects(f["L"], f["R"], f["T"], f["CnwW"], f["CnwH"], f["CneW"], f["CneH"])
    wedges = [q for k, q in faces(f).items() if k.startswith("WG")]
    for q in itertools.chain(map(rect_poly, rects), floor_under_mitres(f)):
        for wq in wedges:
            (cx, cz), (ax, az), (bx, bz) = wq
            sc = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
            q = clip(q, lambda P: ((bx - ax) * (P[1] - az) - (bz - az) * (P[0] - ax)) * sc <= 0,
                     _cross_line(ax, az, bx, bz))
        if len(q) >= 3 and area(q) > 1e-9:
            out.append(q)
    return out


# ── polygon helpers ─────────────────────────────────────────────────────────────────────────────────────────────────
def clip(poly, inside, cross):
    """Sutherland-Hodgman against one half-plane: inside(p) -> bool, cross(p, q) -> the crossing point."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        pin, qin = inside(p), inside(q)
        if pin:
            out.append(p)
        if pin != qin:
            out.append(cross(p, q))
    return out


def _cross_line(ax, az, bx, bz):
    """The crossing of a segment with the line through (ax, az) and (bx, bz), for clip."""
    def f(P):
        return (bx - ax) * (P[1] - az) - (bz - az) * (P[0] - ax)

    def cross(p, q):
        t = f(p) / (f(p) - f(q))
        return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
    return cross


def clip_x_ge(poly, x0):
    return clip(poly, lambda p: p[0] >= x0, lambda p, q: (x0, p[1] + (q[1] - p[1]) * (x0 - p[0]) / (q[0] - p[0])))


def clip_x_le(poly, x1):
    return clip(poly, lambda p: p[0] <= x1, lambda p, q: (x1, p[1] + (q[1] - p[1]) * (x1 - p[0]) / (q[0] - p[0])))


def clip_z_le(poly, z1):
    return clip(poly, lambda p: p[1] <= z1, lambda p, q: (p[0] + (q[0] - p[0]) * (z1 - p[1]) / (q[1] - p[1]), z1))


def clip_z_ge(poly, z0):
    return clip(poly, lambda p: p[1] >= z0, lambda p, q: (p[0] + (q[0] - p[0]) * (z0 - p[1]) / (q[1] - p[1]), z0))


def area(poly):
    if len(poly) < 3:
        return 0.0
    a = 0.0
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        a += p[0] * q[1] - q[0] * p[1]
    return abs(a) * 0.5


def inside_poly(poly, x, z):
    """Point in a convex-or-star polygon (even-odd), boundary excluded by the caller's margin."""
    c = False
    for i, p in enumerate(poly):
        q = poly[i - 1]
        if (p[1] > z) != (q[1] > z):
            xc = p[0] + (q[0] - p[0]) * (z - p[1]) / (q[1] - p[1])
            if x < xc:
                c = not c
    return c


# ── the rule ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def sheet_pieces(d, n, s, w, e, nw, ne, lv, wet_x=(0.0, 1.0), wet_z=(0.0, 1.0)):
    """The ONE sheet over a square: polygons, never overlapping. Empty when no liquid stands (lv <= 0).
    wet_x / wet_z: the part of the square a shut sluice leaves wet (sluice_half)."""
    if lv <= 0 or d <= 0:
        return []
    f = plan(d, n, s, w, e, nw, ne, 0.0)
    wp = plan(d, n, s, w, e, nw, ne, lv)
    pieces = floor_pieces(f)
    fc = faces(f)
    de = d - lv
    # a wedge's wall hangs from its diagonal: its dry part reaches the drop law of that drop at the liquid's level
    for k, top in (("WGW", nw), ("WGE", ne)):
        if k in fc:
            pieces.append(clip_z_le(fc[k], 1.0 - hd(de - top)))
    if "WGNW" in fc:
        pieces.append(clip_x_ge(fc["WGNW"], wd(de - nw)))
    if "WGNE" in fc:
        pieces.append(clip_x_le(fc["WGNE"], 1.0 - wd(de - ne)))
    if "N" in fc:
        pieces.append(clip_z_le(fc["N"], 1.0 - wp["T"]))
    if "W" in fc:
        pieces.append(clip_x_ge(fc["W"], wp["L"]))
    if "E" in fc:
        pieces.append(clip_x_le(fc["E"], 1.0 - wp["R"]))
    if "CNW" in fc:
        pieces.append(clip_x_ge(fc["CNW"], wp["CnwW"]))
        # the foot: the part of the corner piece west of its dry width but below its dry height (the riser's waterline)
        pieces.append(clip_z_le(clip_x_le(fc["CNW"], wp["CnwW"]), 1.0 - hd(max(0.0, de - nw))))
    if "CNE" in fc:
        pieces.append(clip_x_le(fc["CNE"], 1.0 - wp["CneW"]))
        pieces.append(clip_z_le(clip_x_ge(fc["CNE"], 1.0 - wp["CneW"]), 1.0 - hd(max(0.0, de - ne))))
    out = []
    for q in pieces:
        q = clip_z_le(clip_z_ge(clip_x_le(clip_x_ge(q, wet_x[0]), wet_x[1]), wet_z[0]), wet_z[1])
        if area(q) > 1e-7:
            out.append(q)
    return out


def sluice_half(rot, wet_low, wet_high):
    """The part of a shut sluice's square that carries the sheet. rot 1/3 (side view) parts west (low) from east (high);
    rot 0/2 (face on) parts south (low) from north (high). wet_low / wet_high: the across-neighbour on that side holds liquid.
    Only one wet side halves it; both or neither leave the whole square."""
    if wet_low == wet_high:
        return (0.0, 1.0), (0.0, 1.0)
    half = (0.0, 0.5) if wet_low else (0.5, 1.0)
    if rot in (1, 3):
        return half, (0.0, 1.0)
    return (0.0, 1.0), half


def reprints_floor(dug, holds_liquid, any_neighbour_liquid_terrain):
    """A dry dug square bordering liquid terrain prints its own floor over vanilla's edge fade of that liquid."""
    return bool(dug and not holds_liquid and any_neighbour_liquid_terrain)


def sheet_alpha(clarity, level_m, wet_alpha):
    """The square's one alpha: the liquid's own (1 - Seen at the level) composed with the wet-ground darkening, as one overlay."""
    seen = 1.0 if clarity <= 0 else clarity ** level_m   # a stand-in for RM_UnderLiquid.Seen: monotone in level, same per level
    sa = 1.0 - seen
    return 1.0 - (1.0 - wet_alpha) * (1.0 - sa)


# ── the independent oracle: a point's true depth, from the dry plan, by inverting the drop law ───────────────────────────
def _inv(fn, target, hi=40.0):
    lo = 0.0
    for _ in range(60):
        mid = (lo + hi) * 0.5
        if fn(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) * 0.5


def depth_at(d, n, s, w, e, nw, ne, x, z):
    """The depth (notches) of the dry-pit surface seen at (x, z): None on a region boundary (within 1e-3) or outside every region."""
    f = plan(d, n, s, w, e, nw, ne, 0.0)
    fc = faces(f)
    hits = []
    for k, q in fc.items():
        if inside_poly(q, x, z):
            hits.append(k)
    if len(hits) > 1:
        return None
    if not hits:
        for q in floor_pieces(f):
            if inside_poly(q, x, z):
                return float(d)
        return None
    # a face point stands its distance from the face's edge down the drop law of its wall, from that wall's top
    k = hits[0]
    if k == "N":
        return n + _inv(hd, 1.0 - z)
    if k == "W":
        return w + _inv(wd, x)
    if k == "E":
        return e + _inv(wd, 1.0 - x)
    if k == "CNW":   # a corner piece is bounded by its width drop AND its height drop: it stands as deep as the deeper of the two
        return nw + max(_inv(wd, x), _inv(hd, 1.0 - z))
    if k == "CNE":
        return ne + max(_inv(wd, 1.0 - x), _inv(hd, 1.0 - z))
    if k == "WGNW":
        return nw + _inv(wd, x)
    if k == "WGNE":
        return ne + _inv(wd, 1.0 - x)
    if k == "WGW":
        return nw + _inv(hd, 1.0 - z)
    return ne + _inv(hd, 1.0 - z)


# ── the sweep ───────────────────────────────────────────────────────────────────────────────────────────────────────────
GRID = 24


def samples():
    for i in range(GRID):
        for j in range(GRID):
            yield (i + 0.5) / GRID, (j + 0.37) / GRID


def near_edge(polys, x, z, eps=2e-3):
    for q in polys:
        for i, p in enumerate(q):
            r = q[i - 1]
            dx, dz = r[0] - p[0], r[1] - p[1]
            L2 = dx * dx + dz * dz
            if L2 <= 0:
                continue
            t = max(0.0, min(1.0, ((x - p[0]) * dx + (z - p[1]) * dz) / L2))
            if math.hypot(x - (p[0] + t * dx), z - (p[1] + t * dz)) < eps:
                return True
    return False


def check_square(nb, lv, fails, label):
    d, n, s, w, e, nw, ne = nb
    pieces = sheet_pieces(d, n, s, w, e, nw, ne, lv)
    f = plan(d, n, s, w, e, nw, ne, 0.0)
    region = list(faces(f).values()) + floor_pieces(f)
    de = d - lv
    for x, z in samples():
        if near_edge(pieces + region, x, z):
            continue
        cover = sum(1 for q in pieces if inside_poly(q, x, z))
        if cover > 1:
            fails.append("%s lv=%.2f: %d sheet pieces overlap at (%.3f, %.3f)" % (label, lv, cover, x, z))
            return
        z_true = depth_at(d, n, s, w, e, nw, ne, x, z)
        if z_true is None:
            fails.append("%s: dry geometry does not tile the square at (%.3f, %.3f)" % (label, x, z))
            return
        wet = lv > 0 and z_true > de + 1e-4
        if abs(z_true - de) < 1e-3:
            continue
        if wet != (cover == 1):
            fails.append("%s lv=%.2f: at (%.3f, %.3f) depth %.3f vs waterline %.3f: sheet %s, truth %s"
                         % (label, lv, x, z, z_true, de, cover == 1, wet))
            return
    # a corner piece hangs from its diagonal's top like the riser beside it: above the line it is drawn the size the plan at the liquid's
    # level gives it (width AND height by the drop law of the drop to the line), the rest of it lies under the sheet. Its width alone
    # decided this once, and the narrow foot of a corner piece stood below the riser's waterline as a pointed tail (his walk
    # 2026-12-12, station 1, the islands' lower corners in water).
    fc = faces(f)
    for key, top, east in (("CNW", nw, False), ("CNE", ne, True)):
        q = fc.get(key)
        if not q:
            continue
        cw, ch = wd(max(0.0, de - top)), hd(max(0.0, de - top))
        for x, z in samples():
            if not inside_poly(q, x, z) or near_edge(pieces + [q], x, z):
                continue
            dry = ((x > 1.0 - cw) if east else (x < cw)) and z > 1.0 - ch
            covered = any(inside_poly(p, x, z) for p in pieces)
            if dry == covered:
                fails.append("%s lv=%.2f: corner piece %s at (%.3f, %.3f): %s but the sheet %s it (dry part is x %s %.3f and z > %.3f)"
                             % (label, lv, key, x, z, "dry" if dry else "drowned", "covers" if covered else "leaves bare",
                                ">" if east else "<", (1.0 - cw) if east else cw, 1.0 - ch))
                return


def pit_grids():
    """The walk map's pit shapes and the stepped ones: dict name -> {(x, z): depth}."""
    out = {}
    def rect(x0, z0, w, h, d, g=None):
        g = {} if g is None else g
        for x in range(x0, x0 + w):
            for z in range(z0, z0 + h):
                g[(x, z)] = d
        return g
    for d in (1, 2, 3, 4, 10):
        out["3x3 d%d" % d] = rect(0, 0, 3, 3, d)
    out["5x1 d1 (E/W sluice)"] = rect(0, 0, 5, 1, 1)
    out["1x5 d1 (N/S sluice)"] = rect(0, 0, 1, 5, 1)
    out["1x1 d2 in 4 (hole in a hole)"] = rect(1, 1, 1, 1, 8, rect(0, 0, 3, 3, 4))   # the inner rect is written last: it was written first and overwritten
    out["L d4/d2"] = rect(0, 0, 4, 2, 2, rect(0, 2, 2, 2, 4))
    out["stepped 4 beside 8"] = rect(0, 0, 2, 3, 4, rect(2, 0, 2, 3, 8))
    out["inner block d2 in d6 (corner pieces)"] = rect(2, 2, 1, 1, 2, rect(0, 0, 5, 5, 6))   # as above: the block was overwritten by its own pit, so no corner piece was ever swept
    # three floors at a corner (the foot wedges, 2026-12-12): under a north face, and beside a side strip
    out["three floors, wedge under the face"] = rect(0, 2, 2, 2, 2, rect(2, 2, 2, 2, 6, rect(0, 0, 4, 4, 12)))
    out["three floors, wedge beside the strip"] = rect(0, 2, 1, 2, 2, rect(0, 0, 1, 2, 6, rect(0, 0, 3, 4, 12)))
    return out


def neighbours(g, x, z):
    D = lambda a, b: g.get((a, b), 0)
    return (D(x, z), D(x, z + 1), D(x, z - 1), D(x - 1, z), D(x + 1, z), D(x - 1, z + 1), D(x + 1, z + 1))


def sweep():
    fails = []
    squares = 0
    for name, g in pit_grids().items():
        dmax = max(g.values())
        levels = sorted(set([0.25 * k for k in range(1, int(dmax * 4) + 1)]))
        for lv in levels:
            # one body at one level: every square whose floor lies below the surface holds liquid lv - (dmax - d)
            alphas = set()
            for (x, z), d in g.items():
                own = lv - (dmax - d)
                if own <= 0:
                    if sheet_pieces(*neighbours(g, x, z), own):
                        fails.append("%s: a square holding no liquid draws a sheet" % name)
                    continue
                check_square(neighbours(g, x, z), own, fails, "%s (%d,%d)" % (name, x, z))
                alphas.add(round(sheet_alpha(0.6, lv * 0.5, 0.15), 9))
                squares += 1
            if len(alphas) > 1:
                fails.append("%s lv=%.2f: one body draws %d alphas" % (name, lv, len(alphas)))
        # the surface is continuous across square edges inside one pit (two wet squares side by side)
        for (x, z), d in g.items():
            for dx, dz in ((1, 0), (0, 1)):
                o = (x + dx, z + dz)
                if g.get(o) != d:
                    continue
                lv = d
                a = sheet_pieces(*neighbours(g, x, z), lv)
                b = sheet_pieces(*neighbours(g, *o), lv)
                for k in range(1, 20):
                    t = k / 20.0
                    pa = (1 - 1e-4, t) if dx else (t, 1 - 1e-4)
                    pb = (1e-4, t) if dx else (t, 1e-4)
                    ia = any(inside_poly(q, *pa) for q in a)
                    ib = any(inside_poly(q, *pb) for q in b)
                    if ia != ib and not near_edge(a, *pa) and not near_edge(b, *pb):
                        fails.append("%s: the surface breaks between (%d,%d) and (%d,%d) at %.2f" % (name, x, z, o[0], o[1], t))
                        break
    # a sluice in both axes, each side wet and dry
    for rot in (0, 1, 2, 3):
        for wl, wh in itertools.product((False, True), repeat=2):
            wx, wz = sluice_half(rot, wl, wh)
            pieces = sheet_pieces(1, 0, 0, 1, 1, 0, 0, 1.0, wx, wz) if rot in (1, 3) else sheet_pieces(1, 1, 1, 0, 0, 0, 0, 1.0, wx, wz)
            a = sum(area(q) for q in pieces)
            axis_low = (0.25, 0.5) if rot in (1, 3) else (0.5, 0.25)
            axis_high = (0.75, 0.5) if rot in (1, 3) else (0.5, 0.75)
            low_in = any(inside_poly(q, *axis_low) for q in pieces)
            high_in = any(inside_poly(q, *axis_high) for q in pieces)
            want_low = wl or not wh
            want_high = wh or not wl
            if low_in != want_low or high_in != want_high:
                fails.append("sluice rot %d low %s high %s: sheet low %s high %s (area %.3f)" % (rot, wl, wh, low_in, high_in, a))
    # the drained square's floor reprint
    for dug, holds, nbr in itertools.product((False, True), repeat=3):
        if reprints_floor(dug, holds, nbr) != (dug and not holds and nbr):
            fails.append("reprint truth table at dug=%s holds=%s nbr=%s" % (dug, holds, nbr))
    return squares, fails


if __name__ == "__main__":
    squares, fails = sweep()
    for f in fails[:40]:
        print("FAIL", f)
    print("water_surface: %d wet squares swept, %d failures" % (squares, len(fails)))
    sys.exit(1 if fails else 0)
