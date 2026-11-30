"""The height function of a rigid pipe that meets a canal or a pit, as line segments. Pure: no game, no Verse.

Item RIMMANDRAKE_STUDY_PIPES_AT_PITS_OFFLINE_BEFORE_ANY_CSHARP. Design:
design/concepts/FlowWorks/version/next_version/fountain_design_2026-11-30.md (his four lines, 2026-11-30 ~6:20 AM PST: the route
never changes the flow; one height function gives the angle and the climb; the bridge is the pipe span that exists; the pipe
is drawn from line segments). Result page: pipes_at_pits_offline_study_2026-11-30.md beside that file.

The law, one rule for every pipe cell:
  height      p(cell) = max(d(cell), B): d is the dug depth in notches (0.5 m, 0 = undug ground), B the pipe's bury depth
              (0 = a surface pipe). A pipe is SEEN when d >= B (it lies on the ground or on the floor), HIDDEN when d < B
              (it is in the earth: only the pipe overlay shows it).
  span        a straight run of at most SPAN_MAX dug cells between two ground cells, crossed by a surface pipe with no turn or
              junction inside it, is crossed LEVEL: one segment from bank to bank at height 0 (the pipe span that exists,
              GSS AerialMath.SpanCurve with the pipe's 2 % sag). Every other dug cell is FOLLOWED: the pipe lies on its floor.
  line        on a seen floor cell the pipe runs through the middle of the floor that the pit picture leaves visible (the
              shipped faces of RM_WallFaceMath, read DRY so a change of liquid level never moves the pipe): between the side
              faces, below the north face and the north corner pieces, above the south lining. Elsewhere through the centre.
  step        where two neighbouring cells hold the pipe at different heights, the pipe aligns to the deeper cell's line on the
              shallower side, then a RISER crosses the deeper cell's wall art on the shared edge (north face, side face or
              south lining): the riser is the climb. Where the shallower side is buried, the riser starts where the pipe
              leaves the earth (a collar); where the deeper side is buried, the riser is a dive collar on the edge.
  liquid      a seen pipe under liquid is a thing lying on the floor, drawn under the liquid's sheet by the shipped law
              (RM_SubmergeDraw / model/underliquid.py): tinted in a clear liquid, hidden in an opaque one (overlay only).

Coordinates: grids are rows NORTH FIRST, columns west to east. A point is global (X, Z): X east, Z NORTH (up), in cells, with
row r spanning Z in [rows-1-r, rows-r]. Heights are notches below ground, positive down.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pitdraw  # noqa: E402  the shipped face tables (RM_WallFaceMath.cs), one source of truth

SPAN_MAX = 2          # cells: the widest straight gap a surface pipe crosses level by itself [a choice; Mod Settings tuning]
PIPE_WIDTH = 0.14     # cells: RM_PipePoleMath.SpanWidthCells, the ground pipe atlas's girth
DIRS = {(-1, 0): "N", (1, 0): "S", (0, -1): "W", (0, 1): "E"}


class Refused(Exception):
    """A placement the rules refuse, with the reason the blueprint shows."""


@dataclass(frozen=True)
class Piece:
    kind: str                       # run | riser | span | earth
    a: tuple                        # (X, Z)
    b: tuple
    h0: float                       # height at a, notches below ground
    h1: float
    cell: tuple                     # the cell the piece is printed in
    wall: str = ""                  # riser: north_face | side_face | south_lining | dive | none
    seen: bool = True               # False: in the earth (buried), drawn by the overlay only
    between: tuple = ()             # riser: the two cells it joins, sorted


@dataclass
class Layout:
    pieces: list = field(default_factory=list)
    marks: list = field(default_factory=list)      # (kind, (X, Z), cell): elbow | collar | cap | junction
    spans: list = field(default_factory=list)      # [(bankA, bankB, [gap cells])]


def _rows(depth):
    return len(depth)


def _d(depth, cell, default):
    r, c = cell
    if 0 <= r < len(depth) and 0 <= c < len(depth[0]):
        return depth[r][c]
    return default


def pipe_height(d: int, bury: int) -> int:
    """p = max(d, B): the one height function."""
    return max(d, bury)


def seen(d: int, bury: int) -> bool:
    return d >= bury


def wall_art(depth, cell):
    """The DRY wall art of a dug cell, in cell units (pitdraw.plan_cell's numbers): ww, ew (side faces), top (z below every north
    feature: the north face and the north corner pieces), sl (south lining)."""
    r, c = cell
    d = depth[r][c]
    if d <= 0:
        return 0.0, 0.0, 1.0, 0.0

    def nb(dr, dc):
        return _d(depth, (r + dr, c + dc), d)

    hn, hs, hw, he = nb(-1, 0), nb(1, 0), nb(0, -1), nb(0, 1)
    h = pitdraw.north_face(d - hn) if d > hn else 0.0
    ww = pitdraw.side_face(d - hw) if d > hw else 0.0
    ew = pitdraw.side_face(d - he) if d > he else 0.0
    sl = pitdraw.south_lining(d - hs) if d > hs else 0.0
    _, hnw = pitdraw.corner_piece(d, hn, hw, nb(-1, -1), 0.0)
    _, hne = pitdraw.corner_piece(d, hn, he, nb(-1, 1), 0.0)
    return ww, ew, 1.0 - max(h, hnw, hne), sl


def centre(depth, cell, bury: int):
    """The point the pipe passes through in this cell (global X, Z)."""
    r, c = cell
    z0 = _rows(depth) - 1 - r
    d = depth[r][c]
    if d <= 0 or not seen(d, bury):
        return (c + 0.5, z0 + 0.5)
    ww, ew, top, sl = wall_art(depth, cell)
    return (c + (ww + 1.0 - ew) / 2.0, z0 + (sl + top) / 2.0)


def band(depth, cell, bury: int, axis: str):
    """The range (global) the pipe's centre line may take across a cell, on one axis: the visible floor less half the pipe's
    girth on a seen floor cell, the whole cell (less half the girth) elsewhere."""
    r, c = cell
    z0 = _rows(depth) - 1 - r
    hw = PIPE_WIDTH / 2
    d = depth[r][c]
    if d > 0 and seen(d, bury):
        ww, ew, top, sl = wall_art(depth, cell)
        lo, hi = (ww, 1 - ew) if axis == "x" else (sl, top)
    else:
        lo, hi = 0.0, 1.0
    base = c if axis == "x" else z0
    return base + lo + hw, base + hi - hw


def _both(depth, x, y, bury, axis):
    """The band two cells share on one axis (the shallower one's wins where they do not overlap)."""
    a, b = band(depth, x, bury.get(x, 0), axis), band(depth, y, bury.get(y, 0), axis)
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if lo <= hi else a


def may_place(depth, cell, bury: int, decks=frozenset(), diggable=None) -> str | None:
    """The placement rule: None when a pipe of bury depth B may stand on the cell, else the refusal text."""
    r, c = cell
    if not (0 <= r < len(depth) and 0 <= c < len(depth[0])):
        return "Out of bounds."
    if cell in decks:
        return "A dug square holds a pipe or a deck, never both: cross on pipe poles."
    if bury > 0 and diggable is not None and not diggable(cell):
        return "A buried pipe needs ground that can be dug."
    return None


def _straight_gaps(depth, cells, bury, decks, fitted=frozenset()):
    """Spans: maximal straight runs of dug cells of degree 2 (collinear) between two ground cells, all surface pipe, no deck,
    at most SPAN_MAX long. Returns [(bankA, bankB, gap)]."""
    def nbrs(x):
        return [(x[0] + dr, x[1] + dc) for (dr, dc) in DIRS if (x[0] + dr, x[1] + dc) in cells]

    out, done = [], set()
    for x in sorted(cells):
        if x in done or _d(depth, x, 0) <= 0:
            continue
        for (dr, dc) in ((0, 1), (1, 0)):
            # walk back to the run's start along this axis
            s = x
            while (s[0] - dr, s[1] - dc) in cells and _d(depth, (s[0] - dr, s[1] - dc), 0) > 0:
                s = (s[0] - dr, s[1] - dc)
            run, y = [], s
            while y in cells and _d(depth, y, 0) > 0:
                run.append(y)
                y = (y[0] + dr, y[1] + dc)
            bank_a, bank_b = (s[0] - dr, s[1] - dc), y
            if not (bank_a in cells and bank_b in cells):
                continue
            if _d(depth, bank_a, 0) != 0 or _d(depth, bank_b, 0) != 0:
                continue
            if len(run) > SPAN_MAX:
                continue
            if any(bury.get(t, 0) > 0 for t in [bank_a, bank_b] + run) or any(t in decks or t in fitted for t in run):
                continue
            straight = all(sorted(nbrs(t)) == sorted([(t[0] - dr, t[1] - dc), (t[0] + dr, t[1] + dc)]) for t in run)
            if not straight:
                continue
            key = (bank_a, bank_b)
            if key not in [(a, b) for a, b, _ in out]:
                out.append((bank_a, bank_b, run))
                done.update(run)
    return out


def _edge_pieces(depth, a, b, bury, lay: Layout, plant_no_riser=False):
    """The pieces between neighbouring pipe cells a and b. Symmetric: (a, b) and (b, a) give the same geometry."""
    ba, bb = bury.get(a, 0), bury.get(b, 0)
    da, db = depth[a[0]][a[1]], depth[b[0]][b[1]]
    pa, pb = pipe_height(da, ba), pipe_height(db, bb)
    ca, cb = centre(depth, a, ba), centre(depth, b, bb)
    sa, sb = seen(da, ba), seen(db, bb)
    if pa == pb and sa == sb:
        ax = "x" if a[1] == b[1] else "z"
        k = 0 if ax == "x" else 1
        if abs(ca[k] - cb[k]) < 1e-9:
            lay.pieces.append(Piece("run" if sa else "earth", ca, cb, pa, pb, a, seen=sa))
            return
        # two lines meet: both halves reach the shared edge at one point inside both cells' bands (a jog on each side)
        lo = max(band(depth, a, ba, ax)[0], band(depth, b, bb, ax)[0])
        hi = min(band(depth, a, ba, ax)[1], band(depth, b, bb, ax)[1])
        q = min(max((ca[k] + cb[k]) / 2, lo), hi)
        rows = _rows(depth)
        if ax == "x":
            e = (q, float(rows - 1 - max(a[0], b[0]) + 1))
        else:
            e = (float(max(a[1], b[1])), q)
        kind = "run" if sa else "earth"
        lay.pieces.append(Piece(kind, ca, e, pa, pa, a, seen=sa))
        lay.pieces.append(Piece(kind, e, cb, pa, pa, b, seen=sa))
        return
    if pa == pb:
        # same height, one seen and one buried: a buried pipe meets a floor dug exactly to its bury depth (d == B). It runs
        # in the earth through the wall to the wall's foot, and comes out there: a collar at the foot.
        hid, vis = (a, b) if not sa else (b, a)
        c_hid, c_vis = (ca, cb) if hid == a else (cb, ca)
        edge, inner, wall = _edge_geometry(depth, hid, vis, c_vis)
        lay.pieces.append(Piece("earth", c_hid, edge, pa, pa, hid, seen=False))
        if inner != edge:
            lay.pieces.append(Piece("earth", edge, inner, pa, pa, vis, wall=wall, seen=False))
        lay.marks.append(("collar", inner, vis))
        lay.pieces.append(Piece("run", inner, c_vis, pa, pa, vis))
        return
    sh, dp = (a, b) if pa < pb else (b, a)
    p_sh, p_dp = min(pa, pb), max(pa, pb)
    c_sh, c_dp = (ca, cb) if sh == a else (cb, ca)
    s_sh, s_dp = (sa, sb) if sh == a else (sb, sa)
    d_sh, d_dp = depth[sh[0]][sh[1]], depth[dp[0]][dp[1]]
    if s_sh and not s_dp and d_sh > d_dp:
        # a pipe on a floor dives into a buried pipe under a cell dug less deep: it goes down into the earth at the foot of
        # the floor cell's own wall on that edge (a dive collar there), never over the wall
        edge, inner, wall = _edge_geometry(depth, dp, sh, c_sh)
        lay.pieces.append(Piece("run", c_sh, inner, p_sh, p_sh, sh))
        lay.marks.append(("collar", inner, sh))
        lay.pieces.append(Piece("riser", inner, inner, p_sh, p_dp, sh, wall="dive", seen=False,
                                between=tuple(sorted((sh, dp)))))
        lay.pieces.append(Piece("earth", inner, edge, p_dp, p_dp, sh, seen=False))
        lay.pieces.append(Piece("earth", edge, c_dp, p_dp, p_dp, dp, seen=False))
        return
    dr, dc = dp[0] - sh[0], dp[1] - sh[1]
    rows = _rows(depth)
    # the shared edge, in global coordinates. The step's line: the deeper cell's line, clamped into the band of floor the
    # shallower cell leaves visible (so a jog on the shallower side never climbs onto its own wall art)
    if dr != 0:   # north-south step
        lo, hi = _both(depth, sh, dp, bury, "x")
        q = min(max(c_dp[0], lo), hi)
        z_edge = rows - 1 - max(sh[0], dp[0]) + 1.0
        edge = (q, z_edge)
    else:
        lo, hi = _both(depth, sh, dp, bury, "z")
        q = min(max(c_dp[1], lo), hi)
        x_edge = max(sh[1], dp[1])
        edge = (float(x_edge), q)
    # the deeper cell's wall art on that edge (it exists only where the deeper cell is a seen dug floor)
    width, wall = 0.0, "dive"
    if s_dp and d_dp > d_sh:
        ww, ew, top, sl = wall_art(depth, dp)
        if dr == 1:      # deeper is SOUTH of shallower: its north face, seen by the camera
            width, wall = 1.0 - top, "north_face"
        elif dr == -1:   # deeper is NORTH: its south lining, the face points away
            width, wall = sl, "south_lining"
        elif dc == 1:    # deeper is EAST: its west side face
            width, wall = ww, "side_face"
        else:
            width, wall = ew, "side_face"
    step = (dc * width, -dr * width)   # into the deeper cell (Z is north-up, row +1 is south)
    inner = (edge[0] + step[0], edge[1] + step[1])
    # the shallower side: from its centre to the edge, aligned to the deeper cell's line (a jog lies on the shallower side)
    lay.pieces.append(Piece("run" if s_sh else "earth", c_sh, edge, p_sh, p_sh, sh, seen=s_sh))
    # the climb. The wall shows depths d_sh..d_dp across its width; the pipe climbs p_sh..p_dp, so where the shallow side is
    # buried (p_sh = B > d_sh) the part of the wall above B is earth around the pipe, and a collar marks where it comes out.
    if wall == "dive":
        lay.marks.append(("collar", edge, dp))
        lay.pieces.append(Piece("riser", edge, edge, p_sh, p_dp, dp, wall="dive", seen=False,
                                between=tuple(sorted((sh, dp)))))
    else:
        t0 = 0.0
        if p_sh > d_sh and d_dp > d_sh:
            span_face = _face(wall, d_dp - d_sh)
            t0 = _face(wall, p_sh - d_sh) / span_face if span_face > 0 else 0.0
        start = (edge[0] + step[0] * t0, edge[1] + step[1] * t0)
        if t0 > 0:
            lay.pieces.append(Piece("earth", edge, start, d_sh, p_sh, dp, wall=wall, seen=False))
            lay.marks.append(("collar", start, dp))
        if not plant_no_riser:
            lay.pieces.append(Piece("riser", start, inner, p_sh, p_dp, dp, wall=wall, seen=True,
                                between=tuple(sorted((sh, dp)))))
            lay.marks.append(("elbow", start, dp))
            lay.marks.append(("elbow", inner, dp))
    lay.pieces.append(Piece("run" if s_dp else "earth", inner, c_dp, p_dp, p_dp, dp, seen=s_dp))


def _edge_geometry(depth, sh, dp, c_dp):
    """The shared edge point (aligned to the deeper cell's line), the inner point across the deeper cell's wall art on that
    edge, and the wall's kind. The deeper cell here is the one dug deeper (d), and it is seen."""
    rows = _rows(depth)
    dr, dc = dp[0] - sh[0], dp[1] - sh[1]
    if dr != 0:
        edge = (c_dp[0], float(rows - 1 - max(sh[0], dp[0]) + 1))
    else:
        edge = (float(max(sh[1], dp[1])), c_dp[1])
    width, wall = 0.0, "none"
    if depth[dp[0]][dp[1]] > depth[sh[0]][sh[1]]:
        ww, ew, top, sl = wall_art(depth, dp)
        if dr == 1:
            width, wall = 1.0 - top, "north_face"
        elif dr == -1:
            width, wall = sl, "south_lining"
        elif dc == 1:
            width, wall = ww, "side_face"
        else:
            width, wall = ew, "side_face"
    inner = (edge[0] + dc * width, edge[1] - dr * width)
    return edge, inner, wall


def _face(wall, drop):
    if wall == "north_face":
        return pitdraw.north_face(drop)
    if wall == "side_face":
        return pitdraw.side_face(drop)
    if wall == "south_lining":
        return pitdraw.south_lining(int(round(drop)))
    return 0.0


def layout(depth, cells, bury=None, decks=frozenset(), plant_no_riser=False, merged=True, diggable=None,
           fitted=frozenset()) -> Layout:
    """Every piece of a pipe net (a set of cells joined cardinally) over a depth grid. Raises Refused on a refused cell.
    diggable(cell) -> bool is the game's canal ground rule (None: every cell can be dug); fitted is the set of pipe cells a
    machine or fitting joins (8-way): a gap holding one is never spanned (a span has no joint in the air)."""
    cells = set(cells)
    bury = dict(bury or {})
    for x in sorted(cells):
        why = may_place(depth, x, bury.get(x, 0), decks, diggable)
        if why:
            raise Refused(f"{x}: {why}")
    lay = Layout()
    spans = _straight_gaps(depth, cells, bury, decks, fitted)
    in_span = set()
    for a, b, run in spans:
        in_span.update(run)
        lay.spans.append((a, b, run))
        lay.pieces.append(Piece("span", centre(depth, a, 0), centre(depth, b, 0), 0, 0, a))
    for x in sorted(cells):
        for (dr, dc) in ((0, 1), (1, 0)):
            y = (x[0] + dr, x[1] + dc)
            if y not in cells or x in in_span or y in in_span:
                continue
            _edge_pieces(depth, x, y, bury, lay, plant_no_riser)
    for x in sorted(cells):
        if x in in_span:
            continue
        deg = sum((x[0] + dr, x[1] + dc) in cells for (dr, dc) in DIRS)
        b = bury.get(x, 0)
        sx = "" if seen(depth[x[0]][x[1]], b) else "_hidden"
        if deg == 0:
            # a lone pipe cell: a short stub through its line point, capped (today's centre stub)
            cx, cz = centre(depth, x, b)
            lo, hi = band(depth, x, b, "x")
            x0, x1 = max(lo, cx - 0.15), min(hi, cx + 0.15)
            ph = pipe_height(depth[x[0]][x[1]], b)
            lay.pieces.append(Piece("run" if not sx else "earth", (x0, cz), (x1, cz), ph, ph, x, seen=not sx))
            lay.marks.append(("cap" + sx, (x0, cz), x))
            lay.marks.append(("cap" + sx, (x1, cz), x))
        if deg == 1:
            lay.marks.append(("cap" + sx, centre(depth, x, b), x))
        if deg >= 3:
            lay.marks.append(("junction" + sx, centre(depth, x, b), x))
    if merged:
        lay.pieces = merge(lay.pieces, {_pt(p) for _, p, _ in lay.marks})
    return lay


def _pt(p):
    return (round(p[0], 6), round(p[1], 6))


def merge(pieces, pinned):
    """Join two run (or earth) pieces of one height that meet end to end in a straight line at a point no mark is pinned to:
    a flat run of any length is ONE segment. Zero-length pieces (a dive riser) stay."""
    pieces = list(pieces)
    changed = True
    while changed:
        changed = False
        ends = {}
        for i, q in enumerate(pieces):
            if q.a == q.b:
                continue
            ends.setdefault(_pt(q.a), []).append(i)
            ends.setdefault(_pt(q.b), []).append(i)
        for p, idx in ends.items():
            if len(idx) != 2 or p in pinned:
                continue
            i, j = idx
            u, v = pieces[i], pieces[j]
            if u.kind != v.kind or u.kind not in ("run", "earth") or u.seen != v.seen or not (u.h0 == u.h1 == v.h0 == v.h1):
                continue
            # the far ends
            fa = u.a if _pt(u.b) == p else u.b
            fb = v.b if _pt(v.a) == p else v.a
            cross = (p[0] - fa[0]) * (fb[1] - p[1]) - (p[1] - fa[1]) * (fb[0] - p[0])
            if abs(cross) > 1e-9:
                continue
            new = Piece(u.kind, fa, fb, u.h0, u.h0, u.cell, u.wall, u.seen)
            pieces = [q for k, q in enumerate(pieces) if k not in (i, j)] + [new]
            changed = True
            break
    return pieces


def path_cells(start, moves):
    """A path from a start cell and a string of moves (N S E W)."""
    step = {"N": (-1, 0), "S": (1, 0), "W": (0, -1), "E": (0, 1)}
    out = [start]
    for m in moves:
        dr, dc = step[m]
        out.append((out[-1][0] + dr, out[-1][1] + dc))
    return out


def canonical(lay: Layout):
    """An order-free, direction-free key of a layout's geometry (rounded), for the determinism and symmetry checks."""
    def pt(p):
        return (round(p[0], 6), round(p[1], 6))

    ps = []
    for q in lay.pieces:
        ends = tuple(sorted([(pt(q.a), q.h0), (pt(q.b), q.h1)]))
        ps.append((q.kind, ends, q.wall, q.seen))
    ms = sorted((k, pt(p)) for k, p, _ in lay.marks)
    return tuple(sorted(ps)), tuple(ms)
