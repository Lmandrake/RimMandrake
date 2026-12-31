#!/usr/bin/env python3
"""prep.py: gather and derive the pictures that the three interface looks share (assets/)."""
import os, shutil, sys
import numpy as np
from PIL import Image, ImageFilter, ImageChops
S = '/mnt/d/ClaudeWork/rimmandrake/scratch/jawa-ui'
A = S + '/assets/'
SRC = S + '/src/source/img/'
REPO = '/home/mandrake/rmbig/runs/clones/RIMMANDRAKE_ONE_JAWA_AND_STAR_WARS_LOOK_FOR_THE_WHOLE.det/'
CORE = '/mnt/d/ClaudeWork/rimmandrake/vanilla17/bundle_textures/ludeon.rimworld.core/textures/'
DW = os.path.expanduser('~/hansolo/runs/Droidworks-20261223T185305Z/')

def noise(w, h, seed, octaves=6, base=4):
    rng = np.random.default_rng(seed); out = np.zeros((h, w)); amp = 1.0; tot = 0
    for o in range(octaves):
        n = base * 2 ** o
        g = rng.random((max(2, n * h // w + 1), n + 1)).astype(np.float32)
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += np.asarray(im, dtype=np.float32) / 255 * amp; tot += amp; amp *= 0.55
    return out / tot

def proc(name, w, h, base, var, seed, streak=0.0, grain=0.05, wear=None):
    n = noise(w, h, seed); n2 = noise(w, h, seed + 7, 4, 2); rng = np.random.default_rng(seed + 1)
    v = (n - 0.5) * 2 * var + (n2 - 0.5) * var
    if streak:
        s = np.asarray(Image.fromarray((rng.random((1, w)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), dtype=np.float32) / 255
        v += (s - 0.5) * streak
    v += (rng.random((h, w)) - 0.5) * grain
    rgb = np.array(base)[None, None, :] * (1 + v[:, :, None])
    if wear:
        m = noise(w, h, seed + 21, 7, 6) * .6 + noise(w, h, seed + 22, 5, 40) * .4
        k = np.clip((m - .56) * 9, 0, 1)[:, :, None] * .85
        rgb = rgb * (1 - k) + np.array(wear)[None, None, :] * (1 + v[:, :, None] * .5) * k
        m2 = noise(w, h, seed + 23, 6, 9)
        k2 = np.clip((m2 - .62) * 12, 0, 1)[:, :, None] * .5
        rgb = rgb * (1 - k2) + np.array((36, 26, 24))[None, None, :] * k2
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    Image.fromarray(rgb).save(A + f'tex_{name}.jpg', quality=88)

def textures():
    spec = {'wall_red': ((1536, 1024), (126, 44, 36), .38, 3, .25), 'adobe': ((1536, 1024), (188, 146, 92), .22, 5, 0),
            'slate': ((1024, 1024), (30, 34, 40), .16, 8, 0), 'pewter': ((1024, 1024), (128, 130, 118), .16, 11, 0),
            'housing': ((1024, 1024), (58, 54, 48), .3, 13, .1)}
    for n, (size, base, var, seed, streak) in spec.items():
        f = S + f'/tex/{n}.png'
        if os.path.exists(f):
            im = Image.open(f).convert('RGB'); im.thumbnail((1536, 1536)); im.save(A + f'tex_{n}.jpg', quality=88); print('codex', n, im.size)
        else:
            proc(n, size[0], size[1], base, var, seed, streak, wear={'wall_red': (104, 96, 88), 'pewter': (96, 92, 80), 'housing': (30, 27, 24), 'adobe': (150, 104, 60)}.get(n)); print('procedural', n)

def crop(src, dst, pad=2):
    im = Image.open(src).convert('RGBA'); bb = im.getbbox()
    if bb: im = im.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.width, bb[2] + pad), min(im.height, bb[3] + pad)))
    im.save(A + dst); return im

def lineart(src, dst, thick=3):
    """White line drawing of a sprite: its outline and its strong inner edges, for a stencil, a blueprint or a hologram."""
    im = Image.open(src).convert('RGBA'); a = im.split()[3]
    big = Image.new('L', (im.width + 16, im.height + 16), 0); big.paste(a, (8, 8))
    lum = Image.new('L', big.size, 0); lum.paste(im.convert('L'), (8, 8))
    outer = ImageChops.subtract(big.filter(ImageFilter.MaxFilter(thick * 2 + 1)), big)
    inner = lum.filter(ImageFilter.GaussianBlur(1.2)).filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 26 else 0)
    inner = ImageChops.multiply(inner, big.filter(ImageFilter.MinFilter(7))).filter(ImageFilter.MaxFilter(3)).point(lambda v: int(v * .75))
    line = ImageChops.lighter(outer, inner).filter(ImageFilter.GaussianBlur(.6))
    out = Image.new('RGBA', big.size, (255, 255, 255, 0)); out.putalpha(line); out.save(A + dst)

def main():
    textures()
    for n in os.listdir(SRC):
        if n.endswith('.png') and n[:2] in ('d_', 'p_', 'i_'): shutil.copy(SRC + n, A + n)
    shutil.copy(SRC + 'bay.png', A + 'bay.png')
    crop(SRC + 'ASP7_head.png', 'head_asp.png'); crop(SRC + 'SalvageAssist_head.png', 'head_sal.png')
    r2 = Image.open(SRC + 'd_R2.png').convert('RGBA'); r2.crop((95, 0, 365, 150)).save(A + 'head_r2.png')
    lineart(SRC + 'd_ASP7.png', 'line_asp.png')
    crop(DW + 'mod/Droidworks/Textures/DW/Buildings/RepairCradle_south.png', 'cradle.png')
    m = Image.open('/mnt/d/ClaudeWork/rimmandrake/instances/d/Screenshots/scr_mid.png').convert('RGB')
    m.crop((230, 150, 230 + 2400, 150 + 1350)).resize((1600, 900), Image.LANCZOS).save(A + 'map.jpg', quality=90)
    d = REPO + 'src/RimUtinni/MenuShell/RimThemes/Utinni Shell/Textures/'
    for a, b in (('Widgets.ButtonBGAtlas', 'btn'), ('Widgets.ButtonBGAtlasMouseover', 'btn_over'), ('Widgets.ButtonBGAtlasClick', 'btn_click'), ('Command.BGTex', 'cmd')):
        im = Image.open(d + a + '.png').convert('RGBA'); im.resize((im.width * 4, im.height * 4), Image.BICUBIC).save(A + b + '.png')
    for n in ('Commands/Draft', 'Commands/Attack', 'Commands/Halt', 'Commands/JumpTo', 'Commands/DesirePower', 'Commands/Inspect', 'Commands/HoldFire', 'Commands/Install', 'Commands/CopySettings', 'Commands/PasteSettings'):
        shutil.copy(CORE + 'UI/' + n + '.png', A + 'ic_' + n.split('/')[1] + '.png')
    if os.path.exists(S + '/tex/wires.png'):
        w = Image.open(S + '/tex/wires.png').convert('RGBA'); w = w.crop(w.getbbox()); w.thumbnail((1100, 400)); w.save(A + 'wires.png')
    print(len(os.listdir(A)), 'assets')
main()
