"""The offline model of the pit's JOINS (faces, black outline, pale lip band) under the stepped relief draw: what the walls layer
(Source/Superdeep/RM_ExcavationWalls.cs, relief path) draws on each square, the rules before and after the user's walk of
2026-12-12, and the checks that read every corner and join kind.

The user, walking FlowWorks 0.2.0 at station 1 ("Very large pit, many shapes"), about 12:30 AM PST 2026-12-12: "Here you can see
the cliffs should hit the side walls of the pit at the height they represent, NOT the top of the whole pit (farther down). At
the southern edge of the pit, the black highlights don't come together smoothly ... Many, many strange corners, black outlines
sometimes come together and sometimes overextend. Even the white highlights that show the "high" side often don't come together
smoothly. They are sometimes overlapping each other and add whiteness. Sometimes they don't come together all the way leaving an
empty notch. SO MANY joining problems to work out. Do this offline first."

Coordinates: one square is x 0..1 west to east, y 0..1 DOWN from its north edge (RM_PitReliefMath.StepPlan's frame). A 3x3
neighbourhood n9 is rows north first: n9[0] = (nw, n, ne), n9[1] = (w, d, e), n9[2] = (sw, s, se). Depths in notches (0.5 m).

    python3 src/RimMandrake/FlowWorks/model/pitedges.py            the sweep: every join kind x 4 sides x height pairs, old and new
    python3 src/RimMandrake/FlowWorks/model/pitedges.py --sheet D   render the before/after sheet into folder D
    python3 src/RimMandrake/FlowWorks/model/pitedges.py --golden write|check   the C# join golden (SelfTest/PitEdgeJoinChecks.cs)
"""
from __future__ import annotations

import math
import sys

import numpy as np
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ── the face laws ────────────────────────────────────────────────────────────────────────────────────────────────────────
# The drop law (RM_PitLookMath, bar pit_depth_reads_beside_pawn: "Equal drops show equal walls, inside a pit or outside it").
MAX_WALL, MAX_SIDE, RATE = 0.72, 0.34, 0.21
EDGE = 0.035          # RM_PitLookMath.UniformEdgeLineWidth: "A pit's edge is one thin black line of even width"
LIP = 0.07            # RM_PitReliefMath.LipBand


def hd(x: float) -> float:
    """RM_PitLookMath.WallHeightForDrop: the north band's height over a drop of x notches."""
    return 0.0 if x <= 0 else min(MAX_WALL, MAX_WALL * (1.0 - math.exp(-RATE * x)))


def wd(x: float) -> float:
    """RM_PitLookMath.SideWidthForDrop: a side strip's width over a drop of x notches."""
    return 0.0 if x <= 0 else min(MAX_SIDE, MAX_SIDE * (1.0 - math.exp(-RATE * x)))


# The stepped curves (RM_PitReliefMath.StepH / StepW, absolute depth): today's PlanStep sizes its joins with these.
_STEP_N = [0.0, 0.7 * 0.12, 0.7 * 0.23, 0.7 * 0.35, 0.7 * 0.50]
_STEP_S = [0.0, 0.06, 0.11, 0.17, 0.23, 0.29]


def _face_at(table, x):
    if x <= 0:
        return 0.0
    last = len(table) - 1
    if x >= last:
        return table[last]
    lo = int(x)
    return table[lo] + (table[lo + 1] - table[lo]) * (x - lo)


def step_h(x: float) -> float:
    if x <= 0:
        return 0.0
    if x <= 4:
        return _face_at(_STEP_N, x)
    z = x * 0.5
    if z <= 4.0:
        return _STEP_N[4] + 0.085 * (z - 2.0)
    return _STEP_N[4] + 2 * 0.085 + 0.078 * math.log2(min(z, 20.0) / 4.0)


def step_w(x: float) -> float:
    if x <= 0:
        return 0.0
    z = x * 0.5
    if z <= 2.5:
        return _face_at(_STEP_S, x)
    rise = (1.0 - (2.5 / min(z, 20.0)) ** 0.6) / (1.0 - (2.5 / 20.0) ** 0.6)
    return _STEP_S[5] + (0.46 - _STEP_S[5]) * rise


SOUTH_LINING_BY_DROP = [0.0, 0.045, 0.055, 0.065, 0.08]   # RM_WallFaceMath.SouthLiningByDrop
RIM_LINE = SIDE_LINE = 0.04                               # RM_WallFaceMath.RimLine / SideLine


def south_lining(drop: int) -> float:
    return 0.0 if drop <= 0 else SOUTH_LINING_BY_DROP[min(drop, len(SOUTH_LINING_BY_DROP) - 1)]


# ── one square's plan ────────────────────────────────────────────────────────────────────────────────────────────────────

class Plan:
    """What the walls layer draws on one square: faces (kind, polygon), outline rectangles (x0, y0, x1, y1), lip rectangles."""

    def __init__(self):
        self.faces: list[tuple[str, list[tuple[float, float]]]] = []
        self.lines: list[tuple[float, float, float, float]] = []
        self.lips: list[tuple[float, float, float, float]] = []
        self.sp: dict = {}


def _side_poly(full, top, hv, t, east, cw=0.0, ch=0.0):
    if t <= 0 and cw > 0:
        # a corner piece above it (the mouth of a shallower cut, step_plan_new): the strip starts along the piece's mitred foot
        m = min(cw, ch)
        pts = [(0.0, 1.0), (0.0, ch), (full, ch - m * full / cw), (full, 1.0)]
    elif t <= 0:
        pts = [(0.0, 1.0), (0.0, 0.0), (full, 0.0), (full, 1.0)]
    else:
        pts = [(0.0, 1.0), (0.0, 0.0), (top, 0.0), (top, hv), (full, t), (full, 1.0)]
    if east:
        pts = [(1.0 - x, y) for x, y in pts]
    return pts


def _corner_poly(east, w, h):
    """RM_PitReliefMath.CornerPoly in y-down: the side face continued down by h beside the block, its foot mitred."""
    m = min(w, h)
    if east:
        return [(1.0 - w, h - m), (1.0 - w, 0.0), (1.0, 0.0), (1.0, h)]
    return [(0.0, h), (0.0, 0.0), (w, 0.0), (w, h - m)]


def _faces_of(sp) -> list:
    out = []
    t = sp["T"]
    if t > 0:
        out.append(("north", [(sp["Lt"], 0.0), (1.0 - sp["Rt"], 0.0), (1.0 - sp["Rt"], sp["HvR"]), (1.0 - sp["R"], t),
                              (sp["L"], t), (sp["Lt"], sp["HvL"])]))
    if sp["L"] > 0:
        out.append(("west", _side_poly(sp["L"], sp["Lt"], sp["HvL"], t, False, sp["CnwW"], sp["CnwH"])))
    if sp["R"] > 0:
        out.append(("east", _side_poly(sp["R"], sp["Rt"], sp["HvR"], t, True, sp["CneW"], sp["CneH"])))
    if sp["CnwW"] > 0:
        out.append(("corner_nw", _corner_poly(False, sp["CnwW"], sp["CnwH"])))
    if sp["CneW"] > 0:
        out.append(("corner_ne", _corner_poly(True, sp["CneW"], sp["CneH"])))
    return out + _wedge_faces(sp)


