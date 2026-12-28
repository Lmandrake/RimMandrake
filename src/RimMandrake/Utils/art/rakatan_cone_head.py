#!/usr/bin/env python3
"""rakatan_cone_head.py — cuts the painted sheet of the Rakatan head into its three pictures.

The head is a long smooth cone that leans straight back from the brow, blunt at the top, with the eyes on stalks, a
fold of flesh at the back of the skull and a small mouth low in front (the owner, Dec 28 2026: "it should be sloped
backwards, but why the weird swoop?"; canon: design/RimStarWars/canon_references/rakata).

The sheet is one painted picture of 1536 x 1024: its top row holds the front, the side and the back, 512 px each. A
cell shows a window of WIN[2] px of the head's 512 canvas. The three pictures share one scale, one crown line and one
chin line. The head is drawn in grey, because the game tints it with the skin colour.

    rakatan_cone_head.py SHEET.png [--back SHEET2.png] --out DIR     look at the three pictures
    rakatan_cone_head.py SHEET.png [--back SHEET2.png] --install     install them through the art ledger

The installed head: artpipe/_artsrc/rakatan_head_blunt_v15/rakatan_head_blunt_v15.png on Archmagi (D:\\ClaudeWork\\rimmandrake), all three pictures.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, distance_transform_edt, map_coordinates

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HEAD = ROOT / "src/RimStarWars/StarWarsRaces/Textures/RimMandrakeSW/OR/Things/Pawn/Humanlike/Heads/Rakatan"
VIEWS = ("south", "east", "north")
WIN = (80, 50, 352)          # the window of the canvas that one cell of the sheet shows
CHIN = 358.0                 # the chin line of a vanilla head on the 512 canvas
CROWN = 100.0                # the top of the cone in all three pictures
MID = {"south": 256.0, "north": 256.0}


def cut(sheet, back=None):
    """The three pictures. `back`: another sheet of the same head, whose back view is the better one."""
    sheets = [np.asarray(Image.open(f).convert("RGBA")).astype(np.float32) for f in (sheet, sheet, back or sheet)]
    assert all(im.shape[:2] == (1024, 1536) for im in sheets)
    out = {}
    for i, v in enumerate(VIEWS):
        c = sheets[i][:496, 512 * i:512 * i + 512].copy()
        c[..., 3] = np.where(c[..., 3] < 24, 0, c[..., 3])
        ys, xs = np.where(c[..., 3] > 128)
        # the paint of the last pixels of the edge is the paint just inside it: no dark line round the head
        near = distance_transform_edt(~binary_erosion(c[..., 3] > 200, iterations=3), return_indices=True)[1]
        c[..., :3] = c[near[0], near[1], :3]
        k = WIN[2] / 512.0
        ky = (CHIN - CROWN) / (ys.max() + 1 - ys.min())
        mid = (xs.min() + xs.max() + 1) / 2
        g = c[..., :3].mean(-1) / 255
        g = np.clip(1.05 * np.clip(g, 0, 1) ** .5, 0, 1) * 255      # as light as the other heads: the game multiplies by the skin
        # premultiplied, so no colour of the clear ground comes in at the edge
        al = c[..., 3] / 255
        yy, xx = np.mgrid[0:512, 0:512].astype(np.float32) + .5
        sx = (xx - MID[v]) / k + mid if v in MID else (xx - WIN[0]) / k
        sy = (yy - CROWN) / ky + ys.min()
        s = 2
        A = np.zeros((512, 512)); G = np.zeros((512, 512))
        for dx in (-.25, .25):
            for dy in (-.25, .25):
                p = (sy + dy * s / 1.4 - .5, sx + dx * s / 1.4 - .5)
                A += map_coordinates(al, p, order=1) / 4
                G += map_coordinates(al * g, p, order=1) / 4
        rgb = np.where(A > 1e-3, G / np.maximum(A, 1e-3), 200)
        o = np.dstack([rgb, rgb, rgb, A * 255])
        o[A < .02] = 0
        out[v] = Image.fromarray(np.clip(o + .5, 0, 255).astype(np.uint8), "RGBA")
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("sheet")
    p.add_argument("--back", help="the sheet that gives the back view")
    p.add_argument("--out")
    p.add_argument("--install", action="store_true")
    a = p.parse_args()
    got = cut(a.sheet, a.back)
    if a.out:
        Path(a.out).mkdir(parents=True, exist_ok=True)
        for v, im in got.items():
            im.save(Path(a.out) / f"Normal_{v}.png")
    if a.install:
        sys.path.insert(0, str(HERE))
        from artwrite import TextureWriter
        tw = TextureWriter(__file__, provenance={"kind": "painted", "source": str(a.sheet), "back": str(a.back or a.sheet)})
        for v, im in got.items():
            tw.save(im, HEAD / f"Normal_{v}.png")
        return 1 if tw.report() else 0


if __name__ == "__main__":
    sys.exit(main())
