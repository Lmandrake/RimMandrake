#!/usr/bin/env python3
"""The rocks of the asteroids of the world map: ten solid shapes, computed, with a skin of drawn stone (asteroid_stone/).
Page: design/specs/2026-12-30-asteroid-line/look.md.

    python3 bake_asteroids.py [--out DIR] [--only 0,3]          about three minutes; needs numpy, scipy and Pillow

A rock is a height over each direction from its middle (0 to 1, 1 = its farthest point). The directions lie on a square by the octahedral map
(asteroidDir here = the same in RM_WorldAsteroid.frag.glsl), one square of CELL points for each rock, 5 by 2. Each square goes GUTTER points past its
own edge, so that a blurred reading never takes the neighbour.
  Shape.png   rgb = the way the ground faces, a = height from LOW to 1
  Ground.png  r = open sky (1) or hollow (0), g = dust, b = ore, a = grain (how light the stone is)
"""
import argparse
import multiprocessing
import os
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "1.7", "WorldAsteroids")
CELL, GUTTER, LOW, SUPER = 512, 8, 0.15, 2      # the same first three numbers as in RM_WorldAsteroid.frag.glsl
COLUMNS, ROWS = 5, 2


def asteroid_dir(u, v):
    """The direction of a place on the square, 0 to 1; a place past the edge gives the direction on the other side of the edge."""
    x, y = u * 2 - 1, v * 2 - 1
    ox, oy = np.abs(x) > 1, np.abs(y) > 1
    x, y = np.where(ox, np.sign(x) * 2 - x, x), np.where(oy, np.sign(y) * 2 - y, y)
    x, y = np.where(oy, -x, x), np.where(ox, -y, y)
    z = 1 - np.abs(x) - np.abs(y)
    fold = np.clip(-z, 0, None)
    d = np.stack([x - np.where(x >= 0, 1, -1) * fold, y - np.where(y >= 0, 1, -1) * fold, z], -1)
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


def asteroid_uv(d):
    p = d[..., :2] / np.abs(d).sum(-1, keepdims=True)
    s = np.where(p >= 0, 1.0, -1.0)
    return np.where(d[..., 2:] < 0, (1 - np.abs(p[..., ::-1])) * s, p) * .5 + .5


class Noise:
    """Gradient noise in space, about -1 to 1."""
    def __init__(self, rng):
        self.perm = rng.permutation(4096).astype(np.int32)
        g = rng.normal(size=(4096, 3)); self.grad = (g / np.linalg.norm(g, axis=1, keepdims=True)).astype(np.float32)

    def __call__(self, p):
        i = np.floor(p).astype(np.int32); f = (p - i).astype(np.float32); w = f * f * f * (f * (f * 6 - 15) + 10)
        out = np.zeros(p.shape[:-1], np.float32)
        for k in range(8):
            c = np.array([k & 1, k >> 1 & 1, k >> 2 & 1], np.int32); j = i + c
            h = self.perm[(self.perm[(self.perm[j[..., 0] & 4095] + j[..., 1]) & 4095] + j[..., 2]) & 4095]
            v = (self.grad[h] * (f - c)).sum(-1)
            out += v * np.where(c, w, 1 - w).prod(-1)
        return out * 1.6

    def fbm(self, p, octaves, gain=.5, ridged=False):
        s, a, t = 0, 1, 0
        for o in range(octaves):
            n = self(p * 2.03 ** o + 17.7 * o)
            s = s + a * ((1 - np.abs(n) * 2) if ridged else n); t += a; a *= gain
        return s / t


def drawn_stone(p, facing, which, scale=.80):
    """The skin of real stone, -1 to 1: one of the four drawn pieces, laid on the rock from its three sides (asteroid_stone/README.md)."""
    from PIL import Image
    piece = np.asarray(Image.open(os.path.join(HERE, "asteroid_stone", "stone.png"))).astype(np.float32) / 127.5 - 1
    n = piece.shape[0]; piece = piece[:, which * n:which * n + n]
    side = np.abs(facing) ** 5; side /= side.sum(-1, keepdims=True)
    out = np.zeros(p.shape[:-1], np.float32)
    for k, (a, b) in enumerate(((1, 2), (2, 0), (0, 1))):
        at = [(p[..., b] / scale + .37 * k + 4) * n, (p[..., a] / scale + .61 * k + 4) * n]
        out += side[..., k] * map_coordinates(piece, [c.ravel() for c in at], order=1, mode="mirror").reshape(out.shape)
    return out


