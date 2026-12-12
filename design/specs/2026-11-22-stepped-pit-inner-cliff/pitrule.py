"""The stepped-pit rule as a pure function (RIMMANDRAKE_REDRAW_STEPPED_PIT_INNER_CLIFF_STOPS_SHORT_OF_THE_RIM).

His words (2026-11-22): "it can't go all the way up to the original pit outside... that's what's making it look like a
standing wall. The inner "cliff" should only go part way up the side walls. It's all about the side wall interactions. They
need to extend deeper into the pit where it is deeper, and the cliff edge within the pit needs to only come up as far as it
should to make it clear what it is."

The rule. Every square has a floor depth z (metres below ground; 0 is undug ground). A wall between a shallow floor (depth a)
and a deep floor (depth b) is drawn in the deeper square only, sized by the one drop law of the walls layer
(RM_PitLookMath, bar pit_depth_reads_beside_pawn: "Equal drops show equal walls"):
  H(z)  the north face over a drop of z metres (the face the camera sees);
  W(z)  a side strip over a drop of z metres.
So a north face shows H(b - a) and a side strip W(b - a); every join size is the drop law of its own wall too, so an inner
riser's top edge (depth a) meets each side wall at the width that wall shows at depth a, W(a - ground beside), never at the
ground rim (his walk of 2026-12-12, station 1: "the cliffs should hit the side walls of the pit at the height they represent").
The plan, the black outline and the lip band are src/RimMandrake/FlowWorks/model/pitedges.py's (the joins' model); this file
keeps the depth value, the sun and the cast shadow over that plan.
Every number a square draws comes from its own depth and its 8 neighbours' depths (the 3x3 locality the game's redraw keeps).

Shading (all multiplicative, so it survives any floor terrain laid later):
  depth value  K(z): every surface point at depth z is darkened to K(z) of its terrain (the sky a pit floor sees shrinks
               with depth); each level of a stepped pit is a clearly different value;
  sun          a fixed sun (azimuth, elevation): Lambert light on each wall by its facing, and cast shadows from a ray march
               over the drawn height field (screen space), so the rim's shadow falls on the floor below it, a riser's lip
               casts onto the deeper floor, and a deeper drop casts a longer shadow.

Coordinates: grids are lists of rows, NORTH FIRST; in a square, x runs 0 (west) .. 1 (east) and y runs 0 (north edge) .. 1
(south edge), "y down". Pure functions: no game, no Verse.
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "2026-11-23-pit-floor-depth-ladder"))
import ladder as _LADDER  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "RimMandrake", "FlowWorks",
                                "model"))
import pitedges as _EDGES  # noqa: E402

# ── the drop law (metres in; pitedges.hd / wd take notches of 0.5 m) ──
DEEPEST = 20.0


def H(z: float) -> float:
    """The north face over a drop of z metres (RM_PitLookMath.WallHeightForDrop)."""
    return _EDGES.hd(2.0 * z)


def W(z: float) -> float:
    """A side strip over a drop of z metres (RM_PitLookMath.SideWidthForDrop)."""
    return _EDGES.wd(2.0 * z)


def _inv(f, v: float) -> float:
    """The depth z with f(z) = v (f strictly rising on 0 .. DEEPEST), by bisection."""
    if v <= 0:
        return 0.0
    lo, hi = 0.0, DEEPEST
    if v >= f(hi):
        return hi
    for _ in range(40):
        mid = (lo + hi) / 2
        if f(mid) < v:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def H_inv(v: float) -> float:
    return _inv(H, v)


def W_inv(v: float) -> float:
    return _inv(W, v)


# ── depth value: the darkening of a surface point at depth z (a multiplier on its terrain colour) ──
def K(z: float) -> float:
    """The depth ladder's tone (ladder.py): K_FLOOR + (1 - K_FLOOR) (1 + z / K_S)^-K_P. The art judge refused a 2 m floor at
    0.38 with 3 m .. 16 m squeezed into a dozen grey levels: the 2 m floor is lifted to about 0.63, every depth below it keeps
    its grain (never under K_FLOOR, 0.22), and floors and face tops share the one tone."""
    return _LADDER.K(z)


# ── the pale lip band (his words: "a differently colored "edge" marked in black"); its polygons are pitedges.lip_polys_new ──
LIP_BAND = _EDGES.LIP
LIP_LIFT = 1.45          # its brightness over the floor it edges


def _at(grid, r, c):
    """Depth of a square; off the grid reads as undug ground (cases are drawn with ground all round)."""
    if 0 <= r < len(grid) and 0 <= c < len(grid[0]):
        return grid[r][c]
    return 0.0


def notches9(grid, r, c):
    """The 3x3 depths round (r, c) in notches (0.5 m), north row first; off the grid reads as undug ground."""
    return tuple(tuple(int(round(_at(grid, r + dr, c + dc) * 2)) for dc in (-1, 0, 1)) for dr in (-1, 0, 1))


def plan_cell(grid, r, c, lv: float = 0.0) -> dict | None:
    """The face sizes one square draws (pitedges.step_plan_new, the twin of RM_PitReliefMath.PlanStep), from its depth and its
    neighbours' depths, with lv metres of liquid standing in it (the faces show down to the waterline). None for undug ground.

    Keys (sizes in squares, y down from the north edge):
      d                 this floor's depth (metres)
      t                 north face height (0: no north face)
      l, r              west / east side strip width at the floor (0: none)
      lt, rt            west / east side strip width at the TOP of the north face (the side wall above a riser)
      hv_l, hv_r        how far the north face runs straight down its west / east end before it mitres in
      sl                the south line's width (0: none)
      cnw, cne          (width, height) of a corner piece, the side face of a shallower block to the NW / NE continued
                        down beside that block's own face; (0, 0) when none
      wg_w, wg_e        (width, reach) of a foot wedge under the north face at its west / east end; (0, 0) when none
      wg_nw, wg_ne      (height, reach) of a foot wedge beside the west / east strip at its north end; (0, 0) when none
      zn, zw, ze, znw, zne   the depth at the TOP of each wall (the shallower side), for the depth of each wall point
    """
    d = _at(grid, r, c)
    if d <= 0:
        return None
    n9 = notches9(grid, r, c)
    (nw, n, ne), (w, dn, e), (sw, s, se) = n9
    sp = _EDGES.step_plan_new(dn, n, w, e, nw, ne, lv * 2.0)
    return {
        "d": d, "t": sp["T"], "l": sp["L"], "r": sp["R"], "lt": sp["Lt"], "rt": sp["Rt"], "hv_l": sp["HvL"], "hv_r": sp["HvR"],
        "sl": _EDGES.EDGE if s < dn else 0.0,
        "cnw": (sp["CnwW"], sp["CnwH"]), "cne": (sp["CneW"], sp["CneH"]),
        "wg_w": (sp["WgW"], sp["WgWh"]), "wg_e": (sp["WgE"], sp["WgEh"]),
        "wg_nw": (sp["WgNW"], sp["WgNWw"]), "wg_ne": (sp["WgNE"], sp["WgNEw"]),
        "zn": n / 2.0, "zw": w / 2.0, "ze": e / 2.0, "znw": nw / 2.0, "zne": ne / 2.0,
    }


def side_boundary(p: dict, side: str, y: float) -> float:
    """The width of the west ('l') or east ('r') wall at height y in the square: below the north face it is the strip at the
    floor; beside the north face it follows the face's end (straight down by hv, then a mitre to the floor strip)."""
    full = p[side]
    top = p["lt" if side == "l" else "rt"]
    hv = p["hv_l" if side == "l" else "hv_r"]
    t = p["t"]
    if t <= 0 or y >= t:
        return full
    if y < hv:
        return top
    if t - hv <= 1e-9:
        return full
    return top + (full - top) * (y - hv) / (t - hv)


