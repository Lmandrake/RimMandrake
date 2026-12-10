#!/usr/bin/env python3
"""Offline review renders of world look 4b (WORLD_GLYPHS_SKETCH_EVERY_BIOME_FIRST_STAB): for every land biome, its look C
face with its glyph atlas laid on a hex patch the way RM_WorldDecals.cs places glyphs, at three zooms, 1:1, no upscaling.

Placement is the C# arithmetic itself, read through selftest_world_decals.Decals (count, cell, slot, size, fade; the
constants are parsed from RM_WorldDecals.cs). The renderer is an APPROXIMATION of the WorldTerrain shader: flat pointy-top
hexes, the face projected in world space at TEX_PER_HEX (UNMEASURED in game, ~3.2 hexes per face assumed), no macro
texture, no hills, every tile flat land (the game puts glyphs only on flat tiles). Zoom stands in for camera altitude:
  close = one face texel per screen pixel, altitude 320 (the owner's close-ups): glyph alpha = fade(320)
  mid   = hex circumradius 34 px, altitude 500: fade(500)
  far   = hex circumradius 7.5 px, altitude 900 (the owner's 18-point grid): fade(900) = 0, the face alone
The left third of every patch is the biome's neighbour on the dev world (the most common one), so the face's colour is
judged against what touches it.

usage:  python3 world_glyphs_review.py [--biome KEY ...] [--out DIR]     writes <KEY>.png panels + index.html to DIR
DIR defaults to Transient/world_glyphs_review (look, then bin).
"""
import argparse, html, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import biome_worldfaces as BW          # noqa: E402
import world_decal_atlas as WA         # noqa: E402
import selftest_world_decals as SD     # noqa: E402

REPO = BW.REPO
N = BW.N
SQ3 = math.sqrt(3)
TEX_PER_HEX = 160.0                    # ASSUMPTION (UNMEASURED in game), as world_face_variants.py
ZOOMS = (("close", TEX_PER_HEX / SQ3, 1, 320.0), ("mid", 34.0, 2, 500.0), ("far", 7.5, 4, 900.0))
W_OUT, H_OUT = 640, 400


def decals():
    return SD.Decals(open(os.path.join(SD.SHELL, "RM_WorldDecals.cs"), encoding="utf-8").read())


def neighbour_of(key, pairs):
    best = None
    for (a, b), n in pairs.items():
        if key in (a, b):
            o = b if a == key else a
            if o in BW.F and (best is None or n > best[1]):
                best = (o, n)
    return best[0] if best else "Stillsand"


