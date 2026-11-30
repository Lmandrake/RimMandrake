"""The ground basin of a fountain picture, read from its alpha: centre x, outer width and base line y.

    basin_measure.py <png>...

- outer width: the widest silhouette row (alpha >= 128); centre x: the mean mid-point of the rows within 2 px of it.
- base line y: the lowest point of the basin's bottom rim. The front spillway, its spill and splash hide that point, so
  it is fitted: in the flank columns (0.45 to 0.9 of the half-width from the centre, clear of any spill) the lowest
  opaque row is the basin's bottom arc y = c + b*sqrt(1 - (dx/a)^2), a = width/2; c and b by least squares, base = c + b.
"""
import sys

import numpy as np
from PIL import Image


def basin(path, thr=128):
    m = np.array(Image.open(path).convert("RGBA"))[:, :, 3] >= thr
    H, Wd = m.shape
    L = np.full(H, -1); R = np.full(H, -1)
    for y in range(H):
        xs = np.flatnonzero(m[y])
        if xs.size:
            L[y], R[y] = xs[0], xs[-1]
    w = np.where(L >= 0, R - L + 1, 0)
    W = int(w.max())
    rows = np.flatnonzero(w >= W - 2)
    cx = float(np.mean((L[rows] + R[rows]) / 2))
    a = W / 2.0
    pts = []
    for x in range(Wd):
        u = abs(x + 0.5 - (cx + 0.5)) / a
        if 0.45 <= u <= 0.9:
            ys = np.flatnonzero(m[:, x])
            if ys.size:
                pts.append((np.sqrt(1 - u * u), ys[-1] + 1.0))   # +1: the bottom edge of the lowest pixel
    s = np.array([p[0] for p in pts]); yb = np.array([p[1] for p in pts])
    A = np.stack([np.ones_like(s), s], 1)
    (c, b), *_ = np.linalg.lstsq(A, yb, rcond=None)
    return dict(cx=cx, width=W, base=float(c + b), c=float(c), b=float(b), equator=int(rows.max()))


if __name__ == "__main__":
    for p in sys.argv[1:]:
        r = basin(p)
        print(f"{p.split('/')[-1]}: centre x {r['cx']:.1f}  outer width {r['width']}  base line y {r['base']:.1f}"
              f"  (arc c {r['c']:.1f}, b {r['b']:.1f})")
