"""level_water.py -- the exact-level water reference model (WATER_LEVEL_BUILD_DECILITRES_NOT_NOTCHES, plan P3 of
FLOWWORKS_DEPTH_REBUILD_ONE_BIG_DIG).

Owner, 2026-10-17: "We need VERY smooth water. That's water's one primary characteristic: a level surface." Ruled
exactly level by card the same day (design/RimMandrake/flowworks_level_surface_2026-10-17.md, Option 1).

This is the Python reference the C# kernel (Source/RM_FlowKernel.cs, levelExactEnabled; Source/RM_LevelSolve.cs) is
differential-tested against (Source/SelfTest/selftest_flowworks_kernel_oracle.py, mode "exact"). Both sides follow the
SAME integer arithmetic, the same key order and the same tie-breaks, so they agree to the decilitre, not "roughly".

THE MODEL
  * Water is counted in decilitres (dL). U = RM_Volume.UnitsPerLevel = 10,000 dL = one 0.5 m notch over one 2 m^2
    square (1,000 L). Read from the C# source, never typed here.
  * A dug square holds W dL, 0 <= W <= D*U (D = dug depth in notches). The game keeps W as fill*U + part.
  * A limited natural pond holds `dl` (a whole number of dL) over its floor histogram H[L] (squares whose bed is
    >= L notches). Its water fills its deepest band first: ONE surface, derived on read.
  * A limitless source is a reservoir at the brim that never runs down.
  * Heights are in "dL per square": a square's surface is W - D*U (<= 0, ground = 0). One unit = 0.05 mm.

ONE PULSE, per component (dug squares + the sources they touch, cell-index seed order as before):
  1. sinks drain up to per*U from each sink square;
  2. DOMAINS: from each wet square (or a dry square beside a source), a domain is grown: wet squares of one fluid,
     4-way; their dry dug rim (one ring, so a wet front advances one square a pulse); a dry square of the rim pulls
     in wet squares beyond it (a one-square dry gap joins); every limited pond or limitless source touching any of
     them, and through a pond, all its other mouths.
  3. SOLVE (fill and spill, `solve`): band L is the layer between L-1 and L notches below ground. At each band the
     domain splits into pieces connected through squares (and pond-to-mouth edges) that reach that band. Bottom up,
     each piece counts the water already at or below its band (trapped behind its sill). Top down, a piece fills its
     deeper pieces (in key order) before its own band, and lays what is left of its band EVENLY over every square of
     the piece (a pond weighs its H[L] squares), the remainder dL one each in key order. So every piece holds one
     surface, exact to 1 dL per square; water never climbs a sill; nothing is created or lost.
  4. PACE: water crosses a pond's or a limitless source's mouth at most per*U per mouth square per pulse ("flowing
     through the mouth", ruled 2026-10-16). If the solve would move more, every node moves the same fraction
     (lambda) of the way from its old water to its solved water, the binding source exactly its limit; the canal
     squares are then re-solved on their own, so the canal stays level while the pond catches up. A pond exchanges
     whenever its solve moves it at all: the solve is idempotent, so a settled body moves 0 and nothing shuttles.
  5. the per-component ledger balances to the dL.

The per-body surface-gap diagnostic (`surface_gaps`) is the instrument northstar/level_surface_bar.py reads live.
"""
from __future__ import annotations

import math
import os
import re
import struct

CARDINAL = [(0, 1), (1, 0), (0, -1), (-1, 0)]   # GenAdj.CardinalDirections: N, E, S, W
WATER = "RM_Fluid_Water"


