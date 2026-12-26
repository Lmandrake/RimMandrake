"""fixture_made.py - the pictures that code puts together from drawn materials: wall and pipe sheets with a tile for each
way of joining, floors, floor hatches, doors with their menu pictures, and button pictures. fixture_redraw.py calls
MAKE[row["make"]](row, parts), where parts is the drawn material pictures (RGBA, 0 to 1), and gets one picture for each
of the row's files.

A joining sheet is 4 by 4 tiles. Tile number = 1 (joins up) + 2 (right) + 4 (down) + 8 (left), counted from the lower left. The
game shows only the middle three quarters of a tile, one map cell; the rim repeats what lies beyond a joined side."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S, PAD = 320, 40            # pixels of a tile, and of the rim that the game cuts off
CELL = S - 2 * PAD
OUT = 36                    # where a side that joins nothing ends: just outside the cell, as the game's own walls do
FACE = 78                   # height of the upright front of a wall
N, E, SOUTH, WEST = 1, 2, 4, 8


def rgba(im: Image.Image):
    return np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0


def pic(a) -> Image.Image:
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def grey(a, mean: float | None = None):
    """Neutral grey; with `mean`, its average brightness moved there (the game multiplies the wall's colour in)."""
    v = a[..., :3] @ np.array((0.299, 0.587, 0.114), dtype=np.float32)
    if mean:
        w = a[..., 3] > 0.5
        v = np.clip(mean + (v - v[w].mean()) * 0.8, 0, 1)
    return np.concatenate([np.repeat(v[..., None], 3, 2), a[..., 3:]], 2)


def period(a, b: int) -> tuple[int, int]:
    """Where to cut a picture so that its pattern goes on across the join: (start, length). The `b` columns at the start look most
    like the `b` columns that follow the length; of cuts that are nearly as good, the longest."""
    w = a.shape[1]
    k = max(w // 256, 1)                    # searched small first, then column by column around the best
    g = (a[..., :3].mean(2) * a[..., 3])[::max(a.shape[0] // 256, 1)]

    def off(s, n, step=1):
        return float(((g[:, s:s + b:step] - g[:, s + n:s + n + b:step]) ** 2).mean())
    cuts = [(off(s, n, k), s, n) for n in range(int(w * 0.7), w - b + 1, k) for s in range(0, w - b - n + 1, 2 * k)]
    least = min(cuts)[0]
    _, s0, n0 = max((c for c in cuts if c[0] <= least * 1.1 + 1e-6), key=lambda c: c[2])
    near = [(off(s, n), s, n) for n in range(max(n0 - k, 1), min(n0 + k, w - b) + 1) for s in range(max(s0 - 2 * k, 0), min(s0 + 2 * k, w - b - n) + 1)]
    return min(near)[1:]


def repeat_x(a, seen: float = 0.12, blend: float = 0.03):
    """The picture made to repeat from left to right: cut to a whole number of its pattern's own periods (judged on a strip of
    `seen` of its width), and joined by a short fade at the place in that strip where its two ends differ least."""
    w = a.shape[1]
    b, f = max(int(w * seen), 2), max(int(w * blend), 1)
    s, n = period(a, b)
    d = ((a[:, s:s + b] - a[:, s + n:s + n + b]) ** 2).mean((0, 2))
    e = s + int(np.convolve(d, np.ones(f), "valid").argmin()) + f       # the column after the fade
    t = np.linspace(0, 1, f)[None, :, None]
    out = a[:, e:e + n].copy()
    out[:, -f:] = out[:, -f:] * (1 - t) + a[:, e - f:e] * t
    return out


def courses(a):
    """Plates laid in courses: cut from one long joint to another, a whole number of courses lower, so no upright joint is cut."""
    v = a[..., :3].mean((1, 2))
    dark = np.convolve(np.pad(v, 40, mode="edge"), np.ones(81) / 81, "valid") - v
    lines = [y for y in range(20, len(v) - 20) if dark[y] == dark[y - 20:y + 21].max() and dark[y] > 0.35 * dark[20:-20].max()]
    if len(lines) < 3:
        raise ValueError(f"no courses to cut between: {len(lines)} joint(s) seen")
    return a[lines[0]:lines[-1]]


def repeat_both(a):
    return repeat_x(repeat_x(a).swapaxes(0, 1)).swapaxes(0, 1)


def scaled(a, w: int, h: int):
    """A repeating picture at another size; its edges are read together with what lies beyond them, so that it still repeats."""
    q = 16
    big = pic(np.pad(a, ((q, q), (q, q), (0, 0)), mode="wrap"))
    return rgba(big.resize((w, h), Image.LANCZOS, box=(q, q, q + a.shape[1], q + a.shape[0])))


def tile_of(a, wide: int, high: int):
    """A material square as one map cell of texture."""
    return scaled(repeat_both(a), wide, high)


def strip_of(a, high: int, cells: int = 1):
    """A drawn band, cut to its own height and made to repeat over `cells` map cells."""
    y = np.nonzero(a[..., 3].mean(1) > 0.5)[0]
    x = np.nonzero(a[..., 3].mean(0) > 0.1)[0]
    if not len(y) or not len(x):
        raise ValueError("the drawn band does not reach across its picture")
    cut = a[y[0]:y[-1] + 1, x[0]:x[-1] + 1].copy()
    m = max(int(cut.shape[0] * 0.02), 1)
    cut = cut[m:-m, m:-m]
    return rgba(pic(repeat_x(cut)).resize((CELL * cells, high), Image.LANCZOS))


def sheet(tile) -> Image.Image:
    page = Image.new("RGBA", (4 * S, 4 * S))
    for i in range(16):
        page.paste(pic(tile(i)), (i % 4 * S, (3 - i // 4) * S))
    return page


def bounds(i: int) -> tuple:
    return 0 if i & WEST else OUT, 0 if i & N else OUT, S if i & E else S - OUT, S if i & SOUTH else S - OUT


def lay(tex, x0, y0, w, h):
    """`tex` repeated over a w by h patch whose corner is at x0, y0 of a tile."""
    ys = (np.arange(y0, y0 + h) - PAD) % tex.shape[0]
    xs = (np.arange(x0, x0 + w) - PAD) % tex.shape[1]
    return tex[np.ix_(ys, xs)]


def wall_tile(top, face):
    def tile(i):
        out = np.zeros((S, S, 4), np.float32)
        x0, y0, x1, y1 = bounds(i)
        yf = y1 if i & SOUTH else y1 - FACE
        out[y0:yf, x0:x1] = lay(top, x0, y0, x1 - x0, yf - y0)
        shade = np.ones((S, S), np.float32)
        ramp = np.linspace(0, 1, 16, dtype=np.float32)
        if not i & SOUTH:
            out[yf:y1, x0:x1] = lay(face, x0, PAD, x1 - x0, FACE)
            shade[yf:y1] *= np.linspace(0.80, 0.58, FACE, dtype=np.float32)[:, None]      # the front turns away from the light above
            shade[yf - 5:yf] *= 1.14                                          # the worn front edge of the top
            shade[yf:yf + 7] *= np.linspace(0.62, 1, 7, dtype=np.float32)[:, None]
        if not i & WEST:
            shade[:, x0:x0 + 16] *= 0.66 + 0.34 * ramp
        if not i & E:
            shade[:, x1 - 16:x1] *= 0.66 + 0.34 * ramp[::-1]
        if not i & N:
            shade[y0:y0 + 16] *= (0.74 + 0.26 * ramp)[:, None]
        out[..., :3] *= shade[..., None]
        return out
    return tile


def cell_icon(page: Image.Image, i: int, colour=None, px: int = 256) -> Image.Image:
    x, y = i % 4 * S, (3 - i // 4) * S
    a = rgba(page.crop((x + PAD - 6, y + PAD - 6, x + S - PAD + 6, y + S - PAD + 6)).resize((px, px), Image.LANCZOS))
    if colour:
        a[..., :3] *= np.array(colour, dtype=np.float32) / 255
    return pic(a)


def wall(r, parts):
    top, face = parts
    page = sheet(wall_tile(tile_of(grey(top, 0.80), CELL, CELL), strip_of(grey(face, 0.92), FACE)))
    return [page] + [cell_icon(page, 0, c) for c in r["colours"]]


def rough(r, parts):
    """Rubble packed in a cell: the same joining, with a broken outline where it joins nothing, and a darker front."""
    mat = parts[0]
    if r["files"][0].endswith("compacted_metal.png"):
        mat = grey(mat, 0.74)
    tex = tile_of(mat, CELL, CELL)
    rng = np.random.default_rng(7)

    def ragged(n):
        v = np.array(Image.fromarray((rng.random(14) * 255).astype(np.uint8)[None]).resize((n, 1), Image.BICUBIC), dtype=np.float32)[0] / 255
        return v * np.clip(np.minimum(np.arange(n) - PAD, n - PAD - 1 - np.arange(n)) / 30, 0, 1) * 20      # nothing at the cell's ends: neighbours meet

    cuts = [[ragged(S) for _ in range(4)] for _ in range(16)]
    yy, xx = np.mgrid[0:S, 0:S]

    def tile(i):
        out = lay(tex, 0, 0, S, S).copy()
        x0, y0, x1, y1 = bounds(i)
        l, t, rt, b = cuts[i]
        d = np.full((S, S), 99.0, np.float32)
        if not i & WEST:
            d = np.minimum(d, xx - x0 - l[:, None])
        if not i & E:
            d = np.minimum(d, x1 - 1 - rt[:, None] - xx)
        if not i & N:
            d = np.minimum(d, yy - y0 - t[None])
        shade = 0.55 + 0.45 * np.clip(d / 14, 0, 1)
        if not i & SOUTH:
            s = y1 - 1 - b[None] - yy
            d = np.minimum(d, s)
            shade = np.where(s < FACE * 0.8, shade * 0.62, shade)
        out[..., :3] *= shade[..., None]
        out[..., 3] *= np.clip(d + 0.5, 0, 1)
        return out
    return [sheet(tile)]


def pipes(r, parts):
    pipe, joint, bar = parts
    wide, hub = 62, 92
    run = strip_of(pipe, wide)
    y = (S - wide) // 2 
    level = np.zeros((S, S, 4), np.float32)
    level[y:y + wide] = lay(run, 0, PAD, S, wide)
    upright = level.swapaxes(0, 1)
    a = joint[..., 3] > 0.3
    ys, xs = np.nonzero(a)
    disc = pic(joint[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).resize((hub, hub), Image.LANCZOS)

    def tile(i):
        out = np.zeros((S, S, 4), np.float32)
        half = S // 2
        for bit, src, cut in ((N, upright, np.s_[:half, :]), (SOUTH, upright, np.s_[half:, :]), (WEST, level, np.s_[:, :half]), (E, level, np.s_[:, half:])):
            if i & bit:
                a = src[cut][..., 3:]
                out[cut] = out[cut] * (1 - a) + src[cut] * a
        im = pic(out)
        if i not in (N | SOUTH, E | WEST):
            im.alpha_composite(disc, ((S - hub) // 2, (S - hub) // 2))
        return rgba(im)
    page = sheet(tile)
    elbow = cell_icon(page, E | SOUTH)
    under = rgba(elbow)
    under[..., 3] *= 0.45
    res = [page, elbow, pic(under)]
    c = bar[..., 3] > 0.3
    ys, xs = np.nonzero(c)
    tool = pic(bar[ys.min():ys.max() + 1, xs.min():xs.max() + 1])
    tool.thumbnail((230, 230), Image.LANCZOS)
    broken = elbow.copy()
    broken.alpha_composite(tool, (13, 13))
    res.append(broken)
    if len(r["files"]) > 4:         # the plan of a pipe before it is built: its own shape in pale light
        a = rgba(page)
        edge = np.asarray(Image.fromarray((a[..., 3] * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9)), dtype=np.float32) / 255
        out = np.ones_like(a)
        out[..., 3] = np.clip(a[..., 3] - edge, 0, 1) * 0.95 + edge * 0.35
        res.append(pic(out))
    return res


def door(r, parts):
    """The sliding leaf, and the menu pictures: the frame with two leaves behind it."""
    leaf, frame = parts
    m = int(leaf.shape[0] * 0.02)
    leaf = grey(leaf[m:-m, m:-m], 0.72)
    leaf[..., 3] = 1
    x = np.linspace(0, 1, leaf.shape[1])
    leaf[..., :3] *= np.interp(x, (0, 0.03, 0.95, 1), (0.85, 1, 1, 0.45))[None, :, None]
    res = [pic(leaf).resize((512, 512), Image.LANCZOS)]
    f = pic(frame).resize((640, 384), Image.LANCZOS)
    for c in r["colours"]:
        page = Image.new("RGBA", (640, 384))
        half = rgba(res[0].resize((264, 252), Image.LANCZOS))
        half[..., :3] *= np.array(c, dtype=np.float32) / 255
        page.paste(pic(half), (56, 84))
        page.paste(pic(half[:, ::-1]), (320, 84))
        page.alpha_composite(f)
        res.append(page)
    return res


def floor(a, like, soft: float = 1.0, plates: bool = False):
    """A floor of 1024 pixels that repeats, at the average brightness of the shipped one (its def's colour was chosen for that)."""
    t = scaled(repeat_x(courses(a)) if plates else repeat_both(a), 1024, 1024)
    for ax in (0, 1):                       # the edge of the tile where the pattern is calm, not along a joint or a row of dots
        step = np.abs(t[..., :3] - np.roll(t[..., :3], 1, ax)).mean((1 - ax, 2))
        t = np.roll(t, -int(np.convolve(np.r_[step[-4:], step, step[:4]], np.ones(9), "valid").argmin()), ax)
    m = t[..., :3].mean()
    t[..., :3] = np.clip(like + (t[..., :3] - m) * soft, 0, 1)
    t[..., 3] = 1
    return pic(t).convert("RGB")


def floor_pair(r, parts):
    a = floor(parts[0], r["means"][0])
    return [a, a.transpose(Image.ROTATE_90)]


def floor_soft(r, parts):
    return [floor(parts[0], m, 1.0 if i == 0 else 0.45, r.get("plates", False)) for i, m in enumerate(r["means"])]


def panels(r, parts):
    """A hatch cut from the same floor, two cells by three, in a thin metal frame with two corners cut."""
    dg, dn, hg = parts
    res = []
    for src, c in zip((dg, dn, dn, hg), r["colours"]):
        t = scaled(repeat_both(src), 768, 768)[60:700, 128:554]
        if c:
            t[..., :3] = grey(t, 0.80)[..., :3] * np.array(c, dtype=np.float32) / 255
        h, w = t.shape[:2]

        def shape(inset):
            m = Image.new("L", (w, h))
            k = 76
            ImageDraw.Draw(m).polygon([(k, inset), (w - inset, inset), (w - inset, h - k), (w - k, h - inset), (inset, h - inset), (inset, k)], fill=255)
            return np.asarray(m, dtype=np.float32) / 255
        outer, inner = shape(0), shape(14)
        rim = np.zeros_like(t)
        rim[..., :3] = np.array((0.30, 0.31, 0.34)) * np.linspace(1.15, 0.8, h)[:, None, None]
        out = t * inner[..., None] + rim * (1 - inner[..., None])
        out[..., 3] = outer
        page = Image.new("RGBA", (768, 768))
        page.paste(pic(out), ((768 - w) // 2, (768 - h) // 2))
        res.append(page.resize((512, 512), Image.LANCZOS))
    return res


RIBBON = ((214, 170, 60), (150, 160, 175), (170, 40, 45), (45, 130, 85), (55, 75, 170))      # the five command ranks, as shipped


def fitted(a, px: int = 256, fill: float = 0.94) -> Image.Image:
    ys, xs = np.nonzero(a[..., 3] > 0.12)
    im = pic(a[ys.min():ys.max() + 1, xs.min():xs.max() + 1])
    k = px * fill / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    page = Image.new("RGBA", (px, px))
    page.paste(im, ((px - im.width) // 2, (px - im.height) // 2))
    return page


def strike(im: Image.Image) -> Image.Image:
    """A red bar across: this is switched off."""
    big = Image.new("RGBA", (im.width * 2,) * 2)
    d = ImageDraw.Draw(big)
    w = big.width
    d.line([(w * 0.12, w * 0.88), (w * 0.88, w * 0.12)], fill=(120, 18, 14, 255), width=round(w * 0.13))
    d.line([(w * 0.13, w * 0.86), (w * 0.86, w * 0.13)], fill=(205, 44, 34, 255), width=round(w * 0.085))
    out = im.copy()
    out.alpha_composite(big.resize(im.size, Image.LANCZOS))
    return out


def medals(r, parts):
    """One medal: the ribbon in the colour of the rank, and a stud for each rank along the left side."""
    base = rgba(fitted(parts[0]))
    pale = (base[..., :3].max(2) - base[..., :3].min(2) < 0.13) & (np.arange(256)[:, None] < 150)
    res = []
    for n, c in enumerate(RIBBON, 1):
        a = base.copy()
        a[pale, :3] = np.clip(a[pale, :3].mean(1, keepdims=True) * 1.25, 0, 1) * np.array(c, dtype=np.float32) / 255 * 1.1
        big = pic(a).resize((512, 512), Image.LANCZOS)
        d = ImageDraw.Draw(big)
        for i in range(n):
            y = 256 + (i - (n - 1) / 2) * 92
            for q, col in ((34, (58, 48, 30, 255)), (29, (214, 196, 150, 255)), (13, (250, 240, 212, 255))):
                o = -7 if q == 13 else 0
                d.ellipse([52 - q + o, y - q + o, 52 + q + o, y + q + o], fill=col)
        res.append(big.resize((128, 128), Image.LANCZOS))
    return res + [strike(pic(base)).resize((128, 128), Image.LANCZOS)]


def struck(r, parts):
    return [strike(fitted(parts[0])).resize((128, 128), Image.LANCZOS)]


def shot_icons(r, parts):
    """Button pictures of the ways to shoot, from the drawn bolts themselves, flying to the right."""
    thin, fat, ring = (pic(p) for p in parts)

    def bolt(im, long, wide, turn=-90, colour=None):
        im = im.crop(im.getchannel("A").getbbox()).resize((wide, long), Image.LANCZOS)
        if colour:
            a = rgba(im)
            a[..., :3] = np.clip(a[..., :3].min(2, keepdims=True) + (1 - a[..., :3].min(2, keepdims=True)) * np.array(colour, dtype=np.float32) / 255, 0, 1)
            im = pic(a)
        return im.rotate(turn, Image.BICUBIC, expand=True)

    def page(*spots):
        p = Image.new("RGBA", (256, 256))
        for im, x, y in spots:
            q = Image.new("RGBA", (256, 256))
            q.paste(im, (round(x - im.width / 2), round(y - im.height / 2)))
            p.alpha_composite(q)
        return p.resize((128, 128), Image.LANCZOS)
    b = bolt(thin, 120, 50)
    big = 190, 130
    return [page((b, 150, 60), (b, 100, 128), (b, 150, 196)), page(*((b, x, y) for y, o in ((52, 0), (128, -14), (204, 0)) for x in (72 + o, 186 + o))),
            page((bolt(thin, 170, 54, -60), 118, 72), (bolt(thin, 170, 54), 140, 128), (bolt(thin, 170, 54, -120), 118, 184)),
            page((bolt(fat, *big), 128, 128)), page((bolt(fat, *big, colour=(40, 235, 50)), 128, 128)), page((ring.crop(ring.getchannel("A").getbbox()).resize((220, 220), Image.LANCZOS), 128, 128))]


def skull_paint(r, parts):
    """Two dark bands painted on a bare skull: from each brow over the crown to the nape, where they meet. Three views, 256 pixels, in
    the frame of the game's own head pictures."""
    k = 4
    rng = np.random.default_rng(3)
    wear = np.asarray(Image.fromarray((rng.random((32, 32)) * 255).astype(np.uint8)).resize((256, 256), Image.BICUBIC), dtype=np.float32) / 255
    left = [(98, 92), (111, 88), (111.5, 112), (110.5, 136), (101.5, 136), (99, 114)]
    nape = [(98, 91), (111, 88), (117, 118), (128, 138), (128, 166), (117, 164), (107, 146), (100, 118)]
    # from the side: along the skull from the brow back to the nape, broader towards the nape
    t = np.linspace(np.radians(-12), np.radians(-205), 60)
    x, y, wide = 126 + 35 * np.cos(t), 131 + 34 * np.sin(t), np.linspace(4.5, 9, 60)
    out, back = [(x + d * wide * np.cos(t), y + d * wide * np.sin(t)) for d in (1, -1)]
    side = [*zip(*out), *list(zip(*back))[::-1]]
    res = []
    for shapes in ([left, [(256 - x, y) for x, y in left]], [side], [nape, [(256 - x, y) for x, y in nape]]):
        m = Image.new("L", (256 * k, 256 * k))
        for q in shapes:
            ImageDraw.Draw(m).polygon([(x * k, y * k) for x, y in q], fill=255)
        a = np.asarray(m.filter(ImageFilter.GaussianBlur(2)).resize((256, 256), Image.LANCZOS), dtype=np.float32) / 255
        rgb = np.ones((256, 256, 3), np.float32) * (0.20, 0.17, 0.23) * (0.9 + 0.25 * wear[..., None])
        res.append(pic(np.concatenate([rgb, (a * (0.80 + 0.15 * wear))[..., None]], 2)))
    return res


# ------------------------------------------------------------------ a drawn side put right to agree with the other sides
def shape(points, wh: tuple[int, int]):
    """A soft-edged outline, 0 to 1."""
    m = Image.new("L", (wh[0] * 4, wh[1] * 4))
    ImageDraw.Draw(m).polygon([(x * 4, y * 4) for x, y in points], fill=255)
    return np.asarray(m.resize(wh, Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255


def over(a, b):
    """`b` laid on `a`; both RGBA, 0 to 1."""
    al = b[..., 3:]
    o = al + a[..., 3:] * (1 - al)
    return np.concatenate([(b[..., :3] * al + a[..., :3] * a[..., 3:] * (1 - al)) / np.maximum(o, 1e-6), o], 2)


def raised_nape(a, back: int, arm: int, top: int, low: int, fold: int, foot: int):
    """A jaw brace from the side, 512 pixels: behind its arm (column `arm`) the plate that was drawn from row `low` down to its fold is
    raised to row `top`, as high as it stands from behind, and its lower rear corner follows the skull."""
    end = arm + 26
    s = np.zeros_like(a)
    s[top:fold, back:end] = rgba(pic(a[low + 1:fold, back:end]).resize((end - back, fold - top), Image.LANCZOS))
    s[fold:foot + 2, back:end] = a[fold:foot + 2, back:end]
    for y in range(top, foot):          # colour for the drawn plate's own rounded corners, mirrored from beside them
        full = np.flatnonzero(s[y, :, 3] > 0.98)
        if len(full) and full[0] > back:
            s[y, back:full[0], :3] = s[y, full[0]:2 * full[0] - back, :3][::-1]
    t = np.linspace(0, np.pi / 2, 16)
    m = shape([(back + 6, top), (back + 1, top + 4), (back, top + 12), *zip(back + 58 - 58 * np.cos(t), foot - 62 + 62 * np.sin(t)),
               (end, foot), (end, low), (arm + 10, top + 6), (arm, top)], (512, 512))
    s[..., 3] = m * np.clip((end - np.arange(512)) / 22, 0, 1)[None]
    s[top:top + 5, :, :3] = np.clip(s[top:top + 5, :, :3] + 0.10, 0, 1)
    keep = a.copy()
    keep[low - 30:, :back + 60, 3] *= m[low - 30:, :back + 60]
    return over(keep, s)


def hanging_tail(a, tail, turn: float, size: float, root: tuple, at: tuple):
    """Hair from the side, 512 pixels: the mound and the ring of `a`, and for its tail the tail of an earlier drawing, turned and grown
    about its `root` and hung at `at`, over the mound and behind the ring."""
    mound = a.copy()
    mound[..., 3] *= shape([(207, 80), (209, 113), (192, 128), (176, 150), (164, 176), (158, 206), (158, 230), (300, 230), (300, 112), (241, 110), (241, 80)], (512, 512))
    mound[:97, :, 3] = 0
    tail = tail.copy()
    tail[..., 3] *= shape([(0, 60), (192, 126), (203, 150), (196, 186), (190, 300), (120, 420), (0, 420)], (512, 512))
    c, s = np.cos(np.radians(turn)) / size, np.sin(np.radians(turn)) / size
    hung = rgba(pic(tail).transform((512, 512), Image.AFFINE, (c, -s, root[0] - c * at[0] + s * at[1], s, c, root[1] - s * at[0] - c * at[1]), Image.BICUBIC))
    ring = mound.copy()
    ring[113:, :, 3] = 0
    return over(over(mound, hung), ring)


MEND = dict(raised_nape=raised_nape, hanging_tail=hanging_tail)
MAKE = dict(skull_paint=skull_paint, wall=wall, rough=rough, pipes=pipes, door=door, floor_pair=floor_pair, floor_soft=floor_soft, panels=panels, medals=medals, struck=struck, shot_icons=shot_icons)
