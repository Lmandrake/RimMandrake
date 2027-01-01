#!/usr/bin/env python3
"""gen_skin.py: paints the pictures that the one home of the skin (../Textures/Skin/skin.xml) names.

    python3 gen_skin.py                  write every picture into ../Textures/UI/RUT_Skin/ (and Glow/), and the four
                                         that the RimThemes theme shares into the theme's folder
    python3 gen_skin.py --preview OUT    write one sheet of all pictures to OUT, and nothing into Textures/

The look is C, the old scope. The materials (housing, glass, wires, screw, key) were painted by Codex; they are the files
of old_scope/ beside this script. Every line, light and letter is drawn here, and every colour comes from the home:
this file names none. Each picture with a light is written twice: with no glow, and with the glow at full strength
(Glow/<name>.png). The mod mixes the two by its Mod Setting.
Deterministic: the same materials and the same home give the same bytes.
"""
import argparse
import os
import pathlib
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.dirname(HERE)
sys.path.insert(0, MOD)
sys.path.insert(0, next(str(p / 'RimMandrake' / 'Utils' / 'art') for p in pathlib.Path(__file__).resolve().parents if p.name == 'src'))
import skin_home  # noqa: E402

MATERIALS = os.path.join(HERE, "old_scope")
THEME_TEX = os.path.join(MOD, "RimThemes", "Utinni Shell", "Textures")
OUT = os.path.join(MOD, "Textures", "UI", "RUT_Skin")
S = 8  # supersampling of each drawn picture
HOME = skin_home.read(MOD)


def col(name, a=None):
    c = HOME["colours"][name]
    return tuple(int(v) for v in c[:3]) + (a if a is not None else int(c[3]) if len(c) == 4 else 255,)


def mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a[:3], b[:3])) + (255,)


def material(name, mode="RGB"):
    return Image.open(os.path.join(MATERIALS, name)).convert(mode)


class Pic:
    """A picture of w x h pixels, drawn S times larger. Lengths are pixels of the picture."""

    def __init__(self, w, h, g):
        self.w, self.h, self.g = w, h, g
        self.im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))

    def mask(self, draw):
        m = Image.new("L", self.im.size, 0)
        draw(ImageDraw.Draw(m))
        return m

    def box(self, x0, y0, x1, y1, r):
        return self.mask(lambda d: d.rounded_rectangle((x0 * S, y0 * S, x1 * S - 1, y1 * S - 1), r * S, fill=255))

    def ring(self, x0, y0, x1, y1, r, width):
        return ImageChops.subtract(self.box(x0, y0, x1, y1, r),
                                   self.box(x0 + width, y0 + width, x1 - width, y1 - width, max(0, r - width)))

    def put(self, mask, colour, a=1.0):
        """`colour`: a colour, or a picture of the full size."""
        layer = colour.convert("RGBA") if isinstance(colour, Image.Image) else Image.new("RGBA", self.im.size, colour[:3] + (255,))
        k = a * (colour[3] / 255.0 if not isinstance(colour, Image.Image) else 1.0)
        alpha = mask.point(lambda v: int(round(v * k)))
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), alpha))
        self.im = Image.alpha_composite(self.im, layer)

    def light(self, mask, colour, radius, a, clip=None):
        """A halo around `mask`; it is there only in the picture with the glow."""
        if not self.g:
            return
        halo = mask.filter(ImageFilter.GaussianBlur(radius * S)).point(lambda v: min(255, int(v * a)))
        self.put(ImageChops.multiply(halo, clip) if clip is not None else halo, colour)

    def grade(self, top, bottom):
        ramp = Image.linear_gradient("L").resize(self.im.size)
        return Image.composite(Image.new("RGB", self.im.size, bottom[:3]), Image.new("RGB", self.im.size, top[:3]), ramp)

    def texture(self, im, px):
        """`im` scaled so that it is `px` pixels of this picture wide, repeated over it."""
        side = max(1, int(px * S))
        tile = im.resize((side, side), Image.LANCZOS)
        out = Image.new("RGB", self.im.size)
        for y in range(0, out.height, side):
            for x in range(0, out.width, side):
                out.paste(tile, (x, y))
        return out

    def done(self):
        # premultiplied, so that a clear edge takes no dark rim
        a = np.asarray(self.im, dtype=np.float32) / 255.0
        a[..., :3] *= a[..., 3:4]
        a = a.reshape(self.h, S, self.w, S, 4).mean(axis=(1, 3))
        al = a[..., 3:4]
        rgb = np.where(al > 0, a[..., :3] / np.maximum(al, 1e-6), 0)
        return Image.fromarray((np.concatenate([rgb, al], -1) * 255 + 0.5).clip(0, 255).astype(np.uint8), "RGBA")


