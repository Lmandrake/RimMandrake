#!/usr/bin/env python3
"""maps.py - pictures of the regions for a person: the day and the night as two discs, each region in its own tint, each name on its line."""
import colorsys
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
import letters as L          # noqa: E402

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"


def disc_xy(v, size, night=None):
    x, y, z = v
    night = x < 0 if night is None else night
    r = math.sqrt(2) * math.sin(math.acos(max(-1.0, min(1.0, -x if night else x))) / 2)
    m = math.hypot(y, z) or 1.0
    return (20 + size / 2 + r * (-z if night else z) / m * size * 0.49 + night * (size + 20), 20 + size / 2 - r * y / m * size * 0.49)


def draw(land, rows, region, labels, folder, size=1800):
    from PIL import Image, ImageDraw
    import flatmap as F
    os.makedirs(folder, exist_ok=True)
    p, g = land.p, land.g
    im = Image.new("RGB", (2 * size + 60, size + 40), "#ffffff")
    d = ImageDraw.Draw(im)
    for t in land.ids:
        s = p.tiles[t]
        c = F.COLOURS.get(s.biome, F.OTHER)
        k = {1: 1.0, 2: 0.93, 3: 0.82, 4: 0.62, 5: 0.45}[s.hills]
        rgb = tuple(int(int(c[i:i + 2], 16) * k) for i in (1, 3, 5))
        night = land.vec[t][0] < 0
        d.polygon([disc_xy(q, size, night) for q in g.corners(t)], fill=rgb)
    for t in land.ids:
        for n in land.nb[t]:
            if n > t and region.get(n) != region.get(t) and (land.vec[t][0] < 0) == (land.vec[n][0] < 0):
                cn = g.corners(n)
                sh = [c for c in g.corners(t) if any(sum((a - b) ** 2 for a, b in zip(c, c2)) < 1e-12 for c2 in cn)]
                if len(sh) == 2:
                    night = land.vec[t][0] < 0
                    d.line([disc_xy(sh[0], size, night), disc_xy(sh[1], size, night)], fill=(255, 255, 255), width=2)
    face = L.Face(FONT)
    for l in labels:
        pts = [tuple(q) for q in l["points"]]
        night = pts[1][0] < 0
        proj = lambda v, night=night: disc_xy(v, size, night) if (v[0] < 0) == night or abs(v[0]) < 0.12 else None
        mask = L.mask_of(im.size, face, l["name"], pts, l["height"], l["spread"], proj, land.tile_arc)
        im = L.ink(im, mask, (0, 0, 0), halo=(255, 255, 255), halo_px=3, halo_strength=0.9)
    im.save(os.path.join(folder, "regions.png"))
    return os.path.join(folder, "regions.png")