def _volume_const(name, default):
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Source", "RM_Volume.cs")
    try:
        with open(src, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return default
    m = re.search(r"public const int %s\s*=\s*([^;]+);" % name, text)
    if not m:
        return default
    expr = m.group(1).strip()
    if expr.isdigit():
        return int(expr)
    # a product of other constants (UnitsPerLevel = LitresPerLevel * UnitsPerLitre)
    total = 1
    for part in expr.split("*"):
        part = part.strip()
        total *= int(part) if part.isdigit() else _volume_const(part, None)
    return total


U = _volume_const("UnitsPerLevel", 10000)        # dL per notch per square (1,000 L)
METRES_PER_NOTCH = _volume_const("CentimetresPerNotch", 50) / 100.0   # RM_Volume.MetresPerNotch
SQUARE_AREA_M2 = _volume_const("SquareAreaM2", 2)                    # RM_Volume.SquareAreaM2
M_PER_UNIT = METRES_PER_NOTCH / U                # metres of surface per dL in one square


def trunc_div(a, b):
    """C# integer division (truncates toward zero); b > 0."""
    q = abs(a) // b
    return q if a >= 0 else -q


# ───────────────────────────── ponds: histogram and exact surface ─────────────────────────────

def histogram(beds):
    """H[L] = squares whose bed >= L, L = 0..maxBed (RM_PondDepthMath.Histogram)."""
    mx = max([0] + [b for b in beds])
    h = [0] * (mx + 1)
    for b in beds:
        h[max(b, 0)] += 1
    for l in range(mx - 1, -1, -1):
        h[l] += h[l + 1]
    return h


def suffix(h):
    """S[L] = sum_{L' >= L} H[L'] for L = 0..maxBed+1 (S[maxBed+1] = 0): the pond's capacity below band L, in squares."""
    s = [0] * (len(h) + 1)
    for l in range(len(h) - 1, 0, -1):
        s[l] = s[l + 1] + h[l]
    s[0] = s[1]
    return s


def pond_capacity(h):
    return U * suffix(h)[1]


def pond_surface(h, dl):
    """The pond's ONE surface for `dl` decilitres over histogram h: (band, rem) with 1 <= band <= maxBed and
    0 <= rem < U*H[band] meaning the water stands in band `band` with `rem` dL laid on it; (0, 0) at or over the brim;
    (maxBed, 0) with dl <= 0 is empty. Surface height (dL per square, ground 0) = -band*U + rem/H[band]."""
    mx = len(h) - 1
    if mx <= 0:
        return 0, 0
    left = max(0, dl)
    for band in range(mx, 0, -1):
        cap = U * h[band]
        if left < cap:
            return band, left
        left -= cap
    return 0, 0


def pond_surface_height(h, dl):
    """The pond surface in dL-per-square units (float; 0 = brim, -maxBed*U = empty floor of the deepest square)."""
    band, rem = pond_surface(h, dl)
    if band == 0:
        return 0.0
    return -band * U + rem / float(h[band])


def pond_square_water(bed, h, dl):
    """Water (dL) one pond square of `bed` notches stands in, from the exact surface (a float: the picture's read)."""
    if bed <= 0:
        return 0.0
    s = pond_surface_height(h, dl)
    return max(0.0, min(bed * U, bed * U + s))


def metres(dl_height):
    return dl_height * M_PER_UNIT


# ───────────────────────────── the solve: fill and spill over bands ─────────────────────────────

class Node(object):
    """A square (kind 'c': D notches) or a pond (kind 'p': histogram H). key orders ties (cells by index, ponds after)."""
    __slots__ = ("kind", "key", "D", "H", "S", "water")

    def __init__(self, kind, key, water, D=0, H=None):
        self.kind, self.key, self.water, self.D = kind, key, water, D
        self.H = H
        self.S = suffix(H) if H is not None else None

    def max_band(self):
        return self.D if self.kind == "c" else len(self.H) - 1

    def weight(self, band):
        if self.kind == "c":
            return 1 if band <= self.D else 0
        return self.H[band] if band < len(self.H) else 0

    def cap_below(self, band):
        """Capacity (dL) of this node's bands >= band (band and everything deeper)."""
        if self.kind == "c":
            return max(0, self.D - band + 1) * U
        return U * (self.S[band] if band < len(self.S) else 0)


def solve(nodes, edges):
    """nodes: list of Node sorted by key; edges: {i: [(j, cap), ...]} symmetric, cap = deepest band the link reaches.
    Returns the new water per node (same order). Conserves exactly (asserted)."""
    n = len(nodes)
    if n == 0:
        return []
    max_band = max(nd.max_band() for nd in nodes)
    pieces = []          # [band, nodes(list of node idx, key order), children(list), water, cap]
    piece_at = {}        # (band, node) -> piece id
    for band in range(1, max_band + 1):
        for i in range(n):
            if nodes[i].weight(band) == 0 or (band, i) in piece_at:
                continue
            k = len(pieces)
            members = [i]
            piece_at[(band, i)] = k
            j = 0
            while j < len(members):
                a = members[j]
                j += 1
                for b, cap in edges.get(a, ()):
                    if cap >= band and nodes[b].weight(band) > 0 and (band, b) not in piece_at:
                        piece_at[(band, b)] = k
                        members.append(b)
            members.sort()
            pieces.append([band, members, [], 0, 0])
            if band > 1:
                pieces[piece_at[(band - 1, i)]][2].append(k)
    for p in pieces:
        band = p[0]
        p[3] = sum(min(nodes[i].water, nodes[i].cap_below(band)) for i in p[1])
        p[4] = sum(nodes[i].cap_below(band) for i in p[1])
    new = [0] * n

    def assign(k, amount):
        band, members, children, _, _ = pieces[k]
        free = amount - sum(pieces[ch][3] for ch in children)
        for ch in children:
            give = max(0, min(free, pieces[ch][4] - pieces[ch][3]))
            free -= give
            assign(ch, pieces[ch][3] + give)
        if free > 0:
            wt = sum(nodes[i].weight(band) for i in members)
            shares = [free * nodes[i].weight(band) // wt for i in members]
            left = free - sum(shares)
            for t, i in enumerate(members):
                extra = 1 if t < left else 0
                new[i] = nodes[i].cap_below(band + 1) + shares[t] + extra

    for k, p in enumerate(pieces):
        if p[0] == 1:
            assign(k, p[3])
    if sum(new) != sum(nd.water for nd in nodes):
        raise AssertionError("solve did not conserve: %d -> %d" % (sum(nd.water for nd in nodes), sum(new)))
    return new


# ───────────────────────────── the exact pulse over a PulseOracle ─────────────────────────────

def _fluid(o, c):
    return o.fluid.get(c, WATER)


def panel_seals_step(p_from, p_to, d):
    """RM_PitTrapMath.PanelSealsStep (RIMMANDRAKE_SEAL_SLUICE_AT_ITS_PANEL_NOT_ITS_SQUARE): a shut sluice seals the one edge its
    panel stands on. p_from / p_to: the panel directions (0 N, 1 E, 2 S, 3 W; -1 none) of the two squares of a step in
    direction d (CARDINAL's index). The gate square is an ordinary square of the body behind its panel."""
    return (p_from >= 0 and p_from == d) or (p_to >= 0 and p_to == (d + 2) % 4)


def _panel(o, c):
    """o.sealed: {square: panel direction} of the shut sluices (the kernel's sealPanel); -1 for every other square."""
    s = getattr(o, "sealed", None)
    if not s:
        return -1
    if not isinstance(s, dict):
        raise TypeError("o.sealed is {square: panel direction}: a shut sluice seals its panel edge, not its square")
    return s.get(c, -1)


def _step_sealed(o, c, d):
    """RM_FlowKernel.StepSealed: the step from c in direction d crosses a shut sluice's panel."""
    dx, dz = CARDINAL[d]
    return panel_seals_step(_panel(o, c), _panel(o, (c[0] + dx, c[1] + dz)), d)


def _sink_sealed(o, c):
    """RM_FlowKernel.SinkSealed: a sink square whose shut sluice's panel faces off the map."""
    p = _panel(o, c)
    if p < 0:
        return False
    dx, dz = CARDINAL[p]
    return not o.inb((c[0] + dx, c[1] + dz))


def _limitless(o, src):
    """RM_ILevelWorld.LevelBodyOf == -1: a limitless body, or the budget off (a limited body that is never debited)."""
    return o.bodies[o.src[src]]["limitless"] or not o.budget


def pond_key(o, bid):
    """The pond's tie-break key, as the kernel's (its body id). A harness that names its bodies ("W2", the live
    validation_v2 site) carries the live id in bodies[name]["id"]; an int name is the id itself."""
    if isinstance(bid, int):
        return bid
    return int(o.bodies[bid].get("id") or 0)


def pond_dl(o, bid):
    b = o.bodies[bid]
    if "dl" not in b:
        b["dl"] = int(round(b.get("stock", 0.0) * U))
    return b["dl"]


def pond_hist(o, bid):
    beds = [o.beds.get(c, 4) for c, i in sorted(o.src.items(), key=lambda kv: o.idx(kv[0]))
            if i == bid and not o.exc(c)]
    return histogram(beds)


def exact_rain(o):
    if not o.rain_on or not any(o.exc(c) for c in o.D) or o.rain_rate <= 0.01:
        return
    o.rain_acc += o.rain_rate * o.rain_per
    levels = 0
    while o.rain_acc >= 1 and levels < 4:
        o.rain_acc -= 1
        levels += 1
    for c in sorted(o.D, key=o.idx):
        if levels and o.exc(c) and o.W[c] < o.D[c] * U and c not in o.roofed:
            o.W[c] += min(o.D[c] * U - o.W[c], levels * U)


def exact_pulse(o):
    """RM_FlowKernel.Pulse with levelExactEnabled: see the module docstring."""
    o.pulse_n += 1
    exact_rain(o)
    if getattr(o, "film", None) is not None:
        film_pass(o, o.film)
    seen = set()
    for seed in sorted(o.D, key=lambda c: (c[1], c[0])):
        if seed in seen or not o.exc(seed):
            continue
        comp, queue, comp_src = [], [seed], set()
        seen.add(seed)
        while queue:
            c = queue.pop(0)
            comp.append(c)
            if o.is_source(c):
                continue
            for dx, dz in CARDINAL:
                n = (c[0] + dx, c[1] + dz)
                if not o.inb(n):
                    continue
                if o.exc(n):
                    if n not in seen:
                        seen.add(n)
                        queue.append(n)
                elif o.is_source(n) and n not in comp_src:
                    comp_src.add(n)
                    queue.append(n)
        _exact_component(o, comp)
    for c in [c for c in o.fluid if o.W.get(c, 0) == 0]:
        del o.fluid[c]
    for c in o.D:
        o.F[c] = o.W[c] // U


def _exact_component(o, comp):
    compset = set(comp)
    dug = sorted((c for c in comp if o.exc(c)), key=o.idx)
    before = sum(o.W[c] for c in dug)
    drained = 0
    if o.sink_band is not None:
        for c in dug:
            if o.is_sink(c) and not _sink_sealed(o, c):
                take = min(o.W[c], o.per * U)
                o.W[c] -= take
                drained += take
        o.drained += drained
    # FLOWWORKS_CHANNEL_OSCILLATION_1's sinkHops: BFS from every sink square through dug, unsealed squares. A domain that
    # reaches a sink lays its remainder dL nearest the sink first, so a draining run empties to the last dL.
    hops = {}
    if o.sink_band is not None:
        frontier = [c for c in dug if o.is_sink(c) and not _sink_sealed(o, c)]
        for c in frontier:
            hops[c] = 0
        i = 0
        while i < len(frontier):
            c = frontier[i]
            i += 1
            for d, (dx, dz) in enumerate(CARDINAL):
                n = (c[0] + dx, c[1] + dz)
                if n in compset and o.exc(n) and not _step_sealed(o, c, d) and n not in hops:
                    hops[n] = hops[c] + 1
                    frontier.append(n)
    pond_before = {}
    credit = [0]
    assigned = set()
    for c in dug:
        if c in assigned:
            continue
        if o.W[c] > 0:
            fl = _fluid(o, c)
        else:
            fl = None
            for d, (dx, dz) in enumerate(CARDINAL):
                n = (c[0] + dx, c[1] + dz)
                if n in compset and o.is_source(n) and not _step_sealed(o, c, d):
                    fl = WATER          # the oracle's sources are water (DonorFluid)
                    break
            if fl is None:
                continue
        if o.viscosity and not _moves(o, fl):
            continue
        _domain(o, c, fl, compset, assigned, pond_before, credit, hops)
    after = sum(o.W[c] for c in dug)
    pond_change = sum(pond_dl(o, b) - v for b, v in pond_before.items())
    imbalance = after - before + drained + pond_change - credit[0]
    if imbalance != 0:
        raise AssertionError("component ledger off by %d dL" % imbalance)
    o.credited += credit[0]


def _moves(o, fl):
    from validation_v2 import fluid_moves
    return fluid_moves(o.pulse_n, fl)


def _domain(o, seed, fl, compset, assigned, pond_before, credit, hops):
    cells, ponds = [], []          # cells in discovery order; ponds by body id
    in_dom = set()
    pond_set = set()
    limitless_mouths = set()
    mouth_edges = {}               # (cell, bid) -> deepest band the link reaches
    queue = []

    def add_cell(c):
        if c in in_dom or c in assigned:
            return
        in_dom.add(c)
        cells.append(c)
        queue.append(("c", c))

    def touch_source(cell, s, d):
        # d: the step's direction from cell to the source square s (a shut sluice's panel on that edge keeps them apart)
        if s not in compset or not o.is_source(s) or _step_sealed(o, cell, d):
            return
        if WATER != fl:
            return
        if _limitless(o, s):
            limitless_mouths.add(cell)
            return
        bid = o.src[s]
        cap = min(o.D[cell], o.beds.get(s, 4))
        key = (cell, bid)
        if cap > mouth_edges.get(key, 0):
            mouth_edges[key] = cap
        if bid not in pond_set:
            pond_set.add(bid)
            ponds.append(bid)
            queue.append(("p", bid))

    add_cell(seed)
    while queue:
        kind, x = queue.pop(0)
        if kind == "c":
            c = x
            wet = o.W[c] > 0
            for d, (dx, dz) in enumerate(CARDINAL):
                n = (c[0] + dx, c[1] + dz)
                if n not in compset:
                    continue
                if o.exc(n):
                    if _step_sealed(o, c, d) or n in in_dom or n in assigned:
                        continue
                    if o.W[n] > 0:
                        if _fluid(o, n) == fl:
                            add_cell(n)
                    elif wet:
                        add_cell(n)          # the dry rim (the oracle can always claim)
                else:
                    touch_source(c, n, d)
        else:
            bid = x
            for s in sorted((s for s in compset if s in o.src and o.src[s] == bid and o.is_source(s)), key=o.idx):
                for d, (dx, dz) in enumerate(CARDINAL):
                    n = (s[0] + dx, s[1] + dz)
                    if n not in compset or not o.exc(n) or _step_sealed(o, s, d) or n in assigned:
                        continue
                    if o.W[n] > 0 and _fluid(o, n) != fl:
                        continue
                    add_cell(n)
                    touch_source(n, s, (d + 2) % 4)
    # a dry cell is a member only as the rim of a wet one or as a mouth; a dry cell reached as a pond mouth may pull in
    # wet cells (handled above by queueing it); a dry cell reached from another dry cell never is (no "elif wet")
    for c in cells:
        assigned.add(c)
    drains = any(c in hops for c in cells)
    far = 1 << 20
    order = sorted(cells, key=lambda c: ((hops.get(c, far) if drains else 0), o.idx(c)))
    _solve_domain(o, order, sorted(ponds, key=lambda b: (pond_key(o, b), str(b))), limitless_mouths, mouth_edges, fl,
                  pond_before, credit)


def _cell_edges(o, cells, index):
    edges = {}
    for c in cells:
        i = index[c]
        for d, (dx, dz) in enumerate(CARDINAL):
            n = (c[0] + dx, c[1] + dz)
            j = index.get(n)
            if j is not None and not _step_sealed(o, c, d):
                edges.setdefault(i, []).append((j, min(o.D[c], o.D[n])))
    return edges


def _solve_domain(o, cells, ponds, limitless_mouths, mouth_edges, fl, pond_before, credit):
    N = o.w * o.h
    nodes = [Node("c", k, o.W[c], D=o.D[c]) for k, c in enumerate(cells)]   # node order = key order
    index = {c: i for i, c in enumerate(cells)}
    hist, excess = {}, {}
    for bid in ponds:
        h = hist[bid] = pond_hist(o, bid)
        dl = pond_dl(o, bid)
        pond_before.setdefault(bid, dl)
        cap = pond_capacity(h)
        w = min(max(dl, 0), cap)
        excess[bid] = dl - w
        nodes.append(Node("p", N + pond_key(o, bid), w, H=h))
    old = [nd.water for nd in nodes]
    edges = _cell_edges(o, cells, index)
    pond_index = {bid: len(cells) + k for k, bid in enumerate(ponds)}
    mouths = {}
    for (c, bid), cap in sorted(mouth_edges.items(), key=lambda kv: (o.idx(kv[0][0]), kv[0][1])):
        i, j = index[c], pond_index[bid]
        edges.setdefault(i, []).append((j, cap))
        edges.setdefault(j, []).append((i, cap))
        mouths.setdefault(bid, set()).add(c)
    has_lim = bool(limitless_mouths)
    if has_lim:
        target = [nd.cap_below(1) for nd in nodes]
    else:
        target = solve(nodes, edges)
    delta = [target[i] - old[i] for i in range(len(nodes))]
    per_u = o.per * U
    lim_total = -sum(delta) if has_lim else 0          # what the limitless source pays toward its target
    # one_still_surface: a pond exchanges whenever its solve moves it at all (RM_FlowKernel.ExactSolveDomain). A dead band
    # of one dL per node once left a small pond up to len(nodes) dL short of its solve forever.
    exchange = has_lim or any(delta[pond_index[b]] != 0 for b in ponds)
    new = list(old)
    if exchange:
        num, den = 1, 1                                # lambda = num / den
        cands = []
        for b in ponds:
            d = abs(delta[pond_index[b]])
            limit = per_u * len(mouths.get(b, ()))
            if d > limit:
                cands.append((limit, d))
        if has_lim and abs(lim_total) > per_u * len(limitless_mouths):
            cands.append((per_u * len(limitless_mouths), abs(lim_total)))
        for a, b in cands:
            if a * den < num * b:
                num, den = a, b
        if num == den:
            new = list(target)
        else:
            new = [old[i] + trunc_div(delta[i] * num, den) for i in range(len(nodes))]
            if not has_lim:
                r = sum(new) - sum(old)
                guard = 0
                while r != 0 and guard < 4 * len(nodes) + 4:
                    guard += 1
                    for i in range(len(cells)):
                        if r == 0:
                            break
                        lo, hi = min(old[i], target[i]), max(old[i], target[i])
                        if r > 0 and new[i] > lo:
                            new[i] -= 1
                            r -= 1
                        elif r < 0 and new[i] < hi:
                            new[i] += 1
                            r += 1
                if r != 0:
                    return                              # cannot happen; never write a step that would not conserve
    if has_lim:
        credit[0] += sum(new) - sum(old)
    # the canal squares, re-solved on their own (the ponds keep what the exchange gave them)
    cnodes = [Node("c", nodes[i].key, new[i], D=nodes[i].D) for i in range(len(cells))]
    cnew = solve(cnodes, _cell_edges(o, cells, index))
    for i, c in enumerate(cells):
        if cnew[i] > 0 and o.W[c] == 0:
            if fl == WATER:
                o.fluid.pop(c, None)
            else:
                o.fluid[c] = fl
        o.W[c] = cnew[i]
    for bid in ponds:
        o.bodies[bid]["dl"] = new[pond_index[bid]] + excess[bid]
        o.bodies[bid]["stock"] = o.bodies[bid]["dl"] / float(U)


# ───────────────────────────── the per-body surface-gap diagnostic ─────────────────────────────

def surface_gaps(cells, ponds=None, limitless=(), sealed=None, src_fluid=None):
    """cells: {(x, z): (D, W, fluid)} for dug squares; ponds: {bid: (H, dl, {source square: bed})}; limitless: source
    squares of limitless bodies. A body is a 4-way run of wet squares of one fluid plus every limitless source a wet
    square of it touches and every pond JOINED to it below the surface: through a square's link to a pond shore square
    of bed b, which reaches min(D, b) notches down, so the pond joins only when its surface or the square's stands above
    that link's floor (a pond drawn down below a shallow shore is a separate body). Runs joined to the SAME pond are one
    body (SURFACEGAP_MERGE_ARMS_THROUGH_POND: two arms of one pond, one above and one below it, are one gap, not two
    half-gaps), transitively through chains of runs and ponds. As the solve (_domain; RM_FlowKernel.ExactTouchSource) a body
    never crosses a shut sluice's panel edge (`sealed`: {square: panel direction}, panel_seals_step), and a run joins a source only when their
    fluids are compatible (src_fluid: {source square: fluid}; None on either side is compatible). `cells` is the whole
    domain: a run never leaves it (SURFACEGAP_PARITY_FIX_TIES_ARE_UNSORTED). Returns [(gap_m, n_squares, min_surface_m, max_surface_m)] per body, largest gap first:
    the instrument RM_NorthstarProofs.ProofLevelSurface reports live and level_surface_bar.py judges (< 1 cm)."""
    ponds = ponds or {}
    pond_of = {}
    for bid, (_, _, srcs) in ponds.items():
        for s in srcs:
            pond_of[s] = bid
    psurf = {bid: pond_surface_height(h, dl) for bid, (h, dl, _) in ponds.items()}
    lim = set(limitless)
    sealed = sealed or {}
    if not isinstance(sealed, dict):
        raise TypeError("sealed is {square: panel direction}: a shut sluice seals its panel edge, not its square")
    src_fluid = src_fluid or {}

    def step_sealed(a, d):
        dx, dz = CARDINAL[d]
        return panel_seals_step(sealed.get(a, -1), sealed.get((a[0] + dx, a[1] + dz), -1), d)

    def joins(fl, s):
        sf = src_fluid.get(s)
        return fl is None or sf is None or sf == fl
    seen, runs = set(), []
    for c in sorted(cells, key=lambda c: (c[1], c[0])):
        D, W, fl = cells[c]
        if c in seen or W <= 0:
            continue
        run, i = [c], 0
        seen.add(c)
        surfs, touched, lim_hit = [], set(), False
        while i < len(run):
            a = run[i]
            i += 1
            sa = cells[a][1] - cells[a][0] * U
            surfs.append(sa)
            for d, (dx, dz) in enumerate(CARDINAL):
                n = (a[0] + dx, a[1] + dz)
                if n in cells:
                    if n not in seen and cells[n][1] > 0 and cells[n][2] == fl and not step_sealed(a, d):
                        seen.add(n)
                        run.append(n)
                elif step_sealed(a, d) or not joins(fl, n):
                    continue
                elif n in pond_of:
                    bid = pond_of[n]
                    link = -min(cells[a][0], ponds[bid][2][n]) * U
                    if max(sa, psurf[bid]) > link:
                        touched.add(bid)
                elif n in lim:
                    lim_hit = True
        for bid in sorted(touched):
            surfs.append(psurf[bid])
        if lim_hit:
            surfs.append(0.0)
        runs.append([min(surfs), max(surfs), len(run), touched])
    # one body per set of runs joined through shared ponds (union-find; the root is the earliest run)
    parent = list(range(len(runs)))

    def root(r):
        while parent[r] != r:
            parent[r] = parent[parent[r]]
            r = parent[r]
        return r

    first_of_pond = {}
    for r, (_, _, _, touched) in enumerate(runs):
        for bid in touched:
            if bid in first_of_pond:
                a, b = root(first_of_pond[bid]), root(r)
                if a != b:
                    parent[max(a, b)] = min(a, b)
            else:
                first_of_pond[bid] = r
    bodies = {}
    for r, (lo, hi, n, _) in enumerate(runs):
        b = bodies.setdefault(root(r), [lo, hi, 0])
        b[0], b[1], b[2] = min(b[0], lo), max(b[1], hi), b[2] + n
    out = [((hi - lo) * M_PER_UNIT, n, lo * M_PER_UNIT, hi * M_PER_UNIT)
           for _, (lo, hi, n) in sorted(bodies.items())]
    out.sort(key=lambda t: -t[0])
    return out


def oracle_gaps(o):
    """surface_gaps over a PulseOracle in exact mode: its shut sluices (o.sealed) and its sources, all water (DonorFluid)."""
    cells = {c: (o.D[c], o.W[c], _fluid(o, c)) for c in o.D if o.exc(c)}
    ponds, lim, src_fluid = {}, [], {}
    for bid, b in o.bodies.items():
        srcs = [s for s, i in o.src.items() if i == bid and o.is_source(s)]
        src_fluid.update((s, WATER) for s in srcs)
        if b["limitless"] or not o.budget:
            lim += srcs
        else:
            ponds[bid] = (pond_hist(o, bid), pond_dl(o, bid), {s: o.beds.get(s, 4) for s in srcs})
    return surface_gaps(cells, ponds, lim, getattr(o, "sealed", None) or {}, src_fluid)


# ───────────── pours and fill-ins in decilitres (PUMP_CANAL_FEED / HOSE_LEFTOVER / CANAL_FILLIN fixes) ─────────────
# The reference for RM_LevelPour (Source/RM_LevelPour.cs) and the excavation's pour / fill-in: a pour lands on its square,
# then spreads breadth-first (N E S W) over the dug squares it joins, each up to its room; a fill-in keeps what fits under
# the raised brim, displaces the rest over the canal (the filled square only conducts), then into the ponds the walk
# touched (nearest first, up to capacity); what is left is the disclosed overflow. Diffed against the C# by
# selftest_flowworks_kernel_oracle.py, mode "exactops".

POUR_WALK_CAP = 1024


def _room(o, c):
    if not o.exc(c):
        return 0
    return max(0, o.D[c] * U - o.W.get(c, 0))


def spread(o, start, dl, credit_start, enter, is_source, room, cap, step_sealed=None):
    """-> (placed, [(cell, dl)], [pond cells in walk order]). step_sealed(c, d): the step crosses a shut sluice's panel."""
    if dl <= 0:
        return 0, [], []
    remaining, credits, ponds = dl, [], []
    seen, queue, walked = {start}, [start], 0
    while queue and remaining > 0 and walked < cap:
        c = queue.pop(0)
        walked += 1
        if c != start or credit_start:
            if c != start and is_source is not None and is_source(c):
                ponds.append(c)
                continue
            r = room(c)
            if r > 0:
                take = min(r, remaining)
                credits.append((c, take))
                remaining -= take
        for d, (dx, dz) in enumerate(CARDINAL):
            n = (c[0] + dx, c[1] + dz)
            if not o.inb(n) or n in seen or (step_sealed is not None and step_sealed(c, d)):
                continue
            if enter(n):
                seen.add(n)
                queue.append(n)
    return dl - remaining, credits, ponds


def _credit(o, credits):
    for c, v in credits:
        o.W[c] = o.W.get(c, 0) + v
        o.F[c] = o.W[c] // U
        o.fluid.setdefault(c, WATER)


def pour(o, c, dl):
    """Pour up to dl at dug square c; returns the dL placed."""
    if not o.exc(c) or dl <= 0:
        return 0
    placed, credits, _ = spread(o, c, dl, True, lambda n: o.exc(n), None,
                                lambda n: _room(o, n), POUR_WALK_CAP, lambda a, d: _step_sealed(o, a, d))
    _credit(o, credits)
    return placed


def _natural(o, c):
    return c in o.src and not o.exc(c)


def fill_in(o, c):
    """Raise c one notch; returns the dL destroyed (nowhere to go)."""
    if not o.exc(c):
        return 0
    d = o.D[c]
    nd = d - 1
    water = min(o.W.get(c, 0), d * U)
    kept = 0 if nd <= 0 else min(water, nd * U)
    displaced = water - kept
    o.D[c] = nd
    o.W[c] = kept
    o.F[c] = kept // U
    if kept == 0:
        o.fluid.pop(c, None)
    if displaced <= 0:
        return 0
    placed, credits, ponds = spread(o, c, displaced, False,
                                    lambda n: o.exc(n) or _natural(o, n),
                                    lambda n: _natural(o, n), lambda n: _room(o, n), o.w * o.h,
                                    lambda a, d: _step_sealed(o, a, d))
    _credit(o, credits)
    remaining = displaced - placed
    for s in ponds:
        if remaining <= 0:
            break
        bid = o.src[s]
        b = o.bodies[bid]
        if b["limitless"]:
            remaining = 0
            break
        cap = U * sum(o.beds.get(x, 4) for x, i in o.src.items() if i == bid and not o.exc(x))
        take = max(0, min(remaining, cap - pond_dl(o, bid)))
        b["dl"] = pond_dl(o, bid) + take
        remaining -= take
    return remaining


# ============================================================================================ the film (sheet) pass
# RIMMANDRAKE_TEACH_PULSE_ORACLE_THE_SHEET_PASS. In the game, each pulse runs RM_MapComponent_Sheet.EnginePulse BEFORE the
# channel solve (RM_MapComponent_Excavation.DoPulse, after the rain): FilmPass wets the ground round every wet canal with
# ONE thin film and debits the canal what the ground took (RM_FilmMath.Wet), then the sheet kernel's Losses soak, drink and
# dry every wet square (RM_SheetMath.Losses). A canal beside soaking ground therefore ends each pulse lower than the pure
# level-water solve says (Steve2 2026-12-14, P2 of prove_flowworks_pulse.py: [2803,2803] and [2101,2101,2101] against
# [3334,3333] and [2500,2500,2500]). This is the port of that pass, same integer arithmetic, same order.
#
# PORTED: the reach (RM_FilmMath.ReachFor / Reach: none when empty or the water stands more than one notch below the
# ground; 2 squares at half full or more, else 1; 4-way steps over film ground only; each square paid by the canal with
# the most reach left there, ties to the lower canal cell); the top-up to TargetDl in ascending cell order, rain first on
# an unroofed square when the oracle rains, then the paying canal (TryTakeDl: at most what that square holds); and the
# losses, soak then drink then dry, each with its own milli-dL remainder, a dried square forgetting all three
# (RM_SheetMath.Losses, Compact).
# NOT PORTED (a scene that brings one in needs it first): temperature (a frozen canal wets nothing; ice tiers), liquids
# other than water (the oracle's canals are water, or dampen nothing), MaxWetCells, a film square dug or flooded later
# (HandOverTakenCells), film water deep enough to flow (TargetDl is below retention by construction, so it never does),
# and pocket rain (rainPocketApproxEnabled lands canal rain inside the solve, after the film reads the canal).

_TICKS_PER_DAY = 60000          # GenDate.TicksPerDay
_TICKS_PER_HOUR = 2500          # GenDate.TicksPerHour (RM_FilmMath.TicksPerHour)


def _cs_const(path, name, default):
    """A float/int initialiser `name = <number>` from a C# source beside this module's Source folder, or default."""
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Source", path)
    try:
        with open(src, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return default
    m = re.search(r"\b%s\s*=\s*([0-9.]+)f?\s*[;,]" % re.escape(name), text)
    return float(m.group(1)) if m else default


DL_PER_CM = U // _volume_const("CentimetresPerNotch", 50)            # RM_SheetMath.DlPerCm (200)
SHEET_DOWN_DL = 2 * DL_PER_CM                                         # RM_SheetMath.Params.SheetDownDl
FULL_REACH = int(_cs_const("RM_FilmMath.cs", "FullReachSquares", 2))  # RM_FilmMath.FullReachSquares
MAX_DRY_WALL_DL = U                                                   # RM_FilmMath.MaxDryWallDl: one notch
RETENTION_CM = _cs_const("Sheet/RM_SheetSettings.cs", "retentionCm", 1.0)
SOAK_SOIL_CM = _cs_const("Sheet/RM_SheetSettings.cs", "soakCmPerDaySoil", 2.0)
PULSE_TICKS = int(_cs_const("RimMandrakeFlowWorksMod.cs", "pulseIntervalTicks", 250.0))


def _f32(v):
    return struct.unpack("f", struct.pack("f", v))[0]


def soak_milli_per_pulse(cm_per_day, pulse_ticks=PULSE_TICKS):
    """World.SoakMilliDl as ClassifyCell writes it: Mathf.RoundToInt(soakCm * DlPerCm * 1000f / pulsesPerDay), in float32,
    half to even (Mathf.RoundToInt is Math.Round)."""
    ppd = _f32(_TICKS_PER_DAY / _f32(pulse_ticks))
    return int(round(_f32(_f32(_f32(_f32(cm_per_day) * DL_PER_CM) * 1000.0) / ppd)))


def retention_dl(cm=RETENTION_CM):
    """RM_MapComponent_Sheet.RetentionFromSettings: Math.Max(1, Mathf.RoundToInt(retentionCm * DlPerCm))."""
    return max(1, int(round(_f32(_f32(cm) * DL_PER_CM))))


def target_dl(retention):
    """RM_FilmMath.TargetDl: just below the held moisture and below SheetDownDl, so the film never flows or stands."""
    return max(1, min(retention, SHEET_DOWN_DL) - 1)


def reach_for(water_dl, cap_dl, frozen=False):
    """RM_FilmMath.ReachFor."""
    if frozen or water_dl <= 0 or cap_dl <= 0 or cap_dl - water_dl > MAX_DRY_WALL_DL:
        return 0
    return FULL_REACH if water_dl * 2 >= cap_dl else 1


def _rate(v, c):
    if callable(v):
        return int(v(c))
    if isinstance(v, dict):
        return int(v.get(c, 0))
    return int(v)


class FilmGround(object):
    """The ground round the canals, as the sheet kernel sees it, and the film on it.

    soak_milli / evap_milli / drink_milli: milli-dL a pulse a wet square loses to the ground, the air and a living plant
    (World.SoakMilliDl, EvapMilliDl, DrinkMilliDl): one number for every square, a {cell: n} dict (absent = 0), or a
    function of the cell. A square holds a film only where it soaks (RM_FilmMath.Holds: soak > 0) and is not dug, a pond
    or natural water (those are the engine's: Kind.Receiver / Sink). The default soak is the shipped soil rate at the
    shipped pulse (2 cm a day, 250 ticks: 1,667). retention_dl: the held moisture (RM_SheetSettings.retentionCm).
    rain_pulse_ticks: the pulse length that RM_FilmMath.RainDlPerPulse reads when the oracle rains."""

    def __init__(self, soak_milli=None, evap_milli=0, drink_milli=0, retention=None, rain_pulse_ticks=PULSE_TICKS):
        self.soak_milli = soak_milli_per_pulse(SOAK_SOIL_CM) if soak_milli is None else soak_milli
        self.evap_milli, self.drink_milli = evap_milli, drink_milli
        self.target = target_dl(retention_dl() if retention is None else retention)
        self.rain_pulse_ticks = rain_pulse_ticks
        self.dl = {}                                   # cell -> film dL (> 0)
        self.soak_rem, self.drink_rem, self.evap_rem = {}, {}, {}
        self.taken = self.rained = 0                   # dL the canals paid in; dL rain gave the film
        self.soaked = self.drunk = self.evaporated = 0  # the exits

    def holds(self, o, c):
        return o.inb(c) and not o.exc(c) and c not in o.src and _rate(self.soak_milli, c) > 0


def _cs_round(v):
    """C# Math.Round(double): half to even (Python's round)."""
    return int(round(v))


def film_rain_dl(rain_rate, pulse_ticks):
    """RM_FilmMath.RainDlPerPulse."""
    if rain_rate <= 0 or pulse_ticks <= 0:
        return 0
    return _cs_round(_f32(_f32(_f32(_f32(rain_rate) * 4) * (DL_PER_CM // 10)) * pulse_ticks) / float(_TICKS_PER_HOUR))


def film_reach(o, film):
    """RM_FilmMath.Reach over the wet water canals: [(cell, paying canal, steps)] ascending by cell index."""
    canals = sorted((c for c in o.D if o.exc(c) and o.W.get(c, 0) > 0 and o.fluid.get(c, WATER) == WATER), key=o.idx)
    best, rem = {}, {}
    for k in canals:
        reach = reach_for(o.W[k], o.D[k] * U)
        if reach <= 0:
            continue
        dist = {k: 0}
        queue = [k]
        i = 0
        while i < len(queue):
            c = queue[i]
            i += 1
            d = dist[c]
            if d >= reach:
                continue
            for dx, dz in CARDINAL:
                j = (c[0] + dx, c[1] + dz)
                if j in dist or not film.holds(o, j):
                    continue
                dist[j] = d + 1
                queue.append(j)
                left = reach - (d + 1)
                if j not in rem or left > rem[j]:
                    rem[j] = left
                    best[j] = (j, k, d + 1)
    return [best[c] for c in sorted(best, key=o.idx)]


def film_pass(o, film):
    """One pulse of FilmPass then the sheet kernel's Losses (RM_MapComponent_Sheet.EnginePulse), before the solve."""
    rain = film_rain_dl(o.rain_rate, film.rain_pulse_ticks) if o.rain_on else 0
    for c, k, _ in film_reach(o, film):
        lack = film.target - film.dl.get(c, 0)
        if lack <= 0:
            continue
        if rain > 0 and c not in o.roofed:
            took = min(lack, rain)
            film.dl[c] = film.dl.get(c, 0) + took
            film.rained += took
            lack -= took
        if lack <= 0:
            continue
        got = max(0, min(lack, o.W.get(k, 0)))      # TryTakeDl at the paying canal: at most what it holds
        if got <= 0:
            continue
        o.W[k] -= got
        film.taken += got
        film.dl[c] = film.dl.get(c, 0) + got
    for c in sorted(film.dl, key=o.idx):
        for rate, rem, exit_ in ((_rate(film.soak_milli, c), film.soak_rem, "soaked"),
                                 (_rate(film.drink_milli, c), film.drink_rem, "drunk"),
                                 (_rate(film.evap_milli, c), film.evap_rem, "evaporated")):
            if rate <= 0:
                continue
            acc = rem.get(c, 0) + rate
            take = min(acc // 1000, film.dl[c])
            rem[c] = acc % 1000
            if take > 0:
                film.dl[c] -= take
                setattr(film, exit_, getattr(film, exit_) + take)
        if film.dl[c] <= 0:                          # Compact: a dried square forgets its remainders
            del film.dl[c]
            for rem in (film.soak_rem, film.drink_rem, film.evap_rem):
                rem.pop(c, None)
