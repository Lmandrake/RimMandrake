#!/usr/bin/env python3
"""letters.py - a name set along a bow on the planet: where each letter stands, and a picture of it for a person to judge.

The mod draws the names by the same rule (RM_WorldNamesKernel.cs): a name runs along the circle through its three points, the
first letter at the first point and the last at the third, each letter upright on its own place of the bow.
"""
import math


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _unit(v):
    m = math.sqrt(_dot(v, v))
    return (v[0] / m, v[1] / m, v[2] / m)


class Bow(object):
    """The circle on the unit sphere through three points, walked from the first to the third. length is in radians of the sphere."""

    def __init__(self, p0, p1, p2):
        p0, p1, p2 = _unit(p0), _unit(p1), _unit(p2)
        n = _cross(_sub(p1, p0), _sub(p2, p1))
        if _dot(n, n) < 1e-18:                         # two of the points are one: the great circle through the ends
            n = _cross(p0, p2)
            if _dot(n, n) < 1e-18:
                n = _cross(p0, (0.0, 1.0, 0.0)) if abs(p0[1]) < 0.9 else _cross(p0, (1.0, 0.0, 0.0))
        self.n = _unit(n)
        d = _dot(self.n, p0)
        self.c = (self.n[0] * d, self.n[1] * d, self.n[2] * d)
        self.a = _sub(p0, self.c)
        self.radius = math.sqrt(_dot(self.a, self.a))
        self.b = _cross(self.n, self.a)
        e = _sub(p2, self.c)
        sweep = math.atan2(_dot(e, self.b), _dot(e, self.a))
        self.sweep = sweep if sweep > 1e-9 else sweep + 2 * math.pi
        self.length = self.radius * self.sweep

    def at(self, s):
        """(place, along, up) at the way s (radians of the sphere) from the first point: unit vectors."""
        t = s / self.radius
        ca, sa = math.cos(t), math.sin(t)
        p = tuple(self.c[i] + ca * self.a[i] + sa * self.b[i] for i in range(3))
        along = _unit(tuple(-sa * self.a[i] + ca * self.b[i] for i in range(3)))
        return p, along, _cross(along, p)                # a name that runs east has its tops to the north

    def nearest(self, q):
        """The way along the bow (from the first point) of its point nearest to q; under 0 or over length when q lies off an end."""
        e = _sub(q, self.c)
        return math.atan2(_dot(e, self.b), _dot(e, self.a)) * self.radius      # a bow of a name sweeps less than half a turn


OPENS = 2.9                 # a name drawn smaller than its land opens its gaps to this many times the gap of its kind (RM_WorldNamesKernel.Opens)


