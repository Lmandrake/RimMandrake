"""Second looks: a second, visibly different drawing for every mark that ships with one picture, plus the raiders' lure.

Everything here is derived by code from the shipped `_0` art (recolour, warp, mask, recombine) and from sprayed shapes drawn
in code; no outside images. Deterministic: every mark has its own fixed seed.

Graphic_Random picks one PNG per mark from the def's folder, so writing `<name>_1.png` beside `<name>_0.png` gives the mark a
second look with no code change.

usage (from the mod folder):
    python3 art_source/second_looks.py                 # write all the PNGs
    python3 art_source/second_looks.py --only Raider   # only folders whose name contains "Raider"
    python3 art_source/second_looks.py --sheets DIR    # also write review sheets (256 px + 64 px over walls) into DIR
"""
import argparse
import os
import zlib

import numpy as np
from PIL import Image, ImageDraw

ART = os.path.join('Textures', 'Things', 'Filth', 'Art')

# The mod's own pigments (art_source/paintify.py): earth, soot, lime, rust, oxide, dull blue. Mid-value, never neon.
RUST = (146, 52, 38)
OXBLOOD = (108, 34, 30)
OCHRE = (170, 118, 52)
LIME = (196, 188, 164)
CHALK = (232, 226, 206)
SOOT = (30, 28, 28)
OXIDE = (84, 104, 66)
BLUE = (66, 88, 108)
VIOLET = (108, 72, 110)
ORANGE = (172, 92, 44)
ASH = (140, 136, 124)
BONE = (226, 218, 196)
BLOOD = (150, 26, 24)
PAPER = (224, 214, 188)


# ───────────────────────────── basic image maths (numpy only) ─────────────────────────────

def c3(col):
    return np.array(col, float) / 255.0


def load(path):
    a = np.asarray(Image.open(path).convert('RGBA')).astype(float) / 255.0
    return a


def save(rgba, path):
    a = rgba.copy()
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)).astype(float)
    a[..., 3] *= smoothstep(0.5, 8.0, d + (noise((h, w), 6, np.random.default_rng(h * 7 + w)) - 0.5) * 5)  # nothing cut flat by the canvas edge
    a[..., 3][a[..., 3] < 4 / 255.0] = 0  # no faint haze across the canvas
    rgb = a[..., :3]
    rgb[a[..., 3] == 0] = 0.82  # transparent texels pale, so bilinear filtering never draws a dark fringe
    Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8), 'RGBA').save(path, optimize=True)


def box1(a, r, axis):
    if r < 1:
        return a
    n = a.shape[axis]
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    p = np.pad(a, pad)
    c = np.cumsum(p, axis=axis)
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return (hi - lo) / (2 * r + 1)


