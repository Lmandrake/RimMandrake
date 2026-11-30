"""The sweep of a pipe that meets a canal or a pit: every region ruled, checked and drawn.

    python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/sweep.py                 sweep + invariants (exit 0 when all hold)
    python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/sweep.py --pictures DIR  also draw each region at x1 and x4
    python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/sweep.py --json FILE     write the region table and the counts

The space: gap width 1..8, dug depth 1..40 notches (0.5 m..20 m), liquid level dry..brim, clear and opaque liquid, the pipe
crossing east-west and north-south (both mirror senses), a pit as long as the pipe is wide or wider, a surface pipe and a
buried one (bury depth 1..4), corners and junctions on the bank and on the floor, a pipe ending in the pit, a pipe along each
rim and each wall, a convex corner, a stepped pit, a deck, a dig under a pipe that exists and the fill that undoes it, and
random grids with random nets for everything in between.
"""
from __future__ import annotations

import argparse
import re
import functools
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import pitdraw  # noqa: E402
import heightfn as H  # noqa: E402

NOTCH_M = 0.5


# ── scenes ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def grid(rows, cols, pits=(), fill=0):
    g = [[fill] * cols for _ in range(rows)]
    for r0, c0, r1, c1, d in pits:
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                g[r][c] = d
    return tuple(tuple(row) for row in g)


def levels_of(depth, level, clamp=True):
    """A liquid level (notches over the floor) in every dug cell, no higher than the brim."""
    return tuple(tuple((min(level, d) if clamp else level) if d > 0 else 0 for d in row) for row in depth)


def line(r0, c0, moves):
    return H.path_cells((r0, c0), moves)


class Scene:
    def __init__(self, name, depth, nets, bury=None, levels=None, clarity=0.45, decks=frozenset(), note="", fitted=frozenset()):
        self.name, self.depth, self.nets, self.levels, self.clarity = name, depth, nets, levels, clarity
        self.bury = bury or {}
        self.decks = frozenset(decks)
        self.note = note
        self.fitted = frozenset(fitted)

    def layouts(self, plant=False):
        out = []
        for cells in self.nets:
            out.append(H.layout(self.depth, cells, self.bury, self.decks, plant_no_riser=plant, fitted=self.fitted))
        return out