# --------------------------------------------------------------------------------------------- keys, tabs, lamps
def key(g, line, wash, glow_a, lit=False, r=7, edge=True, w=1.5):
    """A 64 px 9-slice key: black glass with a line of light, or a key lit from inside."""
    p = Pic(64, 64, g)
    body = p.box(0, 0, 64, 64, r + 1)
    p.put(body, (0, 0, 0, 255) if edge else col("face"))
    inner = p.box(1, 1, 63, 63, r)
    if lit:
        p.put(inner, p.grade(col("litTop"), col("litBottom")))
        rim = p.ring(1, 1, 63, 63, r, 1.25)
        p.put(rim, mix(col("litTop"), col("ink"), .45), .8)
        return p.done()
    p.put(inner, col("face"))
    p.put(inner, p.texture(material("key.png"), 64), .12)
    p.put(inner, col("accent"), wash)
    ring = p.ring(1.25, 1.25, 62.75, 62.75, r, w)
    p.light(ring, col("accent") if w > 1.2 or line != BAD_LINE else col("alarm"), 3.2, glow_a, inner)
    p.put(ring, line)
    return p.done()


BAD_LINE = mix(col("alarm"), col("bad"), .6)


def button(g):
    return key(g, mix(col("line"), col("accent"), .85), .02, 1.9, w=1.1)


def button_over(g):
    return key(g, col("accent"), .17, 1.9)


def button_click(g):
    return key(g, col("litTop"), .34, 2.4)


def button_lit(g):
    return key(g, None, 0, 0, lit=True)


def button_quiet(g):
    return key(g, mix(col("lineDim"), col("line"), .8), .0, .9, r=3)


def button_quiet_lit(g):
    return key(g, None, 0, 0, lit=True, r=4)


def tab(g, lit=None):
    """64 x 32. The game stretches the middle pixels and takes one pixel of the lower edge as the line under a closed tab."""
    p = Pic(64, 32, g)
    tall = lambda i, r: p.box(i, i, 64 - i, 64, r)   # noqa: E731
    inner = tall(1, 8)
    p.put(tall(0, 9), (0, 0, 0, 255))
    if lit == "full":
        p.put(inner, p.grade(col("litTop"), col("litBottom")))
        return p.done()
    p.put(inner, col("face"))
    p.put(inner, col("accent"), .30 if lit == "over" else .02)
    ring = ImageChops.subtract(tall(1.25, 8), tall(2.5, 6.75))
    line = col("accent") if lit else col("line")
    p.light(ring, col("accent"), 3, 1.8 if lit else .7, inner)
    p.put(ring, line)
    if not lit:
        p.put(p.mask(lambda d: d.rectangle((0, 31 * S, 64 * S, 32 * S), fill=255)), col("line"))
    return p.done()


def check_box(g, state):
    """48 px for a box of 24: a lit lamp with a dark tick is on, a dark empty box is off, a bar is partial."""
    p = Pic(48, 48, g)
    out, face = p.box(7, 7, 41, 41, 7), p.box(10, 10, 38, 38, 4.5)
    if state != "off":
        p.light(out, col("accent"), 3.2, .9)
    p.put(p.box(5.5, 5.5, 42.5, 42.5, 8), (0, 0, 0, 255), .85)
    p.put(out, col("litTop") if state == "on" else col("accent") if state == "partial" else mix(col("line"), col("quiet"), .5))
    p.put(face, p.grade(col("litTop"), col("litBottom")) if state == "on" else col("barBack"))
    if state == "on":
        tick = p.mask(lambda d: d.line([(16 * S, 24.5 * S), (22 * S, 31 * S), (33 * S, 17 * S)], fill=255, width=int(4.6 * S), joint="curve"))
        p.put(tick, col("inkOnLit"))
    if state == "partial":
        p.put(p.box(15, 21, 33, 27, 2), col("accent"))
    return p.done()


def radio(g, on):
    p = Pic(48, 48, g)
    disc = lambda r: p.mask(lambda d: d.ellipse(((24 - r) * S, (24 - r) * S, (24 + r) * S, (24 + r) * S), fill=255))   # noqa: E731
    if on:
        p.light(disc(16), col("accent"), 3.2, .9)
    p.put(disc(18), (0, 0, 0, 255), .85)
    p.put(disc(16), col("litTop") if on else mix(col("line"), col("quiet"), .5))
    p.put(disc(13), col("barBack"))
    if on:
        p.put(disc(9), p.grade(col("litTop"), col("litBottom")))
    return p.done()


def lamp(g, kind):
    """A state light of a bill, 48 px for 24: pale is well, amber is under work, red is stopped, dark is done."""
    p = Pic(48, 48, g)
    disc = lambda r: p.mask(lambda d: d.ellipse(((24 - r) * S, (24 - r) * S, (24 + r) * S, (24 + r) * S), fill=255))   # noqa: E731
    top, bottom = {"pale": (col("ink"), mix(col("ink"), col("heading"), .55)), "lit": (col("litTop"), col("litBottom")),
                   "bad": (mix(col("alarm"), col("bad"), .5), col("alarm")), "off": (col("lineDim"), col("barBack"))}[kind]
    if kind != "off":
        p.light(disc(15), {"pale": col("heading"), "lit": col("accent"), "bad": col("alarm")}[kind], 3.4, .9)
    p.put(disc(17.5), (0, 0, 0, 255), .85)
    p.put(disc(15.5), mix(bottom, (0, 0, 0), .25) if kind != "off" else col("line"))
    p.put(disc(13.5), p.grade(top, bottom))
    return p.done()


def button_bad(g):
    return key(g, BAD_LINE, .0, 1.1, w=1.1)


