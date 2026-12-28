"""own_cuts.py: the outlines of our own garments (the mod RimStarWars: Garments), as flat plans for the painter.

    python3 src/RimMandrake/Utils/clothes/own_cuts.py OUT.png [<slug>...] [--body Fat]     the plans on one sheet, on the body or the head

A garment of the game brings its outline with its picture. Ours has none, so each is drawn here once, in flat colours, one for each part.
A thing for the body is drawn in the measure of the body: t goes over the width of its row (-1 left edge, 1 right edge, more = beside it, in one size for all), u
goes from the shoulders (0) to the end of the trunk (1), less than 0 = above the shoulders, where the head is. So one drawing fits all five bodies.
A thing for the head is drawn in the points of the 512 canvas of a hat; there the head has its eyes at 245, the brows at 224, the chin at 360.
In the side view the front is on the right.
"""
from __future__ import annotations
import argparse, sys
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as N

HERE = Path(__file__).resolve().parent
Z = 2                                       # drawn at twice the size
CLOTH, PALE, LEATHER, DARK, METAL, RUST, BRASS, GLASS, RED, BONE, HIDE = (200, 194, 178), (226, 221, 208), (124, 84, 52), (62, 56, 54), (134, 138, 142), (150, 92, 60), (184, 146, 74), (70, 110, 122), (158, 56, 44), (222, 208, 176), (146, 112, 78)


def body_mask(body, facing, faces=False):
    """faces: the slimmer torso of the painted people of the mod Faces, where that body has one."""
    own = HERE / "people" / "bodies_faces" / f"{body}_{facing}.png"
    if faces and own.exists(): return np.asarray(Image.open(own).convert("RGBA").resize((512, 512), Image.LANCZOS))[..., 3] > 90
    return np.asarray(Image.open(HERE / "people" / "bodies" / f"{body}_{facing}.png").convert("RGBA").resize((512, 512), Image.LANCZOS))[..., 3] > 90


@lru_cache(maxsize=None)
def frame(body, facing, faces=False, shoulders=""):
    """The measure of a body: its mask, its upper edge and height, and for each row its middle and half its width. Above the shoulders stands a head
    of one size for all bodies, so nothing there is narrower than the head; below the neck that goes over into the width of the shoulders.
    shoulders: for a garment with pieces on the shoulders (SHOULDERS). A big body has a high neck, so its measure begins as far above its shoulders as the Male's does.
    "skin": the shoulders of the body itself. "shirt": those of the shirt under it: the painted woman and
    the thin still wear shirts with the shoulders of the game's body, the painted Hulk wears shirts that lie on his own (fit.py hulk)."""
    mask = body_mask(body, facing, faces); ys = np.where(mask.any(1))[0]; y0, h = ys[0], min(ys[-1] - ys[0], (505 - ys[0]) / 1.06)      # the hem of a coat, at u 1.05, ends above the edge of the canvas: a Hulk's trunk reaches it
    if shoulders and body != "Male": down = max(0, _shoulders(mask if shoulders == "skin" or body == "Hulk" else body_mask(body, facing)) - _shoulders(body_mask("Male", facing))); y0, h = y0 + down, h - down
    row = np.clip(np.arange(512), y0 + .2 * h, y0 + .9 * h).astype(int)
    lo, hi = np.argmax(mask, 1)[row], 511 - np.argmax(mask[:, ::-1], 1)[row]
    mid, half = (N.gaussian_filter1d(v, 6., mode="nearest") for v in ((lo + hi) / 2., (hi - lo) / 2.))
    a, b = int(y0 + .2 * h), int(y0 + .36 * h); wide = a + int(np.argmax(half[a:b])); half[:wide] = half[wide]        # shoulders that slope up to the neck: their full width counts
    up = np.clip((y0 + .22 * h - np.arange(512)) / (.22 * h), 0, 1)
    return mask, y0, h, mid, half + up * np.maximum(HEAD_HALF[facing] - half, 0)


def _shoulders(mask):
    """How far below its highest point a body has two thirds of its width."""
    wide = mask.sum(1); return int(np.argmax(wide >= .66 * wide.max()) - np.argmax(wide > 0))


SHOULDERS = dict(wrap_spiral="skin", wrap_banded="skin", wrap_draped="skin", wrap_segmented="skin", malak_cape="skin", armoured_coat="skin", coat_of_bags="skin", boiler_armour="skin", work_frame="shirt", scrap_shoulders="shirt")
HEM = dict(gam_leathers=1.13)               # its flap of hide hangs lower than the hem of a coat
HEAD_HALF = dict(south=100., north=100., east=84.)


def between(first, second, shoulders="", onto=None):
    """For each point of the canvas of the second body (body, facing, faces) the point (rows, columns) of the canvas of the first with the same t and u.
    onto: the measure of the second alone, for a painting whose own body has no neck."""
    _, y0, h, mid, half = frame(*first[:2], first[2] if len(first) > 2 else False, shoulders)
    _, Y0, H, Mid, Half = frame(*second[:2], second[2] if len(second) > 2 else False, shoulders if onto is None else onto)
    Y, X = np.mgrid[0:512, 0:512].astype(float)
    u = np.where(Y > Y0, (Y - Y0) / H, (Y - Y0) / 254.); y = y0 + u * np.where(u > 0, h, 254.); at = np.clip(y, 0, 511)
    dx, w = X - Mid[:, None], Half[:, None]; t = np.where(np.abs(dx) <= w, dx / w, np.sign(dx) * (1 + (np.abs(dx) - w) / HEAD_HALF[first[1]])); row = np.arange(512)
    return y, np.interp(at, row, mid) + beside(t, np.interp(at, row, half), first[1])


def stiff(kind, first, second):
    """The same for a thing that no body bends. shield: it moves with the edge of the body on its side. belt: the holsters and the buckle keep their size, the band between them stretches."""
    (_, y0, h, mid, half), (_, Y0, H, Mid, Half) = frame(*first), frame(*second); Y, X = np.mgrid[0:512, 0:512].astype(float); f = first[1]
    u = .56 if kind == "shield" else .70; a, b = int(y0 + u * h), int(Y0 + u * H); y = Y - b + a; dx, more = X - Mid[b], Half[b] - half[a]
    if kind == "shield": return y, mid[a] + dx - dict(south=1, east=0, north=-1)[f] * more
    d = np.abs(dx); w, W = half[a], Half[b]; knots = (0, 20, w - 52, w, w + 200) if f != "east" else (0, 44, w - 4, w, w + 200)
    if W - (w - knots[2]) < knots[1] + 4: return y, mid[a] + dx * w / W                    # too slim: everything becomes narrower
    return y, mid[a] + np.sign(dx) * np.interp(d, (0, knots[1], knots[2] + more, W, W + 200), knots)


def hem(u, body, far):
    """The height u of a ragged hem that hangs to `far` below the trunk, drawn up on a body whose trunk ends at the edge of the canvas (a Hulk's)."""
    return np.where(u > .87, .87 + (u - .87) * (1.05 - .87) / (far - .87), u) if body == "Hulk" else u


def beside(t, half, facing):
    """What stands beside the body (a pack, a shoulder plate) keeps its size on every body."""
    return np.where(np.abs(t) <= 1, t * half, np.sign(t) * (half + (np.abs(t) - 1) * HEAD_HALF[facing]))


