#!/usr/bin/env python3
"""The drawn shade as the caster's own projected footprint, solved offline before the C# (line
RIMMANDRAKE_DIRECT_SUN_THE_DRAWN_REAL_SHADE_IS_STAIR_STEPPED, his order of 9:48 AM PST 2026-12-15: "the bizarre
stair-step shade ... we've got to do better than this").

Why the old drawing stair-steps: the grid casts each caster cell as a ray of half-cell steps and keeps one whole cell per
step (RM_SunHeatMath.CastInto); the drawer stamped those cells (RM_SunHeatMath.DrawnLeeCells, then
RM_MountainShade.StampBandShadow, bilinear between cell centres). A picture made of cells can only be a staircase.

The geometry: a caster cell is a unit square standing `h` high. Under a sun along unit d (the way shadows fall) at
elevation E, its shadow on the ground is the square swept along d for L = h cot E: the Minkowski sum of the square and
the segment [0, L d], a hexagon (a rectangle when d lies on an axis). This is also the continuous limit of the old ray:
a cell lies in the swept square exactly when the ray from the caster's centre passes through the cell's open square
before L. So the grid is sampled from that shape at each cell centre (shade = the taper at the ray's entry into the
cell, as before), and the drawing is the same shape evaluated at every texel, merged by max (one even darkness where
two shades overlap), with a small blur for the soft edge.

Run: python3 design/concepts/DirectSun/version/evidence/drawn_shade_smooth.py [--out DIR]
Writes old and new pictures (14 px a cell; one close crop at 28 px a cell, the game's default zoom in the captures) and
prints the two readings of every caster at E 14, 35 and 60 and eight bearings. The C# twin of each function is in
src/RimMandrake/CreatureBehaviors/Source/RM_SunHeatMath.cs (CastInto, SweptEntry, StampSweptShade) and the check is
Program.cs case drawn_shade_edges_are_straight_and_cover_the_footprint.
"""
import argparse
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from drawn_shade_geometry import cast_into as old_cast_into, stamp as old_stamp  # noqa: E402

TIP = 0.6           # RM_MapComponent_ShadeGrid.ShadowTipShade
MAX_CAST = 16.0     # RM_MapComponent_ShadeGrid.MaxCastCells
TPC = 5             # texels a cell in the new layer (odd: the centre texel's centre is the cell's centre)
LAYER_ALPHA = 0.42  # RM_ShadeOverlayDrawers.CrownShadowAlpha


def taper(frac):
    v = 1.0 if frac <= 0.75 else 1.0 - (1.0 - TIP) * ((frac - 0.75) / 0.25)
    return max(0.0, min(1.0, v))


def swept_entry(qx, qz, dx, dz, length, half=0.5):
    """The ray t*d (t >= 0) against the open square of half side `half` centred at q: -> t of entry, or None when the
    ray misses the open square or enters it after `length`. (RM_SunHeatMath.SweptEntry.)"""
    lo, hi = 0.0, math.inf
    for q, d in ((qx, dx), (qz, dz)):
        if abs(d) < 1e-6:
            if abs(q) >= half:
                return None
            continue
        a, b = (q - half) / d, (q + half) / d
        if a > b:
            a, b = b, a
        lo, hi = max(lo, a), min(hi, b)
    if hi - lo <= 1e-5 or lo > length + 1e-5:
        return None
    return lo


def new_cast_into(grid, w, h, cx, cz, dx, dz, length, tip=TIP, depth=1.0):
    """The new RM_SunHeatMath.CastInto: every cell whose centre lies in the swept square, at the taper of the ray's
    entry; the caster's own cell is not written."""
    if depth <= 0 or length <= 0:
        return
    n = math.hypot(dx, dz)
    dx, dz = dx / n, dz / n
    r = int(math.ceil(length)) + 1
    for kz in range(-r, r + 1):
        for kx in range(-r, r + 1):
            if kx == 0 and kz == 0:
                continue
            x, z = cx + kx, cz + kz
            if x < 0 or z < 0 or x >= w or z >= h:
                continue
            t = swept_entry(kx, kz, dx, dz, length)
            if t is None:
                continue
            v = taper(t / length) * depth
            grid[z * w + x] = max(grid[z * w + x], v)


