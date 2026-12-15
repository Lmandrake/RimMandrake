#!/usr/bin/env python3
"""make_ember_textures.py -- writes the two pictures of an ember in flight (bar embers; RM_IgnitionDraw.EmberGlow).

The user's look at the walk, 2026-12-12: embers "read as green, and look more like little grass seeds being thrown
around. They need to look a lot more like bits of fire with smoke streamers or something to indicate motion."
The user's look, 2026-12-15: "jerky little glowing dots with white tails that lurch and stutter forward. Bad design."
The game tints both pictures along the ember's glow ramp (RM_EmberLook.Colour: hot orange to dull deep red, never
white) on the post-light alpha shader, so the drawn colour is the picture times that tint; the grey smoke streamer is
gone. Both pictures have the bright end at the right (+x); the game turns the streak along the flight:
  RM_EmberHead    a round glow: bright core, orange halo, fading red edge (the head, and at 2.6 times the size and
                  faint, the halo around it).
  RM_EmberStreak  a tapering tail, bright at the head end, orange, then deep red, then nothing (the faint short trail).
No pixel of either is green: hue of every visible pixel lies between 0 and 60 degrees
(selftest_ember_reads_as_fire.py reads this; selftest_ember_moves_smoothly.py reads the drawn colour).

    python3 src/RimMandrake/Ignition/make_ember_textures.py <out dir>
    python3 src/RimMandrake/Utils/art/art.py install Ignition Things/Mote/RM_EmberHead.png --file <dir>/RM_EmberHead.png \
        --reason script:src/RimMandrake/Ignition/make_ember_textures.py --why "..."
"""
import math
import os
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


def main(out):
    os.makedirs(out, exist_ok=True)
    head().save(os.path.join(out, "RM_EmberHead.png"))
    streak().save(os.path.join(out, "RM_EmberStreak.png"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