class Plan:
    far = 1.05                              # how deep its lowest point hangs

    def __init__(self, body, facing, faces=False, shoulders=""):
        self.im = Image.new("RGBA", (512 * Z, 512 * Z)); self.d = ImageDraw.Draw(self.im); self.body, self.facing = body, facing
        if body:
            self.mask, self.y0, self.h, self.mid, self.half = frame(body, facing, faces, shoulders)

    def at(self, p):
        if not self.body: return p[0] * Z, p[1] * Z
        y = self.y0 + float(hem(p[1], self.body, self.far)) * (self.h if p[1] > 0 else 254); r = int(np.clip(y, 0, 511))
        return (self.mid[r] + float(beside(p[0], self.half[r], self.facing))) * Z, y * Z

    def poly(self, c, pts): self.d.polygon([self.at(p) for p in pts], fill=c); return self

    def hole(self, pts): self.d.polygon([self.at(p) for p in pts], fill=(0, 0, 0, 0)); return self

    def disc(self, c, x, y, w, h=None):
        X, Y = self.at((x, y)); w, h = w * Z / 2, (h or w) * Z / 2; self.d.ellipse((X - w, Y - h, X + w, Y + h), fill=c); return self

    def box(self, c, x, y, w, h, r=8):
        X, Y = self.at((x, y)); w, h = w * Z / 2, h * Z / 2; self.d.rounded_rectangle((X - w, Y - h, X + w, Y + h), r * Z, fill=c); return self

    def line(self, c, pts, w):
        q = [self.at(p) for p in pts]; self.d.line(q, fill=c, width=round(w * Z), joint="curve")
        for X, Y in q: self.d.ellipse((X - w * Z / 2, Y - w * Z / 2, X + w * Z / 2, Y + w * Z / 2), fill=c)
        return self

    def cloth(self, c, u0, u1, grow=6, t0=-9, t1=9, round_=0., flare=0.):
        """The body itself, a little wider, between two heights; round_: the lower edge hangs lower in the middle; flare: wider to the hem."""
        y, x = np.mgrid[0:512, 0:512]; u = (y - self.y0) / self.h; t = (x - self.mid[:, None]) / self.half[:, None]
        on = N.distance_transform_edt(~self.mask) <= grow
        if u1 > .85:                             # a hem below the trunk: straight down from where the trunk begins to close
            r = np.clip(np.arange(512), 0, int(self.y0 + .8 * self.h)); w = self.half[r][:, None] + grow * np.clip((u - .5) * 6 + .3, 0, 1) + flare * np.clip(u - .5, 0, 1) * 130
            on |= (np.abs(x - self.mid[r][:, None]) <= w) & (u > .5)
        on &= (u >= u0) & (u <= u1 - round_ * np.clip(np.abs(t), 0, 1) ** 2) & (t >= t0) & (t <= t1)
        big = Image.fromarray((N.gaussian_filter(on.astype(np.float32), 1.5) > .5).astype(np.uint8) * 255).resize((512 * Z, 512 * Z), Image.BILINEAR)
        self.im.paste(Image.new("RGBA", self.im.size, c + (255,)), (0, 0), big.point(lambda v: 255 if v > 127 else 0)); self.d = ImageDraw.Draw(self.im); return self

    def done(self): return self.im.resize((512, 512), Image.LANCZOS)


# ---- for the body ----------------------------------------------------------------------------------------------------------------------

def coat_of_bags(p, f):
    if f == "south":
        p.box(LEATHER, 0, .24, 250, 104, 26).cloth(CLOTH, .03, 1.02, 12, flare=.12).line(LEATHER, [(-.75, .12), (.85, .62)], 11)
        for s in (-1, 1): p.box(LEATHER, s * .50, .42, 50, 44).box(BRASS, s * .50, .42, 9, 9, 3).box(HIDE, s * .74, .76, 68, 64, 12).box(BRASS, s * .74, .75, 11, 11, 3)
        p.box(LEATHER, 0, .73, 44, 48).box(BRASS, 0, .72, 9, 9, 3)
    elif f == "north":
        p.cloth(CLOTH, .03, 1.02, 12, flare=.12)
        for s in (-1, 1): p.box(HIDE, s * .90, .76, 56, 62, 12)
        p.box(LEATHER, 0, .47, 146, 132, 40).box(HIDE, 0, .56, 92, 62, 12).box(BRASS, 0, .51, 12, 12, 3).line(RUST, [(-.92, .24), (.92, .24)], 50)
        for s in (-1, 1): p.disc(RUST, s * .98, .24, 44, 54).disc(BONE, s * .98, .24, 28, 36).disc(RUST, s * .98, .24, 14, 18).line(DARK, [(s * .45, .13), (s * .45, .36)], 9)
    else:
        p.box(LEATHER, -1.28, .46, 78, 130, 26).box(HIDE, -1.45, .55, 40, 58, 12).disc(RUST, -1.26, .22, 62).disc(BONE, -1.26, .22, 42).disc(RUST, -1.26, .22, 20).cloth(CLOTH, .03, 1.02, 10, flare=.1)
        p.line(LEATHER, [(-.7, .1), (.6, .5)], 11).box(HIDE, -.1, .76, 84, 68, 12).box(BRASS, -.1, .74, 12, 12, 3).box(LEATHER, .62, .44, 44, 46).box(BRASS, .62, .43, 9, 9, 3)


def work_apron(p, f):
    if f == "south":
        p.line(LEATHER, [(-.48, .26), (-.36, .0)], 12).line(LEATHER, [(.48, .26), (.36, .0)], 12).cloth(CLOTH, .50, .98, 7, round_=.04).cloth(CLOTH, .22, .54, 0, -.56, .56).cloth(LEATHER, .55, .60, 8)
        p.box(LEATHER, 0, .72, 92, 46).box(BRASS, -.48, .27, 11, 11, 3).box(BRASS, .48, .27, 11, 11, 3)
    elif f == "north":
        p.cloth(CLOTH, .50, .95, 7, t1=-.72).cloth(CLOTH, .50, .95, 7, t0=.72).line(LEATHER, [(-.55, .02), (.42, .57)], 13).line(LEATHER, [(.55, .02), (-.42, .57)], 13).cloth(LEATHER, .55, .60, 8)
        p.line(LEATHER, [(0, .58), (-.22, .74)], 10).line(LEATHER, [(0, .58), (.20, .76)], 10).disc(LEATHER, 0, .575, 26, 20)
    else:
        p.cloth(CLOTH, .50, .98, 7, t0=-.40).cloth(CLOTH, .22, .54, 6, t0=.52).cloth(LEATHER, .55, .60, 8).line(LEATHER, [(.62, .26), (.1, .03)], 12).line(LEATHER, [(.1, .03), (-.75, .56)], 12).line(LEATHER, [(-1.02, .58), (-1.18, .74)], 10)


def armoured_coat(p, f):
    p.cloth(CLOTH, .02, 1.05, 10, flare=.45)
    if f == "south":
        p.hole([(-.13, .72), (.13, .72), (.30, 1.2), (-.30, 1.2)]).poly(DARK, [(-.60, .16), (.60, .16), (.66, .40), (.44, .62), (0, .67), (-.44, .62), (-.66, .40)]).line(BRASS, [(0, .2), (0, .64)], 5).cloth(LEATHER, .66, .72, 11)
        for s in (-1, 1): p.disc(DARK, s * .98, .20, 80, 76).line(BRASS, [(s * .72, .30), (s * 1.24, .30)], 5)
    elif f == "north":
        p.poly(DARK, [(-.58, .08), (.58, .08), (.50, .40), (0, .52), (-.50, .40)]).cloth(LEATHER, .66, .72, 11).line(DARK, [(0, .74), (0, 1.03)], 5)
        for s in (-1, 1): p.disc(DARK, s * .98, .20, 80, 76).line(BRASS, [(s * .72, .30), (s * 1.24, .30)], 5)
    else:
        p.poly(DARK, [(.62, .14), (1.06, .18), (1.12, .44), (1.0, .62), (.62, .60)]).cloth(LEATHER, .66, .72, 9).disc(BRASS, -.16, .50, 92, 76).disc(DARK, -.16, .49, 82, 68).disc(BRASS, -.16, .34, 122, 112).disc(DARK, -.16, .33, 112, 104)