# ── the cast shadow at one point (the scalar twin of render.cast_shadow, which the game's C# copies) ──
SUN_AZ = 315.0           # option B, his pick pending: the light comes from the north-west (compass degrees)
SHADOW_K, SHADOW_POW = 0.12, 0.7   # a drop from a to b casts SHADOW_K x (b^0.7 - a^0.7) squares past the face's foot
PENUMBRA = 0.04          # squares: the soft edge
MARCH_STEP = 1.0 / 32.0
SHADOW_REACH = SHADOW_K * DEEPEST ** SHADOW_POW + MARCH_STEP


def _in_triangle(poly, x, y):
    crosses = [(bx - ax) * (y - ay) - (by - ay) * (x - ax)
               for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1])]
    return all(v >= 0 for v in crosses) or all(v <= 0 for v in crosses)


def point_top(grid, x: float, y: float) -> float:
    """The depth (m) a point casts from: a wall point stands at its wall's TOP, a floor point at its floor, ground at 0.
    x, y in squares from the grid's north-west corner, y down."""
    r, c = math.floor(y), math.floor(x)
    p = plan_cell(grid, r, c)
    if p is None:
        return 0.0
    fx, fy = x - c, y - r
    cw, ch = p["cne"]
    if cw > 0 and (1 - fx) < cw and fy < ch - min(cw, ch) * (1 - fx) / cw:
        return p["zne"]
    cw, ch = p["cnw"]
    if cw > 0 and fx < cw and fy < ch - min(cw, ch) * fx / cw:
        return p["znw"]
    in_w = fx < side_boundary(p, "l", fy)
    in_e = (1 - fx) < side_boundary(p, "r", fy)
    if in_e:
        return p["ze"]
    if in_w:
        return p["zw"]
    if fy < p["t"]:
        return p["zn"]
    sp = {"T": p["t"], "L": p["l"], "R": p["r"],
          "WgW": p["wg_w"][0], "WgWh": p["wg_w"][1],
          "WgE": p["wg_e"][0], "WgEh": p["wg_e"][1],
          "WgNW": p["wg_nw"][0], "WgNWw": p["wg_nw"][1],
          "WgNE": p["wg_ne"][0], "WgNEw": p["wg_ne"][1]}
    for kind, poly in _EDGES._wedge_faces(sp):
        if _in_triangle(poly, fx, fy):
            return p["znw" if kind in ("wedge_w", "wedge_nw") else "zne"]
    return p["d"]


