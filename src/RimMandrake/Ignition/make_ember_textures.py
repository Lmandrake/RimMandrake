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
    """Compact glowing fire spark: hot yellow-white core, warm orange halo, smooth fade, clean transparent border."""
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    px = img.load()
    c = (n - 1) / 2.0
    max_r = c - 4.0
    stops = [(0.0, (255, 248, 195, 245)), (0.20, (255, 205, 80, 225)), (0.48, (245, 120, 22, 175)),
             (0.78, (185, 45, 8, 65)), (1.0, (110, 18, 4, 0))]
    for y in range(2, n - 2):
        for x in range(2, n - 2):
            r = math.hypot(x - c, y - c) / max_r
            if r <= 1.0:
                px[x, y] = tuple(int(v) for v in ramp(stops, r))
    return _clear_border(img.filter(ImageFilter.GaussianBlur(0.6)), 2)


def streak(w=128, h=32, seed=7):
    """Soft rounded glowing wake behind the spark: gentle organic oval taper with no sharp triangle or flat right edge."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    mid = (h - 1) / 2.0
    max_half = mid - 3.5
    stops = [(0.0, (115, 22, 4, 0)), (0.25, (205, 62, 12, 85)), (0.58, (245, 120, 22, 155)),
             (0.84, (255, 175, 50, 178)), (1.0, (255, 225, 120, 145))]
    for x in range(2, w - 2):
        t = (x - 2) / float(w - 5)
        # Smooth rounded cap at the head (right) and long soft taper at the tail (left)
        right_cap = math.sin(min(1.0, (1.0 - t) / 0.18) * (math.pi * 0.5))
        left_taper = t ** 0.75
        half = max_half * (0.16 + 0.74 * math.sin(t * math.pi * 0.85))
        wobble = 0.8 * math.sin(t * 9.0 + seed)
        for y in range(2, h - 2):
            d = abs((y - mid) - wobble) / max(half, 0.5)
            if d <= 1.0:
                r, g, b, a = ramp(stops, t)
                radial = (1.0 - d * d) ** 1.4
                px[x, y] = (int(r), int(g), int(b), int(a * radial * right_cap * left_taper))
    return _clear_border(img.filter(ImageFilter.GaussianBlur(1.0)), 2)


def smoke(w=256, h=64, seed=11):
    """Soft billowing warm soot-grey smoke wisp trailing from the spark: warm grey-brown (R > G > B) so it never reads
    as a cold bluish-grey or bluish-white painted line over warm dawn soil or orange firelight."""
    rnd = random.Random(seed)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    mid = (h - 1) / 2.0
    puffs = [(rnd.uniform(0.16, 0.84), rnd.uniform(-0.22, 0.22), rnd.uniform(0.11, 0.17)) for _ in range(16)]
    for x in range(3, w - 3):
        t = (x - 3) / float(w - 7)
        # Smooth rounded taper at both ends: soft wispy fade on left (tail) and gentle pinch into the spark on right (head)
        left_fade = (t / 0.34) ** 1.4 if t < 0.34 else 1.0
        right_fade = ((1.0 - t) / 0.20) ** 1.0 if t > 0.80 else 1.0
        env_x = min(1.0, left_fade) * min(1.0, right_fade)
        sway = 0.15 * math.sin(t * 8.5 + 0.6) * (0.35 + 0.65 * (1.0 - t))
        for y in range(3, h - 3):
            v = (y - mid) / (mid - 3.0)
            # Soft radial vertical bell so smoke never hits a flat top/bottom border
            y_bell = max(0.0, 1.0 - v * v) ** 1.9
            width = 0.22 + 0.42 * math.sin(t * math.pi * 0.88)
            dv = abs(v - sway) / max(width, 0.08)
            body = max(0.0, 1.0 - dv * dv) ** 1.6 * (0.28 + 0.72 * t)
            puff = 0.0
            for (pt, pv, pr) in puffs:
                dd = math.hypot((t - pt) * 2.0, (v - (pv * (0.4 + 0.6 * t) + sway)) * 1.05) / (pr * 2.3)
                if dd < 1.0:
                    puff = max(puff, (1.0 - dd * dd) ** 1.5 * (0.40 + 0.60 * t))
            a = min(1.0, (body * 0.58 + puff * 0.78) * env_x * y_bell)
            if a > 0.0:
                # Bright warm smoky grey-brown (R ~ 166..196, G ~ 144..172, B ~ 118..144): R - B >= 46 keeps warm soot
                # hue (no cold blue cast) while reading clearly over dawn soil and orange firelight.
                mix = 0.35 * (1.0 - t) + 0.65 * puff
                r = int(lerp(166, 196, mix))
                g = int(lerp(144, 172, mix))
                b = int(lerp(118, 144, mix))
                px[x, y] = (r, g, b, int(a * 172))
    return _clear_border(img.filter(ImageFilter.GaussianBlur(1.8)), 2)


def main(out):
    os.makedirs(out, exist_ok=True)
    head().save(os.path.join(out, "RM_EmberHead.png"))
    streak().save(os.path.join(out, "RM_EmberStreak.png"))
    smoke().save(os.path.join(out, "RM_EmberSmoke.png"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
