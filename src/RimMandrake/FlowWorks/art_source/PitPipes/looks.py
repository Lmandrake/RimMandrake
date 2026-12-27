"""looks.py out.png: each other look, today beside new, over the walls of a 2 m and a 10 m pit and into the ground. Reads the pictures that
scene.py made: WORK/<Look>/s_<today|new>_<depth>_Soil.png, depth 0 for the ground"""
import sys
from PIL import Image, ImageDraw, ImageFont
from pipe3d import LOOKS, WORK
S, M, G, H, T = 700, 12, 30, 150, 64; F = lambda n: ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", n)
cols = [(n, k) for n in (4, 20, 0) for k in ("today", "new")]; X = [M + i * (S + M) + i // 2 * G for i in range(6)]
o = Image.new("RGB", (X[-1] + S + M, H + 3 * (S + T + M)), (24, 24, 26)); d = ImageDraw.Draw(o)
for i, t in enumerate(("2 m deep pit", "10 m deep pit", "Into the ground")): d.text((X[2 * i] + S + M / 2, 42), t, font=F(52), fill="white", anchor="mm")
for x, (n, k) in zip(X, cols): d.text((x + S / 2, 112), k.upper(), font=F(40), fill=(150, 150, 155) if k == "today" else (255, 190, 120), anchor="mm")
for r, L in enumerate(LOOKS[1:]):
    y = H + r * (S + T + M); d.text((X[0], y + T / 2), L, font=F(44), fill="white", anchor="lm")
    for x, (n, k) in zip(X, cols):
        im = Image.open(f"{WORK}{L}/s_{k}_{n}_Soil.png"); m = im.width // 2; h = 528 if n == 0 else 550; o.paste(im.crop((m - h, m - h, m + h, m + h)).resize((S, S), Image.LANCZOS), (x, y + T))
o.save(sys.argv[1])