def gun_belt(p, f):
    p.cloth(LEATHER, .62, .73, 6)
    def gun(x, tip, w=46, h=92):
        p.line(BONE, [(x, .56), (x + tip, .66)], 20).line(LEATHER, [(x + tip, .68), (x + tip * 1.5, .96)], w).line(BRASS, [(x + tip - .20, .76), (x + tip + .22, .76)], 8)
    if f == "south":
        for t in (-.42, -.26, .26, .42): p.box(BRASS, t, .675, 8, 24, 3)
        p.box(BRASS, 0, .675, 40, 34, 7); gun(-.86, -.05); gun(.86, .05)
    elif f == "north":
        for t in (-.45, -.27, -.09, .09, .27, .45): p.box(BRASS, t, .675, 8, 24, 3)
        gun(-.88, -.04); gun(.88, .04)
    else:
        for t in (-.72, -.52, .55, .75): p.box(BRASS, t, .675, 8, 24, 3)
        gun(.05, -.10, 58)


def spiked_jacket(p, f):
    def spike(t, u, dt, du, w=.085): p.poly(BRASS, [(t - w, u + .035), (t + dt, u + du), (t + w, u + .02)])
    if f != "east":
        for s in (-1, 1):
            for t, u, dt, du in ((.66, .07, .10, -.17), (.88, .12, .22, -.15), (1.03, .22, .34, -.07)): spike(s * t, u, s * dt, du)
    p.cloth(CLOTH, .02, .76, 10)
    if f == "south":
        p.hole([(-.16, -.2), (.16, -.2), (.24, .9), (-.24, .9)])
        for s in (-1, 1): p.poly(DARK, [(s * .16, .16), (s * .50, .10), (s * .46, .36), (s * .19, .42)]).box(BRASS, s * .42, .60, 12, 12, 6).box(BRASS, s * .42, .48, 12, 12, 6)
        p.cloth(DARK, .68, .74, 11, t1=-.24).cloth(DARK, .68, .74, 11, t0=.24)
    elif f == "north":
        p.cloth(DARK, .68, .74, 11).disc(RED, 0, .42, 96, 92).disc(CLOTH, 0, .42, 52, 50)
        for a in range(8): p.line(RED, [(0 + .30 * np.cos(a * .785), .42 + .115 * np.sin(a * .785)), (.55 * np.cos(a * .785), .42 + .215 * np.sin(a * .785))], 14)
        p.poly(CLOTH, [(.05, .42), (.62, .30), (.62, .42)])
    else:
        p.hole([(.86, .30), (1.4, .16), (1.4, .9), (.74, .9)]).cloth(DARK, .68, .74, 8, t1=.78).disc(DARK, -.1, .25, 92, 80)
        for t, u, dt, du in ((-.42, .18, -.14, -.13), (-.12, .13, 0, -.17), (.20, .18, .14, -.13)): spike(t, u, dt, du, .11)


def collar_robe(p, f):
    if f == "south":
        p.poly(RED, [(-.62, .24), (-1.38, -.26), (-1.12, -.36), (-.62, -.43), (0, -.46), (.62, -.43), (1.12, -.36), (1.38, -.26), (.62, .24)])
        for t, u in ((-1.38, -.26), (-.95, -.39), (.95, -.39), (1.38, -.26)): p.line(BRASS, [(t * .5, .20), (t, u)], 9)
        p.cloth(CLOTH, .02, 1.04, 11, flare=.25).poly(RED, [(-.70, .12), (.70, .12), (.44, .46), (0, .56), (-.44, .46)]).cloth(RED, .64, .72, 12).disc(BRASS, 0, .68, 36, 34).line(PALE, [(0, .76), (0, 1.02)], 5)
    elif f == "north":
        p.cloth(CLOTH, .02, 1.04, 11, flare=.25).cloth(RED, .64, .72, 12)
        p.poly(RED, [(-.80, .30), (-1.38, -.18), (-1.12, -.27), (-.62, -.33), (0, -.36), (.62, -.33), (1.12, -.27), (1.38, -.18), (.80, .30)])
        for t, u in ((-1.38, -.18), (-.72, -.32), (0, -.36), (.72, -.32), (1.38, -.18)): p.line(BRASS, [(t * .58, .30), (t, u)], 9)
    else:
        p.poly(RED, [(-.30, .22), (-1.10, -.42), (-1.44, -.40), (-1.66, -.28), (-.86, .28)]).line(BRASS, [(-.84, .26), (-1.64, -.28)], 9).line(BRASS, [(-.45, .2), (-1.12, -.42)], 9)
        p.cloth(CLOTH, .02, 1.04, 9, flare=.2).poly(RED, [(-.3, .12), (1.05, .14), (1.1, .34), (.6, .46), (-.3, .28)]).cloth(RED, .64, .72, 10)


def net_shirt(p, f):
    """The holes are real: skin shows through them."""
    p.cloth(PALE, .12, .84, 3)
    if f != "east": p.hole([(-.42, -.2), (.42, -.2), (.40, .20), (0, .30 if f == "south" else .20), (-.40, .20)])
    a = np.asarray(p.im).copy(); on = a[..., 3] > 127; y, x = np.mgrid[0:512 * Z, 0:512 * Z]; k = 27 * Z; band = N.distance_transform_edt(on) < 8 * Z
    net = (((x + y) % k) < 7 * Z) | (((x - y) % k) < 7 * Z)
    a[on & ~net & ~band] = 0; p.im = Image.fromarray(a, "RGBA"); p.d = ImageDraw.Draw(p.im)


def slicers_vest(p, f):
    if f == "south":
        p.line(METAL, [(.86, .10), (.94, -.44)], 7).disc(RED, .94, -.45, 15).box(DARK, .70, .10, 70, 60, 10).cloth(CLOTH, .06, .80, 7, -1.02, 1.02).hole([(-.30, -.1), (.30, -.1), (.02, .44)])
        for s in (-1, 1): p.disc((0, 0, 0, 0), s * 1.16, .27, 60, 86).box(LEATHER, s * .52, .62, 58, 48)
        p.line(DARK, [(.05, .46), (.05, .78)], 5).line(RED, [(.62, .20), (.70, .40), (.52, .54)], 7).box(GLASS, -.48, .38, 40, 30, 5).line(LEATHER, [(-.62, .06), (-.48, .30)], 9)
    elif f == "north":
        p.cloth(CLOTH, .06, .80, 7, -1.02, 1.02)
        for s in (-1, 1): p.disc((0, 0, 0, 0), s * 1.16, .27, 60, 86)
        p.line(METAL, [(-.45, .10), (-.52, -.48)], 8).disc(RED, -.52, -.49, 17).line(METAL, [(.42, .10), (.42, -.20)], 11).box(DARK, 0, .36, 146, 134, 12)
        p.box(METAL, -.28, .25, 58, 40, 6).disc(BRASS, .32, .24, 40).disc(GLASS, .32, .24, 26).box(GLASS, -.28, .47, 58, 34, 5).disc(RED, .18, .47, 17).disc(BRASS, .46, .47, 17).line(RED, [(-.55, .58), (-.3, .72), (.1, .60)], 8).line(BRASS, [(.55, .58), (.3, .70), (.0, .60)], 8)
    else:
        p.line(METAL, [(-1.42, .10), (-1.52, -.48)], 8).disc(RED, -1.52, -.49, 17).box(DARK, -1.24, .34, 76, 128, 12).box(METAL, -1.52, .28, 20, 44, 4).disc(RED, -1.5, .46, 15).cloth(CLOTH, .06, .80, 7)
        p.disc((0, 0, 0, 0), -.02, .24, 84, 92).box(LEATHER, .35, .62, 62, 48).line(RED, [(-1.1, .56), (-.6, .68), (.0, .60)], 8).line(LEATHER, [(-.75, .10), (-.55, .46)], 9)