def _wedge_faces(sp):
    out = []
    t = sp["T"]
    if sp.get("WgW", 0) > 0:
        out.append(("wedge_w", [(0.0, t), (sp["WgW"], t), (0.0, sp["WgWh"])]))
    if sp.get("WgE", 0) > 0:
        out.append(("wedge_e", [(1.0, t), (1.0, sp["WgEh"]), (1.0 - sp["WgE"], t)]))
    if sp.get("WgNW", 0) > 0:
        out.append(("wedge_nw", [(sp["L"], 0.0), (sp["WgNWw"], 0.0), (sp["L"], sp["WgNW"])]))
    if sp.get("WgNE", 0) > 0:
        out.append(("wedge_ne", [(1.0 - sp["WgNEw"], 0.0), (1.0 - sp["R"], 0.0), (1.0 - sp["R"], sp["WgNE"])]))
    return out


def plan_old(n9, lv: float = 0.0) -> Plan:
    """Today's draw, as shipped: RM_PitReliefMath.PlanStep (stepped curves), then RM_PitLookMath.NormalizeNestedWalls (the drop
    law over T, L, R and Sl only), OutlineStep, CornerLines and LipBands of RM_ExcavationWalls."""
    (nw, n, ne), (w, d, e), (sw, s, se) = n9
    p = Plan()
    if d <= 0:
        return p
    de = d - max(lv, 0.0)
    sp = dict(T=0.0, L=0.0, R=0.0, Lt=0.0, Rt=0.0, HvL=0.0, HvR=0.0, CnwW=0.0, CnwH=0.0, CneW=0.0, CneH=0.0)
    # PlanStep
    sp["T"] = step_h(de) - step_h(n) if n < de else 0.0
    sp["L"] = step_w(de) - step_w(w) if w < de else 0.0
    sp["R"] = step_w(de) - step_w(e) if e < de else 0.0
    sp["Lt"] = step_w(n) - step_w(w) if n < de and w < n else 0.0
    sp["Rt"] = step_w(n) - step_w(e) if n < de and e < n else 0.0
    sp["HvL"] = step_h(min(w, de)) - step_h(n) if n < de and w > n else 0.0
    sp["HvR"] = step_h(min(e, de)) - step_h(n) if n < de and e > n else 0.0
    if n >= d and w >= d and nw < de:
        sp["CnwW"], sp["CnwH"] = step_w(de) - step_w(nw), step_h(de) - step_h(nw)
    if n >= d and e >= d and ne < de:
        sp["CneW"], sp["CneH"] = step_w(de) - step_w(ne), step_h(de) - step_h(ne)
    lip_n0, lip_n1 = sp["Lt"], 1.0 - sp["Rt"]
    lip_w0 = sp["HvL"] if n < d else 0.0
    lip_e0 = sp["HvR"] if n < d else 0.0
    # NormalizeNestedWalls
    eff = max(0.0, de)
    sp["T"] = hd(eff - n) if n < eff else 0.0
    sp["L"] = wd(eff - w) if w < eff else 0.0
    sp["R"] = wd(eff - e) if e < eff else 0.0
    sl = EDGE if d > s else 0.0
    p.sp = sp
    p.faces = _faces_of(sp)
    # OutlineStep
    if sl > 0:
        p.lines.append((0.0, 1.0 - sl, 1.0, 1.0))
    if n < d and lip_n1 > lip_n0:
        p.lines.append((lip_n0, 0.0, lip_n1, RIM_LINE))
    if w < d and lip_w0 < 1:
        p.lines.append((0.0, lip_w0, SIDE_LINE, 1.0))
    if e < d and lip_e0 < 1:
        p.lines.append((1.0 - SIDE_LINE, lip_e0, 1.0, 1.0))
    # CornerLines (ClosesCorner)
    if n >= d and w >= d and nw < d:
        p.lines.append((0.0, 0.0, SIDE_LINE, RIM_LINE))
    if n >= d and e >= d and ne < d:
        p.lines.append((1.0 - SIDE_LINE, 0.0, 1.0, RIM_LINE))
    if s >= d and w >= d and sw < d:
        p.lines.append((0.0, 1.0 - south_lining(d - sw), SIDE_LINE, 1.0))
    if s >= d and e >= d and se < d:
        p.lines.append((1.0 - SIDE_LINE, 1.0 - south_lining(d - se), 1.0, 1.0))
    # LipBands (the pale band of this floor where a neighbour is deeper)
    b = LIP
    L, R, T = sp["L"], sp["R"], sp["T"]
    if s > d:
        p.lips.append(_rect(L, 1.0 - b, 1.0 - R, 1.0))
    if n > d:
        p.lips.append(_rect(max(L, sp["CnwW"]), 0.0, 1.0 - max(R, sp["CneW"]), b))
    if w > d:
        p.lips.append(_rect(0.0, max(T, sp["CnwH"]), b, 1.0))
    if e > d:
        p.lips.append(_rect(1.0 - b, max(T, sp["CneH"]), 1.0, 1.0))
    return p


# ── the new joins: one face law for every size, and every line and lip band ends where the floor it marks ends ──────────────

def step_plan_new(d, n, w, e, nw, ne, lv=0.0, mouth=True) -> dict:
    """PlanStep under one law: every face size, the join sizes included, is the drop law of the wall it draws (its top to
    this floor), so a riser's top meets a side strip at exactly the width that strip shows at the riser's top depth.

    mouth (the walk of 2026-12-12, station 24: "Graphical tangle ... where a higher channel enters a lower pit, at the corners
    where they touch"): a corner piece stands in a north corner wherever the north square hangs no band over this one and the
    square beside it hangs a north band (its diagonal shallower than its visible floor): as wide as the north square's strip
    above it, as tall as that band, its foot mitred. Beside a SHALLOWER square (a channel's mouth) the step's strip then starts
    along that foot, so no part of the step stands beside the band above the shallower floor. False: the rules of the first
    walk of 2026-12-12 (a corner piece only beside a square at least as deep; a 45-degree wedge under the north square's strip)."""
    sp = dict(T=0.0, L=0.0, R=0.0, Lt=0.0, Rt=0.0, HvL=0.0, HvR=0.0, CnwW=0.0, CnwH=0.0, CneW=0.0, CneH=0.0)
    if d <= 0:
        return sp
    de = d - max(lv, 0.0)
    if n < de:
        sp["T"] = hd(de - n)
        if w < n:
            sp["Lt"] = wd(n - w)
        if e < n:
            sp["Rt"] = wd(n - e)
        if w > n:
            sp["HvL"] = hd(min(w, de) - n)
        if e > n:
            sp["HvR"] = hd(min(e, de) - n)
    if w < de:
        sp["L"] = wd(de - w)
    if e < de:
        sp["R"] = wd(de - e)
    if mouth:
        if n >= d and nw < min(w, de):
            sp["CnwW"], sp["CnwH"] = wd(de - nw), hd(min(w, de) - nw)
        if n >= d and ne < min(e, de):
            sp["CneW"], sp["CneH"] = wd(de - ne), hd(min(e, de) - ne)
    else:
        if n >= d and w >= d and nw < de:
            sp["CnwW"], sp["CnwH"] = wd(de - nw), hd(de - nw)
        if n >= d and e >= d and ne < de:
            sp["CneW"], sp["CneH"] = wd(de - ne), hd(de - ne)
    # foot wedges: where one wall stands on this floor with two drops side by side (three floors meet at a corner), the
    # taller face's foot is carried into this square's shorter face by a 45-degree wedge instead of a sudden step
    sp["WgW"] = sp["WgE"] = sp["WgNW"] = sp["WgNE"] = 0.0
    sp["WgWh"] = sp["WgEh"] = sp["WgNWw"] = sp["WgNEw"] = 0.0
    if n < de and w == d and nw < n:            # the west square's band, over the higher nw, is taller than this one's
        sp["WgWh"] = hd(de - nw)
        sp["WgW"] = sp["WgWh"] - sp["T"]
    if n < de and e == d and ne < n:
        sp["WgEh"] = hd(de - ne)
        sp["WgE"] = sp["WgEh"] - sp["T"]
    if not mouth and w < de and n == d and nw < w:   # the north square's west strip, under the higher nw, is wider
        sp["WgNWw"] = wd(de - nw)
        sp["WgNW"] = sp["WgNWw"] - sp["L"]
    if not mouth and e < de and n == d and ne < e:
        sp["WgNEw"] = wd(de - ne)
        sp["WgNE"] = sp["WgNEw"] - sp["R"]
    return sp


