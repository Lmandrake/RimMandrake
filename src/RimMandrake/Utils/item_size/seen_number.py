#!/usr/bin/env python3
"""seen_number.py: does an item of this picture stand out at this size, and how large must it be drawn.

    python3 src/RimMandrake/Utils/item_size/seen_number.py <picture.png> --feet 0.8 [--glows] [--tiny-on-purpose]

THE SEEN NUMBER = contrast x the square root of the pixels: over the pixels that the item covers on the screen, the root of the sum of the
squared colour distance (CIE Lab) between the item and the ground. It grows in step with the drawn length. Blind judges found 9 of 10
items at 38 and nearly all from 50 (fit.py). It is taken on the five grounds of the test by day, in shade and in the dark, at the
default zoom in the owner's window (38 pixels a square). The WORST of the 15 counts: an item that vanishes on one common ground vanishes.

THE SIZE. feet_to_draw: true size when the worst number is SEEN or more; else the size at which it gets there, never above the FLOOR
and never below true size. Page: design/RimMandrake/item_true_size_rule.md.
"""
import argparse

import numpy as np
from PIL import Image

FOOT = 1.15 / 1.75 * 0.3048   # one foot in squares: a person is drawn 1.15 squares tall for 1.75 m
PPC = 38                      # pixels a square: 1840 lines of his window / (2 x 24, the camera size of a new map)
SEEN = 40.0                   # the seen number at which the judges found 9 of 10
FLOOR = 1.0                   # feet: the owner's pick of Jan 1 2027; the judges found 63% of the boring items (knife, pistol, hammer) there, 96% at 1.5
STEP = 0.02                   # feet
# mean colour of each ground in the game by day (the empty scenes of shoot.py), and what shade and night leave of it
GROUNDS = {"rough stone": (72.6, 65.7, 67.0), "flagstone": (56.2, 50.8, 51.6), "sand": (123.8, 106.3, 82.7), "dark soil": (66.9, 52.7, 40.8), "tiled floor": (86.2, 86.2, 86.2)}
LIGHTS = {"day": (1, 1, 1), "shade": (.60, .60, .60), "dark": (.48, .60, .68)}


def trimmed(img):
    """The picture cut to what is visible, on a square whose side is its longest visible side."""
    a = img.convert("RGBA")
    seen = a.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
    if not seen:
        raise ValueError("nothing visible in this picture: no size can be given")
    a = a.crop(seen)
    sq = Image.new("RGBA", (max(a.size),) * 2, (0, 0, 0, 0))
    sq.paste(a, ((sq.width - a.width) // 2, (sq.height - a.height) // 2))
    return sq


def seen_numbers(img, feet, glows=False, ppc=PPC):
    """-> {(ground, light): the seen number}. `glows`: drawn at full brightness in the dark (shader TransparentPostLight, MoteGlow)."""
    sq, side = trimmed(img), feet * FOOT * ppc
    n = max(1, round(side))
    a = np.asarray(sq.convert("RGBa").resize((n, n), Image.BOX), float)
    cover, out = a[..., 3:] / 255, {}
    for ground, rgb in GROUNDS.items():
        for light, left in LIGHTS.items():
            g = np.array(rgb) * left
            d = lab(a[..., :3] * (1 if glows else np.array(left)) + g * (1 - cover)) - lab(g[None, None])
            out[ground, light] = float(np.sqrt((d ** 2).sum()) * side / n)     # side / n: the length that whole pixels round away
    return out


def feet_to_draw(img, true_feet, glows=False, tiny_on_purpose=False):
    """-> (feet, why)."""
    if tiny_on_purpose:
        return true_feet, "true size: tiny on purpose"
    if true_feet >= FLOOR:
        return true_feet, "true size: at or over the floor"
    worst = min(seen_numbers(img, true_feet, glows).values())
    if worst >= SEEN:
        return true_feet, "true size: stands out (%.0f)" % worst
    feet = true_feet          # in steps, not by one division: at 2 or 3 pixels the rounding to whole pixels moves the number by a third
    while (feet := feet + STEP) < FLOOR:
        if min(seen_numbers(img, feet, glows).values()) >= SEEN:
            return feet, "enlarged until it stands out (%.0f at true size)" % worst
    return FLOOR, "the floor: does not stand out (%.0f)" % worst


def lab(rgb):
    """sRGB 0..255 (h, w, 3) -> CIE Lab, D65."""
    c = np.asarray(rgb, float) / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    xyz = c @ np.array([[.4124564, .2126729, .0193339], [.3575761, .7151522, .1191920], [.1804375, .0721750, .9503041]]) / (.95047, 1, 1.08883)
    f = np.where(xyz > .008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def numbers_of(with_it, without, ground):
    """Candidate numbers of one item. All three are Lab pictures: the place with the item, without it, and the ground round it."""
    d = np.sqrt(((with_it - without) ** 2).sum(-1))
    mean = ground.reshape(-1, 3).mean(0)
    # an item is seen against the ground next to it, so its distance from the mean ground counts, not only from the pixel it hides
    off = np.sqrt(((with_it - mean) ** 2).sum(-1))
    unrest = float(np.sqrt(((ground - mean) ** 2).sum(-1).mean()))
    on = d > 2
    return {"sum of difference": float(d[on].sum()), "strongest pixel": float(d.max()), "pixels changed": float(on.sum()),
            "unrest": unrest, "sum over unrest": float(d[on].sum() / (unrest + 2)),
            "sum less unrest": float(np.clip(off[on] - unrest, 0, None).sum()),
            "sum less unrest, over unrest": float(np.clip(off[on] - unrest, 0, None).sum() / (unrest + 2)),
            "strongest over unrest": float(off[on].max() / (unrest + 2)) if on.any() else 0.0,
            "root sum of squares": float(np.sqrt((d[on] ** 2).sum())), "root sum sq over unrest": float(np.sqrt((d[on] ** 2).sum()) / (unrest + 2))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("picture")
    ap.add_argument("--feet", type=float, required=True, help="the true length of the longest visible side")
    ap.add_argument("--glows", action="store_true")
    ap.add_argument("--tiny-on-purpose", action="store_true")
    o = ap.parse_args()
    pic = Image.open(o.picture)
    for where, v in sorted(seen_numbers(pic, o.feet, o.glows).items(), key=lambda kv: kv[1]):
        print("%-12s %-6s %6.0f" % (*where, v))
    print("draw at %.2f feet = %.3f square; %s" % (*(lambda r: (r[0], r[0] * FOOT, r[1]))(feet_to_draw(pic, o.feet, o.glows, o.tiny_on_purpose)),))
