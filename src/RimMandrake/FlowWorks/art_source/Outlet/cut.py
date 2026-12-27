"""cut.py: premultiplied picture helpers shared by cutout.py (outlet) and ../Intake/cutout.py. A picture is a float array h x w x 4."""
import numpy as np
from PIL import Image


def pre(im):
    a = np.asarray(im.convert("RGBA")).astype(np.float32); a[..., :3] *= a[..., 3:] / 255; return a


def un(q):
    A = np.clip(q[..., 3], 0, 255)
    o = np.dstack([np.clip(np.where(A > 0, q[..., i] * 255 / np.maximum(A, 1e-3), 0), 0, 255) for i in range(3)] + [A]); o[A < 8] = 0
    return Image.fromarray(o.round().astype(np.uint8), "RGBA")


def warp(a, k, dx, dy, c=(256, 255), n=512):
    """a square panel of any size on the n canvas: scaled by k about c, then moved by (dx, dy); drawn at 2x and averaged down"""
    f = a.shape[0] / n; N = n * 2; s = f / k / 2
    m = (s, 0, (c[0] - (c[0] + dx) / k) * f, 0, s, (c[1] - (c[1] + dy) / k) * f)
    return np.dstack([np.asarray(Image.fromarray(a[..., i]).transform((N, N), Image.AFFINE, m, Image.BICUBIC)).reshape(n, 2, n, 2).mean((1, 3))
                      for i in range(4)])


def smooth(v, a, b):
    u = np.clip((v - a) / (b - a), 0, 1); return u * u * (3 - 2 * u)


def span(v):
    """first and last+1 index where an alpha line is solid"""
    i = np.where(v > 128)[0]; return int(i[0]), int(i[-1]) + 1


def squeeze(a, k, c, to):
    """each row y scaled across by k[y], its centre moved from c to c + (to - c) * weight, with weight 0 where k is 1 by choice"""
    n = a.shape[0]; x = np.arange(n); o = np.zeros_like(a)
    for y in range(n):
        ky, w = k[y]
        if w == 0:
            o[y] = a[y]; continue
        xs = c + (x + .5 - (c + (to - c) * w)) / ky - .5
        for i in range(4):
            o[y, :, i] = np.interp(xs, x, a[y, :, i])
    return o
