#!/usr/bin/env python3
"""FireHawk east candidate (item RIMMANDRAKE_ASK_FIREHAWK_EAST_KEPT_CHEST_RISES_ON_UPSTROKE; installs nothing: it only writes OUTDIR): body = master frame 2 of S (the plate); the wing of each frame comes from the kept frame.
usage: compose.py OUTDIR CFG.json   (cfg: frames.{k}: src, replace[polys], over[polys], feather)
 replace: frame src's pixels (transparency included) inside the polygons, colour feathered into the plate over `feather` px.
 over:    frame src's opaque pixels drawn over the result inside the polygons (the wing hanging clear of the body)."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
REPO = str(Path(__file__).resolve().parents[4]) + '/'
BASE = REPO + 'src/RimMandrake/Pyrelands/Textures/Things/Pawn/Animal/Pyrelands/FireHawk/FireHawk_Flying_%d_east.png'
OUT = sys.argv[1]
cfg = json.load(open(sys.argv[2]))
def load(i): return np.asarray(Image.open(BASE % i).convert('RGBA')).copy()
def mask_img(polys):
    im = Image.new('L', (256, 256), 0)
    d = ImageDraw.Draw(im)
    for p in polys: d.polygon([tuple(q) for q in p], fill=255)
    return im
master = load(2)
frames = []
for k in range(1, 6):
    c = cfg['frames'][str(k)]
    src = load(c['src'])
    out = master.copy()
    rp = c.get('replace', [])
    if rp:
        mi = mask_img(rp)
        hard = np.asarray(mi) > 127
        f = c.get('feather', 0)
        w = np.asarray(mi.filter(ImageFilter.MinFilter(2 * int(2 * f) + 1)).filter(ImageFilter.GaussianBlur(f))).astype(np.float32) / 255 if f else hard.astype(np.float32)   # weight 0 at the polygon edge, 1 inside
        both = (master[..., 3] > 0) & (src[..., 3] > 0)
        wm = (master[..., 3:4] / 255.0) * (1 - w[..., None]); ws = (src[..., 3:4] / 255.0) * w[..., None]   # premultiplied weights: a near-transparent pixel gives no colour
        mix = (master[..., :3] * wm + src[..., :3] * ws) / np.maximum(wm + ws, 1e-6)
        col = np.where(both[..., None], mix, np.where((src[..., 3] > 0)[..., None] & hard[..., None], src[..., :3], master[..., :3]))
        res = master.copy()
        res[..., :3] = np.clip(col + 0.5, 0, 255).astype(np.uint8)
        res[..., 3] = np.where(hard, src[..., 3], master[..., 3])
        res[..., :3] = np.where((res[..., 3] > 0)[..., None], res[..., :3], 0)
        out = res
    un = c.get('under', [])
    if un:       # frame src's pixels drawn BEHIND the result (a far wing behind the head)
        u = (np.asarray(mask_img(un)) > 127) & (src[..., 3] > 0)
        layer = np.where(u[..., None], src, 0).astype(np.uint8)
        out = np.asarray(Image.alpha_composite(Image.fromarray(layer, 'RGBA'), Image.fromarray(out, 'RGBA'))).copy()
    ov = c.get('over', [])
    if ov:
        o = (np.asarray(mask_img(ov)) > 127) & (src[..., 3] > 0)
        layer = np.where(o[..., None], src, 0).astype(np.uint8)
        out = np.asarray(Image.alpha_composite(Image.fromarray(out, 'RGBA'), Image.fromarray(layer, 'RGBA'))).copy()
    frames.append(out)
for k, fr in enumerate(frames, 1):
    Image.fromarray(fr, 'RGBA').save(f'{OUT}/FireHawk_Flying_{k}_east.png')
