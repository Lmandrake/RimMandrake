#!/usr/bin/env python3
"""Biome decal atlases for the planet (WORLD_DECALS_BUILD_ATLAS_PIPELINE_ONCE, world look 4a). Procedural, no donor bytes.

The CONTRACT (what RM_WorldDecals.cs reads and what this script must write) is
design/Jawa/worldbuilding/world_decal_atlas_contract.md. In short: World/Decals/<BiomeDef defName>.png, square RGBA, cells
of 256 px (512 px = 2x2, 1024 px = 4x4), cells read left to right, top row first; every cell one upright glyph lit from
the upper left with a soft shadow down-right baked in; zero alpha on a margin round every cell so nothing bleeds.

Each biome is one ROW of design/Jawa/worldbuilding/world_decal_rows.json: its mod, grid side, palette (taken from the
biome's own sheet, which the row cites) and glyph list (names from GLYPHS below). The Baroque redo is "edit the row,
re-run gen, re-judge, install": no code changes.

usage:
  python3 world_decal_atlas.py gen     [--biome DEF ...] [--out DIR]   write <DEF>.png (+ a contact sheet) to DIR
  python3 world_decal_atlas.py check   PNG ...                          contract check of atlases on disk
  python3 world_decal_atlas.py coverage                                 every land biome: its row and a clean installed atlas
  python3 world_decal_atlas.py install --biome DEF [--dry-run] [--out DIR]   art-ledger install (art.py install)
DIR defaults to <agent storage>/rimmandrake/scratch/world_decals/tex.
"""
import argparse, json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../.."))
ROWS = os.path.join(REPO, "design/Jawa/worldbuilding/world_decal_rows.json")
REL = "World/Decals/{}.png"
CELL = 256              # px per cell (RM_WorldDecals.CellPx)
SIDES = (1, 2, 4)       # grid sides the C# accepts (RM_WorldDecals.GridSide)
MARGIN = 8              # px of zero alpha round every cell
SS = 2                  # supersampling for antialiased edges
LIGHT = (-1.0, -1.0)    # light comes FROM the upper left (image x right, y down)
SHADOW_OFFSET = 7       # px, down-right
SHADOW_BLUR = 5         # px
SHADOW_ALPHA = 0.45
# "never white" (contract): white marks are what the owner saw as speckle at far zoom (Odyssey landmark icons,
# LANDMARK_ICONS_DECIDE_THE_REAL_SPECKLE); a glyph whose opaque pixels are more than WHITE_SHARE white is refused.
WHITE_MIN = 240
WHITE_SHARE = 0.02
# Near-white, the line the fresh judge of world look 4b drew (Transient judge verdict 2026-12-10: off-white silk webs,
# a milk pond and silver glass ferns read as pale speckle at mid zoom): a cell whose opaque pixels have a median CIELAB
# L* >= NEAR_WHITE_L and of which >= NEAR_WHITE_SHARE are pale (L* > 78) and colourless (chroma < 15).
NEAR_WHITE_L = 70.0
NEAR_WHITE_SHARE = 0.30


def lab_l_c(rgb):
    """CIELAB L* and chroma of an (n, 3) uint8 sRGB array (D65)."""
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    L = 116 * f[:, 1] - 16
    return L, np.hypot(500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2]))


def storage_root():
    out = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")],
                         capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout.strip():
        sys.exit("agent storage root unknown: " + out.stderr.strip())
    return out.stdout.strip()


def default_out():
    return os.path.join(storage_root(), "rimmandrake", "scratch", "world_decals", "tex")


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ------------------------------------------------------------------ glyph bank: each draws a white mask on an L image
def _poly(d, pts, w=None):
    d.polygon(pts, fill=255) if w is None else d.line(pts, fill=255, width=w, joint="curve")


def g_rock(d, s, r, a=None):
    c, n = s / 2, r.integers(7, 11)
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n + r.uniform(-0.2, 0.2)
        rad = s * r.uniform(0.22, 0.32)
        pts.append((c + rad * math.cos(a), c + rad * 0.8 * math.sin(a) + s * 0.04))
    _poly(d, pts)


def g_dune(d, s, r, a=None):
    w, h = s * r.uniform(0.62, 0.72), s * r.uniform(0.26, 0.32)
    x0, y0 = (s - w) / 2, s * 0.5 - h / 2
    d.ellipse([x0, y0, x0 + w, y0 + h * 2], fill=255)
    d.ellipse([x0 + w * 0.12, y0 + h * 0.55, x0 + w * 1.05, y0 + h * 2.6], fill=0)


def g_shrub(d, s, r, a=None):
    for _ in range(r.integers(6, 10)):
        rad = s * r.uniform(0.08, 0.13)
        x, y = s / 2 + s * r.uniform(-0.16, 0.16), s * 0.5 + s * r.uniform(-0.14, 0.1)
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=255)


