"""selftest_campfire_block_reading: the reading of RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK on made pictures.

The danger it guards: the deciding scene (scene_artboard_campfire.py) calls a capture true when it draws the flat dark block over
the campfire (the fault a judge refused embers for, 2026-12-15), or calls a true capture a block. Made pictures of the rect
(3, 5, 12, 8) at 32 px per cell: a seeded noisy brown ground, a campfire at cell (9, 9) lighter than the ground under a grey haze.
The capture is drawn true, under one flat dark block of 3x3 cells (the fault), under a textured dark cover (a block with noise),
or under a faint shade (between the readings); and a frame that itself has the block is not a control.
Run: python3 src/RimMandrake/Ignition/proof/selftest_campfire_block_reading.py
"""
import os
import random
import sys
import tempfile

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import campfire_block_reading as R  # noqa: E402

RECT, CELL, PPC = (3, 5, 12, 8), (9, 9), 32
FAILS = []


def cell_box(cx, cz, r):
    x0, z0, w, h = RECT
    return ((cx - r - x0) * PPC, (z0 + h - 1 - cz - r) * PPC, (cx + r + 1 - x0) * PPC - 1, (z0 + h - cz + r) * PPC - 1)


def picture(path, cover=None, shade=0):
    rnd = random.Random(7)
    im = Image.new("RGB", (RECT[2] * PPC, RECT[3] * PPC))
    pix = im.load()
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            n = rnd.randint(-12, 12)
            pix[x, y] = (110 + n, 90 + n, 72 + n)
    d = ImageDraw.Draw(im)
    l, t, r, b = cell_box(CELL[0], CELL[1], 0)
    for y in range(t + 6, b - 6):
        for x in range(l + 6, r - 6):
            n = rnd.randint(-10, 10)
            pix[x, y] = (150 + n, 130 + n, 85 + n)          # the fire under its haze: lighter than the ground
    if cover == "flat":
        d.rectangle(cell_box(CELL[0], CELL[1], 1), fill=(24, 21, 16))
    elif cover == "textured":
        l, t, r, b = cell_box(CELL[0], CELL[1], 1)
        for y in range(t, b + 1):
            for x in range(l, r + 1):
                n = rnd.randint(-8, 8)
                pix[x, y] = (40 + n, 34 + n, 26 + n)
    if shade:
        l, t, r, b = cell_box(CELL[0], CELL[1], 0)
        for y in range(t, b + 1):
            for x in range(l, r + 1):
                c = pix[x, y]
                pix[x, y] = tuple(max(0, v - shade) for v in c)
    im.save(path)
    return path


def expect(name, texture, frame, verdict):
    got = R.read(RECT, CELL, texture, frame)
    ok = got["verdict"] == verdict
    print(("ok   " if ok else "FAIL ") + "%s: %s (%s)" % (name, got["verdict"], got["why"]))
    if not ok:
        FAILS.append(name)


def main():
    d = tempfile.mkdtemp(prefix="campfire_reading_")
    true_ = picture(os.path.join(d, "true.png"))
    flat = picture(os.path.join(d, "flat.png"), cover="flat")
    textured = picture(os.path.join(d, "textured.png"), cover="textured")
    faint = picture(os.path.join(d, "faint.png"), shade=25)
    expect("a true capture passes", true_, true_, "PASS")
    expect("the flat dark block fails", flat, true_, "FAIL")
    expect("a textured dark cover fails by the fire's lift", textured, true_, "FAIL")
    expect("a faint shade on the fire decides nothing", faint, true_, "UNDECIDED")
    expect("a frame with the block is no control", true_, flat, "UNDECIDED")
    print("selftest_campfire_block_reading: %s" % ("FAIL " + ", ".join(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