def slider_rail(g):
    # The game tints this picture with `quiet` and draws it 8 px high. At that height DrawAtlas shows only the upper and the
    # lower quarter of the picture, one picture pixel to half a pixel, and never its middle: the rail's lines lie in them.
    p = Pic(32, 32, g)
    p.put(p.box(0, 2, 32, 30, 5), (255, 255, 255, 255), .8)
    p.put(p.box(2.5, 4.5, 29.5, 27.5, 3), (38, 38, 38, 255))
    return p.done()


def slider_handle(g):
    p = Pic(48, 48, g)
    disc = lambda r: p.mask(lambda d: d.ellipse(((24 - r) * S, (24 - r) * S, (24 + r) * S, (24 + r) * S), fill=255))   # noqa: E731
    p.light(disc(18), col("accent"), 4, .9)
    p.put(disc(22.5), (0, 0, 0, 255), .9)
    p.put(disc(21), col("accent"))
    p.put(disc(16.5), col("ink"))
    return p.done()


def range_handle(g):
    """32 px for 16: the left end of a range (the game mirrors it for the right end); its tip stands on the value."""
    p = Pic(32, 32, g)
    tip = lambda i: p.mask(lambda d: d.polygon([((12 + i) * S, (5 + i * 1.3) * S), ((31 - i * 1.6) * S, 16 * S), ((12 + i) * S, (27 - i * 1.3) * S)], fill=255))   # noqa: E731
    p.light(tip(0), col("accent"), 2.2, .7)
    p.put(tip(0), (0, 0, 0, 255), .9)
    p.put(tip(1.6), col("accent"))
    return p.done()


def scroll(g, thumb):
    p = Pic(16, 16, g)
    if thumb:
        p.put(p.box(3, 0, 13, 16, 4), mix(col("line"), col("accent"), .55))
        p.put(p.box(4.5, 1.5, 11.5, 14.5, 3), mix(col("line"), col("accent"), .25))
    else:
        p.put(p.box(2, 0, 14, 16, 5), col("lineDim"), .9)
        p.put(p.box(3, 1, 13, 15, 4), col("barBack"))
    return p.done()


def text_field(g):
    p = Pic(32, 32, g)
    p.put(p.box(0, 0, 32, 32, 5), col("line"))
    p.put(p.box(1.25, 1.25, 30.75, 30.75, 4), col("barBack"))
    return p.done()


def menu_row_frame(g):
    p = Pic(64, 64, g)
    p.put(p.ring(0, 0, 64, 64, 0, 1), col("lineDim"))
    return p.done()


def tooltip(g):
    p = Pic(64, 64, g)
    p.put(p.box(0, 0, 64, 64, 6), (0, 0, 0, 255))
    inner = p.box(1, 1, 63, 63, 5)
    p.put(inner, col("face"))
    ring = p.ring(1, 1, 63, 63, 5, 1.25)
    p.light(ring, col("accent"), 2.5, .8, inner)
    p.put(ring, mix(col("line"), col("accent"), .3))
    return p.done()


def pane(g):
    p = Pic(64, 64, g)
    inner = p.box(0, 0, 64, 64, 7)
    p.put(inner, col("plate"))
    ring = p.ring(0, 0, 64, 64, 7, 1.25)
    p.light(ring, col("accent"), 3.5, .8, inner)
    p.put(ring, col("line"))
    return p.done()


def housed(g, side, band, r, line_w, strength):
    """A square of glass in a piece of the housing: the command key and the portrait."""
    p = Pic(side, side, g)
    p.put(p.box(0, 0, side, side, r), (0, 0, 0, 255))
    metal = p.box(1.5, 1.5, side - 1.5, side - 1.5, r - 1)
    p.put(metal, p.texture(material("housing.jpg"), 190))
    p.put(p.ring(1.5, 1.5, side - 1.5, side - 1.5, r - 1, 1.5), (255, 255, 255, 255), .16)
    b = band
    p.put(p.box(b - 2, b - 2, side - b + 2, side - b + 2, r - b * .45 + 1), (0, 0, 0, 255), .92)
    glass = p.box(b, b, side - b, side - b, r - b * .45)
    p.put(glass, col("face"))
    p.put(glass, col("accent"), .05)
    ring = p.ring(b + 1, b + 1, side - b - 1, side - b - 1, r - b * .45 - 1, line_w)
    p.light(ring, col("accent"), side / 24.0, strength, glass)
    p.put(ring, mix(col("line"), col("accent"), .35))
    return p.done()


def close_x(g):
    """36 px for 18: a small key set in the housing, with a bright X."""
    p = Pic(36, 36, g)
    p.put(p.box(0, 0, 36, 36, 8), (0, 0, 0, 255), .95)
    inner = p.box(1.5, 1.5, 34.5, 34.5, 7)
    p.put(inner, col("face"))
    ring = p.ring(1.5, 1.5, 34.5, 34.5, 7, 2)
    x = p.mask(lambda d: [d.line([(a * S, 11 * S), (b * S, 25 * S)], fill=255, width=int(4.4 * S)) for a, b in ((11, 25), (25, 11))])
    p.light(x, col("accent"), 3, 1.2, inner)
    p.put(ring, mix(col("line"), col("accent"), .5))
    p.put(x, col("litTop"))
    return p.done()


