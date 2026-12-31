#!/usr/bin/env python3
"""fit.py: a painted sheet becomes the game's worn pictures: three facings, every body type, with the tint mask.

    python3 src/RimMandrake/Utils/clothes/fit.py <slug>... [--v v1] [--out <Textures folder>]
    python3 src/RimMandrake/Utils/clothes/fit.py all                 every look, on 8 processors
    python3 src/RimMandrake/Utils/clothes/fit.py --install           what is fitted goes into the mod Painted Clothes
    python3 src/RimMandrake/Utils/clothes/fit.py own | --install-own the same for our own garments (own_looks.py), into the mod RimStarWars: Garments or the one that a look names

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
from own_cuts import between, body_mask as torso, frame, shape, stiff, HEM, SHOULDERS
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
    if look.get("dye") is False: tint = np.zeros_like(lum)                       # it keeps its own colours, whatever stuff it is made of
    elif look.get("colour"):               # a thing with a colour of its own: the whole of it takes a dye, as in the game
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
            if look.get("shell"):                       # a closed helmet is as big as the skull under it asks, and stands on the same collar
                (w, h), low = look["shell"], np.where(right(im) >= 0)[0][-1]; Y, X = np.mgrid[0:S, 0:S].astype(float); at = low + (Y - low) / h, 256 + (X - 256) / w
                im, mask = (remap(p, *(np.clip(q, 0, S - 1) for q in at)) if p is not None else None for p in (im, mask))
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
                pair = (first, facing), (body, facing, faces); at = stiff(look["stiff"], *pair) if look.get("stiff") else between(*pair, SHOULDERS.get(look["cut"], ""), "skin" if look["cut"] in HEM and body == "Hulk" and faces else None)
                if look["cut"] in HEM and body == "Hulk":
                    y0, h = frame(body, facing, faces, "skin" if faces else "")[1:3]; Y, X = np.mgrid[0:S, 0:S].astype(float); u, far = (Y - y0) / h, HEM[look["cut"]]; Y = np.where(u > .87, y0 + h * (.87 + (u - .87) * (far - .87) / (1.05 - .87)), Y); at = [np.where(Y < S - 1, N.map_coordinates(q, (Y, X), order=1, mode="nearest"), -9) for q in at]
                up, col = None, None
                if faces and body == "Hulk" and facing == "east" and SHOULDERS.get(look["cut"]) == "shirt":                 # the edge of his shoulder is seen: the plate lies on it
                    y0, h = frame(body, facing, True, "shirt")[1:3]; Y, X = np.mgrid[0:S, 0:S].astype(float); up = dict(work_frame=36, scrap_shoulders=22)[look["cut"]] * np.clip(1 - (Y - y0 - .3 * h) / (.35 * h), 0, 1); at = [N.map_coordinates(q, (Y + up, X), order=1, mode="nearest") for q in at]
                    if look["cut"] == "work_frame": col = X - 30 * np.clip((X - 235) / 95, 0, 1) * np.clip((y0 + .75 * h - Y) / (.3 * h), 0, 1); at = [N.map_coordinates(q, (Y, col), order=1, mode="nearest") for q in at]      # its strap goes round his chest
                q = p if (body, faces) == (first, False) else np.dstack([N.map_coordinates(p[..., k], at, order=1, mode="constant") for k in range(4)])
                t, bm = shape(look["cut"], body, facing, faces), torso(body, facing, faces)
                if up is not None: t = N.map_coordinates(t.astype(np.float32), (Y + up, X), order=1) > .5
                if col is not None: t = N.map_coordinates(t.astype(np.float32), (Y, col), order=1) > .5
                if not look.get("net") and not look.get("stiff"): q = cover(q, t, bm)
                if look.get("strap") and facing == "east":                     # a strap that goes round the chest ends where the chest turns away, not as a loose end in the air
                    y0, h = frame(body, facing, faces)[1:3]; u = (np.arange(S)[:, None] - y0) / h; q = q * (1 - N.gaussian_filter((~N.binary_dilation(bm) & (u > look["strap"][0]) & (u < look["strap"][1])).astype(np.float32), .8))[..., None]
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


FIVE = ("Male", "Female", "Thin", "Fat", "Hulk")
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


def hulk(facing, hood=False, collar=True, close=.92):
    """The painted Hulk has a neck and shoulders that lie 80 points lower than those of the game's Hulk. What the game's Hulk wears would stand up beside that neck, so
    he gets the clothes of the average man, by the measure of the body from the shoulders down. -> for each point of his canvas the point (rows, columns) of the Male's.
    hood: the part over the head stays with the head, which has one size and place on every body.
    collar: it goes round a neck, which is no wider than another man's: from the front and behind only the shoulders beside it become wider, else the collar stands round the neck like a barrel hoop."""
    first, second = ("Male", facing), ("Hulk", facing, True); y, x = between(first, second, "skin")
    if not hood:
        if facing == "east" or not collar: return y, x
        (_, _, _, mid, half), (_, Y0, H, Mid, Half) = frame(*first, False, "skin"), frame(*second, "skin"); row = int(Y0); w, W_ = half[int(np.clip(y[row, 0], 0, S - 1))], Half[row]; d = np.arange(S + 1.)
        near = N.gaussian_filter1d(np.interp(d, (0, NECK, W_, S), (0, close * NECK, w, w + S - W_)), 8, mode="nearest"); near[:NECK // 2] = close * d[:NECK // 2]; plain = np.interp(d, (0, W_, S), (0, w, w + S - W_))
        k = np.clip((Y0 + .6 * H - np.arange(S)) / (.35 * H), 0, 1)[:, None]; k = k * k * (3 - 2 * k); dx = np.arange(S)[None] - Mid[:, None]
        return y, x + k * np.sign(dx) * np.interp(np.abs(dx), d, near - plain)
    (_, y0, h, mid, half), (_, Y0, H, Mid, Half) = frame(*first, False, "skin"), frame(*second, "skin"); Y, X = np.mgrid[0:S, 0:S].astype(float); chin, low = y0 - 20, Y0 + .25 * H
    k = np.clip((Y - chin) / (low - chin), 0, 1); k = k * k * (3 - 2 * k); far = Y0 + .55 * H; rows = np.interp(Y, [0, y0 + 25, far], [0, y0 + 25, y0 + .55 * h]); at = np.clip(low, 0, S - 1).astype(int); wide = 1 + k * (Half[at] / half[int(y0 + .25 * h)] - 1)
    top, end, edge = mid[int(y0)], mid[int(y0 + .25 * h)], half[int(y0 + .25 * h)]; dx = X - (Mid[at] + (1 - k) * (top - Mid[at])); d = np.abs(dx)
    d = np.where(d < edge * wide, d / wide, edge + d - edge * wide)                                          # beside the body one to one, as `between` has it
    return np.where(Y < far, rows, y), np.where(Y < low, top + k * (end - top) + np.sign(dx) * d, x)


NECK = 62       # half the width of a collar round the neck of the painted Hulk


def trunk(facing):
    """The painted Hulk without his neck -> the mask, the upper edge of each column, the columns of the neck."""
    m, y0 = frame("Hulk", facing, True, "skin")[:2]; y0 = int(y0); neck = np.where(m[y0 - 60])[0]; m = m.copy(); m[:y0] = False
    return m, np.where(m.any(0), np.argmax(m, 0), S).astype(float), neck[0], neck[-1]


def show_neck(im, throat=None):
    """From the front: a deep collar has its far rim behind the neck. On other men the chin hides that; the neck of the painted Hulk stands in front of it.
    throat: the row where the near rim begins, for a collar whose inside is neither empty nor dark."""
    a = np.asarray(im).copy(); al, lum = a[..., 3], a[..., :3] @ np.array([.299, .587, .114]); m, _, l, r = trunk("south"); top = np.where(m.any(1))[0][0]; y, x = np.mgrid[0:S, 0:S]; mid = (l + r) / 2; gone = None
    if throat: gone = y < throat - 4 * ((x - mid) / (r - mid)) ** 2
    near = (y > top - 40) & (y < top + 100) & (x > l - 40) & (x < r + 40)
    for hole in (al < 128, (lum < 62) & (al > 128)):
        if gone is not None: break
        lab, n = N.label(N.binary_opening(hole & near, iterations=3)); inside = lab[:, int(mid) - 20:int(mid) + 21]; size = np.bincount(inside.ravel(), minlength=n + 1)[1:]
        if not n or size.max() < 250: continue
        hole = lab == 1 + int(np.argmax(size)); first = int(np.argmax(hole[:, int(mid)]))
        if (al[:first, int(mid)] > 128).any(): gone = np.cumsum(N.binary_dilation(hole, iterations=2)[::-1], 0)[::-1] > 0          # a far rim lies over it; the free air over a garment is no hole
    if gone is None: return im
    t = np.clip(np.abs(x - mid) / (r - mid), 0, 1); low = np.array([np.where(gone[:, c])[0].max() if gone[:, c].any() else 0 for c in range(l + 6, r - 5)]).max(); gone = gone & (y < low - 18 * (1 - np.sqrt(1 - t ** 2)))      # round, as a neck is
    a[..., 3] = al * (1 - N.gaussian_filter((gone & (x >= l) & (x <= r)).astype(np.float32), .8)); return Image.fromarray(a, "RGBA")


def no_lining(im, dark=False):
    """From the side: the inside of a wide neck opening, which on other men lies under the beard, stands open beside the neck of the painted Hulk. Take it out up to the bright rolled edge: his skin is there.
    dark: the opening shows as a dark hole in the cloth; it goes, and the far edge over it."""
    a = np.asarray(im).copy(); al, lum = a[..., 3], a[..., :3] @ np.array([.299, .587, .114]); _, top, l, r = trunk("east"); y, x = np.mgrid[0:S, 0:S]
    if dark:
        lab, n = N.label((lum < 135) & (al > 128) & (x > l - 20) & (x < r + 60) & (y < top[r] + 60)); hole = lab == 1 + int(np.argmax(np.bincount(lab.ravel(), minlength=n + 1)[1:])); hole = N.binary_dilation(hole, iterations=3); c = np.where(hole.any(0))[0]
        low = np.where(hole.any(0), S - 1 - np.argmax(hole[::-1], 0), -1).astype(float); low[c[-1]:c[-1] + 60] = low[c[-1]]; low[:c[0] + 8] = -1; gone = hole | (y <= low[None])
        a[..., 3] = al * (1 - N.gaussian_filter(gone.astype(np.float32), .8)); return Image.fromarray(a, "RGBA")
    free = (al < 128) & (y >= top[None]) & (y < top[r] + 90) & (x > l) & (x < r + 90); lab, _ = N.label(free); hole = lab == np.argmax(np.bincount(lab[free])); end = np.where(hole[int(top[r]) + 40])[0].max()
    lab, _ = N.label((hole | N.binary_opening((lum < 200) & (al > 128), iterations=2)) & (x > l) & (x < end) & (y < top[r] + 90)); gone = (lab == lab[hole & (x < end)][0]) & (x < end - 8)
    a[..., 3] = al * (1 - N.gaussian_filter(N.binary_dilation(gone, iterations=2).astype(np.float32), .8)); return Image.fromarray(a, "RGBA")


def raise_neckline(im, facing):
    """Cloth that begins under the upper edge of the trunk: at the chest from the side, at the neck from behind. On other men the head hides the bare place. From the side the whole
    neckline tips up, nothing at the nape and most at the front; from behind it goes up in the middle. The cloth stretches down to the waist. -> the rows to read, and where nothing may be left."""
    on = np.asarray(im.convert("RGBA"))[..., 3] > 128; _, top, l, r = trunk(facing); X = np.arange(S); Y = np.mgrid[0:S, 0:S][0].astype(float); gap = np.full(S, np.nan)
    for x in range(l - 40, min(r + (41 if facing == "north" else 200), S)):
        if top[x] >= S: continue
        t = int(top[x]); bare = np.where(~on[t:t + 110, x])[0]; gap[x] = 0 if not len(bare) else bare[-1] - 3 if bare[-1] < 105 else np.nan
    if facing == "north": by = N.gaussian_filter1d(np.where(np.isnan(gap), 0, gap), 7)
    else:
        front = np.where(~np.isnan(gap) & (X > r))[0]; end = X[top < S][-1]
        by = np.clip((X - l) / (end - 30 - l), 0, 1) * np.median(gap[front[-24:]]) * .85 if len(front) > 24 else np.zeros(S)
        by = N.gaussian_filter1d(by, 5, mode="nearest")
    by = np.maximum(by, 0); edge = np.where(top < S, top, top[top < S][-1]); edge = np.minimum(N.gaussian_filter1d(edge, 4), edge)
    stood = N.gaussian_filter1d(np.where(on.any(0), np.argmax(on, 0), S).astype(float), 2)              # a collar that stands stays as high as it was
    return Y + by * np.clip(1 - (Y - edge) / (2.2 * by + 60), 0, 1), (by > 4) & (Y < np.minimum(edge - 6, stood))


def cover_shoulders(im, facing):
    """From the front and behind: what lies on the shoulders goes up to their edge, so that no line of skin stands over it. -> the rows to read."""
    on = np.asarray(im.convert("RGBA"))[..., 3] > 128; _, top, l, r = trunk(facing); Y = np.mgrid[0:S, 0:S][0].astype(float); X = np.arange(S); first = np.where(on.any(0), np.argmax(on, 0), S).astype(float); gap = first - top + 2
    ok = (top < S - 1) & (first < S) & (gap < 34) & ((X < l - 4) | (X > r + 4)); by = N.gaussian_filter1d(np.interp(X, np.where(ok)[0], np.maximum(gap[ok], 0)), 6) if ok.any() else np.zeros(S); by[l:r + 1] = np.minimum(by[l:r + 1], np.interp(X[l:r + 1], (l, l + 12, r - 12, r), (by[l], 0, 0, by[r])))
    return Y + by * np.clip(1 - (Y - np.where(top < S, top, 0)) / 90, 0, 1)


def cover_sides(im, facing):
    """From the front and behind: cloth that ends a few points before the edge of the shoulders goes on to it. -> the columns to read."""
    g, body = np.asarray(im.convert("RGBA"))[..., 3] > 128, trunk(facing)[0]; X = np.mgrid[0:S, 0:S][1].astype(float) - 254; out = X.copy(); both = g.any(1) & body.any(1)
    for side in (-1, 1):
        far = lambda m: np.where(both, np.where(m, side * X, -999).max(1), 0); need = far(body) + 1 - far(g); need = N.gaussian_filter1d(N.maximum_filter1d(np.where(both & (need > 0) & (need < 20), need, 0), 9), 5); w = np.maximum(far(g), 100)[:, None]
        k = need[:, None] * np.clip((side * X - w + 60) / 60, 0, 1); out = np.where(side * X > 0, X - side * k, out)
    return out + 254


def to_the_hem(man, facing):
    """What covers another man's trunk to its end covers the painted Hulk's to its end, which is the edge of the canvas. -> for each row of his canvas the row to read."""
    Y = np.arange(S).astype(float); on = np.where((np.asarray(man.convert("RGBA"))[..., 3] > 128).sum(1) > 20)[0]; m, y0, h = frame("Male", facing, False, "skin")[:3]; _, Y0, H = frame("Hulk", facing, True, "skin")[:3]
    if not len(on) or on[-1] < np.where(m.any(1))[0][-1] - 14: return Y
    hem = Y0 + (on[-1] - y0) / h * H; return np.interp(Y, (0, Y0 + .5 * H, S - 2), (0, Y0 + .5 * H, hem))


def lift_straps(im, facing):
    """The shoulder pieces of a vest go up to the edge of the shoulders: on other men the head hides that they end under it. From the side the bow between them becomes less deep. -> the rows to read."""
    on = np.asarray(im.convert("RGBA"))[..., 3] > 128; _, top, l, r = trunk(facing); Y = np.mgrid[0:S, 0:S][0].astype(float); X = np.arange(S); first = np.where(on.any(0), np.argmax(on, 0), S - 1).astype(float)
    if facing == "east":
        deep = l + int(np.argmax(N.gaussian_filter1d(first, 4)[l:r + 60])); back, front = int(np.argmin(first[:deep])), deep + int(np.argmin(first[deep:])); t = np.clip((X - back) / (front - back), 0, 1)
        by = .5 * (first[deep] - (first[back] + first[front]) / 2) * np.sin(np.pi * t) ** 2
    else:
        d = (X - (l + r) / 2) / 100; strap = (top < S) & (np.abs(d) > .3) & (first < first[on.any(0)].min() + 20)
        by = np.polyval(np.polyfit(d[strap] ** 2, (first - top)[strap] + 3, 1), np.minimum(d ** 2, (d[strap] ** 2).max()))           # one curve over both straps, so that no row of the cloth gets a step
    by = np.maximum(by, 0)
    return Y + by * np.clip(1 - (Y - first.min() + by) / 230, 0, 1)


def close_nape(im):
    """From behind: a neckline that hangs in a bow shows bare skin at the nape, which the hair of other men hides. The neckline goes up as it is
    until the skin is covered; its ends come to lie behind the head. -> the rows to read, and where nothing may be left: over the shoulders beside it."""
    on = np.asarray(im.convert("RGBA"))[..., 3] > 128; _, top, l, r = trunk("north"); base = int(np.median(top[l:r + 1])); Y, X = np.mgrid[0:S, 0:S].astype(float); mid = (l + r) / 2
    first = np.array([np.argmax(on[base + 4:, x]) if on[base + 4:, x].any() else S for x in range(S)]); c = int(mid); deep = float(np.median(first[c - 8:c + 9]))
    if not 5 < deep < 90: return Y, False
    w = next((d for d in range(10, 100) if first[c - d] < 4 and first[c + d] < 4), 60) + 12; d = np.abs(X[0] - mid); by = (deep + 3) * np.clip((w + 36 - d) / 36, 0, 1); by = N.gaussian_filter1d(by, 4)
    return Y + by * np.clip(1 - (Y - base - 30) / (2.2 * by + 90), 0, 1), (d[None] > min(w, 34)) & (Y < top[None] - 2)


def over_shoulder(im):
    """From the side: a band that lies on the shoulder goes over its edge; on other men the head hides that it runs under it. -> the rows to read."""
    on = np.asarray(im.convert("RGBA"))[..., 3] > 128; _, top, l, r = trunk("east"); Y, X = np.mgrid[0:S, 0:S].astype(float); c = int((l + r) / 2) + 10; x = np.where(top < S)[0]
    by = max(float(np.argmax(on[:, c])) - top[c] - 2, 0) if on[:, c].any() else 0; half = np.where(X[0] < c, c - x[0], x[-1] - c); by = by * np.clip(1 - ((X[0] - c) / half) ** 2, 0, 1)
    return Y + by * np.clip(1 - (Y - top[c]) / (2.2 * by + 60), 0, 1)


def reach_front(im):
    """From the side: the cloth goes on to the front of the painted Hulk, whose chest stands further out than another man's. From row to row the stretch changes little, so that a notch
    in the hem closes without a tear. -> the columns to read, and where nothing may be left: beyond the body and the cloth that was there."""
    g, body = np.asarray(im.convert("RGBA"))[..., 3] > 128, trunk("east")[0]; last = lambda m: np.where(m.any(1), S - 1 - np.argmax(m[:, ::-1], 1), 0).astype(float); edge, end = last(g), last(body) + 2
    need = np.where(g.any(1) & body.any(1) & (edge > 230), np.maximum(end - edge, 0), 0); need[:np.argmax(body.any(1)) + 40] = 0; need = N.gaussian_filter1d(N.maximum_filter1d(N.median_filter(need, 9), 25), 8)      # not at the slope of the shoulder
    base = N.gaussian_filter1d(N.maximum_filter1d(np.where(edge > 0, edge, 300), 25), 8); short = N.gaussian_filter1d(np.maximum(base - edge, 0), 6)
    X = np.mgrid[0:S, 0:S][1].astype(float); k = ((base - short - 200) / np.maximum(base - short + need - 200, 1))[:, None]
    return np.where(X > 200, 200 + (X - 200) * np.clip(k, .3, 1), X), X > np.where(edge > 0, np.maximum(edge, end), 0)[:, None]


def painted_people(slug, out, g=None):
    """The fitted pictures of a look once more: a garment row by row as much narrower as the torso is, for the Hulk by the measure of his body, a hat higher."""
    look = ALL[slug]; r = (g or garments())[look["name"]]; n = 0
    def put(f, sy, sx, body=None, name=None, cut=False):
        files = [file for file in (f, f.with_name(f.stem + "m.png")) if file.exists()]
        pics = [remap(Image.open(file), sy, sx) for file in files]
        if body is not None: pics = rim(pics, body)
        for file, p in zip(files, pics):
            if name and not file.stem.endswith("m"):
                a = np.asarray(p).copy(); a[cut | (sy < 0) | (sy > S - 1) | (sx < 0) | (sx > S - 1), 3] = 0; p = Image.fromarray(a, "RGBA")      # beside the canvas there is no cloth
                if "_south" in file.name and not look.get("hood"): p = show_neck(p, look.get("throat"))
                if "_east" in file.name and look.get("lining"): p = no_lining(p, look["lining"] == "dark")
            o = Path(out) / SLIM / (file.relative_to(out) if not name else file.relative_to(out).with_name(file.name.replace("_Male_", f"_{name}_"))); o.parent.mkdir(parents=True, exist_ok=True)
            p.save(o, optimize=True); nonlocal n; n += 1
    x = np.broadcast_to(np.arange(S)[None], (S, S)); y = np.broadcast_to(np.arange(S)[:, None], (S, S))
    if look.get("cut") and not look.get("head"): return len(list((Path(out) / SLIM).glob(r["path"] + "_*.png")))      # made by fit_own
    if look.get("shell"): return 0                                                                                    # closed: it hides the head, whoever's it is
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
            if body == "Hulk" and (man := f.with_name(f"{Path(r['path']).name}_Male_{facing}.png")).exists():
                sy, sx = hulk(facing, look.get("hood"), look.get("collar", True), 1.12 if facing == "north" and look.get("back_collar") else .92); cut = False
                Y, X = np.mgrid[0:S, 0:S].astype(float); again = lambda rows, columns: [N.map_coordinates(q, (rows, columns), order=1, mode="nearest") for q in (sy, sx)]; now = lambda: remap(Image.open(man), sy, sx)
                if look.get("longer"): base = trunk(facing)[1].min(); sy, sx = again(np.minimum(Y, base + (Y - base) * look["longer"]), X)      # what ends above the hips
                if look.get("straps"):
                    if facing != "east": sy, sx = again(Y, 255 + (X - 255) * .91)      # a vest is as wide on him as on others
                    sy, sx = again(lift_straps(now(), facing), X)
                elif not look.get("hood"): 
                    far = to_the_hem(Image.open(man), facing)[:, None]; sy, sx = again(np.broadcast_to(far, (S, S)), X); sy = sy + np.maximum(far - S + 1, 0) * 1.05          # a long hem ends beyond the measured canvas (254 / 240 rows)
                if facing != "east" and look.get("collar", True) and not look.get("hood") and not look.get("straps"): sy, sx = again(cover_shoulders(now(), facing), X); sy, sx = again(Y, cover_sides(now(), facing))
                if facing == "east" and (look.get("sleeves") or look.get("vest")) or facing == "east" and look.get("stuff") in ("plate", "fabric and shell") or facing == "north" and look.get("low_back"):
                    rows, cut = raise_neckline(now(), facing); sy, sx = again(rows, X)
                    if facing == "east" and look.get("bow"): sy, sx = again(lift_straps(now(), facing), X)
                    if facing == "east": columns, beyond = reach_front(now()); sy, sx = again(Y, columns); cut = cut | beyond
                if facing == "east" and look.get("ring"):                                     # a neck ring that stands before his neck comes back to it, the back stays
                    t = trunk("east"); low = t[1][t[3]] + 25; back = t[2] - 40; pull = look["ring"] * np.clip((X - back) / (t[3] + 60 - back), 0, 1) * np.clip((low + 60 - Y) / 60, 0, 1); sy, sx = again(Y, X + pull); cut = N.map_coordinates(np.broadcast_to(cut, (S, S)).astype(float), (Y, X + pull), order=0, mode="nearest") > .5
                if facing == "north" and look.get("collar", True) and not look.get("hood") and not look.get("low_back") and look.get("stuff") not in ("plate", "fabric and shell"): rows, over = close_nape(now()); sy, sx = again(rows, X); cut = cut | over
                if facing == "east" and look.get("band"): sy, sx = again(over_shoulder(now()), X)
                put(man, sy, sx, None if look.get("own_cut") else trunk(facing)[0], body, cut); continue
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


def install_own():
    """Each garment of our own goes into the mod that has its def: Garments, or the one that its look names (`mod`).
    Only the pictures of the looks that lie in OWN_FIT are touched: that folder is scratch and may hold two looks of forty."""
    elsewhere = {k["path"]: k["mod"] for k in OWN.values() if k.get("mod")}
    mods = {m: OWN_MOD.parents[1] / m / "Textures" for m in set(elsewhere.values())}
    where = lambda rel: next((mods[m] for path, m in elsewhere.items() if path + "_" in rel.as_posix() or path + "." in rel.as_posix()), OWN_MOD)
    return "; ".join(f"{m}: {install(OWN_FIT, d, lambda rel, d=d: where(rel) == d)}" for m, d in {"Garments": OWN_MOD, **mods}.items())


def install(src=WORK / "fit", dst=Path(__file__).resolve().parents[2] / "PaintedClothes/Textures/RM_PaintedClothes", take=None):
    """Through the art ledger. A picture whose pixels did not change keeps its bytes; one that the game never asks for goes.
    With `take` the folder `dst` holds other people's pictures too: then only the old pictures of the looks written here go."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "art"))
    import artledger
    from artwrite import TextureWriter
    tw = TextureWriter(__file__); n = new = 0
    for f in sorted(Path(src).rglob("*.png")):
        rel = f.relative_to(src)
        if take and not take(rel): continue
        o = dst / ("RM_PaintedClothes" if src == OWN_FIT and rel.parts[0] == SLIM else "") / rel; im = Image.open(f); n += 1
        if o.stem.endswith("m") and im.mode == "RGB" and im.width > 256: im = im.resize((256, 256), Image.LANCZOS)
        if o.exists() and np.array_equal(np.asarray(Image.open(o)), np.asarray(im)): tw.put(o.read_bytes(), o); continue
        b = io.BytesIO(); im.save(b, "PNG", optimize=True); tw.put(b.getvalue(), o); new += 1
    if take is None:
        from hats import broad_set, snout_set                                # the hats once more for a head with broad cheeks, from what now lies in the mod
        for them in (broad_set, snout_set):                       # those for a snout are made from those for a broad head
            for path, im in list(them(dst)): b = io.BytesIO(); im.save(b, "PNG", optimize=True); tw.put(b.getvalue(), dst / f"{path}.png"); n += 1
        tw.sync(dst)
    else:
        looks = {(o.parent, o.name.split("_" + b + "_")[0]) for o in tw.written for b in FIVE if "_" + b + "_" in o.name}
        for folder, name in looks:
            for o in sorted(folder.glob("*.png")):
                if o.resolve() not in tw.written and any(o.name.startswith(f"{name}_{b}_") for b in FIVE): artledger.retire(o, reason=tw.reason)
    tw.report()
    return f"{n} pictures, {new} new"


def on_ground(slug, out):
    """The picture of one of our garments as it lies on the ground, with the mask of what the stuff dyes."""
    look = OWN[slug]; i = f"clothes_item_{slug}_{look.get('item_v', 'v1')}"; f = QUEUE / "_artsrc" / i / f"{i}.png"
    if not f.exists(): return f"no ground picture {i}"
    im = Image.open(f).convert("RGBA"); b = im.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox(); side = round(max(b[2] - b[0], b[3] - b[1]) * 1.06); cx, cy = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
    p = pre(np.asarray(im.crop((cx - side // 2, cy - side // 2, cx - side // 2 + side, cy - side // 2 + side)).resize((S, S), Image.LANCZOS)).copy())
    pic, mask = finish(p, look, "south", warmth(p)); o = Path(out) / f"{look.get('path') or 'Things/Pawn/Humanlike/Apparel/' + look['name'] + '/' + look['name']}.png"; o.parent.mkdir(parents=True, exist_ok=True)
    pic.resize((256, 256), Image.LANCZOS).save(o, optimize=True); m = o.with_name(o.stem + "_m.png")
    if look.get("colour") and look.get("dye") is not False: m.unlink(missing_ok=True)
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
    if a.install_own: print(install_own()); sys.exit()
    own = a.slug == ["own"] or a.slug and a.slug[0] in OWN; a.out = a.out or str(OWN_FIT if own else WORK / "fit")
    if a.slug in (["all"], ["own"]) or len(a.slug) > 3:
        from multiprocessing import Pool
        with Pool(8) as pool: pool.starmap(both, [(s, a.out, a.v) for s in (OWN if a.slug == ["own"] else LOOKS if a.slug == ["all"] else a.slug) if s != "shirt_bare"], chunksize=1); sys.exit()
    for s in a.slug:
        if s in OWN: on_ground(s, a.out)
        print(s, " ".join(fit(s, a.v or version(s), a.out, g)), "painted people", painted_people(s, a.out, g))