def blur(a, sigma):
    """Gaussian-ish blur (three box passes), zero outside the canvas."""
    if sigma <= 0.3:
        return a
    r = max(1, int(round(np.sqrt(12 * sigma * sigma / 3 + 1) - 1) // 2))
    out = a
    for _ in range(3):
        out = box1(out, r, 0)
        out = box1(out, r, 1)
    return out


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def noise(shape, scale, rng):
    """Smooth value noise 0..1, feature size `scale` px (or (sx, sy))."""
    h, w = shape
    sx, sy = (scale, scale) if np.isscalar(scale) else scale
    g = rng.random((max(2, int(h / sy) + 3), max(2, int(w / sx) + 3)))
    im = Image.fromarray((g * 255).astype(np.uint8)).resize((w + int(sx), h + int(sy)), Image.BICUBIC)
    ox, oy = rng.integers(0, max(1, int(sx))), rng.integers(0, max(1, int(sy)))
    return np.asarray(im).astype(float)[oy:oy + h, ox:ox + w] / 255.0


def fractal(shape, scale, rng, octaves=3):
    out = np.zeros(shape)
    amp, tot = 1.0, 0.0
    for i in range(octaves):
        sc = max(1.5, scale / (2 ** i)) if np.isscalar(scale) else tuple(max(1.0, s / (2 ** i)) for s in scale)
        out += amp * noise(shape, sc, rng)
        tot += amp
        amp *= 0.5
    return out / tot


def sample(img, X, Y):
    """Bilinear sample of a premultiplied HxWxC image at float coords; zero outside."""
    h, w = img.shape[:2]
    p = np.pad(img, ((1, 1), (1, 1), (0, 0)))
    X = np.clip(X + 1, 0, w + 0.999)
    Y = np.clip(Y + 1, 0, h + 0.999)
    x0 = np.floor(X).astype(int)
    y0 = np.floor(Y).astype(int)
    x1 = np.minimum(x0 + 1, w + 1)
    y1 = np.minimum(y0 + 1, h + 1)
    fx = (X - x0)[..., None]
    fy = (Y - y0)[..., None]
    return (p[y0, x0] * (1 - fx) * (1 - fy) + p[y0, x1] * fx * (1 - fy) + p[y1, x0] * (1 - fx) * fy + p[y1, x1] * fx * fy)


def premul(rgba):
    o = rgba.copy()
    o[..., :3] *= o[..., 3:4]
    return o


def unpremul(p):
    o = p.copy()
    a = np.maximum(o[..., 3:4], 1e-6)
    o[..., :3] = np.where(o[..., 3:4] > 1e-6, o[..., :3] / a, 0)
    return np.clip(o, 0, 1)


def affine(rgba, out_hw, scale=1.0, angle=0.0, cx=None, cy=None, mirror=False, src_c=None):
    """Place `rgba` scaled/rotated/mirrored with its centre (or src_c) at (cx, cy) on a canvas of out_hw."""
    H, W = out_hw
    h, w = rgba.shape[:2]
    cx = W / 2 if cx is None else cx
    cy = H / 2 if cy is None else cy
    sx0, sy0 = (w / 2, h / 2) if src_c is None else src_c
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    dx, dy = xx - cx, yy - cy
    ca, sa = np.cos(-angle), np.sin(-angle)
    rx = (dx * ca - dy * sa) / scale
    ry = (dx * sa + dy * ca) / scale
    if mirror:
        rx = -rx
    return unpremul(sample(premul(rgba), rx + sx0 - 0.5, ry + sy0 - 0.5))


def warp(rgba, rng, amp=4.0, scale=40.0):
    """A hand re-drawing: the same drawing pushed about by smooth noise."""
    h, w = rgba.shape[:2]
    dx = (fractal((h, w), scale, rng, 2) - 0.5) * 2 * amp
    dy = (fractal((h, w), scale, rng, 2) - 0.5) * 2 * amp
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    return unpremul(sample(premul(rgba), xx + dx, yy + dy))


def warp_mask(m, rng, amp=3.0, scale=12.0):
    return warp(np.dstack([m, m, m, m]), rng, amp, scale)[..., 3]


def over(dst, src):
    """src over dst, straight alpha."""
    sa = src[..., 3:4]
    da = dst[..., 3:4]
    oa = sa + da * (1 - sa)
    rgb = np.where(oa > 1e-6, (src[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6), 0)
    return np.dstack([rgb, oa[..., 0]])


def layer(mask, col):
    h, w = mask.shape
    if np.ndim(col) == 1 or (isinstance(col, tuple)):
        rgb = np.broadcast_to(c3(col) if max(col) > 1.0 else np.array(col, float), (h, w, 3)).copy()
    else:
        rgb = col
    return np.dstack([rgb, np.clip(mask, 0, 1)])


def empty(h, w):
    return np.zeros((h, w, 4))


def lum(rgb):
    return rgb[..., 0] * 0.3 + rgb[..., 1] * 0.59 + rgb[..., 2] * 0.11


def dilate(m, r):
    return np.clip(blur(m, r * 0.6) * 2.2, 0, 1) if r > 0 else m


def erode(m, r):
    return 1 - dilate(1 - m, r)


def solid(m, lo=0.45, hi=0.55):
    return smoothstep(lo, hi, m)


# ───────────────────────────── paint-on-a-wall touches ─────────────────────────────

def rough(m, rng, amp=2.5, scale=9.0, soft=1.0, grit=0.18):
    """A sprayed edge: the mask wobbles, softens and breaks up a little at its border."""
    w = warp_mask(m, rng, amp, scale)
    w = blur(w, soft)
    g = (noise(m.shape, 2.2, rng) - 0.5) * grit
    return smoothstep(0.32, 0.68, w + g)


def overspray(cov, rng, r=5.0, strength=0.32):
    """Soft speckled mist just outside a sprayed shape; bounded, never a haze across the canvas."""
    h = np.clip(blur(cov, r) * 1.7, 0, 1)
    speck = smoothstep(0.55, 0.9, rng.random(cov.shape))
    speck = np.clip(blur(speck, 0.6) * 1.6, 0, 1)
    mist = h * strength * (0.35 + 0.65 * speck)
    mist[h < 0.06] = 0
    return np.maximum(cov, mist)


def streaks(rgba, rng, depth=0.14):
    """The horizontal dry-pass grain the shipped art carries."""
    h, w = rgba.shape[:2]
    s = noise((h, w), (60, 1.6), rng)
    f = fractal((h, w), 3, rng, 2)
    o = rgba.copy()
    o[..., :3] *= (1 - depth * 0.6) + depth * 0.6 * s[..., None] * 1.2
    o[..., :3] = np.clip(o[..., :3] + (s[..., None] - 0.5) * depth * 0.5, 0, 1)
    o[..., 3] *= (1 - depth) + depth * (0.55 * s + 0.45 * f) * 1.4
    o[..., 3] = np.clip(o[..., 3], 0, 1)
    return o


def drips(cov, rgb, rng, n=8, maxlen=40, width=4.0, minlen=8):
    """Runs falling straight down from the lower edges of a sprayed shape, each in the colour it left."""
    h, w = cov.shape
    solidm = cov > 0.6
    below = np.zeros_like(solidm)
    below[:-4] = cov[4:] < 0.15
    edge = solidm & below
    ys, xs = np.nonzero(edge)
    out = empty(h, w)
    if len(xs) == 0:
        return out
    pick = rng.choice(len(xs), size=min(n, len(xs)), replace=False)
    for i in pick:
        x, y = xs[i], ys[i]
        L = int(rng.uniform(minlen, maxlen))
        wd = rng.uniform(width * 0.6, width * 1.2)
        im = Image.new('L', (w * 2, h * 2), 0)
        d = ImageDraw.Draw(im)
        x2 = x + rng.uniform(-1, 1)
        pts = [(2 * x, 2 * (y - 2)), (2 * x2, 2 * (y + L))]
        d.line(pts, fill=255, width=max(2, int(2 * wd * 0.7)))
        d.polygon([(2 * (x - wd), 2 * (y - 2)), (2 * (x + wd), 2 * (y - 2)), (2 * (x2 + wd * 0.35), 2 * (y + L * 0.6)), (2 * (x2 - wd * 0.35), 2 * (y + L * 0.6))], fill=255)
        r = wd * 0.75
        d.ellipse([2 * (x2 - r), 2 * (y + L - r), 2 * (x2 + r), 2 * (y + L + r)], fill=255)
        m = np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) / 255.0
        col = rgb[min(h - 1, y), x]
        out = over(layer(m * rng.uniform(0.75, 0.95), col), out)
    return out


def stroke_mask(h, w, pts, width, ss=2):
    """A polyline of `width` px with round joins, antialiased."""
    im = Image.new('L', (w * ss, h * ss), 0)
    d = ImageDraw.Draw(im)
    P = [(x * ss, y * ss) for x, y in pts]
    d.line(P, fill=255, width=int(width * ss), joint='curve')
    r = width * ss / 2
    for x, y in (P[0], P[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) / 255.0


def var_stroke(h, w, pts, widths, ss=2):
    """A stroke whose width changes along its length (a can moved faster and slower)."""
    im = Image.new('L', (w * ss, h * ss), 0)
    d = ImageDraw.Draw(im)
    for (x, y), wd in zip(pts, widths):
        r = wd * ss / 2
        d.ellipse([x * ss - r, y * ss - r, x * ss + r, y * ss + r], fill=255)
    for (p, q), wd in zip(zip(pts[:-1], pts[1:]), widths):
        d.line([(p[0] * ss, p[1] * ss), (q[0] * ss, q[1] * ss)], fill=255, width=int(wd * ss))
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) / 255.0


def jitter_path(pts, rng, amp):
    return [(x + rng.normal(0, amp), y + rng.normal(0, amp)) for x, y in pts]


def spray(m, col, rng, rough_amp=2.0, mist=4.0, mist_strength=0.3, grain=0.14, ndrips=0, driplen=30, dripw=3.5):
    """A mask sprayed in one colour: rough edge, mist, grain and runs."""
    cov = rough(m, rng, amp=rough_amp)
    L = layer(overspray(cov, rng, mist, mist_strength), col)
    L = streaks(L, rng, grain)
    if ndrips:
        D = drips(cov, L[..., :3], rng, ndrips, driplen, dripw)
        L = over(D, L)
    return L


def palette_of(rgba):
    """(main colour, dark colour, light colour) of a drawing, weighted by its opaque pixels."""
    a = rgba[..., 3]
    px = rgba[a > 0.6][:, :3]
    L = lum(px)
    sat = px.max(1) - px.min(1)
    wts = sat + 0.02
    main = (px * wts[:, None]).sum(0) / wts.sum()
    dark = px[L <= np.quantile(L, 0.12)].mean(0)
    light = px[L >= np.quantile(L, 0.88)].mean(0)
    return main, dark, light


def alpha_bbox(a, t=0.3):
    ys, xs = np.nonzero(a > t)
    return xs.min(), ys.min(), xs.max(), ys.max()


def fit(rgba, H, W, frac=0.86, cx=None, cy=None, angle=0.0, mirror=False):
    """Scale a drawing so its opaque box fills `frac` of a HxW canvas, centred."""
    x0, y0, x1, y1 = alpha_bbox(rgba[..., 3])
    s = min(W * frac / (x1 - x0 + 1), H * frac / (y1 - y0 + 1))
    return affine(rgba, (H, W), s, angle, cx, cy, mirror, src_c=((x0 + x1 + 1) / 2, (y0 + y1 + 1) / 2))


# ───────────────────────────── second-look techniques ─────────────────────────────

def t_negative(src, rng, block=OXBLOOD, pale=False, pad=16, mirror=False, angle=0.0, frac=0.74, ndrips=7):
    """Negative stencil: the drawing held to the wall as a card and sprayed round; the drawing is the wall knocked out of a cloud."""
    H, W = src.shape[:2]
    s = fit(src, H, W, frac, angle=angle, mirror=mirror)
    m = solid(blur(s[..., 3], 1.2), 0.35, 0.6)
    # the cloud: a rounded block round the whole card, a little bigger where the shape sticks out
    x0, y0, x1, y1 = alpha_bbox(m, 0.5)
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    bx, by = min((x1 - x0) / 2 + pad, W / 2 - 10), min((y1 - y0) / 2 + pad, H / 2 - 10)
    nx, ny = (xx - (x0 + x1) / 2) / bx, (yy - (y0 + y1) / 2) / by
    sup = (np.abs(nx) ** 3 + np.abs(ny) ** 3) ** (1 / 3)
    edgey = fractal((H, W), 26, rng, 3)
    cloud_core = np.maximum(dilate(m, pad), smoothstep(1.05, 0.9, sup + (edgey - 0.5) * 0.3))
    cloud = smoothstep(0.25, 0.75, blur(cloud_core, pad * 0.3) * 1.2 + (edgey - 0.5) * 0.4)
    paint = np.clip(cloud - rough(m, rng, 1.4, 7, 0.6, 0.1), 0, 1)
    col = CHALK if pale else block
    L = layer(overspray(paint, rng, 5, 0.25), col)
    # heavier where the can lingered, thinner at the cloud's rim
    dens = 0.65 + 0.35 * smoothstep(0.2, 0.8, blur(cloud_core, pad))
    L[..., 3] *= dens * (0.85 + 0.15 * fractal((H, W), 6, rng))
    L = streaks(L, rng, 0.12)
    D = drips(paint, L[..., :3], rng, ndrips, 34, 3.6)
    return over(D, L)


def t_outline(src, rng, line=None, fill=None, fill_alpha=0.0, width=6, mirror=False, angle=0.0, frac=0.84, simplify=2.0,
              hatch=True, ndrips=5, inner_detail=0.0, pale=False):
    """A fast outline in one can, the inside left as wall with a few loose fill passes."""
    H, W = src.shape[:2]
    s = fit(src, H, W, frac, angle=angle, mirror=mirror)
    main, dark, light = palette_of(s)
    line = (CHALK if pale else main) if line is None else line
    m = solid(blur(s[..., 3], simplify), 0.4, 0.6)
    m = warp_mask(m, rng, 3, 30)
    ring = np.clip(dilate(m, width) - erode(m, 1.0), 0, 1)
    ring = solid(ring, 0.35, 0.65)
    out = empty(H, W)
    if hatch:
        # loose diagonal fill passes, only inside the outline
        yy, xx = np.mgrid[0:H, 0:W].astype(float)
        ang = rng.uniform(0.5, 0.9)
        u = xx * np.cos(ang) + yy * np.sin(ang)
        band = 0.5 + 0.5 * np.sin(u / rng.uniform(4.5, 6.0) + fractal((H, W), 30, rng) * 4)
        hm = smoothstep(0.55, 0.8, band) * erode(m, 2) * smoothstep(0.3, 0.7, fractal((H, W), 40, rng) + 0.15)
        fcol = fill if fill is not None else line
        out = over(out, streaks(layer(hm * 0.8, fcol), rng, 0.2))
    if fill_alpha > 0:
        F = layer(erode(m, 1.5) * fill_alpha * (0.6 + 0.4 * fractal((H, W), 25, rng)), fill if fill is not None else line)
        out = over(F, out)
    if inner_detail > 0:
        d = s[..., 3] * smoothstep(0.55, 0.25, lum(s[..., :3])) * erode(m, 3)
        out = over(out, layer(rough(d, rng, 1.0, 6) * inner_detail, dark if not pale else (0.55, 0.55, 0.55)))
    R = spray(ring, line, rng, 1.6, 3.5, 0.28, 0.15, ndrips, 26, 3.0)
    return over(out, R)


def t_dropshadow(src, rng, shadow=SOOT, face=None, edge=CHALK, depth=(9, 7), mirror=False, angle=0.0, frac=0.8):
    """A block-letter treatment: the drawing as a flat filled face, a solid offset shadow block and a quick light edge."""
    H, W = src.shape[:2]
    s = fit(src, H, W, frac, angle=angle, mirror=mirror, cx=W / 2 - depth[0] / 2, cy=H / 2 - depth[1] / 2)
    main, dark, light = palette_of(s)
    face = main if face is None else c3(face)
    m = solid(blur(s[..., 3], 1.8), 0.4, 0.6)
    m = warp_mask(m, rng, 2.5, 40)
    # extruded shadow: the mask smeared toward the light's far side
    sh = np.zeros_like(m)
    n = max(abs(depth[0]), abs(depth[1]))
    for k in range(1, n + 1):
        dx = int(round(depth[0] * k / n))
        dy = int(round(depth[1] * k / n))
        sh = np.maximum(sh, np.roll(np.roll(m, dy, 0), dx, 1))
    out = spray(sh, shadow, rng, 1.6, 4, 0.3, 0.12, 6, 30, 3.2)
    # the face keeps the drawing's own detail, pushed toward one ink
    detail = s[..., :3] * 0.45 + face[None, None, :] * 0.55
    F = np.dstack([detail, rough(m, rng, 1.2, 8)])
    F = streaks(F, rng, 0.16)
    out = over(out, F)
    hl = np.clip(m - np.roll(np.roll(m, 3, 0), 3, 1), 0, 1)  # top-left rim catches a light pass
    hl = solid(blur(hl, 0.8), 0.3, 0.6)
    out = over(out, spray(hl, edge, rng, 1.0, 2.0, 0.15, 0.2))
    return out


def t_offset(src, rng, ink1=CHALK, ink2=SOOT, off=(7, 5), mirror=True, angle=0.0, frac=0.82, pale=False, ndrips=6):
    """Two-pass stencil run out of register: the silhouette in one can, the drawing's dark detail in another, shifted."""
    H, W = src.shape[:2]
    s = fit(src, H, W, frac, angle=angle, mirror=mirror)
    m = solid(blur(s[..., 3], 1.0), 0.4, 0.6)
    L = lum(s[..., :3])
    # the detail: the drawing's darker half, or for a single-tone drawing its interior lines (the dark of its texture)
    thr = np.quantile(L[s[..., 3] > 0.6], 0.45)
    det = s[..., 3] * smoothstep(thr + 0.04, thr - 0.04, L)
    det = solid(blur(det, 0.8), 0.35, 0.6)
    A = spray(np.roll(np.roll(m, -off[1], 0), -off[0], 1), ink1, rng, 1.8, 4, 0.3, 0.14, ndrips, 30, 3.3)
    B = spray(np.roll(np.roll(det, off[1], 0), off[0], 1), ink2, rng, 1.2, 3, 0.25, 0.14, max(0, ndrips - 3), 22, 2.6)
    return over(A, B)


def torn_paper(h, w, box, rng, col=PAPER, angle=0.0, corner=True, tears=2):
    """A wheat-pasted sheet: a torn, slightly crooked rectangle of pale paper with fibre, creases and paste stain."""
    x0, y0, x1, y1 = box
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ca, sa = np.cos(angle), np.sin(angle)
    u = (xx - cx) * ca + (yy - cy) * sa
    v = -(xx - cx) * sa + (yy - cy) * ca
    hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
    jag = (fractal((h, w), 9, rng, 3) - 0.5) * 9 + (rng.random((h, w)) - 0.5) * 2.0
    inside = np.minimum(hw - np.abs(u), hh - np.abs(v)) + jag
    m = smoothstep(-0.6, 0.9, inside)
    if corner:
        # a corner torn away diagonally
        sgx, sgy = rng.choice([-1, 1]), rng.choice([-1, 1])
        cut = (sgx * u / hw + sgy * v / hh) - rng.uniform(1.25, 1.5) + (fractal((h, w), 6, rng) - 0.5) * 0.25
        m *= smoothstep(0.02, -0.02, cut)
    for _ in range(tears):
        # a strip ripped off along one edge
        side = rng.integers(0, 4)
        t = rng.uniform(-0.7, 0.5)
        length = rng.uniform(0.25, 0.5)
        depth = rng.uniform(0.12, 0.28)
        if side < 2:
            along, across, half_a, half_c = u / hw, (v if side == 0 else -v) / hh, 1, 1
        else:
            along, across, half_a, half_c = v / hh, (u if side == 2 else -u) / hw, 1, 1
        bite = (np.abs(along - t - length / 2) < length / 2) & (across > 1 - depth + (fractal((h, w), 5, rng) - 0.5) * 0.18)
        m *= 1 - bite
    fibre = noise((h, w), (2.5, 1.2), rng) * 0.5 + noise((h, w), 1.2, rng) * 0.5
    mott = fractal((h, w), 40, rng, 3)
    crease = 1 - np.clip(np.abs(noise((h, w), 60, rng) - 0.5) * 18, 0, 1)
    base = c3(col)[None, None, :] * (0.9 + 0.08 * fibre[..., None] + 0.08 * (mott[..., None] - 0.5))
    base *= 1 - 0.1 * crease[..., None]
    stain = smoothstep(0.62, 0.8, fractal((h, w), 30, rng, 2))
    base = base * (1 - 0.18 * stain[..., None]) + c3((168, 140, 90))[None, None, :] * 0.18 * stain[..., None]
    # paper rim darkened with paste
    rim = 1 - smoothstep(0, 6, inside)
    base *= (1 - 0.18 * rim[..., None])
    return np.dstack([np.clip(base, 0, 1), m * 0.97]), m, fibre


def t_poster(src, rng, ink1=SOOT, ink2=RUST, paper=PAPER, mirror=False, frac=0.82, angle=None):
    """Wheat-paste print: the drawing screen-printed in two inks on a torn sheet pasted to the wall."""
    H, W = src.shape[:2]
    ang = rng.uniform(-0.06, 0.06) if angle is None else angle
    pw, ph = W * 0.76, H * 0.84
    box = (W / 2 - pw / 2, H / 2 - ph / 2 - 2, W / 2 + pw / 2, H / 2 + ph / 2 - 2)
    P, pm, fibre = torn_paper(H, W, box, rng, paper, ang)
    s = fit(src, H, W, frac * 0.86, angle=ang, mirror=mirror, cy=H / 2 - 2)
    a = solid(blur(s[..., 3], 0.7), 0.35, 0.6)
    L = lum(s[..., :3])
    thr = np.quantile(L[s[..., 3] > 0.6], 0.4)
    darkp = a * smoothstep(thr + 0.05, thr - 0.05, L)
    # print wear: ink missing where the paper fibre stood proud
    wear = smoothstep(0.25, 0.5, fibre * 0.6 + fractal((H, W), 10, rng) * 0.6)
    i2 = np.roll(np.roll(a, 2, 0), -2, 1) * wear * pm * 0.92
    i1 = np.roll(np.roll(darkp, -1, 0), 1, 1) * wear * pm * 0.95
    out = over(P, layer(i2, ink2))
    out = over(out, layer(i1, ink1))
    # a strip of paste tape / brush smear across a corner in wall paste, and a wet run of paste
    out = streaks(out, rng, 0.08)
    D = drips(pm, out[..., :3] * 0.92, rng, 3, 18, 2.5, 6)
    return over(D, out)


# ───────────────────────────── frames (middle stays empty) ─────────────────────────────

def ellipse_pts(cx, cy, rx, ry, a0, a1, n, rot=0.0):
    t = np.linspace(a0, a1, n)
    x = rx * np.cos(t)
    y = ry * np.sin(t)
    cr, sr = np.cos(rot), np.sin(rot)
    return list(zip(cx + x * cr - y * sr, cy + x * sr + y * cr))


def frame_halo(src, rng):
    """A broken double halo, tipped the other way, over a ground line with its own runs. Chalk, like the first."""
    H, W = src.shape[:2]
    out = empty(H, W)
    rot = 0.07
    # outer ring: one long pass broken in two places
    for a0, a1 in ((-3.0, -1.25), (-1.05, 0.55), (0.8, 2.6)):
        pts = jitter_path(ellipse_pts(W * 0.5, H * 0.17, W * 0.36, H * 0.095, a0, a1, 40, rot), rng, 0.6)
        wd = np.interp(np.linspace(0, 1, len(pts)), [0, 0.15, 0.8, 1], [3, 11, 10, 4])
        out = over(out, spray(var_stroke(H, W, pts, wd), CHALK, rng, 1.6, 4.5, 0.3, 0.16, 2, 22, 2.6))
    # inner ring: thinner, slightly off-centre
    pts = jitter_path(ellipse_pts(W * 0.53, H * 0.18, W * 0.25, H * 0.05, -2.6, 2.2, 40, rot * 1.5), rng, 0.5)
    wd = np.interp(np.linspace(0, 1, len(pts)), [0, 0.2, 0.85, 1], [2, 6, 6, 2])
    out = over(out, spray(var_stroke(H, W, pts, wd), CHALK, rng, 1.2, 3.5, 0.25, 0.18, 1, 16, 2.2))
    # three short rays flicked up off the halo
    for x0 in (0.38, 0.52, 0.66):
        x = W * x0 + rng.normal(0, 3)
        pts = [(x, H * 0.07), (x + rng.normal(0, 2), H * 0.015)]
        out = over(out, spray(var_stroke(H, W, pts, [6, 2]), CHALK, rng, 1.0, 2.5, 0.2, 0.15))
    # the ground line under the sign: two dashes (the first had one long and one short), runs falling
    for x0, x1, w0 in ((0.12, 0.46, 9), (0.55, 0.9, 11)):
        pts = jitter_path([(W * (x0 + (x1 - x0) * t), H * (0.9 - 0.02 * t + 0.01 * np.sin(t * 6))) for t in np.linspace(0, 1, 18)], rng, 0.5)
        wd = np.interp(np.linspace(0, 1, len(pts)), [0, 0.1, 0.9, 1], [3, w0, w0 * 0.8, 3])
        out = over(out, spray(var_stroke(H, W, pts, wd), CHALK, rng, 1.6, 4, 0.3, 0.16, 4, 16, 2.6))
    return out


def frame_drip(src, rng):
    """A second running swipe: a fat arc bellied the other way with a thin return flick, runs of its own. Chalk (tinted in hand)."""
    H, W = src.shape[:2]
    out = empty(H, W)
    # source swipe keeps its texture: borrow its grain by sampling it as a brush texture
    pts = [(W * (0.06 + 0.88 * t), H * (0.33 - 0.09 * np.sin(np.pi * t) + 0.03 * t)) for t in np.linspace(0, 1, 30)]
    pts = jitter_path(pts, rng, 0.8)
    wd = np.interp(np.linspace(0, 1, len(pts)), [0, 0.08, 0.5, 0.9, 1], [18, 48, 56, 40, 14])
    m = var_stroke(H, W, pts, wd)
    # a dry-brushed gap where the can spat
    m *= 1 - 0.85 * smoothstep(0.7, 0.85, fractal((H, W), (30, 6), rng))
    out = over(out, spray(m, CHALK, rng, 2.4, 5, 0.32, 0.22, 13, 70, 4.5))
    # the return flick under it, right to left
    pts2 = jitter_path([(W * (0.86 - 0.5 * t), H * (0.55 + 0.04 * t * t)) for t in np.linspace(0, 1, 16)], rng, 0.6)
    wd2 = np.interp(np.linspace(0, 1, len(pts2)), [0, 0.15, 1], [6, 13, 3])
    out = over(out, spray(var_stroke(H, W, pts2, wd2), CHALK, rng, 1.4, 3.5, 0.25, 0.2, 3, 24, 2.6))
    # a couple of splats off the end of the swipe
    for _ in range(4):
        x, y, r = W * rng.uniform(0.88, 0.97), H * rng.uniform(0.18, 0.4), rng.uniform(2, 5)
        im = Image.new('L', (W, H), 0)
        ImageDraw.Draw(im).ellipse([x - r, y - r, x + r, y + r], fill=255)
        out = over(out, spray(np.asarray(im).astype(float) / 255, CHALK, rng, 1.0, 2, 0.2, 0.1))
    return out


def frame_box(src, rng):
    """The splat ring pulled into a rounded box, turned so other splats lead, plus corner ticks: the middle stays wall."""
    H, W = src.shape[:2]
    cx, cy = W * 0.5, H * 0.47
    # find the source ring's centre and radii from its alpha
    a = src[..., 3]
    ys, xs = np.nonzero(a > 0.3)
    scx, scy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    srx, sry = (xs.max() - xs.min()) / 2, (ys.max() - ys.min()) / 2
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    dx, dy = (xx - cx), (yy - cy)
    bx, by = W * 0.40, H * 0.43
    nx, ny = dx / bx, dy / by
    p = 5.0  # superellipse: a rounded box
    rbox = (np.abs(nx) ** p + np.abs(ny) ** p) ** (1 / p)
    th = np.arctan2(ny, nx) + 0.9  # turned
    X = scx + np.cos(th) * rbox * srx
    Y = scy + np.sin(th) * rbox * sry
    # splats keep their own size: undo the radial stretch a little by sampling a source radius tied to the box radius
    out = unpremul(sample(premul(src), X, Y))
    out = streaks(out, rng, 0.05)
    # corner ticks in soot, like registration marks on a stencil card
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        x0, y0 = cx + sx * bx * 1.02, cy + sy * by * 1.0
        pts = [(x0 - sx * 22, y0 + rng.normal(0, 1)), (x0, y0), (x0 + rng.normal(0, 1), y0 - sy * 22)]
        out = over(out, spray(stroke_mask(H, W, pts, 5), SOOT, rng, 1.2, 3, 0.25, 0.15, 1 if sy > 0 else 0, 14, 2.2))
    return out


# ───────────────────────────── special cases ─────────────────────────────

def gig_swap(src, rng):
    """The gig poster re-pasted: the two heads swapped and printed in soot over a rust burst on a torn sheet."""
    H, W = src.shape[:2]
    P, pm, fibre = torn_paper(H, W, (W * 0.12, H * 0.05, W * 0.88, H * 0.93), rng, (214, 200, 170), -0.025, tears=3)
    a = src[..., 3]
    L = lum(src[..., :3])
    # heads only (dark ink), burst separately
    heads = a * (L < 0.35)
    hl = heads.copy()
    hl[:, W // 2:] = 0
    hr = heads.copy()
    hr[:, :W // 2] = 0
    # swap: right head moved left, left head moved right
    R_img = np.dstack([np.zeros((H, W, 3)), hr])
    L_img = np.dstack([np.zeros((H, W, 3)), hl])
    xs_r = np.nonzero(hr.max(0) > 0.3)[0]
    xs_l = np.nonzero(hl.max(0) > 0.3)[0]
    rc = (xs_r.min() + xs_r.max()) / 2
    lc = (xs_l.min() + xs_l.max()) / 2
    Rm = affine(R_img, (H, W), 0.8, 0.0, W * 0.32, H * 0.45, False, (rc, H / 2))
    Lm = affine(L_img, (H, W), 0.8, 0.0, W * 0.68, H * 0.45, False, (lc, H / 2))
    ink = np.maximum(Rm[..., 3], Lm[..., 3])
    # a new burst: a single sunburst of rays behind the pair, in rust
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    ang = np.arctan2((yy - H * 0.48) / H, (xx - W * 0.5) / W)
    rr = np.hypot((yy - H * 0.48) / (H * 0.42), (xx - W * 0.5) / (W * 0.36))
    rays = 0.5 + 0.5 * np.cos(ang * 14)
    burst = (rr < 0.55 + 0.45 * rays ** 3) & (rr > 0.0)
    burst = burst.astype(float) * pm
    wear = smoothstep(0.25, 0.5, fibre * 0.6 + fractal((H, W), 10, rng) * 0.6)
    out = over(P, layer(blur(burst, 0.8) * wear * 0.9, RUST))
    out = over(out, layer(solid(blur(ink, 0.7), 0.3, 0.6) * wear * pm, SOOT))
    # a bar of soot across the foot, the blank where the date would be (no letters)
    bar = np.zeros((H, W))
    bar[int(H * 0.8):int(H * 0.88), int(W * 0.22):int(W * 0.78)] = 1
    out = over(out, layer(rough(bar, rng, 2.0, 10) * wear * pm, SOOT))
    for i in range(5):
        x = W * (0.26 + 0.1 * i)
        blk = np.zeros((H, W))
        blk[int(H * 0.82):int(H * 0.86), int(x):int(x + W * rng.uniform(0.03, 0.07))] = 1
        out = over(out, layer(rough(blk, rng, 1.0, 5) * pm, (200, 190, 160)))
    out = streaks(out, rng, 0.08)
    return over(drips(pm, out[..., :3] * 0.9, rng, 3, 16, 2.4, 6), out)


def crown_negative(src, rng):
    """The crown as the wall knocked out of a soot cloud, the rust slash sprayed back across it."""
    H, W = src.shape[:2]
    s = fit(src, H, W, 0.8)
    # crown alone (pale parts), not its slash
    red = (s[..., 0] - s[..., 1]) > 0.18
    cm = s[..., 3] * (~red)
    cm = solid(blur(cm, 1.4), 0.3, 0.55)
    src2 = np.dstack([s[..., :3], cm])
    out = t_negative(src2, rng, block=SOOT, pad=14, frac=0.8, ndrips=6)
    # the slash: one fat stroke, the other way from the first
    pts = jitter_path([(W * (0.1 + 0.8 * t), H * (0.28 + 0.48 * t)) for t in np.linspace(0, 1, 14)], rng, 1.0)
    wd = np.interp(np.linspace(0, 1, len(pts)), [0, 0.1, 0.8, 1], [5, 15, 13, 4])
    return over(out, spray(var_stroke(H, W, pts, wd), RUST, rng, 1.8, 4, 0.3, 0.16, 5, 30, 3.0))


def gear_run(src, rng):
    """A stencil run: the gear card sprayed twice along the wall, the second pass smaller, turned and running out of paint."""
    H, W = src.shape[:2]
    a = fit(src, H, W, 0.66, cx=W * 0.38, cy=H * 0.44)
    b = fit(src, H, W, 0.48, cx=W * 0.74, cy=H * 0.6, angle=0.4)
    m1 = solid(blur(a[..., 3], 1.0), 0.4, 0.6)
    m2 = solid(blur(b[..., 3], 1.0), 0.4, 0.6) * smoothstep(0.2, 0.6, fractal((H, W), 22, rng) + 0.2)
    A = spray(m1, CHALK, rng, 1.6, 4, 0.3, 0.16, 6, 30, 3.2)
    B = spray(m2, LIME, rng, 1.4, 3.5, 0.25, 0.22, 3, 20, 2.8)
    return over(B, A)


# ───────────────────────────── the raiders' lure (new mark) ─────────────────────────────

def ring_mask(H, W, cx, cy, rx, ry, width, rng, a0=0.0, a1=2 * np.pi, n=64):
    pts = jitter_path(ellipse_pts(cx, cy, rx, ry, a0, a1, n), rng, 0.7)
    wd = np.interp(np.linspace(0, 1, len(pts)), [0, 0.06, 0.94, 1], [width * 0.4, width, width * 0.9, width * 0.5])
    return var_stroke(H, W, pts, wd)


def arrow_mask(H, W, x, y0, y1, shaft, head, rng):
    """A heavy downward arrow, drawn as two hand strokes and a filled head."""
    pts = jitter_path([(x + rng.normal(0, 0.4) + 2 * np.sin(t * 3), y0 + (y1 - y0 - head * 0.6) * t) for t in np.linspace(0, 1, 10)], rng, 0.6)
    m = var_stroke(H, W, pts, np.linspace(shaft * 1.1, shaft * 0.9, len(pts)))
    im = Image.new('L', (W * 2, H * 2), 0)
    tri = [(x - head, y1 - head * 1.05), (x + head, y1 - head * 0.95), (x + rng.normal(0, 1), y1)]
    ImageDraw.Draw(im).polygon([(px * 2, py * 2) for px, py in tri], fill=255)
    return np.maximum(m, np.asarray(im.resize((W, H), Image.LANCZOS)).astype(float) / 255)


def claw_masks(H, W, x0, y0, dx, dy, n, gap, width, rng):
    out = np.zeros((H, W))
    for i in range(n):
        ox = x0 + i * gap + rng.normal(0, 1.5)
        oy = y0 + rng.normal(0, 2)
        pts = [(ox + dx * t + 4 * np.sin(t * 2.5), oy + dy * t) for t in np.linspace(0, 1, 12)]
        wd = np.interp(np.linspace(0, 1, 12), [0, 0.25, 1], [width * 0.5, width, width * 0.25])
        out = np.maximum(out, var_stroke(H, W, jitter_path(pts, rng, 0.5), wd))
    return out


def chevron_mask(H, W, cx, y, half, drop, width, rng):
    """A down-pointing chevron, two fast strokes meeting at the point."""
    px, py = cx + rng.normal(0, 1), y + drop
    left = [(cx - half + (px - cx + half) * t, y + (py - y) * t) for t in np.linspace(0, 1, 7)]
    right = [(px + (cx + half - px) * t, py + (y - py) * t) for t in np.linspace(0, 1, 7)]
    l = var_stroke(H, W, jitter_path(left, rng, 0.5), np.linspace(width * 0.7, width, 7))
    r = var_stroke(H, W, jitter_path(right, rng, 0.5), np.linspace(width, width * 0.6, 7))
    return np.maximum(l, r)


def lure_0(art, rng):
    """Target ring round the bone skull, crosshair ticks, claw rakes either side and blood chevrons driving down at the wall's foot."""
    H, W = 256, 384
    out = empty(H, W)
    cx, cy = W * 0.5, H * 0.39
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    # soot backing disc so the bone reads on any wall
    back = (np.hypot((xx - cx) / 80, (yy - cy) / 74) < 1).astype(float)
    cloud = smoothstep(0.3, 0.7, blur(back, 8) + (fractal((H, W), 22, rng) - 0.5) * 0.5)
    out = over(out, streaks(layer(overspray(cloud, rng, 6, 0.3) * 0.9, SOOT), rng, 0.15))
    # outer target ring, blood, one pass with the can's start and stop visible
    r1 = ring_mask(H, W, cx, cy, 92, 84, 13, rng, -1.0, 2 * np.pi - 1.25)
    out = over(out, spray(r1, BLOOD, rng, 2.0, 5, 0.32, 0.16, 6, 26, 3.4))
    r2 = ring_mask(H, W, cx + 2, cy + 1, 66, 60, 5, rng, 0.4, 2 * np.pi - 0.2)
    out = over(out, spray(r2, BLOOD, rng, 1.4, 3, 0.25, 0.2, 2, 14, 2.4))
    # crosshair ticks breaking out of the ring: top, left, right (the bottom is the chevrons)
    ticks = np.zeros((H, W))
    for ang in (0, np.pi, 3 * np.pi / 2):
        a = ang + rng.normal(0, 0.03)
        p0 = (cx + np.cos(a) * 74, cy + np.sin(a) * 68)
        p1 = (cx + np.cos(a) * 116, cy + np.sin(a) * 98)
        ticks = np.maximum(ticks, var_stroke(H, W, [p0, p1], [10, 5]))
    out = over(out, spray(ticks, BONE, rng, 1.6, 3.5, 0.25, 0.18, 2, 14, 2.4))
    # the skull: warn_2, bone, in the bullseye
    skl = fit(art['warn_2'], H, W, 0.46, cx=cx, cy=cy - 2)
    skl = warp(skl, rng, 1.5, 30)
    out = over(out, streaks(skl, rng, 0.08))
    # two blood chevrons under the target, pointing at the foot of this wall
    ch = np.maximum(chevron_mask(H, W, cx, cy + 96, 34, 20, 13, rng), chevron_mask(H, W, cx + 2, cy + 124, 26, 16, 11, rng))
    out = over(out, spray(ch, BLOOD, rng, 1.8, 4.5, 0.32, 0.16, 5, 16, 3.0))
    # claw strokes raked down beside the target, soot
    cl = claw_masks(H, W, W * 0.05, H * 0.1, 22, 160, 3, 17, 10, rng)
    cr = claw_masks(H, W, W * 0.83, H * 0.08, -18, 170, 3, 17, 10, rng)
    out = over(spray(np.maximum(cl, cr), SOOT, rng, 1.8, 4, 0.3, 0.16, 5, 20, 3.0), out)
    return out


def lure_1(art, rng):
    """A bullseye of soot and blood rings with the raider boot stamped over it, claw rakes and a hooked arrow into the floor."""
    H, W = 256, 384
    out = empty(H, W)
    cx, cy = W * 0.4, H * 0.45
    # three rings, alternating soot and blood, each a single fast pass with its gap in a different place
    for (rx, wd, col, gap) in ((108, 17, SOOT, 0.9), (76, 14, BLOOD, 3.6), (44, 12, SOOT, 5.4)):
        m = ring_mask(H, W, cx, cy, rx, rx * 0.95, wd, rng, gap, gap + 2 * np.pi - 0.45)
        out = over(out, spray(m, col, rng, 2.0, 4.5, 0.3, 0.18, 4, 26, 3.2))
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    dot = (np.hypot(xx - cx, yy - cy) < 16).astype(float)
    out = over(out, spray(blur(dot, 1), BLOOD, rng, 2.5, 3.5, 0.3, 0.15, 2, 18, 3.0))
    # the raider's boot as the glyph paints it (its trail of footprints cropped off), with a bone rim, stamped over the rings
    bt = art['raider_0'].copy()
    bt[:, 204:, 3] = 0
    b = fit(bt, H, W, 0.58, cx=cx + 10, cy=cy - 6, angle=-0.08)
    bm = solid(blur(b[..., 3], 1.6), 0.4, 0.6)
    out = over(out, spray(dilate(bm, 6), BONE, rng, 1.4, 3, 0.25, 0.14, 2, 14, 2.6))
    b = warp(b, rng, 1.2, 30)
    b[..., 3] = np.maximum(b[..., 3], bm * 0.92)
    out = over(out, streaks(b, rng, 0.08))
    # claw rakes slashing across the right side
    cl = claw_masks(H, W, W * 0.7, H * 0.04, 40, 118, 4, 16, 11, rng)
    out = over(out, spray(cl, BLOOD, rng, 1.8, 4, 0.3, 0.16, 6, 26, 3.2))
    # hooked arrow: from the rakes down to the floor
    pts = [(W * 0.9 - 10 * np.sin(t * 2.2), H * 0.58 + (H * 0.34) * t) for t in np.linspace(0, 1, 10)]
    shaft = var_stroke(H, W, jitter_path(pts, rng, 0.6), np.linspace(14, 12, 10))
    tipx, tipy = pts[-1]
    im = Image.new('L', (W * 2, H * 2), 0)
    tri = [(tipx - 24, tipy - 24), (tipx + 22, tipy - 22), (tipx + 1, tipy + 10)]
    ImageDraw.Draw(im).polygon([(px * 2, py * 2) for px, py in tri], fill=255)
    head = np.asarray(im.resize((W, H), Image.LANCZOS)).astype(float) / 255
    out = over(out, spray(np.maximum(shaft, head), SOOT, rng, 1.8, 4, 0.3, 0.16, 3, 10, 2.6))
    return out


# ───────────────────────────── the plan: one technique per mark ─────────────────────────────

def G(name):
    return 'RM_Graffiti_Glyph_' + name


PLAN = [
    # (folder, technique, kwargs)
    (G('AnimalPersonhood'), 'poster', dict(ink2=BLUE, ink1=SOOT, mirror=True)),
    (G('Blindsight'), 'dropshadow', dict(shadow=OXBLOOD, face=CHALK, edge=CHALK, mirror=True)),
    (G('Bloodfeeding'), 'dropshadow', dict(shadow=SOOT, face=BLOOD, edge=CHALK, mirror=True)),
    (G('Cannibal'), 'poster', dict(ink2=BLOOD, ink1=SOOT, mirror=True)),
    (G('Collectivist'), 'poster', dict(ink2=OCHRE, ink1=SOOT, mirror=True)),
    # Darkness: its second look is a drawing of its own since 0.3.11 (manifest.py, darkness_1); derived, it read as meat or a skull.
    (G('FemaleSupremacy'), 'poster', dict(ink2=VIOLET, ink1=SOOT)),
    (G('FleshPurity'), 'poster', dict(ink2=BLOOD, ink1=SOOT, mirror=True)),
    (G('Guilty'), 'outline', dict(line=(200, 200, 196), fill=(70, 70, 70), width=5, hatch=True, mirror=True, inner_detail=0.9)),
    (G('HighLife'), 'offset', dict(ink1=VIOLET, ink2=CHALK, mirror=True)),
    (G('HumanPrimacy'), 'negative', dict(block=OCHRE, pad=16, mirror=True, angle=-0.15)),
    (G('Individualist'), 'dropshadow', dict(shadow=SOOT, face=BLUE, edge=CHALK, mirror=True)),
    (G('Inhuman'), 'dropshadow', dict(shadow=SOOT, face=VIOLET, edge=CHALK, mirror=True, angle=0.2)),
    (G('Loyalist'), 'negative', dict(pale=True, pad=14, mirror=True)),
    (G('MaleSupremacy'), 'poster', dict(ink2=RUST, ink1=SOOT, mirror=True)),
    (G('NaturePrimacy'), 'dropshadow', dict(shadow=SOOT, face=OXIDE, edge=LIME, mirror=True)),
    (G('Nudism'), 'outline', dict(pale=True, line=CHALK, fill=LIME, width=6, hatch=True, mirror=True, simplify=1.5)),
    (G('PainIsVirtue'), 'dropshadow', dict(shadow=SOOT, face=BLOOD, edge=CHALK, mirror=True, angle=0.15)),
    (G('Proselytizer'), 'outline', dict(line=SOOT, fill=OCHRE, fill_alpha=0.9, width=6, hatch=False, inner_detail=1.0, mirror=True, simplify=1.2)),
    (G('Raider'), 'poster', dict(ink2=RUST, ink1=SOOT, mirror=True)),
    (G('Rancher'), 'negative', dict(block=SOOT, pad=12, mirror=True)),
    (G('Ritualist'), 'poster', dict(ink2=ORANGE, ink1=SOOT, mirror=True)),
    (G('Shipborn'), 'dropshadow', dict(shadow=BLUE, face=CHALK, edge=CHALK, mirror=True)),
    (G('Supremacist'), 'negative', dict(block=OXBLOOD, pad=14, mirror=True)),
    (G('Transhumanist'), 'poster', dict(ink2=BLUE, ink1=SOOT, mirror=True)),
    (G('TreeConnection'), 'dropshadow', dict(shadow=BLUE, face=CHALK, edge=CHALK, mirror=True)),
    (G('Tunneler'), 'outline', dict(line=SOOT, fill=OCHRE, fill_alpha=0.55, width=6, hatch=False, inner_detail=1.0, mirror=True)),
    ('RM_Graffiti_Paste_Gig', 'gig', {}),
    ('RM_Graffiti_Stencil_Crown', 'crown', {}),
    ('RM_Graffiti_Stencil_Fist', 'negative', dict(pale=True, pad=14, mirror=True)),
    ('RM_Graffiti_Stencil_Gear', 'gear', {}),
    ('RM_Graffiti_SigilFrame_Halo', 'halo', {}),
    ('RM_Graffiti_SigilFrame_DripFrame', 'drip', {}),
    ('RM_Graffiti_SigilFrame_StencilBox', 'box', {}),
]

TECH = {
    'poster': t_poster, 'negative': t_negative, 'outline': t_outline, 'dropshadow': t_dropshadow, 'offset': t_offset,
    'gig': gig_swap, 'crown': crown_negative, 'gear': gear_run, 'halo': frame_halo, 'drip': frame_drip, 'box': frame_box,
}

LURE = 'RM_Graffiti_RaiderLure'


def seed_of(name):
    return zlib.crc32(name.encode()) & 0xFFFFFFFF


def first_png(folder):
    d = os.path.join(ART, folder)
    fs = sorted(f for f in os.listdir(d) if f.endswith('_0.png'))
    return os.path.join(d, fs[0])


def make_one(folder, tech, kw):
    p0 = first_png(folder)
    src = load(p0)
    rng = np.random.default_rng(seed_of(folder))
    out = TECH[tech](src, rng, **kw)
    assert out.shape == src.shape, (folder, out.shape, src.shape)
    p1 = p0[:-6] + '_1.png'
    save(out, p1)
    return p0, p1


def make_lure():
    art = {
        'warn_2': load(os.path.join(ART, 'RM_Graffiti_WarningGlyph', 'warn_2.png')),
        'raider_0': load(os.path.join(ART, G('Raider'), 'raider_0.png')),
    }
    d = os.path.join(ART, LURE)
    os.makedirs(d, exist_ok=True)
    paths = []
    for i, fn in enumerate((lure_0, lure_1)):
        out = fn(art, np.random.default_rng(seed_of(LURE) + i))
        p = os.path.join(d, 'lure_%d.png' % i)
        save(out, p)
        paths.append(p)
    return paths


# ───────────────────────────── review sheets ─────────────────────────────

WALLS = [('steel', (120, 125, 130)), ('wood', (120, 85, 55)), ('sandstone', (190, 170, 140))]
PALE = {'RM_Graffiti_Stencil_Fist', 'RM_Graffiti_Stencil_Gear', G('Nudism'), G('Loyalist'), 'RM_Graffiti_SigilFrame_DripFrame',
        G('Guilty'), 'RM_Graffiti_SigilFrame_Halo'}
TINTS = [(200, 60, 50), (60, 140, 160)]


def on_wall(img, wall, tint=None, w64=None):
    im = img
    if tint is not None:
        a = np.asarray(im).astype(float)
        a[..., :3] *= np.array(tint, float)[None, None, :] / 255
        im = Image.fromarray(a.astype(np.uint8), 'RGBA')
    if w64:
        h = int(round(im.size[1] * w64 / im.size[0]))
        im = im.resize((w64, h), Image.LANCZOS)
    bg = Image.new('RGBA', im.size, wall + (255,))
    rng = np.random.default_rng(1)
    n = (rng.random((im.size[1], im.size[0])) * 14 - 7)
    b = np.clip(np.asarray(bg).astype(float) + n[..., None] * np.array([1, 1, 1, 0]), 0, 255).astype(np.uint8)
    bg = Image.fromarray(b, 'RGBA')
    return Image.alpha_composite(bg, im).convert('RGB')


def sheet_rows(pairs, out_path, label_w=130):
    """Each row: label | _0 and _1 at 256 px tall over steel | then 64 px wide over three walls (+ pigment tints for pale
    drawings), the _0 row above the _1 row."""
    rows = []
    for name, p0, p1 in pairs:
        i0, i1 = Image.open(p0).convert('RGBA'), Image.open(p1).convert('RGBA')
        tiles = []
        for im in (i0, i1):
            s = min(256 / im.size[1], 330 / im.size[0])
            tiles.append(on_wall(im.resize((int(im.size[0] * s), int(im.size[1] * s)), Image.LANCZOS), (120, 125, 130)))
        conds = [(w, None) for _, w in WALLS]
        if name in PALE:
            conds += [((120, 125, 130), TINTS[0]), ((190, 170, 140), TINTS[1])]
        smalls = [[on_wall(im, wall, tint, 64) for wall, tint in conds] for im in (i0, i1)]
        rows.append((name, tiles, smalls))
    W = 1400
    rh = 264
    S = Image.new('RGB', (W, rh * len(rows) + 4), (40, 40, 40))
    d = ImageDraw.Draw(S)
    for r, (name, tiles, smalls) in enumerate(rows):
        y = r * rh + 4
        d.text((4, y + 4), name.replace('RM_Graffiti_', ''), fill=(255, 230, 120))
        d.text((4, y + 20), '_0 | _1 at 256 px;', fill=(180, 180, 180))
        d.text((4, y + 34), 'right: 64 px wide,', fill=(180, 180, 180))
        d.text((4, y + 48), 'top _0, bottom _1', fill=(180, 180, 180))
        x = label_w
        for t in tiles:
            S.paste(t, (x, y))
            x += t.size[0] + 6
        x += 14
        for k, line in enumerate(smalls):
            xx = x
            for t in line:
                S.paste(t, (xx, y + 30 + k * 100))
                xx += t.size[0] + 4
    S.save(out_path)


def lure_sheet(paths, out_path):
    W = 1400
    S = Image.new('RGB', (W, 560), (40, 40, 40))
    d = ImageDraw.Draw(S)
    x = 4
    for p in paths:
        im = Image.open(p).convert('RGBA')
        for k, (_, wall) in enumerate(WALLS[:1]):
            S.paste(on_wall(im, wall), (x, 20))
        x += im.size[0] + 8
    warn = Image.open(os.path.join(ART, 'RM_Graffiti_WarningGlyph', 'warn_2.png')).convert('RGBA')
    S.paste(on_wall(warn, (120, 125, 130)), (x, 20))
    d.text((4, 4), 'lure_0 | lure_1 | (for comparison: warn_2) at full size over steel; below: 96 px wide (1.5 cells) over three walls',
           fill=(255, 230, 120))
    x, y = 4, 300
    for p in paths + [os.path.join(ART, 'RM_Graffiti_WarningGlyph', 'warn_2.png')]:
        im = Image.open(p).convert('RGBA')
        for _, wall in WALLS:
            w = 96 if 'lure' in p else 77
            t = on_wall(im, wall, None, w)
            S.paste(t, (x, y))
            x += t.size[0] + 4
        x += 20
    # in context: lure at 96 px on a strip of wall next to warning glyphs at 64 px
    y = 400
    x = 4
    for _, wall in WALLS:
        strip = Image.new('RGB', (420, 70), wall)
        sx = 4
        for p in (os.path.join(ART, 'RM_Graffiti_WarningGlyph', 'warn_0.png'), paths[0],
                  os.path.join(ART, 'RM_Graffiti_WarningGlyph', 'warn_2.png'), paths[1]):
            im = Image.open(p).convert('RGBA')
            w = 96 if 'lure' in p else 77
            t = on_wall(im, wall, None, w)
            strip.paste(t, (sx, 2))
            sx += t.size[0] + 6
        S.paste(strip, (x, y))
        x += 430
    d.text((4, 386), 'in a row on each wall: warn_0, lure_0, warn_2, lure_1', fill=(180, 180, 180))
    S.save(out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default=None)
    ap.add_argument('--sheets', default=None)
    ap.add_argument('--no-lure', action='store_true')
    args = ap.parse_args()
    done = []
    for folder, tech, kw in PLAN:
        if args.only and args.only not in folder:
            continue
        p0, p1 = make_one(folder, tech, kw)
        done.append((folder, p0, p1))
        print('wrote', p1, '(%s)' % tech)
    lp = []
    if not args.no_lure and (not args.only or args.only in LURE):
        lp = make_lure()
        for p in lp:
            print('wrote', p)
    if args.sheets:
        os.makedirs(args.sheets, exist_ok=True)
        per = 5
        for i in range(0, len(done), per):
            sheet_rows(done[i:i + per], os.path.join(args.sheets, 'second_looks_%d.png' % (i // per + 1)))
        if lp:
            lure_sheet(lp, os.path.join(args.sheets, 'lure.png'))


if __name__ == '__main__':
    main()
