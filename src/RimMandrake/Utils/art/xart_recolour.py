#!/usr/bin/env python3
"""xart_recolour.py - a colour variant made by program: the adult's kept views, painted in the variant's colouring.

A commissioned colour variant (design/RimMandrake/extra_art_commission/commission.csv, slot `variant`) is the same
animal in other colours. Three rounds of drawn variants (2026-11-27 to 2026-12-02) came back from the judge about 70 to
85 percent REGEN, mostly because each drawn view changed the anatomy or the coat between views (item
EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN, its notes). This module takes the colouring from ONE drawn picture (the variant's
east render, a reskin of the adult's east) and paints it onto the adult's own kept east, south and north. The anatomy,
the silhouette, the alpha and the scale of each view are then the adult's by construction, and every view carries the
same colour map.

The method, in CIE Lab:
  1. Crop the variant east to its visible box and resize it onto the adult east's visible box (the variant east was
     drawn as a reskin of the adult east, so the two line up). `overlap` is the IoU of their two masks there. Below
     IOU_MIN the variant was drawn in another pose or form (RM_Sipper's variant: one creature, the adult a swarm): no
     colour map can be read, and `recolour` refuses with NoAlign.
  2. Cluster the adult's colours (all three views) into K clusters. Each cluster's shift is the median of (variant
     colour - adult colour) over the east's interior pixels in that cluster (ERODE px in from every edge). A cluster
     that the interior barely shows keeps its colour.
  3. Each pixel of each adult view moves by the soft-weighted shift of the clusters near it, so the adult's shading
     and detail stay and only the colouring changes. Alpha is the adult's, unchanged. Ink keeps its colour: a pixel
     darker than INK_L in a thin line (ink_mask) is neither read in step 2 nor moved.
  4. The recoloured east must differ from the adult east by MIN_DELTA_E (mean Lab distance), else TooClose refuses.

    python3 src/RimMandrake/Utils/art/xart_recolour.py <adult stem> <variant east png> <out dir>
        writes <out dir>/east.png, south.png, north.png from <adult stem>_east/_south/_north.png; prints the overlap
        (exit 0 written, 1 refused: NOALIGN or TOOCLOSE with its reading, 2 usage)
    xart_drive.py recolour does this for every open commissioned variant (its pictures, then spec and judge).

When the drawn variant east does not line up (NOALIGN) or reads as the adult (TOOCLOSE), `recolour_any` falls back
(2026-12-08): `palette` lays the drawn variant's palette onto the adult's colour clusters by lightness rank, with no
alignment; `morph` makes a darker morph of the adult (a paler one for a dark adult). Alpha and ink stay the adult's.

What it does not do: copy a pattern (stripes, spots) that the drawn variant added; the result is the adult's pattern in
the variant's colours. The judge decides whether that reads as the variant (xart_drive.py spec/judge).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

IOU_MIN = 0.75    # below this the variant east is not a reskin of the adult east: looked at 2026-12-05 on the 72 open
                  # variants, every one under 0.75 was drawn in another pose or form (Sipper, Vennick, Qormot, FeralNerf)
                  # and its map painted body colour over the outline; a wrong map paints colour on the wrong parts
ERODE = 3         # px: the map is read from interior pixels only. Edge pixels misregister by a pixel or two, so an
                  # outline cluster read at the edge takes the body's colour and the outline vanishes (seen on Cleaver)
                  # No hand-made test reaches it (the ink mask covers a clean outline); on real thin bodies it moves the
                  # result: Shulla's views differ by mean delta E 5.5 between ERODE 0 and 3 (looked right at 3)
INK_L = 22.0      # Lab L: a pixel this dark, in a thin line (it does not survive an opening of INK_R px), is the adult's
INK_HOLD_L = 8.0  # Lab L: ink this dark keeps its colour exactly; thin ink between this and INK_L moves part of its
                  # body's shift, in proportion. A thin mid-dark shading line kept unmoved read as a hard dark speck
                  # once the body moved paler (judge 2026-12-08: Krizzak, Silooth, Whisperbird STYLE_OFF)
INK_R = 2         # ink (outline, inner linework) and keeps its colour; a variant drawn without ink (Shulla) otherwise
                  # paints the linework over in body colour. A dark BODY (Aveluthia, SiltLamprey) survives the opening and
                  # takes the variant's colour (a per-cluster dark rule kept those bodies unchanged: looked 2026-12-05)
MIN_DELTA_E = 8.0 # mean Lab distance, recoloured east to adult east: under it the result reads as the adult (looked
                  # 2026-12-05: Pikobis 3.7, Krizzak 3.9, CanopySwinger 5.5, Silooth 6.1, Krykna 7.2 all indistinguishable;
                  # their drawn variants differ from the adult by pattern only, which a colour map cannot carry)
MORPH_DARK = 0.62 # morph: body lightness x this (a darker morph). Looked 2026-12-08 on the 7 pattern-only variants
MORPH_DARK_ADULT_L = 38.0  # an adult body darker than this median Lab L gets a paler morph instead (it cannot go darker)
MORPH_PALE = 0.45 # pale morph: lightness moves this share of the way to white
K = 8             # colour clusters of the adult
SOFT = 60.0       # Lab distance^2 scale of the soft cluster weights (a hard assignment bands the shading)
ALPHA_SOLID = 128
FACINGS = ("east", "south", "north")

_M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
_WHITE = np.array([0.95047, 1.0, 1.08883])


class Refused(ValueError):
    """No colour variant can be made by program from these pictures."""


class NoAlign(Refused):
    """The variant east does not line up with the adult east: no colour map can be read."""


class TooClose(Refused):
    """The recoloured east reads as the adult: the drawn variant differs by pattern, not by colour."""


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ _M.T / _WHITE
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def lab_to_srgb(lab: np.ndarray) -> np.ndarray:
    fy = (lab[..., 0] + 16) / 116
    f = np.stack([fy + lab[..., 1] / 500, fy, fy - lab[..., 2] / 200], -1)
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * _WHITE
    c = xyz @ np.linalg.inv(_M).T
    c = np.where(c > 0.0031308, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055, 12.92 * c)
    return np.clip(c * 255 + 0.5, 0, 255).astype(np.uint8)


def load(p) -> np.ndarray:
    return np.asarray(Image.open(p).convert("RGBA")).astype(np.float64)


def visible_box(a: np.ndarray) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(a[..., 3] > ALPHA_SOLID)
    if not len(ys):
        raise NoAlign("no solid pixel")
    return ys.min(), ys.max() + 1, xs.min(), xs.max() + 1


def _erode(m: np.ndarray, n: int) -> np.ndarray:
    for _ in range(n):
        p = np.pad(m, 1)
        m = m & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return m


def _dilate(m: np.ndarray, n: int) -> np.ndarray:
    for _ in range(n):
        p = np.pad(m, 1)
        m = m | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return m


def ink_mask(view: np.ndarray) -> np.ndarray:
    """The adult's ink: solid pixels darker than INK_L that lie in no dark region thicker than 2*INK_R px."""
    dark = (view[..., 3] > ALPHA_SOLID) & (srgb_to_lab(view[..., :3])[..., 0] < INK_L)
    return dark & ~_dilate(_erode(dark, INK_R), INK_R)


