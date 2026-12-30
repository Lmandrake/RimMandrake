#!/usr/bin/env python3
"""The colour that each land biome shows in each look of the world map, and how far the colours of two biomes that touch lie apart.
Page: design/specs/2026-12-29-world-map-look/boundary.md, promise two-biomes-that-touch-are-told-apart.

It follows GroundOf and Tone of Source/RM_WorldLooks.cs and range() and lookGrade() of RM_WorldLookGround.frag.glsl on the pictures of the
look: ground of one colour, the rock of the hills and of the mountains over it, the light of the look, the haze. A distance is CIEDE2000.
It leaves out what lies on both sides of a border alike (noise, ragged edges, the night of the planet) and the drawing of the ground, which
also tells a wood from sand: a distance here is a floor for the colour alone. The eye decides, on a picture of the game.

    python3 src/RimMandrake/BiomesShell/world_look_colours.py                    each pair that touches, its distance in each look
    python3 src/RimMandrake/BiomesShell/world_look_colours.py --touch <dump>     write the list of pairs again from a dump of the planet
                                                                                 (a folder of src/RimMandrake/Utils/maptable/game.py)
"""
import argparse
import functools
import io
import json
import os
import struct
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PICS = os.path.join(HERE, "Textures", "World", "Looks")
TABLE = os.path.join(HERE, "WorldLooks", "looks.xml")
TOUCH = os.path.join(ROOT, "design", "specs", "2026-12-29-world-map-look", "touching_biomes.json")
KINDS = {"flat": 1, "small hills": 2, "large hills": 3, "mountains": 4}      # the ground that is judged, and its Hilliness in the game
SMALL = 128
# The floors, read from pictures of 2026-12-30. On hills and mountains both biomes wear the same drawn rock, so only colour tells them apart: the user
# could not tell the Blue Desert from the Umbra there (3.5 on hills, 0.4 on mountains, From orbit), pairs at 7.9 and 8.1 still ran together, and
# pairs at 9.0 to 9.9 were seen at a glance. Flat land, and woods on any land, show a drawing of their own: there 1.9 to 3.5 ran together and 5.8 to 6.2 did not.
# Two dark grounds need more, for the haze and the night take most of what is left: in the game the Abyss and the Sump ran together at 7.5 (Low sun)
# and 9.2 (Painted relief) on flat land and were told apart at 11.8 (From orbit).
ROCK_FLOOR, DRAWN_FLOOR, DARK_FLOOR = 8.5, 5.5, 11.0
WOODS, DARK = 0.9, 45.0      # the share of woods, and the lightness (Lab L) under which a ground is dark


# ---------------------------------------------------------------- colour
def lab(rgb):
    """sRGB of 0 to 1 -> CIE Lab (D65)."""
    c = np.asarray(rgb, float)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    t = c @ np.array([[0.4124564, 0.2126729, 0.0193339], [0.3575761, 0.7151522, 0.1191920], [0.1804375, 0.0721750, 0.9503041]]) / [0.95047, 1.0, 1.08883]
    t = np.where(t > 216 / 24389, np.cbrt(t), (24389 / 27 * t + 16) / 116)
    return np.stack([116 * t[..., 1] - 16, 500 * (t[..., 0] - t[..., 1]), 200 * (t[..., 1] - t[..., 2])], -1)


def apart(one, two):
    """CIEDE2000 of two Lab colours: 1 is just seen side by side, 10 is seen at a glance."""
    (l1, a1, b1), (l2, a2, b2) = one, two
    m = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    g = 1.5 - 0.5 * np.sqrt(m ** 7 / (m ** 7 + 25.0 ** 7))
    c1, c2 = np.hypot(a1 * g, b1), np.hypot(a2 * g, b2)
    h1, h2 = np.degrees(np.arctan2(b1, a1 * g)) % 360, np.degrees(np.arctan2(b2, a2 * g)) % 360
    dh = 0 if c1 * c2 == 0 else (h2 - h1 + 180) % 360 - 180
    h = h1 + h2 if c1 * c2 == 0 else (h1 + dh / 2) % 360
    l, c = (l1 + l2) / 2, (c1 + c2) / 2
    t = 1 - 0.17 * np.cos(np.radians(h - 30)) + 0.24 * np.cos(np.radians(2 * h)) + 0.32 * np.cos(np.radians(3 * h + 6)) - 0.20 * np.cos(np.radians(4 * h - 63))
    dl = (l2 - l1) / (1 + 0.015 * (l - 50) ** 2 / np.sqrt(20 + (l - 50) ** 2))
    dc, dhh = (c2 - c1) / (1 + 0.045 * c), 2 * np.sqrt(c1 * c2) * np.sin(np.radians(dh) / 2) / (1 + 0.015 * c * t)
    turn = -np.sin(np.radians(60 * np.exp(-((h - 275) / 25) ** 2))) * 2 * np.sqrt(c ** 7 / (c ** 7 + 25.0 ** 7))
    return float(np.sqrt(dl ** 2 + dc ** 2 + dhh ** 2 + turn * dc * dhh))


