#!/usr/bin/env python3
"""recomp_tank_body.py: how the shipped bacta tank body textures were made (BACTA_TANK_ART_1, 2026-12-05).

Input: the artpipe renders of 2026-10-10 (jobs bacta_tank_body_ns_north, _ns_south, _e_east; art store shas in
infrastructure/state/delegated/2026-12-05/BACTA_TANK_ART_1.json). A judge cut them because the glass (~0.44 x 0.74
cells) could not hold the fluid column that CompBactaImmersion paints (fluidBarSize 0.55 x 1.45 cells) or the pawn.
This edit keeps the design and changes only the geometry:
  * widen: the cylinder's centre 6-px band is stretched by ADD columns (side pipes on the right are cropped);
  * lengthen: the glass rows are stretched and the collars shortened to COLLAR px each, so the glass is 1.33 cells.
The east body is the same edit with rows and columns swapped. A second judge kept the result (set C).

    python3 recomp_tank_body.py <folder with the three renders> <out folder>
"""
import sys
from pathlib import Path
from PIL import Image

ADD, COLLAR = 40, 40


def widen(im, x0, x1, cx, add):
    W, H = im.size
    left = im.crop((x0, 0, cx - 3, H)); band = im.crop((cx - 3, 0, cx + 3, H)); right = im.crop((cx + 3, 0, x1, H))
    band = band.resize((6 + add, H), Image.LANCZOS)
    out = Image.new('RGBA', (left.width + band.width + right.width, H), (0, 0, 0, 0))
    out.paste(left, (0, 0)); out.paste(band, (left.width, 0)); out.paste(right, (left.width + band.width, 0))
    return out


def vstack(im, top, g0, g1, bot, top_h, glass_h, bot_h):
    W, _ = im.size
    a = im.crop((0, top, W, g0)).resize((W, top_h), Image.LANCZOS)
    g = im.crop((0, g0, W, g1)).resize((W, glass_h), Image.LANCZOS)
    b = im.crop((0, g1, W, bot)).resize((W, bot_h), Image.LANCZOS)
    out = Image.new('RGBA', (W, top_h + glass_h + bot_h), (0, 0, 0, 0))
    out.paste(a, (0, 0)); out.paste(g, (0, top_h)); out.paste(b, (0, top_h + glass_h))
    return out


def upright(src, x0, x1, cx, top, g0, g1, bot):
    v = vstack(widen(src, x0, x1, cx, ADD), top, g0, g1, bot, COLLAR, 256 - 6 - 2 * COLLAR, COLLAR)
    can = Image.new('RGBA', (128, 256), (0, 0, 0, 0)); can.paste(v, ((128 - v.width) // 2, 3))
    return can


def main(src_dir, out_dir):
    s, o = Path(src_dir), Path(out_dir)
    o.mkdir(parents=True, exist_ok=True)
    rd = lambda n: Image.open(s / f'{n}.png').convert('RGBA')
    # crop boxes and glass rows measured on the 2026-10-10 renders (opaque core x33..99, glass rows 78..178)
    upright(rd('bacta_tank_body_ns_north'), 19, 101, 64, 17, 78, 178, 240).save(o / 'RSW_BactaTank_north.png')
    upright(rd('bacta_tank_body_ns_south'), 13, 101, 64, 12, 78, 178, 239).save(o / 'RSW_BactaTank_south.png')
    t = rd('bacta_tank_body_e_east').transpose(Image.TRANSPOSE)
    v = vstack(widen(t, 25, 103, 63, ADD), 26, 84, 176, 232, COLLAR, 256 - 6 - 2 * COLLAR, COLLAR).transpose(Image.TRANSPOSE)
    can = Image.new('RGBA', (256, 128), (0, 0, 0, 0)); can.paste(v, (3, (128 - v.height) // 2))
    can.save(o / 'RSW_BactaTank_east.png')


if __name__ == '__main__':
    main(*sys.argv[1:3])
