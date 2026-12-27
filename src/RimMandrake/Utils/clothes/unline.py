#!/usr/bin/env python3
"""unline.py: a drawn garment loses its thick black outline, and its inner lines become soft folds.

    python3 src/RimMandrake/Utils/clothes/unline.py in.png out.png [--size 512]

The twin of the mod's own program for garments of other mods (Source/RM_Unline.cs); here it makes the flat guide pictures that a
painter paints over. The outline of the picture stays where it was: the black band takes the colour of the cloth beside it.
"""
from __future__ import annotations
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as N

DARK = 72           # a pixel at or under this brightness belongs to a drawn line


def lum(a):
    return a[..., :3] @ np.array([.299, .587, .114], np.float32)


def upscale(im, size):
    """Premultiplied, so that no halo of the clear ground comes in."""
    a = np.asarray(im.convert("RGBA")).astype(np.float32)
    p = a.copy(); p[..., :3] *= a[..., 3:] / 255
    s = np.dstack([np.asarray(Image.fromarray(p[..., i]).resize((size, size), Image.BICUBIC)) for i in range(4)])
    s[..., :3] = np.where(s[..., 3:] > 1, s[..., :3] * 255 / np.maximum(s[..., 3:], 1), 0)
    return np.clip(s, 0, 255)


def line_width(dark, inside, dist):
    """How thick the drawn outline is: the usual depth to which the dark runs in from the edge."""
    ring = inside & (dist <= 1.5) & dark
    if ring.sum() < .5 * (inside & (dist <= 1.5)).sum():
        return 0.                       # most of the edge is not dark: there is no drawn outline
    light = N.distance_transform_edt(dark | ~inside)
    skel = dark & (dist <= 1.5)
    near = N.distance_transform_edt(~(inside & ~dark))
    return float(np.median(near[skel])) if light.any() else 0.


def unline(im, size=512, keep_inner=.45):
    a = upscale(im, size)
    inside = a[..., 3] > 127
    dist = N.distance_transform_edt(inside)
    L = lum(a); dark = (L <= DARK) & inside
    w = line_width(dark, inside, dist)
    out = a.copy()
    if w:
        t = 1.5 * w
        ramp = size / 512 * 5            # the drawn line fades over one source pixel: that grey is no cloth colour
        cloth = inside & (N.distance_transform_edt(~dark) > ramp) & (dist > .5 * w)
        reach, (iy, ix) = N.distance_transform_edt(~cloth, return_indices=True)
        lab, n = N.label(dark)
        edge = np.unique(lab[dark & (dist <= 1.5)])
        band = np.isin(lab, edge[edge > 0]) & (dist <= t) & (reach <= 1.8 * w + ramp)
        band = N.binary_dilation(band, iterations=round(ramp)) & inside & (reach <= 1.8 * w + 2 * ramp) & ~cloth
        fill = N.gaussian_filter(a[iy, ix, :3], (1.5, 1.5, 0))
        out[band, :3] = fill[band]
    for c in range(3):                  # the inner lines: the closing is the cloth without them
        ch = out[..., c]; base = N.grey_closing(np.where(inside, ch, 0), footprint=disk(max(3, round(w * .6))))
        thin = np.clip(base - ch, 0, None)
        out[..., c] = np.where(inside, base - keep_inner * N.gaussian_filter(thin, 1.2), out[..., c])
    out[..., 3] = np.clip((N.gaussian_filter(a[..., 3], 1.2) - 96) * 255 / 64, 0, 255)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA"), w


def disk(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


if __name__ == "__main__":
    size = int(sys.argv[sys.argv.index("--size") + 1]) if "--size" in sys.argv else 512
    im, w = unline(Image.open(sys.argv[1]), size)
    im.save(sys.argv[2]); print("line width at %d px: %.1f" % (size, w))
