"""hose_game.py: the hose as FlowWorks draws it, offline. Every width is read from the mod's own Source/Hose/HoseMath.cs.

The one place that draws a laid hose, its wraps, its fittings and a reel for a picture sheet (wound.py, look.py and
PitPipes/joins.py use it). FW_MOD names the mod folder; without it the mod folder that holds this file is used.
"""
import math
import os
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.environ.get("FW_MOD", os.path.dirname(os.path.dirname(HERE)))
ART = "Textures/RimMandrake/FlowWorks/Hose"
LOOKS = ("Scrapper", "Industrial", "Modern", "Futuristic")
REEL_DRAW = 2.15            # drawSize of RM_HoseReel and its four styles (Defs/Hose)
CAP_MAX = {"Nozzle_Bare": .375, "EndCap_Bare": .344}                       # NozzleMax, EndCapMax (RM_MapComponent_Hoses.cs)
SEAT = {"Coupling_Bare": (None, -.03), "Nozzle_Bare": (.05, -.16), "EndCap_Bare": (-.10, -.15)}      # centreOff, brassFrom (DrawEnds)
WRAP_TINT = {"Scrapper": (.86, .80, .70)}                                  # HoseStyles.AgedClothWrap
SHADOW_OFF = ((.03, -.03), (.08, -.09))                                    # empty, full (the `off` of the laid hose)


@lru_cache(maxsize=None)
def rules(mod=None):
    """The width constants of HoseMath.cs, by name. A name that is gone from the file is an error, never a default."""
    with open(os.path.join(mod or MOD, "Source/Hose/HoseMath.cs"), encoding="utf-8") as src:
        text = src.read()
    out = {}
    number = r"([0-9]+(?:\.[0-9]*)?|\.[0-9]+)[fFdD]?"
    for name in ("FlatVisible", "PlumpExtra", "FlatBand", "PlumpBand", "ShadowWidthEmpty", "ShadowWidthFull", "ShadowAlphaEmpty",
                 "ShadowAlphaFull", "WrapK", "WrapLength", "JoinerWrapIn", "JoinerMesh", "JoinerFace", "PieceBand", "CouplingMax"):
        initializer = re.search(rf"\b{name}\s*=\s*([^,;]+)[,;]", text)
        if not initializer:
            raise ValueError("HoseMath.cs of %s holds no constant %s" % (mod or MOD, name))
        m = re.fullmatch(rf"{number}(?:\s*/\s*{number})?", initializer[1].strip())
        if not m or (m[2] is not None and float(m[2]) == 0):
            raise ValueError("HoseMath.cs of %s has an unsupported initializer for %s" % (mod or MOD, name))
        out[name] = float(m[1]) / float(m[2] or 1)
    return out


def visible(full, mod=None):
    """The drawn width of a hose in cells: HoseMath.VisibleWidth at the shipped settings, empty or full."""
    r = rules(mod)
    return r["FlatVisible"] + (r["PlumpExtra"] if full else 0)


def art_dir(look, mod=None):
    return os.path.join(mod or MOD, ART, "" if look == "Scrapper" else "Styles/" + look)


def load(path):
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)


def over(base, spr, x, y):
    """Lay spr (RGBA, 0-255) on base (RGB or RGBA) with its top left corner at pixel (x, y)."""
    h, w = spr.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(base.shape[1], x + w), min(base.shape[0], y + h)
    if x0 >= x1 or y0 >= y1:
        return
    s = spr[y0 - y:y1 - y, x0 - x:x1 - x]
    a = s[..., 3:] / 255
    b = base[y0:y1, x0:x1]
    if base.shape[2] == 4:
        ba = b[..., 3:] / 255
        oa = a + ba * (1 - a)
        b[..., :3] = (s[..., :3] * a + b[..., :3] * ba * (1 - a)) / np.maximum(oa, 1e-6)
        b[..., 3:] = oa * 255
    else:
        b[...] = b * (1 - a) + s[..., :3] * a