def floor_edge_span(n9, side: str, water=None, mouth=True) -> tuple[float, float]:
    """Where the HIGHER neighbour's floor touches the shared edge, in this square's frame (0..1 along the edge, west to east or
    north to south): the neighbour's floor less its own faces that reach that edge. The black line and the lip band both span
    exactly this, so they end where that floor ends (at the neighbour's own side strip or corner piece), on all four sides.

    water: the liquid's line (notches below the ground; None dry). A neighbour's face shows only down to that line and the rest
    lies under the liquid, so the line runs on over the drowned part to the dry face (his walk of 2026-12-12, station 1:
    "Regions that are under water should also have their black frame drawn underwater as well")."""
    (nw, n, ne), (w, d, e), (sw, s, se) = n9

    def drop(top, floor):           # a face's visible drop: from its top to the neighbour's floor or the liquid's line
        return (floor if water is None else min(floor, water)) - top

    if side == "n":     # the north neighbour's south edge: its full-height side strips
        return (wd(drop(nw, n)) if nw < n else 0.0), 1.0 - (wd(drop(ne, n)) if ne < n else 0.0)
    if side == "s":     # the south neighbour's north edge: its side strips and its corner pieces (it has no north band:
        if mouth:       # this square is deeper); a corner piece stands beside a strip at a channel's mouth (step_plan_new)
            a0 = max(wd(drop(sw, s)) if sw < s else 0.0, wd(drop(w, s)) if w < min(sw, s) else 0.0)
            a1 = max(wd(drop(se, s)) if se < s else 0.0, wd(drop(e, s)) if e < min(se, s) else 0.0)
        else:
            a0 = wd(drop(sw, s)) if sw < s else (wd(drop(w, s)) if w < s else 0.0)
            a1 = wd(drop(se, s)) if se < s else (wd(drop(e, s)) if e < s else 0.0)
        return a0, 1.0 - a1
    if side == "w":     # the west neighbour's east edge: its north band's end, else its north-east corner piece
        return (hd(drop(nw, w)) if nw < w else (hd(drop(n, w)) if n < w else 0.0)), 1.0
    if side == "e":
        return (hd(drop(ne, e)) if ne < e else (hd(drop(n, e)) if n < e else 0.0)), 1.0
    raise ValueError(side)


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def closes_corner_new(d, da, db, dg) -> bool:
    """Does this square draw the EDGE x EDGE square at the corner it shares with diagonal dg? When dg is higher than this square
    and than both squares beside it (da, db): each of those draws its line along dg to this corner, and the square closes their
    L. (The old ClosesCorner asked da, db >= d, and left the turn open where this square is deeper than its sides.)"""
    return d > dg and da > dg and db > dg


def plan_new(n9, lv: float = 0.0, water=None, mouth: bool = True) -> Plan:
    """The joins after the walk of 2026-12-12:
      faces    one law: every size, joins included, is the drop law of its own wall (step_plan_new);
      outline  one width (EDGE) for every piece; a line along an edge spans exactly where the higher floor touches that edge
               (floor_edge_span), so it stops at that floor's own side strip on the north and the south alike; the corner
               square that closes an L turn is EDGE x EDGE;
      lip band drawn on this square's floor along each edge whose neighbour is deeper, over the floor only, its corners laid
               once (no doubled whiteness), and an inside corner (only the diagonal deeper, both squares beside it level with
               this one) closed by one LIP x LIP square (no notch)."""
    (nw, n, ne), (w, d, e), (sw, s, se) = n9
    p = Plan()
    sp = step_plan_new(d, n, w, e, nw, ne, lv, mouth)
    p.sp = sp
    if d > 0:
        p.faces = _faces_of(sp)
        k = EDGE
        if n < d:
            a0, a1 = floor_edge_span(n9, "n", water, mouth)
            if a1 > a0:
                p.lines.append((a0, 0.0, a1, k))
        if s < d:
            a0, a1 = floor_edge_span(n9, "s", water, mouth)
            if a1 > a0:
                p.lines.append((a0, 1.0 - k, a1, 1.0))
        if w < d:
            t0, t1 = floor_edge_span(n9, "w", water, mouth)
            if t1 > t0:
                p.lines.append((0.0, t0, k, t1))
        if e < d:
            t0, t1 = floor_edge_span(n9, "e", water, mouth)
            if t1 > t0:
                p.lines.append((1.0 - k, t0, 1.0, t1))
        # the corner square closes the L the lines of the two squares beside a corner make round a HIGHER diagonal square
        # (both squares beside it deeper than it, so each draws its line along it to this corner)
        if closes_corner_new(d, n, w, nw):
            p.lines.append((0.0, 0.0, k, k))
        if closes_corner_new(d, n, e, ne):
            p.lines.append((1.0 - k, 0.0, 1.0, k))
        if closes_corner_new(d, s, w, sw):
            p.lines.append((0.0, 1.0 - k, k, 1.0))
        if closes_corner_new(d, s, e, se):
            p.lines.append((1.0 - k, 1.0 - k, 1.0, 1.0))
    p.lips = lip_polys_new(n9, sp)
    return p


