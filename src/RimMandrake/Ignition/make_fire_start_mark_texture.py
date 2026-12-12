#!/usr/bin/env python3
"""make_fire_start_mark_texture.py -- writes the placeholder picture of RM_FireStartMark (bar fire_start_mark).

A charred disc ringed in ember orange with a flame at its centre, on a transparent ground: it stands out on grey ash and
brown soil and is not the PartySpot square of the dev fixtures (sealed refusal fire_start_mark e0ae7e62191fe4ed;
selftest_fire_start_mark_visible.py reads its ember share). Dedicated art can replace it through `art install`.

    python3 src/RimMandrake/Ignition/make_fire_start_mark_texture.py <out.png>
    python3 src/RimMandrake/Utils/art/art.py install Ignition Things/Misc/RM_FireStartMark.png --file <out.png> \
        --reason script:src/RimMandrake/Ignition/make_fire_start_mark_texture.py --why "..."
"""
import math, sys
from PIL import Image, ImageDraw, ImageFilter
N = 128
img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
c = N / 2
# charred disc
d.ellipse([c - 0.47*N, c - 0.47*N, c + 0.47*N, c + 0.47*N], fill=(28, 20, 16, 235))
# ember ring
d.ellipse([c - 0.45*N, c - 0.45*N, c + 0.45*N, c + 0.45*N], outline=(255, 120, 20, 255), width=int(0.09*N))
# inner glow ring
d.ellipse([c - 0.33*N, c - 0.33*N, c + 0.33*N, c + 0.33*N], outline=(200, 70, 15, 255), width=int(0.025*N))
# flame glyph: teardrop
def flame(scale, col):
    pts = []
    for i in range(0, 361, 6):
        t = math.radians(i)
        x = math.sin(t) * (1 - math.cos(t)) * 0.5
        y = -math.cos(t)
        pts.append((c + x * scale * N * 0.9, c + 0.06*N + y * scale * N * 0.95))
    d.polygon(pts, fill=col)
flame(0.24, (255, 110, 15, 255))
flame(0.15, (255, 190, 40, 255))
flame(0.07, (255, 240, 150, 255))
img.save(sys.argv[1])
