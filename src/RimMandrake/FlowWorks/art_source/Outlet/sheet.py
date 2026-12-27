"""sheet.py <out.png>: the sheet for the user: outlet and intake in the four looks, joined to their own pipe, large and small.
sheet.py --judge <dir>: per new look two pictures without names (<Look>_large.png, <Look>_small.png) for a fresh judge.

The pipe is the look's own atlas tile as the game shows it (the middle 3/4 of a tile fills a cell), and a pipe from the south is
drawn over the capped front as the game draws it: atlas() and socket_piece() of ../PumpOblique/v2/joined.py."""
import argparse
import functools
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../PumpOblique/v2"))
import joined
from joined import pump
atlas, socket_piece = functools.lru_cache(None)(joined.atlas), functools.lru_cache(None)(joined.socket_piece)
LOOKS = ("Scrapper", "Industrial", "Modern", "Futuristic")
FACES = ("south", "north", "east", "west"); BACK = dict(south="N", north="S", east="W", west="E")
PAD = .2; BOX = 1 + 2 * PAD                       # soil round the cell, in cells
SHOWN = {"Scrapper": "Scrapper (approved)"}


def font(s):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", s)


def outlet(look, face):
    return Image.open(os.path.join(HERE, look, f"RM_Outlet_{face}.png")).convert("RGBA")


def intake(look):
    return Image.open(os.path.join(HERE, "../Intake", look, "RM_PoolIntake.png")).convert("RGBA")


def ground(w, h, px):
    """plain soil: soft noise at a size that follows the zoom"""
    n = np.random.default_rng(7).normal(size=(400, 400)); g = np.zeros((h, w))
    for cells, amp in ((.05, 1), (.2, 1.5)):
        k = max(2, round(w / px / cells)), max(2, round(h / px / cells))
        a = n[:min(k[1], 400), :min(k[0], 400)].astype(np.float32); g += amp * np.asarray(Image.fromarray(a).resize((w, h), Image.BICUBIC))
    return Image.fromarray(np.clip(np.array([112, 90, 66]) + g[..., None] * 5, 0, 255).astype(np.uint8))


def scene(im, look, sides, px, pad=PAD):
    """the thing in its cell with a pipe arriving from each side in sides, px pixels to a cell"""
    C = 512; p = int(C * pad); o = Image.new("RGBA", (C + 2 * p,) * 2)
    ns, ew = atlas(look, 5), atlas(look, 10); under = 40
    for s in sides:
        if s in "NS":
            t = Image.new("RGBA", (C, 2 * C)); t.alpha_composite(ns); t.alpha_composite(ns, (0, C)); t = t.crop((0, C - p if s == "N" else C - under, C, C + under if s == "N" else C + p))
            o.alpha_composite(t, (p, 0 if s == "N" else p + C - under))
        else:
            t = Image.new("RGBA", (2 * C, C)); t.alpha_composite(ew); t.alpha_composite(ew, (C, 0)); t = t.crop((C - p if s == "W" else C - under, 0, C + under if s == "W" else C + p, C))
            o.alpha_composite(t, (0 if s == "W" else p + C - under, p))
    o.alpha_composite(im, (p, p))
    if "S" in sides:
        o.alpha_composite(socket_piece(look), (p, p))
    n = round(o.width * px / C); a = np.asarray(o).astype(np.float32); a[..., :3] *= a[..., 3:] / 255
    a = np.dstack([np.asarray(Image.fromarray(a[..., i]).resize((n, n), Image.LANCZOS)) for i in range(4)]).clip(0, 255)
    g = np.asarray(ground(n, n, px)).astype(np.float32)
    return Image.fromarray((g * (1 - a[..., 3:] / 255) + a[..., :3]).clip(0, 255).round().astype(np.uint8))


def row(look):
    return [(outlet(look, f), BACK[f]) for f in FACES] + [(intake(look), "NESW")]


def user_sheet(out):
    big, gap, left = 300, 14, 30; w = round(big * BOX)
    S = Image.new("RGB", (left * 2 + 4 * w + 3 * gap, 5200), (28, 28, 30)); d = ImageDraw.Draw(S)
    text = lambda x, y, t, s: d.text((x, y), t, font=font(s), fill=(235, 235, 235))
    y = 20; text(left, y, "The pipe outlet and the water intake in the four looks", 36); y += 70
    for look in LOOKS:
        text(left, y, f"Pipe outlet, {SHOWN.get(look, look)}", 26); y += 40
        for i, f in enumerate(FACES):
            S.paste(scene(outlet(look, f), look, BACK[f], big), (left + i * (w + gap), y))
            text(left + i * (w + gap), y + w + 4, f"pours {f}", 20)
        y += w + 46
    text(left, y, "Water intake", 26); y += 40
    for i, look in enumerate(LOOKS):
        S.paste(scene(intake(look), look, "NESW", big), (left + i * (w + gap), y)); text(left + i * (w + gap), y + w + 4, SHOWN.get(look, look), 20)
    y += w + 56
    n, far = round(96 * BOX), round(48 * BOX); x2 = left + 5 * (n + 4) + 190
    text(left, y, "At a normal playing zoom", 26); text(x2, y, "Zoomed further out", 26); y += 42
    for look in LOOKS:
        for i, (im, s) in enumerate(row(look)):
            S.paste(scene(im, look, s, 96), (left + i * (n + 4), y)); S.paste(scene(im, look, s, 48), (x2 + i * (far + 4), y + (n - far) // 2))
        text(left + 5 * (n + 4) + 14, y + n // 2 - 12, look, 22); y += n + 8
    y += 20
    S.crop((0, 0, S.width, y)).save(out); print(out, S.width, y)


def judge(out):
    os.makedirs(out, exist_ok=True)
    for look in LOOKS[1:]:
        things = [(pump(look), "NESW")] + row(look)
        for px, cols, name in ((400, 3, "large"), (96, 6, "small"), (48, 6, "far")):
            n = round(px * BOX); S = Image.new("RGB", (cols * (n + 10), (6 // cols) * (n + 40)), (28, 28, 30)); d = ImageDraw.Draw(S)
            for i, (im, s) in enumerate(things):
                x, y = i % cols * (n + 10), i // cols * (n + 40)
                S.paste(scene(im, look, s, px), (x, y)); d.text((x + 6, y + n + 6), "PABCDE"[i], font=font(24), fill=(235, 235, 235))
            S.save(os.path.join(out, f"{look}_{name}.png"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("out", nargs="?", help="output sheet PNG")
    destination.add_argument("--judge", metavar="DIR", help="output directory for judge pictures")
    args = parser.parse_args()
    if args.judge is not None:
        judge(args.judge)
    else:
        user_sheet(args.out)
