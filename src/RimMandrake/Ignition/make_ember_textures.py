#!/usr/bin/env python3
"""make_ember_textures.py -- writes the three pictures of an ember in flight (bar embers; RM_IgnitionDraw.EmberGlow).

The user's look at the walk, 2026-12-12: embers "read as green, and look more like little grass seeds being thrown
around. They need to look a lot more like bits of fire with smoke streamers or something to indicate motion."
An ember is drawn from three pictures, all with the bright end at the right (+x); the game turns each along the flight:
  RM_EmberHead    a round glow: white-yellow core, orange halo, fading red edge (additive glow shader).
  RM_EmberStreak  a tapering glowing tail, yellow at the head end, orange, then deep red, then nothing (glow shader).
  RM_EmberSmoke   a wider grey-brown smoke streamer, thickest at the head end, fading away (alpha shader).
No pixel of any of them is green: hue of every visible pixel lies between 0 and 60 degrees or is grey
(selftest_ember_reads_as_fire.py reads this).

    python3 src/RimMandrake/Ignition/make_ember_textures.py <out dir>
    python3 src/RimMandrake/Utils/art/art.py install Ignition Things/Mote/RM_EmberHead.png --file <dir>/RM_EmberHead.png \
        --reason script:src/RimMandrake/Ignition/make_ember_textures.py --why "..."
"""
import math
import os
import random
import sys

from PIL import Image, ImageFilter


def lerp(a, b, t):
    return a + (b - a) * t


def ramp(stops, t):
    """stops: [(t, (r, g, b, a))...] ascending in t -> the colour at t."""
    t = max(0.0, min(1.0, t))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return tuple(lerp(c0[i], c1[i], u) for i in range(4))
    return stops[-1][1]


def _clear_border(img, margin=2):
    """Zero a transparent rim around all four edges so bilinear sampling never wraps bright pixels across u=0/1 or v=0/1."""
    w, h = img.size
    px = img.load()
    for x in range(w):
        for y in range(margin):
            px[x, y] = (0, 0, 0, 0)
            px[x, h - 1 - y] = (0, 0, 0, 0)
    for y in range(h):
        for x in range(margin):
            px[x, y] = (0, 0, 0, 0)
            px[w - 1 - x, y] = (0, 0, 0, 0)
    return img


def head(n=64):
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    px = img.load()
    c = (n - 1) / 2.0
    max_r = c - 2.5
    stops = [(0.0, (255, 250, 200, 255)), (0.22, (255, 215, 90, 255)), (0.5, (255, 130, 25, 220)),
             (0.8, (200, 50, 10, 90)), (1.0, (120, 20, 5, 0))]
    for y in range(2, n - 2):
        for x in range(2, n - 2):
            r = math.hypot(x - c, y - c) / max_r
            if r <= 1.0:
                px[x, y] = tuple(int(v) for v in ramp(stops, r))
    return _clear_border(img, 2)


def streak(w=128, h=32, seed=7):
    """Glowing tail: bright near the right (head end) with a soft fade before the texture edge, tapering to a point at left."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    mid = (h - 1) / 2.0
    max_half = mid - 2.5
    stops = [(0.0, (110, 18, 4, 0)), (0.3, (200, 55, 10, 110)), (0.62, (255, 125, 25, 200)),
             (0.88, (255, 200, 70, 245)), (1.0, (255, 245, 190, 255))]
    for x in range(2, w - 2):
        t = (x - 2) / float(w - 5)
        edge_fade = min(1.0, (w - 3 - x) / 5.0)
        half = max_half * (0.12 + 0.88 * t ** 0.8)
        for y in range(2, h - 2):
            d = abs(y - mid) / max(half, 0.5)
            if d <= 1.0:
                r, g, b, a = ramp(stops, t)
                px[x, y] = (int(r), int(g), int(b), int(a * (1.0 - d * d) * edge_fade))
    return _clear_border(img, 2)


def smoke(w=256, h=64, seed=11):
    """Smoke streamer: thick near the right, thinning and fading to the left, with soft puffs and clean transparent borders."""
    rnd = random.Random(seed)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    mid = (h - 1) / 2.0
    puffs = [(rnd.uniform(0.08, 0.90), rnd.uniform(-0.24, 0.24), rnd.uniform(0.10, 0.18)) for _ in range(9)]
    for x in range(3, w - 3):
        t = (x - 3) / float(w - 7)
        edge_fade = min(1.0, (w - 4 - x) / 10.0) * min(1.0, (x - 2) / 6.0)
        for y in range(3, h - 3):
            v = (y - mid) / (mid - 3.0)
            y_fade = max(0.0, min(1.0, (1.0 - abs(v)) * 4.0))
            body = max(0.0, 1.0 - (abs(v) / (0.12 + 0.52 * t)) ** 2) * (t ** 0.9)
            puff = 0.0
            for (pt, pv, pr) in puffs:
                dd = math.hypot((t - pt) * 2.0, (v - pv * (0.4 + t)) * 1.0) / (pr * 2.5)
                if dd < 1.0:
                    puff = max(puff, (1.0 - dd) ** 1.5 * (0.35 + 0.65 * t))
            a = min(1.0, (body * 0.75 + puff * 0.55) * edge_fade * y_fade)
            if a > 0.0:
                shade = int(lerp(95, 62, t))
                px[x, y] = (shade + 10, shade, shade - 12, int(a * 170))
    return _clear_border(img.filter(ImageFilter.GaussianBlur(1.1)), 2)


def main(out):
    os.makedirs(out, exist_ok=True)
    head().save(os.path.join(out, "RM_EmberHead.png"))
    streak().save(os.path.join(out, "RM_EmberStreak.png"))
    smoke().save(os.path.join(out, "RM_EmberSmoke.png"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
