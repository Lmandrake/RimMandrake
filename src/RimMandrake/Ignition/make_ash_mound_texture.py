#!/usr/bin/env python3
"""make_ash_mound_texture.py -- writes the placeholder picture of RM_AshMound (bar ash: "... sees a mound where supplies
are buried ...").

A heap of fallen ash seen from above, slumped as loose ash lies: low and wide, a broad flat top that runs down in soft
lobes into the ash cover around it, its edge fading over a wide powdery foot, in the cover's own grey
(RM_AshCoverLook.Grey, read from the C# so the two never part) with soft shading only (a little lighter toward the upper
left, a little darker on the lower right) and the cover's grains. His words at the 0.2.0 walk (ArchBig, 2026-12-12): "Ash
heaps read a bit more like conical boulders need to look more like slumped ash". The heap before this one had a lit crown
and a dark shaded side with a hard outline and a ground shadow: the shading made the boulder. selftest_ash_mound_visible.py
reads its grey, its soft shading, its soft foot and its width. Dedicated art can replace it through `art install`.

    python3 src/RimMandrake/Ignition/make_ash_mound_texture.py <out.png>
    python3 src/RimMandrake/Utils/art/art.py install Ignition Things/Misc/RM_AshMound.png --file <out.png> \
        --reason script:src/RimMandrake/Ignition/make_ash_mound_texture.py --why "..."
"""
import math
import os
import random
import re
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def ash_grey():
    """RM_AshCoverLook.Grey and Warm from the C# kernel (the cover's grey)."""
    src = open(os.path.join(HERE, "Source", "Kernel", "RM_AshCoverLook.cs"), encoding="utf-8").read()
    g = float(re.search(r"const double Grey = ([0-9.]+);", src).group(1))
    w = float(re.search(r"const double Warm = ([0-9.]+);", src).group(1))
    return g, w


N = 128
GREY, WARM = ash_grey()
# The cover draws darker than its texture grey: its texture alpha (0.80 .. 1.0) lets the ground show through. Measured on
# Steve2 2026-12-12 (ash_cover_look, storm, midday, sand): whole cover 0.53 against the texture's 0.58. The heap is drawn
# at that drawn grey, so heap and cover read as one ash.
DRAWN = 0.53 / 0.58
GREY = GREY * DRAWN
rnd = random.Random(23)

# the heap: a few overlapping low lobes, wider than deep, so its outline wanders and its top is broad
LOBES = [(0.50, 0.52, 0.26, 0.19, 1.00), (0.31, 0.49, 0.17, 0.14, 0.85), (0.69, 0.58, 0.18, 0.13, 0.80),
         (0.44, 0.66, 0.15, 0.10, 0.65), (0.60, 0.38, 0.16, 0.10, 0.60), (0.22, 0.58, 0.10, 0.08, 0.45),
         (0.79, 0.46, 0.10, 0.08, 0.45), (0.36, 0.34, 0.11, 0.08, 0.40)]

# rough loose ash: periodic value noise on two scales, added to the height (small slumps and runnels) and to the edge
LAT = [[rnd.random() for _ in range(10 * 10)], [rnd.random() for _ in range(14 * 14)]]


def noise(lat, cells, u, v):
    fx, fy = u * cells, v * cells
    x0, y0 = int(math.floor(fx)) % cells, int(math.floor(fy)) % cells
    tx, ty = fx - math.floor(fx), fy - math.floor(fy)
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    x1, y1 = (x0 + 1) % cells, (y0 + 1) % cells
    a, b, c, d = lat[y0 * cells + x0], lat[y0 * cells + x1], lat[y1 * cells + x0], lat[y1 * cells + x1]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def lobe(u, v, cx, cz, rx, rz, w):
    r2 = ((u - cx) / rx) ** 2 + ((v - cz) / rz) ** 2
    return w * math.exp(-1.6 * r2)


def height(x, y):
    u, v = x / N, y / N
    s = sum(lobe(u, v, *L) for L in LOBES)
    s *= 0.82 + 0.36 * noise(LAT[0], 10, u, v)               # a wandering outline, not scalloped
    # slumped: the top flattens (loose ash slides off a crest), the sides run out long and low
    h = 0.32 * (1.0 - math.exp(-1.1 * s))
    return h * (0.95 + 0.10 * noise(LAT[1], 14, u, v))       # a few soft slumps on its face


H = [[height(x + 0.5, y + 0.5) for x in range(N)] for y in range(N)]
TOP = max(max(r) for r in H)
lx, ly, lz = -0.45, -0.55, 0.70           # light from the upper left, high: soft shading only
ln = math.sqrt(lx * lx + ly * ly + lz * lz)
lx, ly, lz = lx / ln, ly / ln, lz / ln
FLAT = lz                                   # the light a flat cover takes: the heap is the cover's grey where it lies flat

img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
px = img.load()
for y in range(N):
    for x in range(N):
        h = H[y][x]
        foot = h / TOP
        if foot < 0.06:
            continue
        dx = (H[y][min(N - 1, x + 1)] - H[y][max(0, x - 1)]) * N * 0.5
        dy = (H[min(N - 1, y + 1)][x] - H[max(0, y - 1)][x]) * N * 0.5
        nx, ny, nz = -0.28 * dx, -0.28 * dy, 1.0      # a low heap: gentle slopes
        nn = math.sqrt(nx * nx + ny * ny + nz * nz)
        lam = (nx * lx + ny * ly + nz * lz) / nn
        g = GREY + 0.40 * (lam - FLAT)            # soft: a few hundredths either way of the cover's grey
        g += rnd.uniform(-0.025, 0.025)           # powder
        grain = rnd.random()
        if grain < 0.012:
            g -= 0.16                              # cinders, as in the cover
        elif grain > 0.988:
            g += 0.10
        # the edge fades over a wide foot into the cover (no outline): alpha rises with the heap's height
        a = min(1.0, max(0.0, (foot - 0.06) / 0.55)) ** 1.3
        a *= rnd.uniform(0.85, 1.0) if a < 0.8 else 1.0
        c = lambda v: max(0, min(255, int(round(255 * v))))
        px[x, y] = (c(g + WARM), c(g), c(g - WARM), c(a))

img.save(sys.argv[1])