def speed(g, kind):
    """64 x 48 for 32 x 24."""
    p = Pic(64, 48, g)
    p.put(p.box(1, 1, 63, 47, 9), (0, 0, 0, 255), .9)
    inner = p.box(3, 3, 61, 45, 7)
    p.put(inner, col("face"))
    ring = p.ring(3, 3, 61, 45, 7, 2)

    def sign(d):
        if kind == 0:
            for x in (23, 35):
                d.rectangle((x * S, 14 * S, (x + 6) * S, 34 * S), fill=255)
        else:
            w = {1: 18, 2: 14, 3: 12}[kind]
            x0 = 32 - w * kind / 2.0
            for i in range(kind):
                d.polygon([((x0 + i * w) * S, 14 * S), ((x0 + (i + 1) * w) * S, 24 * S), ((x0 + i * w) * S, 34 * S)], fill=255)
    m = p.mask(sign)
    p.light(m, col("accent"), 3.5, 1.0, inner)
    p.put(ring, col("line"))
    p.put(m, col("link"))
    return p.done()


def sign(g, kind):
    """Small signs that the game paints in lemon yellow: the order of a bill, more, less, pause."""
    p = Pic(64, 64, g)
    shapes = {
        "up": lambda d: d.polygon([(8 * S, 46 * S), (32 * S, 18 * S), (56 * S, 46 * S)], fill=255),
        "down": lambda d: d.polygon([(8 * S, 18 * S), (32 * S, 46 * S), (56 * S, 18 * S)], fill=255),
        "minus": lambda d: d.rounded_rectangle((8 * S, 27 * S, 56 * S, 37 * S), 3 * S, fill=255),
        "plus": lambda d: [d.rounded_rectangle((8 * S, 27 * S, 56 * S, 37 * S), 3 * S, fill=255), d.rounded_rectangle((27 * S, 8 * S, 37 * S, 56 * S), 3 * S, fill=255)],
        "cross": lambda d: [d.line([(a * S, 16 * S), (b * S, 48 * S)], fill=255, width=int(5.5 * S)) for a, b in ((16, 48), (48, 16))],
        "copy": lambda d: [d.rounded_rectangle((20 * S, 6 * S, 54 * S, 44 * S), 5 * S, outline=255, width=5 * S),
                           d.rounded_rectangle((9 * S, 19 * S, 43 * S, 58 * S), 5 * S, fill=255)],
        "paste": lambda d: [d.rounded_rectangle((10 * S, 11 * S, 54 * S, 58 * S), 6 * S, outline=255, width=5 * S),
                            d.rounded_rectangle((22 * S, 5 * S, 42 * S, 18 * S), 4 * S, fill=255)]
        + [d.rectangle((20 * S, y * S, 44 * S, (y + 4) * S), fill=255) for y in (27, 36, 45)],
        "bin": lambda d: [d.rounded_rectangle((8 * S, 12 * S, 56 * S, 19 * S), 3 * S, fill=255), d.rectangle((25 * S, 5 * S, 39 * S, 13 * S), fill=255),
                          d.polygon([(13 * S, 24 * S), (51 * S, 24 * S), (47 * S, 59 * S), (17 * S, 59 * S)], fill=255)]
        + [d.rectangle((x * S, 29 * S, (x + 3.5) * S, 54 * S), fill=0) for x in (22, 30.5, 39)],
        "info": lambda d: [d.ellipse((25 * S, 5 * S, 39 * S, 19 * S), fill=255), d.rectangle((26 * S, 25 * S, 38 * S, 58 * S), fill=255),
                           d.rectangle((19 * S, 25 * S, 38 * S, 32 * S), fill=255), d.rectangle((18 * S, 52 * S, 46 * S, 59 * S), fill=255)],
        "search": lambda d: [d.ellipse((7 * S, 7 * S, 43 * S, 43 * S), outline=255, width=7 * S), d.line((38 * S, 38 * S, 56 * S, 56 * S), fill=255, width=9 * S)],
        "rename": lambda d: [d.polygon([(x * S, y * S) for x, y in ((8, 56), (12, 41), (43, 10), (54, 21), (23, 52))], fill=255), d.line((37 * S, 16 * S, 48 * S, 27 * S), fill=0, width=3 * S)],
        "drop": lambda d: [d.rectangle((26 * S, 6 * S, 38 * S, 30 * S), fill=255), d.polygon([(14 * S, 28 * S), (50 * S, 28 * S), (32 * S, 47 * S)], fill=255),
                           d.rectangle((9 * S, 52 * S, 55 * S, 58 * S), fill=255)],
        "pause": lambda d: [d.rounded_rectangle((x * S, 12 * S, (x + 11) * S, 52 * S), 3 * S, fill=255) for x in (16, 37)],
    }
    m = p.mask(shapes[kind])
    p.light(m, col("accent"), 3.5, .8)
    p.put(m, col("key"))
    return p.done()


def work_box(line, width, wash):
    """A box of the Work tab, 25 in the interface: black glass; its line says how good the colonist is at the work."""
    p = Pic(64, 64, 0)
    body = p.box(3, 3, 61, 61, 6)
    p.put(body, (0, 0, 0, 255))
    p.put(body, col("accent"), wash)
    p.put(p.ring(3, 3, 61, 61, 6, width), line)
    return p.done()


