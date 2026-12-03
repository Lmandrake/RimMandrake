"""Split a Graphic_Random plant PNG that holds two separate clumps into one file per clump.
Each clump is one connected shape (alpha>0); specks outside the two largest shapes are dropped.
Each clump is cropped, scaled to fill FILL of the canvas on its long side, centred, base on row BASE."""
import sys
import numpy as np
from PIL import Image
import cc
FILL, BASE, CANVAS = 0.92, 246, 256
def place(rgba):
    im = Image.fromarray(rgba); im = im.crop(im.getbbox())
    s = FILL * CANVAS / max(im.size)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    out = Image.new('RGBA', (CANVAS, CANVAS), (0, 0, 0, 0))
    out.alpha_composite(im, ((CANVAS - im.width) // 2, BASE - im.height)); return out, s
for src, stem in zip(sys.argv[1::2], sys.argv[2::2]):
    arr = np.array(Image.open(src).convert('RGBA')); lab, cs = cc.components(src, 0)
    assert len(cs) >= 2 and cs[1]['size'] > 0.5 * cs[0]['size'], (src, [c['size'] for c in cs[:3]])
    for side, c in zip(('l', 'r'), sorted(cs[:2], key=lambda c: c['cx'])):
        part = arr.copy(); part[lab != c['id']] = 0
        out, s = place(part); out.save(f'{stem}_{side}.png'); print(src, side, 'size', c['size'], 'scale', round(s, 2))