def g_tuft(d, s, r, a=None):
    bx, by = s / 2, s * 0.72
    for k in range(r.integers(6, 9)):
        a = math.radians(-90 + r.uniform(-50, 50))
        ln = s * r.uniform(0.28, 0.42)
        tx, ty = bx + ln * math.cos(a), by + ln * math.sin(a)
        nx, ny = -math.sin(a) * s * 0.045, math.cos(a) * s * 0.045
        _poly(d, [(bx - nx, by - ny), (tx, ty), (bx + nx, by + ny)])


def g_crater(d, s, r, a=None):
    rad = s * r.uniform(0.28, 0.33)
    c = s / 2
    d.ellipse([c - rad, c - rad * 0.8, c + rad, c + rad * 0.8], fill=255)
    ir = rad * r.uniform(0.6, 0.7)
    d.ellipse([c - ir, c - ir * 0.8 + s * 0.02, c + ir, c + ir * 0.8 + s * 0.02], fill=0)


def g_spire(d, s, r, a=None):
    for _ in range(r.integers(1, 4)):
        x = s / 2 + s * r.uniform(-0.15, 0.15)
        w, h = s * r.uniform(0.08, 0.14), s * r.uniform(0.4, 0.6)
        base = s * 0.78
        _poly(d, [(x - w, base), (x + s * r.uniform(-0.03, 0.03), base - h), (x + w, base)])


def g_crystal(d, s, r, a=None):
    c = s / 2
    for k in range(r.integers(3, 5)):
        a = math.radians(-90 + r.uniform(-40, 40))
        ln, w = s * r.uniform(0.3, 0.44), s * r.uniform(0.06, 0.09)
        bx, by = c + s * r.uniform(-0.06, 0.06), s * 0.68
        tx, ty = bx + ln * math.cos(a), by + ln * math.sin(a)
        mx, my = (bx + tx) / 2, (by + ty) / 2
        nx, ny = -math.sin(a) * w, math.cos(a) * w
        _poly(d, [(bx, by), (mx + nx, my + ny), (tx, ty), (mx - nx, my - ny)])