def bar_fill(g):
    """4 x 32, stretched over a bar."""
    at = np.abs((np.arange(32) + .5) / 16 - 1)[:, None] ** 7
    a, b = (np.array(col(n)[:3], dtype=np.float32) for n in ("barCalm", "accent"))
    return Image.fromarray(np.repeat((a + (b - a) * at)[:, None], 4, axis=1).astype(np.uint8), "RGB")


def work_check(g):
    p = Pic(64, 64, g)
    m = p.mask(lambda d: d.line([(11 * S, 28 * S), (23 * S, 41 * S), (46 * S, 13 * S)], fill=255, width=8 * S, joint="curve"))
    p.put(m.filter(ImageFilter.GaussianBlur(2 * S)), (0, 0, 0, 255), .8)
    p.light(m, col("accent"), 3.5, .9)
    p.put(m, col("key"))
    return p.done()


def passion(count):
    """One small flame or two; nearly white, as the game draws the picture at 0.4."""
    p = Pic(64, 64, 0)
    flame = ((0, -26), (7, -12), (13, -4), (14, 8), (9, 20), (0, 25), (-9, 20), (-14, 8), (-11, -3), (-5, -6), (-4, -15))
    m = p.mask(lambda d: [d.polygon([((cx + x * k) * S, (cy + y * k) * S) for x, y in flame], fill=255)
                          for cx, cy, k in (((32, 34, 1.1),) if count == 1 else ((18, 37, .95), (46, 37, .95)))])
    p.put(m.filter(ImageFilter.GaussianBlur(3 * S)).point(lambda v: min(255, v * 2)), (0, 0, 0, 255))
    p.put(m, col("heading"))
    return p.done()


# --------------------------------------------------------------------------------------------- the window
# Lengths in pixels of the interface (two picture pixels each). The housing stands OUTER outside the window's edge; the
# groove, the line and its light lie inside it, and never deeper than Window.Margin (18).
OUTER, CORNER, EDGE, DEPTH = 20, 32, 512, 18
GROOVE, LINE_AT, LINE_W = 2, 7, 1.0
R_OUT, R_HOLE, R_LINE = 14, 11, 8.5
FADE = 12   # the corner's metal fades over this length into the metal of the edge below it, so no joint shows


def whole_frame(g):
    """One window of CORNER + EDGE + CORNER a side in its housing, without its glass; all pieces are cut from it."""
    side = CORNER * 2 + EDGE + OUTER * 2
    k = 2 * 2                                  # two picture pixels, each drawn twice as large
    n = side * k
    t = EDGE * k                               # the metal repeats after EDGE, so an edge that is drawn twice shows no joint
    tile = material("housing.jpg").resize((t, t), Image.LANCZOS)
    im = Image.new("RGB", (n, n))
    for y in range(-CORNER * k, n, t):
        for x in range(-CORNER * k, n, t):
            im.paste(tile, (x, y))
    im = Image.fromarray((np.asarray(im, dtype=np.float32) * (.90, .85, .77)).clip(0, 255).astype(np.uint8)).convert("RGBA")   # old and brown, so that it steps back

    def box(i, r):
        m = Image.new("L", (n, n), 0)
        ImageDraw.Draw(m).rounded_rectangle((i * k, i * k, (side - i) * k - 1, (side - i) * k - 1), r * k, fill=255)
        return m

    def lay(mask, colour, a=1.0):
        layer = Image.new("RGBA", (n, n), colour[:3] + (255,))
        layer.putalpha(mask.point(lambda v: int(v * a)))
        im.alpha_composite(layer)

    def side_of(mask, d):
        """The rim of `mask` that faces the light (d over 0: upper left) or turns away from it (d under 0), made soft."""
        return ImageChops.subtract(mask, ImageChops.offset(mask, int(d * k), int(d * k))).filter(ImageFilter.GaussianBlur(.4 * k))

    ring = lambda i, r, w: ImageChops.subtract(box(i, r), box(i + w, max(0, r - w)))   # noqa: E731
    whole, hole = box(0, R_OUT), box(OUTER - 1, R_HOLE + 1)
    lay(side_of(box(1, R_OUT - 1), 2), (255, 255, 255), .13)        # a cast rim: light above, shade below
    lay(side_of(box(1, R_OUT - 1), -3), (0, 0, 0), .55)
    grain = np.asarray(im.convert("L"), dtype=np.float32)           # blows along both rims: bare metal where the metal stands high
    rims = ImageChops.add(ring(1, R_OUT - 1, 4), ring(OUTER - 5, R_HOLE + 5, 3)).filter(ImageFilter.GaussianBlur(.8 * k))
    chips = Image.fromarray(((grain - np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(6 * k)), dtype=np.float32) - 9) * 14).clip(0, 255).astype(np.uint8))
    lay(ImageChops.multiply(rims, chips), (196, 180, 158), .3)
    lay(ring(0, R_OUT, 1), (0, 0, 0), .85)
    dip = ImageChops.subtract(box(OUTER - 4, R_HOLE + 4), hole).filter(ImageFilter.GaussianBlur(1.2 * k))
    lay(dip, (0, 0, 0), .6)                                         # the metal falls away towards the glass
    lay(side_of(box(OUTER - 2, R_HOLE + 2), -1), (255, 255, 255), .08)
    lay(hole, (0, 0, 0))                                            # the groove between metal and glass
    clear = box(OUTER + GROOVE, R_HOLE - 1)
    line = ring(OUTER + LINE_AT, R_LINE, LINE_W)
    im.putalpha(ImageChops.subtract(whole, clear))
    if g:
        for radius, a in ((1.7, 2), (4.5, 1.5), (9, .8)):
            halo = line.filter(ImageFilter.GaussianBlur(radius * k)).point(lambda v, a=a: min(255, int(v * a)))
            lay(ImageChops.multiply(halo, clear), col("accent"))
    lay(line, mix(col("line"), col("accent"), .75))
    screw = ImageEnhance.Brightness(material("screw.png", "RGBA")).enhance(1.25).resize((8 * k,) * 2, Image.LANCZOS)
    for x in (10.5, side - 10.5):
        for y in (10.5, side - 10.5):
            hollow = Image.new("L", (n, n), 0)
            ImageDraw.Draw(hollow).ellipse([(v + e) * k for e in (-5.3, 5.3) for v in (x, y)], fill=255)
            lay(hollow.filter(ImageFilter.GaussianBlur(.5 * k)), (0, 0, 0), .75)
            im.alpha_composite(screw, (int((x - 4) * k), int((y - 4) * k)))
    return im.resize((side * 2, side * 2), Image.BOX)