def lip_polys_new(n9, sp) -> list:
    """The lip band of one square as polygons that overlap nowhere: the north and south bands take the corners they reach, the
    west and east bands run between them; a band beside a corner piece starts along the piece's mitred foot (no bare wedge
    under the mitre); an inside corner (the diagonal deeper, both squares beside it level with this one) gets one LIP x LIP
    square. Undug ground has none (the walls layer draws nothing on it)."""
    (nw, n, ne), (w, d, e), (sw, s, se) = n9
    b = LIP
    L, R, T = sp["L"], sp["R"], sp["T"]
    out = []
    if d <= 0:
        return out          # undug ground draws no pit art (the walls layer skips it), so no lip band, as shipped
    n_band = s_band = None
    if n > d:
        n_band = (max(L, sp["CnwW"]), 1.0 - max(R, sp["CneW"]))
        if n_band[1] > n_band[0]:
            out.append(_rect(n_band[0], 0.0, n_band[1], b))
        else:
            n_band = None
    if s > d and 1.0 - R > L:
        s_band = (L, 1.0 - R)
        out.append(_rect(L, 1.0 - b, 1.0 - R, 1.0))
    for east, nb, cw, ch in ((False, w, sp["CnwW"], sp["CnwH"]), (True, e, sp["CneW"], sp["CneH"])):
        if nb <= d:
            continue
        # bottom: under the south band where it reaches this side
        bot = 1.0 - b if s_band and ((not east and s_band[0] < b) or (east and s_band[1] > 1.0 - b)) else 1.0
        n_reach = n_band and ((not east and n_band[0] < b) or (east and n_band[1] > 1.0 - b))
        if cw > 0:
            # beside the piece: its mitred foot runs from (side, ch) up to (side + cw, ch - min(cw, ch)) (CornerPoly)
            m = min(cw, ch)
            if b <= cw:
                polys = [[(0.0, ch), (b, ch - m * b / cw), (b, bot), (0.0, bot)]]
            else:
                start = b if n_reach else 0.0
                polys = [[(0.0, ch), (cw, ch - m), (cw, bot), (0.0, bot)], _rect(cw, start, b, bot)]
        elif n_reach:
            polys = [_rect(0.0, b, b, bot)] if bot > b else []
        else:
            polys = [_rect(0.0, T, b, bot)] if bot > T else []
        for poly in polys:
            out.append([(1.0 - x, y) for x, y in poly][::-1] if east else poly)
    if n == d and w == d and nw > d:
        out.append(_rect(0.0, 0.0, b, b))
    if n == d and e == d and ne > d:
        out.append(_rect(1.0 - b, 0.0, 1.0, b))
    if s == d and w == d and sw > d:
        out.append(_rect(0.0, 1.0 - b, b, 1.0))
    if s == d and e == d and se > d:
        out.append(_rect(1.0 - b, 1.0 - b, 1.0, 1.0))
    return out


# ── a whole grid ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def n9_at(grid, r, c):
    """The 3x3 depths round (r, c); a square off the grid reads level with this one (no wall into the map edge)."""
    d = grid[r][c]
    rows, cols = len(grid), len(grid[0])
    return tuple(tuple(grid[r + dr][c + dc] if 0 <= r + dr < rows and 0 <= c + dc < cols else d for dc in (-1, 0, 1))
                 for dr in (-1, 0, 1))


def plan_grid(grid, planner):
    return {(r, c): planner(n9_at(grid, r, c)) for r in range(len(grid)) for c in range(len(grid[0]))}


# ── the checks (each reads the drawn shapes, never the formula that placed them) ─────────────────────────────────────────────

G = 200                     # samples a side of one square in every check (a line is EDGE x G = 7 samples wide)
_AX = (np.arange(G) + 0.5) / G
_X, _Y = np.meshgrid(_AX, _AX)  # [row = y down, col = x east]


def _poly_mask(poly):
    """Samples strictly inside a polygon (crossing number), as a G x G bool array."""
    inside = np.zeros(_X.shape, bool)
    nv = len(poly)
    for i in range(nv):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % nv]
        if y1 == y2:
            continue
        cond = (y1 > _Y) != (y2 > _Y)
        xc = x1 + (_Y - y1) * (x2 - x1) / (y2 - y1)
        inside ^= cond & (xc > _X)
    return inside


def _rect_count(rects):
    out = np.zeros(_X.shape, np.int16)
    for (x0, y0, x1, y1) in rects:
        out += (_X > x0) & (_X < x1) & (_Y > y0) & (_Y < y1)
    return out


def masks(plan: Plan):
    """(faces, lines count, lips count) of one square at G x G samples, computed once."""
    m = getattr(plan, "_m", None)
    if m is None:
        f = np.zeros(_X.shape, bool)
        for _, poly in plan.faces:
            f |= _poly_mask(poly)
        lips = np.zeros(_X.shape, np.int16)
        for poly in plan.lips:
            lips += _poly_mask(poly)
        m = plan._m = (f, _rect_count(plan.lines), lips)
    return m


def _poly_inside(poly, xs, ys):
    inside = np.zeros(xs.shape, bool)
    nv = len(poly)
    for i in range(nv):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % nv]
        if y1 == y2:
            continue
        cond = (y1 > ys) != (y2 > ys)
        xc = x1 + (ys - y1) * (x2 - x1) / (y2 - y1)
        inside ^= cond & (xc > xs)
    return inside


def _faces_at(plan: Plan, xs, ys, kinds=None):
    out = np.zeros(xs.shape, bool)
    for kk, poly in plan.faces:
        if kinds is None or kk in kinds:
            out |= _poly_inside(poly, xs, ys)
    return out


OPP = {"n": "s", "s": "n", "w": "e", "e": "w"}
STEP = {"n": (-1, 0), "s": (1, 0), "w": (0, -1), "e": (0, 1)}


_EPS = 1e-6


def _edge_floor(plan: Plan, side: str):
    """Along one edge of a square, sampled ON it (a hair inside) at the G sample positions: True where the square's FLOOR
    shows (no face of its own over it)."""
    key = "_ef_" + side
    v = getattr(plan, key, None)
    if v is None:
        t = _AX
        xs, ys = {"n": (t, np.full_like(t, _EPS)), "s": (t, np.full_like(t, 1 - _EPS)),
                  "w": (np.full_like(t, _EPS), t), "e": (np.full_like(t, 1 - _EPS), t)}[side]
        v = ~_faces_at(plan, xs, ys)
        setattr(plan, key, v)
    return v


_FINE = (np.arange(2000) + 0.5) / 2000


def _strip_width_at(plan: Plan, east: bool, row: int) -> float:
    """How far in from the west (east) edge a square's SIDE face (its strip, or its corner piece on that side) reaches at the
    top (row 0) or the bottom (row G - 1) of the square, a hair inside (cells)."""
    y = _EPS if row == 0 else 1 - _EPS
    kinds = ("east", "corner_ne", "wedge_ne") if east else ("west", "corner_nw", "wedge_nw")
    xs = 1 - _FINE if east else _FINE
    hit = _faces_at(plan, xs, np.full_like(xs, y), kinds)
    k = int(np.argmin(hit)) if not hit.all() else len(hit)
    return k / len(hit)


def _depth_down(plan: Plan, col: int) -> float:
    """How far down from the north edge a square's faces reach at its west (col 0) or east (col G - 1) edge, a hair inside."""
    x = _EPS if col == 0 else 1 - _EPS
    hit = _faces_at(plan, np.full_like(_FINE, x), _FINE)
    k = int(np.argmin(hit)) if not hit.all() else len(hit)
    return k / len(hit)


