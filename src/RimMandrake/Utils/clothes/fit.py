#!/usr/bin/env python3
"""fit.py: a painted sheet becomes the game's worn pictures: three facings, every body type, with the tint mask.

    python3 src/RimMandrake/Utils/clothes/fit.py <slug>... [--v v1] [--out <Textures folder>]
    python3 src/RimMandrake/Utils/clothes/fit.py all                 every look, on 8 processors
    python3 src/RimMandrake/Utils/clothes/fit.py --install           what is fitted goes into the mod Painted Clothes
    python3 src/RimMandrake/Utils/clothes/fit.py own | --install-own the same for our own garments (own_looks.py), into the mod RimStarWars: Garments

The painting is laid back on the 512 canvas through the window of its guide and set level with the game's own picture of the body it
was painted for. For another body it follows the way that the game's own picture goes from the first body to that body, row by row:
wide moves only, so that a frayed hem stays frayed and a collar tip never grows into a horn. The middle of a row keeps its scale (a
button stays round, a collar keeps its width under a head that has one size for every body); the flanks take up the difference.
Coloured parts (straps, buckles) are left out of the mask `_<facing>m`, so that the colour of the stuff dyes the cloth alone.
"""
from __future__ import annotations
import argparse, io, json, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as N
sys.path.insert(0, str(Path(__file__).parent))
from looks import LOOKS, VERSION, version
from own_cuts import between, body_mask as torso, shape, stiff, SHOULDERS
from own_looks import OWN
from orders import ALL, QUEUE, VIEWS, WORK, body_mask, garments, vest
from unline import unline

S = 512
ADULT = ("Male", "Female", "Thin", "Fat", "Hulk")


def pre(a):
    p = a.astype(np.float32).copy(); p[..., :3] *= p[..., 3:] / 255; return p


def unpre(p):
    o = p.copy(); o[..., :3] = np.where(p[..., 3:] > .5, p[..., :3] * 255 / np.maximum(p[..., 3:], .5), 0); return np.clip(o, 0, 255)


