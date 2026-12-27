"""Cut the painted sheets into the game's pictures and masks: `python3 cut.py [<pair> ...]`.

Reads paint/<pair>.png (4 looks x 3 states, key colours: see paint.py). Writes, for each look,
  pictures/<Look>/RM_<Size>_<Material>_<State>.png and ..._m.png    State = Full, Empty, Dirty; 256 px; CutoutComplex
  overlay/<Look>/RM_<Size>_<Material>_Dirt.png                      the dirt alone, grey with alpha, to be tinted
Mask: red = the liquid or the dirt (DrawColor), green = the material (DrawColorTwo), black = painted, never tinted.
The Dirty picture is the Empty picture with the dirt laid on it, so the two never jump. Render rule: `tint`."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
LOOKS = ["Scrapper", "Industrial", "Modern", "Futuristic"]
STATES = ["Full", "Empty", "Dirty"]
PAIRS = ["bottle_metal", "bottle_leather", "bottle_glass", "bucket_metal", "bucket_wood", "bucket_leather", "barrel_metal", "barrel_wood"]
CELL, OUT, TALL = 512, 256, 236
GLASS_TINT = 0.35                              # stone only tints glass; every other material takes its whole colour
GLASS_HUE = np.array([0.90, 0.97, 0.98])
IRON = np.array([0.60, 0.62, 0.65])            # second metal: plain iron, never the material's colour
DIRT_VALUE = {"metal": 0.95, "glass": 0.62, "wood": 0.32, "leather": 0.40}     # lighter than dark steel, darker than wood and leather


def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


# A full bucket may not have open holes: each hole of the painted scrap bucket gets a rivet of the same plate over it.
PLUGS = {"bucket_metal": [((209, 264), (166, 281)), ((209, 264), (200, 306))]}      # (rivet, hole), x and y in a cell


def plug(a, pair):
    yy, xx = np.mgrid[-15:16, -15:16]
    w = 1 - smooth(np.hypot(xx, yy), 10, 15)
    for (sx, sy), (hx, hy) in PLUGS.get(pair, []):
        for r in range(3):
            src = a[r * CELL + sy - 15:r * CELL + sy + 16, sx - 15:sx + 16, :3].copy()
            dst = a[r * CELL + hy - 15:r * CELL + hy + 16, hx - 15:hx + 16, :3]
            dst[:] = dst * (1 - w[..., None]) + src * w[..., None]
    return a


def cells(pair):
    a = plug(np.asarray(Image.open(HERE / "paint" / f"{pair}.png").convert("RGBA")).astype(float) / 255, pair)
    alpha = smooth(a[..., 3], 0.35, 0.85)
    kept = Image.fromarray((alpha > 0.5).astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(9))
    alpha = np.where(np.asarray(kept) > 0, alpha, 0)                  # drops specks, keeps every part 3 px thick or more
    out = {}
    for c, look in enumerate(LOOKS):
        for r, st in enumerate(STATES):
            box = np.s_[r * CELL:(r + 1) * CELL, c * CELL:(c + 1) * CELL]
            out[look, st] = np.dstack([a[box][..., :3], alpha[box]])
        ref = out[look, "Empty"]
        for st in ("Dirty", "Full"):
            out[look, st] = register(out[look, st], ref)
    return out


def register(img, ref):
    """Whole-pixel shift that lays `img` on `ref`, read from the lower half, which no state changes."""
    half = np.s_[CELL // 2:, :]
    best = min(((np.abs(np.roll(img[..., 3], (dy, dx), (0, 1))[half] - ref[..., 3][half]).sum(), dy, dx)
                for dy in range(-10, 11) for dx in range(-10, 11)))
    return np.roll(img, best[1:], (0, 1))


def unmix(img):
    """Key colours -> (value, liquid share, iron share, paint share)."""
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    v = img[..., :3].max(-1)
    sat = (v - img[..., :3].min(-1)) / np.maximum(v, 0.02)
    red = np.clip((np.minimum(r, b) - g) / np.maximum(v, 0.05) * 1.35, 0, 1)
    red = np.where(np.minimum(r, b) - g > 0.05, red, 0)
    iron = np.where((g - np.maximum(r, b) > 0.05), np.clip((g - np.maximum(r, b)) / np.maximum(v, 0.05) * 1.6, 0, 1), 0)
    iron = np.where((g > np.maximum(r, b) + 0.01) & (b < 0.75 * g) & (sat > 0.14), np.maximum(iron, smooth(sat, 0.14, 0.32)), iron)
    paint = smooth(sat, 0.14, 0.32) * (red < 0.12) * (iron < 0.12)
    return v, red, iron, paint


def gauge(full):
    """The glass of a barrel's gauge: everything inside its iron frame, grown from the liquid of the Full picture."""
    _, red, iron, _ = unmix(full)
    seed, wall = red > 0.5, iron > 0.12
    tall = seed.sum(0)
    xs = np.where(tall > tall.max() * 0.5)[0]                         # the gauge's columns, never a pinkish seam of paint
    l, r = xs.min(), xs.max()
    seed = seed & (np.arange(CELL) >= l) & (np.arange(CELL) <= r)
    ys = np.where(seed.sum(1) > (r - l) * 0.5)[0]
    t, b = ys.min(), ys.max()
    room = np.zeros_like(seed); room[t - (b - t) // 3:b + 8, l - 7:r + 8] = True
    room &= ~wall
    grown = seed & room
    while True:
        im = np.asarray(Image.fromarray(grown.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
        new = (im & room) | grown
        if new.sum() == grown.sum():
            return grown
        grown = new


def surface(red):
    """Light on the open liquid of a bucket: (shade 0..1, gloss 0..1), so black tar still reads as a wet surface."""
    ys, xs = np.where(red > 0.5)
    u = (np.arange(CELL) - (xs.min() + xs.max()) / 2) / (xs.max() - xs.min()) * 2
    w = (np.arange(CELL) - (ys.min() + ys.max()) / 2) / (ys.max() - ys.min()) * 2
    u, w = np.meshgrid(u, w)
    shade = 0.70 + 0.30 * smooth(w, -1.0, -0.35)                       # the rim's shadow on the far side
    ring = np.exp(-((np.hypot(u / 0.80, w / 0.72) - 1) / 0.055) ** 2) * smooth(-u - 0.35 * w, 0.05, 0.75)
    spot = np.exp(-(((u - 0.30) / 0.24) ** 2 + ((w - 0.28) / 0.07) ** 2)) * 0.8
    return shade, np.clip(ring + spot, 0, 1) * 0.55


def white(empty):
    """The value of the material's lit parts, read from the Empty picture and used for every state, so no state is brighter."""
    v, red, iron, paint = unmix(empty)
    return np.percentile(v[(empty[..., 3] > 0.5) & (red < 0.05) & (iron < 0.05) & (paint < 0.05)], 88)


def finish(img, material, top, glass=None, open_top=False, polished=0):
    v, red, iron, paint = unmix(img)
    grey = np.clip(v / top, 0, 1.12) ** (1.15 if material in ("wood", "leather") else 1.0)
    lo, hi, most = (0.80, 1.10, polished) if polished else (0.90, 1.25, 0.45)
    shine = most * smooth(v / top, lo, hi) if material in ("metal", "glass") else 0 * v     # reflections keep their white
    mat = np.clip(1 - red - iron - paint, 0, 1)
    neutral = np.clip(grey * 0.94, 0, 1)[..., None] * (GLASS_HUE if material == "glass" else np.ones(3))
    if glass is not None:                                             # the gauge is clean glass in every material
        dull = glass * (red < 0.05) * (iron < 0.05)
        pane = np.clip(0.10 + 0.55 * (v / np.percentile(v[dull > 0], 90)) ** 1.6, 0, 0.95)
        neutral = np.where(dull[..., None] > 0, pane[..., None] * GLASS_HUE, neutral)
        glass = dull
    if (red > 0.6).any():
        liquid = np.clip(v / np.percentile(v[red > 0.6], 60) * 0.92, 0, 1)
    else:
        liquid = v
    if open_top and (red > 0.6).any():
        shade, gloss = surface(red)
        liquid, red_mask = np.clip(liquid * shade * (1 - gloss) + gloss, 0, 1), red * (1 - gloss)
    else:
        red_mask = red
    rgb = (mat[..., None] * neutral + red[..., None] * liquid[..., None]
           + iron[..., None] * np.clip(v * 1.15, 0, 1)[..., None] * IRON + paint[..., None] * img[..., :3])
    green = mat * (GLASS_TINT if material == "glass" else 1.0) * (1 - shine)
    if glass is not None:
        green = green * (1 - glass)
    return rgb, red_mask, green, img[..., 3]


def shrink(plane, alpha, box):
    """Premultiplied area downscale of the crop `box` (left, top, side) to the game's canvas."""
    l, t, s = box
    im = Image.fromarray((plane * alpha).astype(np.float32), "F")
    return np.asarray(im.resize((OUT, OUT), Image.BOX if s % OUT == 0 else Image.HAMMING, box=(l, t, l + s, t + s)))


def noise(seed, grain):
    r = np.random.default_rng(seed).random((CELL // grain + 1, CELL // grain + 1)).astype(np.float32)
    return np.asarray(Image.fromarray(r, "F").resize((CELL, CELL), Image.BICUBIC))


def thicken(dirt, val, full, glass, size, material, seed):
    """The painter's dirt is too thin at playing size. Broaden every stain with a ragged edge, never across the edge of a gauge,
    and cover a bucket's floor, which is the near half of where the liquid's surface stood."""
    reach = 7 if material == "leather" or size == "bucket" else 5
    grown = np.asarray(Image.fromarray((dirt * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(reach))
                       .filter(ImageFilter.GaussianBlur(1.6))) / 255.0
    more = smooth(grown * (0.55 + 0.9 * noise(seed, 9)), 0.42, 0.62)
    if glass is not None:
        inside = glass > 0
        near = lambda part: np.asarray(Image.fromarray((dirt * part * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(reach))) > 0
        ys = np.where(inside.sum(1) > 4)[0]
        up = (ys.max() - np.arange(CELL)[:, None]) / (ys.max() - ys.min())       # 0 at the foot of the gauge, 1 at its top
        film = 0.55 * smooth(noise(seed + 3, 14) - up * 1.1, 0.0, 0.35)             # a brown film that thins out upwards
        sludge = smooth(0.15 + 0.10 * noise(seed + 1, 12) - up, 0.0, 0.03)
        more = np.where(inside, np.maximum(film, sludge), more * near(~inside))
        dirt = np.where(inside, 0, dirt)                                   # a painted streak here reads as cracked glass
    if size == "bucket":
        _, red, _, _ = unmix(full)
        ys, xs = np.where(red > 0.5)
        w = (np.arange(CELL)[:, None] - ys.min()) / (ys.max() - ys.min())
        more = np.maximum(more, smooth(w + 0.30 * (noise(seed + 1, 22) - 0.5), 0.60, 0.68) * (red > 0.5))
    fresh = more > dirt + 0.05
    tone = np.full_like(val, np.median(val[dirt > 0.5]))
    if glass is not None:
        tone = np.where(glass > 0, 0.85, tone)
    return np.maximum(dirt, more), np.where(fresh, tone * (0.80 + 0.40 * noise(seed + 2, 6)), val)


def write(path, rgb, red, green, alpha, box):
    a = shrink(np.ones_like(alpha), alpha, box)
    un = lambda p: np.where(a > 0.004, shrink(p, alpha, box) / np.maximum(a, 0.004), 0)
    a = np.where(a < 0.13, 0, np.clip(a, 0, 1))
    col = np.dstack([un(rgb[..., i]) for i in range(3)] + [a])
    mask = np.dstack([un(red), un(green), 0 * a, np.ones_like(a)])
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(col, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path, optimize=True)
    Image.fromarray((np.clip(mask, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path.with_name(path.stem + "_m.png"), optimize=True)


def tint(png, one, two):
    """What CutoutComplex shows: DrawColor `one` by mask red, DrawColorTwo `two` by mask green (0..1 colours)."""
    c = np.asarray(Image.open(png).convert("RGBA")).astype(float) / 255
    m = np.asarray(Image.open(Path(png).with_name(Path(png).stem + "_m.png")).convert("RGB")).astype(float) / 255
    r, g = m[..., :1], m[..., 1:2]
    rgb = c[..., :3] * (np.clip(1 - r - g, 0, 1) + r * np.array(one) + g * np.array(two))
    return Image.fromarray((np.clip(np.dstack([rgb, c[..., 3]]), 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def cut(pair):
    size, material = pair.split("_")
    got = cells(pair)
    for look in LOOKS:
        full, empty, dirty = (got[look, s] for s in STATES)
        ys, xs = np.where(full[..., 3] > 0.5)
        side = (ys.max() + 1 - ys.min()) * OUT / TALL
        cx = (xs.min() + xs.max() + 1) / 2
        ey, ex = np.where(empty[..., 3] > 0.5)                      # keep a hanging cap on the canvas
        cx = max(cx, ex.max() + 1 - side * 0.485)
        bottom = ys.max() + 1
        uy, ux = np.where((full[..., 3] > 0) | (empty[..., 3] > 0))
        left, right = ux.min(), ux.max() + 1
        top, foot = uy.min(), uy.max() + 1
        side = max(side, max(right - left, foot - top) * OUT / (OUT - 4))
        margin = side * 2 / OUT
        x = np.clip(cx - side / 2, right + margin - side, left - margin)
        y = np.clip(bottom - side * 246 / OUT, foot + margin - side, top - margin)
        box = (x, y, side)
        pad = CELL // 4
        box = (box[0] + pad, box[1] + pad, side)
        P = lambda p: np.pad(p, [(pad, pad), (pad, pad)] + [(0, 0)] * (p.ndim - 2))
        name = HERE / "pictures" / look / f"RM_{size.title()}_{material.title()}_"
        # dark steel must not read as dark glass or plastic: the smooth designs get white reflections
        polished = 0 if material != "metal" else 0.70 if size == "bottle" and look != "Scrapper" else 0.48 if look == "Futuristic" else 0
        glass = gauge(full) if size == "barrel" else None
        write(Path(f"{name}Full.png"), *map(P, finish(full, material, white(empty), glass, size == "bucket", polished)), box)
        rgb, red, green, alpha = finish(empty, material, white(empty), glass, polished=polished)
        green, red = green + red, 0 * red
        write(Path(f"{name}Empty.png"), *map(P, (rgb, red, green, alpha)), box)
        v, dirt, _, _ = unmix(dirty)
        dirt = np.where(dirt > 0.18, np.clip(dirt * 2.2, 0, 1), 0) * (alpha > 0.5)
        val = np.clip(v / np.median(v[dirt > 0.5]) * DIRT_VALUE[material], 0.2, 1)
        dirt, val = thicken(dirt, val, full, glass, size, material, PAIRS.index(pair) * 10 + LOOKS.index(look))
        dirt = dirt * (alpha > 0.5)
        rgb = rgb * (1 - dirt[..., None]) + (dirt * val)[..., None]
        write(Path(f"{name}Dirty.png"), *map(P, (rgb, dirt, green * (1 - dirt), alpha)), box)
        o = HERE / "overlay" / look / f"RM_{size.title()}_{material.title()}_Dirt.png"
        o.parent.mkdir(parents=True, exist_ok=True)
        da = shrink(np.ones((CELL + 2 * pad,) * 2), P(dirt * alpha), box)
        dv = np.where(da > 0.004, shrink(P(val), P(dirt * alpha), box) / np.maximum(da, 0.004), 0)
        Image.fromarray((np.clip(np.dstack([dv, dv, dv, da]), 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(o, optimize=True)


if __name__ == "__main__":
    for p in sys.argv[1:] or PAIRS:
        cut(p); print("cut", p)