def _first(mask):
    ij = np.argwhere(mask)
    if not len(ij):
        return None
    j, i = ij[0]
    return round((i + 0.5) / G, 3), round((j + 0.5) / G, 3)


TOL = 0.004


def check_grid(grid, planner):
    """Every join of one grid, read from the drawn shapes. Returns {check name: [failure, ...]} and the number of cases read.

    outline  the IDEAL black set is built from the faces alone: along each edge where a higher square drops to a deeper one,
             a strip EDGE wide inside the deeper square over every point where the higher square's FLOOR touches the edge
             (no face of its own over it), and the EDGE x EDGE square that closes an L turn of two such strips round a corner.
             line_gap: ideal and not black; line_spur: black and not ideal; line_width: a piece not EDGE wide.
    lip      the IDEAL lip set of a square is its own floor (no face over it) within LIP of an edge whose neighbour is deeper,
             plus the LIP x LIP square of an inside corner (the diagonal deeper, both squares beside it level with this one).
             lip_gap / lip_notch: ideal and bare; lip_overlap: two layers on one point; lip_on_face: lip off the ideal set.
    faces    face_meets_strip: a riser's top meets a side strip at the strip's own width; corner_meets_strip / _band: a corner
             piece is as wide as the strip above it and as tall as the band beside it (squares of one depth)."""
    plans = plan_grid(grid, planner)
    rows, cols = len(grid), len(grid[0])
    fails = {k: [] for k in ("line_gap", "line_spur", "line_width", "lip_overlap", "lip_notch", "lip_on_face", "lip_gap",
                             "face_meets_strip", "corner_meets_strip", "corner_meets_band", "foot_step", "step_beside_band")}
    cases = 0
    k = EDGE
    kn = int(round(k * G))
    ln = int(round(LIP * G))

    def depth(r, c):
        return grid[r][c] if 0 <= r < rows and 0 <= c < cols else None

    def strip_reaches(r, c, side, end):
        """Does the ideal strip inside square (r, c) along its edge `side` reach that edge's end (0 start, 1 end)?"""
        dr, dc = STEP[side]
        dh, dq = depth(r + dr, c + dc), depth(r, c)
        if dh is None or dq is None or dh >= dq:
            return False
        fl = _edge_floor(plans[(r + dr, c + dc)], OPP[side])
        return bool(fl[0] if end == 0 else fl[-1])

    for (r, c), p in plans.items():
        d = grid[r][c]
        faces, lines, lips = masks(p)
        for (x0, y0, x1, y1) in p.lines:
            cases += 1
            if abs(min(x1 - x0, y1 - y0) - k) > 1e-6:
                fails["line_width"].append(((r, c), (round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3))))
        # the ideal outline inside this square
        ideal = np.zeros(_X.shape, bool)
        for side, (dr, dc) in STEP.items():
            dh = depth(r + dr, c + dc)
            if dh is None or dh >= d:
                continue
            fl = _edge_floor(plans[(r + dr, c + dc)], OPP[side])
            if side == "n":
                ideal[:kn, :] |= fl[None, :]
            elif side == "s":
                ideal[G - kn:, :] |= fl[None, :]
            elif side == "w":
                ideal[:, :kn] |= fl[:, None]
            else:
                ideal[:, G - kn:] |= fl[:, None]
        for (vr, vc) in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            dg = depth(r + vr, c + vc)
            if dg is None or dg >= d:
                continue
            a = strip_reaches(r, c + vc, "n" if vr < 0 else "s", 1 if vc < 0 else 0)
            b = strip_reaches(r + vr, c, "w" if vc < 0 else "e", 1 if vr < 0 else 0)
            if a and b:
                ys = slice(0, kn) if vr < 0 else slice(G - kn, G)
                xs = slice(0, kn) if vc < 0 else slice(G - kn, G)
                ideal[ys, xs] = True
        black = lines > 0
        cases += 1
        g = _first(ideal & ~black)
        if g:
            fails["line_gap"].append(((r, c), g, n9_at(grid, r, c)))
        s = _first(black & ~ideal)
        if s:
            fails["line_spur"].append(((r, c), s, n9_at(grid, r, c)))
        # the lip band
        want = np.zeros(_X.shape, bool)
        notch = np.zeros(_X.shape, bool)
        for side, (dr, dc) in STEP.items():
            dh = depth(r + dr, c + dc)
            if d <= 0 or dh is None or dh <= d:
                continue
            if side == "n":
                want[:ln, :] = True
            elif side == "s":
                want[G - ln:, :] = True
            elif side == "w":
                want[:, :ln] = True
            else:
                want[:, G - ln:] = True
        for (vr, vc) in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            dg = depth(r + vr, c + vc)
            if d > 0 and dg is not None and dg > d and depth(r + vr, c) == d and depth(r, c + vc) == d:
                ys = slice(0, ln) if vr < 0 else slice(G - ln, G)
                xs = slice(0, ln) if vc < 0 else slice(G - ln, G)
                notch[ys, xs] = True
        floor = ~faces
        want = floor & (want | notch)
        cases += 1
        for key, m in (("lip_overlap", lips > 1), ("lip_notch", want & notch & (lips == 0)),
                       ("lip_gap", want & ~notch & (lips == 0)), ("lip_on_face", (lips > 0) & ~want)):
            w0 = _first(m)
            if w0:
                fails[key].append(((r, c), w0, n9_at(grid, r, c)))
        # faces meet across the north edge: where this square and its north neighbour share a side wall from one top, the
        # side strip shows one width at the edge in both (the riser's top meets the strip at the strip's own width)
        if d > 0 and r > 0:
            dn = grid[r - 1][c]
            for east, dc in ((False, -1), (True, 1)):
                if not (0 <= c + dc < cols):
                    continue
                top_here, top_north = grid[r][c + dc], grid[r - 1][c + dc]
                if top_here != top_north or top_here >= min(d, dn) or dn > d:
                    continue
                cases += 1
                here = _strip_width_at(p, east, 0)
                north = _strip_width_at(plans[(r - 1, c)], east, G - 1)
                if abs(here - north) > TOL:
                    fails["face_meets_strip"].append(((r, c), "east" if east else "west", round(north, 3), round(here, 3)))
        # one wall on one floor: two bands side by side (or two strips one above the other) on squares of one depth meet at one
        # foot height (width) at their shared edge, the taller (wider) one's foot carried in by a wedge, never a sudden step
        if d > 0 and c + 1 < cols and grid[r][c + 1] == d and r > 0 and grid[r - 1][c] < d and grid[r - 1][c + 1] < d:
            cases += 1
            a_ = _depth_down(p, G - 1)
            b_ = _depth_down(plans[(r, c + 1)], 0)
            if abs(a_ - b_) > TOL:
                fails["foot_step"].append(((r, c), "band", round(a_, 3), round(b_, 3)))
        if d > 0 and r + 1 < rows and grid[r + 1][c] == d:
            for east, dc in ((False, -1), (True, 1)):
                if not (0 <= c + dc < cols) or grid[r][c + dc] >= d or grid[r + 1][c + dc] >= d:
                    continue
                up = _strip_width_at(p, east, G - 1)
                down = _strip_width_at(plans[(r + 1, c)], east, 0)
                if up > down + TOL:
                    cases += 1
                    fails["foot_step"].append(((r, c), "strip_e" if east else "strip_w", round(up, 3), round(down, 3)))
        # a step down from a shallower square beside this one (a channel's mouth, his walk of 2026-12-12, station 24): beside the
        # north band that square hangs, this square shows the wall of that band's own drop, never the step's strip, so no part of
        # the step stands above the shallower floor ("Graphical tangle ... where a higher channel enters a lower pit")
        for east, dc in ((False, -1), (True, 1)):
            if d <= 0 or not (0 <= c + dc < cols) or not (0 < grid[r][c + dc] < d):
                continue
            band = _depth_down(plans[(r, c + dc)], 0 if east else G - 1)
            if band <= TOL:
                continue
            cases += 1
            x = 1 - _EPS if east else _EPS
            ys = _FINE[_FINE < band - TOL]
            hit = _faces_at(p, np.full_like(ys, x), ys, ("east",) if east else ("west",))
            if hit.any():
                fails["step_beside_band"].append(((r, c), "east" if east else "west", round(band, 3),
                                                  round(float(ys[np.argmax(hit)]), 3), n9_at(grid, r, c)))
        # a corner piece meets the strip above it and the band beside it
        for kind, dc in (("corner_nw", -1), ("corner_ne", 1)):
            if not any(kk == kind for kk, _ in p.faces) or r == 0 or not (0 <= c + dc < cols):
                continue
            cases += 1
            if grid[r - 1][c] == d:
                pw = _strip_width_at(p, dc > 0, 0)
                nwid = _strip_width_at(plans[(r - 1, c)], dc > 0, G - 1)
                if abs(pw - nwid) > TOL:
                    fails["corner_meets_strip"].append(((r, c), kind, round(nwid, 3), round(pw, 3)))
            if 0 < grid[r][c + dc] <= d:
                xe = _EPS if dc < 0 else 1 - _EPS
                hit = _faces_at(p, np.full_like(_FINE, xe), _FINE, (kind,))
                ph = int(np.argmin(hit)) / len(hit) if not hit.all() else 1.0
                bh = _depth_down(plans[(r, c + dc)], G - 1 if dc < 0 else 0)
                if abs(ph - bh) > TOL:
                    fails["corner_meets_band"].append(((r, c), kind, round(bh, 3), round(ph, 3)))
    return fails, cases


