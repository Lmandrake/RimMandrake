"""Split a plant PNG that holds several plants side by side into one file per plant.
A plant is a large connected shape (alpha>0, >= MAJOR of the largest); each smaller shape joins the nearest plant.
Each plant is cropped and scaled so its long side is FRACTION of the canvas (default 0.92), centred, base on BASE.
usage: split_n.py <src.png> <out stem> [fraction]"""
import sys
import numpy as np
from PIL import Image
sys.path.insert(0, sys.path[0] + '/../violetwimple_one_plant_2026-12-02')
import cc
MAJOR = 0.15
src, stem = sys.argv[1], sys.argv[2]
arr0 = Image.open(src); CANVAS = arr0.width; BASE = CANVAS - CANVAS // 25
target = (float(sys.argv[3]) if len(sys.argv) > 3 else 0.92) * CANVAS
arr = np.array(Image.open(src).convert('RGBA')); lab, cs = cc.components(src, 0)
major = [c for c in cs if c['size'] >= MAJOR * cs[0]['size']]
for c in cs: c['cy'] = (c['y0'] + c['y1']) / 2
owner = {}
for c in cs:
    m = c if c in major else min(major, key=lambda m: (m['cx'] - c['cx'])**2 + (((m['y0'] + m['y1']) / 2) - c['cy'])**2)
    owner[c['id']] = m['id']
major.sort(key=lambda c: (c['cx'], c['cy']))
names = ['l', 'r'] if len(major) == 2 else [str(i + 1) for i in range(len(major))]
for name, m in zip(names, major):
    ids = [k for k, v in owner.items() if v == m['id']]
    part = arr.copy(); part[~np.isin(lab, ids)] = 0
    im = Image.fromarray(part); im = im.crop(im.getbbox()); s = min(target / max(im.size), 3.0)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    out = Image.new('RGBA', (CANVAS, CANVAS), (0, 0, 0, 0))
    out.alpha_composite(im, ((CANVAS - im.width) // 2, min(BASE, CANVAS) - im.height)); out.save(f'{stem}_{name}.png')
    print(src.split('/')[-1], name, 'shapes', len(ids), 'scale', round(s, 2))
