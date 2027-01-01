#!/usr/bin/env python3
"""cut_old_scope.py SHEETS - cuts four of Codex's paintings into the five materials that gen_skin.py reads.

SHEETS is the folder that holds scope_housing.png (the metal of the picture that the user picked), lie.png (the loose
wires), glass.png and parts.png as Codex painted them (they are large and stay out of the repository). The result goes to
_artsrc/old_scope/, which is in the repository, so that gen_skin.py runs with no painting at hand. Run it again only after a
new painting; the boxes below belong to the paintings of 2026-12-31.
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "old_scope")


def main(src):
    os.makedirs(OUT, exist_ok=True)
    sheet = lambda n: Image.open(os.path.join(src, n + ".png"))
    # old and worn, not brown rusted: the painting keeps its pits and lumps, and its brown goes to a warm grey
    h = np.asarray(sheet("scope_housing").convert("RGB"), dtype=np.float32)
    lum = h @ np.array([.3, .59, .11], dtype=np.float32)
    low = np.asarray(Image.fromarray(lum.astype(np.uint8)).filter(ImageFilter.GaussianBlur(60)), dtype=np.float32)
    grime = np.asarray(Image.fromarray(lum.astype(np.uint8)).filter(ImageFilter.GaussianBlur(7)), dtype=np.float32) - low
    lum = np.clip(70 + (lum - low) * .6 + grime * 1.1 + (low - low.mean()) * 1.1, 10, 165)     # soft stains, not an even stone speckle
    # no seam: the last 134 pixels of each side fade into the strip that stands before the first ones
    w, f = 1120, 1254 - 1120
    ramp = np.linspace(0, 1, f, dtype=np.float32)
    lum[:, :f] = lum[:, :f] * ramp + lum[:, w:] * (1 - ramp)
    lum[:f] = lum[:f] * ramp[:, None] + lum[w:] * (1 - ramp[:, None])
    grey = lum[:w, :w, None] * np.array([1.05, .985, .905], dtype=np.float32)
    Image.fromarray(grey.clip(0, 255).astype(np.uint8)).save(os.path.join(OUT, "housing.jpg"), quality=90)
    sheet("glass").convert("RGB").save(os.path.join(OUT, "glass.jpg"), quality=92)
    parts = sheet("parts").convert("RGBA")
    parts.crop((1115, 590, 1460, 925)).convert("RGB").resize((340, 340)).save(os.path.join(OUT, "key.png"))
    s = parts.crop((50, 50, 470, 490))
    s = s.crop(s.getchannel("A").point(lambda v: 255 * (v > 40)).getbbox())
    s.resize((128, 128), Image.LANCZOS).save(os.path.join(OUT, "screw.png"))
    w = sheet("lie").convert("RGBA")
    w = w.crop((44, 255, 1240, 1142))          # from the clamp's left edge to the lowest plug
    a = np.asarray(w.getchannel("A"), dtype=np.float32)[..., None] / 255
    rgb = np.asarray(ImageEnhance.Brightness(ImageEnhance.Color(w.convert("RGB")).enhance(1.05)).enhance(.85), dtype=np.float32)
    size = (560, round(560 * w.height / w.width))
    small = lambda x: np.asarray(Image.fromarray(x.clip(0, 255).astype(np.uint8)).resize(size, Image.LANCZOS), dtype=np.float32)   # noqa: E731
    light, cover = small(rgb * a), small(np.repeat(a * 255, 3, axis=2))
    out = np.concatenate([np.where(cover > 3, light * 255 / np.maximum(cover, 1), 0), cover[..., :1]], -1)
    Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGBA").save(os.path.join(OUT, "wires.png"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Cuts Codex's paintings into the materials that gen_skin.py reads.")
    ap.add_argument("sheets", help="the folder with scope_housing.png, lie.png, glass.png and parts.png")
    main(ap.parse_args().sheets)