def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _oct_blur(a, sigma):
    """Gaussian blur over the octahedral square, wrapping across all four edges and corners."""
    g = GUTTER * SUPER
    core = a[g:a.shape[0] - g, g:a.shape[1] - g]
    p = min(max(int(np.ceil(4 * sigma)), g), core.shape[0])
    top = np.concatenate([core[-p:, -p:], core[p - 1::-1, ::-1], core[-p:, :p]], axis=1)
    mid = np.concatenate([core[::-1, p - 1::-1], core, core[::-1, :-p - 1:-1]], axis=1)
    bot = np.concatenate([core[:p, -p:], core[:-p - 1:-1, ::-1], core[:p, :p]], axis=1)
    blurred = gaussian_filter(np.concatenate([top, mid, bot], axis=0), sigma, mode="nearest")
    return blurred[p - g:p - g + a.shape[0], p - g:p - g + a.shape[1]]


# what each rock is. lobes: (middle, half axes); cuts: how many flat breaks and how deep the nearest lies; craters: count, widest, how worn;
# skin: which piece of drawn stone; rough: height of the broken stone; stones: loose stones on it; grooves: rows of long cracks; hull: plates and pipes of a
# ship that stick out of the stone
ROCKS = [
    dict(name="potato", skin=0, lobes=[((0, 0, 0), (1, .66, .60)), ((.45, .10, 0), (.50, .52, .50))], cuts=(3, .70), craters=(260, .46, .25), rough=.020, stones=260),
    dict(name="two lobes", skin=2, lobes=[((-.34, 0, 0), (.62, .52, .54)), ((.46, .10, .04), (.46, .40, .42))], cuts=(4, .78), craters=(200, .34, .30), rough=.024, stones=500),
    dict(name="shard", skin=1, lobes=[((0, 0, 0), (1, .74, .58))], cuts=(15, .52), craters=(60, .26, .20), rough=.030, stones=160),
    dict(name="great craters", skin=2, lobes=[((0, 0, 0), (.95, .88, .84))], cuts=(4, .76), craters=(300, .80, .20), rough=.015, stones=160),
    dict(name="rubble", skin=3, lobes=[((0, 0, 0), (.92, .90, .74)), ((0, 0, 0), (1, 1, .40))], cuts=(3, .82), craters=(90, .36, .50), rough=.026, stones=1800),
    dict(name="scarps", skin=1, lobes=[((0, 0, 0), (1, .80, .72))], cuts=(9, .62), craters=(150, .50, .10), rough=.016, stones=120, scarps=.045),
    dict(name="slab", skin=0, lobes=[((0, 0, 0), (1, .82, .46))], cuts=(11, .46), craters=(120, .34, .25), rough=.026, stones=260),
    dict(name="grooves", skin=2, lobes=[((0, 0, 0), (1, .78, .74))], cuts=(3, .76), craters=(240, .62, .25), rough=.015, stones=200, grooves=.020),
    dict(name="wreck in a rock", skin=1, lobes=[((0, 0, 0), (1, .74, .68))], cuts=(4, .74), craters=(150, .40, .30), rough=.022, stones=260, hull=6),
    dict(name="wreck in a slab", skin=0, lobes=[((0, 0, 0), (1, .84, .54))], cuts=(9, .54), craters=(120, .34, .30), rough=.024, stones=260, hull=6),
]


