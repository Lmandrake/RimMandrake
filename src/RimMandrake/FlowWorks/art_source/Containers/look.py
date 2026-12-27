"""The sheet for the user: today beside new, by material, in the three states, with the game's names: `python3 look.py <out.png>`.
FW_MOD names a copy of FlowWorks 0.4.2 (today's pictures); HUMAN names a picture of a person for scale."""
import os, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from cut import HERE, LOOKS, PAIRS, STATES, tint

OLD = Path(os.environ["FW_MOD"]) / "Textures/Things/Item/Resource/FlowWorks"
rgb = lambda *t: tuple(x / 255 for x in t)
WATER, CLEAR, GRIME = (.62, .80, .98), (.86, .90, .93), (.46, .38, .27)
STUFF = {"metal": ("steel", rgb(105, 105, 105)), "leather": ("plainleather", rgb(162, 106, 57)),
         "glass": ("glass", rgb(105, 95, 97)), "wood": ("wooden", rgb(133, 97, 67))}
FILLED = {"bottle": "bottled", "bucket": "bucketed", "barrel": "barreled"}
METALS = [("steel", rgb(105, 105, 105)), ("silver", rgb(180, 173, 150)), ("gold", rgb(255, 235, 122)), ("plasteel", rgb(160, 178, 181)),
          ("uranium", rgb(100, 100, 100)), ("vexxith", rgb(46, 38, 52))]
CELLS = {"bottle": 0.75, "bucket": 1.0, "barrel": 1.4}
SAND = (150, 134, 108)
S, PAD, LABEL = 176, 12, 120
font = lambda n, b=True: ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if b else ''}.ttf", n)


def new(pair, look, state, liquid=WATER, stuff=None):
    size, mat = pair.split("_")
    one = GRIME if state == "Dirty" else liquid
    return tint(HERE / "pictures" / look / f"RM_{size.title()}_{mat.title()}_{state}.png", one, stuff or STUFF[mat][1])


def old(pair, look, state):
    size, mat = pair.split("_")
    return tint(OLD / look / f"RM_{size.title()}.png", {"Full": WATER, "Empty": CLEAR, "Dirty": GRIME}[state], STUFF[mat][1])


def names(pair):
    size, mat = pair.split("_")
    w = STUFF[mat][0]
    return f"{w} {FILLED[size]} fresh water", f"{w} empty {size}", f"{w} dirty {size}"


def main(out):
    gap = 26
    width = LABEL + 4 * (3 * S + gap) + PAD
    block = 64 + 2 * (S + 6) + 18
    head, foot = 128, 980
    W = Image.new("RGB", (width, head + len(PAIRS) * block + foot), SAND)
    d = ImageDraw.Draw(W)
    d.text((PAD, 10), "Bottles, buckets and barrels: today, and new", font=font(34), fill="white")
    d.text((PAD, 56), "Full means full of fresh water. The names are the ones that the game shows.", font=font(20, False), fill="white")
    for i, l in enumerate(LOOKS):
        d.text((LABEL + i * (3 * S + gap) + 1.5 * S, 106), l, font=font(26), fill="white", anchor="mm")
    y = head
    for pair in PAIRS:
        d.rectangle((0, y, width, y + 34), fill=(70, 62, 50))
        full, empty, dirty = names(pair)
        d.text((PAD, y + 17), f"Full: “{full}”     Empty: “{empty}”     Dirty: “{dirty}”", font=font(20), fill="white", anchor="lm")
        for i in range(4):
            for j, w in enumerate(("full", "empty", "dirty")):
                d.text((LABEL + i * (3 * S + gap) + (j + 0.5) * S, y + 48), w, font=font(16, False), fill="white", anchor="mm")
        for r, (word, pic) in enumerate((("today", old), ("new", new))):
            yy = y + 60 + r * (S + 6)
            if r:
                d.rectangle((LABEL - 6, yy - 1, width - PAD + 6, yy + S + 1), fill=(166, 150, 122))
            d.text((LABEL / 2, yy + S / 2), word, font=font(26), fill="white", anchor="mm")
            for i, look in enumerate(LOOKS):
                for j, st in enumerate(STATES):
                    im = pic(pair, look, st).resize((S, S), Image.LANCZOS)
                    W.paste(im, (LABEL + i * (3 * S + gap) + j * S, yy), im)
        y += block
    d.rectangle((0, y, width, y + 34), fill=(70, 62, 50))
    d.text((PAD, y + 17), "One metal picture takes the colour of each metal; the game itself gives steel and uranium almost the same grey", font=font(20), fill="white", anchor="lm")
    y += 42
    step = (width - 2 * PAD) // len(METALS)
    for i, (n, col) in enumerate(METALS):
        for k, (p, look) in enumerate((("bottle_metal", "Industrial"), ("bucket_metal", "Modern"), ("barrel_metal", "Futuristic"))):
            im = new(p, look, "Full", stuff=col).resize((130, 130), Image.LANCZOS)
            W.paste(im, (PAD + i * step + k * 122, y), im)
        d.text((PAD + i * step + 190, y + 146), n, font=font(20), fill="white", anchor="mm")
    y += 172
    d.rectangle((0, y, width, y + 34), fill=(70, 62, 50))
    d.text((PAD, y + 17), "At the size of play, beside a person (64 pixels to a square): Scrapper, Industrial, Modern, Futuristic; each full, empty, dirty", font=font(20), fill="white", anchor="lm")
    y += 44
    human = Image.open(os.environ["HUMAN"]).convert("RGBA")
    human = human.crop(human.getbbox())
    h = human.resize((int(human.width * 100 / human.height), 100), Image.LANCZOS)
    for r in range(4):
        W.paste(h, (PAD + 10, y + 8), h)
        x = LABEL
        for pair in PAIRS[r * 2:r * 2 + 2]:
            d.text((x + 6, y + 122), names(pair)[1].replace(" empty", "").replace("plain", "") + "s", font=font(17), fill="white", anchor="lm")
            n = round(CELLS[pair.split("_")[0]] * 64)
            for look in LOOKS:
                for st in STATES:
                    im = new(pair, look, st).resize((n, n), Image.BOX)
                    W.paste(im, (int(x + (92 - n) / 2), y + 108 - n), im); x += 92
        y += 150
    W.crop((0, 0, width, y + 6)).save(out, optimize=True)
    print(out, W.size)


if __name__ == "__main__":
    main(sys.argv[1])