def new_stamp(alpha, w, h, casters, rects, roof, tpc=TPC):
    """The new drawing: each lee caster's swept square and each footprint rectangle, evaluated at every texel centre and
    merged by max, then softened by two passes of a [1, 2, 1] blur, roofed cells cleared. casters: (cx, cz, dx, dz,
    length, depth); rects: (minx, minz, maxx, maxz, depth). (RM_SunHeatMath.StampSweptShade.)"""
    tw, th = w * tpc, h * tpc
    hard = np.zeros((th, tw))
    for cx, cz, dx, dz, length, depth in casters:
        n = math.hypot(dx, dz)
        dx, dz = dx / n, dz / n
        x0 = min(0.0, length * dx) - 0.5
        x1 = max(0.0, length * dx) + 0.5
        z0 = min(0.0, length * dz) - 0.5
        z1 = max(0.0, length * dz) + 0.5
        tx0 = max(0, int(math.floor((cx + 0.5 + x0) * tpc)))
        tx1 = min(tw - 1, int(math.ceil((cx + 0.5 + x1) * tpc)))
        tz0 = max(0, int(math.floor((cz + 0.5 + z0) * tpc)))
        tz1 = min(th - 1, int(math.ceil((cz + 0.5 + z1) * tpc)))
        for tz in range(tz0, tz1 + 1):
            qz = (tz + 0.5) / tpc - (cz + 0.5)
            for tx in range(tx0, tx1 + 1):
                qx = (tx + 0.5) / tpc - (cx + 0.5)
                t = swept_entry(qx, qz, dx, dz, length)
                if t is None:
                    continue
                v = taper(t / length) * depth
                if v > hard[tz, tx]:
                    hard[tz, tx] = v
    for minx, minz, maxx, maxz, depth in rects:
        sl = hard[minz * tpc:(maxz + 1) * tpc, minx * tpc:(maxx + 1) * tpc]
        np.maximum(sl, depth, out=sl)
    soft = hard
    for _ in range(2):
        p = np.pad(soft, 1, mode="edge")
        soft = (p[1:-1, :-2] + 2 * p[1:-1, 1:-1] + p[1:-1, 2:]) / 4.0
        p = np.pad(soft, 1, mode="edge")
        soft = (p[:-2, 1:-1] + 2 * p[1:-1, 1:-1] + p[2:, 1:-1]) / 4.0
    if roof is not None:
        cellroof = np.kron(roof.reshape(h, w), np.ones((tpc, tpc))) > 0
        soft[cellroof] = 0.0
    np.maximum(alpha, soft, out=alpha)
    return alpha


# ---- casters of the scene (live_direct_sun_scenes.py scene_drawn_shade) ----