def bake(k):
    rock, rng = ROCKS[k], np.random.default_rng(9100 + k)
    noise, n = Noise(rng), CELL * SUPER
    e = ((np.arange(n) + .5) / SUPER - GUTTER) / (CELL - 2 * GUTTER)
    u, v = np.meshgrid(e, e)
    d = asteroid_dir(u, v).astype(np.float32)

    # the body: the farthest point of the lobes in each direction, bent by slow noise
    bend = d + .20 * np.stack([noise.fbm(d * 1.3 + s, 3) for s in (3.1, 41.7, 77.9)], -1)
    bend = unit(bend)
    r = np.zeros(d.shape[:2], np.float32)
    for mid, half in rock["lobes"]:
        m, h = np.array(mid, np.float32), np.array(half, np.float32)
        a, b, c = ((bend / h) ** 2).sum(-1), (bend * m / h ** 2).sum(-1), ((m / h) ** 2).sum() - 1
        q = np.clip(b * b - a * c, 0, None); far = np.where(b * b - a * c > 0, (b + np.sqrt(q)) / a, 0)
        r = -smin(-r, -far, .16)
    p = d * r[..., None]
    # flat breaks: planes that cut the body, each with a bent, chipped face
    count, near = rock["cuts"]
    for i in range(count):
        way = unit(rng.normal(size=3)).astype(np.float32); at = near + (1.02 - near) * rng.random() ** 1.3
        support = float((p @ way).max()); face = d @ way
        chip = .035 * noise.fbm(p * 3.1 + 9.7 * i, 4) + .012 * noise.fbm(p * 11 + 5.1 * i, 3, ridged=True)
        cut = np.where(face > .02, (support * at + chip) / np.clip(face, .02, None), 9)
        r = smin(r, cut, .018)
    if rock.get("scarps"):                                                                  # cliffs: the height steps along a slow noise
        s = noise.fbm(d * 1.9 + 60, 3) * 3.4; st = np.floor(s) + np.clip((s - np.floor(s) - .42) / .16, 0, 1)
        r = r + rock["scarps"] * (st - s) * .55
    p = d * r[..., None]
    body = r.copy()

    # craters, the widest first: a bowl, a rim, a skirt of thrown dust
    count, widest, worn = rock["craters"]
    relief, inside = np.zeros_like(r), np.zeros_like(r)
    size = np.sort(widest * np.minimum(1, .050 / widest * (1 - rng.random(count) * .998) ** -.52))[::-1]
    size[0] = widest
    middle = unit(rng.normal(size=(count, 3)))
    for i in range(count):
        w = size[i]; near_ = d @ middle[i].astype(np.float32); at = np.unravel_index(near_.argmax(), near_.shape)
        far = np.linalg.norm(p - p[at], axis=-1) / body[at]                                 # the way over the ground, or a crater on a steep side is drawn out in streaks
        box = (far < 2.6 * w) & (near_ > -.2); q = p[box]
        x = far[box] / w * (1 + .16 * noise(q * (1.7 / w) + 7.3 * i) + .06 * noise(q * (5.0 / w) + 3.3 * i))
        age = np.clip(worn + .55 * rng.random() - .15, 0, .85); deep = (.52 * w if w < .3 else .11 + .15 * w) * (1 - .70 * age) * float(body[box].mean())
        bowl = np.where(x < 1, -deep * (1 - np.clip(x, 0, 1) ** 2.4) , 0)
        floor = -deep * (.74 + .06 * noise(q * (4 / w)))
        bowl = np.maximum(bowl, floor) if w > .20 else bowl
        rim = .26 * deep * (1 - .5 * age) * np.exp(-((x - 1.02) / .17) ** 2) + .07 * deep * np.where(x > 1, np.exp(-(x - 1) * 2.4), 0)
        keep = 1 - .80 * np.clip(1.25 - x, 0, 1) ** .5 * (x < 1.25)                         # a new crater wipes out what was there
        relief[box] = relief[box] * keep + bowl + rim
        inside[box] = np.maximum(inside[box] * .9, np.clip(1.1 - x, 0, 1) * (1 - age))
    if rock.get("grooves"):
        way = unit(rng.normal(size=3)).astype(np.float32); s = (p @ way) * 9.5 + .55 * noise.fbm(p * 2.2, 3)
        g = np.abs(s - np.round(s)); show = np.clip(noise.fbm(p * 1.4 + 88, 2) * 3 + .55, 0, 1)
        relief -= rock["grooves"] * np.exp(-(g / .13) ** 2) * show
    r = body + relief
    p = d * r[..., None]

    def facing(q):
        a, b = np.gradient(q, axis=1), np.gradient(q, axis=0)
        c = unit(np.cross(a, b)); return c * np.sign((c * d).sum(-1, keepdims=True))

    lean = (facing(p) * d).sum(-1)                                                          # a steep side is moved less, or its stone is drawn out in threads
    smooth = np.clip(1 - (1 - lean) / .22, 0, 1)                         # 1 where the ground lies level: dust stays there
    dust = np.clip(smooth * 1.2 - .42 + .7 * noise.fbm(p * 2.6 + 30, 4), 0, 1)
    dust = dust * dust * (3 - 2 * dust)
    rough = noise.fbm(p * 7 + 5, 6, .68, ridged=True) * .8 + noise.fbm(p * 15 + 12, 5, .72) * .9 + .9 * noise.fbm(p * 2.7 + 40, 3)
    skin = drawn_stone(p, facing(p), rock["skin"])
    r = r + .020 * skin * np.clip(lean, .2, 1) ** 1.5
    r = r + rock["rough"] * rough * (1 - .55 * dust) * np.clip(lean, .2, 1) ** 1.5

    # loose stones, half sunk
    ground0 = d * r[..., None]
    count = rock["stones"]; wide = .013 * (1 - rng.random(count) * .985) ** -.42
    span, pad = (CELL - 2 * GUTTER) * SUPER, GUTTER * SUPER
    for i in range(count):
        w = min(wide[i], .085); m = unit(rng.normal(size=3)).astype(np.float32)
        u0, v0 = (float(x) for x in asteroid_uv(m[None])[0])
        half = int((w * 1.0 + .012) * n * .62) + 3
        cx0, cy0 = min(max(int(u0 * span + pad), 0), n - 1), min(max(int(v0 * span + pad), 0), n - 1)
        boxes = []
        for ui, vi in ((u0, v0), (-u0, 1 - v0), (2 - u0, 1 - v0), (1 - u0, -v0), (1 - u0, 2 - v0),
                       (u0 - 1, v0 - 1), (u0 + 1, v0 + 1), (u0 - 1, v0 + 1), (u0 + 1, v0 - 1)):
            cx, cy = int(ui * span + pad), int(vi * span + pad)
            y0, y1, x0, x1 = max(cy - half, 0), min(cy + half, n), max(cx - half, 0), min(cx + half, n)
            if y1 > y0 and x1 > x0:
                boxes.append((y0, y1, x0, x1))
        if not boxes: continue
        ax = unit(np.cross(m, rng.normal(size=3))).astype(np.float32); stretch = 1 + .5 * rng.random(); tall = w * (.42 + .3 * rng.random()) * body[cy0, cx0]
        here = ground0[cy0, cx0]; denom = w * np.linalg.norm(here)
        if len(boxes) == 1:
            y0, y1, x0, x1 = boxes[0]
            sel = (slice(y0, y1), slice(x0, x1))
        else:
            sel = np.zeros((n, n), bool)
            for y0, y1, x0, x1 in boxes:
                sel[y0:y1, x0:x1] = True
        dd = d[sel]; off = (ground0[sel] - here) / denom
        off = off + ax * ((off @ ax) * (stretch - 1))[..., None]
        x = np.linalg.norm(off, axis=-1) + .18 * noise(dd * (1.6 / w) + i); x = np.where((dd @ m) > .5, x, 9)
        top = np.clip(1 - x ** 3, 0, 1) ** .5
        r[sel] += tall * top
        dust[sel] *= 1 - .85 * (top > 0)
    metal, seams = np.zeros_like(r), np.zeros_like(r)
    ground0 = d * r[..., None]
    bed = _oct_blur(r, 22 * SUPER) if rock.get("hull") else r                                 # the wide shape of the stone, without its bumps
    soft = _oct_blur(r, 9 * SUPER) if rock.get("hull") else r                                 # single stones and small rims do not break through a plate
    for i in range(rock.get("hull", 0)):
        m = unit(np.array([[1, .3, .4], [-1, -.2, .5], [.2, 1, -.3], [-.3, -1, -.4], [.3, .2, -1], [-.2, .3, 1]][i % 6]) + .35 * rng.normal(size=3)).astype(np.float32)
        near_ = d @ m; at = np.unravel_index(near_.argmax(), near_.shape); here = ground0[at]
        up = unit(m + .16 * rng.normal(size=3)).astype(np.float32); a = unit(np.cross(up, rng.normal(size=3))).astype(np.float32); b = np.cross(up, a)
        lift = float(here @ up); q = d * (lift / np.clip(d @ up, .3, None))[..., None] - here; u_, v_ = q @ a, q @ b; long, wide_ = .30 + .16 * rng.random(), .15 + .09 * rng.random()
        flat = (near_ > .45) & (d @ up > .55)
        if i % 3 == 2:                                                                      # a pipe that lies half sunk, with rings round it
            R_ = .060; ring = np.abs((u_ / .11) - np.round(u_ / .11)) < .13; e = R_ * np.where(ring, 1.16, 1.0)
            top = np.sqrt(np.clip(e * e - v_ * v_, 0, None)) + lift + .004; on = flat & (np.abs(u_) < long * 1.25) & (np.abs(v_) < e * .97); line = ring; edge = np.minimum(long * 1.25 - np.abs(u_), e - np.abs(v_))
        else:                                                                               # a plate with straight edges, a step in it and lines between its sheets
            step = np.where(v_ > wide_ * .30, .014, 0); top = lift + .012 + step
            line = (np.abs(u_ / .115 - np.round(u_ / .115)) < .045) | (np.abs(v_ - wide_ * .30) < .006)
            torn_ = long * (1 + .22 * np.sign(noise(np.stack([v_ * 6, v_ * 0 + i + .5, v_ * 0], -1))))   # its end is broken off in steps
            on = flat & (u_ > -long) & (u_ < torn_) & (np.abs(v_) < wide_); top = top - .003 * line; edge = np.minimum(np.minimum(u_ + long, torn_ - u_), wide_ - np.abs(v_))
        reach = np.where(on, top / np.clip(d @ up, .3, None), 0)
        reach = np.where(on, np.minimum(reach, bed * 1.045 + .012), 0)
        on &= reach > soft - .016                                                             # stone lies over the rest of it
        # A high wall cannot stand on a sheet of heights: it frays into a comb. So a sheet that would stand free leans on the wide shape of the stone, and its edges slope.
        slope = np.clip(edge / .016, 0, 1); reach = r + (reach - r) * slope * slope * (3 - 2 * slope)
        r = np.where(on, reach, r); metal = np.where(on, 1.0, metal); seams = np.where(on, line, seams); dust = np.where(on, 0, dust)
    r = -smin(-r / r.max(), np.float32(-LOW - .05), .06)                                   # no place thinner than the sheet can hold
    assert r.min() > LOW + .01, "%s: the thinnest place is %.3f, under LOW" % (rock["name"], r.min())
    p = d * r[..., None]
    way = facing(p)

    # open sky: rays from each point of a small copy, over the height
    small = 2 * SUPER; pn, wn, dn = p[small // 2::small, small // 2::small], way[small // 2::small, small // 2::small], None
    sky, total = np.zeros(pn.shape[:2], np.float32), 0
    scale = (CELL - 2 * GUTTER) * SUPER
    for s in range(72):
        t = np.arccos(1 - 2 * (s + .5) / 72); f = s * 2.399963
        ray = np.array([np.sin(t) * np.cos(f), np.sin(t) * np.sin(f), np.cos(t)], np.float32)
        fall = np.clip(wn @ ray, 0, None); free = fall > .02
        for step in (.015, .03, .055, .09, .14, .21, .31, .45, .65):
            q = pn + wn * .006 + ray * step; l = np.linalg.norm(q, axis=-1); at = asteroid_uv(q / l[..., None])
            h = map_coordinates(r, [(at[..., 1] * scale + GUTTER * SUPER).ravel(), (at[..., 0] * scale + GUTTER * SUPER).ravel()], order=0, mode="nearest").reshape(l.shape)
            free &= l > h
        sky += fall * free; total = total + fall
    sky = np.kron(sky / np.maximum(total, 1e-6), np.ones((small, small), np.float32))

    # ore: thin bent veins and grains, most where the stone is broken open
    broken = np.clip(1.25 - dust * 1.5 - smooth * .35 + inside * .35, 0, 1)
    warp = p * 1.7 + .8 * np.stack([noise.fbm(p * 2.6 + s, 4, .6) for s in (5, 25, 45)], -1)
    seam = np.clip(1 - np.abs(noise(warp)) / .075, 0, 1)                                    # a few bent seams, torn into pieces
    torn = np.clip(noise.fbm(p * 9 + 33, 4, .65) * 2.6 + .35, 0, 1)
    field = np.clip(noise.fbm(p * 1.3 + 70, 3) * 3.0 + .30, 0, 1)
    specks = np.clip(noise.fbm(p * 24, 3, .7) * 3.4 - .85, 0, 1)
    ore = np.clip((seam * torn * 1.5 + specks * .9) * field * broken, 0, 1)
    ore = np.where(metal > 0, np.clip(1.25 - 1.1 * np.clip(noise.fbm(p * 4 + 21, 4, .6) * 2.2 + .1, 0, 1), .25, 1), ore * (0 if rock.get("hull") else 1))
    streak = noise.fbm(p * np.array([1.2, 1.2, 5.5], np.float32) + .6 * noise.fbm(p * 2 + 90, 2)[..., None], 4, .6)      # the layers of the stone
    grain = np.clip(.46 + .42 * noise.fbm(p * 1.7 + 51, 5, .66) + .20 * noise.fbm(p * 14 + 8, 5, .75) + .54 * skin + .20 * streak * (1 - dust) + .30 * inside, 0, 1)

    grain = np.where(metal > 0, np.clip(.62 + .5 * noise.fbm(p * 5 + 3, 4, .7) - .45 * seams, .05, 1), grain)      # worn metal, dark between the sheets

    def down(a):                                                                            # the mean of SUPER x SUPER points
        return a.reshape(CELL, SUPER, CELL, SUPER, -1).mean((1, 3))
    way = unit(down(way))
    shape = np.concatenate([way * .5 + .5, down((r - LOW) / (1 - LOW))], -1)
    ground = np.concatenate([down(x) for x in (sky, dust, ore, grain)], -1)
    print("%d %-14s thinnest %.2f, mean %.2f; sky %.2f dust %.2f ore %.3f grain %.2f" % (k, rock["name"], r.min(), r.mean(), sky.mean(), dust.mean(), ore.mean(), grain.mean()), flush=True)
    return [(x * 255 + .5).clip(0, 255).astype(np.uint8) for x in (shape, ground)]


def main():
    from PIL import Image
    from concurrent.futures import ProcessPoolExecutor
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--out", default=OUT); a.add_argument("--quick", action="store_true", help="half the care, for a first look"); a.add_argument("--only", help="numbers of rocks: the others keep the picture that is there")
    a = a.parse_args()
    if a.quick: globals().update(SUPER=1)                                                    # before the workers start: they take a copy
    os.makedirs(a.out, exist_ok=True)
    files = [os.path.join(a.out, f) for f in ("Shape.png", "Ground.png")]
    todo = [int(x) for x in a.only.split(",")] if a.only else list(range(len(ROCKS)))
    sheets = [np.array(Image.open(f)) if a.only and os.path.exists(f) else np.zeros((ROWS * CELL, COLUMNS * CELL, 4), np.uint8) for f in files]
    with ProcessPoolExecutor(6, mp_context=multiprocessing.get_context("fork")) as pool:
        for k, cells in zip(todo, pool.map(bake, todo)):
            y, x = k // COLUMNS * CELL, k % COLUMNS * CELL
            for sheet, cell in zip(sheets, cells): sheet[y:y + CELL, x:x + CELL] = cell
    for f, sheet in zip(files, sheets): Image.fromarray(sheet, "RGBA").save(f, optimize=True)


if __name__ == "__main__":
    main()
