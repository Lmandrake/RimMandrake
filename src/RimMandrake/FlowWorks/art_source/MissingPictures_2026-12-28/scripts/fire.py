"""Fire layers of the fueled stills (same canvas, laid over the still while it burns) and the Scrapper still with its fire out."""
import os, numpy as np
from PIL import Image, ImageDraw, ImageFilter
W = os.path.dirname(os.path.abspath(__file__)); T = os.path.expanduser('~/hansolo/runs/FlowWorks-20261218T055626Z/mod/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_FueledStill.png')
F = W + '/final/Textures/RimMandrake/FlowWorks/Machines/'
S = {'Scrapper': (29, 62, [(96.5, 104.5), (110.5, 118), (123.5, 131.5), (137, 144.5), (150.5, 158)]), 'Industrial': (54, 99, [(76, 84.5), (91.5, 100), (107, 115.5), (122.5, 131), (138, 146.5)]),
     'Modern': (53.5, 97, [(72, 80), (87, 95), (101.5, 109.5), (116.5, 124.5), (131, 139), (146, 154)]), 'Futuristic': (46.5, 105, [(75, 86.5), (93.5, 105), (111.5, 123.5), (130, 142), (148, 160)])}
O = Image.open(T).convert('RGBA')
def cut(im, l, i):
    y0, y1, xs = S[l]; a, b = xs[i % len(xs)]; return im.crop((round(60 + a), round(340 + y0), round(60 + b), round(340 + y1)))
def mask(l, grow=0):
    k = 8; m = Image.new('L', (200 * k, 160 * k)); d = ImageDraw.Draw(m); y0, y1, xs = S[l]
    for a, b in xs: d.rounded_rectangle(((a - grow) * k, (y0 - grow) * k, (b + grow) * k, (y1 + grow) * k), radius=(b - a) / 2 * k, fill=255)
    out = Image.new('L', (512, 512)); out.paste(m.resize((200, 160), Image.BOX), (60, 340)); return out
for l in S:
    y0, y1, xs = S[l]; paint = Image.new('RGB', (512, 512), (255, 120, 20))
    for i, (a, b) in enumerate(xs):
        s = cut(O, 'Scrapper', [1, 3, 2, 4, 0, 1][i]).convert('RGB'); s = s.transpose(Image.FLIP_LEFT_RIGHT) if i % 2 else s
        paint.paste(s.resize((round(b - a) + 3, round(y1 - y0) + 3), Image.BICUBIC), (round(60 + a) - 1, round(340 + y0) - 1))
    p = np.asarray(paint).astype(float); p = np.clip(p * 1.15 + np.array([12, 4, 0]), 0, 255)
    m = np.asarray(mask(l)).astype(float) / 255; h = np.asarray(mask(l, 2).filter(ImageFilter.GaussianBlur(9))).astype(float) / 255 * .55
    al = m + (1 - m) * h; rgb = (p * m[..., None] + np.array([255, 128, 40]) * ((1 - m) * h)[..., None]) / np.clip(al, 1e-4, 1)[..., None]
    o = np.concatenate([rgb, al[..., None] * 255], -1); o[al < .01] = 0
    if l == 'Scrapper':
        cold = O.copy(); ash = Image.open(F + 'Industrial/RM_FueledStill.png').convert('RGBA'); pa = Image.new('RGBA', (512, 512))
        for i, (a, b) in enumerate(xs): pa.paste(cut(ash, 'Industrial', i).resize((round(b - a) + 3, round(y1 - y0) + 3), Image.BICUBIC), (round(60 + a) - 1, round(340 + y0) - 1))
        c = np.asarray(cold).astype(float).copy(); q = np.asarray(pa).astype(float)[..., :3] * np.array([.62, .55, .5]); mm = np.asarray(mask(l, 1.2)).astype(float)[..., None] / 255
        c[..., :3] = c[..., :3] * (1 - mm) + q * mm
        yy, xx = np.mgrid[:512, :512]; near = (xx > 140) & (xx < 232) & (yy > 355) & (yy < 415); r, g, b_ = c[..., 0], c[..., 1], c[..., 2]; hot = near & (r - b_ > 48)     # the glow on the door goes too
        L = c[..., :3] @ [.3, .59, .11]
        for k, v in enumerate((1.12, .96, .86)): c[..., k][hot] = (np.minimum(L, 62) * v)[hot]
        os.makedirs(F + 'Scrapper', exist_ok=True); Image.fromarray(c.clip(0, 255).astype(np.uint8), 'RGBA').save(F + 'Scrapper/RM_FueledStill.png')
    Image.fromarray(o.clip(0, 255).astype(np.uint8), 'RGBA').save(F + l + '/RM_FueledStill_Fire.png')
im = Image.new('RGBA', (4 * 420, 840), (118, 100, 76, 255))
for i, l in enumerate(S):
    c = Image.open(F + l + '/RM_FueledStill.png').convert('RGBA'); f = Image.open(F + l + '/RM_FueledStill_Fire.png'); im.alpha_composite(c.resize((410, 410)), (i * 420, 0)); c.alpha_composite(f); im.alpha_composite(c.resize((410, 410)), (i * 420, 420))
os.makedirs(W + '/judge', exist_ok=True)
im.convert('RGB').save(W + '/judge/G1.png')
