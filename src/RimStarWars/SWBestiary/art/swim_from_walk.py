#!/usr/bin/env python3
"""swim_from_walk.py -- make a walker's swimming pictures out of its own walking pictures, so the animal keeps
one look when it enters the water (RIMMANDRAKE_REDRAW_YOUNG_FAMBAA_SWIMMING_AND_PACK_TO_MATCH).

    python3 src/RimStarWars/SWBestiary/art/swim_from_walk.py --out <dir>   # write the PNGs of every row of BODIES

An exact edit, never a drawing: above the water line the pixels are the walking picture's; below it the body is
tinted, thinned and faded out, and a thin broken line of foam marks the surface. The side view is tipped nose-up by
a few degrees, so the jaw clears the water. Install the output with `art.py install`.

The engine draws the swimming picture on the same quad as the body (PawnRenderNode_AnimalPart_Body), with the
Transparent shader, so partial alpha shows the water through the sunken part.
"""
import argparse
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TEXTURES = os.path.join(os.path.dirname(HERE), "Textures")
FACINGS = ("east", "south", "north")
# All lengths are shares of the walking picture's own drawn height (top of the back to the feet).
# waits: the user kept the swimming pictures that are installed now, so the made ones wait for a replacement order and
# the selftest does not ask for them. Take the key out when they are installed.
# line: the water line below the top of the back, by facing. sink: how far the whole picture moves down.
BODIES = {
    "swanimals/Fambaa/Fambaa_j_Swimming": dict(
        walk="swanimals/Fambaa/Fambaa_j", tip=5.0, sink=0.06, line=dict(east=0.57, south=0.58, north=0.56)),
    "swanimals/Fambaa/Fambaa_Swimming": dict(
        walk="RimStarWars/SWBestiary/Fambaa/Fambaa", tip=4.0, sink=0.06, line=dict(east=0.58, south=0.60, north=0.58),
        waits=True),
}
UNDER_TINT = np.array([58.0, 84.0, 88.0])
UNDER_TINT_SHARE = 0.45
UNDER_ALPHA = 0.50        # just below the surface; falls to nothing at UNDER_DEPTH
UNDER_DEPTH = 0.30
FOAM = np.array([222.0, 232.0, 230.0])
FOAM_ALPHA = 0.75
FOAM_HALF = 0.011         # half thickness of the foam line
FOAM_REACH = 0.05         # how far the foam runs past the body on each side


def _load(tex, facing):
    return Image.open(os.path.join(TEXTURES, tex + "_%s.png" % facing)).convert("RGBA")


def _premultiplied(img):
    a = np.asarray(img, dtype=np.float32).copy()
    a[..., :3] *= a[..., 3:4] / 255.0
    return a


def _resample(arr, size, how):
    chans = [Image.fromarray(arr[..., i]).resize(size, how) for i in range(arr.shape[2])]
    return np.stack([np.asarray(c) for c in chans], -1)


def _turn(arr, degrees, center):
    chans = [Image.fromarray(arr[..., i]).rotate(degrees, Image.BICUBIC, center=center) for i in range(arr.shape[2])]
    return np.stack([np.asarray(c) for c in chans], -1)


def swim(walk, facing, row):
    """The swimming picture of one facing, on the walking picture's canvas."""
    w, h = walk.size
    ss = 4 if w < 1024 else 2                      # supersampling
    solid = np.asarray(walk.getchannel("A")) > 127
    ys, xs = np.nonzero(solid)
    top, tall = float(ys.min()), float(ys.max() + 1 - ys.min())
    big = _resample(_premultiplied(walk), (w * ss, h * ss), Image.LANCZOS)
    tipped = facing == "east" and row["tip"]
    if tipped:
        big = _turn(big, row["tip"], (w * ss / 2.0, (top + tall / 2) * ss))
    big = np.clip(big, 0, 255)
    offset = row["sink"] * tall
    # An unrotated facing can retain the original pixels at an integral translation.
    sink = int(round(offset * ss)) if tipped else int(round(offset)) * ss
    big = np.roll(big, sink, 0)
    big[:sink] = 0

    t = tall * ss                                  # one body height in working pixels
    H, W = big.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    phase = xx / t * 2 * np.pi
    level = top * ss + sink + row["line"][facing] * t + 0.010 * t * np.sin(phase * 2.3) + 0.006 * t * np.sin(phase * 5.1 + 1.0)
    depth = (yy - level) / t                       # body heights under the surface

    rgb, alpha = big[..., :3].copy(), big[..., 3].copy()
    under = depth > 0
    keep = np.where(under, UNDER_ALPHA * np.clip(1 - depth / UNDER_DEPTH, 0, 1), 1.0)
    share = np.where(under, UNDER_TINT_SHARE, 0.0)[..., None]
    rgb = (rgb * (1 - share) + UNDER_TINT * (alpha[..., None] / 255.0) * share) * keep[..., None]
    alpha = alpha * keep

    band = (np.abs(depth) < 0.012) & (big[..., 3] > 127)
    cols = np.nonzero(band.any(0))[0]
    near = np.zeros(W, np.float32)
    reach = FOAM_REACH * t
    for x in cols:
        near[max(0, int(x - reach)):int(x + reach) + 1] = 1.0
    broken = 0.62 + 0.38 * np.sin(phase * 7.3) * np.sin(phase * 3.1 + 0.7)
    foam = FOAM_ALPHA * near[None, :] * broken * np.clip(1 - np.abs(depth) / FOAM_HALF, 0, 1)
    rgb = rgb * (1 - foam[..., None]) + FOAM * foam[..., None]
    alpha = alpha * (1 - foam) + 255.0 * foam

    out = _resample(np.dstack([rgb, alpha]).astype(np.float32), (w, h), Image.BOX)
    a = out[..., 3]
    a = np.where(a < 6, 0, a)                      # no invisible dust round the body
    c = np.where(a[..., None] > 0, out[..., :3] * 255.0 / np.maximum(a[..., None], 1e-3), 0)
    pixels = np.clip(np.rint(np.dstack([c, a])), 0, 255).astype(np.uint8)
    if not tipped:
        dry = (depth <= -FOAM_HALF).reshape(h, ss, w, ss).all(axis=(1, 3))
        shift = sink // ss
        translated = np.roll(np.asarray(walk), shift, axis=0)
        translated[:shift] = 0
        pixels[dry] = translated[dry]
    return Image.fromarray(pixels, "RGBA")


def render(tex):
    row = BODIES[tex]
    return {f: swim(_load(row["walk"], f), f, row) for f in FACINGS}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    for tex in BODIES:
        for f, img in render(tex).items():
            p = os.path.join(args.out, "%s_%s.png" % (tex.rsplit("/", 1)[-1], f))
            img.save(p, optimize=True)
            print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
