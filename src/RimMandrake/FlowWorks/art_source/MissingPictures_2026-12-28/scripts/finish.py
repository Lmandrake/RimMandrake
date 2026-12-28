"""Renders -> files at the size the game wants, in final/<place in Textures>. finish.py ; prints name, size, cells."""
import glob, os, json, numpy as np
from PIL import Image
W = os.path.dirname(os.path.abspath(__file__)); A = '/mnt/d/ClaudeWork/rimmandrake/artpipe/_artsrc/'
L = ['Scrapper', 'Industrial', 'Modern', 'Futuristic']
def src(i):
    f = glob.glob(f'{A}fwpic_{i}/fwpic_{i}_source_*.png'); return f[0] if f else None
def pick(i, latest=6):          # the newest redraw that exists
    for revision in range(latest, 1, -1):
        candidate = f'{i}_r{revision}'
        if src(candidate):
            return candidate
    if src(i):
        return i
def fit(im, w, h, fill=0.98, premul=True):
    im = im.crop(im.getchannel('A').point(lambda v: 255 if v > 12 else 0).getbbox())
    k = min(w * fill / im.width, h * fill / im.height); n = (max(1, round(im.width * k)), max(1, round(im.height * k)))
    a = np.asarray(im).astype(np.float32); al = a[..., 3:] / 255
    ch = [Image.fromarray(a[..., c] * al[..., 0]).resize(n, Image.LANCZOS if k > 1 else Image.BOX) for c in range(3)] + [Image.fromarray(a[..., 3]).resize(n, Image.LANCZOS if k > 1 else Image.BOX)]
    q = np.stack([np.asarray(c) for c in ch], -1); al = np.clip(q[..., 3:] / 255, 1e-4, 1); q[..., :3] = np.clip(q[..., :3] / al, 0, 255); q[..., 3] = np.clip(q[..., 3], 0, 255)
    q[q[..., 3] < 3] = 0
    o = Image.new('RGBA', (w, h)); o.paste(Image.fromarray(q.round().astype(np.uint8), 'RGBA'), ((w - n[0]) // 2, (h - n[1]) // 2)); return o
def grey(im, mean):   # neutral, bright enough to take a tint
    a = np.asarray(im).astype(np.float32).copy(); m = a[..., 3] > 128; g = a[..., :3] @ [.3, .59, .11]
    lo, hi = np.percentile(g[m], [2, 98]); g = np.clip((g - g[m].mean()) * (min(255 - mean, mean) * 1.35 / max(hi - g[m].mean(), g[m].mean() - lo)) + mean, 20, 255)
    a[..., :3] = g[..., None]; return Image.fromarray(a.round().astype(np.uint8), 'RGBA')
def holes(im, dark=(22, 15, 11)):       # a see-through pipe mouth gets a dark inside
    from PIL import ImageDraw, ImageFilter
    im = im.crop(im.getbbox()); b = im.getchannel('A').point(lambda v: 255 if v >= 128 else 0); W_, H = im.size
    seed = next(((W_ // 2, y) for y in range(int(H * .75), int(H * .97)) if b.getpixel((W_ // 2, y)) == 0), None)
    if not seed: return im
    f = b.copy(); ImageDraw.floodfill(f, seed, 100); m = np.asarray(f.point(lambda v: 255 if v == 100 else 0).filter(ImageFilter.MaxFilter(9))) > 0
    if m[0].any() or m[:, 0].any() or m[-1].any() or m.mean() > .08: return im      # that is the outside, not a mouth
    a = np.asarray(im).astype(np.float32).copy(); ys = np.where(m)[0]; t = np.clip((np.arange(H) - ys.min()) / (np.ptp(ys) + 1), 0, 1)[:, None, None] * 1.6 + .5
    al = a[..., 3:] / 255; mix = np.concatenate([a[..., :3] * al + np.array(dark) * t * (1 - al), np.full((H, W_, 1), 255.)], -1); a[m] = mix[m]
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGBA')
def upright(im):                         # undo a taper: every row as wide as the widest row of the fitted body
    im = im.crop(im.getbbox()); a = np.asarray(im).astype(np.float32); H, W_ = a.shape[:2]; m = a[..., 3] > 128
    ys = np.arange(int(H * .14), int(H * .93)); l = np.array([np.argmax(m[y]) for y in ys]); r = np.array([W_ - 1 - np.argmax(m[y][::-1]) for y in ys])
    pl = np.polyfit(ys, l, 1); pr = np.polyfit(ys, r, 1); Y = np.arange(H); L_, R_ = np.polyval(pl, Y), np.polyval(pr, Y); wmax = max(R_[int(H * .14)] - L_[int(H * .14)], R_[int(H * .93)] - L_[int(H * .93)]); out = np.zeros_like(a)
    a[..., :3] *= a[..., 3:] / 255; X = np.arange(W_)
    for y in range(H):
        k = (R_[y] - L_[y]) / wmax; xs = (L_[y] + R_[y]) / 2 + (X - W_ / 2) * k
        for c in range(4): out[y, :, c] = np.interp(xs, X, a[y, :, c], left=0, right=0)
    al = np.clip(out[..., 3:] / 255, 1e-4, 1); out[..., :3] /= al; return Image.fromarray(out.clip(0, 255).round().astype(np.uint8), 'RGBA')
def amber(im):                           # Modern stake: its white to galvanised grey, its cyan to the look's sky blue
    a = np.asarray(im).astype(np.float32).copy(); r, g, b = a[..., 0], a[..., 1], a[..., 2]; L = a[..., :3] @ [.3, .59, .11]
    cy = (b - r > 45) & (b > g - 5); grey = (np.abs(r - b) < 40) & ~cy & (r > 60) & (np.arange(a.shape[0])[:, None] < a.shape[0] * .86)
    for c, v in enumerate((.62, .98, 1.26)): a[..., c][cy] = (L * v)[cy]
    for c, v in enumerate((.76, .79, .81)): a[..., c][grey] = (L * v)[grey]
    return Image.fromarray(a.round().clip(0, 255).astype(np.uint8), 'RGBA')
def midline(im, w, h):                   # the two pipe stubs on the middle line of the square, as the pump's
    im = im.crop(im.getbbox()); m = np.asarray(im)[..., 3] > 128; W_ = m.shape[1]; e = m[:, :max(3, W_ // 40)].any(1) | m[:, -max(3, W_ // 40):].any(1); c = np.where(e)[0].mean() / m.shape[0]
    hh = min(h * .98 / (2 * max(c, 1 - c)), h * .98 * m.shape[0] / W_); hh = max(hh, h * .86); k = hh / m.shape[0]; ww = min(w, W_ * k); o = Image.new('RGBA', (w, h))
    s = fit(im, round(ww), round(hh), 1); y = round(h / 2 - c * hh); y = max(0, min(h - s.height, y)); o.paste(s, ((w - s.width) // 2, y)); return o, c
FW, M = 'RimMandrake/FlowWorks/', 'Things/Building/FlowWorks/Machinery/'
JOBS = []   # id, place, (w, h), cells, mode
for l in L:
    for n, px, c in (('FieldStill', 256, 1.3), ('SunStill', 512, 1.6), ('PoweredStill', 512, 2), ('FueledStill', 512, 2), ('SunPanStill', 512, 2), ('DripFilter', 256, 1), ('ReactionVat', 256, 1), ('LiquidDrill', 512, 2), ('LiquidTap', 256, 1)):
        JOBS.append((f'{n}_{l}', f'{FW}Machines/{l}/RM_{n}', (px, px), c, ''))
    for n in ('GasIntake', 'GasVent'): JOBS.append((f'{n}_{l}', f'{FW}GasPipes/{l}/RM_{n}', (256, 256), 1, ''))
    for n in ('Chemfuel', 'Propane'): JOBS.append((f'PipeAdapter_{n}_{l}', f'{FW}Machines/{l}/RM_PipeAdapter_{n}', (256, 256), 1, 'midline'))
    JOBS.append((f'IceMelter_{l}', f'{FW}Machines/{l}/RM_IceMelter_south', (448, 192), 3.5, ''))
    JOBS.append((f'IceMelter_{l}_north', f'{FW}Machines/{l}/RM_IceMelter_north', (448, 192), 3.5, ''))
    JOBS.append((f'IceMelter_{l}_east', f'{FW}Machines/{l}/RM_IceMelter_east', (192, 448), 1.5, 'upright'))
    JOBS.append((f'BucketSnow_{l}', f'Things/Item/Resource/FlowWorks/{l}/RM_BucketSnow', (256, 256), 1, ''))
for g in ('Kludged', 'Repaired'): JOBS.append((f'PumpingStation_{g}', f'{M}RM_PumpingStation_{g}', (768, 768), 3, ''))
JOBS += [('BankStake_Modern', f'{FW}Rivers/Modern/RM_BankStake', (256, 256), .8, 'amber'), ('StrandedFish', f'{FW}LakeLife/StrandedFish', (128, 128), .75, ''), ('SunLens', 'Things/Item/Resource/FlowWorks/RM_Lens', (128, 128), 1, '')]
for v in 'abc':
    JOBS += [(f'ResidueCrust_{v}', f'Things/Filth/RM_ResidueCrust/RM_ResidueCrust_{v}', (128, 128), 1, 'grey'), (f'ResidueSkin_{v}', f'Things/Filth/RM_ResidueSkin/RM_ResidueSkin_{v}', (128, 128), 1, 'grey'),
             (f'FloodMud_{v}', f'Things/Filth/RM_FloodMud/RM_FloodMud_{v}', (128, 128), 1, 'grey'), (f'FilthTar_{v}', f'Things/Filth/RM_FilthTar/RM_FilthTar_{v}', (128, 128), 1, '')]
for k in ('TankTakes', 'TankValveOpen', 'TankValveShut', 'TankEmpty', 'FountainOverflow', 'CoatPitWalls', 'StripPitWalls', 'TossFlame'): JOBS.append((f'Icon_{k}', f'UI/Commands/FlowWorks/RM_{k}', (128, 128), 1, ''))
OUT = {}
if __name__ == '__main__':
    for i, place, (w, h), c, mode in JOBS:
        p = pick(i)
        if not p: continue
        override = src('ResidueSkin_c_r2') if i == 'ResidueSkin_b' else None
        im = Image.open(override or src(p)).convert('RGBA')
        if override:
            # Avoid drips that run one way.
            p = 'ResidueSkin_c_r2'
            im = im.transpose(Image.FLIP_LEFT_RIGHT).rotate(65, expand=True, resample=Image.BICUBIC)
        if mode == 'grey': im = grey(im, 205)
        if mode == 'upright': im = upright(im)
        if mode == 'amber': im = amber(im)
        if 'LiquidDrill' in i: im = holes(im)
        o = midline(im, w, h)[0] if mode == 'midline' else fit(im, w, h); f = f'{W}/final/Textures/{place}.png'; os.makedirs(os.path.dirname(f), exist_ok=True); o.save(f); OUT[i] = dict(job='fwpic_' + p, file=place + '.png', size=[w, h], cells=c)
    json.dump(OUT, open(f'{W}/final/index.json', 'w'), indent=1); print(len(OUT), 'of', len(JOBS)); print('not there:', [j[0] for j in JOBS if j[0] not in OUT])