def smooth(lo, hi, x):
    if hi <= lo:
        return 1.0 if x >= hi else 0.0
    t = max(0.0, min(1.0, (x - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def shown(widths, natural, length, most, look, aim):
    """A name on its line as the game draws it (RM_WorldNamesKernel.Lay): -> (height of a letter, gap between two, start of the first).

    widths: each letter with its own room, in letter heights. natural: the height that the land gives. most: the tallest allowed
    now. look: the way along the line that the eye is nearest to. aim: the gap that this kind of name is set with, in letter heights.
    At its natural height a name fills its line. Drawn at half that height or less, its gaps are the aim, or its own gap where that
    lies between the aim and OPENS times the aim; and it stays near the eye, inside its line.
    """
    own, gaps = sum(widths), max(1, len(widths) - 1)
    if own <= 0.0 or length <= 0.0:
        return 0.0, 0.0, 0.0
    full = min(natural, length / own)
    height = min(full, most)
    wide = (length - own * full) / gaps / full
    small = max(aim, min(wide, aim * OPENS))
    gap = (small + (wide - small) * smooth(0.5, 1.0, height / full)) * height
    gap = min(gap, (length - own * height) / gaps)
    run = own * height + gap * gaps
    mid = max(run / 2, min(length - run / 2, look))
    return height, gap, mid - run / 2


def by_limb(facing, horizon):
    """The strength of a place near the edge of the globe (RM_WorldNamesKernel.ByLimb)."""
    room = 1.0 - horizon
    return smooth(horizon + 0.18 * room, horizon + 0.40 * room, facing)


def by_limb_of_name(bow, widths, height, gap, start, eye, horizon):
    """The strength of a whole name near the edge of the globe: that of its letter nearest to the edge, so that a name is read
    whole or not at all (RM_WorldNamesKernel.ByLimbOfName). All lengths are radians of the sphere; eye is a unit vector."""
    least, at = 1.0, start
    for w in widths:
        p = bow.at(at + w * height / 2.0)[0]
        least = min(least, _dot(p, eye))
        at += w * height + gap
    return by_limb(least, horizon)


def by_mark(away, reach):
    """The strength of a letter that stands this far from a mark of the map (RM_WorldNamesKernel.ByMark)."""
    return smooth(0.7 * reach, reach, away)


def free(bow, widths, height, gap, start, marks, reach):
    """The strength of a name that begins at `start`: that of its letter, or of its gap between two letters, nearest to a mark.
    Lengths in radians, marks unit vectors."""
    least, at = 1.0, start
    steps = [x for w in widths for x in (w * height, gap)][:-1]
    for w in steps:
        p = bow.at(at + w / 2.0)[0]
        for m in marks:
            least = min(least, by_mark(math.sqrt(sum((p[k] - m[k]) ** 2 for k in range(3))), reach))
        at += w
    return least


def clear(bow, widths, height, gap, start, length, marks, reach):
    """A name moved along its line off the marks of the map (RM_WorldNamesKernel.Clear): -> (strength of the whole name, where it begins).
    The nearest place to `start` where no letter touches a mark wins; with no such place the name stands where it is weakest hurt and
    is that weak as a whole, so a name is read whole or not at all."""
    if not marks:
        return 1.0, start
    run = sum(widths) * height + gap * max(0, len(widths) - 1)
    room = max(0.0, length - run)
    step = max(height, room / 16.0)
    most, best = -1.0, start
    for k in range(33):          # 16 steps each way: a step is at least room / 16, so the whole line is searched from any start
        at = start + (1 if k & 1 else -1) * ((k + 1) // 2) * step
        if k > 0 and (at < 0.0 or at > room):
            continue
        s = free(bow, widths, height, gap, at, marks, reach)
        if s > most:
            most, best = s, at
        if s >= 1.0:
            break
    return most, best


def lay(text, widths, height, spread, length):
    """Where each letter of a name begins on a line of `length`, all in one unit. -> ([(letter, start, width)], height used).

    widths: {letter: its width with its own gap, in letter heights}. The name fills the line from end to end: the gaps between
    letters open or close for it. Gaps never close below nothing; then the letters shrink.
    """
    marks = [c for c in text]
    own = sum(widths.get(c, widths.get("?", 0.6)) for c in marks) * height
    gaps = max(1, len(marks) - 1)
    gap = (length - own) / gaps
    if gap < 0.0:
        height *= length / own
        own, gap = length, 0.0
    out, x = [], 0.0
    for c in marks:
        w = widths.get(c, widths.get("?", 0.6)) * height
        out.append((c, x, w))
        x += w + gap
    return out, height


# ---- pictures for a person -------------------------------------------------------------------------------------------------------

class Face(object):
    """A typeface of PIL with the widths of its letters in heights of a capital."""

    def __init__(self, path, weight=None, upper=False, small_caps=False):
        from PIL import ImageFont
        self.path, self.weight, self.upper, self.small_caps = path, weight, upper, small_caps
        self._fonts = {}
        f = self.font(200)
        box = f.getbbox("H")
        self.cap = (box[3] - box[1]) / 200.0
        self.widths = {}
        for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'- ":
            self.widths[c] = f.getlength(c) / 200.0 / self.cap
        self.widths["?"] = 0.6
        self.font_class = ImageFont

    def font(self, px):
        px = max(4, int(round(px)))
        if px not in self._fonts:
            from PIL import ImageFont
            f = ImageFont.truetype(self.path, px)
            if self.weight:
                try:
                    f.set_variation_by_axes([self.weight])
                except Exception:
                    pass
            self._fonts[px] = f
        return self._fonts[px]

    def shown(self, text):
        return text.upper() if self.upper else text


def mask_of(size, face, text, bow_points, height, spread, project, unit, small=0.78):
    """An L picture with the letters of one name: project(v) -> (x, y) or None; unit = radians of the sphere in one tile width."""
    from PIL import Image
    bow = Bow(*bow_points)
    shown = face.shown(text)
    widths = face.widths
    if face.small_caps:                                 # a capital for a capital, a smaller capital for a small letter
        marks = [(c.upper(), 1.0 if (c.isupper() or not c.isalpha()) else small) for c in text]
    else:
        marks = [(c, 1.0) for c in shown]
    own = sum(widths.get(c, 0.6) * k for c, k in marks) * height
    gaps = max(1, len(marks) - 1)
    length = bow.length / unit
    gap = (length - own) / gaps
    if gap < 0:
        height *= length / own
        gap = 0.0
    mask = Image.new("L", size, 0)
    x = 0.0
    for c, k in marks:
        w = widths.get(c, 0.6) * k * height
        if c != " ":
            p, along, up = bow.at((x + w / 2) * unit)
            a = project(p)
            b = project(_unit(tuple(p[i] + along[i] * 0.01 for i in range(3))))
            u = project(_unit(tuple(p[i] + up[i] * 0.01 for i in range(3))))
            if a and b and u:
                px = math.hypot(u[0] - a[0], u[1] - a[1]) / 0.01 * unit * height * k          # the height of a capital on the picture
                ang = math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0]))
                if px >= 3:
                    f = face.font(px / face.cap)
                    box = f.getbbox(c)
                    gw, gh = box[2] + 4, int(px / face.cap * 1.4) + 4
                    g = Image.new("L", (gw, gh), 0)
                    from PIL import ImageDraw
                    asc = f.getmetrics()[0]
                    ImageDraw.Draw(g).text((2, 2), c, font=f, fill=255)
                    # the anchor: the middle of the letter's width on the base line
                    ax, ay = 2 + f.getlength(c) / 2.0, 2 + asc
                    big = Image.new("L", (2 * max(gw, gh) + 8,) * 2, 0)
                    cx = big.size[0] // 2
                    big.paste(g, (int(round(cx - ax)), int(round(cx - ay))))
                    big = big.rotate(ang, resample=Image.BICUBIC)
                    # the base line lies half a capital under the place of the letter
                    ox = a[0] + math.sin(math.radians(ang)) * px / 2
                    oy = a[1] + math.cos(math.radians(ang)) * px / 2
                    at = (int(round(ox - cx)), int(round(oy - cx)))
                    part = Image.new("L", size, 0)
                    part.paste(big, at)
                    from PIL import ImageChops
                    mask = ImageChops.lighter(mask, part)
        x += w + gap
    return mask


def ink(picture, mask, colour, strength=1.0, mode="normal", halo=None, halo_px=0, halo_strength=0.0):
    """Lay a mask of letters on an RGB picture. mode: normal, multiply (ink soaks in), screen (light soaks in)."""
    import numpy as np
    from PIL import Image, ImageFilter
    bg = np.asarray(picture.convert("RGB")).astype(np.float32) / 255.0
    if halo is not None and halo_px > 0:
        h = np.asarray(mask.filter(ImageFilter.GaussianBlur(halo_px))).astype(np.float32) / 255.0
        h = np.clip(h * 1.8, 0, 1)[..., None] * halo_strength
        bg = bg * (1 - h) + np.array(halo, dtype=np.float32) / 255.0 * h
    a = (np.asarray(mask).astype(np.float32) / 255.0 * strength)[..., None]
    col = np.array(colour, dtype=np.float32) / 255.0
    if mode == "multiply":
        top = bg * col
    elif mode == "screen":
        top = 1 - (1 - bg) * (1 - col)
    else:
        top = np.broadcast_to(col, bg.shape)
    out = bg * (1 - a) + top * a
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype("uint8"))