def boiler_armour(p, f):
    def rivets(pts):
        for t, u in pts: p.disc(BRASS, t, u, 11)
    if f == "south":
        p.box(DARK, 1.02, -.18, 40, 132, 8).box(RUST, 1.02, -.42, 54, 20, 6).cloth(METAL, .0, 1.02, 15, flare=.15).cloth(RUST, .70, .76, 16).cloth(DARK, .84, .87, 16)
        p.disc(RUST, 0, .44, 146, 128).disc(METAL, 0, .44, 122, 104).disc(BRASS, .16, .42, 48).disc(PALE, .16, .42, 34)
        for s in (-1, 1): p.disc(METAL, s * 1.04, .21, 100, 88).line(DARK, [(s * .70, .16), (s * 1.38, .16)], 4).line(DARK, [(s * .66, .26), (s * 1.42, .26)], 4).line(LEATHER, [(s * .62, .62), (s * .62, .82)], 13).box(BRASS, s * .62, .73, 20, 17, 4)
        rivets([(-.46, .30), (.46, .30), (-.52, .52), (.52, .52), (0, .64), (-.36, .93), (0, .94), (.36, .93)])
    elif f == "north":
        p.cloth(METAL, .0, 1.02, 15, flare=.15).cloth(DARK, .84, .87, 16)
        for s in (-1, 1): p.disc(METAL, s * 1.04, .21, 100, 88).line(DARK, [(s * .70, .16), (s * 1.38, .16)], 4).line(DARK, [(s * .66, .26), (s * 1.42, .26)], 4)
        p.box(DARK, -.50, -.14, 42, 148, 8).box(RUST, -.50, -.42, 56, 20, 6).box(RUST, 0, .42, 158, 172, 34).box(METAL, 0, .24, 160, 15, 3).box(METAL, 0, .60, 160, 15, 3)
        p.disc(DARK, .10, .42, 60, 56).disc(BRASS, .10, .42, 24).line(BRASS, [(.66, .20), (.92, .32), (.92, .66), (.62, .72)], 13); rivets([(-.62, .24), (-.2, .24), (.2, .24), (.62, .24), (-.62, .60), (-.2, .60), (.2, .60), (.62, .60)])
    else:
        p.box(DARK, -1.36, -.16, 42, 156, 8).box(RUST, -1.36, -.43, 56, 20, 6).box(RUST, -1.26, .38, 104, 164, 32).box(METAL, -1.26, .22, 106, 14, 3).box(METAL, -1.26, .56, 106, 14, 3)
        p.cloth(METAL, .0, 1.02, 13, flare=.12).cloth(RUST, .70, .76, 14).cloth(DARK, .84, .87, 14).poly(RUST, [(.55, .20), (1.15, .22), (1.2, .5), (1.05, .66), (.55, .64)]).disc(METAL, -.05, .27, 108, 100).line(DARK, [(-.60, .21), (.50, .21)], 4).line(DARK, [(-.60, .33), (.50, .33)], 4).disc(BRASS, -.05, .27, 18)
        p.line(BRASS, [(-1.1, .62), (-.6, .66), (-.2, .56)], 12).line(LEATHER, [(.2, .62), (.2, .82)], 13).box(BRASS, .2, .73, 20, 17, 4); rivets([(-1.5, .22), (-1.1, .22), (-1.5, .56), (.75, .28), (.75, .58)])


def work_frame(p, f):
    def limb(pts, w=17):
        p.line(METAL, pts, w).line(DARK, pts, 5)
        for t, u in pts: p.disc(BRASS, t, u, 25).disc(DARK, t, u, 11)
    if f == "east":
        limb([(-.94, .22), (-1.0, .48), (-.92, .78)], 20); p.cloth(LEATHER, .74, .85, 8).line(LEATHER, [(.55, .20), (.80, .46), (.55, .76)], 12)
        limb([(-.08, .50), (.10, .64), (-.08, .80)]); p.box(PALE, -.08, .34, 112, 92, 20).box(RED, -.08, .43, 112, 13, 3)
    else:
        p.cloth(LEATHER, .74, .85, 8).line(LEATHER, [(-.70, .10), (.62, .76)], 13).line(LEATHER, [(.70, .10), (-.62, .76)], 13)
        for s in (-1, 1):
            p.box(PALE, s * .96, .20, 74, 66, 16).box(RED, s * .96, .27, 74, 10, 3); limb([(s * 1.06, .30), (s * 1.16, .54), (s * .98, .79)])
        if f == "south": p.disc(METAL, 0, .43, 58).disc(BRASS, 0, .43, 36).box(METAL, 0, .795, 46, 34, 6)
        else: limb([(0, .08), (0, .30), (0, .52), (0, .78)], 26); p.box(DARK, 0, .42, 54, 44, 8).disc(RED, 0, .42, 16)


def scrap_shoulders(p, f):
    if f == "east":
        p.line(LEATHER, [(-.9, .30), (.9, .32)], 12).poly(RUST, [(-.62, .08), (.48, .06), (.74, .24), (.80, .54), (.40, .62), (-.10, .57), (-.52, .63), (-.88, .52), (-.80, .22)]).poly(RED, [(-.79, .24), (.73, .22), (.78, .38), (-.84, .40)]); [p.disc(BRASS, t, u, 14) for t, u in ((-.60, .50), (-.04, .49), (.54, .50))]
    else:
        p.line(LEATHER, [(-.75, .24), (0, .36), (.75, .24)], 13)
        for s in (-1, 1):
            p.poly(RUST, [(s * .50, .10), (s * .82, .02), (s * 1.12, .05), (s * 1.27, .20), (s * 1.30, .50), (s * 1.02, .54), (s * .78, .48), (s * .54, .42)]).poly(RED, [(s * .52, .18), (s * .86, .13), (s * 1.22, .17), (s * 1.28, .31), (s * .53, .31)])
            for t, u in ((.66, .38), (.92, .41), (1.18, .43)): p.disc(BRASS, s * t, u, 12)


def claw_mantle(p, f):
    def claw(t, u, dt, w=.075, h=.20): p.poly(BONE, [(t - w, u - .02), (t + w, u - .02), (t + w * .9 + dt * .6, u + h * .6), (t + dt, u + h), (t - w * .4 + dt * .3, u + h * .55)])
    if f == "east":
        for t in (-.72, -.40, -.08, .24, .56): claw(t, .36, -.12, .085, .20)
        p.cloth(HIDE, .02, .40, 13, round_=.04).cloth(LEATHER, .02, .13, 14)
    else:
        for s in (-1, 1):
            for t, h in ((1.12, .17), (.90, .21), (.68, .20)): claw(s * t, .30 if t > 1 else .34, s * .10, .075, h)
        if f == "south":
            for t in (-.36, -.12, .12, .36): claw(t, .40, 0, .055, .12)
        p.cloth(HIDE, .02, .42, 15, round_=.11).cloth(LEATHER, .02, .13, 16)
        if f == "south": p.box(BONE, 0, .30, 26, 40, 12)