_FRAME = {}


def frame(g):
    if g not in _FRAME:
        _FRAME[g] = whole_frame(g)
    return _FRAME[g]


def four_corners(f, at, c):
    """The four squares of side `c` whose outer corner lies `at` pixels inside the picture, as one picture."""
    out = Image.new("RGBA", (c * 2, c * 2))
    for i, x in enumerate((at, f.width - at - c)):
        for j, y in enumerate((at, f.height - at - c)):
            out.paste(f.crop((x, y, x + c, y + c)), (i * c, j * c))
    return out


def two_edges(f, at, d, flat):
    c, e = (OUTER + CORNER) * 2, EDGE * 2
    out = Image.new("RGBA", (e, d * 2) if flat else (d * 2, e))
    for i, p in enumerate((at, (f.height if flat else f.width) - at - d)):
        out.paste(f.crop((c, p, c + e, p + d) if flat else (p, c, p + d, c + e)), (0, i * d) if flat else (i * d, 0))
    return out


def window_corners(g):
    return four_corners(frame(g), OUTER * 2, CORNER * 2)


def window_edge(g, flat):
    return two_edges(frame(g), OUTER * 2, DEPTH * 2, flat)


def housing_corners(g):
    c = (OUTER + CORNER) * 2
    im = four_corners(frame(0), 0, c)
    a = np.asarray(im, dtype=np.float32).copy()
    ramp = np.clip((c - np.arange(c) - .5) / (FADE * 2), 0, 1)
    ramp = np.concatenate([ramp, ramp[::-1]])
    a[..., 3] *= np.minimum(ramp[None, :], ramp[:, None])
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def housing_edge(g, flat):
    return two_edges(frame(0), 0, (OUTER + 2) * 2, flat)


def ruler(g):
    """260 x 10 in the interface: the ticks and the three dashes on the upper line of a wide window."""
    p = Pic(520, 20, g)
    ticks = p.mask(lambda d: [d.rectangle(((i * 10 + 1) * S, (3 if i % 5 else 1) * S, (i * 10 + 2.6) * S, (15 if i % 5 else 17) * S), fill=255) for i in range(41)])
    dashes = p.mask(lambda d: [d.rounded_rectangle((x * S, 5 * S, (x + 18) * S, 12 * S), 2.5 * S, fill=255) for x in (436, 464, 492)])
    p.put(p.box(426, 0, 520, 18, 2), col("face"))
    p.light(dashes, col("accent"), 3, 1.0)
    p.put(ticks, mix(col("line"), col("accent"), .45), .95)
    p.put(dashes, col("accent"))
    return p.done()


def row_chosen(g):
    """The chosen row of a long list: lit at its left end, calm at its right end."""
    a = np.linspace(0, 1, 256)[None, :, None]
    left, right = (np.array(c[:3], dtype=np.float32) for c in (mix(col("plateChosen"), col("accent"), .11), mix(col("plateChosen"), col("face"), .5)))
    return Image.fromarray(np.repeat(left + (right - left) * a, 8, axis=0).clip(0, 255).astype(np.uint8), "RGB")


def scan(g):
    """The lines of the scope: one pale row in three, a picture pixel for each pixel of the interface."""
    a = np.zeros((768, 16, 4), dtype=np.uint8)
    a[..., :3] = col("accent")[:3]
    a[2::3, :, 3] = 11
    return Image.fromarray(a, "RGBA")


def fade(g):
    """A list that goes on below its lower edge: clear above, glass below."""
    a = np.zeros((32, 8, 4), dtype=np.uint8)
    a[..., :3] = col("plate")[:3]
    a[..., 3] = (np.linspace(0, 1, 32)[:, None] ** 1.3 * 255).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


def bar_lip(g):
    """512 x 5 in the interface: the metal above the keys of the bottom bar; repeats sideways."""
    t = material("housing.jpg").resize((1024, 1024), Image.LANCZOS).crop((0, 300, 1024, 310)).convert("RGBA")
    for y, c, a in ((0, 0, .8), (1, 255, .28), (2, 255, .12), (8, 0, .55), (9, 0, .9)):
        t.alpha_composite(Image.new("RGBA", (1024, 1), (c, c, c, int(a * 255))), (0, y))
    return t


