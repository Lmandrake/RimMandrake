"""guide.py: the geometry guide of the water intake for each look -> <Look>/guide.png: the look's own liquid pump, whole, with
the lid replaced by the approved intake's rim, eight lugs and perforated plate, at the pump's own rim ellipse."""
import math
import os
import sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../Outlet"))
from guide import LOOKS, pump
K = 4                                          # work at 2048
CX, CY, RX, RY = 257, 211, 139, 81             # the pump's top rim (512 canvas)
R = RY / RX
# rim, lug, plate, hole
PAL = {"Industrial": ((92, 90, 88), (196, 172, 128), (122, 112, 100), (8, 8, 8)),
       "Modern": ((200, 204, 210), (232, 234, 238), (92, 150, 200), (8, 12, 18)),
       "Futuristic": ((186, 186, 184), (236, 236, 238), (226, 226, 232), (8, 10, 12))}


def guide(look):
    rim, lug, plate, hole = PAL[look]
    im = pump(look).resize((512 * K, 512 * K), Image.LANCZOS); d = ImageDraw.Draw(im)

    def el(cx, cy, r, c, ry=None):
        d.ellipse([(cx - r) * K, (cy - (ry or r * R)) * K, (cx + r) * K, (cy + (ry or r * R)) * K], fill=c + (255,))
    el(CX, CY, RX, rim, RY)
    el(CX, CY, 117, tuple(v // 3 for v in plate)); el(CX, CY + 4, 113, plate)
    for j, n in enumerate((3, 4, 5, 4, 3)):    # nineteen big holes, as the approved plate
        for i in range(n):
            el(CX + (i - (n - 1) / 2) * 42, CY + 4 + (j - 2) * 36.4 * R, 16, hole)
    for a in range(0, 360, 45):
        x, y = CX + 128 * math.cos(math.radians(a)), CY + 128 * R * math.sin(math.radians(a))
        d.rounded_rectangle([(x - 11) * K, (y - 7) * K, (x + 11) * K, (y + 7) * K], 2 * K, fill=lug + (255,)); el(x, y, 4.5, rim)
    return im.resize((1024, 1024), Image.LANCZOS)


if __name__ == "__main__":
    for look in LOOKS:
        os.makedirs(os.path.join(HERE, look), exist_ok=True)
        guide(look).save(os.path.join(HERE, look, "guide.png"))