def hand_shield(p, f):
    def plate(x, y, w, h):
        X, Y = p.at((x, y)); X /= Z; Y /= Z; q = [(-.44, -.5), (.40, -.47), (.5, -.12), (.47, .34), (.10, .5), (-.36, .43), (-.5, .05)]
        p.d.polygon([((X + a * w) * Z, (Y + b * h) * Z) for a, b in q], fill=RUST); p.d.polygon([((X + a * w * .8) * Z, (Y + b * h * .84) * Z) for a, b in q], fill=METAL)
        for a, b in q: p.d.ellipse([((X + a * w * .9) - 5) * Z, ((Y + b * h * .92) - 5) * Z, ((X + a * w * .9) + 5) * Z, ((Y + b * h * .92) + 5) * Z], fill=BRASS)
        p.d.ellipse([(X - w * .20) * Z, (Y - w * .20) * Z, (X + w * .20) * Z, (Y + w * .20) * Z], fill=RUST); p.d.line([((X - w * .3) * Z, (Y - h * .3) * Z), ((X + w * .32) * Z, (Y - h * .18) * Z)], fill=RED, width=12 * Z)
    if f == "south": plate(.86, .56, 122, 168)
    elif f == "north": plate(-1.0, .56, 62, 160)
    else: plate(.18, .57, 150, 172)


def gam_leathers(p, f):
    """The harness of a Gamorrean guard, drawn on the Fat body: steel on the shoulders, a bare belly, a wide belt, fur round the hips."""
    def plate(x, y, q, s):
        """A dome of two plates with fur under it; q: its outline in points round its middle, for the right side."""
        X, Y = p.at((x, y)); at = lambda k, dy=0: [(X + s * a * k * Z, Y + (b * k + dy) * Z) for a, b in q]; low = max(b for _, b in q)
        p.d.polygon(at(1.17, 8), fill=HIDE); p.d.polygon(at(1.), fill=METAL); p.d.line([(X + s * a * Z, Y + b * Z) for a, b in ((-.96 * low, .30 * low), (0, .46 * low), (1.02 * low, .36 * low))], fill=RUST, width=8 * Z)
        for a, b in ((-.52, -.12), (.06, -.22), (.62, -.02)): p.d.ellipse([X + (s * a * low - 11) * Z, Y + (b * low - 11) * Z, X + (s * a * low + 11) * Z, Y + (b * low + 11) * Z], fill=PALE)
    p.far = HEM["gam_leathers"]
    side = [(-60, -22), (-30, -54), (10, -60), (42, -42), (62, -8), (68, 34), (52, 58), (0, 64), (-48, 52), (-64, 18)]; whole = [(-78, -6), (-56, -46), (-12, -64), (34, -58), (66, -26), (80, 22), (62, 60), (0, 70), (-60, 60), (-82, 26)]
    fur = lambda a, b, n, deep: [(a, .84), (b, .84)] + [(b + (a - b) * k / n, deep + (.035 if k % 2 else -.03)) for k in range(n + 1)]
    if f == "south":
        p.line(LEATHER, [(-.8, .22), (-.4, .37), (0, .42), (.4, .37), (.8, .22)], 17).disc(METAL, 0, .42, 36)
        p.cloth(HIDE, .82, 1.0, 7).poly(HIDE, fur(-.94, .94, 14, 1.01)).poly(CLOTH, fur(-.34, .34, 6, 1.08)).cloth(LEATHER, .74, .865, 8).box(METAL, 0, .803, 80, 52, 12).box(RUST, 0, .803, 46, 26, 8)
        for t in (-.80, -.52, .52, .80): p.disc(METAL, t, .803, 17)
        for s in (-1, 1): plate(s * .86, .24, side, s)
    elif f == "north":
        p.line(LEATHER, [(-.8, .15), (.55, .78)], 19).line(LEATHER, [(.8, .15), (-.55, .78)], 19).disc(METAL, 0, .51, 40)
        p.cloth(HIDE, .82, 1.0, 7).poly(HIDE, fur(-.96, .96, 14, 1.05)).cloth(LEATHER, .74, .865, 8)
        for t in (-.80, -.53, -.26, 0, .26, .53, .80): p.disc(METAL, t, .803, 17)
        for s in (-1, 1): plate(s * .86, .24, side, s)
    else:
        p.line(LEATHER, [(.05, .25), (.62, .34), (.98, .42)], 17).line(LEATHER, [(-.1, .25), (-.7, .5), (-.96, .76)], 19)
        p.cloth(HIDE, .82, 1.0, 7).poly(HIDE, fur(-.96, .94, 14, 1.01)).poly(CLOTH, fur(.60, .98, 3, 1.06)).cloth(LEATHER, .74, .865, 8).box(METAL, .97, .803, 26, 52, 8)
        for t in (-.75, -.45, -.15, .15, .45, .72): p.disc(METAL, t, .803, 17)
        plate(-.10, .24, whole, 1)


def gam_plate(p, f):
    """The battle plate of a Gamorrean enforcer, beaten together from the metal of won battlefields, in the measure of his leathers: a closed belly of broad lames, two unequal breast plates, spiked domes, a thick fur collar."""
    def dome(x, y, q, s):
        X, Y = p.at((x, y)); at = lambda k, dy=0: [(X + s * a * k * Z, Y + (b * k + dy) * Z) for a, b in q]; low = max(b for _, b in q)
        for a, b, c, e in ((-.02, -.80, .02, -1.45), (.60, -.50, .98, -1.12)): p.d.polygon([(X + s * (a - .20) * low * Z, Y + b * low * Z), (X + s * c * low * Z, Y + e * low * Z), (X + s * (a + .22) * low * Z, Y + b * low * Z)], fill=METAL)
        p.d.polygon(at(1.13, 7), fill=RUST); p.d.polygon(at(1.), fill=METAL); p.d.line([(X + s * a * Z, Y + b * Z) for a, b in ((-.96 * low, .26 * low), (0, .42 * low), (1.02 * low, .32 * low))], fill=RUST, width=8 * Z)
    side = [(-60, -22), (-30, -54), (10, -60), (42, -42), (62, -8), (68, 34), (52, 58), (0, 64), (-48, 52), (-64, 18)]; whole = [(-78, -6), (-56, -46), (-12, -64), (34, -58), (66, -26), (80, 22), (62, 60), (0, 70), (-60, 60), (-82, 26)]
    p.cloth(DARK, .03, 1.0, 5)
    for k, (a, b) in enumerate(((.56, .70), (.68, .84), (.82, 1.0))): p.cloth(METAL if k % 2 else PALE, a, b, 8 + k, round_=.03).line(RUST, [(-1, a), (0, a + .03), (1, a)], 5)
    if f == "east": p.poly(METAL, [(-.55, .16), (.5, .14), (1.0, .30), (1.02, .56), (.2, .60), (-.75, .56)]).line(DARK, [(.34, .16), (.42, .58)], 6)
    else:
        m = 1 if f == "south" else -1
        p.poly(METAL, [(-.80, .14), (.10 * m, .12), (.16 * m, .60), (-.84, .55)]).poly(PALE, [(.10 * m, .12), (.80, .14), (.84, .55), (.16 * m, .60)]).line(DARK, [(.10 * m, .13), (.16 * m, .60)], 7)
    for t, u in ((-.62, .22), (-.62, .47), (.62, .22), (.62, .47), (-.70, .76), (0, .79), (.70, .76), (-.6, .91), (.6, .91)): p.disc(RUST, t, u, 15)
    p.poly(CLOTH, [(-.62, .30), (-.24, .28), (-.22, .44), (-.60, .46)] if f != "north" else [(.2, .30), (.58, .28), (.60, .46), (.22, .44)])
    fur = [(-.66 + 1.32 * k / 12, .20 + (.05 if k % 2 else -.01)) for k in range(13)]
    p.poly(HIDE, [(-.60, .02), (-.3, -.03), (.3, -.03), (.60, .02)] + fur[::-1])
    if f == "east": dome(-.10, .25, whole, 1)
    else:
        for s in (-1, 1): dome(s * .86, .25, side, s)


