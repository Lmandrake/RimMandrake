#!/usr/bin/env python3
"""unline.py: a drawn garment loses its thick black outline, and its inner lines become soft folds.

    python3 src/RimMandrake/Utils/clothes/unline.py in.png out.png [--size 512]

The twin of the mod's own program for garments of other mods (src/RimMandrake/PaintedClothes/Source/RM_Unline.cs); here it also makes
the flat guide pictures that a painter paints over. The outline of the picture stays where it was: the black band takes the colour of
the cloth beside it. A picture without a drawn outline comes back as it was.
"""
from __future__ import annotations
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as N

DARK = 72           # no drawn line is brighter than this


def lum(a):
    return a[..., :3] @ np.array([.299, .587, .114], np.float32)


def upscale(im, size):
    """Premultiplied, so that no halo of the clear ground comes in."""
    a = np.asarray(im.convert("RGBA")).astype(np.float32)
    p = a.copy(); p[..., :3] *= a[..., 3:] / 255
    s = np.dstack([np.asarray(Image.fromarray(p[..., i]).resize((size, size), Image.BICUBIC)) for i in range(4)])
    s[..., :3] = np.where(s[..., 3:] > 1, s[..., :3] * 255 / np.maximum(s[..., 3:], 1), 0)
    return np.clip(s, 0, 255)


def line_width(L, inside, dist):
    """(width, dark): how thick the drawn outline is, and how dark. Width 0: most of the edge is not dark, there is no drawn outline."""
    ring = inside & (dist <= 1.5)
    if not ring.any() or (L[ring] <= DARK).mean() < .5:
        return 0., 0.
    top = min(DARK, float(np.median(L[ring & (L <= DARK)])) + 30)      # a dark strap is lighter than the line round it, and stays
    bright = inside & (L > top)
    if not bright.any():
        return 0., 0.
    near = N.distance_transform_edt(~bright)
    return float(np.percentile(near[ring & (L <= top)], 75)), top


def unline(im, size=512, groove=.35, form=0., mask=None):
    """(picture, line width) or, with a mask, (picture, line width, mask). `groove`: how dark a drawn inner line stays, as a soft fold.
    `form`: how much round shade the flat drawing gets, darker to the lower right and at the edge. The program of the mod uses .3."""
    a = upscale(im, size)
    inside = a[..., 3] > 127
    dist = N.distance_transform_edt(inside)
    L = lum(a); w, top = line_width(L, inside, dist)
    if not w and form: return (im.convert("RGBA"), 0.) if mask is None else (im.convert("RGBA"), 0., mask)
    out = a.copy(); k = size / 512; line = np.zeros_like(inside)
    if w:
        dark = (L <= top) & inside
        blob = N.distance_transform_edt(dark | ~inside) > max(1.05 * w, 5 * k)      # too thick for a line: a dark part of the garment, it stays
        blob &= N.distance_transform_edt(dark) > .8 * w
        part = N.distance_transform_edt(~blob) <= 1.05 * w
        line = dark & (~part | (dist <= w))
        ramp = 5 * k                     # the drawn line fades over one source pixel: that grey is no cloth colour
        line = (N.distance_transform_edt(~line) <= ramp) & inside & ~(part & (dist > w + ramp))
        cloth = inside & ~line & (dist > .5 * w)
        if cloth.any():
            iy, ix = N.distance_transform_edt(~cloth, return_indices=True)[1]
            fill = np.where((line | (dist <= .5 * w))[..., None], a[iy, ix, :3], a[..., :3])
            soft = N.gaussian_filter(fill, (3 * k, 3 * k, 0))
            hit = N.gaussian_filter(line.astype(np.float32), 2 * k)[..., None]
            out[..., :3] = fill * (1 - hit) + soft * hit
    if w:                                # a fold: darkest where the middle of the drawn line was
        deep = np.where(line & (dist > 1.25 * w + 3 * k), np.clip(N.distance_transform_edt(line) / max(.6 * w, 4 * k), 0, 1), 0)
        out[..., :3] *= (1 - groove * N.gaussian_filter(deep, 1.6 * k))[..., None]
    if form:
        h = N.gaussian_filter(np.minimum(dist, 46 * k), 9 * k); gy, gx = np.gradient(h)
        light = np.clip((gx * .55 + gy * .84), -1, 1)                              # up the slope to the lower right: this edge looks to the upper left
        out[..., :3] *= np.clip(1 + form * (.55 * light - .45 * (1 - np.clip(dist / (16 * k), 0, 1)) ), 0, 1.12)[..., None]
    out[..., 3] = np.clip((N.gaussian_filter(a[..., 3], 2.4 * k) - 96) * 255 / 64, 0, 255)
    o = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")
    if mask is None: return o, w
    m = np.asarray(mask.convert("RGB").resize((size, size), Image.BICUBIC))
    if w and cloth.any(): m = np.where((line | (dist <= .5 * w))[..., None], m[iy, ix], m)       # a line has the dye of the cloth it lay on
    return o, w, Image.fromarray(m)


def disk(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


if __name__ == "__main__":
    size = int(sys.argv[sys.argv.index("--size") + 1]) if "--size" in sys.argv else 512
    im, w = unline(Image.open(sys.argv[1]), size, form=.3)
    im.save(sys.argv[2]); print("line width at %d px: %.1f" % (size, w))