def cells(render, window):
    """The three paintings of the top row, each on its 512 canvas (premultiplied)."""
    a = np.asarray(Image.open(render).convert("RGBA").resize((1536, 1024), Image.LANCZOS)).copy()
    a[a[..., 3] < 10] = 0
    lab, n = N.label(a[..., 3] > 60)
    x0, y0, side = window
    out = {}
    boxes = N.find_objects(lab)
    cent = N.center_of_mass(lab > 0, lab, range(1, n + 1)) if n else []
    for c, v in enumerate(VIEWS):
        ids = [i + 1 for i, (y, x) in enumerate(cent) if y < 505 and int(x // 512) == c and (lab[boxes[i]] == i + 1).sum() > 60]
        if not ids:
            continue
        keep = N.binary_dilation(np.isin(lab, ids), iterations=2)
        q = pre(np.where(keep[..., None], a, 0))
        # the cell, with room round it, scaled to the canvas in one step
        k = side / 512
        pad = 40
        sub = np.zeros((512 + 2 * pad, 512 + 2 * pad, 4), np.float32)
        ys, ye = 0, min(1024, 512 + pad)
        xs, xe = max(0, c * 512 - pad), min(1536, c * 512 + 512 + pad)
        sub[pad:pad + ye - ys, xs - (c * 512 - pad):xs - (c * 512 - pad) + xe - xs] = q[ys:ye, xs:xe]
        wh = round(sub.shape[0] * k)
        small = np.dstack([np.asarray(Image.fromarray(sub[..., i]).resize((wh, wh), Image.LANCZOS)) for i in range(4)])
        can = np.zeros((S, S, 4), np.float32)
        ox, oy = round(x0 - pad * k), round(y0 - pad * k)
        sx0, sy0 = max(0, -ox), max(0, -oy)
        w, h = min(S - max(0, ox), wh - sx0), min(S - max(0, oy), wh - sy0)
        can[max(0, oy):max(0, oy) + h, max(0, ox):max(0, ox) + w] = small[sy0:sy0 + h, sx0:sx0 + w]
        out[v] = np.clip(can, 0, 255)
    return out


def spans(m, soft=2.):
    ys = np.where(m.sum(1) > 2)[0]
    y0, y1 = ys[0], ys[-1]
    e = np.array([np.where(m[y])[0][[0, -1]] if m[y].any() else (np.nan, np.nan) for y in range(y0, y1 + 1)], float)
    for i in (0, 1):
        ok = ~np.isnan(e[:, i]); e[:, i] = np.interp(np.arange(len(e)), np.where(ok)[0], e[ok, i])
    return y0, y1, N.gaussian_filter1d(e, soft, axis=0, mode="nearest")


def centre(e, axis):
    """The line of each row that does not move: the body's middle, or the garment's own middle where that lies beside it."""
    mid, w = e.mean(1), e[:, 1] - e[:, 0]
    c = np.clip(axis, e[:, 0] + .3 * w, e[:, 1] - .3 * w) if axis is not None else mid
    return N.gaussian_filter1d(c, 8, mode="nearest")


def level(p, target):
    """The painting on the place and size of the game's picture: one shift and one scale for each axis, and only where that fits better."""
    def box(m): return [np.searchsorted(np.cumsum(m.sum(k)) / m.sum(), q) for k in (0, 1) for q in (.02, .98)]
    a = p[..., 3] > 128; ax0, ax1, ay0, ay1 = box(a); bx0, bx1, by0, by1 = box(target)
    kx, ky = (np.clip((a1 - a0) / max(1, b1 - b0), .88, 1.14) for a0, a1, b0, b1 in ((ax0, ax1, bx0, bx1), (ay0, ay1, by0, by1)))
    m, o = (ky, kx), ((ay0 + ay1) / 2 - ky * (by0 + by1) / 2, (ax0 + ax1) / 2 - kx * (bx0 + bx1) / 2)
    q = np.dstack([N.affine_transform(p[..., i], m, o, order=1) for i in range(4)])
    iou = lambda g: (g & target).sum() / max(1, (g | target).sum())
    return q if iou(q[..., 3] > 128) > iou(a) + .004 else p


def warp(p, first, target, soft, axis, keep=.55):
    """The painting p (premultiplied, 512) from the outline of the body it was painted for to the outline of another body (masks)."""
    def wide(sp):                          # the width of the body of the garment: a tip at the neck or a rag at the hem is no width
        e = N.median_filter(sp[2], (31, 1), mode="nearest"); k = max(1, len(e) // 9); e[:k] = e[k]; e[-k:] = e[-k - 1]; return sp[0], sp[1], e
    y0, y1, e0 = wide(spans(first))
    t0, t1, e1 = wide(spans(target))
    ry = (np.arange(S) - t0) / max(1, t1 - t0)
    rs = np.clip(ry, 0, 1) * (len(e0) - 1); rt = np.clip(np.arange(S) - t0, 0, len(e1) - 1)
    at = lambda arr, r: np.interp(r, np.arange(len(arr)), arr)
    s = np.stack([at(e0[:, 0], rs), at(e0[:, 1], rs)], 1)
    t = np.stack([at(e1[:, 0], rt), at(e1[:, 1], rt)], 1)
    d = N.gaussian_filter1d(t - s, soft, axis=0, mode="nearest")     # only the wide difference: the painted edge keeps its frays
    t = s + d
    cs, ct = centre(s, axis), centre(t, axis)
    x = np.arange(S, dtype=float)[None].repeat(S, 0)
    sx = np.zeros((S, S))
    w = np.clip(1 - np.clip(ry, 0, 1) * (1 - keep), 0, 1)
    for side in (0, 1):
        hs, ht = np.maximum(np.abs(s[:, side] - cs), 4), np.maximum(np.abs(t[:, side] - ct), 4)
        m = 1 + (ht / hs - 1) * w
        pw = np.where(m > 1.01, np.minimum(2.2, .8 * m / np.maximum(m - 1, 1e-3)), 2.2)
        dx = np.abs(x - ct[:, None]); u = dx / ht[:, None]
        g = m[:, None] * np.minimum(u, 1) + (1 - m[:, None]) * np.minimum(u, 1) ** pw[:, None]
        g = np.where(u > 1, 1 + (u - 1) * np.clip(ht / hs, .8, 1.25)[:, None], g) * hs[:, None]        # past the edge: one to one
        on = (x < ct[:, None]) if side == 0 else (x >= ct[:, None])
        sx = np.where(on, cs[:, None] + (-g if side == 0 else g), sx)
    kv = (y1 - y0) / max(1, t1 - t0)
    sy = np.where(ry < 0, y0 + (ry * (t1 - t0)), np.where(ry > 1, y1 + (ry - 1) * (t1 - t0), y0 + ry * (t1 - t0) * kv))[:, None].repeat(S, 1)
    return np.dstack([N.map_coordinates(p[..., i], (sy, sx), order=1, mode="constant") for i in range(4)])


def warmth(p):
    """How much hue the cloth itself has in this view."""
    a = unpre(p); rgb = a[..., :3]; mx, mn = rgb.max(2), rgb.min(2)
    on = (a[..., 3] > 200) & (rgb @ np.array([.299, .587, .114], np.float32) > 110)
    return float(np.median(((mx - mn) / np.maximum(mx, 24))[on])) if on.any() else 0.


def finish(p, look, facing, usual):
    """Premultiplied painting -> the picture and its mask. Pale cloth to one brightness, folds a little stronger, no hue in what is dyed."""
    a = unpre(p); al = a[..., 3]
    a[..., 3] = np.where(al > 24, al, 0)
    rgb = a[..., :3]; on = al > 200
    lum = rgb @ np.array([.299, .587, .114], np.float32)
    mx, mn = rgb.max(2), rgb.min(2); sat = (mx - mn) / np.maximum(mx, 24)
    if look.get("colour"):                 # a thing with a colour of its own: the whole of it takes a dye, as in the game
        tint = np.ones_like(lum)
        if look.get("light"): rgb = np.clip(rgb * (look["light"] / np.percentile(lum[on], 85)), 0, 250)      # the game's picture is pale, so that a dark dye leaves it readable
    else:
        # `usual`: a warm grey is still cloth, and a strap stands out from it
        tint = 1 - np.clip((sat - usual - .11) / .08, 0, 1)
        dark = np.clip((95 - lum) / 30, 0, 1) if look.get("dark_parts") else 0
        tint = np.minimum(tint, 1 - dark)
        tint = N.gaussian_filter(N.grey_closing(N.grey_opening(tint, 3), 5), .8)
        cloth = on & (tint > .8)
        if cloth.sum() > 200:
            top = np.percentile(lum[cloth], look.get("pct", 80)); k = look.get("light", 236) / top
            base = N.gaussian_filter(np.where(on, lum, 0), 14) / np.maximum(N.gaussian_filter(on.astype(np.float32), 14), 1e-3)
            g = np.clip((base + (lum - base) * look.get("folds", 1.25)) * k, 10, 253)
            rgb = rgb * (1 - tint[..., None]) + g[..., None] * tint[..., None]
    edge = np.clip(N.distance_transform_edt(al > 128) / 4.5, 0, 1)
    rgb = rgb * (.74 + .26 * edge)[..., None]
    out = np.dstack([np.clip(rgb, 0, 255), a[..., 3]]).astype(np.uint8)
    # the colour runs a little past the edge, so that a smaller mip never mixes black in
    near = N.distance_transform_edt(al <= 128, return_indices=True)[1]
    bleed = out[near[0], near[1], :3]; out[..., :3] = np.where(al[..., None] <= 128, bleed, out[..., :3])
    mask = np.zeros((S, S, 4), np.uint8); mask[..., 0] = np.clip(tint * 255, 0, 255); mask[..., 3] = 255
    return Image.fromarray(out, "RGBA"), (None if tint.min() > .5 else Image.fromarray(mask, "RGBA"))


def cover(q, target, body):
    """No rim of skin beside a garment that the game's picture closes: the cloth runs on to the body's edge."""
    g = q[..., 3] > 128
    d, (iy, ix) = N.distance_transform_edt(~g, return_indices=True)
    gap = N.binary_dilation(target, iterations=4) & N.binary_dilation(body, iterations=2) & ~g & (d < 14)
    if gap.any():
        solid = N.binary_erosion(g, iterations=2)
        iy, ix = N.distance_transform_edt(~solid, return_indices=True)[1]
        w = np.clip(N.gaussian_filter(gap.astype(np.float32), 1.) * 1.6, 0, 1)[..., None]
        q = np.maximum(q * (1 - w) + q[iy, ix] * w, np.where(gap[..., None], q[iy, ix], 0) * w)
    return q


def to_front(q, body):
    """From the side: a garment that is closed in front reaches the front of the chest, also where the game's picture stops short of it."""
    g = q[..., 3] > 128; both = g.any(1) & body.any(1); rows = np.where(both)[0]
    if len(rows) < 20: return q
    last = lambda m: S - 1 - np.argmax(m[:, ::-1], 1)
    r = np.arange(S); edge, need = (np.interp(r, rows, v[rows].astype(float)) for v in (last(g), np.clip(last(body) + 2 - last(g), 0, 48)))
    need = N.gaussian_filter1d(np.where(both, need, 0), 5); mid = 256.
    k = (edge - mid) / np.maximum(edge + need - mid, 1); k = np.where(edge > mid + 20, k, 1.)
    x = np.broadcast_to(np.arange(S, dtype=float), (S, S)); y = np.broadcast_to(r[:, None], (S, S))
    sx = np.where(x > mid, mid + (x - mid) * k[:, None], x)
    return np.dstack([N.map_coordinates(q[..., i], (y, sx), order=1, mode="constant") for i in range(4)])


def lower(q, by):
    """From behind: a cape or collar that would hide half of the head lies lower; under the shoulders nothing moves."""
    top = np.where((q[..., 3] > 128).any(1))[0][0]; r = np.interp(np.arange(S), [0, top + by, top + by + 90, S - 1], [0, top, top + by + 90, S - 1])
    y, x = np.broadcast_to(r[:, None], (S, S)), np.broadcast_to(np.arange(S)[None], (S, S))
    return np.dstack([N.map_coordinates(q[..., i], (y, x), order=1, mode="constant") for i in range(4)])


def hollow(q):
    """The dark hole of a collar in a back view, and the far rim above it, go: the head stands there."""
    a = unpre(q); y, x = np.mgrid[0:S, 0:S]
    dark = N.binary_opening((a[..., :3].max(2) < 62) & (a[..., 3] > 128) & (y < 200) & (abs(x - 256) < 90), iterations=2)
    lab, n = N.label(dark)
    if not n: return q
    big = 1 + int(np.argmax(N.sum(dark, lab, range(1, n + 1))))
    hole = N.binary_dilation(lab == big, iterations=2)
    return q * (1 - N.gaussian_filter((np.cumsum(hole[::-1], 0)[::-1] > 0).astype(np.float32), .8))[..., None]


def outline(look, pics, body, facing):
    """The shape that a painting is fitted to: the game's own picture without its line, or our own cut."""
    if look.get("cut"): return shape(look["cut"], body, facing)
    if look.get("own_cut"): return vest(body, facing)
    return np.asarray(unline(Image.open(pics[facing]["file"]), S)[0])[..., 3] > 127


def fit(slug, v, out, g=None):
    look = ALL[slug]; g = g or garments(); r = g[look["name"]]
    if look.get("cut") and not look.get("head"): return fit_own(slug, v, Path(out), r["path"])
    said, masks, sheets = [], [], {}
    for own in ("", *ADULT):               # one painting for every body, and a painting of its own for a body that has one
        i = f"clothes_{slug}{'_' + own.lower() if own else ''}_{VERSION.get(f'{slug}@{own}', v)}"
        render = QUEUE / "_artsrc" / i / f"{i}.png"
        if own and not render.exists(): continue
        info = json.loads((WORK / "guides" / f"{i}.json").read_text()); c = cells(render, info["window"]); sheets[own] = (c, info["body"], min(map(warmth, c.values())))
    for body, pics in r["pictures"].items():
        c, painted, usual = sheets.get(body) or sheets[""]
        for facing in VIEWS:
            if facing not in pics:
                continue
            if facing not in c:
                said.append(f"{facing}: no painting"); continue
            t = outline(look, pics, body, facing)
            same = body == painted
            axis = None if facing == "east" else 256
            first = outline(look, r["pictures"][painted], painted, facing)
            q = level(c[facing], first)
            if not same: q = warp(q, first, t, 16, axis)
            bm = body_mask(body, facing) if body else None
            if bm is not None and facing == "east" and look.get("closed"): q = to_front(q, bm)
            if bm is not None and not look.get("net"): q = cover(q, t, bm)
            if facing == "north" and look.get("low_back"): q = lower(q, look["low_back"])
            if facing == "north" and look.get("hollow") and body in ("Fat", "Hulk"): q = hollow(q)
            im, mask = finish(q, look, facing, usual)
            if bm is not None and not look.get("net"):
                im = solid(im, bm)
                if not look.get("own_cut"): im, mask = rim((im, mask), bm)
            f = Path(out) / f"{r['path']}{'_' + body if body else ''}_{facing}.png"
            f.parent.mkdir(parents=True, exist_ok=True)
            im.save(f, optimize=True)
            masks.append((f.with_name(f.stem + "m.png"), mask))
            got = np.asarray(im)[..., 3] > 127
            said.append(f"{facing[0]}{body[:1]} {(got & t).sum() / (got | t).sum():.2f}")
    for m, mask in masks:                  # for every facing or for none: the game lends a missing mask from another facing
        if any(x for _, x in masks): (mask or Image.new("RGB", (8, 8), (255, 0, 0))).convert("RGB").save(m, optimize=True)
        elif m.exists(): m.unlink()
    return said


def fit_own(slug, v, out, path):
    """A garment of our own on the body: its outline is drawn in the measure of the body, so the painting goes from body to body by the same measure,
    what stands above the shoulders too. The painted people of the mod Faces get theirs from the painting itself, in one step."""
    look = OWN[slug]; i = f"clothes_{slug}_{v}"; info = json.loads((WORK / "guides" / f"{i}.json").read_text()); first = info["body"]
    c = cells(QUEUE / "_artsrc" / i / f"{i}.png", info["window"]); usual = min(map(warmth, c.values())); said, done = [], []
    for facing in VIEWS:
        if facing not in c: said.append(f"{facing}: no painting"); continue
        p = level(c[facing], shape(look["cut"], first, facing))
        for body in ADULT:
            for faces in (False, True):
                if faces and body_mask(body, facing, True) is None: continue
                pair = (first, facing), (body, facing, faces); at = stiff(look["stiff"], *pair) if look.get("stiff") else between(*pair, SHOULDERS.get(look["cut"], ""))
                q = p if (body, faces) == (first, False) else np.dstack([N.map_coordinates(p[..., k], at, order=1, mode="constant") for k in range(4)])
                t, bm = shape(look["cut"], body, facing, faces), torso(body, facing, faces)
                if not look.get("net") and not look.get("stiff"): q = cover(q, t, bm)
                im, mask = finish(q, look, facing, usual)
                if not look.get("net"): im = solid(im, bm)
                f = out / (SLIM if faces else "") / f"{path}_{body}_{facing}.png"; f.parent.mkdir(parents=True, exist_ok=True); im.save(f, optimize=True); done.append((f.with_name(f.stem + "m.png"), mask))
                got = np.asarray(im)[..., 3] > 127
                if not faces: said.append(f"{facing[0]}{body[:1]} {(got & t).sum() / (got | t).sum():.2f}")
    for m, mask in done:
        if any(x for _, x in done) or not look.get("colour"): (mask or Image.new("RGB", (8, 8), (255, 0, 0))).convert("RGB").save(m, optimize=True)
        elif m.exists(): m.unlink()
    return said


def solid(im, body):
    """No half-clear patch in the cloth: skin would show through it. The soft outer edge stays."""
    a = np.asarray(im).copy(); half = (a[..., 3] > 24) & (a[..., 3] < 250) & N.binary_erosion(body, iterations=3)
    patch = N.binary_dilation(N.binary_opening(half, np.ones((4, 4))), iterations=3) & half
    a[..., 3][patch] = 255
    return Image.fromarray(a, "RGBA")


def rim(pics, body):
    """pics: a finished picture and its mask. Where a narrow strip of skin is left between the cloth and the outside of the body, the cloth runs on over it.
    A neckline, an open front, the belly under a short jacket and a garment that is only straps keep their skin."""
    a = np.asarray(pics[0].convert("RGBA").resize((S, S), Image.LANCZOS)); g = a[..., 3] > 128
    if (g & body).sum() < .55 * body.sum(): return pics
    bare = body & ~g; y, x = np.mgrid[-5:6, -5:6]; wide = N.binary_opening(bare, x * x + y * y <= 25)
    rows = np.where(body.any(1))[0]; down = (np.arange(S)[:, None] - rows[0]) / (rows[-1] - rows[0])
    strip = bare & ~wide & (N.distance_transform_edt(~g) < 12) & (down > .25)
    lab, n = N.label(N.binary_propagation(N.binary_opening(strip), mask=strip), np.ones((3, 3)))        # a hair's width alone is none; beside a strip it is its end
    if not n: return pics
    belly = lab[N.binary_dilation(wide, iterations=2) & (down > .7)]
    thin = np.isin(lab, np.setdiff1d(lab[N.binary_dilation(~body, iterations=2)], np.append(belly, 0)))
    gap = N.binary_dilation(thin, iterations=2) & N.binary_dilation(body) & ~g
    iy, ix = N.distance_transform_edt(~N.binary_erosion(g, iterations=5), return_indices=True)[1]
    soft = np.clip(N.gaussian_filter(gap.astype(np.float32), 1.) * 1.6, 0, 1)[..., None]
    out = []
    for i, p in enumerate(pics):
        if p is None: out.append(None); continue
        b = np.asarray(p.convert("RGBA").resize((S, S), Image.LANCZOS)).astype(np.float32); q = b[iy, ix]
        if i == 0: q = pre(q); c = unpre(np.maximum(pre(b) * (1 - soft) + q * soft, 0))
        else: c = b * (1 - soft) + q * soft
        out.append(Image.fromarray(np.clip(c, 0, 255).astype(np.uint8), "RGBA").convert(p.mode))
    return out


SLIM = "OnPaintedBodies"                    # the clothes once more for the painted people of the mod Faces: slimmer bodies, eyes higher in the head
DOWN = dict(Female=26, Thin=20)              # by how much their shoulders lie lower than on the game's bodies
EYES, BROWS, GAME_EYES = 245, 224, 285                      # of those heads, on the canvas of a hat


def remap(im, sy, sx):
    """A finished picture (or its mask) taken from other places of itself."""
    p = np.asarray(im.convert("RGBA").resize((S, S), Image.LANCZOS)).astype(np.float32)
    q = np.dstack([N.map_coordinates(ch, (sy, sx), order=1, mode="nearest") for ch in np.moveaxis(p, 2, 0)])
    return Image.fromarray(np.clip(q, 0, 255).astype(np.uint8), "RGBA").convert(im.mode)


def right(im):
    """The last painted column of each row, -1 where the row is empty."""
    on = np.asarray(im.convert("RGBA").resize((S, S), Image.LANCZOS))[..., 3] > 128
    return np.where(on.any(1), S - 1 - np.argmax(on[:, ::-1], 1), -1)


def forward(side, front, sy):
    """A mask or helmet that covers the nose in front covers it from the side too: painted faces have a longer nose than the game's.
    -> the x to read for each x of the new side view, or None when nothing sticks out."""
    on = np.asarray(front.convert("RGBA").resize((S, S), Image.LANCZOS))[..., 3] > 128; at = np.arange(S) if sy is None else np.clip(sy, 0, S - 1).astype(int)
    if on[at[285:305], 250:262].mean() < .5: return None
    face = np.max([right(Image.open(Path(__file__).parent / "people" / f"{w}_bald_east.png")) for w in ("man", "woman")], 0)
    g = right(side)[at]; rows = np.arange(246, 346); rows = rows[g[rows] > 300]
    if not len(rows) or g[320] < 300: return None             # a band over the eyes alone goes round the head
    y = rows[np.argmax(face[rows] - g[rows])]; d = float(np.clip(face[y] + 5 - g[y], 0, 30)); x = np.arange(S, dtype=float)
    return None if d < 2 else np.where(x > 230, 230 + (x - 230) * (g[y] - 230) / (g[y] + d - 230), x)


def lift(front, top):
    """How a hat goes up on a painted head, from its front view: a hat until the brows show, a helmet or a mask until its opening lies at the eyes.
    top: the highest painted row of the three views (an ear or a horn stands higher from the side). -> the y to read for each y of the new picture, or None when it sits well."""
    on = np.asarray(front.convert("RGBA").resize((S, S), Image.LANCZOS))[..., 3] > 128
    low = np.where(on[:, 200:312].mean(1) > .3)[0][-1]
    eyes = np.hstack([on[:, 208:236], on[:, 278:306]]).mean(1) > .5; k = np.where(eyes)[0]
    if not len(k) or k[0] > EYES: return None                                   # nothing over the eyes: a veil, a collar
    gap = next((y for y in range(max(k[0], 190), S) if not eyes[y]), S); end = next((y for y in range(gap, S) if eyes[y]), S)
    if gap > 320: return None                                                   # closed down to the chin, or a visor
    up = (gap + end) / 2 - EYES if end - gap < 60 else gap - BROWS
    up = float(np.clip(up, 0, 44))
    if up < 5: return None
    y = np.arange(S, dtype=float); new_top = max(4., top - up); start = top - new_top
    if low > 320: return np.interp(y, [0, new_top, gap - up, low, S - 1], [start, top, gap, low, S - 1])      # it covers the chin: that stays covered
    return np.interp(y, [0, new_top, gap - up, S - 1 - up, S - 1], [start, top, gap, S - 1, S - 1])


def on_game_heads(sits, out, path):
    """Our own lenses and masks are drawn for a painted head. They are the second set as they are; the first set is for a head of the game, whose eyes
    lie lower: lenses go down whole, a mask goes down at its upper edge and keeps its place at the chin."""
    n, by = 0, GAME_EYES - EYES
    files = [f for v in VIEWS for f in (out / f"{path}_{v}.png", out / f"{path}_{v}m.png") if f.exists()]
    y, x = np.mgrid[0:S, 0:S]
    for f in files:
        im = Image.open(f); im.load(); o = out / SLIM / f.relative_to(out); o.parent.mkdir(parents=True, exist_ok=True); im.save(o, optimize=True)
        sy = y - by if sits == "eyes" else np.interp(y, [0, 200 + by, 372, S - 1], [0, 200, 372, S - 1])
        remap(im, np.clip(sy, 0, S - 1), x).save(f, optimize=True); n += 1
    return n


def painted_people(slug, out, g=None):
    """The fitted pictures of a look once more: a garment row by row as much narrower as the torso is, a hat higher."""
    look = ALL[slug]; r = (g or garments())[look["name"]]; n = 0
    def put(f, sy, sx, body=None):
        files = [file for file in (f, f.with_name(f.stem + "m.png")) if file.exists()]
        pics = [remap(Image.open(file), sy, sx) for file in files]
        if body is not None: pics = rim(pics, body)
        for file, p in zip(files, pics):
            o = Path(out) / SLIM / file.relative_to(out); o.parent.mkdir(parents=True, exist_ok=True)
            p.save(o, optimize=True); nonlocal n; n += 1
    x = np.broadcast_to(np.arange(S)[None], (S, S)); y = np.broadcast_to(np.arange(S)[:, None], (S, S))
    if look.get("cut") and not look.get("head"): return len(list((Path(out) / SLIM).glob(r["path"] + "_*.png")))      # made by fit_own
    if look.get("sits"): return on_game_heads(look["sits"], Path(out), r["path"])
    if "" in r["pictures"] and (r.get("head") or r["kind"] == "style"):
        ims = {v: Image.open(f) for v in VIEWS if (f := Path(out) / f"{r['path']}_{v}.png").exists()}
        tops = [int(np.where(right(im) >= 0)[0][0]) for im in ims.values() if (right(im) >= 0).any()]
        sy = lift(ims["south"], min(tops)) if "south" in ims else None
        if look.get("on_eyes"): rows = np.where(right(ims["south"]) >= 0)[0]; sy = np.clip(np.arange(S) + rows.mean() - EYES, 0, S - 1)
        sx = forward(ims["east"], ims["south"], sy) if "south" in ims and "east" in ims else None
        for facing in ims:                   # all three views or none
            f = Path(out) / f"{r['path']}_{facing}.png"; q = sx if facing == "east" else None; one = sy
            if look.get("nape") and facing == "north":                       # a hood closes the back of the head down to the collar
                mid = np.asarray(ims[facing].convert("RGBA").resize((S, S), Image.LANCZOS))[np.clip(sy, 0, S - 1).astype(int), 256, 3]; end = np.where(mid > 128)[0][-1]; one = np.interp(np.arange(S), [0, 200, max(end, 372), S - 1], [sy[0], sy[200], sy[end], S - 1])
            if sy is not None or sx is not None: put(f, y if one is None else np.broadcast_to(one[:, None], (S, S)), x if q is None else np.broadcast_to(q[None], (S, S)))
            else:
                for o in (Path(out) / SLIM / f.relative_to(out), Path(out) / SLIM / f.with_name(f.stem + "m.png").relative_to(out)): o.unlink(missing_ok=True)
    for body in ADULT:
        for facing in VIEWS:
            f = Path(out) / f"{r['path']}_{body}_{facing}.png"; to = body_mask(body, facing, True)
            if body not in r["pictures"] or not f.exists() or to is None: continue
            (t0, t1, a), (n0, n1, b) = spans(body_mask(body, facing), 3), spans(to, 3)
            wide = lambda y0, e: np.stack([np.interp(np.arange(S), np.arange(len(e)) + y0, e[:, i]) for i in (0, 1)], 1)
            a, b = wide(t0, a), wide(n0, b); half = lambda e: (e[:, 1] - e[:, 0]) / 2
            sh = n0 + int(np.argmax(np.diff(N.gaussian_filter1d(2 * half(b)[n0:n0 + (n1 - n0) // 2], 4)))) + 22      # under the neck: where the shoulders have their width
            row = np.arange(S, dtype=float)
            if body in DOWN and not (right(Image.open(f))[:90] >= 0).any(): row = np.interp(row, [0, sh - 22, n1, S - 1], [DOWN[body], sh - 22 - DOWN[body], t1, S - 1 + t1 - n1])       # shoulders that sit lower: the cloth above the waist goes down with them
            at = np.clip(row, 0, S - 1).astype(int); a = a[at]
            k = half(b) / half(a); c0, c1 = a.mean(1), b.mean(1)
            for q in (k, c1, c0): q[:sh] = q[sh]; q[n1 - 18:] = q[n1 - 18]        # a round end is no waist
            k = N.gaussian_filter1d(np.clip(k, .5, 1.06), 14, mode="nearest"); c0, c1 = (N.gaussian_filter1d(q, 14, mode="nearest") for q in (c0, c1))
            put(f, np.broadcast_to(row[:, None], (S, S)), c0[:, None] + (np.arange(S)[None] - c1[:, None]) / k[:, None], None if look.get("own_cut") else to)
    return n


OWN_FIT, OWN_MOD = WORK / "fit_own", Path(__file__).resolve().parents[3] / "RimStarWars/Garments/Textures"


def install(src=WORK / "fit", dst=Path(__file__).resolve().parents[2] / "PaintedClothes/Textures/RM_PaintedClothes"):
    """Through the art ledger. A picture whose pixels did not change keeps its bytes; one that the game never asks for goes."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "art"))
    from artwrite import TextureWriter
    tw = TextureWriter(__file__); n = new = 0
    for f in sorted(Path(src).rglob("*.png")):
        rel = f.relative_to(src); o = dst / ("RM_PaintedClothes" if src == OWN_FIT and rel.parts[0] == SLIM else "") / rel; im = Image.open(f); n += 1
        if o.stem.endswith("m") and im.mode == "RGB" and im.width > 256: im = im.resize((256, 256), Image.LANCZOS)
        if o.exists() and np.array_equal(np.asarray(Image.open(o)), np.asarray(im)): tw.put(o.read_bytes(), o); continue
        b = io.BytesIO(); im.save(b, "PNG", optimize=True); tw.put(b.getvalue(), o); new += 1
    tw.sync(dst); tw.report()
    return f"{n} pictures, {new} new"


def on_ground(slug, out):
    """The picture of one of our garments as it lies on the ground, with the mask of what the stuff dyes."""
    look = OWN[slug]; i = f"clothes_item_{slug}_{look.get('item_v', 'v1')}"; f = QUEUE / "_artsrc" / i / f"{i}.png"
    if not f.exists(): return f"no ground picture {i}"
    im = Image.open(f).convert("RGBA"); b = im.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox(); side = round(max(b[2] - b[0], b[3] - b[1]) * 1.06); cx, cy = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
    p = pre(np.asarray(im.crop((cx - side // 2, cy - side // 2, cx - side // 2 + side, cy - side // 2 + side)).resize((S, S), Image.LANCZOS)).copy())
    pic, mask = finish(p, look, "south", warmth(p)); o = Path(out) / "Things/Pawn/Humanlike/Apparel" / look["name"] / f"{look['name']}.png"; o.parent.mkdir(parents=True, exist_ok=True)
    pic.resize((256, 256), Image.LANCZOS).save(o, optimize=True); m = o.with_name(o.stem + "_m.png")
    if look.get("colour"): m.unlink(missing_ok=True)
    else: (mask or Image.new("RGB", (S, S), (255, 0, 0))).convert("RGB").resize((256, 256), Image.LANCZOS).save(m, optimize=True)


def both(slug, out, v=None):
    fit(slug, v or version(slug), out)
    if slug in OWN and (said := on_ground(slug, out)): print(said)
    painted_people(slug, out)
    print(slug, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("slug", nargs="*"); ap.add_argument("--install", action="store_true"); ap.add_argument("--install-own", action="store_true"); ap.add_argument("--v"); ap.add_argument("--out")
    a = ap.parse_args(); g = garments()
    if a.install: print(install()); sys.exit()
    if a.install_own: print(install(OWN_FIT, OWN_MOD)); sys.exit()
    own = a.slug == ["own"] or a.slug and a.slug[0] in OWN; a.out = a.out or str(OWN_FIT if own else WORK / "fit")
    if a.slug in (["all"], ["own"]) or len(a.slug) > 3:
        from multiprocessing import Pool
        with Pool(8) as pool: pool.starmap(both, [(s, a.out, a.v) for s in (OWN if a.slug == ["own"] else LOOKS if a.slug == ["all"] else a.slug) if s != "shirt_bare"], chunksize=1); sys.exit()
    for s in a.slug:
        if s in OWN: on_ground(s, a.out)
        print(s, " ".join(fit(s, a.v or version(s), a.out, g)), "painted people", painted_people(s, a.out, g))
