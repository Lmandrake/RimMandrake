#!/usr/bin/env python3
"""Redraw of the Futuristic liquid tank body for item RIMMANDRAKE_REDRAW_FUTURISTIC_TANK_NO_FAKE_BAR_WINDOW_MIDDLE.

His words (about 11:20 PM PST 2026-11-29): "Futuristic needs to be redone so it does not have a meaningless horizontal bar
that never moves (deceptive), then the inset window can be in the middle like Modern."

An edit of the kept picture (Tank/Futuristic/RM_LiquidTank.png), not a new design: each removed mark is filled row by row
from the shell beside it (linear between the clean pixels left and right of the mark, then a soft vertical blend), so the
shell's shading and its horizontal seams run on through the hole. Every pixel outside the masks stays the kept pixel.
The inset window (option A) is g6_tank_gauge.py's form A, centred on the body. Nothing here writes the Textures tree.

    python3 redraw.py build      the bodies, the staged pairs (water 70 percent, fuel 30 percent) and made.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common as C  # noqa: E402
import g6_tank_gauge as G  # noqa: E402

KEPT = C.TEX / "RimMandrake/FlowWorks/Tank/Futuristic/RM_LiquidTank.png"
# the marks on the 512 canvas (x0, y0, x1, y1), each with its bevel and drop shadow
BAR = (98, 259, 411, 287)          # the horizontal cyan bar: reads as a level gauge, never moves
SCREEN = (270, 195, 399, 253)      # the screen with a rising curve, and its two status lights
LATCH_UP = (105, 202, 197, 245)    # the upper latch: a grip and a cell of four cyan segments (reads as a charge meter)
LATCH_DN = (300, 294, 398, 337)    # the lower latch, the same
CELL_UP = (153, 206, 193, 240)     # the segmented cell alone, inside the upper latch
CELL_DN = (304, 298, 345, 332)     # the segmented cell alone, inside the lower latch
WINDOW_X = 256                     # the middle of the body, as the Modern tank has it


def blend_down(a: np.ndarray, box, r=3) -> None:
    """A soft vertical blend inside box, only for a hole that no seam crosses: it clears faint row ghosts of the mark."""
    x0, y0, x1, y1 = box
    blk = a[y0 - r:y1 + r, x0:x1].copy()
    k = np.ones(2 * r + 1) / (2 * r + 1)
    sm = np.apply_along_axis(lambda c: np.convolve(c, k, mode="valid"), 0, blk)
    a[y0:y1, x0:x1] = sm


def fill_rows(a: np.ndarray, box, side=2) -> None:
    """Fill box in place, row by row, linear between the mean of the `side` clean pixels just left and right of it. No
    vertical blend: a blend smears the shell's thin horizontal seams into a grey band."""
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        L = a[y, x0 - side:x0].mean(axis=0)
        R = a[y, x1:x1 + side].mean(axis=0)
        t = np.linspace(0, 1, x1 - x0)[:, None]
        a[y, x0:x1] = L * (1 - t) + R * t


def body(variant: str) -> Image.Image:
    im = Image.open(KEPT).convert("RGBA")
    a = np.asarray(im).astype(float)
    boxes = [BAR, SCREEN] + ([LATCH_UP, LATCH_DN] if variant in ("plain", "lights") else [])
    for b in boxes:
        fill_rows(a, b)
    for b in (BAR, SCREEN):            # no seam crosses these two holes
        blend_down(a, b)
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    if variant == "lamp":
        # the latches stay; each segmented cell becomes one round status lamp, which reads as on, never as a level
        d = ImageDraw.Draw(out)
        for (x0, y0, x1, y1) in (CELL_UP, CELL_DN):
            fill_rows_im(out, (x0, y0, x1, y1))
        for (x0, y0, x1, y1) in (CELL_UP, CELL_DN):
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            glow = Image.new("RGBA", out.size)
            ImageDraw.Draw(glow).ellipse((cx - 9, cy - 9, cx + 9, cy + 9), fill=(80, 226, 255, 120))
            out.alpha_composite(glow.filter(ImageFilter.GaussianBlur(4)))
            d = ImageDraw.Draw(out)
            d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=(40, 52, 60, 255), outline=(150, 160, 170, 255), width=1)
            d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(96, 232, 255, 255))
            d.ellipse((cx - 3, cy - 4, cx, cy - 1), fill=(220, 252, 255, 255))
    if variant == "lights":
        # the two status lights of the old screen stay, on a small plate right of the window: on, never a level
        d = ImageDraw.Draw(out)
        px, py = 330, 214
        sh = Image.new("RGBA", out.size)
        ImageDraw.Draw(sh).rounded_rectangle((px - 11 + 2, py - 20 + 3, px + 11 + 2, py + 20 + 3), radius=8,
                                             fill=(0, 0, 0, 70))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2)))
        d = ImageDraw.Draw(out)
        d.rounded_rectangle((px - 11, py - 20, px + 11, py + 20), radius=8, fill=(52, 60, 68, 255),
                            outline=(150, 160, 170, 255), width=2)
        for cy, col in ((py - 8, (96, 226, 255)), (py + 8, (110, 230, 90))):
            glow = Image.new("RGBA", out.size)
            ImageDraw.Draw(glow).ellipse((px - 8, cy - 8, px + 8, cy + 8), fill=(*col, 150))
            out.alpha_composite(glow.filter(ImageFilter.GaussianBlur(3)))
            d = ImageDraw.Draw(out)
            d.ellipse((px - 5, cy - 5, px + 5, cy + 5), fill=(*col, 255))
            d.ellipse((px - 2, cy - 3, px, cy - 1), fill=(235, 255, 255, 255))
    return out