# ── the regions: each with its rule, what is drawn, what may be placed, what the player reads, and its scene ──────────────
def region_scenes():
    S = []
    g = grid(5, 9)
    S.append(("flat", Scene("flat", g, [line(2, 0, "EEEENNEE")]),
              "Ground everywhere: p = 0. One flat segment per straight run; a turn is a vertex.",
              "Today's pipe, unchanged.", "Allowed (today).", "A pipe on the ground."))
    g = grid(5, 9, [(0, 3, 4, 4, 8)])
    S.append(("span", Scene("span", g, [line(2, 0, "EEEEEEEE")]),
              f"A straight gap of 1..{H.SPAN_MAX} dug cells between two ground cells, surface pipe, no turn or junction or deck "
              "inside: ONE level segment bank to bank (the pipe span that exists, 2 % sag), with its shadow on the floor.",
              "The span segment and its shadow; nothing on the floor.", "Allowed on the gap cells (the pipe stands on the banks).",
              "The pipe crosses the gap without going down."))
    g = grid(7, 11, [(0, 2, 6, 4, 1), (2, 7, 4, 10, 1)])
    S.append(("follow_shallow", Scene("follow_shallow", g, [line(3, 0, "EEEEEE"), line(0, 8, "SSSSSS")]),
              "A gap wider than the span, or with a turn or junction in it: p = d, the pipe lies on the floor; a riser at "
              "each wall. At 0.5-1 m the risers are short: the angle down and up.",
              "Run on the ground, a short riser over the side face (east-west) or the north face (north-south), a run on the "
              "floor, darkened half as much as the floor, a riser back up.",
              "Allowed on every dug cell that holds no deck or cover.",
              "The pipe dips through the canal and comes up the other side."))
    g = grid(7, 12, [(0, 2, 6, 5, 8), (2, 8, 5, 11, 8)])
    S.append(("follow_deep", Scene("follow_deep", g, [line(3, 0, "EEEEEEE"), line(0, 9, "SSSSSS")]),
              "The same rule at any depth: the riser is drawn over the wall art that the pit already draws (the north face "
              "is at most 0.62 of a cell, a side face 0.29). The climb is the face, not a length in metres.",
              "Riser over the side face (east-west) or down the north face (north-south); the climb out to the south is "
              "behind the south lining (0.045-0.08 cell) and reads only by its elbow and the change of shade.",
              "Allowed.", "The pipe climbs down the wall, runs on the floor, and climbs out."))
    g = grid(6, 9, [(1, 2, 4, 6, 8)])
    S.append(("floor_north_wall", Scene("floor_north_wall", g, [line(1, 0, "EEEEEEEE")]),
              "A floor run in a cell whose north side is a wall: the line runs through the middle of the visible floor, below "
              "the north face, never on the face. Where the line changes, a jog (a short diagonal) on the shallower side.",
              "Run on the floor below the face; jogs at the ends.", "Allowed.",
              "A pipe along the foot of the far wall, not painted on the wall."))
    g = grid(7, 9, [(1, 2, 5, 6, 8)])
    S.append(("floor_side_wall", Scene("floor_side_wall", g, [line(0, 2, "SSSSSS"), line(0, 6, "SSSSSS")]),
              "A floor run along a west or east wall: the line runs between the side faces.", "Run inside the side face.",
              "Allowed.", "A pipe along the foot of a side wall."))
    g = grid(7, 9, [(1, 2, 5, 6, 8), (1, 2, 2, 3, 0)])
    S.append(("convex_corner", Scene("convex_corner", g, [line(3, 0, "EEEEEEEE")]),
              "A floor run past a convex corner (a shallower block poking into the pit): the corner piece counts as a north "
              "feature, so the line below a block and below its corner piece is one straight line; a jog where it ends.",
              "Run below the corner piece, jog after it.", "Allowed.", "The pipe skirts the corner."))
    g = grid(7, 9, [(1, 2, 5, 6, 6)])
    S.append(("corner_floor", Scene("corner_floor", g, [line(3, 0, "EEEESSS")]),
              "A turn on the floor: a vertex at the floor cell's line point.", "Run, turn, run.", "Allowed.", "A bend in the pit."))
    g = grid(7, 9, [(2, 3, 6, 6, 6)])
    S.append(("corner_bank", Scene("corner_bank", g, [line(0, 0, "EEEESSS")]),
              "A turn on the bank, then down into the pit: the turn is on the ground; the riser is on the wall it meets.",
              "Run, turn on the ground, riser down the north face.", "Allowed.", "The pipe turns at the edge and goes in."))
    g = grid(7, 9, [(1, 2, 5, 6, 6)])
    S.append(("junction_floor", Scene("junction_floor", g, [line(3, 0, "EEEEEEEE") + line(4, 4, "SS")]),
              "A junction on the floor: a joint at the line point; each branch follows its own cells.", "Three runs and a joint.",
              "Allowed.", "A tee in the pit."))
    g = grid(6, 9, [(0, 3, 5, 4, 8)])
    S.append(("junction_gap", Scene("junction_gap", g, [line(2, 0, "EEEEEEEE") + line(3, 3, "SS")]),
              "A junction inside a gap narrow enough to span: no span (a span has no joint in the air); the whole gap is "
              "followed.", "The follow picture, with the tee on the floor.", "Allowed.",
              "Joining a pipe in the gap pulls the run down to the floor."))
    g = grid(6, 9, [(1, 3, 4, 7, 6)])
    S.append(("end_in_pit", Scene("end_in_pit", g, [line(2, 0, "EEEEE")]),
              "A pipe that ends in the pit: a cap at the floor cell's line point.", "Riser, run, cap.", "Allowed.",
              "A pipe that stops in the pit (an outlet, a fixture)."))
    g = grid(8, 10, [(2, 3, 5, 6, 8)])
    rim = line(1, 1, "EEEEEEE") + line(1, 8, "SSSSS") + line(6, 1, "EEEEEEE") + line(1, 1, "SSSSS")
    S.append(("rim", Scene("rim", g, [rim]),
              "A pipe on the ground around a pit: p = 0; the pit draws its art inside its own cells, so nothing touches the "
              "pipe.", "Flat runs.", "Allowed.", "A pipe along the edge."))
    g = grid(7, 10, [(1, 2, 5, 4, 4), (1, 5, 5, 7, 8)])
    S.append(("stepped", Scene("stepped", g, [line(3, 0, "EEEEEEEEE"), line(0, 6, "SSSSSS")]),
              "A step between two floors: the same riser rule between two dug cells.", "Riser over the deeper floor's wall art.",
              "Allowed.", "The pipe steps down a stepped pit."))
    g = grid(7, 12, [(0, 2, 6, 5, 8), (2, 8, 5, 11, 8)])
    S.append(("under_clear", Scene("under_clear", g, [line(3, 0, "EEEEEEE"), line(0, 9, "SSSSSS")],
                                   levels=levels_of(g, 4), clarity=0.45),
              "Liquid over the pipe: the pipe is a thing lying on the floor, drawn under the liquid's sheet by the shipped "
              "law (RM_SubmergeDraw: tinted by depth in a clear liquid). The pipe's line does not move with the level.",
              "Pipe under a blue sheet; the riser parts above the line drawn over it.", "Allowed.",
              "A pipe on the bottom of a pool."))
    S.append(("under_opaque", Scene("under_opaque", g, [line(3, 0, "EEEEEEE"), line(0, 9, "SSSSSS")],
                                    levels=levels_of(g, 4), clarity=0.0),
              "Opaque liquid (tar, oil) over the pipe: the sheet hides it (the shipped law); the pipe overlay shows it. "
              "The risers above the line stay drawn, so the player sees where it goes in and comes out.",
              "Map: the risers down to the line; the floor run hidden. Overlay: the whole run.", "Allowed.",
              "The pipe dives into the tar; the overlay shows its route."))
    g = grid(7, 9, [(0, 3, 6, 4, 8)])
    S.append(("span_over_liquid", Scene("span_over_liquid", g, [line(3, 0, "EEEEEEEE")], levels=levels_of(g, 8)),
              "A span over a full gap: the span is at ground height, never under the liquid.", "Span over the sheet.", "Allowed.",
              "A pipe across a brim-full ditch."))
    g = grid(6, 10, [(1, 3, 4, 3, 2), (1, 3, 1, 9, 2)])
    S.append(("deck_refused", Scene("deck_refused", grid(6, 10, [(0, 3, 5, 5, 8)]), [line(2, 0, "EE")],
                                    decks={(r, c) for r in range(6) for c in (3, 4, 5)}),
              "A dug cell holds a pipe or a deck or cover, never both (nothing stands under a deck; a cover carries nothing): "
              "the later one is refused. Cross a decked pit on pipe poles.", "The blueprint refused, with its reason.",
              "Refused on the decked cells (the pipe may end on the bank).", "The refusal names pipe poles."))
    g = grid(5, 9)
    S.append(("dig_under", Scene("dig_under", g, [line(2, 0, "EEEEEEEE")]),
              "A pit dug under a pipe that exists, then filled in again: the function is read again from the new depths; no "
              "migration, no break. Only the pipe cells near the change are re-meshed (radius measured by the sweep).",
              "Before: flat. After the dig: the follow (or span) picture. After the fill: flat again.",
              "The pipe stays. (Today the dig breaks it: RM_LineDigBreakMath.cs:14. The owner rules which stands.)",
              "Digging under a pipe lowers it into the pit; filling the pit lifts it back."))
    g = grid(5, 11)
    bury = {(2, c): 2 for c in range(3, 8)}
    S.append(("buried_hidden", Scene("buried_hidden", g, [line(2, 0, "EEEEEEEEEE")], bury=bury),
              "A buried pipe (bury depth B, proposed 2 notches = 1 m) under ground: p = B > d, hidden. Where it meets a "
              "surface pipe, a dive collar on the shared edge (vanilla's hidden conduit pattern: not drawn on the map).",
              "Map: the surface pipe, a collar at each end of the buried run. Overlay: the whole run.",
              "Allowed where the ground can be dug (the canal's own rule); refused on a deck or cover.",
              "The pipe dives into the ground and comes up again."))
    g = grid(7, 11, [(0, 4, 6, 6, 1)])
    bury = {(3, c): 2 for c in range(2, 9)}
    S.append(("buried_under_canal", Scene("buried_under_canal", g, [line(3, 0, "EEEEEEEEEE")], bury=bury),
              "A buried pipe under a canal shallower than B: p = B > d, still hidden; nothing changes on the map.",
              "Map: collars only. Overlay: the run.", "Allowed.", "The buried pipe passes under the canal."))
    g = grid(7, 11, [(0, 4, 6, 6, 8)])
    S.append(("buried_exposed", Scene("buried_exposed", g, [line(3, 0, "EEEEEEEEEE")],
                                      bury={**{(3, c): 2 for c in range(1, 10)}}),
              "A pit dug deeper than a buried pipe: inside the pit p = d (the pipe lies exposed on the floor); it leaves the "
              "earth on the wall at depth B, with a collar there, and climbs down the rest of the wall.",
              "Collar on the wall face at B, riser below it, run on the floor.", "Allowed (re-read; nothing breaks).",
              "Digging uncovered the buried pipe; it sticks out of the wall."))
    g = grid(7, 9, [(0, 3, 6, 5, 40)])
    S.append(("deep_narrow", Scene("deep_narrow", g, [line(3, 0, "EEEEEEEE")]),
              f"A gap wider than {H.SPAN_MAX} at 20 m: followed. The picture is the same as at 2.5 m (the face saturates); "
              "the floor shade tells the depth. A player who wants it level builds pipe poles.",
              "As follow_deep, darker floor.", "Allowed.", "The pipe goes all the way down and back."))
    g = grid(6, 9, [(1, 2, 4, 6, 8)])
    S.append(("lone_cell", Scene("lone_cell", g, [[(2, 4)], [(4, 0)]]),
              "A pipe cell with no pipe neighbour (alone on a floor or on the ground): a short capped stub through its line "
              "point (today's centre stub).", "A capped stub.", "Allowed.", "A single pipe piece."))
    g = grid(6, 9, [(0, 3, 5, 3, 8)])
    S.append(("fitted_gap", Scene("fitted_gap", g, [line(2, 0, "EEEEEEEE")], fitted={(2, 3)}),
              "A gap cell that a machine or fitting joins (8-way, from the bank): never spanned; followed, so the joint is on "
              "the floor, not in the air.", "The follow picture.", "Allowed.", "A machine joined in the gap pulls the run "
              "down."))
    nat = Scene("natural_water", grid(5, 9), [line(2, 0, "EEEEEEEE")],
                note="natural water reads as ground (d = 0), as the pit picture reads it")
    nat.natural = {(r, c) for r in range(5) for c in (3, 4, 5)}
    S.append(("natural_water", nat,
              "Natural water (a lake, a river, the sea) is not a dug cell: the function reads it as ground, as the pit picture "
              "does. Placement stays today's: vanilla's terrain affordance decides (deep water carries none, so nothing "
              "stands on it; shallow water as today).", "Today's pipe where it may stand.",
              "As today (vanilla affordance).", "A pipe on a shallow ford, as today."))
    g = grid(7, 9, [(0, 4, 6, 4, 8)])
    S.append(("trench_lengthwise", Scene("trench_lengthwise", g, [line(0, 4, "SSSSSS")]),
              "A pipe along a 1-wide trench: the line between both side faces (the visible floor is 0.42 cell wide at the "
              "deepest; the pipe is 0.14).", "Run in the trench.", "Allowed.", "A pipe laid in a trench."))
    return S


