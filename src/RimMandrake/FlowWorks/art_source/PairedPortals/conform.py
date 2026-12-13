"""Trim generated alpha and conform each tower to its unchanged game canvas.

No pixels are painted: this only crops transparent margins and resizes the
generated picture with premultiplied alpha. Originals stay beside candidates.
"""
import json
import shutil
from pathlib import Path
import numpy as np
from PIL import Image
from check import ASSETS, HERE, TEX


def seat_fraction(im, key):
    alpha = np.asarray(im)[..., 3]
    rows = np.flatnonzero(alpha[:, im.width // 2] >= 128)
    if not len(rows):
        raise ValueError(f"{key}: no opaque center cable seat")
    return rows[0] / im.height


def main():
    generated = json.loads((HERE / "generation.json").read_text())["assets"]
    for folder in ("raw", "before", "candidates"):
        (HERE / folder).mkdir(exist_ok=True)
    for key, (rel, size) in ASSETS.items():
        before = HERE / "before" / (key + ".png")
        if not before.exists():
            shutil.copyfile(TEX / rel, before)
        raw = HERE / "raw" / (key + ".png")
        if not raw.exists():
            shutil.copyfile(generated[key]["raw"], raw)
        im = Image.open(raw).convert("RGBA")
        a = np.asarray(im)[..., 3]
        yy, xx = np.where(a >= 128)
        im = im.crop((int(xx.min()), int(yy.min()), int(xx.max()+1), int(yy.max()+1)))
        # Pillow's RGBa mode resamples premultiplied colour, avoiding dark fringes.
        im = im.convert("RGBa").resize(size, Image.Resampling.BOX).convert("RGBA")
        seat = seat_fraction(im, key)
        # Register a shallow saddle by adding transparent headroom, keeping the
        # foot on the bottom row. PrintEnd puts the cable at 4–6% below the
        # canvas top. This moves the whole drawing; it changes no tower detail.
        if seat < .04:
            margin = round(size[1] * (.05-seat)/(1-seat))
            body = im.convert("RGBa").resize((size[0],size[1]-margin), Image.Resampling.BOX).convert("RGBA")
            im = Image.new("RGBA", size)
            im.alpha_composite(body,(0,margin))
        # A flared foot can occupy both lower canvas corners after trimming.
        # Retain a one-pixel transparent side margin so the standard validator
        # can distinguish the feet from a baked opaque background.
        if any(im.getpixel((x,y))[3] >= 32 for x in (0,size[0]-1) for y in (0,size[1]-1)):
            body = im.convert("RGBa").resize((size[0]-2,size[1]), Image.Resampling.BOX).convert("RGBA")
            im = Image.new("RGBA",size)
            im.alpha_composite(body,(1,0))
        seat = seat_fraction(im, key)
        if not .04 <= seat <= .06:
            raise ValueError(f"{key}: center cable seat is {seat:.4f}, expected .04..06")
        im.save(HERE / "candidates" / (key + ".png"))
        print(f"{key}: {size}, centre saddle first opaque row={seat:.4f}")


if __name__ == "__main__":
    main()
