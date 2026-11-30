#!/usr/bin/env python3
"""Group 6: a liquid tank shows its fill and its liquid's colour on its side (ticket
RIMMANDRAKE_SHOW_TANK_FILL_LEVEL_AND_LIQUID_COLOUR_ON_ITS_SIDE, "a must" by his words).

His direction (2026-11-23): "No, the indicator would be vertical actually, so you feel like you're peeking in to see actual
liquid inside. We could even animate it to churn when the tank is filling or emptying."

Two forms, each in the four looks' materials, drawn over the shipped 2x2 tank (Tank/<Look>/RM_LiquidTank.png):
  A  an inset sight window in the shell: a narrow vertical glass slot in a bezel of the look's metal;
  B  an external sight-glass tube: a vertical glass tube on two valve blocks, piped into the shell.
The game would draw the liquid itself (its level and colour) under the glass; here it is drawn at two states: water at 70
percent and fuel at 30 percent. Drawn at 4x and scaled down; nothing here writes the Textures tree.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

import common as C

HERE = Path(__file__).resolve().parent
OPT = HERE / "g6_options"
LOOKS = ["Scrapper", "Industrial", "Modern", "Futuristic"]
K = 4
# per look: the window's centre x and its top and bottom y on the 512 canvas, clear of the look's own fittings
PLACE = {"Scrapper": (402, 178, 332), "Industrial": (446, 176, 330), "Modern": (250, 206, 352),
         "Futuristic": (440, 178, 318)}
# per look: bezel, bezel shade, accent (None or a colour), fasteners
METAL = {"Scrapper": ((122, 82, 52), (64, 40, 26), None, "rivets"),
         "Industrial": ((86, 90, 96), (36, 38, 42), (226, 180, 40), "bolts"),
         "Modern": ((196, 200, 204), (120, 124, 130), None, "none"),
         "Futuristic": ((236, 240, 244), (150, 160, 170), (80, 226, 255), "none")}
LIQUIDS = {"water": ((52, 118, 196), 0.7), "fuel": ((214, 146, 38), 0.3)}


def glass(d: ImageDraw.ImageDraw, box, liquid, level, radius):
    """The glass slot: dark interior above, the liquid below its level with a lit surface line, a highlight streak."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=radius, fill=(30, 34, 38, 255))
    ly = y1 - (y1 - y0) * level
    col = liquid
    d.rounded_rectangle((x0, ly, x1, y1), radius=radius, fill=(*col, 255))
    dark = tuple(int(c * 0.62) for c in col)
    d.rectangle((x0 + (x1 - x0) * 0.62, ly, x1 - radius * 0.3, y1 - radius), fill=(*dark, 255))
    d.rectangle((x0, ly - 1.2 * K, x1, ly + 1.2 * K), fill=tuple(min(255, int(c * 1.45) + 30) for c in col) + (255,))
    d.rectangle((x0 + (x1 - x0) * 0.18, y0 + radius, x0 + (x1 - x0) * 0.32, y1 - radius), fill=(255, 255, 255, 70))


def fasteners(d, kind, pts, col, shade):
    r = 3.2 * K
    for (x, y) in pts:
        if kind == "rivets":
            d.ellipse((x - r, y - r, x + r, y + r), fill=col, outline=shade, width=K)
        elif kind == "bolts":
            d.regular_polygon((x, y, r * 1.1), 6, fill=col, outline=shade)