# ── invariants ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
@functools.lru_cache(maxsize=200000)
def _art_rects(depth, r, c):
    """The DRY wall-art rectangles of a cell in global coordinates, with kinds."""
    rows = len(depth)
    if not (0 <= r < rows and 0 <= c < len(depth[0])):
        return []
    segs, _ = pitdraw.plan_cell(depth, None, None, r, c)
    zb = rows - 1 - r
    out = []
    for s in segs:
        if "rect" in s:
            x0, z0, x1, z1 = s["rect"]
            out.append((s["kind"], (c + x0, zb + z0, c + x1, zb + z1)))
        elif s["kind"] == "south_lining":
            out.append(("south_lining", (c, zb, c + 1, zb + s["size"])))
    return out


def check_layout(depth, cells, bury, lay, problems, tag):
    """The invariants of one layout. Appends (tag, text) to problems."""
    rows = len(depth)
    cells = set(cells)
    span_cells = {x for _, _, run in lay.spans for x in run}
    # 1. a riser at every step
    for x in cells:
        for (dr, dc) in ((0, 1), (1, 0)):
            y = (x[0] + dr, x[1] + dc)
            if y not in cells or x in span_cells or y in span_cells:
                continue
            px = H.pipe_height(depth[x[0]][x[1]], bury.get(x, 0))
            py = H.pipe_height(depth[y[0]][y[1]], bury.get(y, 0))
            if px == py:
                continue
            risers = [q for q in lay.pieces if q.kind == "riser" and {q.h0, q.h1} == {min(px, py), max(px, py)}
                      and q.between == tuple(sorted((x, y)))]
            if len(risers) != 1:
                problems.append((tag, f"step {x}->{y} ({px}->{py}) has {len(risers)} risers"))
    # 2. no seen run lies on wall art (beyond the pipe's half-width), away from the joints
    hw = H.PIPE_WIDTH / 2
    joints = [p for k, p, _ in lay.marks if k in ("elbow", "collar")]
    for q in lay.pieces:
        if q.kind != "run" or not q.seen or q.a == q.b:
            continue
        L = math.dist(q.a, q.b)
        n = max(2, int(L / 0.04))
        for i in range(n + 1):
            t = i / n
            X, Z = q.a[0] + (q.b[0] - q.a[0]) * t, q.a[1] + (q.b[1] - q.a[1]) * t
            if any(math.dist((X, Z), j) < H.PIPE_WIDTH * 1.01 for j in joints):
                continue
            r, c = rows - 1 - int(math.floor(Z)), int(math.floor(X))
            for rr in (r - 1, r, r + 1):
                for cc in (c - 1, c, c + 1):
                    for kind, (x0, z0, x1, z1) in _art_rects(depth, rr, cc):
                        # the half-width box may touch art only by a hair (2 % of the girth)
                        e = hw * 0.98
                        dx = max(x0 - X, 0.0, X - x1)
                        dz = max(z0 - Z, 0.0, Z - z1)
                        if math.hypot(dx, dz) < e:
                            problems.append((tag, f"run {q.a}->{q.b} lies on {kind} of {(rr, cc)} at ({X:.2f},{Z:.2f})"))
                            break
                    else:
                        continue
                    break
                else:
                    continue
                break
            else:
                continue
            break
    # 3. no dangling end: every piece end meets another piece, a mark, or is a cap
    ends = {}
    for q in lay.pieces:
        for p in (q.a, q.b):
            ends[H._pt(p)] = ends.get(H._pt(p), 0) + (1 if q.a != q.b else 0)
    marks = {H._pt(p) for _, p, _ in lay.marks}
    for p, k in ends.items():
        if k == 1 and p not in marks:
            problems.append((tag, f"dangling end at {p}"))
    # 4. a seen piece meets a hidden one only at a collar
    for q in lay.pieces:
        for o in lay.pieces:
            if q.seen and not o.seen and q.a != q.b:
                for p in (q.a, q.b):
                    if H._pt(p) in (H._pt(o.a), H._pt(o.b)) and H._pt(p) not in marks:
                        problems.append((tag, f"seen meets hidden at {p} with no collar"))
    # 6. every pipe cell is drawn: a piece or a mark lies in it (or it is inside a span)
    rows_ = len(depth)
    for x in cells:
        if x in span_cells:
            continue
        zb = rows_ - 1 - x[0]

        def inside(p):
            return x[1] - 1e-9 <= p[0] <= x[1] + 1 + 1e-9 and zb - 1e-9 <= p[1] <= zb + 1 + 1e-9

        def through(q):
            n = max(2, int(math.dist(q.a, q.b) / 0.1))
            return any(inside((q.a[0] + (q.b[0] - q.a[0]) * i / n, q.a[1] + (q.b[1] - q.a[1]) * i / n)) for i in range(n + 1))

        if not any(through(q) for q in lay.pieces) and not any(inside(p) for _, p, _ in lay.marks):
            problems.append((tag, f"pipe cell {x} draws nothing"))
    # 5. the visible floor has room for the pipe
    for x in cells:
        d = depth[x[0]][x[1]]
        if d > 0 and H.seen(d, bury.get(x, 0)):
            ww, ew, top, sl = H.wall_art(depth, x)
            if (1 - ew - ww) < H.PIPE_WIDTH or (top - sl) < H.PIPE_WIDTH:
                problems.append((tag, f"no room on the floor of {x}: width {1 - ew - ww:.2f}, height {top - sl:.2f}"))


