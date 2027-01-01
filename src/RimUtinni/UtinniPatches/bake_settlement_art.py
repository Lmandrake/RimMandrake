#!/usr/bin/env python3
"""The pictures of the settlements on the world map, from the drawings to what the game loads.
Page: design/specs/2026-12-30-world-map-settlements/boundary.md. Needs numpy, cv2 and PIL (~/.cache/wlook-venv/bin/python).

  in   design/specs/2026-12-30-world-map-settlements/assets/{towns,ground,seals}/<People>.webp and the faction icons of this mod
  out  Textures/World/RUT_Settlements/{Towns,Ground,Seals,Lamps,Signs}/<People>.png of this mod
       Textures/World/JawaFactions/<Faction>.png for the two peoples of FROM_SEAL alone; the icon of every other people is a drawing that this script reads and never writes
       src/RimMandrake/TerminalBiomes/Textures/World/RM_Settlements/Blank.png (the seal of a faction with no picture)

Lamps: red = the windows, green = their glow on the ground, blue = where the sun sparks on a roof.
Signs: white, its alpha is how brightly the sign shines in the hologram.
A changed picture goes into the art ledger with src/RimMandrake/Utils/art/land_run_art.py --apply <folder>.
"""
import os

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
IN = os.path.join(ROOT, "design/specs/2026-12-30-world-map-settlements/assets")
OUT = os.path.join(HERE, "Textures/World/RUT_Settlements")
ICON_DIR = os.path.join(HERE, "Textures/World/JawaFactions")
BLANK = os.path.join(ROOT, "src/RimMandrake/TerminalBiomes/Textures/World/RM_Settlements/Blank.png")
ICONS = dict(Hutts="HuttCartel", Junkers="Junkers", Tusken="DeepDesertTribes", Moot="JawaTradeMoot", Empire="GalacticEmpire", Hive="GeonosianHive",
             Homestead="HomesteadLeague", Blackstar="BlackstarCompany", Wildsteam="WildsteamClan", Deepwater="DeepwaterCompact",
             Helix="AscendantHelix", FreeDroids="FreeDroidEnclaves")
# the two peoples whose sign was painted again on 2026-12-31 and taken by the user (method/seals_again.py): the seal is the drawing, and the hologram and the icon of
# the faction come from it. No other people belongs here: the user put the coins of Hive, Wildsteam and Junkers back (boundary.md, "The coins are kept art"). The light where the metal of the sign begins and where it is whole; how much of its red over blue, and of its colour, counts as light
# (the shaded side of the metal is as dark as the enamel, and not of its colour)
FROM_SEAL = dict(Deepwater=(.30, .40, 1.0, 0), Helix=(.10, .22, 0, -1.0))
REACH = .432                                                                   # how far from the middle of the seal a sign reaches
WINDOWS = dict(Hutts=70, Junkers=26, Tusken=5, Moot=95, Empire=60, Hive=24, Homestead=40, Blackstar=14, Wildsteam=45, Deepwater=45, Helix=30, FreeDroids=16)
FIRES, GREEN = ("Hive", "Junkers", "Moot", "Tusken", "Wildsteam"), ("Deepwater", "FreeDroids")      # where the light of a town comes from: warm paint, or cold glass
N = 512


