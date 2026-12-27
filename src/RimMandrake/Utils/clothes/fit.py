#!/usr/bin/env python3
"""fit.py: a painted sheet becomes the game's worn pictures: three facings, every body type, with the tint mask.

    python3 src/RimMandrake/Utils/clothes/fit.py <slug>... [--v v1] [--out <Textures folder>]

The painting is laid back on the 512 canvas through the window of its guide. Its outline is then drawn onto the outline of the game's own
picture of each body type, row by row: wide moves only, so that a frayed hem stays frayed. The middle of a row keeps its scale (a
button stays round, a collar keeps its width under a head that has one size for every body); the flanks take up the difference.
Coloured parts (straps, buckles) are left out of the mask `_<facing>m`, so that the colour of the stuff dyes the cloth alone.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as N
sys.path.insert(0, str(Path(__file__).parent))
from looks import LOOKS
from orders import QUEUE, VIEWS, WORK, garments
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


def warp(p, target, soft, axis, keep=.55):
    """The painting p (premultiplied, 512) on the outline `target` (a mask)."""
    y0, y1, e0 = spans(p[..., 3] > 128)
    t0, t1, e1 = spans(target)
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
        g = np.where(u > 1, 1 + (u - 1) * (ht / hs)[:, None], g) * hs[:, None]        # past the edge: one to one
        on = (x < ct[:, None]) if side == 0 else (x >= ct[:, None])
        sx = np.where(on, cs[:, None] + (-g if side == 0 else g), sx)
    kv = (y1 - y0) / max(1, t1 - t0)
    sy = np.where(ry < 0, y0 + (ry * (t1 - t0)), np.where(ry > 1, y1 + (ry - 1) * (t1 - t0), y0 + ry * (t1 - t0) * kv))[:, None].repeat(S, 1)
    return np.dstack([N.map_coordinates(p[..., i], (sy, sx), order=1, mode="constant") for i in range(4)])


def finish(p, look, facing):
    """Premultiplied painting -> the picture and its mask. Pale cloth to one brightness, folds a little stronger, no hue in what is dyed."""
    a = unpre(p); al = a[..., 3]
    a[..., 3] = np.where(al > 24, al, 0)
    rgb = a[..., :3]; on = al > 200
    lum = rgb @ np.array([.299, .587, .114], np.float32)
    mx, mn = rgb.max(2), rgb.min(2); sat = (mx - mn) / np.maximum(mx, 24)
    if look.get("colour"):                 # a thing with a colour of its own: the whole of it takes a dye, as in the game
        tint = np.ones_like(lum)
    else:
        usual = np.median(sat[on & (lum > 110)]) if (on & (lum > 110)).any() else 0      # a warm grey is still cloth: a strap stands out from it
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
    gap = N.binary_dilation(target, iterations=4) & N.binary_dilation(body, iterations=2) & ~g & (d < 9)
    if gap.any():
        solid = N.binary_erosion(g, iterations=2)
        iy, ix = N.distance_transform_edt(~solid, return_indices=True)[1]
        w = np.clip(N.gaussian_filter(gap.astype(np.float32), 1.) * 1.6, 0, 1)[..., None]
        q = np.maximum(q * (1 - w) + q[iy, ix] * w, np.where(gap[..., None], q[iy, ix], 0) * w)
    return q


def body_mask(body, facing):
    f = Path(__file__).parent / "people/bodies" / f"{body}_{facing}.png"
    return np.asarray(Image.open(f).convert("RGBA").resize((S, S), Image.LANCZOS))[..., 3] > 90 if f.exists() else None


def outline(file):
    return np.asarray(unline(Image.open(file), S)[0])[..., 3] > 127


def fit(slug, v, out, g=None):
    look = LOOKS[slug]; g = g or garments(); r = g[look["name"]]
    i = f"clothes_{slug}_{v}"
    render = QUEUE / "_artsrc" / i / f"{i}.png"
    info = json.loads((WORK / "guides" / f"{i}.json").read_text())
    c = cells(render, info["window"]); said, masks = [], []
    for facing in VIEWS:
        if facing not in r["pictures"][info["body"]]:
            continue
        if facing not in c:
            said.append(f"{facing}: no painting"); continue
        for body, pics in r["pictures"].items():
            t = outline(pics[facing]["file"])
            same = body == info["body"]
            axis = None if facing == "east" else 256
            q = warp(c[facing], t, 14 if same else 6, axis, keep=1. if same else .55)
            bm = body_mask(body, facing) if body else None
            if bm is not None: q = cover(q, t, bm)
            im, mask = finish(q, look, facing)
            f = Path(out) / f"{r['path']}{'_' + body if body else ''}_{facing}.png"
            f.parent.mkdir(parents=True, exist_ok=True)
            im.save(f, optimize=True)
            masks.append((f.with_name(f.stem + "m.png"), mask))
            got = np.asarray(im)[..., 3] > 127
            said.append(f"{facing[0]}{body[:1]} iou {(got & t).sum() / (got | t).sum():.2f}")
    for m, mask in masks:                  # for every facing or for none: the game lends a missing mask from another facing
        if any(x for _, x in masks): (mask or Image.new("RGB", (8, 8), (255, 0, 0))).convert("RGB").save(m, optimize=True)
        elif m.exists(): m.unlink()
    return said


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("slug", nargs="+"); ap.add_argument("--v", default="v1"); ap.add_argument("--out", default=str(WORK / "fit"))
    a = ap.parse_args(); g = garments()
    for s in a.slug:
        print(s, " ".join(fit(s, a.v, a.out, g)))
