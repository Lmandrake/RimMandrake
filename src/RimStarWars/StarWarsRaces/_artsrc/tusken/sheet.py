#!/usr/bin/env python3
"""sheet.py <work dir> <out.png> [dye 0..4]: every Tusken put together as the game does it (head 0.34 cell up), three facings."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
MD = [(209, 157, 104), (196, 164, 122), (172, 140, 104), (150, 132, 112), (122, 112, 102)]; FD = [(236, 208, 164), (226, 208, 178), (205, 192, 170)]; CD = [(168, 160, 128), (150, 146, 122), (172, 150, 112)]
OX = {"Male": 14, "Female": 34, "Thin": 31, "Fat": 34, "Hulk": 31, "Child": 14, "Baby": 14}   # head offset east, 512 px canvas = 1.5 cells


def tint(n, c):
    a = np.array(Image.open(w / "tex" / f"{n}.png").convert("RGBA")).astype(float); m = np.array(Image.open(w / "tex" / f"{n}m.png").convert("RGB"))[..., :1] / 255.
    a[..., :3] *= 1 - m * (1 - np.array(c) / 255.); return Image.fromarray(a.astype(np.uint8))


def one(body, head, v, c, build, k=1.0):
    p = Image.new("RGBA", (512, 660)); p.alpha_composite(tint(f"{body}_{v}", c), (0, 130))
    p.alpha_composite(tint(f"{head}_{v}", c), (OX[build] if v == "east" else 0, 130 - 116)); return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("work", type=Path); ap.add_argument("out"); ap.add_argument("dye", type=int, nargs="?", default=0, choices=range(5))
    a = ap.parse_args(); w, out, dye = a.work, a.out, a.dye
    R = [("Wraps_" + b, "Head_MaleA" if b in ("Male", "Fat") else "Head_MaleB", MD[dye], b) for b in ("Male", "Thin", "Fat", "Hulk")]
    R += [("Shroud_" + b, "Head_Female", FD[dye % 3], b) for b in ("Female", "Thin", "Fat", "Hulk")] + [("Body_Child", "Head_Child", CD[dye % 3], "Child"), ("Body_Baby", "Head_Child", CD[dye % 3], "Baby")]
    s = 200; im = Image.new("RGBA", (len(R) * s, 3 * 258), (166, 138, 98, 255))
    for i, (b, h, c, bl) in enumerate(R):
        for j, v in enumerate(("south", "east", "north")): im.alpha_composite(one(b, h, v, c, bl).resize((200, 258), Image.LANCZOS), (i * s, j * 258))
    im.convert("RGB").save(out)