# ── the join kinds of the whole space ────────────────────────────────────────────────────────────────────────────────────

def rot90(grid):
    """Turn a grid a quarter clockwise (north becomes east)."""
    return [list(row) for row in zip(*grid[::-1])]


def kinds(hi: int, lo: int, mid: int):
    """{name: grid} of every corner and join kind at the heights hi (shallow), lo (deep) and mid (between), each centred in a
    ring wide enough that the joins stand alone. Rows north first."""
    H, Lo, M = hi, lo, mid
    g = {}
    # a plateau (higher block) inside a deeper floor: convex corners on all four sides
    g["plateau_3x3"] = [[Lo] * 7 for _ in range(2)] + [[Lo, Lo, H, H, H, Lo, Lo] for _ in range(3)] + [[Lo] * 7 for _ in range(2)]
    g["plateau_1x1"] = [[Lo] * 5, [Lo] * 5, [Lo, Lo, H, Lo, Lo], [Lo] * 5, [Lo] * 5]
    g["ridge_1_wide"] = [[M] * 5] + [[Lo, Lo, H, Lo, Lo] for _ in range(4)] + [[M] * 5]
    # a sunken pit in a higher floor: concave corners seen from the deep side
    g["pit_in_floor"] = [[H] * 6] + [[H, Lo, Lo, Lo, Lo, H] for _ in range(3)] + [[H] * 6]
    # an L-shelf against the rim: inside and outside corners, a riser meeting the pit's side wall (a T), a step beside the rim
    g["l_shelf_at_rim"] = ([[0] * 8, [0] + [Lo] * 6 + [0]] +
                           [[0, H, H, Lo, Lo, Lo, Lo, 0] for _ in range(3)] +
                           [[0, H, H, H, H, Lo, Lo, 0] for _ in range(2)] +
                           [[0] + [Lo] * 6 + [0], [0] * 8])
    # a shelf along one side of the pit (a step beside the rim) and a riser running into the side walls
    g["shelf_beside_rim"] = [[0] * 6, [0, H, H, H, H, 0], [0, Lo, Lo, Lo, Lo, 0], [0, Lo, Lo, Lo, Lo, 0], [0] * 6]
    # three floors meeting at one corner (two steps of unequal height meeting)
    g["three_floors_meet"] = [[0] * 6, [0, H, H, M, M, 0], [0, H, H, M, M, 0], [0, Lo, Lo, Lo, Lo, 0], [0, Lo, Lo, Lo, Lo, 0], [0] * 6]
    # a staircase down: risers of unequal drop side by side
    g["stair_unequal"] = [[0] * 6, [0, H, M, M, Lo, 0], [0, H, M, M, Lo, 0], [0, Lo, Lo, Lo, Lo, 0], [0] * 6]
    # a notch one square wide cut into the rim
    g["notch_in_rim"] = [[0] * 7, [0, Lo, Lo, Lo, Lo, Lo, 0], [0, Lo, Lo, Lo, Lo, Lo, 0], [0, 0, 0, Lo, 0, 0, 0],
                         [0, 0, 0, Lo, 0, 0, 0], [0] * 7]
    # a pillar of a higher floor joined to nothing, and a peninsula from the rim
    g["peninsula"] = [[0] * 6, [0, Lo, Lo, Lo, Lo, 0], [0, H, H, H, Lo, 0], [0, Lo, Lo, Lo, Lo, 0], [0] * 6]
    # a diagonal edge between two floors (a staircase of corners)
    g["diagonal_edge"] = [[0] * 6] + [[0] + [Lo if (c > r) else M for c in range(4)] + [0] for r in range(4)] + [[0] * 6]
    # a shallower channel opening into a deeper pit (his walk, station 24): a mouth one square wide and two wide
    g.update(channel_kinds(M, Lo))
    return g


def channel_kinds(a: int, b: int):
    """{name: grid} of a channel a notches deep opening from the west into a pit b deep (a < b), ringed by ground: a mouth one
    square wide and two wide in the middle of the pit's side (two outside corners of the ground at each mouth), and a mouth
    flush with the pit's north (south) side, where the channel's wall runs on into the pit's (an inside corner)."""
    def grid(rows_open):
        g = [[0] * 9 for _ in range(7)]
        for r in range(1, 6):
            for c in range(4, 8):
                g[r][c] = b
        for r in rows_open:
            for c in range(1, 4):
                g[r][c] = a
        return g
    return {"channel_mouth_1": grid((3,)), "channel_mouth_2": grid((2, 3)), "channel_flush_n": grid((1,)),
            "channel_flush_s": grid((5,))}