def scene(kind, e, bearing, w=34, h=34):
    """-> (grid cells new, grid cells old, lee casters, rects, footprint cells for outline, the exact projected shape as
    a function (qx, qz) -> bool in world cells, depth)."""
    b = math.radians(bearing)
    dx, dz = -math.sin(b), -math.cos(b)
    lph = math.cos(math.radians(e)) / math.sin(math.radians(e))
    cx, cz = w // 2, h // 2
    # centre the caster down-sun so the lee fits
    if kind in ("wall", "rock"):
        cells = [(cx, cz)]
        length = min(MAX_CAST, 1.0 * lph)
        depth = 1.0
    elif kind == "mast":
        cells = [(cx - 1, cz), (cx, cz), (cx + 1, cz)]
        length = max(1.0, min(MAX_CAST, 4.5 * lph))
        depth = 0.9
    elif kind == "tent":
        cells = [(cx + i, cz + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        length = 0.0
        depth = 0.9
    else:
        raise ValueError(kind)
    shift = (-length * dx / 2.0, -length * dz / 2.0)
    cells = [(int(round(x + shift[0])), int(round(z + shift[1]))) for x, z in cells]
    gnew = [0.0] * (w * h)
    gold = [0.0] * (w * h)
    lee, rects = [], []
    if kind == "tent":
        xs, zs = [c[0] for c in cells], [c[1] for c in cells]
        rects.append((min(xs), min(zs), max(xs), max(zs), depth))
        for x, z in cells:
            gnew[z * w + x] = gold[z * w + x] = depth
    else:
        for x, z in cells:
            new_cast_into(gnew, w, h, x, z, dx, dz, length, TIP, depth)
            old_cast_into(gold, w, h, x, z, dx, dz, length, TIP, depth)
            lee.append((x, z, dx, dz, length, depth))

    def inside(px, pz):
        for x, z in cells:
            if kind == "tent":
                if x <= px < x + 1 and z <= pz < z + 1:
                    return True
                continue
            if swept_entry(px - (x + 0.5), pz - (z + 0.5), dx, dz, length) is not None:
                return True
        return False
    return gnew, gold, lee, rects, cells, inside, depth, (dx, dz), length


def draw_old(gold, w, h):
    a, tw = old_stamp(gold, w, h, 3)
    return np.array(a).reshape(h * 3, w * 3), 3


def draw_new(lee, rects, w, h):
    a = np.zeros((h * TPC, w * TPC))
    new_stamp(a, w, h, lee, rects, None, TPC)
    return a, TPC


# ---- the check's two readings ----

def readings(alpha, tpc, inside, depth, w, h, occluded_cells):
    """-> (edge deviation in cells, |area share - 1|) of the drawn shade against the exact projected footprint. The
    drawn shape is where the layer reads at least half the caster's depth (sampled on a fine lattice by bilinear
    sampling, as the GPU does); the exact shape is the swept footprint. Edge deviation: the largest distance between a
    boundary point of one shape and the boundary of the other (Hausdorff, both ways). A staircase of whole cells stands
    up to about half a cell off a straight edge."""
    S = 10   # samples a cell
    xs = (np.arange(w * S) + 0.5) / S
    zs = (np.arange(h * S) + 0.5) / S
    # bilinear sample of the texel layer at each fine point (texel centres at (i + 0.5) / tpc)
    fx = xs * tpc - 0.5
    fz = zs * tpc - 0.5
    ix = np.clip(np.floor(fx).astype(int), 0, alpha.shape[1] - 2)
    iz = np.clip(np.floor(fz).astype(int), 0, alpha.shape[0] - 2)
    ax = np.clip(fx - ix, 0, 1)
    az = np.clip(fz - iz, 0, 1)
    A = alpha
    top = A[iz][:, ix] * (1 - ax) + A[iz][:, ix + 1] * ax
    bot = A[iz + 1][:, ix] * (1 - ax) + A[iz + 1][:, ix + 1] * ax
    samp = top * (1 - az)[:, None] + bot * az[:, None]
    drawn = samp >= 0.5 * depth                # half the caster's darkness (the shape is read with the tip taper off)
    exact = np.zeros_like(drawn)
    for j, pz in enumerate(zs):
        for i, px in enumerate(xs):
            exact[j, i] = inside(px, pz)
    for x, z in occluded_cells:
        drawn[z * S:(z + 1) * S, x * S:(x + 1) * S] = exact[z * S:(z + 1) * S, x * S:(x + 1) * S]
    area_ex = exact.sum()
    share = drawn.sum() / area_ex if area_ex else float("nan")

    def boundary(m):
        p = np.pad(m, 1)
        inner = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
        return np.argwhere(m & ~inner)
    bd, be = boundary(drawn), boundary(exact)
    if len(bd) == 0 or len(be) == 0:
        return float("inf"), abs(share - 1)
    def farthest(a, b):
        worst = 0.0
        for k in range(0, len(a), 512):
            d = ((a[k:k + 512, None, :] - b[None, :, :]) ** 2).sum(-1).min(1)
            worst = max(worst, float(d.max()))
        return math.sqrt(worst)
    return max(farthest(bd, be), farthest(be, bd)) / S, abs(share - 1)


# ---- pictures ----

SAND = np.array([196, 178, 140], float)


def picture(alpha, tpc, cells, w, h, ppc, kind):
    """The ground at `ppc` pixels a cell with the layer drawn over it as the game does (bilinear texture, shadow colour
    at LAYER_ALPHA times the layer), and the caster's footprint outlined."""
    from PIL import Image
    W, H = w * ppc, h * ppc
    xs = (np.arange(W) + 0.5) / ppc
    zs = (np.arange(H) + 0.5) / ppc
    fx = xs * tpc - 0.5
    fz = zs * tpc - 0.5
    ix = np.clip(np.floor(fx).astype(int), 0, alpha.shape[1] - 2)
    iz = np.clip(np.floor(fz).astype(int), 0, alpha.shape[0] - 2)
    ax = np.clip(fx - ix, 0, 1)
    az = np.clip(fz - iz, 0, 1)
    top = alpha[iz][:, ix] * (1 - ax) + alpha[iz][:, ix + 1] * ax
    bot = alpha[iz + 1][:, ix] * (1 - ax) + alpha[iz + 1][:, ix + 1] * ax
    a = (top * (1 - az)[:, None] + bot * az[:, None]) * LAYER_ALPHA
    shadow = np.array([0, 5, 8], float)
    img = SAND[None, None, :] * (1 - a[..., None]) + shadow[None, None, :] * a[..., None]
    col = {"wall": (90, 90, 95), "rock": (150, 120, 100), "mast": (60, 45, 70), "tent": (210, 190, 150)}[kind]
    for x, z in cells:
        if kind == "mast":
            img[z * ppc + ppc * 2 // 5:z * ppc + ppc * 3 // 5, x * ppc:(x + 1) * ppc] = col
        elif kind == "tent":
            img[z * ppc + 1:(z + 1) * ppc - 1, x * ppc + 1:(x + 1) * ppc - 1] = col
        else:
            img[z * ppc + 2:(z + 1) * ppc - 2, x * ppc + 2:(x + 1) * ppc - 2] = col
    img = img[::-1]   # z grows north: the top of the picture is north, as in the game
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def main(kinds=("wall", "rock", "mast", "tent")):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the pictures (default: no pictures)")
    args = ap.parse_args()
    if args.out:
        os.makedirs(args.out, exist_ok=True)
    elevations = (14, 35, 60)
    bearings = tuple(range(0, 360, 45)) + (20, 110)   # eight bearings and two off the 45-degree lattice
    worst = {"old": [0.0, 0.0], "new": [0.0, 0.0]}
    sheets = {}
    for kind in kinds:
        for e in elevations:
            for bearing in bearings:
                w = h = 26 if kind != "mast" or e != 14 else 40
                gnew, gold, lee, rects, cells, inside, depth, d, length = scene(kind, e, bearing, w, h)
                ao, to = draw_old(gold, w, h)
                an, tn = draw_new(lee, rects, w, h)
                # the shape is read with the tip taper off (TIP 1): the taper is a darkness, not an outline
                global TIP
                keep, TIP = TIP, 1.0
                _, sold, slee, srects, _, _, _, _, _ = scene(kind, e, bearing, w, h)
                # A tent shades its own footprint. Only lee casters hide cells under their sprites.
                occluded = set() if kind == "tent" else set(cells)
                ro = readings(draw_old(sold, w, h)[0], 3, inside, depth, w, h, occluded)
                rn = readings(draw_new(slee, srects, w, h)[0], TPC, inside, depth, w, h, occluded)
                TIP = keep
                # agreement at cell centres (new): a centre the drawing covers is a centre the grid shades
                disagree = 0
                for z in range(h):
                    for x in range(w):
                        if (x, z) in occluded:
                            continue
                        g = gnew[z * w + x]
                        a = an[z * TPC + TPC // 2, x * TPC + TPC // 2]
                        if (a < 0.5 * g) if g > 0 else (a >= 0.5 * depth):
                            disagree += 1
                for k, r in (("old", ro), ("new", rn)):
                    worst[k][0] = max(worst[k][0], r[0])
                    worst[k][1] = max(worst[k][1], r[1])
                print("%-4s E %2d b %3d L %5.2f  old edge %.2f area %+.0f%%   new edge %.2f area %+.0f%%  centres off %d"
                      % (kind, e, bearing, length, ro[0], 100 * ro[1], rn[0], 100 * rn[1], disagree))
                if args.out:
                    sheets.setdefault((kind, e), []).append((bearing, picture(ao, to, cells, w, h, 14, kind),
                                                             picture(an, tn, cells, w, h, 14, kind)))
                    if kind == "mast" and e == 35 and bearing == 45:
                        picture(ao, to, cells, w, h, 28, kind).save(os.path.join(args.out, "close_old_mast_E35_b45.png"))
                        picture(an, tn, cells, w, h, 28, kind).save(os.path.join(args.out, "close_new_mast_E35_b45.png"))
    print("worst old: edge %.2f cells, area off %.0f%%; worst new: edge %.2f cells, area off %.0f%%"
          % (worst["old"][0], 100 * worst["old"][1], worst["new"][0], 100 * worst["new"][1]))
    if args.out:
        from PIL import Image, ImageDraw
        for (kind, e), tiles in sheets.items():
            tw_, th_ = tiles[0][1].size
            sheet = Image.new("RGB", (len(tiles) * (tw_ + 4), 2 * (th_ + 4) + 16), (40, 40, 40))
            dr = ImageDraw.Draw(sheet)
            for i, (bearing, po, pn) in enumerate(tiles):
                sheet.paste(po, (i * (tw_ + 4), 16))
                sheet.paste(pn, (i * (tw_ + 4), th_ + 20))
                dr.text((i * (tw_ + 4) + 4, 2), "b %d (top old, bottom new)" % bearing, fill=(255, 255, 255))
            sheet.save(os.path.join(args.out, "sheet_%s_E%d.png" % (kind, e)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