# ---------------------------------------------------------------- the pictures and the table
@functools.lru_cache(maxsize=None)
def picture(look, name):
    """A picture of a look as the small copy inside its .dds, SMALL px wide, red green blue alpha of 0 to 1. None where the look has no such file."""
    path = os.path.join(PICS, look, name + ".dds")
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as fh:
        file = fh.read()
    head, (high, wide), size, at = bytearray(file[:128]), struct.unpack("<II", file[12:20]), 8 if file[84:88] == b"DXT1" else 16, 128
    while wide > SMALL:
        at, high, wide = at + (wide + 3) // 4 * ((high + 3) // 4) * size, high // 2, wide // 2
    head[12:20], head[28:32] = struct.pack("<II", high, wide), struct.pack("<I", 1)
    return np.asarray(Image.open(io.BytesIO(bytes(head) + file[at:at + (wide + 3) // 4 * ((high + 3) // 4) * size])).convert("RGBA"), float) / 255


def three(text, by=1.0):
    return np.array([float(x) for x in text.split(",")]) / by


def num(node, key, otherwise=None):
    v = None if node is None else node.get(key)
    if v is None and otherwise is None:
        raise ValueError("<%s> has no %s" % ("nothing" if node is None else node.tag, key))
    return float(otherwise if v is None else v)


def step(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def light(c):
    return c.mean(-1, keepdims=True)


def ground(look, def_name):
    """GroundOf: (the mean colour of the ground as drawn, the colour of its rock, how far the rock takes it)."""
    key, node = look.get("key"), look.find("biome[@def='%s']" % def_name)
    if node is None:
        raise ValueError("%s has no row for %s" % (key, def_name))
    own = picture(key, "Ground/" + def_name)
    p = own if own is not None else picture(key, "Ground/" + node.get("uses", "RM_Rockland"))
    p = p if p is not None else picture(key, "Ground/RM_Rockland")
    tint, mix = (node.get("tint"), num(node, "mix", 0.95)) if own is not None else (node.get("colour"), 0.95)
    mean = p[..., :3].mean((0, 1))
    seen = mean if tint is None else mean * (1 - mix + mix * three(tint, 255) / np.maximum(0.02, mean))
    return (seen, seen, num(look.find("relief"), "groundTone")) if node.get("rock") is None else (seen, three(node.get("rock"), 255), num(node, "rockMix", 0.7))


def graded(look, c, woods):
    """lookGrade of RM_WorldLookShared.glsl."""
    n = look.find("grade")
    dark = three(n.get("dark"))
    dark = dark + (1 - dark) * 0.65 * woods
    g = light(c)
    c = np.maximum((g + (c - g) * num(n, "saturation") - 0.5) * num(n, "contrast") + 0.5, 0) * num(n, "gain")
    c = c * np.maximum(light(c), 0.004) ** (num(n, "depth") - 1) + num(n, "lift")
    c = c * (dark + (three(n.get("cast")) - dark) * step(0.08, 0.52, light(c)))
    l, k = light(c), 0.58
    return np.clip(np.where(l > k, c * (k + (0.92 - k) * (1 - np.exp((k - l) / (0.92 - k)))) / np.maximum(l, 1e-6), c), 0, 1)


@functools.lru_cache(maxsize=None)
def patches():
    """24 values that stand for all of the noise that lays the snow in patches (dusting() of the shader): three smooth noises of -1 to 1, read at 4,000
    places of one seed."""
    r = np.random.default_rng(1)

    def smooth():
        f = r.random((4000, 3))
        f = f * f * (3 - 2 * f)
        v = r.random((4000, 2, 2, 2)) * 2 - 1
        for k in range(2, -1, -1):
            at = f[:, k].reshape((-1,) + (1,) * k)
            v = v[..., 0] * (1 - at) + v[..., 1] * at
        return v
    return np.quantile(0.5 + 0.5 * (0.60 * smooth() + 0.45 * smooth() + 0.25 * smooth()), (np.arange(24) + 0.5) / 24)


def frost_of(look, heat):
    """RM_ThinSnow.Cold: 0 where the mean temperature is too warm for snow, 1 on the coldest land."""
    n = look.find("snow")
    x = min(1, max(0, (num(n, "from") - heat) / (num(n, "from") - num(n, "full"))))
    return x * x * (3 - 2 * x)


def dusting(look, ranges, lit, frost, strength):
    """drifts() and dusting() of the shader: the mean share of the ground that the snow hides. ranges = [(how much of a range lies there, its heights)],
    lit = the light on the land. The streaks of the wind are left out: they take away as much as they give."""
    n = look.find("snow")
    cover, bare, flat = (num(n, x) for x in ("cover", "bare", "flat"))
    drift = slab = np.zeros((SMALL, SMALL, 1))
    for al, high in ranges:
        al, rise = step(0.15, 0.75, al), high - np.roll(high, 1, 1)
        here = 1.05 * step(0, 0.22, -rise) + 0.50 * step(0.55, 0.95, high) + 0.30 * (1 - step(0.08, 0.32, high)) - 0.55 * step(0, 0.18, rise)
        drift, slab = drift + (np.clip(here, 0, 1) - drift) * al, slab + (1 - slab) * al
    where = step(bare - 0.3, bare + 0.3, patches() + 0.45 * (np.sqrt(frost) - 1) + 0.16 * (strength - 1))
    much = np.minimum((flat * 0.5 * (1 - slab) + 0.7 * drift * slab) * where * cover * strength, 0.92)
    return np.clip(much + 2.8 * much * (1 - much) * 2.6 * slab * (lit - 1), 0, 0.92).mean(-1, keepdims=True) * step(0, 0.12, frost)


def shown(look, def_name, high, frost=0.0, strength=0.0):
    """The mean Lab colour of land of one biome where the whole land is this high (1 flat, 2 small hills, 3 large hills, 4 mountains, 5 impassable),
    under the thin snow of this frost (frost_of) and this strength of Mod Settings."""
    key, r, node = look.get("key"), look.find("relief"), look.find("biome[@def='%s']" % def_name)
    seen, rock, mix = ground(look, def_name)
    woods = num(node, "woods", 0)
    img, ranges, lit = np.broadcast_to(seen, (SMALL, SMALL, 3)), [], 1.0
    for part, name, turn in (("hills", "Hills", 0), ("mountains", "Mountains", SMALL // 3)):
        n = look.find(part)
        amount = num(n, "h%d" % high, 0 if high == 1 else None)
        if amount <= 0.02:
            continue
        pic = picture(key, name)
        mean = pic[..., :3].mean((0, 1))
        pic = np.roll(pic, turn, 1)                                                   # the two ranges do not lie on each other in the game
        al = step(num(r, "start"), num(r, "full"), amount * (1 + num(r, "heightShare") * (pic[..., 3:] - 0.5) * 2)) * num(r, "strength")
        ranges.append((al, pic[..., 3:]))
        sh, bare = np.clip(light(pic[..., :3]) / max(mean.mean(), 0.01), 0.25, 1.9), step(0.40, 0.72, amount)
        img = img * (1 + (sh - 1) * al * max(woods, 1 - bare) * num(r, "woodsShade"))
        al = al * bare * (1 - woods * (1 - num(n, "bareInWoods") * step(0.75, 1.15, amount * (0.35 + pic[..., 3:]))))
        tone = 1 - mix + mix * rock / np.maximum(0.02, mean)
        crest = num(r, "crest") * step(1.05, 1.7, sh)
        img = img + (pic[..., :3] * (tone * (1 - crest) + tone.mean() * 1.15 * crest) - img) * al
        lit = lit + (sh - lit) * al
    if frost > 0 and strength > 0:
        img = img + (three(look.find("snow").get("colour"), 255) * np.clip(0.35 + 0.65 * lit, 0.35, 1.15) - img) * dusting(look, ranges, lit, frost, strength)
    img, haze = graded(look, img, woods), look.find("dust")
    if haze is not None:
        much = num(haze, "strength") * num(haze, "flat" if high == 1 else "small" if high == 2 else "high") * 0.5 * (1 - 0.8 * woods)     # the banks cover about half
        img = img + (three(haze.get("colour"), 255) - img) * much
    return lab(img).mean((0, 1))


# ---------------------------------------------------------------- the pairs that touch
def kind_of(one, two):
    """The kind of ground of a border, by the higher of its two tiles. Impassable ground (5) is drawn as mountains."""
    return list(KINDS)[min(max(one.hills, two.hills, 1), 4) - 1]


def touching(planet, seas):
    """{"A B": {"flat": n, "small hills": n, ..., "heat": {"flat": C, ...}}}: the borders between tiles of two land biomes, by the higher of the two
    tiles, and the mean temperature that nine in ten of them do not fall under: the ground where the thin snow lies thickest."""
    out, cold = {}, {}
    for t, one in planet.tiles.items():
        for n in planet.near(t):
            two = planet.tiles[n]
            if n > t and one.biome != two.biome and one.biome not in seas and two.biome not in seas:
                row = out.setdefault(" ".join(sorted((one.biome, two.biome))), dict.fromkeys(KINDS, 0))
                row[kind_of(one, two)] += 1
                cold.setdefault(id(row), {}).setdefault(kind_of(one, two), []).append((one.heat + two.heat) / 2)
    for row in out.values():
        row["heat"] = {k: round(float(np.percentile(cold[id(row)][k], 10)), 1) for k in KINDS if row[k]}
    return out


def readings(table, touch):
    """[(look, one biome, the other, kind of ground, borders, distance, floor)] of each pair, on each kind of ground on which it touches."""
    out = []
    for look in table.findall("look"):
        seen = {(b, k): shown(look, b, h) for b in {b for pair in touch for b in pair.split()} for k, h in KINDS.items()}
        out += [(look.get("key"), a, b, k, touch[pair][k], apart(seen[a, k], seen[b, k]), floor(look, a, b, k, max(seen[a, k][0], seen[b, k][0])))
                for pair in touch for a, b in [pair.split()] for k in KINDS if touch[pair][k]]
    return out


def floor(look, one, two, kind, lighter):
    """The distance that two biomes need on this kind of ground, where the lighter of the two shows this lightness."""
    if min(num(look.find("biome[@def='%s']" % b), "woods", 0) for b in (one, two)) >= WOODS:
        return DRAWN_FLOOR
    if lighter < DARK:
        return DARK_FLOOR
    return DRAWN_FLOOR if kind == "flat" else ROCK_FLOOR


def alike(table, touch):
    """The readings under their floor."""
    return [r for r in readings(table, touch) if not r[5] >= r[6]]


def under_snow(table, touch):
    """[(look, one biome, the other, kind of ground, [(distance, floor) at no, thin and the most snow])] of each border that is cold enough for snow."""
    def read(look, a, b, kind, frost, strength):
        one, two = (shown(look, x, KINDS[kind], frost, strength) for x in (a, b))
        return apart(one, two), floor(look, a, b, kind, max(one[0], two[0]))
    out = []
    for look in table.findall("look"):
        for pair, row in touch.items():
            for kind, heat in row.get("heat", {}).items():
                frost, (a, b) = frost_of(look, heat), pair.split()
                if frost > 0:
                    out.append((look.get("key"), a, b, kind, [read(look, a, b, kind, frost, s) for s in (0, 1, 2)]))
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--touch", metavar="DUMP")
    a.add_argument("--table", default=TABLE)
    a = a.parse_args()
    if a.touch:
        sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils", "maptable"))
        import planet as P
        rows = touching(P.read_dump(a.touch), P.SEAS)
        with open(TOUCH, "w", encoding="utf-8") as fh:
            fh.write("{\n%s\n}\n" % ",\n".join('  "%s": %s' % (k, json.dumps(rows[k])) for k in sorted(rows)))
        print("%d pairs of land biomes touch: %s" % (len(rows), TOUCH))
        return 0
    with open(TOUCH, encoding="utf-8") as fh:
        touch = json.load(fh)
    table = ET.parse(a.table).getroot()
    for r in sorted(readings(table, touch), key=lambda r: r[5]):
        look, one, two, kind, borders, far, need = r
        print("%5.1f  %-7s %-11s %4d borders  %s, %s%s" % (far, look, kind, borders, one, two, "" if far >= need else "   UNDER THE FLOOR of %.1f" % need))
    return 0


if __name__ == "__main__":
    sys.exit(main())
