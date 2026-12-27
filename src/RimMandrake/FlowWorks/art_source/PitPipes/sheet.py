"""sheet.py out.png: the pipe over each wall, today beside new, 2 m and 10 m, on dirt and on tile"""
import sys
from PIL import Image, ImageDraw, ImageFont
from pipe3d import WORK
S, M, H, L = 1000, 16, 96, 190; F = lambda n: ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", n)
o = Image.new("RGB", (L + 4 * S + 5 * M + 24, H + 2 * S + 3 * M), (24, 24, 26)); d = ImageDraw.Draw(o)
for c, (g, k) in enumerate((g, k) for g in ("Soil", "PavedTile") for k in ("today", "new")):
    x = L + M + c * (S + M) + (24 if c > 1 else 0); d.text((x + S / 2, H / 2), k.upper(), font=F(56), fill=(150, 150, 155) if k == "today" else (255, 190, 120), anchor="mm")
    for r, n in enumerate((4, 20)): o.paste(Image.open(WORK + f"s_{k}_{n}_{g}.png").crop((110, 110, 1210, 1210)).resize((S, S), Image.LANCZOS), (x, H + M + r * (S + M)))
for r, t in enumerate(("2 m\ndeep", "10 m\ndeep")): d.text((L / 2 + 6, H + M + r * (S + M) + S / 2), t, font=F(48), fill="white", anchor="mm", align="center")
o.save(sys.argv[1])
