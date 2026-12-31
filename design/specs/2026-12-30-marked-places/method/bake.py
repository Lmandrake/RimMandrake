"""bake.py - the painted signs of the marked places, from the sheets of the picture model (assets/sheet.webp, assets/spent.webp, assets/sarlacc.webp and assets/kiln.webp).

  python3 bake.py --out DIR            writes DIR/<picture>.png and <picture>_Spent.png
  python3 bake.py --install            installs them in the mods through the art ledger

A sheet has sixteen things in four rows of four, in the order of prompts.py. This program cuts each one out, lets its foot thin out into the land and lays
one soft shadow to the right, away from the light that the whole map has (the mountain Cloudthief: method/summit.py of the world map look). A kind that is
never spent has no spent picture. The living and the dead sarlacc have a sheet of their own, and their landmark icons (four of each on one picture) come from it too. So does the glassed crater of the Kiln. Page: ../boundary.md. The pictures are this program and the two sheets; nobody edits them by hand.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
SRC = os.path.join(ROOT, "src")
sys.path.insert(0, HERE)
from prompts import KINDS  # noqa: E402

N, MIDX, MIDY, BOX = 384, 0.40, 0.50, 0.70      # the picture; where the middle of the thing stands on it; its cell in shares of the picture: the same numbers as in RM_PlaceSigns.cs
DARK = (20, 15, 16)                             # the colour of a shadow
# how high a thing stands over its ground: a long shadow or a short one
TALL = dict(LaunchSite=0.35, OldVault=0.5, OldGarrison=0.5, FuelWorks=0.8, OldHarbor=0.45, OldQuarry=0.12, Uplink=0.9, JunkField=0.55, Ruins=0.55, OldVent=0.6, Oasis=0.16, GiantBones=0.55,
            GreatCavern=0.75, RichLode=0.7, Sarlacc=0.3, DeadSarlacc=0.06)
STEAM = {"OldVent": 0.36}                       # the upper share of the cell that throws no shadow
NEVER = ("Oasis", "GreatCavern", "DeadSarlacc", "OldVent")      # never spent
HOME = {"Sarlacc": "RimStarWars/SWBestiary/Textures/World/RSW_Marks", "DeadSarlacc": "RimStarWars/SWBestiary/Textures/World/RSW_Marks"}      # the beast's own mod ships its signs
PAIR = {"Sarlacc": 0.76, "DeadSarlacc": 0.62}                   # on assets/sarlacc.webp, left and right: how wide each is on its picture. The tongues of the living one reach past its box
KILN_WIDE = 0.80                                                # how wide the crater of the Kiln is on its picture: the widest sign, for it took a whole town
ICONS = ("RimStarWars/SWBestiary/Textures/World/Landmarks", "RimUtinni/AshkarrLandmarkArt/Textures/World/Landmarks/Ashkarr")      # RSW_Sarlacc and RSW_DeadSarlacc, in both
TURNS = (-13, 6, 15, -4)                        # degrees: the four icons of one landmark; more would turn the light
MARKS = "RimMandrake/TerminalBiomes/Textures/World/RM_Marks"


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def cut(sheet):
    """The sixteen things: each keeps the pieces whose middle lies in its cell, so a thing that reaches over the line of its cell is whole."""
    a = np.asarray(sheet.convert("RGBA")).astype(float)
    solid = nd.binary_opening(a[..., 3] > 60, iterations=1) | (a[..., 3] > 200)
    label, n = nd.label(solid, np.ones((3, 3)))
    size = nd.sum(solid, label, range(1, n + 1))
    mid = nd.center_of_mass(solid, label, range(1, n + 1))
    cell = a.shape[0] / 4
    out = []
    for i in range(16):
        cy, cx = i // 4, i % 4
        mine = [k + 1 for k in range(n) if size[k] > 25 and int(mid[k][0] // cell) == cy and int(mid[k][1] // cell) == cx]
        keep = nd.binary_dilation(np.isin(label, mine), iterations=2)
        c = a.copy()
        c[..., 3] = np.where(keep, 255 * smooth(70, 215, a[..., 3]), 0)
        pad = 30
        big = np.zeros((a.shape[0] + 2 * pad, a.shape[1] + 2 * pad, 4))
        big[pad:-pad, pad:-pad] = c
        x0, y0 = int(round(cx * cell)), int(round(cy * cell))
        out.append(big[y0:y0 + int(cell) + 2 * pad, x0:x0 + int(cell) + 2 * pad])
    return out, int(cell), 30


def blur(m, r):
    return nd.gaussian_filter(m, r)


def hollow(piece):
    """The dead one is a hole that the sand fills, not a shell on the sand: dark in its middle, only the teeth catch the light, and its rim runs out into the land."""
    whole = nd.binary_fill_holes(nd.binary_closing(piece[..., 3] > 127, iterations=12))
    way = nd.distance_transform_edt(whole)
    light = piece[..., :3] @ [0.3, 0.59, 0.11]
    dark = 0.74 * smooth(0.18, 0.75, blur(way, 6) / way.max()) * (1 - 0.8 * smooth(150, 200, light))
    piece[..., :3] *= (0.92 * (1 - dark))[..., None]
    piece[..., 3] *= smooth(0.0, 0.10, way / way.max())
    return piece


def one(name, turn=0):
    """A sarlacc or the crater of the Kiln from its own sheet, in the middle of a square: (piece, the cell that paint() scales by)."""
    if name in PAIR:
        sheet = Image.open(os.path.join(HERE, "..", "assets", "sarlacc.webp")).convert("RGBA")
        half, i = sheet.width // 2, list(PAIR).index(name)
        im = sheet.crop((i * half, 0, (i + 1) * half, sheet.height))
    else:
        im = Image.open(os.path.join(HERE, "..", "assets", "kiln.webp")).convert("RGBA")
    if turn:
        im = im.rotate(turn, Image.BICUBIC, expand=True)
    a = np.asarray(im).astype(float).copy()
    label, n = nd.label(a[..., 3] > 60, np.ones((3, 3)))
    big = nd.binary_dilation(label == 1 + int(np.argmax(nd.sum(label > 0, label, range(1, n + 1)))), iterations=2)
    a[..., 3] = np.where(big, 255 * smooth(40, 215, a[..., 3]), 0)
    ys, xs = np.where(a[..., 3] > 127)
    wide = xs.max() - xs.min()
    side = int(max(wide, ys.max() - ys.min())) + 40
    out = np.zeros((side, side, 4))
    thing = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    y, x = (side - thing.shape[0]) // 2, (side - thing.shape[1]) // 2
    out[y:y + thing.shape[0], x:x + thing.shape[1]] = thing
    return (hollow(out) if name == "DeadSarlacc" else out), wide * BOX / PAIR.get(name, KILN_WIDE)


def paint(piece, cell, pad, tall, steam, seed, thin=True, fringe=0, funnel=0):
    """One thing on its transparent picture. thin: its foot gives way to the land; not for one whose arms lie over its foot.
    fringe: so many dots of damp ground and sparse grass run out from it into the land (an oasis).
    funnel: the land sinks toward it from so many of its half widths (a living sarlacc): it is dark all round, most on the slope that turns from the light, and sand has run over the rim of the mouth between the tongues."""
    k = N * BOX / cell
    side = int(round(piece.shape[0] * k))
    pre = piece.copy()
    pre[..., :3] *= piece[..., 3:] / 255                                      # the colour of the edge comes from the thing alone
    pre = np.stack([np.asarray(Image.fromarray(pre[..., i].astype("f4")).resize((side, side), Image.LANCZOS)) for i in range(4)], -1)
    al = np.clip(pre[..., 3], 0, 255)
    rgb = np.clip(pre[..., :3] / np.maximum(al[..., None], 1) * 255, 0, 255)
    full = np.zeros((N + 200, N + 200, 4))
    x, y = int(round(N * MIDX - side / 2)) + 100, int(round(N * MIDY - side / 2)) + 100
    full[y:y + side, x:x + side, :3] = rgb
    full[y:y + side, x:x + side, 3] = al
    al, rgb = full[..., 3] / 255, full[..., :3]
    ys, xs = np.where(al > 0.5)
    top, low, left, right = ys.min(), ys.max(), xs.min(), xs.max()

    # its foot: from the lower and the side edge inward the rubble gives way to the land, in patches and not in a line
    r = np.random.default_rng(seed)
    rough = sum(w * nd.zoom(r.random((n, n)), al.shape[0] / n, order=1, mode="nearest") for n, w in ((36, 0.5), (90, 0.3), (190, 0.2)))
    under = np.cumsum((al > 0.5)[::-1], 0)[::-1] > 0                           # everything over the lowest edge of each column
    inward = nd.distance_transform_edt(np.pad(under, 1))[1:-1, 1:-1]
    foot = smooth(0.40, 0.72, (np.arange(al.shape[0])[:, None] - top) / max(low - top, 1))
    keep = smooth(0.0, 1.0, (inward - 26 * (rough - 0.18)) / 9)
    if thin:
        al = al * (1 - foot * (1 - keep))

    if funnel:                                                                     # sand has run over the rim of its mouth, but not over the tongues
        yy, xx = np.mgrid[0:al.shape[0], 0:al.shape[1]].astype(float)
        cy, cx, body = N * MIDY + 100, N * MIDX + 100, N * BOX * 0.27              # the mouth without its tongues
        way = np.hypot(yy - cy, xx - cx)
        tongue = np.clip(blur(((rgb[..., 0] - rgb[..., 1] > 62) & (rgb[..., 1] < 84)).astype(float), 5) * 2.6 - 0.7, 0, 1)
        tongue = np.maximum(tongue, smooth(1.17, 1.28, way / body))               # past the rim there is nothing but tongues
        al = al * (1 - smooth(0.80, 1.05, way / body + 0.60 * (rough - 0.5)) * (1 - tongue))

    if steam:                                                                      # the plume thins out into the air: on the sheet its top ends in a straight line
        up = np.clip((np.arange(al.shape[0])[:, None] - top) / (steam * (low - top)), 0, 1)
        al = al * smooth(0.10, 0.75, up + 0.9 * (rough - 0.5) * (1 - up))

    # its shadow: each part of the thing throws one to the right, the farther the higher it stands
    solid = np.where(np.arange(al.shape[0])[:, None] > top + steam * (low - top), al, 0)
    base = low - 0.22 * (low - top)
    shade, near = np.zeros_like(al), np.zeros_like(al)
    steps = 26
    for s in range(1, steps + 1):
        t = s / steps
        part = nd.shift(solid, (0.42 * t * tall * (low - top) * 0.45, t * tall * 0.62 * (low - top)), order=1)      # y down, x right
        high = np.clip((base - np.arange(al.shape[0]) + 0.19 * t * tall * (low - top)) / max(base - top, 1), 0, 1)[:, None]
        part = part * (t <= high + 0.12)                                       # only a part that is high throws a shadow so far
        shade = np.maximum(shade, blur(part, 1.5 + 5 * t) * (0.80 - 0.42 * t))
    near = blur(nd.shift(solid, (4, 7), order=1), 6) * 0.62 + blur(solid, 14) * 0.30
    dark = 1 - (1 - np.clip(shade, 0, 1)) * (1 - np.clip(near, 0, 1))
    edge = np.minimum(np.minimum(np.arange(N + 200) - 100, N + 99 - np.arange(N + 200)), 14) / 14
    dark = dark * np.clip(edge, 0, 1)[None, :] * np.clip(edge, 0, 1)[:, None] * 0.86

    if funnel:
        way = way * (0.93 + 0.14 * rough)
        slope = np.clip(1 - (way - body) / (body * funnel), 0, 1) ** 1.5
        turned = 0.5 - 0.5 * ((yy - cy) + (xx - cx)) / np.maximum(1.4143 * np.hypot(yy - cy, xx - cx), 1)      # 1 at the upper left
        dark = 1 - (1 - dark) * (1 - slope * (0.44 + 0.16 * turned))
    if fringe:
        dark = dark * 0.72
        far = nd.distance_transform_edt(al < 0.5)
        clump = np.clip((rough - 0.30) * 3.2, 0, 1)                                # it runs out farther in some places than in others
        soft = smooth(0, 1, 1 - far / (fringe * (0.25 + 1.15 * clump) + 1))
        fine = nd.zoom(r.random((250, 250)), al.shape[0] / 250, order=1, mode="nearest")
        grass = soft * (0.30 + 0.50 * smooth(0.45, 0.80, fine)) * np.clip(edge, 0, 1)[None, :] * np.clip(edge, 0, 1)[:, None]
        green = np.array([104.0, 94, 54]) * (0.72 + 0.5 * fine)[..., None]
        al = np.minimum(al, 1 - 0.85 * smooth(0, 1, 1 - nd.distance_transform_edt(al > 0.5) / 5) * (fine > 0.5))      # the leaves at its edge stand apart
        both = al + (1 - al) * grass
        rgb = (rgb * al[..., None] + green * ((1 - al) * grass)[..., None]) / np.maximum(both, 1e-3)[..., None]
        al = both

    cover = al + (1 - al) * dark
    c = np.where(cover[..., None] > 1e-3, (rgb * al[..., None] + np.array(DARK) * ((1 - al) * dark)[..., None]) / np.maximum(cover, 1e-3)[..., None], DARK)
    o = np.dstack([np.clip(c, 0, 255), 255 * cover])[100:100 + N, 100:100 + N]
    return Image.fromarray(np.round(o).astype("uint8"), "RGBA")


def pictures():
    """{where in src: picture}"""
    out = {}
    for state, sheet in (("", "sheet"), ("_Spent", "spent")):
        cells, cell, pad = cut(Image.open(os.path.join(HERE, "..", "assets", sheet + ".webp")))
        for i, name in enumerate(KINDS):
            if state and name in NEVER:
                continue
            if name in PAIR:
                continue
            out["%s/%s%s.png" % (HOME.get(name, MARKS), name, state)] = paint(cells[i], cell, pad, TALL[name] * (0.8 if state else 1), STEAM.get(name, 0) if not state else 0, i, fringe=36 if name == "Oasis" else 0)
    for name in PAIR:
        piece, cell = one(name)
        out["%s/%s.png" % (HOME[name], name)] = paint(piece, cell, 0, TALL[name], 0, 1, thin=name != "Sarlacc", funnel=0.75 if name == "Sarlacc" else 0)
        if name == "DeadSarlacc":                                              # the living one that the clan has killed: the same ruin, cold and grey, and no tongue is left
            piece, cell = one(name, -28)
            grey = piece[..., :3] @ [0.3, 0.59, 0.11]
            piece[..., :3] = (grey[..., None] * 0.3 + piece[..., :3] * 0.7) * [0.76, 0.80, 0.92]
            out["%s/Sarlacc_Spent.png" % HOME[name]] = paint(piece, cell, 0, TALL[name], 0, 7)
        icons = Image.new("RGBA", (1024, 1024))
        for i, turn in enumerate(TURNS):
            piece, cell = one(name, turn)
            sign = paint(piece, cell, 0, TALL[name], 0, 2 + i, thin=name != "Sarlacc", funnel=0.75 if name == "Sarlacc" else 0).resize((512, 512), Image.LANCZOS)
            middle = Image.new("RGBA", (512, 512))
            middle.paste(sign, (round(512 * (0.5 - MIDX)), 0))
            icons.paste(middle, (512 * (i % 2), 512 * (i // 2)))
        for folder in ICONS:
            out["%s/RSW_%s.png" % (folder, name)] = icons
    piece, cell = one("GlassedCrater")
    out[MARKS + "/GlassedCrater.png"] = paint(piece, cell, 0, 0.10, 0, 11, thin=False)
    icons = Image.new("RGBA", (1024, 1024))
    for i, turn in enumerate(TURNS):
        piece, cell = one("GlassedCrater", turn)
        middle = Image.new("RGBA", (512, 512))
        middle.paste(paint(piece, cell, 0, 0.10, 0, 12 + i, thin=False).resize((512, 512), Image.LANCZOS), (round(512 * (0.5 - MIDX)), 0))
        icons.paste(middle, (512 * (i % 2), 512 * (i // 2)))
    out["RimUtinni/AshkarrLandmarkArt/Textures/World/Landmarks/Ashkarr/RUT_Kiln.png"] = icons
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--only", help="only the pictures whose path has this word")
    a = ap.parse_args()
    made = {p: im for p, im in pictures().items() if not a.only or a.only in p}
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        for p, im in made.items():
            im.save(os.path.join(a.out, os.path.basename(p)))
    if a.install:
        sys.path.insert(0, os.path.join(SRC, "RimMandrake", "Utils", "art"))
        import artledger
        for p, im in made.items():
            artledger.install_image(os.path.join(SRC, p), im, reason="script:design/specs/2026-12-30-marked-places/method/bake.py the painted signs of the marked places")
    print(len(made), "pictures")


if __name__ == "__main__":
    main()
