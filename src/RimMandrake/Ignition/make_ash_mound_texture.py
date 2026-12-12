#!/usr/bin/env python3
"""make_ash_mound_texture.py -- writes the placeholder picture of RM_AshMound (bar ash: "... sees a mound where supplies
are buried ...").

A heap of the fallen ash seen from above: a soft dark base shadow, then a low, lumpy heap with an irregular outline in
the ash's own neutral grey, matte, lit from the upper left (lighter grey crown, dark grey shaded side), with light and
dark grains, in the value range of the fallen ash drift around it as the game draws it (measured on Steve1, 2026-12-12:
drift value 0.13-0.27, a crown at texture value 0.74 drew at 0.65 and read as a pale stone). It reads as ash piled over
something by its shape and shading, not by colour: the first version, a pale
glossy dome, read to a fresh judge as "white glossy ovals that read as eggs or snowballs" (2026-12-12).
selftest_ash_mound_visible.py reads its grey, its near-white share and its shading span. Dedicated art can replace it
through `art install`.

    python3 src/RimMandrake/Ignition/make_ash_mound_texture.py <out.png>
    python3 src/RimMandrake/Utils/art/art.py install Ignition Things/Misc/RM_AshMound.png --file <out.png> \
        --reason script:src/RimMandrake/Ignition/make_ash_mound_texture.py --why "..."
"""
import math
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

N = 128
c = N / 2
rnd = random.Random(11)
img = Image.new("RGBA", (N, N), (0, 0, 0, 0))

# the outline: an ellipse whose radius wanders by a few low harmonics, so the heap is lumpy, not an egg
HARM = [(k, rnd.uniform(0.03, 0.09) / k ** 0.5, rnd.uniform(0, 2 * math.pi)) for k in (2, 3, 5, 7)]


def rim(a):
    return 1.0 + sum(amp * math.cos(k * a + ph) for k, amp, ph in HARM)


rx, rz = 0.44 * N, 0.36 * N
cx, cz = c - 0.02 * N, c - 0.03 * N

# base shadow, offset down and right, blurred
sh = Image.new("RGBA", (N, N), (0, 0, 0, 0))
pts = [(cx + 0.04 * N + math.cos(a) * rx * 1.04 * rim(a), cz + 0.07 * N + math.sin(a) * rz * 1.04 * rim(a))
       for a in [i * 2 * math.pi / 90 for i in range(90)]]
ImageDraw.Draw(sh).polygon(pts, fill=(18, 17, 16, 70))    # faint, under the opaque line: the shadow is ground, not heap
img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(N * 0.04)))

# two small bumps on the heap, so the top is uneven (things lie under it)
BUMPS = [(cx - 0.14 * N, cz - 0.02 * N, 0.22 * N, 0.22), (cx + 0.13 * N, cz + 0.05 * N, 0.18 * N, 0.18)]

heap = Image.new("RGBA", (N, N), (0, 0, 0, 0))
px = heap.load()
lx, ly, lz = -0.5, -0.6, 0.62
ln = math.sqrt(lx * lx + ly * ly + lz * lz)
lx, ly, lz = lx / ln, ly / ln, lz / ln


def height(x, y):
    u, v = (x - cx) / rx, (y - cz) / rz
    a = math.atan2(v, u)
    r = math.sqrt(u * u + v * v) / rim(a)
    if r >= 1.0:
        return 0.0
    h = 0.45 * (1.0 - r * r) ** 1.4              # a low heap whose sides run out into the drift, not a boulder
    for bx, bz, br, bh in BUMPS:
        d2 = ((x - bx) ** 2 + (y - bz) ** 2) / (br * br)
        if d2 < 1.0:
            h += bh * 0.3 * (1.0 - d2) ** 2
    return h


for y in range(N):
    for x in range(N):
        h = height(x + 0.5, y + 0.5)
        if h <= 0.0:
            continue
        dx = (height(x + 1.5, y + 0.5) - height(x - 0.5, y + 0.5)) * N * 0.5
        dy = (height(x + 0.5, y + 1.5) - height(x + 0.5, y - 0.5)) * N * 0.5
        nx, ny, nz = -dx * 1.1, -dy * 1.1, 1.0
        nn = math.sqrt(nx * nx + ny * ny + nz * nz)
        lam = max(0.0, (nx * lx + ny * ly + nz * lz) / nn)
        g = 38 + 84 * lam ** 1.1                  # matte: 38 (shaded side) .. about 122 (lit crown): the drift's own grey
        g += rnd.uniform(-7, 7)                   # powdery
        edge = min(1.0, (h / 0.16) ** 1.5) * (rnd.uniform(0.55, 1.0) if h < 0.16 else 1.0)   # a wide, powdery foot
        px[x, y] = (int(g), int(g * 0.985), int(g * 0.96), int(255 * edge))
img.alpha_composite(heap)

# grains: dark specks of the same ash as Filth_Ash, and a few light flecks, inside the heap (on their own layer, so a
# grain blends over the heap and never cuts a hole through it)
grains = Image.new("RGBA", (N, N), (0, 0, 0, 0))
d = ImageDraw.Draw(grains)
for _ in range(90):
    a, r = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.uniform(0, 1)) * 0.9
    x, y = cx + math.cos(a) * r * rx * rim(a), cz + math.sin(a) * r * rz * rim(a)
    k = rnd.choice([rnd.randint(25, 45), rnd.randint(25, 45), rnd.randint(95, 125)])
    s_ = rnd.uniform(0.4, 0.8)
    d.ellipse([x - s_, y - s_, x + s_, y + s_], fill=(k, k, k - 3, 150))

img.alpha_composite(grains)
img.save(sys.argv[1])