def _kmeans(x: np.ndarray, k: int, iters: int = 30) -> np.ndarray:
    rng = np.random.default_rng(0)                    # seeded: the same inputs give the same pictures
    k = min(k, len(np.unique(x.round(1), axis=0)))
    c = x[rng.choice(len(x), k, replace=False)]
    for _ in range(iters):
        lab = ((x[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
        c = np.array([x[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
    return c


def colour_map(adult_east: np.ndarray, variant_east: np.ndarray, adult_views: list[np.ndarray]):
    """(centres, shifts, overlap): the adult's Lab colour clusters and each cluster's shift to the variant's colour."""
    ay0, ay1, ax0, ax1 = visible_box(adult_east)
    vy0, vy1, vx0, vx1 = visible_box(variant_east)
    v = Image.fromarray(variant_east[vy0:vy1, vx0:vx1].astype(np.uint8)).resize((ax1 - ax0, ay1 - ay0), Image.LANCZOS)
    vc = np.asarray(v).astype(np.float64)
    ac = adult_east[ay0:ay1, ax0:ax1]
    ma, mv = ac[..., 3] > ALPHA_SOLID, vc[..., 3] > ALPHA_SOLID
    overlap = float((ma & mv).sum()) / max(1, int((ma | mv).sum()))
    if overlap < IOU_MIN:
        raise NoAlign(f"overlap {overlap:.3f} < {IOU_MIN}: the variant east is not a reskin of the adult east")
    both = _erode(ma & mv, ERODE) & ~ink_mask(ac)
    la, lv = srgb_to_lab(ac[..., :3])[both], srgb_to_lab(vc[..., :3])[both]
    pool = np.concatenate([srgb_to_lab(a[..., :3])[a[..., 3] > ALPHA_SOLID] for a in adult_views])
    cen = _kmeans(pool[:: max(1, len(pool) // 20000)], K)
    near = ((la[:, None] - cen[None]) ** 2).sum(-1).argmin(1)
    shifts = np.zeros_like(cen)
    for i in range(len(cen)):
        if (near == i).sum() > 20:   # a cluster the east's interior barely shows (an outline) keeps its colour
            shifts[i] = np.median(lv[near == i] - la[near == i], 0)
    return cen, shifts, overlap


def apply_map(view: np.ndarray, cen: np.ndarray, shifts: np.ndarray) -> np.ndarray:
    lab = srgb_to_lab(view[..., :3])
    d = ((lab[..., None, :] - cen) ** 2).sum(-1)
    w = np.exp(-(d - d.min(-1, keepdims=True)) / SOFT)
    w /= w.sum(-1, keepdims=True)
    shift = (w[..., None] * shifts).sum(-2)
    ink = ink_mask(view)                       # the adult's linework stays: near-black ink fully, a mid-dark thin line
    hold = np.clip((lab[..., 0] - INK_HOLD_L) / (INK_L - INK_HOLD_L), 0, 1)   # moves with its body by its lightness
    shift[ink] *= hold[ink][:, None]
    rgb = lab_to_srgb(lab + shift)
    return np.concatenate([rgb, view[..., 3:4].astype(np.uint8)], -1)   # the adult's alpha, unchanged


def recolour(adult: dict, variant_east) -> tuple[dict, float]:
    """adult: facing -> png path (east, south, north). Returns (facing -> RGBA uint8 array, overlap).
    Refuses with NoAlign (the variant east is another pose or form) or TooClose (the result reads as the adult)."""
    views = {f: load(adult[f]) for f in FACINGS}
    cen, shifts, overlap = colour_map(views["east"], load(variant_east), list(views.values()))
    out = {f: apply_map(a, cen, shifts) for f, a in views.items()}
    de = delta_e(views["east"], out["east"])
    if de < MIN_DELTA_E:
        raise TooClose(f"mean delta E {de:.1f} < {MIN_DELTA_E}: the recoloured east reads as the adult")
    return out, overlap


def palette_map(variant_east: np.ndarray, adult_views: list[np.ndarray]):
    """(centres, shifts): the drawn variant's palette laid onto the adult's colour clusters by luminance rank, with no
    alignment. Both colourings are clustered (ink left out); each adult cluster takes the variant colour at the same
    place in the share-weighted lightness order (darkest adult tone -> darkest variant tone, and so on)."""
    def tones(views):
        px = np.concatenate([srgb_to_lab(v[..., :3])[(v[..., 3] > ALPHA_SOLID) & ~ink_mask(v)] for v in views])
        if len(px) < K:
            raise NoAlign("too few solid pixels to read a palette")
        px = px[:: max(1, len(px) // 20000)]
        cen = _kmeans(px, K)
        share = np.bincount(((px[:, None] - cen[None]) ** 2).sum(-1).argmin(1), minlength=len(cen)) / len(px)
        o = np.argsort(cen[:, 0])
        return cen[o], share[o]
    acen, ash = tones(adult_views)
    vcen, vsh = tones([variant_east])
    aq = np.cumsum(ash) - ash / 2                       # each adult tone's middle place in the lightness order
    vq = np.cumsum(vsh) - vsh / 2
    target = np.stack([np.interp(aq, vq, vcen[:, c]) for c in range(3)], -1)
    return acen, target - acen


def morph_map(adult_views: list[np.ndarray]):
    """(centres, shifts): a colour morph of the adult when no drawn colouring can be read: a darker morph (lightness
    x MORPH_DARK), or a paler one for a dark adult (body lightness under MORPH_DARK_ADULT_L). Real herds vary this way."""
    px = np.concatenate([srgb_to_lab(v[..., :3])[(v[..., 3] > ALPHA_SOLID) & ~ink_mask(v)] for v in adult_views])
    if len(px) < K:
        raise TooClose("too few solid pixels to morph")
    px = px[:: max(1, len(px) // 20000)]
    cen = _kmeans(px, K)
    tgt = cen.copy()
    if np.median(px[:, 0]) < MORPH_DARK_ADULT_L:
        tgt[:, 0] = cen[:, 0] + (100 - cen[:, 0]) * MORPH_PALE
        tgt[:, 1:] *= 0.75
    else:
        tgt[:, 0] = cen[:, 0] * MORPH_DARK
        tgt[:, 1:] *= 0.9
    return cen, tgt - cen


def recolour_any(adult: dict, variant_east) -> tuple[dict, dict]:
    """The colour variant by the first method that works: `map` (recolour: the drawn variant east lines up), `palette`
    (it does not line up: its palette by lightness rank), `morph` (either reads as the adult: a darker or paler morph).
    Returns (facing -> RGBA uint8 array, info {method, overlap, why}). Alpha and ink are the adult's in every method."""
    try:
        out, ov = recolour(adult, variant_east)
        return out, {"method": "map", "overlap": ov, "why": ""}
    except Refused as e:
        why = f"{type(e).__name__.upper()}: {e}"
    views = {f: load(adult[f]) for f in FACINGS}
    if why.startswith("NOALIGN"):
        try:
            cen, shifts = palette_map(load(variant_east), list(views.values()))
        except NoAlign as e:
            why += f"; palette unreadable: {e}"
        else:
            out = {f: apply_map(a, cen, shifts) for f, a in views.items()}
            if delta_e(views["east"], out["east"]) >= MIN_DELTA_E:
                return out, {"method": "palette", "overlap": None, "why": why}
            why += "; palette too close to the adult"
    cen, shifts = morph_map(list(views.values()))
    out = {f: apply_map(a, cen, shifts) for f, a in views.items()}
    de = delta_e(views["east"], out["east"])
    if de < MIN_DELTA_E:
        raise TooClose(f"{why}; morph mean delta E {de:.1f} < {MIN_DELTA_E}")
    return out, {"method": "morph", "overlap": None, "why": why}


def delta_e(a: np.ndarray, b: np.ndarray) -> float:
    m = a[..., 3] > ALPHA_SOLID
    return float(np.sqrt(((srgb_to_lab(a[..., :3])[m] - srgb_to_lab(b[..., :3].astype(np.float64))[m]) ** 2).sum(-1)).mean())


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    stem, var, out = argv
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        res, ov = recolour({f: f"{stem}_{f}.png" for f in FACINGS}, var)
    except Refused as e:
        print(type(e).__name__.upper() + ":", e)
        return 1
    for f, a in res.items():
        Image.fromarray(a).save(out / f"{f}.png")
    print(f"overlap {ov:.2f}; wrote {out}/east.png, south.png, north.png")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
