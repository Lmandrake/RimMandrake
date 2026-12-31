#!/usr/bin/env python3
"""mock.py - the names set on a picture of the real globe, in one style, for a person to choose a style. No game is needed.

    python3 mock.py <labels.json> <picture> <out.png> --view globe|scald --style <name>
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import letters as L          # noqa: E402

FONTS = "/mnt/d/ClaudeWork/rimmandrake/scratch/worldnames_fonts"
TILE = 0.025747              # radians of the sphere in one tile width (worldgeom mean_tile_arc of the planet)


def _frame(c):
    e = (-c[2], 0.0, c[0])
    m = math.hypot(e[0], e[2])
    e = (e[0] / m, 0.0, e[2] / m)
    n = (e[1] * c[2] - e[2] * c[1], e[2] * c[0] - e[0] * c[2], e[0] * c[1] - e[1] * c[0])
    return e, n


def view_globe():
    """globe.png: the whole planet from far (the camera at 4.8 radii), its middle at longitude -46, latitude 5."""
    lon, lat, D, R, cx, cy = math.radians(-46), math.radians(5), 4.8, 529.0, 1519.0, 931.0
    c = (math.cos(lat) * math.cos(lon), math.sin(lat), math.cos(lat) * math.sin(lon))
    e, n = _frame(c)
    K = R * math.sqrt(D * D - 1)

    def project(v):
        d = sum(v[i] * c[i] for i in range(3))
        if d < 1.0 / D + 0.08:
            return None
        return (cx + K * sum(v[i] * e[i] for i in range(3)) / (D - d), cy - K * sum(v[i] * n[i] for i in range(3)) / (D - d))
    return project, R * TILE * D / (D - 1) * 0 + K * TILE / (D - 1)        # pixels of one tile at the middle


def view_scald():
    """scald.png: fitted to six towns of the picture (mean error 16 pixels)."""
    lon, lat, s, ox, oy = math.radians(-50), math.radians(5), 4956.06, 1627.89, 708.02
    c = (math.cos(lat) * math.cos(lon), math.sin(lat), math.cos(lat) * math.sin(lon))
    e, n = _frame(c)

    def project(v):
        if sum(v[i] * c[i] for i in range(3)) < 0.5:
            return None
        return (ox + s * sum(v[i] * e[i] for i in range(3)), oy - s * sum(v[i] * n[i] for i in range(3)))
    return project, s * TILE


# where a name shows, by the pixels of one tile on the screen: (from, most height of a capital in pixels on a screen 1840 high)
TIERS = {1: (0.0, 36.0), 2: (17.0, 27.0), 3: (30.0, 22.0)}
MOST_GAP = 2.6               # when a name is held small on the screen, its letters stand at most this far apart, in letter heights


def faces(style):
    g, gi = os.path.join(FONTS, "EBGaramond.ttf"), os.path.join(FONTS, "EBGaramond-Italic.ttf")
    if style.startswith("fell"):
        return {"land": L.Face(os.path.join(FONTS, "IMFell.ttf"), small_caps=True), "sea": L.Face(os.path.join(FONTS, "IMFell-Italic.ttf"))}
    if style.startswith("cinzel"):
        return {"land": L.Face(os.path.join(FONTS, "Cinzel.ttf"), weight=500, small_caps=True), "sea": L.Face(gi, weight=500)}
    if style.startswith("alegreya"):
        return {"land": L.Face(os.path.join(FONTS, "Alegreya.ttf"), weight=500, small_caps=True),
                "sea": L.Face(os.path.join(FONTS, "Alegreya-Italic.ttf"), weight=500)}
    if style.startswith("sans"):
        return {"land": L.Face("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), "sea": L.Face("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")}
    return {"land": L.Face(g, weight=560, small_caps=True), "sea": L.Face(gi, weight=560)}


def draw(labels, picture, out, view, style, scale=1.0):
    from PIL import Image
    import numpy as np
    im = Image.open(picture).convert("RGB")
    project, tile_px = (view_globe if view == "globe" else view_scald)()
    fs = faces(style)
    grey = np.asarray(im.convert("L")).astype("float32")
    shown = 0
    for l in labels:
        start, most = TIERS[l["tier"]]
        if tile_px < start:
            continue
        mid = project(tuple(l["points"][1]))
        if not mid or not (-200 < mid[0] < im.size[0] + 200 and -200 < mid[1] < im.size[1] + 200):
            continue
        face = fs["sea"] if l["kind"] == "sea" else fs["land"]
        h = min(l["height"], most * scale / tile_px)                 # the height on the planet that the screen allows
        pts = [tuple(q) for q in l["points"]]
        bow = L.Bow(*pts)
        n = len(l["name"])
        own = sum(face.widths.get(c.upper() if face.small_caps else c, 0.6) for c in l["name"]) * h
        length = min(bow.length / TILE, own + (n - 1) * MOST_GAP * h)
        if length < bow.length / TILE:                               # the name draws together round its middle
            s0 = (bow.length / TILE - length) / 2 * TILE
            pts = [bow.at(s0)[0], bow.at(bow.length / 2)[0], bow.at(bow.length - s0)[0]]
        mask = L.mask_of(im.size, face, l["name"], pts, h, 0.0, project, TILE)
        m = np.asarray(mask).astype("float32") / 255.0
        if m.sum() < 1:
            continue
        under = float((grey * m).sum() / m.sum())
        dark_ground = under < 105
        if style.endswith("ghost"):
            im = L.ink(im, mask, (255, 255, 255), strength=0.3)
        elif style.endswith("plain"):
            im = L.ink(im, mask, (246, 238, 214) if dark_ground else (38, 26, 16), strength=0.85)
        elif style.endswith("soak"):
            if dark_ground:
                im = L.ink(im, mask, (255, 246, 220), strength=0.62, mode="screen")
            else:
                im = L.ink(im, mask, (70, 44, 26), strength=0.9, mode="multiply")
        else:                                                         # ink with a soft halo of the other tone
            if dark_ground:
                im = L.ink(im, mask, (250, 240, 212), strength=0.88, halo=(0, 0, 0), halo_px=max(2, tile_px * h * 0.10), halo_strength=0.45)
            else:
                col = (20, 52, 62) if l["kind"] == "sea" else (46, 30, 18)
                im = L.ink(im, mask, col, strength=0.88, halo=(255, 246, 224), halo_px=max(2, tile_px * h * 0.10), halo_strength=0.38)
        shown += 1
    im.save(out)
    return shown


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("labels")
    ap.add_argument("picture")
    ap.add_argument("out")
    ap.add_argument("--view", default="globe")
    ap.add_argument("--style", default="garamond-halo")
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args()
    with open(a.labels, encoding="utf-8") as fh:
        print(draw(json.load(fh), a.picture, a.out, a.view, a.style, a.scale), "names drawn")