def _wound(p, f, n, slope, lap=0.):
    """A body wound from the neck to the hem in strips: n seams that fall by `slope` from one side to the other, both ways where `lap` is set."""
    p.cloth(CLOTH, .03, 1.0, 5)
    for k in range(n):
        u = .16 + .82 * k / n; p.line(LEATHER, [(-.9, u - slope), (0, u + .01), (.9, u + slope)], 5)
        if lap: p.line(LEATHER, [(.9, u - lap), (0, u + .05), (-.9, u + lap)], 5)


def wrap_spiral(p, f): _wound(p, f, 4, dict(south=.12, north=-.12, east=.10)[f])


def wrap_banded(p, f): _wound(p, f, 9, .015)


def wrap_draped(p, f):
    _wound(p, f, 5, .05, .16)
    if f == "south": p.line(PALE, [(-.75, .10), (-.1, .34), (.45, .52), (.62, .80)], 24).box(HIDE, -.50, .70, 46, 40, 6)
    elif f == "north": p.line(PALE, [(.8, .12), (-.2, .50)], 24)
    else: p.line(PALE, [(-.2, .10), (.70, .42)], 24).box(HIDE, -.10, .70, 46, 40, 6)


def wrap_segmented(p, f):
    _wound(p, f, 7, .02); t = np.linspace(-1.1, 1.1, 7)
    p.cloth(HIDE, .03, .40, 12)
    for a in t: p.disc(HIDE, a * .92, .40, 46, 34)
    p.cloth(LEATHER, .03, .12, 9)


def malak_cape(p, f):
    """A short cape that hangs from one shoulder, his right one."""
    if f == "south": p.poly(HIDE, [(-.25, .02), (-.75, .02), (-1.12, .12), (-1.24, .40), (-1.18, .78), (-1.02, .72), (-.90, .80), (-.80, .70), (-.72, .40), (-.40, .24)]).disc(METAL, -.36, .14, 30)
    elif f == "north": p.poly(HIDE, [(-.30, .02), (.30, .0), (.80, .04), (1.12, .14), (1.24, .45), (1.18, .92), (.90, .86), (.62, .94), (.34, .87), (.05, .93), (-.22, .84), (-.30, .45)])
    else: p.poly(HIDE, [(.55, .12), (.1, .03), (-.6, .05), (-1.04, .18), (-1.14, .55), (-1.10, .92), (-.80, .85), (-.50, .92), (-.20, .82), (.02, .55), (.42, .30)]).disc(METAL, .44, .20, 28)


# ---- for the head ----------------------------------------------------------------------------------------------------------------------

def sun_cap(p, f):
    if f == "south":
        p.poly(PALE, [(150, 200), (146, 300), (138, 372), (172, 380), (178, 300), (176, 210)]).poly(PALE, [(362, 200), (366, 300), (374, 372), (340, 380), (334, 300), (336, 210)])
        p.poly(CLOTH, [(152, 214), (150, 176), (170, 142), (212, 124), (256, 119), (300, 124), (342, 142), (362, 176), (360, 214)]).poly(LEATHER, [(154, 200), (256, 188), (358, 200), (354, 226), (300, 238), (256, 241), (212, 238), (158, 226)])
    elif f == "north": p.poly(PALE, [(150, 190), (362, 190), (368, 300), (380, 386), (318, 398), (256, 402), (194, 398), (132, 386), (144, 300)]).poly(CLOTH, [(150, 214), (150, 176), (170, 142), (212, 124), (256, 119), (300, 124), (342, 142), (362, 176), (362, 214)]).box(LEATHER, 256, 206, 214, 14, 4)
    else:
        p.poly(PALE, [(146, 196), (262, 200), (254, 262), (262, 330), (244, 390), (150, 398), (112, 384), (128, 300)]).poly(CLOTH, [(146, 214), (146, 176), (166, 142), (208, 124), (256, 119), (306, 128), (342, 152), (356, 206), (340, 214)])
        p.poly(LEATHER, [(300, 200), (356, 198), (412, 216), (424, 230), (398, 234), (340, 224), (300, 218)]).box(LEATHER, 226, 208, 156, 14, 4)


def patterned_hood(p, f):
    if f == "south":
        p.poly(CLOTH, [(256, 106), (310, 118), (356, 156), (378, 220), (384, 300), (402, 370), (376, 400), (318, 412), (256, 416), (194, 412), (136, 400), (110, 370), (128, 300), (134, 220), (156, 156), (202, 118)])
        p.disc(LEATHER, 256, 272, 178, 216).disc((0, 0, 0, 0), 256, 274, 156, 192)
    elif f == "north": p.poly(CLOTH, [(256, 106), (310, 118), (356, 156), (378, 220), (384, 300), (402, 370), (376, 402), (318, 418), (256, 424), (194, 418), (136, 402), (110, 370), (128, 300), (134, 220), (156, 156), (202, 118)])
    else:
        p.poly(CLOTH, [(236, 104), (296, 118), (342, 156), (352, 196), (322, 246), (314, 306), (336, 362), (330, 400), (250, 414), (150, 404), (106, 374), (118, 300), (118, 220), (140, 156), (182, 118)])
        p.line(LEATHER, [(344, 164), (350, 198), (321, 246), (313, 306), (332, 360)], 11)


def _straps(p, f, c, ys):
    """The straps of a mask or of lenses go round the head; behind, a buckle holds them."""
    for y in ys:
        if f == "north": p.poly(c, [(160, y - 8), (352, y - 8), (351, y + 8), (161, y + 8)]).box(BRASS, 256, y, 26, 24, 4)
        elif f == "east": p.poly(c, [(158, y - 8), (310, y - 8), (310, y + 8), (158, y + 8)])
        else: p.poly(c, [(160, y - 8), (200, y - 7), (200, y + 7), (161, y + 8)]).poly(c, [(352, y - 8), (312, y - 7), (312, y + 7), (351, y + 8)])


def sealed_mask(p, f):
    _straps(p, f, LEATHER, (228, 312))
    if f == "south": p.poly(METAL, [(200, 202), (312, 202), (332, 226), (334, 290), (316, 340), (284, 374), (228, 374), (196, 340), (178, 290), (180, 226)]).poly(GLASS, [(204, 214), (308, 214), (320, 232), (320, 272), (296, 290), (216, 290), (192, 272), (192, 232)]).disc(BRASS, 256, 330, 72).disc(DARK, 256, 330, 50)
    elif f == "east": p.poly(METAL, [(290, 202), (346, 204), (370, 232), (378, 288), (372, 344), (346, 372), (302, 364), (284, 300), (282, 240)]).poly(GLASS, [(318, 214), (346, 214), (364, 236), (370, 274), (350, 288), (316, 284), (308, 244)]).box(BRASS, 382, 328, 34, 60, 10).box(DARK, 396, 328, 12, 48, 5)