HEIGHT_SETS = [(0, 8, 4), (2, 12, 8), (4, 8, 6), (2, 4, 3), (1, 16, 6), (0, 4, 2)]


def all_cases():
    """(name, side, heights, grid) of every kind on all four sides at every height set."""
    out = []
    for hi, lo, mid in HEIGHT_SETS:
        for name, g in kinds(hi, lo, mid).items():
            gg = g
            for side in ("N", "E", "S", "W"):
                out.append((name, side, (hi, lo, mid), gg))
                gg = rot90(gg)
    return out


def station1_half():
    """The west half of station 1's big pit (northstar/walk_map.py big_half), rows north first, ringed by ground."""
    W, H = 17, 32
    d = {(u, v): 8 for u in range(W) for v in range(H)}
    for i, m in enumerate((1, 2, 3, 4, 5, 6, 7, 8)):
        for u in (2 * i, 2 * i + 1):
            for v in range(28, 32):
                d[(u, v)] = m
    for k, m in enumerate((2, 4, 6, 12)):
        for u in range(4 * k, min(4 * k + 4, W)):
            for v in range(22, 28):
                d[(u, v)] = m
    for v in range(22, 28):
        d[(16, v)] = 12
    for u in range(0, 7):
        for v in range(14, 21):
            d[(u, v)] = 2 if (2 <= u <= 4 and 16 <= v <= 18) else 12
    for u in (10, 11):
        for v in (16, 17):
            d[(u, v)] = 0
    for u in range(13, 16):
        for v in range(15, 18):
            d[(u, v)] = 16
    for u in range(0, 5):
        for v in (10, 11):
            d[(u, v)] = 0
    for u in range(7, W):
        for v in range(10, 14):
            d[(u, v)] = 2 if u == 11 else 12
    for u in range(0, 7):
        for v in range(2, 9):
            if u < 3 or v < 5:
                d[(u, v)] = 4
    for u in range(8, W):
        for v in range(2, 9):
            d[(u, v)] = 12 if (u - 8) > (v - 2) else 4
    grid = [[0] * (W + 2) for _ in range(H + 5)]
    for (u, v), m in d.items():
        grid[H - v][u + 1] = m          # north first: v 31 is row 1
    for v in (-3, -2, -1):
        grid[H - v][8 + 1] = 8
    return grid


def sweep(planner, cases=None):
    """Every case through one planner: {check: (failures, first examples)}, total cases read."""
    totals: dict = {}
    nread = 0
    for name, side, hs, g in (cases or all_cases()):
        f, k = check_grid(g, planner)
        nread += k
        for key, lst in f.items():
            t = totals.setdefault(key, [0, []])
            t[0] += len(lst)
            if lst and len(t[1]) < 3:
                t[1].append((name, side, hs, lst[0]))
    return totals, nread


def kind_failures(planner):
    """{kind: set of check names that fail on it} over all sides and height sets."""
    out: dict = {}
    for name, side, hs, g in all_cases():
        f, _ = check_grid(g, planner)
        for key, lst in f.items():
            if lst:
                out.setdefault(name, set()).add(key)
    return out


# ── the second walk of 2026-12-12 (stations 1 and 24): the frame under liquid, the bank band, the channel's mouth ────────────

def plan_walk1(n9, lv: float = 0.0, water=None) -> Plan:
    """The rules this sweep replaced (after the first walk of 2026-12-12): no corner piece beside a shallower square, a 45-degree
    wedge under the north square's strip, and the black line spanned by the DRY faces under any liquid."""
    return plan_new(n9, lv, None, mouth=False)


def wet_planner(base, water: int):
    """A planner for a pit holding liquid up to `water` notches below the ground (one level surface): each square's faces show
    down to that line (the drawn part above the sheet, or above an opaque liquid), and its black line is spanned at it."""
    def plan(n9):
        d = n9[1][1]
        lv = float(max(0, d - water))
        return plan_new(n9, lv, water) if base is plan_new else base(n9, lv, water)
    return plan


LINE_CHECKS = ("line_gap", "line_spur", "line_width")
WATERLINES = (0, 1, 2, 3, 4, 6, 8, 10, 12)


def channel_cases(depths=range(1, 17)):
    """(name, side, (a, b), grid) of every channel kind for every pair of depths a < b, on all four sides."""
    out = []
    for b in depths:
        for a in depths:
            if not 0 < a < b:
                continue
            for name, g in channel_kinds(a, b).items():
                gg = g
                for side in ("N", "E", "S", "W"):
                    out.append((name, side, (a, b), gg))
                    gg = rot90(gg)
    return out


def wet_cases():
    """(name, side, heights + (water,), grid) of every join kind, station 1's west half and the channels, at every waterline."""
    base = [c for c in all_cases() if c[2] in ((2, 12, 8), (0, 8, 4))] + [("station1_half", "N", (0, 16, 8), station1_half())]
    base += [c for c in channel_cases((2, 4, 8, 12)) if c[1] == "N"]
    return [(name, side, hs, w, g) for name, side, hs, g in base for w in WATERLINES if w < max(map(max, g))]


def wet_sweep(base):
    """The black outline under a level liquid: {check: [failures, examples]}, cases read."""
    totals, nread = {}, 0
    for name, side, hs, w, g in wet_cases():
        f, k = check_grid(g, wet_planner(base, w))
        nread += k
        for key in LINE_CHECKS:
            t = totals.setdefault(key, [0, []])
            t[0] += len(f[key])
            if f[key] and len(t[1]) < 3:
                t[1].append((name, side, hs, w, f[key][0]))
    return totals, nread


BAND = 0.15625      # RM_UnderLiquid.WetBandCells: the damp band on the bank beside a drowned edge


def bank_bands(grid, r, c, water, new=True):
    """The damp bank bands a wet square (r, c) lays beside each edge whose wall the liquid drowns whole (the walls layer's
    WetEdges, brim-full branch): [(neighbour (r, c), the band's rectangle in that square's frame, y down)]. Before (new False):
    the strip BAND deep along the whole edge is laid whatever stands there. Now: only on a neighbour holding no liquid (its floor
    at the line: the bank), and bank_check lays it on that square's FLOOR only (RM_PitReliefMath.BankBand clips it to
    FloorPieces), so the band never crosses a wall face (his walk of 2026-12-12, station 1: "two mysterious lines in the northern
    pit wall face"). The C# case PitEdge_bank_band_lies_on_floor_only holds the C#'s clip to the same rule."""
    rows, cols = len(grid), len(grid[0])
    d = grid[r][c]
    if d <= water:
        return []
    out = []
    for side, (dr, dc) in STEP.items():
        rr, cc = r + dr, c + dc
        if not (0 <= rr < rows and 0 <= cc < cols):
            continue
        nb = grid[rr][cc]
        if not (d - nb > 0 and nb >= water):        # the wall to it shows dry, and the liquid drowns it whole
            continue
        o = OPP[side]                               # the edge of the neighbour shared with this square
        rect = {"n": (0.0, 0.0, 1.0, BAND), "s": (0.0, 1.0 - BAND, 1.0, 1.0),
                "w": (0.0, 0.0, BAND, 1.0), "e": (1.0 - BAND, 0.0, 1.0, 1.0)}[o]
        if new and nb > water:
            continue
        out.append(((rr, cc), _rect(*rect)))
    return out


