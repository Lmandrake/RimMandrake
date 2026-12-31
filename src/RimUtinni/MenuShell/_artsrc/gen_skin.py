#!/usr/bin/env python3
"""gen_skin.py: the pictures that the one home of the skin (../Textures/Skin/skin.xml) names, written to
../Textures/UI/RUT_Skin/. Deterministic PIL, like gen_textures.py.

  Button, ButtonOver, ButtonClick, Command   the same pictures as the RimThemes theme's (gen_textures.py makes them);
                                             here they sit on a texture path, so our own reach can load them
  WindowFrame   128 x 128 RGBA 9-slice atlas, clear middle: a 10 px gunmetal band, two cut corners (top left and
                bottom right; the close button sits top right), a thin white line inside the band
  WindowFace    256 x 256 dark slate tile that repeats with no seam

These are the helm look that ships today. The user's pick of 2026-12-31 changes the pictures here.
Run:  python3 gen_skin.py
"""
import os
import random
import sys
import pathlib
from PIL import Image, ImageDraw, ImageFilter, ImageChops

sys.path.insert(0, next(str(p / 'RimMandrake' / 'Utils' / 'art') for p in pathlib.Path(__file__).resolve().parents if p.name == 'src'))
from artwrite import TextureWriter  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.dirname(HERE)
THEME_TEX = os.path.join(MOD, "RimThemes", "Utinni Shell", "Textures")
OUT = os.path.join(MOD, "Textures", "UI", "RUT_Skin")

GUNMETAL, GUNMETAL_HI, GUNMETAL_SH = (64, 71, 68), (168, 178, 172), (30, 35, 33)
VECTOR_WHITE = (222, 230, 224)
GROUND = (18, 21, 26)
SIZE, BAND, CUT, LINE_AT = 128, 10, 14, 12
S = 4  # supersampling


def shape(inset):
    """The window's outline, `inset` px inside the edge, with the two cut corners (in px of the atlas)."""
    a, b = inset, SIZE - inset
    c = CUT + inset * (2 ** 0.5 - 2)  # 2*inset + c = CUT + inset*sqrt(2): keeps band width along the 45-deg diagonal
    return [(a + c, a), (b, a), (b, b - c), (b - c, b), (a, b), (a, a + c)]


def poly(draw, pts, **kw):
    draw.polygon([(x * S, y * S) for x, y in pts], **kw)


def window_frame():
    big = Image.new("RGBA", (SIZE * S, SIZE * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    poly(d, shape(0), fill=GUNMETAL_SH + (255,))          # dark outer edge
    poly(d, shape(1), fill=GUNMETAL_HI + (255,))          # worn light bevel
    poly(d, shape(2), fill=GUNMETAL + (255,))             # the band
    poly(d, shape(BAND - 1), fill=GUNMETAL_SH + (255,))   # dark inner edge
    hole = Image.new("L", big.size, 0)
    poly(ImageDraw.Draw(hole), shape(BAND), fill=255)
    big.putalpha(ImageChops.subtract(big.getchannel("A"), hole))
    line = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(line)
    pts = [(x * S, y * S) for x, y in shape(LINE_AT)]
    ld.line(pts + [pts[0]], fill=VECTOR_WHITE + (215,), width=S)
    big = Image.alpha_composite(big, line)
    im = big.resize((SIZE, SIZE), Image.LANCZOS)
    # worn metal: a little grain on the band only
    rng = random.Random(41)
    px = im.load()
    for y in range(SIZE):
        for x in range(SIZE):
            r, g, b, a = px[x, y]
            if a > 200 and abs(r - GUNMETAL[0]) < 12:
                n = rng.randint(-7, 7)
                px[x, y] = (max(0, r + n), max(0, g + n), max(0, b + n), a)
    return im


def window_face():
    rng = random.Random(42)
    n = Image.new("L", (256, 256))
    n.putdata([rng.randint(0, 255) for _ in range(256 * 256)])
    # blur a 3 x 3 tiling and keep the middle, so the tile repeats with no seam
    t = Image.new("L", (768, 768))
    for i in range(3):
        for j in range(3):
            t.paste(n, (i * 256, j * 256))
    soft = t.filter(ImageFilter.GaussianBlur(6)).crop((256, 256, 512, 512))
    fine = t.filter(ImageFilter.GaussianBlur(0.7)).crop((256, 256, 512, 512))
    out = Image.new("RGB", (256, 256))
    sp, fp, op = soft.load(), fine.load(), out.load()
    for y in range(256):
        for x in range(256):
            v = (sp[x, y] - 128) * 0.55 + (fp[x, y] - 128) * 0.035
            op[x, y] = tuple(max(0, min(255, int(round(c + v)))) for c in GROUND)
    return out


def main():
    tw = TextureWriter(__file__)
    os.makedirs(OUT, exist_ok=True)
    for src, dst in (("Widgets.ButtonBGAtlas.png", "Button.png"), ("Widgets.ButtonBGAtlasMouseover.png", "ButtonOver.png"),
                     ("Widgets.ButtonBGAtlasClick.png", "ButtonClick.png"), ("Command.BGTex.png", "Command.png")):
        tw.copy(os.path.join(THEME_TEX, src), os.path.join(OUT, dst))
    tw.save(window_frame(), os.path.join(OUT, "WindowFrame.png"))
    tw.save(window_face(), os.path.join(OUT, "WindowFace.png"))
    return tw.report()


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