def tinkers_lenses(p, f):
    _straps(p, f, LEATHER, (238,))
    if f == "south":
        p.line(BRASS, [(222, 240), (292, 240)], 10).disc(BRASS, 220, 246, 66).disc(GLASS, 220, 246, 46).disc(BRASS, 294, 246, 58).disc(GLASS, 294, 246, 40).line(BRASS, [(334, 238), (340, 204), (316, 184)], 8).disc(BRASS, 304, 186, 44).disc(GLASS, 304, 186, 30).line(BRASS, [(184, 236), (176, 208)], 7).disc(BRASS, 176, 200, 30).disc(GLASS, 176, 200, 18)
    elif f == "east":
        p.box(BRASS, 354, 246, 34, 60, 8).box(GLASS, 372, 246, 9, 44, 4).disc(BRASS, 292, 238, 40).disc(DARK, 292, 238, 18).line(BRASS, [(292, 236), (300, 196), (338, 184)], 8).box(BRASS, 348, 184, 20, 42, 6).box(GLASS, 359, 184, 7, 30, 3)


def welding_mask(p, f):
    _straps(p, f, LEATHER, (212,))
    if f == "north": p.poly(LEATHER, [(248, 160), (264, 160), (264, 212), (248, 212)])
    elif f == "south": p.poly(METAL, [(196, 176), (316, 176), (338, 200), (338, 300), (318, 356), (290, 382), (222, 382), (194, 356), (174, 300), (174, 200)]).box(DARK, 256, 246, 126, 54, 8).box(GLASS, 256, 246, 104, 34, 5); [p.disc(BRASS, x, y, 11) for x, y in ((192, 206), (320, 206), (192, 292), (320, 292))]
    else: p.poly(METAL, [(280, 178), (344, 172), (374, 192), (390, 246), (388, 320), (368, 372), (330, 384), (300, 340), (290, 270)]).box(DARK, 384, 246, 22, 54, 6).disc(BRASS, 282, 212, 44).disc(DARK, 282, 212, 20)


def many_eyes(p, f):
    _straps(p, f, DARK, (240,))
    lens = lambda x, y, r: p.disc(METAL, x, y, r + 12).disc(DARK, x, y, r + 5).disc(BRASS, x, y, r - 4)
    if f == "north": p.poly(DARK, [(249, 162), (263, 162), (263, 240), (249, 240)])
    elif f == "south":
        p.poly(DARK, [(249, 160), (263, 160), (266, 214), (246, 214)]).poly(DARK, [(190, 218), (322, 212), (338, 236), (330, 276), (272, 284), (240, 280), (186, 278), (176, 240)])
        lens(218, 248, 48); [lens(x, y, 23) for x, y in ((276, 228), (310, 236), (270, 262), (303, 268))]; lens(248, 206, 19)
    else:
        p.poly(DARK, [(228, 158), (244, 156), (330, 196), (326, 214)]).poly(DARK, [(300, 214), (350, 206), (366, 226), (368, 272), (346, 286), (304, 274)])
        for x, y, w, h in ((372, 250, 40, 48), (364, 214, 26, 24), (378, 226, 20, 20), (366, 280, 26, 22)): p.box(METAL, x, y, w, h, 6).box(BRASS, x + w / 2 - 3, y, 8, h - 10, 3)


def scrap_mask(p, f):
    _straps(p, f, LEATHER, (224, 318))
    if f == "south":
        p.poly(METAL, [(188, 208), (236, 200), (252, 214), (300, 202), (330, 214), (336, 282), (324, 330), (302, 340), (290, 382), (262, 372), (226, 386), (208, 342), (182, 326), (176, 270)])
        p.poly(RUST, [(180, 290), (334, 296), (324, 332), (302, 340), (290, 382), (262, 372), (226, 386), (208, 342), (184, 326)]).poly(DARK, [(198, 236), (240, 242), (238, 258), (200, 254)]).poly(DARK, [(274, 242), (316, 234), (314, 252), (276, 258)])
        for x in (226, 244, 262, 280): p.box(DARK, x, 334, 7, 34, 2)
        for x, y in ((192, 222), (322, 224), (190, 308), (322, 312)): p.disc(BRASS, x, y, 11)
    elif f == "east": p.poly(METAL, [(286, 206), (350, 200), (372, 232), (384, 284), (376, 330), (380, 366), (340, 384), (302, 372), (284, 330), (278, 262)]).poly(RUST, [(281, 292), (384, 290), (376, 330), (380, 366), (340, 384), (302, 372), (284, 330)]).poly(DARK, [(334, 236), (372, 232), (378, 250), (336, 254)]); [p.disc(BRASS, x, y, 11) for x, y in ((298, 224), (298, 312))]; [p.box(DARK, x, 340, 7, 30, 2) for x in (344, 360)]


def swoop_cowl(p, f):
    if f == "south": p.poly(METAL, [(256, 112), (306, 122), (346, 154), (366, 212), (364, 300), (346, 350), (306, 378), (206, 378), (166, 350), (148, 300), (146, 212), (166, 154), (206, 122)]).poly(GLASS, [(172, 226), (256, 250), (340, 226), (344, 268), (302, 292), (256, 298), (210, 292), (168, 268)]).poly(RED, [(256, 116), (274, 160), (284, 218), (256, 246), (228, 218), (238, 160)]).poly(DARK, [(214, 318), (298, 318), (286, 356), (226, 356)])
    elif f == "north": p.poly(METAL, [(256, 112), (306, 122), (346, 154), (366, 212), (364, 300), (350, 352), (306, 382), (206, 382), (162, 352), (148, 300), (146, 212), (166, 154), (206, 122)]).poly(RED, [(248, 114), (264, 114), (270, 250), (256, 290), (242, 250)]).box(DARK, 256, 350, 150, 26, 8)
    else: p.poly(METAL, [(112, 176), (170, 134), (246, 112), (316, 130), (392, 172), (484, 226), (478, 240), (380, 236), (374, 300), (366, 350), (334, 380), (210, 384), (160, 352), (142, 290), (138, 220)]).poly(GLASS, [(300, 236), (384, 238), (378, 286), (330, 292), (296, 274)]).poly(RED, [(170, 142), (246, 118), (316, 136), (392, 178), (482, 230), (380, 212), (250, 168)]).poly(DARK, [(334, 318), (370, 314), (364, 350), (338, 358)])