def bank_check(grid, water, new=True):
    """{band_on_face, band_under_liquid: [failures]}, cases read: a bank band over a face of the square it lies in, or on a
    square holding liquid (under its sheet; on its dry face above the line)."""
    fails = {"band_on_face": [], "band_under_liquid": []}
    n = 0
    rows, cols = len(grid), len(grid[0])
    for r in range(rows):
        for c in range(cols):
            for (rr, cc), poly in bank_bands(grid, r, c, water, new):
                n += 1
                inside = _poly_mask(poly)
                faces = masks(plan_new(n9_at(grid, rr, cc)))[0]
                if new:
                    inside &= ~faces            # laid on the floor pieces only
                hit = _first(inside & faces)
                if hit:
                    fails["band_on_face"].append(((r, c), (rr, cc), hit, n9_at(grid, rr, cc)))
                if grid[rr][cc] > water:
                    fails["band_under_liquid"].append(((r, c), (rr, cc), n9_at(grid, rr, cc)))
    return fails, n


def bank_sweep(new=True):
    totals, nread = {"band_on_face": [0, []], "band_under_liquid": [0, []]}, 0
    for name, side, hs, w, g in wet_cases():
        f, k = bank_check(g, w, new)
        nread += k
        for key, lst in f.items():
            totals[key][0] += len(lst)
            if lst and len(totals[key][1]) < 3:
                totals[key][1].append((name, side, hs, w, lst[0]))
    return totals, nread


# ── the golden of equal answers: the C# (RM_PitReliefMath.PlanStep / JoinLines / JoinLips) against this model ───────────────
GOLDEN_CS = HERE.parent / "Source" / "SelfTest" / "PitEdgeJoinChecks.cs"
GOLDEN_SETS = [(2, 12, 8), (0, 8, 4)]
PLAN_KEYS = ("T", "L", "R", "Lt", "Rt", "HvL", "HvR", "CnwW", "CnwH", "CneW", "CneH", "WgW", "WgWh", "WgE", "WgEh")


def golden_cases():
    """Every distinct dug 3x3 of every join kind, on all four sides, at GOLDEN_SETS' heights, in a fixed order."""
    out, seen = [], set()
    for hs in GOLDEN_SETS:
        for g0 in kinds(*hs).values():
            g = g0
            for _ in range(4):
                for r in range(len(g)):
                    for c in range(len(g[0])):
                        n9 = n9_at(g, r, c)
                        if n9[1][1] > 0 and n9 not in seen:
                            seen.add(n9)
                            out.append(n9)
                g = rot90(g)
    return out


def golden_row(n9) -> list:
    """One square's answer, as the C# check encodes its own: the 9 depths (north row first), the plan's sizes, the outline's
    rectangles (x0, z0, x1, z1, z north) after their count, then the lip polygons (each its point count, then x, z pairs)."""
    p = plan_new(n9)
    vals = [float(v) for row in n9 for v in row] + [float(p.sp[k]) for k in PLAN_KEYS]
    vals.append(float(len(p.lines)))
    for x0, y0, x1, y1 in p.lines:
        vals += [x0, 1.0 - y1, x1, 1.0 - y0]
    vals.append(float(len(p.lips)))
    for poly in p.lips:
        vals.append(float(len(poly)))
        for x, y in poly:
            vals += [x, 1.0 - y]
    return vals


def _num(v: float) -> str:
    t = ("%.5f" % v).rstrip("0").rstrip(".")
    return (t if t not in ("-0", "") else "0") + "f"


def wet_golden_rows():
    """The black outline under a level liquid, for the C# JoinLines(..., water): each golden square at two lines above its
    floor (1 and 6 notches of liquid, the line at or under the ground; 6 drowns a higher floor in 77 rows, where the line
    runs longer than dry): the 9 depths, the line, the rectangles' count, then
    each (x0, z0, x1, z1, z north)."""
    out = []
    for n9 in golden_cases():
        d = n9[1][1]
        for lv in (1, 6):
            water = d - lv
            if water < 0:
                continue
            p = plan_new(n9, float(lv), water)
            vals = [float(v) for row in n9 for v in row] + [float(water), float(len(p.lines))]
            for x0, y0, x1, y1 in p.lines:
                vals += [x0, 1.0 - y1, x1, 1.0 - y0]
            out.append(vals)
    return out


def golden_text() -> str:
    lines = ["\t\t// BEGIN JOIN GOLDEN (src/RimMandrake/FlowWorks/model/pitedges.py --golden write)",
             "\t\tinternal static readonly float[][] JoinGolden =", "\t\t{"]
    for n9 in golden_cases():
        lines.append("\t\t\tnew[] { " + ", ".join(_num(v) for v in golden_row(n9)) + " },")
    lines += ["\t\t};", "\t\t// 9 depths, the liquid's line (notches below the ground), line count, rectangles (x0, z0, x1, z1)",
              "\t\tinternal static readonly float[][] WetLineGolden =", "\t\t{"]
    for vals in wet_golden_rows():
        lines.append("\t\t\tnew[] { " + ", ".join(_num(v) for v in vals) + " },")
    lines += ["\t\t};", "\t\t// END JOIN GOLDEN"]
    return "\n".join(lines)


def golden(mode: str) -> int:
    """write: rewrite the table between the JOIN GOLDEN markers; check: exit 1 when the C# file's table is not this model's."""
    import re
    src = GOLDEN_CS.read_text(encoding="utf-8")
    m = re.search(r"\t\t// BEGIN JOIN GOLDEN.*?// END JOIN GOLDEN", src, re.S)
    if not m:
        print("FAIL no JOIN GOLDEN markers in %s" % GOLDEN_CS)
        return 2
    new = golden_text()
    if mode == "write":
        GOLDEN_CS.write_text(src[:m.start()] + new + src[m.end():], encoding="utf-8")
        print("WROTE %s (%d squares)" % (GOLDEN_CS, len(golden_cases())))
        return 0
    if m.group(0) != new:
        print("FAIL the join golden in %s is not this model's: run pitedges.py --golden write" % GOLDEN_CS)
        return 1
    print("PASS the join golden matches the model (%d squares)" % len(golden_cases()))
    return 0


def main(argv):
    if argv[:1] == ["--golden"]:
        return golden(argv[1] if len(argv) > 1 else "check")
    if argv[:1] == ["--sheet"]:
        import pitedges_render
        print(pitedges_render.sheet(Path(argv[1])))
        return 0
    rc = 0
    for label, planner in (("old", plan_old), ("new", plan_new)):
        totals, n = sweep(planner)
        bad = {k: v for k, v in totals.items() if v[0]}
        print("%s: %d cases read, %d checks failing" % (label, n, len(bad)))
        for key, (cnt, ex) in sorted(totals.items()):
            print("   %-22s %6d   %s" % (key, cnt, ex[0] if ex else ""))
        if label == "new" and bad:
            rc = 1
        if label == "old" and not bad:
            print("INSTRUMENT BLIND: the old rules pass every check")
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