def window_thin(g):
    """Inside a window that lays content to its edge: a dark rim and the line, 2 px in all. Its housing stands outside."""
    p = Pic(64, 64, g)
    hole = p.box(1, 1, 63, 63, 2)
    p.put(ImageChops.subtract(p.box(0, 0, 64, 64, 0), hole), (0, 0, 0, 255))
    ring = p.ring(1, 1, 63, 63, 2, 1.75)
    p.light(ring, col("accent"), 2, 1.1, hole)
    p.put(ring, mix(col("line"), col("accent"), .5))
    return p.done()


def window_face(g):
    """The painted glass, pulled to `face` and held so dark that the dimmest text keeps its contrast."""
    a = np.asarray(material("glass.jpg").resize((1024, 1024), Image.LANCZOS), dtype=np.float32)
    lum = a.mean(axis=2)
    low = np.asarray(Image.fromarray(lum.astype(np.uint8)).filter(ImageFilter.GaussianBlur(90)), dtype=np.float32)
    detail = np.clip((lum - low) * .4, -4, 6)[..., None]
    face = np.array(col("face")[:3], dtype=np.float32)
    warm = np.array(col("accent")[:3], dtype=np.float32) / 255.0
    return Image.fromarray(np.clip(face + detail * (.7 + .3 * warm) + np.random.default_rng(7).uniform(-.9, .9, detail.shape), 0, 255).astype(np.uint8), "RGB")


def window_shade(g):
    n = 256
    y, x = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    d = np.clip((np.maximum(np.abs(x), np.abs(y)) ** 4 + (x * x + y * y) / 2) / 2, 0, 1)
    out = np.zeros((n, n, 4), dtype=np.uint8)
    out[..., 3] = (d * 120).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def wires(g, wide=140):
    """In the interface at one picture pixel each, with the shadow that the wires throw on what lies behind: the engine thins a
    picture that it draws at half its size, and a thin wire then loses its colour."""
    im = material("wires.png", "RGBA")
    im = im.resize((wide * 2, 2 * round(wide * im.height / im.width)), Image.LANCZOS)
    shade = Image.new("RGBA", im.size, (0, 0, 0, 0))
    shade.putalpha(im.getchannel("A").transform(im.size, Image.AFFINE, (1, 0, -2, 0, 1, -6)).filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(v * .6)))
    return Image.alpha_composite(shade, im).reduce(2)


# The name of the game in single strokes, on a grid of 4 wide and 6 high.
LETTERS = {
    "R": [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)], [(2, 3), (4, 6)]],
    "I": [[(0, 0), (0, 6)]],
    "M": [[(0, 6), (0, 0), (2, 2.6), (4, 0), (4, 6)]],
    "W": [[(0, 0), (0, 6), (2, 3.4), (4, 6), (4, 0)]],
    "O": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)]],
    "L": [[(0, 0), (0, 6), (3.6, 6)]],
    "D": [[(0, 0), (2.6, 0), (4, 1.4), (4, 4.6), (2.6, 6), (0, 6), (0, 0)]],
}


def title(g):
    """1032 x 146, the size that the game gives its own title; drawn at half size."""
    p = Pic(1032, 146, g)
    u, x = 14.0, 92.0
    strokes = []
    for ch in "RIMWORLD":
        for s in LETTERS[ch]:
            strokes.append([((x + a * u) * S, (31 + b * u) * S) for a, b in s])
        x += (4 if ch != "I" else 0) * u + 54
    k = 848.0 / (x - 54 - 92)

    def draw(width):
        def go(d):
            for s in strokes:
                pts = [((92 + (a / S - 92) * k) * S, b) for a, b in s]
                d.line(pts, fill=255, width=int(width * S), joint="curve")
                for a, b in pts:
                    r = width * S / 2.0
                    d.ellipse((a - r, b - r, a + r, b + r), fill=255)
        return p.mask(go)
    plate = p.box(2, 2, 1030, 144, 20)
    p.put(plate, (0, 0, 0, 255))
    p.put(p.box(4, 4, 1028, 142, 18), p.texture(material("housing.jpg"), 420))
    p.put(p.ring(4, 4, 1028, 142, 18, 2), (255, 255, 255, 255), .2)
    p.put(p.box(20, 20, 1012, 126, 16), (0, 0, 0, 255))
    glass = p.box(24, 24, 1008, 122, 13)
    p.put(glass, col("face"))
    ring = p.ring(29, 29, 1003, 117, 10, 2)
    p.light(ring, col("accent"), 5, 1.2, glass)
    p.put(ring, mix(col("line"), col("accent"), .4))
    wide = draw(11)
    p.light(wide, col("accent"), 9, 1.0, glass)
    p.put(wide, col("accent"))
    p.put(draw(4), col("ink"), .9)
    screw = material("screw.png", "RGBA").resize((14 * S,) * 2, Image.LANCZOS)
    for cx in (13, 1019):
        for cy in (13, 133):
            p.im.alpha_composite(screw, ((cx - 7) * S, (cy - 7) * S))
    return p.done()


