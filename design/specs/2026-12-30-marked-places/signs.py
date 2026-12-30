"""signs.py - draws the ten signs of the marked places on the world map: five families, known and spent.

  python3 signs.py                 installs src/RimMandrake/TerminalBiomes/Textures/World/RM_Marks/<Family>.png and <Family>_Spent.png through the art ledger
  python3 signs.py --sheet <out.png> <a still of the globe.png>    the signs on the globe at the sizes of the game, and large

A sign is one flat colour with a dark rim, so that it can be found on sand, on ice and on the night side at 14 pixels. Spent: the same shape as an
empty line of ash inside the same dark rim (with a faint rim nobody could find it: a judge of the live pictures). Page: boundary.md beside this file. The drawing is this program; nobody edits the pictures.
"""
import argparse
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "src", "RimMandrake", "TerminalBiomes", "Textures", "World", "RM_Marks")
SIZE, S = 64, 16            # the picture, and how much larger it is drawn
N = SIZE * S
COLOUR = {"OldWorks": (232, 148, 66), "Oasis": (72, 200, 190), "Land": (250, 244, 228), "Maw": (222, 92, 104), "Vent": (188, 172, 232)}
RIM, ASH = (24, 20, 18), (190, 184, 176)


def P(*xy):
    return [(x * S, y * S) for x, y in xy]


def old_works(d):
    """A gear with a quarter broken off."""
    c = 32
    pts = []
    for i in range(8):
        a = math.radians(i * 45)
        for da, r in ((-13, 19), (-10, 26), (10, 26), (13, 19)):
            pts.append((c + r * math.cos(a + math.radians(da)), c + r * math.sin(a + math.radians(da))))
    d.polygon(P(*pts), fill=255)
    d.ellipse(P((24, 24), (40, 40)), fill=0)
    d.polygon(P((36, 30), (44, 22), (42, 12), (50, 2), (64, 0), (64, 26), (52, 24), (46, 32)), fill=0)


def oasis(d):
    """A drop of water."""
    d.ellipse(P((15, 24), (49, 58)), fill=255)
    d.polygon(P((32, 5), (16.6, 34), (47.4, 34)), fill=255)


def land(d):
    """Two peaks."""
    d.polygon(P((4, 53), (25, 13), (46, 53)), fill=255)
    d.polygon(P((32, 53), (45, 27), (60, 53)), fill=255)
    d.line(P((36.5, 53), (31.4, 43)), fill=0, width=0)


def maw(d):
    """A round mouth with teeth that point in."""
    d.ellipse(P((6, 6), (58, 58)), fill=255)
    pts = []
    for i in range(7):
        a = math.radians(-90 + i * 360 / 7)
        b = a + math.pi / 7
        pts += [(32 + 20 * math.cos(a), 32 + 20 * math.sin(a)), (32 + 8.5 * math.cos(b), 32 + 8.5 * math.sin(b))]
    d.polygon(P(*pts), fill=0)


def vent(d):
    """Two breaths over a pipe."""
    d.polygon(P((14, 57), (18, 42), (46, 42), (50, 57)), fill=255)
    for x0 in (23, 41):
        pts = [(x0 + 4.2 * math.sin((y - 6) / 30 * 2 * math.pi), y) for y in range(6, 37)]
        for x, y in pts:
            d.ellipse(P((x - 4, y - 4), (x + 4, y + 4)), fill=255)


SHAPE = {"OldWorks": old_works, "Oasis": oasis, "Land": land, "Maw": maw, "Vent": vent}


def grown(m, px):
    """The shape made wider by px pixels of the finished picture (a blur and a threshold keep the corners round)."""
    big = m.resize((N // 4, N // 4), Image.LANCZOS)
    k = int(abs(px) * S / 4) * 2 + 1
    big = big.filter(ImageFilter.MaxFilter(k) if px > 0 else ImageFilter.MinFilter(k))
    return big.resize((N, N), Image.LANCZOS)


def sign(family, spent):
    m = Image.new("L", (N, N), 0)
    SHAPE[family](ImageDraw.Draw(m))
    m = m.resize((N * 7 // 8, N * 7 // 8), Image.LANCZOS)            # room for the rim
    full = Image.new("L", (N, N), 0)
    full.paste(m, (N // 16, N // 16))
    out = Image.new("RGBA", (N, N), RIM + (0,))
    rim = grown(full, 3)
    if spent:
        line = ImageChops.subtract(full, grown(full, -4))
        out.paste(Image.new("RGBA", (N, N), RIM + (255,)), mask=rim.point(lambda v: v * 80 // 100))
        out.alpha_composite(Image.merge("RGBA", [Image.new("L", (N, N), c) for c in ASH] + [line.point(lambda v: v * 92 // 100)]))
    else:
        out.paste(Image.new("RGBA", (N, N), RIM + (255,)), mask=rim.point(lambda v: v * 88 // 100))
        out.alpha_composite(Image.merge("RGBA", [Image.new("L", (N, N), c) for c in COLOUR[family]] + [full]))
    return out.resize((SIZE, SIZE), Image.LANCZOS)


def pictures():
    return {f + ("_Spent" if s else ""): sign(f, s) for f in SHAPE for s in (False, True)}


def sheet(out, still):
    bg = Image.open(still).convert("RGB")
    w, h = bg.size
    pics = pictures()
    page = bg.crop((w // 2 - 480, h // 2 - 300, w // 2 + 480, h // 2 + 300)).convert("RGBA")
    for row, px in enumerate((14, 18, 24, 64)):
        for col, name in enumerate(pics):
            page.alpha_composite(pics[name].resize((px, px), Image.BILINEAR), (60 + col * 86, 60 + row * 110))
    page.resize((1920, 1200), Image.NEAREST).convert("RGB").save(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet", nargs=2, metavar=("OUT", "STILL"), help="write only a sheet of the signs on a still of the globe")
    a = ap.parse_args()
    if a.sheet:
        sheet(*a.sheet)
    else:
        sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils", "art"))
        import artledger
        for n, p in pictures().items():
            artledger.install_image(os.path.join(OUT, n + ".png"), p, reason="script:design/specs/2026-12-30-marked-places/signs.py the signs of the marked places")
        print("10 signs ->", OUT)
