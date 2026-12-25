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


def repeat_x(a, blend: float = 0.12):
    """The picture made to repeat from left to right: its right end fades into what lies left of its beginning."""
    w = a.shape[1]
    b = max(int(w * blend), 1)
    t = np.linspace(0, 1, b)[None, :, None]
    out = a[:, b:].copy()
    out[:, -b:] = out[:, -b:] * (1 - t) + a[:, :b] * t
    return out


def repeat_both(a):
    return repeat_x(repeat_x(a).swapaxes(0, 1)).swapaxes(0, 1)


def tile_of(a, wide: int, high: int):
    """A material square as one map cell of texture."""
    return rgba(pic(repeat_both(a)).resize((wide, high), Image.LANCZOS))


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
        return v * np.clip(np.minimum(np.arange(n), n - 1 - np.arange(n)) / 30, 0, 1) * 20      # nothing at the tile's ends: neighbours meet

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
        half = rgba(res[0].resize((236, 200), Image.LANCZOS))
        half[..., :3] *= np.array(c, dtype=np.float32) / 255
        page.paste(pic(half), (84, 60))
        page.paste(pic(half[:, ::-1]), (320, 60))
        page.alpha_composite(f)
        res.append(page)
    return res


def floor(a, like, soft: float = 1.0):
    """A floor of 1024 pixels that repeats, at the average brightness of the shipped one (its def's colour was chosen for that)."""
    t = rgba(pic(repeat_both(a)).resize((1024, 1024), Image.LANCZOS))
    m = t[..., :3].mean()
    t[..., :3] = np.clip(like + (t[..., :3] - m) * soft, 0, 1)
    t[..., 3] = 1
    return pic(t).convert("RGB")


def floor_pair(r, parts):
    a = floor(parts[0], r["means"][0])
    return [a, a.transpose(Image.ROTATE_90)]


def floor_soft(r, parts):
    return [floor(parts[0], m, 1.0 if i == 0 else 0.45) for i, m in enumerate(r["means"])]


def panels(r, parts):
    """A hatch cut from the same floor, two cells by three, in a thin metal frame with two corners cut."""
    dg, dn, hg = parts
    res = []
    for src, c in zip((dg, dn, dn, hg), r["colours"]):
        t = rgba(pic(repeat_both(src)).resize((768, 768), Image.LANCZOS))[60:700, 128:554]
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


MAKE = dict(wall=wall, rough=rough, pipes=pipes, door=door, floor_pair=floor_pair, floor_soft=floor_soft, panels=panels, medals=medals, struck=struck, shot_icons=shot_icons)