PICTURES = {
    "Button": button, "ButtonOver": button_over, "ButtonClick": button_click, "ButtonLit": button_lit,
    "ButtonQuiet": button_quiet, "ButtonQuietLit": button_quiet_lit,
    "Tab": tab, "TabLit": lambda g: tab(g, "full"), "TabLitOver": lambda g: tab(g, "over"),
    "CheckOn": lambda g: check_box(g, "on"), "CheckOff": lambda g: check_box(g, "off"), "CheckPartial": lambda g: check_box(g, "partial"),
    "RadioOn": lambda g: radio(g, True), "RadioOff": lambda g: radio(g, False),
    "Tooltip": tooltip, "SliderRail": slider_rail, "SliderHandle": slider_handle, "RangeHandle": range_handle,
    "ScrollTrack": lambda g: scroll(g, False), "ScrollThumb": lambda g: scroll(g, True), "TextField": text_field,
    "MenuRowFrame": menu_row_frame, "Command": lambda g: housed(g, 150, 10, 22, 2.5, 1.5),
    "Portrait": lambda g: housed(g, 96, 6, 12, 2, 1.5), "Pane": pane, "CloseX": close_x,
    "WindowCorners": window_corners, "WindowEdgeH": lambda g: window_edge(g, True), "WindowEdgeV": lambda g: window_edge(g, False),
    "HousingCorners": housing_corners, "HousingEdgeH": lambda g: housing_edge(g, True), "HousingEdgeV": lambda g: housing_edge(g, False),
    "LampPale": lambda g: lamp(g, "pale"), "LampLit": lambda g: lamp(g, "lit"), "LampBad": lambda g: lamp(g, "bad"), "LampOff": lambda g: lamp(g, "off"),
    "ButtonBad": button_bad, "Ruler": ruler, "BarLip": bar_lip, "WindowThin": window_thin,
    "SignUp": lambda g: sign(g, "up"), "SignDown": lambda g: sign(g, "down"), "SignPlus": lambda g: sign(g, "plus"),
    "SignMinus": lambda g: sign(g, "minus"), "SignCross": lambda g: sign(g, "cross"), "SignPause": lambda g: sign(g, "pause"),
    "SignCopy": lambda g: sign(g, "copy"), "SignPaste": lambda g: sign(g, "paste"), "SignBin": lambda g: sign(g, "bin"),
    "SignInfo": lambda g: sign(g, "info"), "SignSearch": lambda g: sign(g, "search"), "SignRename": lambda g: sign(g, "rename"), "SignDrop": lambda g: sign(g, "drop"),
    "WorkAwful": lambda g: work_box(col("lineDim"), 3, .05), "WorkBad": lambda g: work_box(mix(col("lineDim"), col("line"), .6), 3, .07),
    "WorkMid": lambda g: work_box(mix(col("line"), col("accent"), .4), 3, .1), "WorkExcellent": lambda g: work_box(col("litTop"), 5, .2),
    "WorkCheck": work_check, "BarFill": bar_fill, "PassionMinor": lambda g: passion(1), "PassionMajor": lambda g: passion(2),
    "WindowFace": window_face, "WindowShade": window_shade, "Wires": wires, "WiresWide": lambda g: wires(g, 236), "RowChosen": row_chosen, "Scan": scan, "Fade": fade,
    "SpeedPause": lambda g: speed(g, 0), "SpeedNormal": lambda g: speed(g, 1), "SpeedFast": lambda g: speed(g, 2),
    "SpeedSuperfast": lambda g: speed(g, 3), "Title": title,
}


def paint():
    """{file below RUT_Skin: picture} for each picture that the home names, with and without its glow."""
    out = {}
    root = "UI/RUT_Skin/"
    for name, path in HOME["textures"].items():
        out[path[len(root):]] = PICTURES[path[len(root):]](0)
        lit = HOME["glows"].get(name)
        if lit:
            out[lit[len(root):]] = PICTURES[path[len(root):]](1)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--preview", metavar="OUT", help="write one sheet of all pictures, and nothing into Textures/")
    a = ap.parse_args(argv)
    pics = paint()
    if a.preview:
        w, x, y, row = 1400, 10, 10, 0
        sheet = Image.new("RGB", (w, 2600), (92, 74, 50))
        for n, im in sorted(pics.items(), key=lambda kv: (kv[1].height, kv[0])):
            im = im.convert("RGBA")
            im.thumbnail((680, 520))
            if x + im.width > w - 10:
                x, y, row = 10, y + row + 10, 0
            sheet.paste(im, (x, y), im)
            x, row = x + im.width + 10, max(row, im.height)
        sheet.crop((0, 0, w, min(2600, y + row + 10))).save(a.preview)
        return 0
    from artwrite import TextureWriter
    tw = TextureWriter(__file__)
    for n, im in pics.items():
        dst = os.path.join(OUT, *n.split("/")) + ".png"
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tw.save(im, dst)
    for line in HOME["game"]:
        shared = skin_home.THEME_TEXTURE_FILES.get(line["field"])
        if shared:
            tw.copy(os.path.join(MOD, "Textures", *HOME["textures"][line["texture"]].split("/")) + ".png", os.path.join(THEME_TEX, shared))
    return tw.report()


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
