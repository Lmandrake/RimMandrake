#!/usr/bin/env python3
"""move_head_eyes.py - DESERT_WRAPS_ART_COMMISSION_1: move the painted eyes of the two devolved-nomad SOUTH heads onto
the eye anchors where the game draws eye genes.

Why: Genes Expanded Eyes (a hard dependency of StarWarsRaces) and vanilla Biotech eye genes draw the eyes at the body
type's LeftEye/RightEye anchors. Vanilla heads paint their eyes at those anchors, so a gene eye covers the painted one.
Ours were painted elsewhere: a fresh judge (design/Jawa/desert_wraps_judging/2026-12-05_heads_round1.md) saw four eyes
on Pot south and doubled eyes on Ridged south. (East is fixed in the def: eyeOffsetEastWest moves the anchor onto our
painted east eye; south has no such field.)

The numbers (measured 2026-12-05 on ArchSmall, jawa/pawn_portrait 384 px, beardless): gene-eye minus painted-eye
centroids in the render, divided by 0.5625 (render px per 512-canvas px; the head mesh is 1.5 units like the body):
  Pot    left (+2.8, +25.6), right (-2.5, +24.7)
  Ridged left (-8.9, +13.3), right (+7.1, +13.3)
The painted dot centres on the 512 canvas: Pot (226.2, 257.3) and (285.1, 257.2); Ridged (237.3, 267.3) and
(275.0, 267.3).

Method per dot: weight w = how much darker than the local skin each pixel within R is (0..1); the dot is lifted out
(the old spot, R+4 wide, is filled row by row from the skin on either side) and stamped again at the new centre by the same
weight. Alpha is untouched. Usage: move_head_eyes.py --out DIR  (writes HeadPot_south.png, HeadRidged_south.png).
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 6))
TEX = os.path.join(ROOT, "src/RimStarWars/StarWarsRaces/Textures/RimMandrakeSW/SWX/Pawn/HeadType/desert_nomad")
MOVES = {
    "HeadPot_south": [((226.2, 257.3), (2.8, 25.6)), ((285.1, 257.2), (-2.5, 24.7))],
    "HeadRidged_south": [((237.3, 267.3), (-8.9, 13.3)), ((275.0, 267.3), (7.1, 13.3))],
}
R = 9


def luma(a):
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def fill_disk(rgb, hole):
    """Row-wise linear fill: inside `hole`, each row runs from the pixel just left of the hole to the pixel just right
    of it. A 2-D blur pulled the lighter brow into Ridged's shadow band (a pale ring); a row keeps its own band."""
    res = rgb.copy()
    for y in np.nonzero(hole.any(1))[0]:
        xs = np.nonzero(hole[y])[0]
        x0, x1 = int(xs.min()) - 1, int(xs.max()) + 1
        left, right = rgb[y, x0], rgb[y, x1]
        t = ((xs - x0) / float(x1 - x0))[:, None]
        res[y, xs] = left * (1 - t) + right * t
    return res


def move(img, moves):
    a = np.asarray(img.convert("RGBA")).astype(np.float32)
    out = a.copy()
    H, W = a.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    stamps = []
    for (cx, cy), (dx, dy) in moves:
        d = np.hypot(xx - cx, yy - cy)
        ring = (d > R + 3) & (d < R + 7) & (a[..., 3] > 200)
        skin = np.median(a[ring][:, :3], axis=0)
        sl = luma(skin)
        disk = d <= R
        dl = luma(a[..., :3])
        dot_l = dl[disk].min()
        w = np.clip((sl - dl) / max(sl - dot_l, 1.0), 0, 1) * disk
        dot_rgb = a[..., :3].copy()
        out[..., :3] = fill_disk(out[..., :3], d <= R + 4)
        stamps.append((w, dot_rgb, int(round(dx)), int(round(dy))))
    for w, dot_rgb, dx, dy in stamps:
        ws = np.roll(np.roll(w, dy, 0), dx, 1)
        cs = np.roll(np.roll(dot_rgb, dy, 0), dx, 1)
        out[..., :3] = out[..., :3] * (1 - ws[..., None]) + cs * ws[..., None]
    return Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGBA")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name, moves in MOVES.items():
        src = os.path.join(TEX, name + ".png")
        if not os.path.exists(src):
            print("COULD NOT LOOK: %s missing" % src)
            return 2
        move(Image.open(src), moves).save(os.path.join(a.out, name + ".png"))
    print("DONE: %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
