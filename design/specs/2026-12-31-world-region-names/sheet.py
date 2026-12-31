#!/usr/bin/env python3
"""sheet.py - the letters of the names of the world map as one picture, with the measures of each letter.

    python3 sheet.py [--out <folder>] [--look <png>]

The game on this machine draws text from one small sheet of its own with one typeface, so the mod brings its letters: EB Garamond
(SIL Open Font License, fonts/EBGaramond-OFL.txt), upright capitals for lands and italic for seas. This program writes
  letters.dds   1024 x 1024, with smaller sizes. Only the alpha of a point counts: from 0 to one half it is the soft glow round a
                letter, from one half to 1 it is the letter itself. One channel, so no colour rule of the game can bend it.
  letters.xml   for each letter of each face: its width, and its cell on the sheet, in heights of a capital
into src/RimMandrake/BiomesShell/WorldNames/. Run it again after a change of the typeface; the game needs no other change.
"""
import argparse
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "src", "RimMandrake", "BiomesShell", "WorldNames")
SIZE = 1024
CAP = 56                     # the height of a capital on the sheet, in points of the picture
PAD = 16                     # room round a letter for its glow
UP, DOWN = 64, 28            # room over and under the line that the letters stand on: the tall f of the italic, the tail of a g
HOLD, GLOW = 3, 4.5          # the glow is whole this far from a letter, then it goes out softly (the blur)
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER = "abcdefghijklmnopqrstuvwxyz"
FACES = (("roman", "EBGaramond.ttf", 500, UPPER + "'-"),
         ("italic", "EBGaramond-Italic.ttf", 500, UPPER + LOWER + "'-"))


def font_of(name, weight, px):
    from PIL import ImageFont
    f = ImageFont.truetype(os.path.join(HERE, "fonts", name), px)
    try:
        f.set_variation_by_axes([weight])
    except Exception as e:                                           # a font with one weight: it stays as it is
        if "variation" not in str(e).lower() and "not a variation" not in str(e).lower():
            raise
    return f


def face_font(name, weight):
    """The font at the size whose capital H is CAP points high."""
    f = font_of(name, weight, 400)
    box = f.getbbox("H", anchor="ls")
    return font_of(name, weight, int(round(400.0 * CAP / (box[3] - box[1]))))


def cells():
    """[(face, letter, font, width, (x0, x1) of the cell from the start of the letter)], in points of the picture."""
    out = []
    for face, name, weight, letters in FACES:
        f = face_font(name, weight)
        for c in letters + " ":
            w = f.getlength(c)
            if c == " ":
                out.append((face, c, f, w, None))
                continue
            box = f.getbbox(c, anchor="ls")
            if -box[1] > UP or box[3] > DOWN:
                raise SystemExit("the letter %s of %s is %d over and %d under the line: more than the cell holds" % (c, face, -box[1], box[3]))
            out.append((face, c, f, w, (min(0, box[0]) - PAD, int(max(w, box[2]) + 0.999) + PAD)))
    return out


def draw():
    """(the picture as an L image of the alpha, the rows of letters.xml)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageChops
    face_img = Image.new("L", (SIZE, SIZE), 0)
    d = ImageDraw.Draw(face_img)
    rows, x, y, high = [], 0, 0, UP + DOWN + 2 * PAD
    for face, c, f, w, span in cells():
        if span is None:
            rows.append((face, c, w / CAP, None, None))
            continue
        wide = span[1] - span[0]
        if x + wide > SIZE:
            x, y = 0, y + high
        if y + high > SIZE:
            raise SystemExit("the letters do not fit a sheet of %d: make CAP smaller" % SIZE)
        ox, oy = x - span[0], y + PAD + UP                             # where the letter starts, on its line
        d.text((ox, oy), c, font=f, fill=255, anchor="ls")
        cell = (span[0] / CAP, -(DOWN + PAD) / CAP, span[1] / CAP, (UP + PAD) / CAP)      # from the start of the letter; up is +
        uv = (x / SIZE, y / SIZE, (x + wide) / SIZE, (y + high) / SIZE)                   # the top row of the sheet stands at v = 0
        rows.append((face, c, w / CAP, cell, uv))
        x += wide
    held = face_img.point(lambda v: 255 if v > 24 else 0).filter(ImageFilter.MaxFilter(2 * HOLD + 1))
    glow = held.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(GLOW))
    glow = ImageChops.lighter(glow.point(lambda v: min(255, int(v * 1.25))), held)
    # alpha = half the glow + half the letter: the glow is whole wherever the letter is, so each comes back whole
    alpha = ImageChops.add(glow.point(lambda v: v // 2), face_img.point(lambda v: (v + 1) // 2))
    return alpha, rows


def xml_of(rows):
    n = lambda v: ("%.4f" % v).rstrip("0").rstrip(".")
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           "<!-- The letters of letters.dds, written by design/specs/2026-12-31-world-region-names/sheet.py; do not edit by hand.",
           "     All measures are heights of a capital. w: the width of the letter with its own room. cell: left, bottom, right, top of its",
           "     picture from the start of the letter on its line. uv: the same cell on the sheet (left, top, right, bottom; v = 0 is the top row). -->",
           '<letters cap="%d" size="%d">' % (CAP, SIZE)]
    face = None
    for f, c, w, cell, uv in rows:
        if f != face:
            if face:
                out.append("  </face>")
            out.append('  <face name="%s">' % f)
            face = f
        code = "U+%04X" % ord(c)
        if cell is None:
            out.append('    <l c="%s" w="%s"/>' % (code, n(w)))
        else:
            out.append('    <l c="%s" w="%s" cell="%s" uv="%s"/>' % (code, n(w), ",".join(n(v) for v in cell), ",".join("%.6f" % v for v in uv)))
    out += ["  </face>", "</letters>"]
    return "\n".join(out) + "\n"


def dds_of(alpha):
    """An uncompressed 32-bit picture with all its smaller sizes: white, and the alpha carries everything."""
    from PIL import Image
    levels, a = [], alpha
    while True:
        levels.append(a)
        if a.size == (1, 1):
            break
        a = a.resize((max(1, a.size[0] // 2), max(1, a.size[1] // 2)), Image.BOX)
    w, h = alpha.size
    flags = 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x8                                     # caps, height, width, pixel format, mip count, pitch
    head = struct.pack("<4sIIIIIII44x", b"DDS ", 124, flags, h, w, w * 4, 0, len(levels))
    head += struct.pack("<IIIIIIII", 32, 0x41, 0, 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)     # B, G, R, A in the file
    head += struct.pack("<IIIII", 0x1000 | 0x8 | 0x400000, 0, 0, 0, 0)
    body = b"".join(Image.merge("RGBA", (Image.new("L", l.size, 255),) * 3 + (l,)).tobytes() for l in levels)
    return head + body


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--look", help="write the sheet as a .png too, for a person")
    a = ap.parse_args(argv)
    alpha, rows = draw()
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "letters.dds"), "wb") as fh:
        fh.write(dds_of(alpha))
    with open(os.path.join(a.out, "letters.xml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(xml_of(rows))
    with open(os.path.join(HERE, "fonts", "EBGaramond-OFL.txt"), encoding="utf-8") as fh:
        text = fh.read()
    with open(os.path.join(a.out, "LETTERS_LICENCE.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("The letters of letters.dds are drawn with EB Garamond.\n\n" + text)
    if a.look:
        alpha.save(a.look)
    print("%d letters of %d faces on a sheet of %d, a capital %d points high" % (sum(1 for r in rows if r[3]), len(FACES), SIZE, CAP))
    return 0


if __name__ == "__main__":
    sys.exit(main())