def sample(tex, u, v):
    """Bilinear read of a strip: u repeats along it, v in 0..1 across it. Colour is weighted by alpha."""
    h, w = tex.shape[:2]
    x, y = u * w - .5, np.clip(v * h - .5, 0, h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    p = tex.copy()
    p[..., :3] *= p[..., 3:] / 255
    y1 = np.minimum(y0 + 1, h - 1)
    o = (p[y0, x0 % w] * (1 - fx) + p[y0, (x0 + 1) % w] * fx) * (1 - fy) + (p[y1, x0 % w] * (1 - fx) + p[y1, (x0 + 1) % w] * fx) * fy
    o[..., :3] /= np.maximum(o[..., 3:] / 255, 1e-3)
    return o


def bezier(p, n=700):
    p = np.array(p, float)
    u = np.linspace(0, 1, n)[:, None]
    return (1 - u) ** 3 * p[0] + 3 * u * (1 - u) ** 2 * p[1] + 3 * u * u * (1 - u) * p[2] + u ** 3 * p[3]


def ribbon(path, tex, width, px, s0=.37):
    """RM_MapComponent_Hoses.Ribbon: the strip along the path, one repeat in four widths. Returns (picture, x cell, z cell of its top left).
    The strip is first made as small as it is drawn (the game's mipmaps do that), so no weave shows that the game averages away."""
    n = max(4, round(width * px))
    if n < tex.shape[0]:
        p = np.dstack([tex[..., :3] * tex[..., 3:] / 255, tex[..., 3:]])
        p = np.dstack([np.asarray(Image.fromarray(p[..., i], "F").resize((4 * n, n), Image.BOX)) for i in range(4)])
        tex = np.dstack([p[..., :3] / np.maximum(p[..., 3:] / 255, 1e-3), p[..., 3:]])
    P = np.asarray(path, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    m = width / 2 + .05
    x0, x1 = math.floor((P[:, 0].min() - m) * px) / px, math.ceil((P[:, 0].max() + m) * px) / px
    z0, z1 = math.floor((P[:, 1].min() - m) * px) / px, math.ceil((P[:, 1].max() + m) * px) / px
    nx, nz = round((x1 - x0) * px), round((z1 - z0) * px)
    X = x0 + (np.arange(nx) + .5) / px
    out = np.zeros((nz, nx, 4), np.float32)
    for r in range(nz):
        z = z1 - (r + .5) / px
        d = (X[:, None] - P[None, :, 0]) ** 2 + (z - P[None, :, 1]) ** 2
        k = d.argmin(1)
        dx, dz = X - P[k, 0], z - P[k, 1]
        along, side = dx * T[k, 0] + dz * T[k, 1], -dx * T[k, 1] + dz * T[k, 0]
        ok = (np.abs(side) < width / 2 + 1 / px) & (s[k] + along > -.5 / px) & (s[k] + along < s[-1] + .5 / px)
        if ok.any():
            q = sample(tex, 4 * s0 + (s[k] + along)[ok] / (4 * width), .5 - side[ok] / width)
            q[:, 3] *= np.clip((width / 2 - np.abs(side[ok])) * px + .5, 0, 1)
            out[r, ok] = q
    return out, x0, z1


class Scene:
    """A ground picture that hoses, fittings and reels are drawn on. Cell (0, 0) is its lower left corner."""

    def __init__(self, base, px, rows, mod=None, art=None):
        self.a, self.px, self.rows, self.mod, self.art = base.astype(np.float32), px, rows, mod, art

    def path(self, look, name):
        """A picture of the new set when it has one, else the mod's own."""
        if self.art:
            p = os.path.join(self.art, "" if look == "Scrapper" else "Styles/" + look, name + ".png")
            if os.path.exists(p):
                return p
        return os.path.join(art_dir(look, self.mod), name + ".png")

    def lay(self, im, x, z):
        over(self.a, im, round(x * self.px), round((self.rows - z) * self.px))

    def piece(self, path, c, d, sx, sz, tint=None):
        """A picture whose +X runs along d, sx cells along d and sz across it, its middle at c."""
        t = load(path)
        if tint:
            t[..., :3] *= np.array(tint, np.float32)
        h, w = t.shape[:2]
        R = (math.hypot(sx, sz) / 2) + 2 / self.px
        x0, z1 = math.floor((c[0] - R) * self.px), math.ceil((c[1] + R) * self.px)
        n = math.ceil(2 * R * self.px) + 2
        sub = 4                 # four reads a pixel each way, so a small fitting stays clean
        g = (np.arange(n * sub) + .5) / sub
        X, Z = (x0 + g)[None, :] / self.px - c[0], (z1 - g)[:, None] / self.px - c[1]
        u, v = (X * d[0] + Z * d[1]) / sx + .5, .5 - (-X * d[1] + Z * d[0]) / sz
        ok = (u > 0) & (u < 1) & (v > 0) & (v < 1)
        o = np.zeros(u.shape + (4,), np.float32)
        x, y = np.clip((u * w).astype(int), 0, w - 1), np.clip((v * h).astype(int), 0, h - 1)
        o[ok] = t[y[ok], x[ok]]
        o[..., :3] *= o[..., 3:] / 255
        o = o.reshape(n, sub, n, sub, 4).mean((1, 3))
        o[..., :3] /= np.maximum(o[..., 3:] / 255, 1e-3)
        over(self.a, o, x0, self.rows * self.px - z1)

    def hose(self, look, path, full):
        """The laid hose with its shadow, as DrawAll lays them."""
        r, vis = rules(self.mod), visible(full, self.mod)
        k = "Full" if full else "Empty"
        sh = load(os.path.join(art_dir("Scrapper", self.mod), "Strand_Shadow.png"))
        q, x, z = ribbon(np.asarray(path, float) + SHADOW_OFF[full], sh, vis * r["ShadowWidth" + k], self.px, .11)
        q[..., 3] *= r["ShadowAlpha" + k]
        self.lay(q, x, z)
        q, x, z = ribbon(path, load(self.path(look, "Strand_Plump" if full else "Strand_Flat")), vis / r["PlumpBand" if full else "FlatBand"], self.px)
        self.lay(q, x, z)

    def wrap(self, look, c, d, vis):
        r = rules(self.mod)
        self.piece(self.path(look, "Binding"), c, d, r["WrapLength"], r["WrapK"] * vis / .95, WRAP_TINT.get(look))

    def fitting(self, look, name, end, d, full):
        """RM_MapComponent_Hoses.Fitting: the working end at `end`, pointing along d, its wrap behind it."""
        r, vis = rules(self.mod), visible(full, self.mod)
        size = min(vis / r["PieceBand"], .95 * r["WrapK"] * vis / CAP_MAX.get(name, r["CouplingMax"]))
        off, brass = SEAT[name]
        off = -r["JoinerFace"] if off is None else off
        d = np.array(d, float) / np.hypot(*d)
        c = np.array(end, float) + d * off * size
        self.piece(self.path(look, name), c, d, size, size)
        self.wrap(look, c + d * (brass * size + .05 - r["WrapLength"] / 2), d, vis)

    def joiner(self, look, at, d, full):
        """Two couplings face to face, each with its wrap (a joint in the middle of a hose)."""
        r, vis = rules(self.mod), visible(full, self.mod)
        size = min(vis / r["PieceBand"], .95 * r["WrapK"] * vis / r["CouplingMax"])
        for h in (np.array(d, float), -np.array(d, float)):
            self.piece(self.path(look, "Coupling_Bare"), np.array(at) - h * r["JoinerMesh"] * size, h, size, size)
            self.wrap(look, np.array(at) - h * (r["JoinerWrapIn"] * size + r["WrapLength"] / 2), h, vis)

    def reel(self, look, name, x, z, mirror=False):
        """A reel picture, its middle at (x, z), at the reel's drawSize."""
        self.piece(self.path(look, name), (x, z), (-1, 0) if mirror else (1, 0), REEL_DRAW, REEL_DRAW * (-1 if mirror else 1))


def blur(a, r):
    return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32)
