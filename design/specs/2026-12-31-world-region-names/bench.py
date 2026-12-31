#!/usr/bin/env python3
"""bench.py - the names drawn by the rules of the game over a real picture of the globe, with no game: the sheet of letters that the
mod ships, the layout of RM_WorldNamesKernel (letters.shown), the tiers, the tallest letter and the glow of the shader.

    python3 bench.py <labels.json> <picture> <out.png> --view globe|scald [--size 1.0] [--orbit-fade]

A picture for a person, before a game is free. It is not a proof: the live proof is prove_world_names_live.py.
"""
import argparse
import json
import math
import os
import struct
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B            # noqa: E402
import letters as L          # noqa: E402
import mock as M             # noqa: E402

SHEET = os.path.dirname(B.LETTERS)
MOST_TALL = {1: 0.026, 2: 0.018, 3: 0.014}                   # RM_WorldNamesKernel.MostTall
COMES = {1: (0.0, 0.0), 2: (0.0100, 0.0120), 3: (0.0180, 0.0220)}
FOV_TAN = math.tan(math.radians(10.0))
INK = {("dark", False): (46, 30, 18), ("dark", True): (20, 52, 62), ("light", False): (226, 212, 180), ("light", True): (178, 200, 216)}
GLOW = {"dark": ((250, 243, 224), 0.32), "light": ((22, 16, 12), 0.50)}
STRENGTH = 0.86


def sheet():
    """(the alpha of letters.dds as an L image, {face: {letter: (w, cell, uv)}})."""
    from PIL import Image
    with open(os.path.join(SHEET, "letters.dds"), "rb") as fh:
        d = fh.read()
    high, wide = struct.unpack_from("<II", d, 12)
    alpha = Image.frombytes("RGBA", (wide, high), d[128:128 + wide * high * 4]).getchannel("A")
    faces = {}
    for f in ET.parse(os.path.join(SHEET, "letters.xml")).getroot().findall("face"):
        faces[f.get("name")] = {chr(int(l.get("c")[2:], 16)): (float(l.get("w")), [float(x) for x in l.get("cell").split(",")] if l.get("cell") else None,
                                                             [float(x) for x in l.get("uv").split(",")] if l.get("uv") else None) for l in f.findall("l")}
    return alpha, faces