def g_crack(d, s, r, a=None):
    pts, x, y = [], s * 0.15, s * 0.5
    while x < s * 0.85:
        pts.append((x, y))
        x += s * r.uniform(0.07, 0.12)
        y = s * 0.5 + s * r.uniform(-0.12, 0.12)
    w = max(6, int(s * 0.06))
    _poly(d, pts, w=w)
    bx, by = pts[len(pts) // 2]                  # one branch, so the mark reads as a crack and not a dash
    _poly(d, [(bx, by), (bx + s * r.uniform(-0.1, 0.1), by + s * r.choice([-1, 1]) * r.uniform(0.18, 0.26))], w=max(4, w * 2 // 3))


def g_frond(d, s, r, a=None):
    bx, by, tx, ty = s / 2, s * 0.8, s / 2 + s * r.uniform(-0.08, 0.08), s * 0.2
    _poly(d, [(bx, by), (tx, ty)], w=max(3, int(s * 0.02)))
    for k in range(1, 8):
        t = k / 8
        x, y = bx + (tx - bx) * t, by + (ty - by) * t
        ln = s * 0.2 * (1 - t * 0.7)
        for side in (-1, 1):
            d.ellipse([x + side * ln * 0.5 - ln * 0.5, y - ln * 0.18, x + side * ln * 0.5 + ln * 0.5, y + ln * 0.18], fill=255)


def g_puff(d, s, r, a=None):
    c, cy = s / 2, s * 0.42
    _poly(d, [(c, s * 0.82), (c, cy)], w=max(3, int(s * 0.018)))
    for k in range(14):
        a = 2 * math.pi * k / 14
        rad, dot = s * 0.16, s * 0.035
        x, y = c + rad * math.cos(a), cy + rad * math.sin(a)
        d.ellipse([x - dot, y - dot, x + dot, y + dot], fill=255)
    d.ellipse([c - s * 0.05, cy - s * 0.05, c + s * 0.05, cy + s * 0.05], fill=255)


# --- world look 4b shapes (WORLD_GLYPHS_SKETCH_EVERY_BIOME_FIRST_STAB). `a` draws the ACCENT parts (palette["accent"]),
# always inside the body mask; a row with no accent shows them in the body colour.
def _acc(a):
    return a if a is not None else ImageDraw.Draw(Image.new("L", (1, 1)))


def g_mound(d, s, r, a=None):
    """Vent mound: a low cone with a crater lip; the lip and a fume crust are the accent."""
    a = _acc(a); c = s / 2 + s * r.uniform(-0.04, 0.04); base = s * 0.76; top = s * r.uniform(0.36, 0.44)
    w = s * r.uniform(0.32, 0.38); lip = s * 0.09
    _poly(d, [(c - w, base), (c - lip, top), (c + lip, top), (c + w, base)])
    d.ellipse([c - w, base - s * 0.05, c + w, base + s * 0.05], fill=255)
    a.ellipse([c - lip * 1.2, top - s * 0.035, c + lip * 1.2, top + s * 0.035], fill=255)
    for k in range(r.integers(2, 4)):
        y = top + (base - top) * r.uniform(0.25, 0.6); x = c + (y - top) / (base - top) * w * r.uniform(-0.6, 0.6)
        a.ellipse([x - s * 0.025, y - s * 0.02, x + s * 0.025, y + s * 0.02], fill=255)


def g_pustules(d, s, r, a=None):
    """A cluster of swollen pustules; some are the accent colour."""
    a = _acc(a)
    for k in range(r.integers(4, 7)):
        rad = s * r.uniform(0.07, 0.13); x = s / 2 + s * r.uniform(-0.2, 0.2); y = s * 0.55 + s * r.uniform(-0.16, 0.14)
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=255)
        if k % 3 == 1:
            a.ellipse([x - rad, y - rad, x + rad, y + rad], fill=255)


def g_burn(d, s, r, a=None):
    """A burn line: a wavy char streak; its upwind edge glows (accent)."""
    a = _acc(a); ph = r.uniform(0, 6.28); amp = s * r.uniform(0.05, 0.09)
    pts = [(s * (0.14 + 0.72 * i / 14), s * 0.55 + amp * math.sin(ph + i * 0.7)) for i in range(15)]
    _poly(d, pts, w=max(6, int(s * 0.09)))
    _poly(a, [(x, y - s * 0.03) for x, y in pts], w=max(3, int(s * 0.03)))


def g_leaner(d, s, r, a=None):
    """Shrubs leaning with the wind: round crowns on stems that all lean one way."""
    lean = s * r.uniform(0.08, 0.14)
    for k in range(3):
        bx = s * (0.3 + 0.2 * k) + s * r.uniform(-0.03, 0.03); by = s * 0.8
        tx, ty = bx + lean, by - s * r.uniform(0.3, 0.4)
        _poly(d, [(bx, by), (tx, ty)], w=max(3, int(s * 0.025)))
        rad = s * r.uniform(0.08, 0.11)
        d.ellipse([tx - rad * 1.2, ty - rad, tx + rad * 1.2, ty + rad], fill=255)


def g_tree(d, s, r, a=None):
    """A broadleaf tree: a lumpy crown on a short trunk."""
    c = s / 2; base = s * 0.8
    _poly(d, [(c - s * 0.035, base), (c - s * 0.02, s * 0.5), (c + s * 0.02, s * 0.5), (c + s * 0.035, base)])
    for k in range(r.integers(5, 8)):
        rad = s * r.uniform(0.11, 0.16); x = c + s * r.uniform(-0.15, 0.15); y = s * 0.4 + s * r.uniform(-0.12, 0.08)
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=255)


def g_twisted(d, s, r, a=None):
    """A twisted tree: a writhing trunk with a few ragged crown blobs; the blobs carry the accent (fever colour)."""
    a = _acc(a); pts = []; x = s / 2
    for i in range(9):
        y = s * (0.82 - 0.06 * i); x += s * r.uniform(-0.05, 0.05); pts.append((x, y))
    _poly(d, pts, w=max(5, int(s * 0.05)))
    for k in range(r.integers(3, 5)):
        x0, y0 = pts[-1 - k * 2 if k * 2 < len(pts) else 0]
        rad = s * r.uniform(0.07, 0.11); x1 = x0 + s * r.uniform(-0.15, 0.15); y1 = y0 - s * r.uniform(0.0, 0.08)
        _poly(d, [(x0, y0), (x1, y1)], w=max(3, int(s * 0.025)))
        d.ellipse([x1 - rad, y1 - rad * 0.8, x1 + rad, y1 + rad * 0.8], fill=255)
        if k % 2 == 0:
            a.ellipse([x1 - rad * 0.6, y1 - rad * 0.5, x1 + rad * 0.6, y1 + rad * 0.5], fill=255)


def g_web(d, s, r, a=None):
    """A sheet web: spokes from a hub and three loose rings, drawn as lines."""
    c, cy = s / 2, s * 0.5; n = r.integers(6, 8); rr = s * 0.36; w = max(5, int(s * 0.034))
    ang = [2 * math.pi * k / n + r.uniform(-0.15, 0.15) for k in range(n)]
    for t in ang:
        _poly(d, [(c, cy), (c + rr * math.cos(t), cy + rr * 0.8 * math.sin(t))], w=w)
    for f in (0.35, 0.62, 0.9):
        ring = [(c + rr * f * math.cos(t), cy + rr * 0.8 * f * math.sin(t)) for t in ang] + \
               [(c + rr * f * math.cos(ang[0]), cy + rr * 0.8 * f * math.sin(ang[0]))]
        _poly(d, ring, w=w)
    d.ellipse([c - s * 0.03, cy - s * 0.03, c + s * 0.03, cy + s * 0.03], fill=255)


def g_mushroom(d, s, r, a=None):
    """A clump of fungus: one big cap and one or two small ones on stems; the caps carry the accent."""
    a = _acc(a)
    for k in range(r.integers(2, 4)):
        big = k == 0; x = s / 2 + (0 if big else s * r.choice([-0.2, 0.2])); base = s * 0.8
        h = s * (0.42 if big else r.uniform(0.2, 0.28)); cw = s * (0.2 if big else r.uniform(0.08, 0.11))
        _poly(d, [(x - cw * 0.22, base), (x - cw * 0.18, base - h), (x + cw * 0.18, base - h), (x + cw * 0.22, base)])
        cap = [x - cw, base - h + cw * 0.35, x + cw, base - h - cw * 0.65]
        d.pieslice([cap[0], cap[3], cap[2], cap[1] + cw * 0.6], 180, 360, fill=255)
        a.pieslice([cap[0], cap[3], cap[2], cap[1] + cw * 0.6], 180, 360, fill=255)


def g_stone(d, s, r, a=None):
    """A standing stone: a tall rounded slab; dark weep streaks run down its face (accent)."""
    a = _acc(a); c = s / 2 + s * r.uniform(-0.05, 0.05); w = s * r.uniform(0.1, 0.14); top = s * r.uniform(0.18, 0.26)
    base = s * 0.8; lean = s * r.uniform(-0.04, 0.04)
    _poly(d, [(c - w, base), (c - w * 0.85 + lean, top + w), (c + lean, top), (c + w * 0.85 + lean, top + w), (c + w, base)])
    d.ellipse([c - w + lean, top, c + w + lean, top + 2 * w], fill=255)
    for k in range(r.integers(2, 4)):
        x = c + w * r.uniform(-0.55, 0.55)
        _poly(a, [(x + lean * 0.5, top + w * 1.2), (x, base - s * r.uniform(0.05, 0.25))], w=max(2, int(s * 0.016)))


def g_gear(d, s, r, a=None):
    """A half-buried cog of old machinery: teeth round a ring, a hub (accent: rust on the teeth)."""
    a = _acc(a); c, cy = s / 2, s * 0.52; R = s * r.uniform(0.26, 0.31); n = r.integers(8, 12)
    pts = []
    for k in range(n * 2):
        t = math.pi * k / n; rad = R if k % 2 == 0 else R * 0.8
        pts += [(c + rad * math.cos(t - 0.12), cy + rad * math.sin(t - 0.12)), (c + rad * math.cos(t + 0.12), cy + rad * math.sin(t + 0.12))]
    _poly(d, pts)
    d.ellipse([c - R * 0.45, cy - R * 0.45, c + R * 0.45, cy + R * 0.45], fill=0)
    d.ellipse([c - R * 0.2, cy - R * 0.2, c + R * 0.2, cy + R * 0.2], fill=255)
    for k in range(0, n * 2, 4):
        t = math.pi * k / n
        a.ellipse([c + R * 0.9 * math.cos(t) - s * 0.03, cy + R * 0.9 * math.sin(t) - s * 0.03,
                   c + R * 0.9 * math.cos(t) + s * 0.03, cy + R * 0.9 * math.sin(t) + s * 0.03], fill=255)


def g_blob(d, s, r, a=None):
    """A slime blob: a soft dome with drips at its foot and a glossy accent pool."""
    a = _acc(a); c = s / 2; base = s * 0.74; w = s * r.uniform(0.27, 0.33); h = s * r.uniform(0.26, 0.34)
    d.pieslice([c - w, base - h, c + w, base + h], 180, 360, fill=255)
    d.ellipse([c - w, base - s * 0.05, c + w, base + s * 0.05], fill=255)
    for k in range(r.integers(2, 4)):
        x = c + w * r.uniform(-0.8, 0.8); ln = s * r.uniform(0.05, 0.1)
        d.ellipse([x - s * 0.03, base, x + s * 0.03, base + ln], fill=255)
    a.ellipse([c - w * 0.5, base - h * 0.75, c + w * 0.1, base - h * 0.4], fill=255)


def g_wreck(d, s, r, a=None):
    """A wreck: a broken angular hull half sunk in the ground, ribs showing; scorch on it (accent)."""
    a = _acc(a); base = s * 0.74; x0 = s * r.uniform(0.18, 0.24); x1 = s * r.uniform(0.76, 0.82)
    _poly(d, [(x0, base), (x0 + s * 0.08, base - s * 0.2), (s * 0.5, base - s * r.uniform(0.3, 0.38)),
              (s * 0.6, base - s * 0.22), (x1 - s * 0.05, base - s * 0.26), (x1, base)])
    for k in range(3):
        x = s * (0.36 + 0.12 * k)
        _poly(d, [(x, base - s * 0.2), (x + s * 0.06, base - s * 0.4)], w=max(3, int(s * 0.022)))
    a.ellipse([s * 0.4, base - s * 0.24, s * 0.62, base - s * 0.1], fill=255)


def g_mesa(d, s, r, a=None):
    """A mesa or butte: flat top, steep banded sides; the bands are the accent."""
    a = _acc(a); base = s * 0.78; top = s * r.uniform(0.38, 0.46); w0 = s * r.uniform(0.34, 0.4); w1 = w0 * r.uniform(0.55, 0.7)
    c = s / 2
    _poly(d, [(c - w0, base), (c - w1, top), (c + w1, top), (c + w0, base)])
    for f in (0.35, 0.68):
        y = top + (base - top) * f; ww = w1 + (w0 - w1) * f
        _poly(a, [(c - ww + s * 0.01, y), (c + ww - s * 0.01, y)], w=max(2, int(s * 0.02)))


def g_lantern(d, s, r, a=None):
    """A lantern plant: a curved stalk with a glowing bulb (accent) at its tip."""
    a = _acc(a); bx, by = s / 2, s * 0.82; tx, ty = s / 2 + s * r.uniform(-0.12, 0.12), s * 0.32
    mx = (bx + tx) / 2 + s * r.uniform(-0.1, 0.1)
    _poly(d, [(bx, by), (mx, (by + ty) / 2), (tx, ty)], w=max(3, int(s * 0.03)))
    rad = s * r.uniform(0.09, 0.12)
    d.ellipse([tx - rad, ty - rad * 1.2, tx + rad, ty + rad * 1.2], fill=255)
    a.ellipse([tx - rad, ty - rad * 1.2, tx + rad, ty + rad * 1.2], fill=255)
    for k in range(2):
        lx = bx + (k * 2 - 1) * s * 0.1
        d.ellipse([lx - s * 0.08, by - s * 0.06, lx + s * 0.08, by], fill=255)


def g_pool(d, s, r, a=None):
    """A pool (tar, brine, melt): a flattened irregular pan with a raised rim; its surface is the accent."""
    a = _acc(a); c, cy = s / 2, s * 0.56; n = 12; pts = []; inner = []
    for k in range(n):
        t = 2 * math.pi * k / n; rad = s * r.uniform(0.26, 0.33)
        pts.append((c + rad * math.cos(t), cy + rad * 0.55 * math.sin(t)))
        inner.append((c + rad * 0.78 * math.cos(t), cy + rad * 0.55 * 0.78 * math.sin(t) + s * 0.01))
    _poly(d, pts); _poly(a, inner)


def g_bone(d, s, r, a=None):
    """A ribcage standing out of the ground: a low spine and ribs curving up from it, shorter toward the tail."""
    base = s * 0.76; x0 = s * 0.2; x1 = s * 0.8; w = max(7, int(s * 0.055)); n = r.integers(4, 6)
    _poly(d, [(x0, base), (s * 0.5, base - s * 0.04), (x1, base)], w=w)
    for k in range(n):
        x = x0 + (x1 - x0) * (k + 0.5) / n; h = s * (0.46 - 0.3 * k / n) * r.uniform(0.9, 1.05); bend = s * 0.12
        _poly(d, [(x, base), (x - bend * 0.3, base - h * 0.55), (x + bend * 0.2, base - h), (x + bend * 0.8, base - h * 0.92)], w=w)


def g_shard(d, s, r, a=None):
    """An ice floe: a tilted flat slab with a bright broken edge (accent)."""
    a = _acc(a); c, cy = s / 2, s * 0.56; w = s * r.uniform(0.28, 0.34); h = s * r.uniform(0.12, 0.16); tilt = s * r.uniform(0.06, 0.12)
    top = [(c - w, cy), (c - w * 0.4, cy - h - tilt), (c + w * 0.7, cy - h), (c + w, cy + h * 0.2)]
    side = [(c - w, cy), (c + w, cy + h * 0.2), (c + w * 0.95, cy + h * 0.2 + s * 0.06), (c - w * 0.95, cy + s * 0.06)]
    _poly(d, top + [(c + w, cy + h * 0.2)]); _poly(d, side)
    _poly(a, [(c - w * 0.4, cy - h - tilt), (c + w * 0.7, cy - h)], w=max(3, int(s * 0.025)))


def g_reeds(d, s, r, a=None):
    """Tall reeds or stalks, upright and close, some with a seed head (accent)."""
    a = _acc(a)
    for k in range(r.integers(5, 8)):
        x = s * 0.3 + s * 0.4 * k / 7 + s * r.uniform(-0.02, 0.02); top = s * r.uniform(0.18, 0.4); bend = s * r.uniform(-0.04, 0.04)
        _poly(d, [(x, s * 0.82), (x + bend, top)], w=max(5, int(s * 0.034)))
        if k % 2 == 0:
            d.ellipse([x + bend - s * 0.025, top - s * 0.06, x + bend + s * 0.025, top + s * 0.02], fill=255)
            a.ellipse([x + bend - s * 0.025, top - s * 0.06, x + bend + s * 0.025, top + s * 0.02], fill=255)


def g_vent(d, s, r, a=None):
    """A lava or fume vent: a dark split rock with a glowing fissure (accent) and a little rim."""
    a = _acc(a); c, cy = s / 2, s * 0.58; w = s * r.uniform(0.28, 0.34)
    pts = [(c + w * math.cos(t) * r.uniform(0.85, 1.05), cy + w * 0.6 * math.sin(t) * r.uniform(0.85, 1.05))
           for t in [2 * math.pi * k / 10 for k in range(10)]]
    _poly(d, pts)
    crack = [(c - w * 0.7, cy + s * 0.01)]
    for k in range(1, 6):
        crack.append((c - w * 0.7 + w * 1.4 * k / 5, cy + s * r.uniform(-0.04, 0.04)))
    _poly(a, crack, w=max(4, int(s * 0.04)))


GLYPHS = {"rock": g_rock, "dune": g_dune, "shrub": g_shrub, "tuft": g_tuft, "crater": g_crater, "spire": g_spire,
          "crystal": g_crystal, "crack": g_crack, "frond": g_frond, "puff": g_puff,
          "mound": g_mound, "pustules": g_pustules, "burn": g_burn, "leaner": g_leaner, "tree": g_tree,
          "twisted": g_twisted, "web": g_web, "mushroom": g_mushroom, "stone": g_stone, "gear": g_gear, "blob": g_blob,
          "wreck": g_wreck, "mesa": g_mesa, "lantern": g_lantern, "pool": g_pool, "bone": g_bone, "shard": g_shard,
          "reeds": g_reeds, "vent": g_vent}


# ------------------------------------------------------------------ one cell
def cell_image(glyph, palette, seed):
    """RGBA CELLxCELL: glyph shaded light->dark from the upper left, soft shadow down-right, zero-alpha margin."""
    if glyph not in GLYPHS:
        raise SystemExit("unknown glyph %r (bank: %s)" % (glyph, ", ".join(sorted(GLYPHS))))
    s = CELL * SS
    m = Image.new("L", (s, s), 0)
    ma = Image.new("L", (s, s), 0)
    inner = int(s * 0.86)                       # draw in an inner box, so the shadow and blur stay off the margin
    mi = Image.new("L", (inner, inner), 0)
    mai = Image.new("L", (inner, inner), 0)     # accent mask: the parts drawn in palette["accent"] (inside the body)
    GLYPHS[glyph](ImageDraw.Draw(mi), inner, np.random.default_rng(seed), ImageDraw.Draw(mai))
    off = (s - inner) // 2 - SHADOW_OFFSET * SS // 2
    m.paste(mi, (off, off))
    ma.paste(mai, (off, off))
    m = m.resize((CELL, CELL), Image.LANCZOS)
    ma = ma.resize((CELL, CELL), Image.LANCZOS)
    mask = np.asarray(m, dtype=np.float32) / 255.0
    acc = np.minimum(np.asarray(ma, dtype=np.float32) / 255.0, mask)

    # side light: emboss of the blurred mask against the light direction
    blur = np.asarray(m.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
    lx, ly = LIGHT
    sh = np.roll(np.roll(blur, int(-3 * ly), axis=0), int(-3 * lx), axis=1)   # sample toward the light
    relief = np.clip(0.5 + 2.2 * (blur - sh), 0.0, 1.0)
    dark, mid, light = (np.array(hex_rgb(c), dtype=np.float32) for c in palette["body"])
    t = relief[..., None]
    body = np.where(t < 0.5, dark + (mid - dark) * (t / 0.5), mid + (light - mid) * ((t - 0.5) / 0.5))
    if palette.get("accent"):                   # accent parts keep the same side light, in their own colour
        ac = np.array(hex_rgb(palette["accent"]), dtype=np.float32) * (0.62 + 0.76 * t)
        body = body * (1 - acc[..., None]) + np.clip(ac, 0, 255) * acc[..., None]

    # shadow: the mask moved down-right and blurred
    shadow = Image.fromarray((mask * 255).astype(np.uint8)).transform(
        (CELL, CELL), Image.AFFINE, (1, 0, -SHADOW_OFFSET, 0, 1, -SHADOW_OFFSET))
    shadow = np.asarray(shadow.filter(ImageFilter.GaussianBlur(SHADOW_BLUR)), dtype=np.float32) / 255.0 * SHADOW_ALPHA
    scol = np.array(hex_rgb(palette["shadow"]), dtype=np.float32)

    a_body = mask
    a_out = a_body + shadow * (1 - a_body)
    rgb = (body * a_body[..., None] + scol * (shadow * (1 - a_body))[..., None]) / np.maximum(a_out, 1e-6)[..., None]
    a_out[:MARGIN, :] = a_out[-MARGIN:, :] = 0
    a_out[:, :MARGIN] = a_out[:, -MARGIN:] = 0
    out = np.dstack([np.clip(rgb, 0, 255), np.clip(a_out * 255, 0, 255)]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def atlas(row, name):
    side = row["grid"]
    if side not in SIDES:
        raise SystemExit("%s: grid %r not in %s" % (name, side, SIDES))
    glyphs = row["glyphs"]
    img = Image.new("RGBA", (CELL * side, CELL * side), (0, 0, 0, 0))
    for k in range(side * side):
        g = glyphs[k % len(glyphs)]                     # "shape" or "shape@variant"; the variant names a glyph_palette entry
        pal = dict(row["palette"])
        pal.update(row.get("glyph_palette", {}).get(g, {}))
        seed = sum(map(ord, name)) * 1009 + k * 7919   # stable across runs (Python's hash() is salted per process)
        img.paste(cell_image(g.split("@")[0], pal, seed), ((k % side) * CELL, (k // side) * CELL))
    return img


# ------------------------------------------------------------------ contract check
def check_atlas(path):
    """Return a list of contract violations for one PNG (empty = passes)."""
    errs = []
    try:
        with Image.open(path) as im:
            if im.mode != "RGBA":
                errs.append("mode %s, not RGBA" % im.mode)
            w, h = im.size
            if w != h or w % CELL or (w // CELL) not in SIDES:
                return errs + ["%dx%d is not a square %s atlas of %d px cells" %
                               (w, h, "/".join(str(CELL * s) for s in SIDES), CELL)]
            pixels = np.asarray(im if im.mode == "RGBA" else im.convert("RGBA"))
    except (OSError, SyntaxError, Image.DecompressionBombError) as e:
        return errs + ["cannot read atlas: %s" % e]
    side = w // CELL
    a = pixels[..., 3]
    for k in range(side * side):
        c = a[(k // side) * CELL:(k // side + 1) * CELL, (k % side) * CELL:(k % side + 1) * CELL]
        rim = np.concatenate([c[:MARGIN].ravel(), c[-MARGIN:].ravel(), c[:, :MARGIN].ravel(), c[:, -MARGIN:].ravel()])
        if rim.max() > 0:
            errs.append("cell %d: alpha %d on its %d px margin (bleeds into the next cell)" % (k, rim.max(), MARGIN))
        cover = (c > 32).mean()
        if cover < 0.04:
            errs.append("cell %d: empty (%.1f%% covered)" % (k, cover * 100))
        if cover > 0.75:
            errs.append("cell %d: a block, not a glyph (%.1f%% covered)" % (k, cover * 100))
        if c.max() < 200:
            errs.append("cell %d: never opaque (max alpha %d)" % (k, c.max()))
        rgb = pixels[(k // side) * CELL:(k // side + 1) * CELL, (k % side) * CELL:(k % side + 1) * CELL, :3]
        solid = c > 200
        white = (rgb[solid].min(axis=1) >= WHITE_MIN).mean() if solid.any() else 0.0
        if white > WHITE_SHARE:
            errs.append("cell %d: white (%.1f%% of its opaque pixels have every channel >= %d)" % (k, white * 100, WHITE_MIN))
        if solid.any():
            L, C = lab_l_c(rgb[solid])
            pale = ((L > 78) & (C < 15)).mean()
            if np.median(L) >= NEAR_WHITE_L and pale >= NEAR_WHITE_SHARE:
                errs.append("cell %d: near-white (median L* %.0f, %.0f%% pale and colourless)" % (k, np.median(L), pale * 100))
    return errs


def land_keys():
    """The land faces of biome_worldfaces.py's table: every face that is not water and not a sea-floor face."""
    import biome_worldfaces as BW
    return [k for k, v in BW.F.items() if v[2] != "water" and not k.startswith("Seabed")]


def coverage():
    """Every land biome has a row (face_key, a sheet and its named forms) and an installed atlas that passes the contract.
    Exit 0 all hold, 1 any fails, 2 could not look (an installed atlas that git lists is not on disk: a slim clone)."""
    rows = load_rows()
    by_key = {}
    for n, row in rows.items():
        if row.get("face_key"):
            by_key.setdefault(row["face_key"], []).append(n)
    fails, unlooked, ok = [], [], 0
    for k in land_keys():
        names = by_key.get(k, [])
        if len(names) != 1:
            fails.append("%s: %d rows carry face_key %s (need exactly 1)" % (k, len(names), k)); continue
        n = names[0]; row = rows[n]
        if row.get("test"):
            fails.append("%s (%s): the row is a test atlas, not the biome's own" % (k, n)); continue
        if not row.get("sheet") or not row.get("forms"):
            fails.append("%s (%s): the row names no sheet or no forms" % (k, n)); continue
        rel = os.path.join("src", row["mod"], "Textures", REL.format(n))
        p = os.path.join(REPO, rel)
        if not os.path.exists(p):
            try:   # a hung git (a held index lock) must not hang the check; ls-files of one path takes well under 1 s
                listed = subprocess.run(["git", "-C", REPO, "ls-files", "--error-unmatch", rel], capture_output=True,
                                        timeout=60).returncode == 0
            except subprocess.TimeoutExpired:
                listed = True   # could not tell: read as could not look, never as "not installed"
            (unlooked if listed else fails).append("%s (%s): %s %s" % (k, n, rel, "listed by git but not on disk" if listed else "not installed"))
            continue
        errs = check_atlas(p)
        if errs:
            fails.append("%s (%s): %s" % (k, n, "; ".join(errs))); continue
        ok += 1
    for f in fails:
        print("FAIL", f)
    for u in unlooked:
        print("COULD NOT LOOK", u)
    print("coverage: %d of %d land biomes hold, %d fail, %d could not look" % (ok, len(land_keys()), len(fails), len(unlooked)))
    if fails:
        return 1
    if unlooked:
        print("run: python3 src/RimMandrake/Utils/scratch_clone.py shape . --full")
        return 2
    return 0


def load_rows():
    data = json.load(open(ROWS, encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen"); g.add_argument("--biome", nargs="*"); g.add_argument("--out")
    c = sub.add_parser("check"); c.add_argument("png", nargs="+")
    sub.add_parser("coverage", help="every land biome has its row and a contract-clean installed atlas (exit 0/1, 2 = could not look)")
    i = sub.add_parser("install"); i.add_argument("--biome", required=True); i.add_argument("--out"); i.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.cmd == "check":
        bad = 0
        for p in args.png:
            errs = check_atlas(p)
            print(("ok   " if not errs else "FAIL ") + p + ("" if not errs else ": " + "; ".join(errs)))
            bad += bool(errs)
        return 1 if bad else 0
    if args.cmd == "coverage":
        return coverage()
    rows = load_rows()
    out = args.out or default_out()
    os.makedirs(out, exist_ok=True)
    if args.cmd == "gen":
        names = args.biome or sorted(rows)
        for n in names:
            if n not in rows:
                sys.exit("no row for %s in %s" % (n, ROWS))
            p = os.path.join(out, n + ".png")
            atlas(rows[n], n).save(p)
            errs = check_atlas(p)
            print(("wrote " if not errs else "FAIL  ") + p + ("" if not errs else ": " + "; ".join(errs)))
            if errs:
                return 1
        return 0
    if args.cmd == "install":
        n = args.biome
        row = rows[n]
        src = os.path.join(out, n + ".png")
        if not os.path.exists(src) or check_atlas(src):
            sys.exit("run gen first; %s missing or failing the contract" % src)
        stage = os.path.join(REPO, "Transient", "world_decals_stage", n + ".png")   # art.py wants a file inside the clone
        os.makedirs(os.path.dirname(stage), exist_ok=True)
        Image.open(src).save(stage)
        cmd = [sys.executable, os.path.join(REPO, "src/RimMandrake/Utils/art/art.py"), "install", row["mod"], REL.format(n),
               "--file", os.path.relpath(stage, REPO), "--reason", "script:src/RimMandrake/Utils/art/world_decal_atlas.py"]
        if args.dry_run:
            cmd.append("--dry-run")
        return subprocess.run(cmd, cwd=REPO).returncode


if __name__ == "__main__":
    sys.exit(main())