def gauge_overlay(look: str, form: str, liquid, level) -> Image.Image:
    """The gauge at 4x on a transparent 2048 canvas, to lay over the 512 tank (scaled down)."""
    W = 512 * K
    im = Image.new("RGBA", (W, W))
    d = ImageDraw.Draw(im)
    cx, top, bot = (v * K for v in PLACE[look])
    bez, shade, accent, fast = METAL[look]
    if form == "A":
        w = 44 * K
        outer = (cx - w / 2, top, cx + w / 2, bot)
        sh = Image.new("RGBA", (W, W))
        ImageDraw.Draw(sh).rounded_rectangle((outer[0] + 3 * K, outer[1] + 4 * K, outer[2] + 3 * K, outer[3] + 4 * K),
                                             radius=10 * K, fill=(0, 0, 0, 110))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * K)))
        d.rounded_rectangle(outer, radius=10 * K, fill=(*bez, 255), outline=(*shade, 255), width=2 * K)
        d.rounded_rectangle((outer[0] + 2 * K, outer[1] + 2 * K, outer[2] - 6 * K, outer[1] + 8 * K), radius=4 * K,
                            fill=tuple(min(255, c + 40) for c in bez) + (255,))
        inner = (outer[0] + 7 * K, outer[1] + 14 * K, outer[2] - 7 * K, outer[3] - 14 * K)
        glass(d, inner, liquid, level, 5 * K)
        d.rounded_rectangle(inner, radius=5 * K, outline=(*shade, 255), width=K)
        fasteners(d, fast, [(cx, outer[1] + 7 * K), (cx, outer[3] - 7 * K)], (*shade, 255), (20, 20, 20, 255))
        if accent and look == "Industrial":
            for i in range(1, 4):
                y = inner[3] - (inner[3] - inner[1]) * i / 4
                d.rectangle((outer[2] - 5 * K, y - K, outer[2] - K, y + K), fill=(*accent, 255))
        if accent and look == "Futuristic":
            d.rounded_rectangle(outer, radius=10 * K, outline=(*accent, 230), width=K)
        if look == "Modern":
            for i in range(1, 4):
                y = inner[3] - (inner[3] - inner[1]) * i / 4
                d.rectangle((outer[0] + K, y - 0.6 * K, outer[0] + 5 * K, y + 0.6 * K), fill=(*shade, 255))
    else:
        tw = 22 * K
        x = cx
        bh = 18 * K
        for yb in (top, bot - bh):          # the two valve blocks and their short pipes into the shell
            d.rectangle((x - 30 * K, yb + 5 * K, x - 13 * K, yb + bh - 5 * K), fill=(*shade, 255))
            d.rounded_rectangle((x - 18 * K, yb, x + 18 * K, yb + bh), radius=4 * K, fill=(*bez, 255),
                                outline=(*shade, 255), width=2 * K)
            fasteners(d, fast, [(x - 7 * K, yb + bh / 2), (x + 7 * K, yb + bh / 2)], (*shade, 255), (20, 20, 20, 255))
            if accent and look == "Futuristic":
                d.rectangle((x - 10 * K, yb + bh / 2 - K, x + 10 * K, yb + bh / 2 + K), fill=(*accent, 255))
            if accent and look == "Industrial":
                d.rectangle((x - 12 * K, yb + 2 * K, x + 12 * K, yb + 5 * K), fill=(*accent, 255))
        tube = (x - tw / 2, top + bh - 2 * K, x + tw / 2, bot - bh + 2 * K)
        sh = Image.new("RGBA", (W, W))
        ImageDraw.Draw(sh).rectangle((tube[0] + 4 * K, tube[1] + 4 * K, tube[2] + 4 * K, tube[3] + 4 * K),
                                     fill=(0, 0, 0, 90))
        im2 = Image.new("RGBA", (W, W))
        im2.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * K)))
        im2.alpha_composite(im)
        im = im2
        d = ImageDraw.Draw(im)
        glass(d, tube, liquid, level, 6 * K)
        d.rounded_rectangle(tube, radius=6 * K, outline=(*shade, 255), width=K)
        for yb in (top, bot - bh):          # the caps over the tube's ends
            d.rounded_rectangle((x - 18 * K, yb, x + 18 * K, yb + bh), radius=4 * K, fill=(*bez, 255),
                                outline=(*shade, 255), width=2 * K)
            fasteners(d, fast, [(x - 7 * K, yb + bh / 2), (x + 7 * K, yb + bh / 2)], (*shade, 255), (20, 20, 20, 255))
            if accent and look == "Futuristic":
                d.rectangle((x - 10 * K, yb + bh / 2 - K, x + 10 * K, yb + bh / 2 + K), fill=(*accent, 255))
            if accent and look == "Industrial":
                d.rectangle((x - 12 * K, yb + 2 * K, x + 12 * K, yb + 5 * K), fill=(*accent, 255))
    return im.resize((512, 512), Image.LANCZOS)


def tank(look, form=None, liquid="water"):
    t = Image.open(C.TEX / f"RimMandrake/FlowWorks/Tank/{look}/RM_LiquidTank.png").convert("RGBA")
    if form:
        col, lvl = LIQUIDS[liquid]
        t.alpha_composite(gauge_overlay(look, form, col, lvl))
    return t


def build():
    OPT.mkdir(exist_ok=True)
    made = {}
    for look in LOOKS:
        for form in (None, "A", "B"):
            a, b = tank(look, form, "water"), tank(look, form, "fuel")
            out = Image.new("RGBA", (1024, 512))
            out.alpha_composite(a, (0, 0))
            out.alpha_composite(b, (512, 0))
            n = f"tank_{look}_" + ("now" if form is None else form)
            out.save(OPT / f"{n}.png")
            made[n] = ("what ships: no gauge" if form is None else
                       ("A: an inset vertical sight window in the shell" if form == "A" else
                        "B: an external sight-glass tube on two valve blocks")
                       + "; left tank water at 70 percent, right tank fuel at 30 percent")
    (OPT / "made.json").write_text(json.dumps(made, indent=1) + "\n")
    print(len(made), "pictures")


OWNER = ("Tanks SHOULD have a clear indicator on the side showing how full they are and what color the liquid is. That is a "
         "serious request, so it is for the next version. But it is also a must. ... No, the indicator would be vertical "
         "actually, so you feel like you're peeking in to see actual liquid inside. We could even animate it to churn when "
         "the tank is filling or emptying.")


def judge_all():
    import judge as J
    made = json.loads((OPT / "made.json").read_text())
    for look in LOOKS:
        J.judge(f"g6_tank_{look.lower()}", f"the FlowWorks liquid tank, {look} look (2x2): a fill gauge on its side", OWNER,
                [(n, made[n], [OPT / f"{n}.png"], (4, 2)) for n in made if n.startswith(f"tank_{look}_") and
                 not n.endswith("now")],
                [(f"what ships: the {look} tank, no gauge", OPT / f"tank_{look}_now.png")],
                "Each candidate: two copies of the shipped 2x2 tank side by side (512 px per tank, 256 px per cell), the "
                "gauge drawn on: left water at 70 percent, right fuel at 30 percent. The tank pictures are art he already "
                "picked; judge only the gauge. The game would draw the liquid at its real level and colour; the bezel or "
                "tube is the art." + " Facts: new art for the next FlowWorks version; nothing is installed.", ppc=256)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "build":
        build()
    elif cmd == "judge":
        judge_all()
    else:
        print(__doc__)
