#!/usr/bin/env python3
"""The owner's matrix: rows Pristine, Repaired, Kludged, Wrecked; columns south, east, north, west; plain labels; a vanilla
human at true scale in the top-left corner; the warm dark brown ground of the other pick images.

Every picture keeps its full 1024 canvas at 170 px a cell, drawn here at 384 px (64 px a cell, the scale of
scale_panel.human_sprite), so all 16 pictures and the human share one scale.

    matrix.py <out.png>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[5] / "src/RimMandrake/Utils/art"))
import scale_panel as SP  # noqa: E402

BG, PANEL, TXT, DIM = (42, 30, 22), (62, 46, 34), (240, 228, 204), (232, 178, 96)
PIC = 384
PPC = 64
TOP, BOT = 60, 1000          # the canvas band kept (same on every picture, so the scale holds)
LAB = 350
ROWS = [("Pristine", "pristine (new)"), ("Repaired", "Repaired"), ("Kludged", "Kludged"), ("Wrecked", "Wrecked")]
COLS = [("south", "south", "its front"), ("east", "east", "turned to face east:\nits left end toward you"),
        ("north", "north", "its back"), ("west", "west", "turned to face west:\nits right end toward you")]


def font(sz, bold=False):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p, sz)


def main(out: Path):
    ph = round((BOT - TOP) * PIC / 1024)
    head = 150
    W, H = LAB + 4 * (PIC + 8) + 30, 110 + head + 4 * (ph + 8) + 30
    im = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(im)
    d.text((30, 22), "Tar refinery, 2 x 4 cells: one machine, four states, four facings", font=font(34, True), fill=TXT)
    d.text((30, 68), "Each state is the pristine picture of that facing with only its listed wounds and patches added.",
           font=font(20), fill=DIM)
    y0 = 110 + head
    for c, (_, name, sub) in enumerate(COLS):
        x = LAB + c * (PIC + 8)
        d.text((x + 10, 116), name, font=font(28, True), fill=TXT)
        d.multiline_text((x + 10, 160), sub, font=font(23), fill=DIM, spacing=4)
    for r, (state, label) in enumerate(ROWS):
        y = y0 + r * (ph + 8)
        d.text((30, y + ph // 2 - 18), label, font=font(28, True), fill=TXT)
        for c, (view, _, _) in enumerate(COLS):
            x = LAB + c * (PIC + 8)
            d.rectangle((x, y, x + PIC - 1, y + ph - 1), fill=PANEL + (255,))
            p = Image.open(HERE / "pictures" / f"TarRefinery_{state}_{view}.png").convert("RGBA").crop((0, TOP, 1024, BOT))
            im.alpha_composite(p.resize((PIC, ph), Image.LANCZOS), (x, y))
    # the vanilla human, same scale (64 px a cell), in the top-left corner; the line marks the south edge of its cell
    hum, m, hoff = SP.human_sprite(PPC)
    hx, hy = 30, y0 - (m + hoff) - 8
    im.alpha_composite(hum, (hx, hy))
    d.line((hx - 10, hy + hoff + m - round(0.25 * PPC), hx + m + 10, hy + hoff + m - round(0.25 * PPC)), fill=DIM, width=1)
    d.text((hx + m + 14, hy + hoff + m // 2 - 40), "vanilla human\nat the same\nscale", font=font(22), fill=DIM)
    im.convert("RGB").save(out)
    print(out, im.size)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
