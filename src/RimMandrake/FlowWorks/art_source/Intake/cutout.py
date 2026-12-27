"""cutout.py: <Look>/raw.png (the drawn intake) -> <Look>/RM_PoolIntake.png, 512 x 512: the drawn drum and strainer, with the
four arms of the look's own liquid pump laid back pixel for pixel. The approved Scrapper picture is never written."""
import argparse
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../Outlet"))
from cut import pre, un, warp
from guide import LOOKS, pump

m = Image.new("L", (512, 512), 0); d = ImageDraw.Draw(m)
for box in ((0, 190, 96, 330), (416, 190, 512, 330), (190, 0, 322, 104), (190, 388, 322, 512)):     # west, east, north, south
    d.rectangle(box, fill=255)
W = np.asarray(m.filter(ImageFilter.GaussianBlur(2))).astype(np.float32)[..., None] / 255; hard = W[..., 0] >= .99
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("looks", nargs="*", metavar="Look")
looks = parser.parse_args().looks or LOOKS
for look in looks:
    if look not in LOOKS:
        parser.error(f"invalid choice: {look!r} (choose from {', '.join(LOOKS)})")

for look in looks:
    raw = pre(Image.open(os.path.join(HERE, look, "raw.png"))); q = pre(pump(look))
    err, k, dx, dy = min((float(np.abs(warp(raw, k, dx, dy) - q)[hard].mean()), k, dx, dy)
                         for k in (.99, 1, 1.01) for dx in range(-3, 4) for dy in range(-3, 4))
    im = un(warp(raw, k, dx, dy) * (1 - W) + q * W); im.save(os.path.join(HERE, look, "RM_PoolIntake.png"))
    same = np.abs(np.asarray(im).astype(int) - np.asarray(un(q)))[W[..., 0] >= .9999].max()
    print(f"{look}: scale {k}, moved ({dx}, {dy}), arms off by {err:.1f} before they were laid back, by {same} after; "
          f"box {im.getbbox()}, pump {pump(look).getbbox()}")