def _on_edge(q, x, y, rows):
    """Is riser q on the shared edge of cells x and y (its start on the edge, or within the deeper cell's strip)?"""
    if x[0] == y[0]:
        X = max(x[1], y[1])
        return abs(q.a[0] - X) < 0.35 or abs(q.b[0] - X) < 0.35
    Z = rows - 1 - max(x[0], y[0]) + 1
    return abs(q.a[1] - Z) < 0.7 or abs(q.b[1] - Z) < 0.7


def mirror_ew(depth, cells, bury):
    cols = len(depth[0])
    d2 = tuple(tuple(reversed(row)) for row in depth)
    c2 = [(r, cols - 1 - c) for r, c in cells]
    b2 = {(r, cols - 1 - c): v for (r, c), v in bury.items()}
    return d2, c2, b2


def mirrored_key(lay, cols):
    def m(p):
        return (round(cols - p[0], 6), round(p[1], 6))

    ps = []
    for q in lay.pieces:
        ps.append((q.kind, tuple(sorted([(m(q.a), q.h0), (m(q.b), q.h1)])), q.wall, q.seen))
    ms = sorted((k, m(p)) for k, p, _ in lay.marks)
    return tuple(sorted(ps)), tuple(ms)


def features(depth, lay, bury, levels=None, clarity=0.45):
    """Which rules a layout exercises (the region labels of the sweep)."""
    f = set()
    if lay.spans:
        f.add("span")
    for q in lay.pieces:
        if q.kind == "riser":
            f.add({"north_face": "riser_north", "side_face": "riser_side", "south_lining": "riser_south",
                   "dive": "dive"}.get(q.wall, "riser_" + q.wall))
            if q.seen and max(q.h0, q.h1) >= 5:
                f.add("deep")
        if q.kind == "run" and q.a != q.b and abs(q.a[0] - q.b[0]) > 1e-9 and abs(q.a[1] - q.b[1]) > 1e-9:
            f.add("jog")
        if q.kind == "earth":
            f.add("buried")
    for k, p, cell in lay.marks:
        d = depth[cell[0]][cell[1]]
        if k == "collar" and d > 0:
            f.add("emerge")
        if k in ("cap", "junction") and d > 0:
            f.add(k + "_floor")
        if levels and d > 0 and levels[cell[0]][cell[1]] > 0:
            f.add("under_opaque" if clarity <= 0 else "under_clear")
    if not f:
        f.add("flat")
    return f


