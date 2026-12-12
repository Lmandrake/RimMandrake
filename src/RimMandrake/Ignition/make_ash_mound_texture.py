#!/usr/bin/env python3
"""make_ash_mound_texture.py -- writes the placeholder picture of RM_AshMound (bar ash: "... sees a mound where supplies
are buried ...").

A pale ash heap seen from above: a soft dark base shadow, a light grey dome lit from the upper left, and a darker rim on
its lower right, on a transparent ground. Pale ash reads against the dark grey ash clumps (Filth_Ash) and the mid-brown
soil around it (sealed refusal ash f082395126168b79; selftest_ash_mound_visible.py reads its pale share). Dedicated art
can replace it through `art install`.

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
img = Image.new("RGBA", (N, N), (0, 0, 0, 0))

# base shadow, offset down and right, blurred
sh = Image.new("RGBA", (N, N), (0, 0, 0, 0))
ImageDraw.Draw(sh).ellipse([c - 0.44 * N, c - 0.30 * N, c + 0.48 * N, c + 0.42 * N], fill=(20, 18, 16, 170))
img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(N * 0.035)))

# the dome: shade each pixel of an ellipse by a light from the upper left
dome = Image.new("RGBA", (N, N), (0, 0, 0, 0))
px = dome.load()
rx, rz = 0.42 * N, 0.34 * N
cx, cz = c - 0.02 * N, c - 0.02 * N
lx, ly, lz = -0.45, -0.55, 0.70
ln = math.sqrt(lx * lx + ly * ly + lz * lz)
lx, ly, lz = lx / ln, ly / ln, lz / ln
for y in range(N):
    for x in range(N):
        u, v = (x + 0.5 - cx) / rx, (y + 0.5 - cz) / rz
        r2 = u * u + v * v
        if r2 > 1.0:
            continue
        h = math.sqrt(1.0 - r2)                 # height of a half-ellipsoid
        nx, ny, nz = u * 0.8, v * 0.8, h        # its surface normal, flattened a little
        nn = math.sqrt(nx * nx + ny * ny + nz * nz)
        lam = max(0.0, (nx * lx + ny * ly + nz * lz) / nn)
        g = 120 + 120 * lam                     # 120 (shaded rim) .. 240 (lit crown)
        edge = min(1.0, (1.0 - r2) * 6.0)       # a soft edge
        px[x, y] = (int(g), int(g * 0.98), int(g * 0.95), int(255 * edge))
img.alpha_composite(dome)

# a few darker grains so it reads as heaped ash, not a disc
d = ImageDraw.Draw(img)
rnd = random.Random(7)
for _ in range(70):
    a, r = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.uniform(0, 1))
    x, y = cx + math.cos(a) * r * rx * 0.85, cz + math.sin(a) * r * rz * 0.85
    k = rnd.randint(80, 130)
    d.ellipse([x - 1.2, y - 1.2, x + 1.2, y + 1.2], fill=(k, k, k - 4, 220))

img.save(sys.argv[1])