def brain_link(p, f):
    shell = [(256, 112), (306, 120), (346, 150), (366, 206), (366, 296), (346, 348), (306, 380), (206, 380), (166, 348), (146, 296), (146, 206), (166, 150), (206, 120)]
    if f == "south":
        p.line(DARK, [(152, 300), (134, 336), (158, 372)], 14).line(DARK, [(360, 300), (378, 336), (354, 372)], 14).poly(PALE, shell).poly(DARK, [(178, 222), (334, 222), (340, 262), (300, 288), (284, 330), (228, 330), (212, 288), (172, 262)]).poly(GLASS, [(188, 232), (324, 232), (326, 258), (292, 274), (220, 274), (186, 258)])
        p.disc(METAL, 256, 172, 62, 56).disc(BRASS, 256, 172, 38)
        for x in (150, 362): p.box(METAL, x, 244, 24, 62, 7).box(BRASS, x, 244, 11, 28, 4)
        for x in (206, 306): p.disc(BRASS, x, 192, 15)
    elif f == "north":
        p.poly(PALE, shell).box(METAL, 256, 236, 142, 40, 8); [p.line(c, [(x, 238), (x + b, 300), (x * .7 + 77, 368)], 17) for x, b, c in ((206, -16, DARK), (239, -5, RED), (273, 5, DARK), (306, 16, BRASS))]; p.box(METAL, 256, 372, 122, 24, 6); [p.box(METAL, x, 244, 24, 62, 7) for x in (150, 362)]; [p.disc(BRASS, x, 170, 18) for x in (222, 256, 290)]
    else:
        for c, q in ((DARK, [(176, 214), (118, 246), (122, 326), (180, 366)]), (RED, [(178, 236), (140, 264), (142, 318), (184, 350)]), (BRASS, [(182, 258), (160, 282), (164, 314), (190, 332)])): p.line(c, q, 16)
        p.poly(PALE, [(262, 112), (314, 124), (350, 156), (370, 210), (372, 262), (378, 300), (366, 350), (330, 380), (206, 380), (174, 346), (160, 296), (158, 206), (176, 150), (214, 120)]).poly(DARK, [(318, 222), (374, 222), (378, 268), (362, 292), (368, 330), (336, 332), (326, 288), (306, 262)]).poly(GLASS, [(328, 232), (374, 232), (376, 260), (346, 272), (318, 258)])
        p.disc(METAL, 250, 246, 66).disc(BRASS, 250, 246, 36).disc(METAL, 336, 164, 38, 56).disc(BRASS, 344, 162, 20, 34)


def gam_cap(p, f):
    """The small steel cap of a Gamorrean guard, in the measure of the painted Gamorrean head: his own short horns stand at 200 to 228 and 284 to 312 and go into the horns of the cap, his brow begins at 196, his ears at 206.
    The horns rise over the dome: short ones on its front read as two eyes from afar."""
    horn = lambda x, y, s, k=1.: p.poly(BONE, [(x + s * a, y + b * k) for a, b in ((-17, 0), (-15, -20), (-5, -38), (12, -54), (24, -62), (27, -58), (22, -42), (19, -24), (17, 0))])
    if f == "north": horn(306, 172, 1); horn(206, 172, -1)
    if f == "south":
        p.poly(METAL, [(168, 194), (170, 172), (184, 154), (212, 142), (256, 137), (300, 142), (328, 154), (342, 172), (344, 194), (300, 187), (256, 185), (212, 187)]).poly(RUST, [(167, 197), (168, 182), (212, 174), (256, 172), (300, 174), (344, 182), (345, 197), (300, 191), (256, 189), (212, 191)])
        p.poly(RUST, [(244, 136), (268, 136), (266, 200), (256, 214), (246, 200)])
        for x, y in ((178, 188), (194, 184), (236, 181), (276, 181), (318, 184), (334, 188)): p.disc(PALE, x, y, 9)
        for x, s in ((212, -1), (300, 1)): horn(x, 182, s); p.box(METAL, x, 180, 42, 13, 6)
    elif f == "north":
        p.poly(METAL, [(166, 208), (167, 180), (180, 158), (210, 143), (256, 137), (302, 143), (332, 158), (345, 180), (346, 208), (300, 212), (256, 213), (212, 212)]).poly(RUST, [(165, 210), (165, 192), (212, 196), (256, 197), (300, 196), (347, 192), (347, 210), (300, 215), (256, 216), (212, 215)]).poly(RUST, [(244, 136), (268, 136), (269, 204), (243, 204)])
        for x, y in ((178, 201), (204, 205), (230, 206), (282, 206), (308, 205), (334, 201)): p.disc(PALE, x, y, 9)
    else:
        p.poly(METAL, [(163, 208), (161, 186), (170, 163), (190, 147), (222, 139), (256, 138), (288, 144), (312, 158), (324, 178), (327, 194), (290, 196), (240, 202), (200, 206)]).poly(RUST, [(162, 211), (161, 194), (200, 191), (240, 187), (290, 181), (324, 178), (329, 197), (290, 200), (240, 206), (200, 210)])
        p.poly(RUST, [(318, 178), (328, 178), (336, 200), (338, 212), (330, 208), (322, 194)])
        for x, y in ((174, 201), (198, 200), (222, 197), (248, 194), (274, 191), (310, 187)): p.disc(PALE, x, y, 9)
        horn(297, 180, 1); p.box(METAL, 297, 178, 42, 13, 6)


CUTS = {f.__name__: f for f in (coat_of_bags, work_apron, armoured_coat, gun_belt, spiked_jacket, collar_robe, net_shirt, slicers_vest, boiler_armour, work_frame, scrap_shoulders, claw_mantle, hand_shield, gam_leathers, gam_plate, wrap_spiral, wrap_banded, wrap_draped, wrap_segmented, malak_cape,
                               sun_cap, patterned_hood, sealed_mask, tinkers_lenses, welding_mask, many_eyes, scrap_mask, swoop_cowl, brain_link, gam_cap)}
HEAD = ("sun_cap", "patterned_hood", "sealed_mask", "tinkers_lenses", "welding_mask", "many_eyes", "scrap_mask", "swoop_cowl", "brain_link", "gam_cap")


@lru_cache(maxsize=None)
def cut(slug, body, facing, faces=False):
    p = Plan("" if slug in HEAD else body, facing, faces, SHOULDERS.get(slug, "")); CUTS[slug](p, facing); return p.done()


def shape(slug, body, facing, faces=False):
    """What the painting is fitted to. A net counts as whole cloth."""
    m = np.asarray(cut(slug, body, facing, faces))[..., 3] > 127
    return N.binary_erosion(N.binary_closing(np.pad(m, 40), iterations=14), iterations=1)[40:-40, 40:-40] if slug == "net_shirt" else m


def sheet(slugs, body, out):
    im = Image.new("RGB", (6 * 250, -(-len(slugs) // 2) * 260), (108, 108, 98)); d = ImageDraw.Draw(im)
    for i, s in enumerate(slugs):
        for k, f in enumerate(("south", "east", "north")):
            c = Image.new("RGBA", (512, 620)); man = lambda n: Image.open(HERE / "people" / n).convert("RGBA").resize((512, 512))
            c.alpha_composite(man(f"bodies/{body}_{f}.png"), (0, 108)); face = Image.new("RGBA", c.size); face.alpha_composite(man(f"man_{f}.png").resize((512, 512)), (0, 0))
            g = Image.new("RGBA", c.size); g.alpha_composite(cut(s, body, f), (0, 0 if s in HEAD else 108))
            for layer in ((face, g) if s in HEAD or f == "north" and s not in ("gun_belt", "net_shirt", "work_apron") else (g, face)): c.alpha_composite(layer)
            c = c.resize((250, 303)).crop((0, 30, 250, 286)); im.paste(c, ((i % 2) * 750 + k * 250, (i // 2) * 260), c)
        d.text(((i % 2) * 750 + 6, (i // 2) * 260 + 4), s, fill=(255, 240, 120))
    im.save(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("slug", nargs="*"); ap.add_argument("--body", default="Male"); a = ap.parse_args()
    sheet(a.slug or list(CUTS), a.body, a.out)