def lit_at(grid, x: float, y: float, az: float = SUN_AZ) -> float:
    """1 lit .. 0 in shadow, at a point: march toward the sun over the heights -SHADOW_K x top^SHADOW_POW at a slope of 1."""
    h0 = -SHADOW_K * point_top(grid, x, y) ** SHADOW_POW
    a = math.radians(az)
    dx, dy = math.sin(a), -math.cos(a)
    excess = -1e9
    k = 1
    while k * MARCH_STEP <= SHADOW_REACH:
        s = k * MARCH_STEP
        hq = -SHADOW_K * point_top(grid, x + dx * s, y + dy * s) ** SHADOW_POW
        if hq > h0 + 1e-6:       # only a higher point casts (level ground beside a point never shades it)
            excess = max(excess, hq - h0 - s)
        k += 1
    return min(1.0, max(0.0, 0.5 - excess / (2 * PENUMBRA)))


# ── the light on a face and on a floor (option B: sun at SUN_AZ, elevation SUN_EL; render.py's numbers) ──
SUN_EL = 55.0
AMBIENT, DIRECT, WALL_AMBIENT, FACE_FADE = 0.55, 0.45, 0.85, 0.30


def face_light(facing: str, az: float = SUN_AZ, el: float = SUN_EL) -> float:
    """A face's light relative to a lit floor: 'n' a north wall (faces south), 'w' a west wall (faces east), 'e' an east wall."""
    a, e = math.radians(az), math.radians(el)
    sx, sy, sz = math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e)
    nx, ny = {"n": (0.0, -1.0), "w": (1.0, 0.0), "e": (-1.0, 0.0)}[facing]
    flat = AMBIENT + DIRECT * sz
    return (WALL_AMBIENT + DIRECT * max(0.0, nx * sx + ny * sy)) / flat


def shadow_dark(el: float = SUN_EL) -> float:
    """How much darker a floor in full shadow is than a lit one (black alpha)."""
    sz = math.sin(math.radians(el))
    return 1.0 - AMBIENT / (AMBIENT + DIRECT * sz)