def draw(labels, picture, out, view, size=1.0, orbit_fade=False):
    import numpy as np
    from PIL import Image
    alpha, faces = sheet()
    im = Image.open(picture).convert("RGB")
    project, tile_px = M.view_globe() if view == "globe" else M.view_scald()
    share = tile_px / im.size[1]                               # a tile as a share of the height of the screen
    height = 100.0 + 100.0 * M.TILE / (2 * FOV_TAN * share)    # the camera height that shows a tile this wide
    span = im.size[1] / tile_px * M.TILE                       # radians of the planet over the height of the screen
    eye = (0.0, 0.0, 0.0)
    best = None                                                # the place of the planet in the middle of the picture
    for l in labels:
        for p in l["points"]:
            q = project(tuple(p))
            if q:
                d = (q[0] - im.size[0] / 2) ** 2 + (q[1] - im.size[1] / 2) ** 2
                if best is None or d < best[0]:
                    best = (d, tuple(p))
    eye = best[1]
    by_height = 1.0 - L.smooth(820.0, 1000.0, height) if orbit_fade else 1.0
    canvas = np.asarray(im, dtype=np.float32).copy()
    drawn = []
    for l in labels:
        lo, hi = COMES[l["tier"]]
        a = STRENGTH * by_height * (1.0 if l["tier"] == 1 else L.smooth(lo, hi, share))
        if a < 0.004:
            continue
        sea = l["kind"] == "sea"
        marks = B.marks_of(l["name"], l["kind"])
        widths = [faces[f][c][0] * k for f, c, k in marks]
        bow = L.Bow(*[tuple(p) for p in l["points"]])
        h, gap, at = L.shown(widths, l["height"] * M.TILE * size, bow.length, MOST_TALL[l["tier"]] * size * span, bow.nearest(eye),
                             B.AIM_SPREAD.get(l["kind"], B.AIM_CAPITALS))
        px = h / span * im.size[1]
        a *= L.smooth(7.0, 10.0, px) * L.by_limb_of_name(bow, widths, h, gap, at, L._unit(eye), 100.0 / height)
        if a < 0.004:
            continue
        ink, (glow_c, glow_s) = INK[(l["ink"], sea)], GLOW[l["ink"]]
        n = 0
        for (face, c, k), w in zip(marks, widths):
            w *= h
            _, cell, uv = faces[face][c]
            if cell:
                p, along, up = bow.at(at + w / 2)
                foot = tuple(p[i] - along[i] * w / 2 - up[i] * h / 2 for i in range(3))
                s = h * k
                corner = lambda x, y: project(L._unit(tuple(foot[i] + along[i] * x * s + up[i] * y * s for i in range(3))))
                o, ox, oy = corner(cell[0], cell[3]), corner(cell[2], cell[3]), corner(cell[0], cell[1])      # top left, top right, bottom left
                if o and ox and oy:
                    box = [int(uv[0] * alpha.size[0]), int(uv[1] * alpha.size[1]), int(uv[2] * alpha.size[0]), int(uv[3] * alpha.size[1])]
                    g = alpha.crop(box)
                    ex, ey = ((ox[0] - o[0]) / g.size[0], (ox[1] - o[1]) / g.size[0]), ((oy[0] - o[0]) / g.size[1], (oy[1] - o[1]) / g.size[1])
                    det = ex[0] * ey[1] - ex[1] * ey[0]
                    xs, ys = [o[0], ox[0], oy[0], ox[0] + oy[0] - o[0]], [o[1], ox[1], oy[1], ox[1] + oy[1] - o[1]]
                    x0, y0, x1, y1 = int(min(xs)) - 1, int(min(ys)) - 1, int(max(xs)) + 2, int(max(ys)) + 2
                    if abs(det) > 1e-9 and x1 > 0 and y1 > 0 and x0 < im.size[0] and y0 < im.size[1]:
                        # a point (X, Y) of the picture lies at (u, v) of the cell
                        ia, ib, ic, id_ = ey[1] / det, -ey[0] / det, -ex[1] / det, ex[0] / det
                        dx, dy = x0 - o[0], y0 - o[1]
                        small = g.resize((max(1, int(g.size[0] * min(1.0, abs(det) ** 0.5 * 2))), max(1, int(g.size[1] * min(1.0, abs(det) ** 0.5 * 2)))), Image.BOX)
                        fx, fy = small.size[0] / g.size[0], small.size[1] / g.size[1]
                        t = small.transform((x1 - x0, y1 - y0), Image.AFFINE,
                                            (ia * fx, ib * fx, (ia * dx + ib * dy) * fx, ic * fy, id_ * fy, (ic * dx + id_ * dy) * fy), resample=Image.BILINEAR)
                        cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(im.size[0], x1), min(im.size[1], y1)
                        v = np.asarray(t, dtype=np.float32)[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0] / 255.0
                        fa = np.clip(v * 2 - 1, 0, 1)
                        gl = np.clip(v * 2, 0, 1) ** 2 * glow_s * (1 - fa)
                        part = canvas[cy0:cy1, cx0:cx1]
                        for i in range(3):
                            part[..., i] = part[..., i] * (1 - (fa + gl) * a) + (ink[i] * fa + glow_c[i] * gl) * a
                        n += 1
            at += w + gap
        if n:
            drawn.append("%s %.0fpx" % (l["name"], px))
    Image.fromarray(canvas.clip(0, 255).astype("uint8")).save(out)
    print("%s: camera height %.0f, a tile %.1f points; %d names: %s" % (out, height, tile_px, len(drawn), ", ".join(drawn)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("labels")
    ap.add_argument("picture")
    ap.add_argument("out")
    ap.add_argument("--view", choices=("globe", "scald"), required=True)
    ap.add_argument("--size", type=float, default=1.0)
    ap.add_argument("--orbit-fade", action="store_true", help="let the names go by the camera height, as the game does")
    a = ap.parse_args(argv)
    with open(a.labels, encoding="utf-8") as fh:
        labels = json.load(fh)
    draw(labels, a.picture, a.out, a.view, a.size, a.orbit_fade)
    return 0


if __name__ == "__main__":
    sys.exit(main())
