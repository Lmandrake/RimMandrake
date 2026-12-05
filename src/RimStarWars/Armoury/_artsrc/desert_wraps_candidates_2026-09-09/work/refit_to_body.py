#!/usr/bin/env python3
"""refit_to_body.py - DESERT_WRAPS_ART_COMMISSION_1: re-fit each worn desert-wrap texture to the REAL vanilla body.

Why: the matrix was conformed to synthetic rounded boxes (make_bodytype_refs.py), not to bodies. In the game (ArchSmall,
2026-12-05, jawa/pawn_portrait) a fresh judge refused 52 of 60 worn cells: bare body at the Female hips, Fat flanks,
Hulk arms and legs, Male/Thin bottom strip, and most east views.

The body: Things/Pawn/Humanlike/Bodies/Naked_<Body>_<facing>, exported from the running game with jawa/texture_export
(128 px). Ludeon's art, so it is read as a SHAPE only and is never committed or composited: regenerate it with
Transient-style driver `jawa/texture_export` into --bodies. Checked against the game's own bare renders: 99.0-99.7% of
each texture's pixels lie inside the rendered body; portrait px = 0.5625 * texture px (512 canvas) + 48.

The method (keeps our own drawing - seams, bands, plates, colour - and moves only its geometry):
- M = body alpha (nearest-upscaled to 512). M_inner = M minus the body's own dark outline (body pixels darker than
  --outline-luma), so the vanilla outline frames the cloth as it does for vanilla apparel.
- Vertical: the garment's top row maps to M's top row; its hem maps to M's bottom row. The hem is a LOW percentile of
  the per-column bottoms over the central columns (--hem-pct), so a ragged hem (Draped) overshoots and is clipped,
  never stops short of the feet.
- Horizontal, per target row: the source row's cloth span [a, b] is resampled onto M's span [c, d] in that row.
- See-through seams of the source art (alpha gaps between bands) would show skin when worn: inside M_inner every pixel
  under alpha 200 takes its nearest solid neighbour's colour and full alpha (fill_holes).
- Alpha = garment alpha x M_inner. Pixels with alpha < 32 snap to 0 (the matrix's alpha floor).
Round 2 (2026-12-05, ArchSmall): a fresh judge passed all 60 worn cells
(design/Jawa/desert_wraps_judging/2026-12-05_worn_fit_round2.md).

Usage: refit_to_body.py --src DIR --bodies DIR --out DIR [--styles Spiral,Banded,...] [--only Body_facing,...]
--src holds <Style>/Wraps_<Body>_<facing>.png of the UNFITTED matrix. It is never the live Textures folder: since
3465fa8e230 that folder holds this script's own output, and fitting a fitted picture again changes it. Extract the
unfitted matrix from the commit before it:
  git archive 3465fa8e230^ src/RimStarWars/Armoury/Textures/SWApparel/DesertWraps | tar -x -C <tmp>
Exit 0 all written; 1 a cell could not be fitted (printed); 2 could not look (missing input).
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 6))
LIVE = os.path.realpath(os.path.join(ROOT, "src/RimStarWars/Armoury/Textures/SWApparel/DesertWraps"))
BODIES = ["Male", "Female", "Fat", "Hulk", "Thin"]
FACINGS = ["south", "north", "east"]
STYLES = ["Spiral", "Banded", "Segmented", "Draped"]


def body_masks(path, outline_luma):
    b = Image.open(path).convert("RGBA").resize((512, 512), Image.NEAREST)
    a = np.asarray(b).astype(int)
    m = a[:, :, 3] > 127
    luma = 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]
    inner = m & (luma > outline_luma)
    return m, inner


def spans(mask):
    rows = {}
    for y in np.nonzero(mask.any(1))[0]:
        xs = np.nonzero(mask[y])[0]
        rows[int(y)] = (int(xs.min()), int(xs.max()))
    return rows


def refit(src, m, inner, hem_pct):
    s = np.asarray(src.convert("RGBA")).astype(np.float32)
    sa = s[:, :, 3] > 32
    if not sa.any() or not m.any():
        return None, "empty source or body"
    s_rows = spans(sa)
    t_rows = spans(m)
    g0 = min(s_rows)
    xs = np.nonzero(sa.any(0))[0]
    lo, hi = xs.min(), xs.max()
    w = hi - lo
    cols = range(int(lo + 0.2 * w), int(hi - 0.2 * w) + 1)
    bottoms = [int(np.nonzero(sa[:, x])[0].max()) for x in cols if sa[:, x].any()]
    g1 = int(np.percentile(bottoms, hem_pct)) if bottoms else max(s_rows)
    m0, m1 = min(t_rows), max(t_rows)
    if g1 <= g0 or m1 <= m0:
        return None, "degenerate span"
    out = np.zeros_like(s)
    src_rows = sorted(s_rows)
    for y in range(m0, m1 + 1):
        if y not in t_rows:
            continue
        sy = g0 + (y - m0) * (g1 - g0) / float(m1 - m0)
        sy = int(round(min(max(sy, g0), max(s_rows))))
        if sy not in s_rows:  # a gap row in the source: take the nearest row that has cloth
            sy = min(src_rows, key=lambda r: abs(r - sy))
        a, b = s_rows[sy]
        c, d = t_rows[y]
        if d <= c:
            continue
        tx = np.arange(c, d + 1)
        sx = a + (tx - c) * (b - a) / float(max(d - c, 1))
        x0 = np.floor(sx).astype(int).clip(0, 511)
        x1 = (x0 + 1).clip(0, 511)
        f = (sx - x0)[:, None]
        row = s[sy]
        out[y, c:d + 1] = row[x0] * (1 - f) + row[x1] * f
    out = fill_holes(out, inner)
    if np.any(out[:, :, 3][inner] < 255):
        return None, "could not fill the body interior with opaque cloth"
    out[:, :, 3] *= inner
    out[:, :, 3][out[:, :, 3] < 32] = 0
    out[out[:, :, 3] == 0] = 0
    return Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGBA"), None


def fill_holes(out, inner, solid=200.0):
    """The source art has see-through seams between its bands (alpha gaps): worn, those show the skin under them. Inside
    the body every pixel is cloth: a pixel under `solid` alpha takes the colour of its nearest solid neighbour (grown one
    ring at a time) and full alpha. Edges outside M_inner are left to the clip."""
    a = out[:, :, 3]
    known = a >= solid
    rgb = out[:, :, :3].copy()
    rgb[~known] = 0
    todo = inner & ~known
    for _ in range(64):
        if not todo.any():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros(a.shape, np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            k = np.roll(np.roll(known, dy, 0), dx, 1)
            c = np.roll(np.roll(rgb, dy, 0), dx, 1)
            acc += c * k[:, :, None]
            cnt += k
        grow = todo & (cnt > 0)
        rgb[grow] = acc[grow] / cnt[grow][:, None]
        known = known | grow
        todo = todo & ~grow
    res = out.copy()
    fill = inner & (a < solid) & known
    res[:, :, :3][fill] = rgb[fill]
    res[:, :, 3][inner & known] = 255.0
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--bodies", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--styles", default=",".join(STYLES))
    ap.add_argument("--only", default="")
    ap.add_argument("--outline-luma", type=float, default=60.0)
    ap.add_argument("--hem-pct", type=float, default=20.0)
    a = ap.parse_args()
    if os.path.realpath(a.src) == LIVE:
        print("COULD NOT LOOK: --src is the live Textures folder, which already holds fitted art (see the docstring)")
        return 2
    only = {x for x in a.only.split(",") if x}
    bad = 0
    for st in [x for x in a.styles.split(",") if x]:
        os.makedirs(os.path.join(a.out, st), exist_ok=True)
        for b in BODIES:
            for f in FACINGS:
                if only and "%s_%s" % (b, f) not in only:
                    continue
                bp = os.path.join(a.bodies, "Naked_%s_%s.png" % (b, f))
                sp = os.path.join(a.src, st, "Wraps_%s_%s.png" % (b, f))
                if not (os.path.exists(bp) and os.path.exists(sp)):
                    print("COULD NOT LOOK: %s or %s missing" % (bp, sp))
                    return 2
                m, inner = body_masks(bp, a.outline_luma)
                img, err = refit(Image.open(sp), m, inner, a.hem_pct)
                if img is None:
                    print("FAIL %s %s_%s: %s" % (st, b, f, err))
                    bad += 1
                    continue
                img.save(os.path.join(a.out, st, "Wraps_%s_%s.png" % (b, f)))
    print("%s: %s" % ("FAIL" if bad else "DONE", a.out))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