def fill_rows_im(im: Image.Image, box) -> None:
    a = np.asarray(im).astype(float).copy()
    fill_rows(a, box)
    im.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"))


VARIANTS = {
    "A1": ("plain", "the bar, the screen and both latches with their segment cells taken off; a plain white shell with "
                    "its seams, the window in the middle"),
    "A2": ("lamp", "the bar and the screen taken off; the two latches stay, each segment cell now one round status lamp; "
                   "the window in the middle"),
    "A3": ("lights", "the bar, the screen and both latches taken off; the screen's two status lights stay on a small "
                     "plate right of the window; the window in the middle"),
}


def build():
    G.PLACE["Futuristic"] = (WINDOW_X, 178, 318)
    made = {}
    now = Image.open(KEPT).convert("RGBA")
    pair = Image.new("RGBA", (1024, 512))
    for i, (liq, x) in enumerate((("water", 0), ("fuel", 512))):
        pair.alpha_composite(now, (x, 0))
    pair.save(HERE / "tank_Futuristic_now.png")
    made["tank_Futuristic_now"] = "what ships now: the kept body, with the horizontal bar that never moves; no gauge"
    for mark, (variant, what) in VARIANTS.items():
        b = body(variant)
        b.save(HERE / f"body_Futuristic_{mark}.png")
        out = Image.new("RGBA", (1024, 512))
        for liq, x in (("water", 0), ("fuel", 512)):
            col, lvl = G.LIQUIDS[liq]
            t = b.copy()
            t.alpha_composite(G.gauge_overlay("Futuristic", "A", col, lvl))
            out.alpha_composite(t, (x, 0))
        out.save(HERE / f"tank_Futuristic_{mark}.png")
        made[f"tank_Futuristic_{mark}"] = what + "; left tank water at 70 percent, right tank fuel at 30 percent"
    (HERE / "made.json").write_text(json.dumps(made, indent=1) + "\n")
    print(len(made), "pictures")


OWNER = ("The tank fill gauge: Option b sight glass on scrapper and industrial, option a inset window on modern and "
         "futuristic. Futuristic needs to be redone so it does not have a meaningless horizontal bar that never moves "
         "(deceptive), then the inset window can be in the middle like Modern.")
ITEM = "RIMMANDRAKE_REDRAW_FUTURISTIC_TANK_NO_FAKE_BAR_WINDOW_MIDDLE"


def judge_all():
    """The sheet's own judge (GPT through gpt_consult.py; it made none of these pictures). Its panels and raw answer go
    in this folder; its verdict in infrastructure/state/delegated/2026-11-29/flowworks_next_art_redraw_tank_futuristic.json."""
    import judge as J
    C.HERE, C.ITEM = HERE, ITEM
    made = json.loads((HERE / "made.json").read_text())
    J.judge("redraw_tank_futuristic", "the FlowWorks liquid tank, Futuristic look (2x2): its body redrawn without the "
            "horizontal bar that never moves, the inset fill window (his option A) in the middle", OWNER,
            [(n, made[n], [HERE / f"{n}.png"], (4, 2)) for n in made if not n.endswith("now")],
            [("what ships now: the kept Futuristic body, with the horizontal cyan bar, the curve screen and the "
              "segmented cells", HERE / "tank_Futuristic_now.png"),
             ("the Modern tank with option A, the window in the middle as he wants it",
              HERE.parent / "g6_options/tank_Modern_A.png")],
            "Each candidate: two copies of the redrawn 2x2 tank side by side (512 px per tank, 256 px per cell), the "
            "window drawn on: left water at 70 percent, right fuel at 30 percent. The body is an edit of art he kept: "
            "judge (1) whether any mark that reads as a level or a meter and never moves is left on the body (the window "
            "itself is the real gauge: the game draws its liquid at the real level), (2) whether the edit left a smear, "
            "a ghost of a removed mark, a broken seam or a changed shape, shell, end cap, foot or footprint, and (3) "
            "whether the window sits in the middle of the side like the Modern tank's. Small round status lights that "
            "are on or off are not meters. Facts: new art for the next FlowWorks version; nothing is installed until he "
            "looks.", ppc=256)


if __name__ == "__main__":
    cmd = (sys.argv[1:] or [""])[0]
    if cmd == "build":
        build()
    elif cmd == "judge":
        judge_all()
    else:
        print(__doc__)