def cells(atlas_img):
    side = atlas_img.width // WA.CELL
    return [atlas_img.crop(((k % side) * WA.CELL, (k // side) * WA.CELL, (k % side + 1) * WA.CELL, (k // side + 1) * WA.CELL))
            for k in range(side * side)]


def render(face, nface, atlas_img, D, circ, ss, alt):
    """One zoom: hex patch, face projected 1 texel = TEX_PER_HEX/(hex spacing) per px, glyphs per the C# rule."""
    size = circ * ss; W, Hh = W_OUT * ss, H_OUT * ss
    spacing = size * SQ3                                       # centre-to-centre distance of neighbouring hexes
    yy, xx = np.mgrid[0:Hh, 0:W].astype(np.float64)
    q = (SQ3 / 3 * xx - yy / 3) / size; r = (2 / 3 * yy) / size
    x, zc = q, r; y = -x - zc
    rx, ry, rz = np.rint(x), np.rint(y), np.rint(zc)
    dx, dy, dz = np.abs(rx - x), np.abs(ry - y), np.abs(rz - zc)
    m1 = (dx > dy) & (dx > dz); m2 = ~m1 & (dy > dz)
    rx = np.where(m1, -ry - rz, rx); rz = np.where(~m1 & ~m2, -rx - ry, rz)
    qi, ri = rx.astype(int), rz.astype(int)
    u = ((xx / spacing) * TEX_PER_HEX).astype(np.int64) % N; v = ((yy / spacing) * TEX_PER_HEX).astype(np.int64) % N
    cxs = size * (SQ3 * qi + SQ3 / 2 * ri)
    left = cxs < W / 3                                         # neighbour biome on the left third, by hex
    m = Image.fromarray((left * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(size * 0.22))
    m = (np.asarray(m, np.float32) / 255.0)[..., None]
    img = face[v, u].astype(np.float32) * (1 - m) + nface[v, u].astype(np.float32) * m
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    tile_spacing = size * 1.612  # RM_WorldLook.TileSpacingOf for a regular hex
    a = D.fade(alt)
    if a > 0.001:
        cl = cells(atlas_img); gpx = max(2, int(round(D.size * tile_spacing)))
        scaled = [c.resize((gpx, gpx), Image.LANCZOS) for c in cl]
        if a < 0.999:
            scaled = [Image.fromarray(np.dstack([np.asarray(c)[..., :3], (np.asarray(c)[..., 3] * a).astype(np.uint8)]), "RGBA")
                      for c in scaled]
        seen = set()
        for (qq, rr) in sorted(set(zip(qi.ravel().tolist(), ri.ravel().tolist()))):
            cx = size * (SQ3 * qq + SQ3 / 2 * rr); cy = size * 1.5 * rr
            if cx < W / 3 or (qq, rr) in seen:
                continue
            seen.add((qq, rr))
            t = (qq * 7919 + rr * 104729) & 0x7FFFFFFF               # a stable tile id stand-in
            n = D.count(t)
            for k in range(n):
                ang, rad = D.slot(t, k, n)
                gx = cx + math.cos(ang) * rad * tile_spacing; gy = cy + math.sin(ang) * rad * tile_spacing
                g = scaled[D.cell(t, k, len(scaled))]
                ox, oy = int(gx - gpx / 2), int(gy - gpx / 2)
                if 0 <= ox and 0 <= oy and ox + gpx <= W and oy + gpx <= Hh:
                    out.alpha_composite(g, (ox, oy))
    return out.convert("RGB").resize((W_OUT, H_OUT), Image.BOX)


def label(im, text):
    d = ImageDraw.Draw(im); d.rectangle((0, 0, 8 + 7 * len(text), 16), fill=(20, 18, 16)); d.text((4, 2), text, fill=(235, 230, 220))
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--biome", nargs="*"); ap.add_argument("--out")
    a = ap.parse_args()
    out = a.out or os.path.join(REPO, "Transient", "world_glyphs_review")
    os.makedirs(out, exist_ok=True)
    rows = WA.load_rows(); by_key = {r.get("face_key"): (n, r) for n, r in rows.items() if r.get("face_key")}
    keys = a.biome or [k for k in WA.land_keys() if k in by_key]
    D = decals(); pairs = BW.neighbour_pairs()
    faces = {}
    items = []
    for k in keys:
        n, row = by_key[k]
        face = faces.setdefault(k, BW.make(k)); nb = neighbour_of(k, pairs); nface = faces.setdefault(nb, BW.make(nb))
        at = WA.atlas(row, n)
        panels = [label(render(face, nface, at, D, circ, ss, alt), "%s  %s  alt %d  glyph alpha %.2f  (left: %s)" % (k, z, alt, D.fade(alt), nb))
                  for z, circ, ss, alt in ZOOMS]
        for (z, _c, _s, _a), p in zip(ZOOMS, panels):
            p.save(os.path.join(out, "%s_%s.png" % (k, z)))
        at.save(os.path.join(out, "%s_atlas.png" % k))
        Image.fromarray(face).save(os.path.join(out, "%s_face.png" % k))
        st = BW.stats(face)
        items.append((k, n, row, nb, st))
        print("rendered", k, n, "neighbour", nb, "face", st["mean"], "sd", st["sd"], "blk", st["blk"])
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write("<html><body style='background:#1a1816;color:#ddd;font-family:sans-serif'>"
                "<h2>World look 4b: look C face + glyph atlas per land biome (offline, 1:1)</h2>")
        for k, n, row, nb, st in items:
            f.write("<h3>%s (%s)</h3><p>forms: %s<br>sheet: %s<br>face mean %s, sd %s, blk %s</p>" % (
                html.escape(k), html.escape(n), html.escape(", ".join(x if isinstance(x, str) else x.get("form", "") for x in row.get("forms", []))),
                html.escape(row.get("sheet", "")), st["mean"], st["sd"], st["blk"]))
            for z, *_ in ZOOMS:
                f.write("<img src='%s_%s.png'> " % (k, z))
            f.write("<img src='%s_atlas.png' style='background:#777'><hr>" % k)
        f.write("</body></html>")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