# ── the parameter sweep ──────────────────────────────────────────────────────────────────────────────────────────────────────
def crossing_cases():
    """Straight crossings over the whole space: width, depth, the pit's length along the gap, axis, sense, bury, level."""
    for axis in ("EW", "NS"):
        for w in range(1, 9):
            for D in (1, 2, 3, 4, 5, 6, 8, 12, 20, 40):
                for length in (1, 2, 3, 6):
                    for B in (0, 1, 2, 3, 4):
                        n = w + 6
                        m = length + 4
                        if axis == "EW":
                            rows, cols = m, n
                            r0 = 2
                            g = grid(rows, cols, [(r0, 3, r0 + length - 1, 3 + w - 1, D)])
                            path = line(r0 + (length - 1) // 2, 0, "E" * (cols - 1))
                        else:
                            rows, cols = n, m
                            c0 = 2
                            g = grid(rows, cols, [(3, c0, 3 + w - 1, c0 + length - 1, D)])
                            path = line(0, c0 + (length - 1) // 2, "S" * (rows - 1))
                        bury = {x: B for x in path[2:-2]} if B else {}
                        yield (axis, w, D, length, B), g, path, bury


def fuzz_cases(n, seed):
    rnd = random.Random(seed)
    for i in range(n):
        rows, cols = rnd.randint(5, 10), rnd.randint(5, 10)
        pits = []
        for _ in range(rnd.randint(1, 4)):
            r0, c0 = rnd.randrange(rows), rnd.randrange(cols)
            r1, c1 = min(rows - 1, r0 + rnd.randint(0, 4)), min(cols - 1, c0 + rnd.randint(0, 4))
            pits.append((r0, c0, r1, c1, rnd.choice((1, 2, 3, 4, 5, 6, 8, 12, 40))))
        g = grid(rows, cols, pits)
        cells = set()
        for _ in range(rnd.randint(1, 3)):
            x = (rnd.randrange(rows), rnd.randrange(cols))
            cells.add(x)
            for _ in range(rnd.randint(2, 14)):
                dr, dc = rnd.choice(list(H.DIRS))
                y = (x[0] + dr, x[1] + dc)
                if 0 <= y[0] < rows and 0 <= y[1] < cols:
                    x = y
                    cells.add(x)
        bury = {}
        if rnd.random() < 0.3:
            B = rnd.randint(1, 4)
            for x in cells:
                if rnd.random() < 0.5:
                    bury[x] = B
        yield i, g, cells, bury


def run(pictures: Path | None, json_out: Path | None, quiet=False):
    problems = []
    counts = {"crossings": 0, "fuzz": 0, "region_scenes": 0, "liquid_reads": 0, "dig_changes": 0}
    feature_hits = {}
    locality = 0
    # crossings
    for key, g, path, bury in crossing_cases():
        counts["crossings"] += 1
        lay = H.layout(g, path, bury)
        tag = "crossing " + str(key)
        check_layout(g, path, bury, lay, problems, tag)
        if H.canonical(lay) != H.canonical(H.layout(g, path, bury)):
            problems.append((tag, "not deterministic"))
        d2, c2, b2 = mirror_ew(g, path, bury)
        if H.canonical(H.layout(d2, c2, b2)) != mirrored_key(lay, len(g[0])):
            problems.append((tag, "east-west mirror differs"))
        for f in features(g, lay, bury):
            feature_hits[f] = feature_hits.get(f, 0) + 1
        # liquid: the geometry never moves with the level; read how each level is seen
        for lv in (0, 1, 2, 4, 8, 40):
            counts["liquid_reads"] += 1
            lev = levels_of(g, lv)
            for f in features(g, lay, bury, lev, 0.45) | features(g, lay, bury, lev, 0.0):
                feature_hits[f] = feature_hits.get(f, 0) + 1
    # fuzz, with a dig and a fill on every net
    for i, g, cells, bury in fuzz_cases(3000, 20261130):
        counts["fuzz"] += 1
        tag = f"fuzz {i}"
        lay = H.layout(g, cells, bury)
        check_layout(g, cells, bury, lay, problems, tag)
        d2, c2, b2 = mirror_ew(g, cells, bury)
        if H.canonical(H.layout(d2, c2, b2)) != mirrored_key(lay, len(g[0])):
            problems.append((tag, "east-west mirror differs"))
        for f in features(g, lay, bury):
            feature_hits[f] = feature_hits.get(f, 0) + 1
        rnd = random.Random(i)
        x = rnd.choice(sorted(cells))
        for newd in (0, 1, 4, 12):
            if g[x[0]][x[1]] == newd:
                continue
            counts["dig_changes"] += 1
            g2 = tuple(tuple(newd if (r, c) == x else v for c, v in enumerate(row)) for r, row in enumerate(g))
            lay2 = H.layout(g2, cells, bury)
            check_layout(g2, cells, bury, lay2, problems, tag + f" dig {x}->{newd}")
            locality = max(locality, _changed_radius(g, H.layout(g, cells, bury, merged=False),
                                                     H.layout(g2, cells, bury, merged=False), x))
            # the fill (back to the old depth) restores the old picture exactly
            if H.canonical(H.layout(g, cells, bury)) != H.canonical(lay):
                problems.append((tag, "fill did not restore"))
    # the region scenes
    regions = []
    for name, sc, rule, drawn, placed, reads in region_scenes():
        counts["region_scenes"] += 1
        try:
            lays = sc.layouts()
            refused = None
        except H.Refused as e:
            lays, refused = [], str(e)
            if name != "deck_refused":
                problems.append(("region " + name, "refused: " + refused))
        for cells, lay in zip(sc.nets, lays):
            check_layout(sc.depth, cells, sc.bury, lay, problems, "region " + name)
        if pictures:
            _draw_region(pictures, name, sc, lays, refused)
        regions.append({"region": name, "rule": rule, "drawn": drawn, "placed": placed, "reads": reads,
                        "refused": refused, "note": sc.note, "pictures": [f"{name}_x1.png", f"{name}_x4.png"]
                        + ([f"{name}_overlay_x4.png"] if name in OVERLAY_REGIONS else [])
                        + ([f"{name}_after_x4.png"] if name == "dig_under" else [])})
    out = {"counts": counts, "problems": problems[:200], "problem_count": len(problems), "feature_hits": feature_hits,
           "redraw_radius_on_dig": locality, "regions": regions, "span_max": H.SPAN_MAX}
    if json_out:
        json_out.write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    if not quiet:
        print(f"crossings {counts['crossings']}, liquid reads {counts['liquid_reads']}, fuzz nets {counts['fuzz']}, "
              f"dig changes {counts['dig_changes']}, region scenes {counts['region_scenes']}")
        print(f"rules exercised: {dict(sorted(feature_hits.items()))}")
        print(f"redraw radius on a dig (cells, Chebyshev): {locality}")
        print(f"problems: {len(problems)}")
        kinds = {}
        for t, p in problems:
            k = re.sub(r"[-0-9.(), ]+", " ", p).strip()
            kinds.setdefault(k, []).append((t, p))
        for k, v in sorted(kinds.items(), key=lambda kv: -len(kv[1])):
            print(f"  {len(v):6d}  {k}   e.g. {v[0][0]} | {v[0][1]}")
    return out


OVERLAY_REGIONS = {"under_opaque", "buried_hidden", "buried_under_canal", "buried_exposed"}


def _changed_radius(g, lay, lay2, x):
    a, b = H.canonical(lay)[0], H.canonical(lay2)[0]
    changed = set(a) ^ set(b)
    rows = len(g)
    rad = 0
    for kind, ends, _, _ in changed:
        for (X, Z), _h in ends:
            r, c = rows - 1 - int(math.floor(Z - 1e-9)), int(math.floor(X - 1e-9))
            r2, c2 = rows - 1 - int(math.floor(Z + 1e-9)), int(math.floor(X + 1e-9))
            rad = max(rad, min(max(abs(r - x[0]), abs(c - x[1])), max(abs(r2 - x[0]), abs(c2 - x[1]))))
    return rad


def _draw_region(dirpath: Path, name, sc, lays, refused):
    import render
    from PIL import ImageDraw

    dirpath.mkdir(parents=True, exist_ok=True)

    def merged(scale, overlay=False, depth=None, lays_=None):
        depth = depth or sc.depth
        lays_ = lays if lays_ is None else lays_
        img = None
        cv = render.Canvas(depth, scale)
        render.draw_ground(cv, sc.levels)
        for c in getattr(sc, "natural", ()):
            cv.cell_rect(c[0], c[1], 0, 0, 1, 1, render._c((0.45, 0.62, 0.72)))
        for c in sc.decks:
            cv.cell_rect(c[0], c[1], 0, 0, 1, 1, render._c((0.55, 0.40, 0.25)))
            for k in range(4):
                cv.cell_rect(c[0], c[1], 0, k / 4, 1, k / 4 + 0.03, render._c((0.30, 0.20, 0.12)))
        for lay in lays_:
            render.draw_pipe(cv, lay)
        for lay in lays_:
            render.draw_liquid(cv, sc.levels, sc.clarity, lay)
        for lay in lays_:
            render.draw_spans(cv, lay)
        if overlay:
            for lay in lays_:
                render.draw_overlay(cv, lay)
        if refused and name == "deck_refused":
            # the refused blueprint: a red cross over the first decked cell the pipe would enter
            c = sorted(sc.decks)[0] if sc.decks else (0, 0)
            r_, c_ = 2, 3
            x0, y0 = c_ * scale, r_ * scale
            d = ImageDraw.Draw(cv.img)
            d.line([x0 + 4, y0 + 4, x0 + scale - 4, y0 + scale - 4], fill=(220, 30, 30), width=max(2, scale // 16))
            d.line([x0 + scale - 4, y0 + 4, x0 + 4, y0 + scale - 4], fill=(220, 30, 30), width=max(2, scale // 16))
            del c
        img = cv.img.convert("RGB")
        return img

    if refused:
        lays = [H.layout(sc.depth, line(2, 0, "EE"), {}, sc.decks)]
    merged(render.GAME).save(dirpath / f"{name}_x1.png", optimize=True)
    merged(render.GAME * 4).save(dirpath / f"{name}_x4.png", optimize=True)
    if name in OVERLAY_REGIONS:
        merged(render.GAME * 4, overlay=True).save(dirpath / f"{name}_overlay_x4.png", optimize=True)
    if name == "dig_under":
        g2 = grid(5, 9, [(1, 3, 3, 5, 8)])
        lays2 = [H.layout(g2, c) for c in sc.nets]
        merged(render.GAME * 4, depth=g2, lays_=lays2).save(dirpath / f"{name}_after_x4.png", optimize=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--pictures", type=Path)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    out = run(a.pictures, a.json)
    return 0 if out["problem_count"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
