"""Trim the close-trunk fork that leaves the far canopy silhouette, then drop the floating tip."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

def components(mask):
    """Yield boolean masks of 8-connected components of mask (PIL flood fill, numpy only)."""
    work = Image.fromarray(np.where(mask, 255, 0).astype(np.uint8))
    arr = np.asarray(work)
    seen = np.zeros(mask.shape, bool)
    ys, xs = np.nonzero(mask)
    for y, x in zip(ys, xs):
        if seen[y, x]:
            continue
        im = work.copy()
        ImageDraw.floodfill(im, (int(x), int(y)), 128, thresh=0)
        comp = np.asarray(im) == 128
        seen |= comp
        yield comp

def grow(mask, r):
    if r == 0:
        return mask.astype(bool)
    return np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * r + 1))) > 0

def trim(trunk_path, canopy_path, out_path, slack=4, min_fork=400, feather=3):
    t = Image.open(trunk_path).convert("RGBA")
    rgba = np.asarray(t).copy()
    a = rgba[..., 3].astype(np.float32)
    c = Image.open(canopy_path).convert("RGBA").getchannel("A").resize(t.size, Image.LANCZOS)
    cd = np.asarray(c.filter(ImageFilter.MaxFilter(2 * slack + 1)))
    solid = a >= 128
    rows = np.nonzero(solid.any(axis=1))[0]
    mid = (rows.min() + rows.max()) / 2
    stray = solid & (cd < 64)
    fork = np.zeros_like(stray)
    for comp in components(stray):
        ys = np.nonzero(comp)[0]
        if comp.sum() >= min_fork and ys.mean() < mid:
            fork |= comp
    # Take the fork's soft fringe too: the part below the cutout alpha would stay as a sliver.
    soft = (a >= 16) & (cd < 64)
    for comp in components(soft):
        if (comp & fork).any():
            fork |= comp
    cut = grow(fork, 1)
    a[cut] = 0
    # Thin strands left along the cut (width <= 4 px) read as a detached thread at close zoom.
    near = grow(cut, 6)
    body = a >= 16
    opened = grow(~grow(~body, 2), 2)
    a[near & body & ~opened] = 0
    # A tip that the cut left floating would show as an island at close zoom.
    vis = a >= 16
    comps = sorted(components(vis), key=lambda m: -int(m.sum()))
    for comp in comps[1:]:
        if (comp & near).any():
            a[comp] = 0
    # Feather the new edge so the cutout shader finds a taper, not a cliff.
    for d in range(1, feather + 1):
        ring = grow(cut, d) & ~grow(cut, d - 1) & (a > 0)
        a[ring] *= d / (feather + 1)
    rgba[..., 3] = np.clip(a, 0, 255).astype(np.uint8)
    Image.fromarray(rgba).save(out_path, optimize=True)
    return int(fork.sum())

if __name__ == "__main__":
    print(trim(*sys.argv[1:4]))