def smooth(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def read(p, n):
    """RGBA 0 to 1. It shrinks with its colour weighed by its cover, so no rim turns dark."""
    a = np.asarray(Image.open(p).convert("RGBA"), np.float32) / 255
    q = np.dstack([a[..., :3] * a[..., 3:], a[..., 3]])
    q = cv2.resize(q, (n, n), interpolation=cv2.INTER_AREA)
    under = cv2.resize(a[..., :3], (n, n), interpolation=cv2.INTER_AREA)        # the colour that the drawing keeps under its clear parts
    k = q[..., 3:]
    return np.dstack([np.where(k > .02, q[..., :3] / np.maximum(k, .02), under), k[..., 0]])


def write(p, a):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(p, optimize=True)


def lum(c):
    return c[..., :3] @ np.array([.299, .587, .114], np.float32)


def noise(n, seed, base):
    g = np.random.default_rng(seed)
    return sum(cv2.resize(g.normal(size=(base * 2 ** i,) * 2).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC) * .55 ** i for i in range(4))


def blur(a, s):
    return cv2.GaussianBlur(a, (0, 0), s)


def ground(k):
    """The changed ground: its rim is made soft, uneven and round, so that no yard shows the square of its picture."""
    a, seed = read(f"{IN}/ground/{k}.webp", N), sum(map(ord, k))
    y, x = (np.mgrid[0:N, 0:N].astype(np.float32) + .5) / N - .5
    d = np.hypot(x, y) + noise(N, seed, 4) * .020 + noise(N, seed + 1, 9) * .008
    a[..., 3] *= smooth(blur(a[..., 3], N * .045), .30, .92) * (1 - smooth(d, .39, .475))
    return a


def lamps(k, town):
    c, al, g = town[..., :3] * 255, town[..., 3], np.random.default_rng(sum(map(ord, k)))
    l = lum(c)
    if k in FIRES:
        w = np.clip(c[..., 0] - c[..., 2] * 1.1 - 55, 0, 200) ** 1.5 * (l > 70)
    elif k in GREEN:
        w = np.clip(c[..., 1] - c[..., 0] - 4, 0, 60) * (l > 60)
    else:
        w = np.clip(l - blur(l, N * .0063) - 10, 0, 80)
    inside = (al > .9).astype(np.float32)
    w = blur((w * inside).astype(np.float32), 1) + 1e-6 * inside
    many, pts = WINDOWS[k], []
    gap = .024 if many > 50 else .04 if many > 20 else .09
    for i in g.choice(N * N, size=6000, p=(w / w.sum()).ravel().astype(np.float64) / (w / w.sum()).astype(np.float64).sum()):
        q = np.array([i % N, i // N]) / N
        if all(np.hypot(*(q - r)) > gap for r in pts):
            pts.append(q)
        if len(pts) >= many:
            break
    y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N
    o, r = np.zeros((N, N, 3), np.float32), .0068
    for p in pts:
        d2, v = (x - p[0]) ** 2 + (y - p[1]) ** 2, g.uniform(.55, 1)
        o[..., 0] = np.maximum(o[..., 0], v * np.exp(-d2 / (2 * (r * 1.15) ** 2)))
        o[..., 1] += v * (.42 * np.exp(-d2 / (2 * (r * 2.8) ** 2)) + .13 * np.exp(-d2 / (2 * (r * 7) ** 2)))
    o[..., 1] = 1 - np.exp(-o[..., 1])
    hot = np.argwhere((l >= np.quantile(l[al > .9], .9985)) & (al > .9))
    for q in hot[g.permutation(len(hot))[:16]] / N:
        o[..., 2] = np.maximum(o[..., 2], np.exp(-((x - q[1]) ** 2 + (y - q[0]) ** 2) / (2 * .0057 ** 2)))
    P = np.array(pts)
    lee = P[np.argsort(P[:, 1] - P[:, 0])][:max(1, len(P) // 4)]                # chimneys on the side that the wind leaves by
    return o, lee


def emblem(k, n):
    """The sign of a seal alone, n x n: (its cover, its light), both 0 to 1. The enamel under it is darker than its metal, and the rim is no part of it."""
    lo, hi, warm, plain = FROM_SEAL[k]
    a = read(f"{IN}/seals/{k}.webp", 512)
    y, x = (np.mgrid[0:512, 0:512].astype(np.float32) + .5) / 512 - .5
    l = blur(lum(a), 1.3)
    c = blur(a[..., :3], 1.6)
    m = smooth(l + warm * (c[..., 0] - c[..., 2]) + plain * (c.max(-1) - c.min(-1)), lo, hi) * (1 - smooth(np.hypot(x, y), REACH - .012, REACH))
    _, part, stat, _ = cv2.connectedComponentsWithStats((m > .4).astype(np.uint8))
    m = m * (stat[part, cv2.CC_STAT_AREA] > 260) * (part > 0)                  # scratches and dust on the enamel are no part of the sign
    whole = cv2.morphologyEx((m > .4).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    m, l = m[36:476, 36:476], np.where(whole > 0, blur(l, 2), 0)[36:476, 36:476]
    return cv2.resize(m, (n, n), interpolation=cv2.INTER_AREA), np.clip(cv2.resize(l, (n, n), interpolation=cv2.INTER_AREA), 0, 1)


def icon(k):
    """The icon of the faction from its seal, as the other icons are: greys on 128 x 128, with a black line round them. The game multiplies it with the colour of the faction."""
    m, l = (cv2.copyMakeBorder(q, 9, 9, 9, 9, cv2.BORDER_CONSTANT) for q in emblem(k, 110))
    hi = np.quantile(l[m > .8], .90)
    v = np.clip(.42 + .58 * smooth(l, .45 * hi, .92 * hi), 0, 1) * smooth(m, .25, .75)
    line = cv2.dilate(smooth(m, .3, .6), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    return np.dstack([v, v, v, np.clip(blur(line, .7), 0, 1)])


def sign(k):
    n = 256
    if k in FROM_SEAL:
        m, l = emblem(k, n)
        m = m * (.45 + .55 * smooth(l, .5 * np.quantile(l[m > .8], .8), np.quantile(l[m > .8], .8)))
    elif k == "Junkers":                                                       # the skull of its icon is too small to read: the sign of its seal
        a = read(f"{IN}/seals/{k}.webp", n)
        y, x = (np.mgrid[0:n, 0:n].astype(np.float32) + .5) / n - .5
        r = np.hypot(x, y)
        l = blur(lum(a), .8)
        m = smooth(l + .6 * (a[..., 0] - a[..., 2]), .30, .52) * (1 - smooth(r, .395, .405))
        q = m[int(n * .10):int(n * .90), int(n * .10):int(n * .90)]
        _, part, stat, _ = cv2.connectedComponentsWithStats((q > .3).astype(np.uint8))
        q = q * (stat[part, cv2.CC_STAT_AREA] > n * n * .004)                   # flecks of rust round the skull are no part of the sign
        m = cv2.resize(q.astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC)
    else:
        a = np.asarray(Image.open(f"{ICON_DIR}/{ICONS[k]}.png").convert("RGBA").resize((512, 512), Image.LANCZOS), np.float32)
        l = blur(a[..., :3].mean(-1) * a[..., 3] / 255, 2)
        dim, lo, hi = (.42, 90, 230) if k in ("FreeDroids", "Homestead", "Wildsteam", "Moot", "Tusken") else (.16, 120, 230)
        m = cv2.resize(np.clip((l - 50) / 50, 0, 1) * (dim + (1 - dim) * np.clip((l - lo) / (hi - lo), 0, 1)), (n, n), interpolation=cv2.INTER_AREA)
    return np.dstack([np.ones((n, n, 3), np.float32), np.clip(m, 0, 1)])


def blank():
    """A seal with no sign: the rim of a drawn seal, and a dark worn field. The game lays the colour and the icon of the faction on it."""
    n = 256
    a = read(f"{IN}/seals/Tusken.webp", n)
    y, x = (np.mgrid[0:n, 0:n].astype(np.float32) + .5) / n - .5
    r = np.hypot(x, y)
    l = lum(a)
    f = .30 + .035 * noise(n, 5, 5) + .02 * noise(n, 6, 40)
    g = np.random.default_rng(8)
    scratch = np.zeros((n, n), np.float32)
    for _ in range(26):
        p, w = g.uniform(.1, .9, 2) * n, g.uniform(0, np.pi)
        e = p + np.array([np.cos(w), np.sin(w)]) * g.uniform(10, 60)
        cv2.line(scratch, tuple(int(v) for v in p), tuple(int(v) for v in e), float(g.uniform(.3, 1)), 1, cv2.LINE_AA)
    f += .10 * blur(scratch, .6)
    f *= 1 - .45 * smooth(r, .33, .41)                                         # the rim throws a shadow on the field
    k = smooth(r, .405, .425)
    v = f * (1 - k) + np.clip(l * 1.15, 0, 1) * k
    return np.dstack([v, v, v, a[..., 3]])


def main():
    for k in ICONS:
        t = read(f"{IN}/towns/{k}.webp", N)
        l, lee = lamps(k, t)
        write(f"{OUT}/Towns/{k}.png", t)
        write(f"{OUT}/Ground/{k}.png", ground(k))
        write(f"{OUT}/Seals/{k}.png", read(f"{IN}/seals/{k}.webp", 256))
        write(f"{OUT}/Lamps/{k}.png", l)
        write(f"{OUT}/Signs/{k}.png", sign(k))
        if k in FROM_SEAL:
            write(f"{ICON_DIR}/{ICONS[k]}.png", icon(k))
        print(k, "chimneys", " ".join("(%.2f, %.2f)" % tuple(p) for p in lee[::max(1, len(lee) // 4)][:4]))
    write(BLANK, blank())


if __name__ == "__main__":
    main()
