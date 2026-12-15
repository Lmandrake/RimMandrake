"""The reading of RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK: does the off-screen capture (target 'texture')
show a calm campfire under its smoke as the game's own frame (target 'frame') shows it, or a flat dark block over it?

Two quantities, each read on a picture of the capture rect (x0, z0, w, h; px per cell = picture width / w; v down):
  flat   the share of the pixels of the 5x5 cells around the fire that are one exact RGB colour of luminance under DARK.
         Ground, smoke and fire are textured, so on a true picture no one colour covers more than a few pixels; the block of
         2026-12-15 was one colour, (24, 21, 16), over 0.41 of those cells (cf_artboard.png, evidence_artboard_campfire_2026-12-15).
  lift   the mean luminance of the fire's own cell minus that of the ring of cells two away from it: the fire under its haze
         is lighter than the ground around it; under the block it is far darker.

The two readings (CLAUDE.md, a check that reads a quantity), written before the first run:
  works   texture flat at most FLAT_OK, and the texture's lift within LIFT_OK of the frame's (the campfire shows as in the frame);
  fails   texture flat at least FLAT_BAD, or the texture's lift at least LIFT_BAD under the frame's (a dark cover on the fire).
Anything between, or a frame that itself reads flat over FLAT_OK (the frame is not a true control), decides nothing:
UNDECIDED, and a look at the two pictures decides.

Pure: Pillow and the standard library only, so selftest_campfire_block_reading.py runs it on made pictures.
"""
from collections import Counter

from PIL import Image

DARK = 60          # luminance (0..255) under which one flat colour counts as a dark cover
FLAT_OK = 0.02     # a true picture: no one dark colour over 2% of the 5x5 cells (the screen twin read 0.003)
FLAT_BAD = 0.10    # the block: one dark colour over a tenth of them (the fault read 0.41)
LIFT_OK = 15.0     # texture lift within this of the frame's: the fire reads alike
LIFT_BAD = 40.0    # texture lift this far under the frame's: the fire is covered


def _lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _box(im, rect, cell, r):
    """-> the RGB crop of the cells within r of cell (a square of 2r+1 cells), clipped to the picture."""
    x0, z0, w, h = rect
    ppc = im.size[0] / float(w)
    fx, fz = cell
    left, right = (fx - r - x0) * ppc, (fx + r + 1 - x0) * ppc
    top, bottom = (z0 + h - 1 - fz - r) * ppc, (z0 + h - fz + r) * ppc
    box = (max(0, int(round(left))), max(0, int(round(top))), min(im.size[0], int(round(right))), min(im.size[1], int(round(bottom))))
    return im.crop(box).convert("RGB")


def _pixels(img):
    get = getattr(img, "get_flattened_data", None) or img.getdata
    return list(get())


def measure(path, rect, cell):
    """-> {"flat", "flat_colour", "lift"} of one picture."""
    im = Image.open(path)
    big = _pixels(_box(im, rect, cell, 2))
    colour, n = Counter(big).most_common(1)[0]
    flat = n / float(len(big)) if _lum(colour) < DARK else 0.0
    inner = _pixels(_box(im, rect, cell, 0))
    mid = _pixels(_box(im, rect, cell, 1))
    ring_sum = sum(_lum(p) for p in big) - sum(_lum(p) for p in mid)
    ring_n = len(big) - len(mid)
    lift = sum(_lum(p) for p in inner) / float(len(inner)) - (ring_sum / float(ring_n) if ring_n else 0.0)
    return {"flat": round(flat, 4), "flat_colour": list(colour), "lift": round(lift, 1)}


def read(rect, cell, texture_path, frame_path):
    """-> {"verdict": PASS|FAIL|UNDECIDED, "why", "texture": measure, "frame": measure}."""
    t, f = measure(texture_path, rect, cell), measure(frame_path, rect, cell)
    out = {"texture": t, "frame": f}
    under = f["lift"] - t["lift"]
    if t["flat"] >= FLAT_BAD:
        return dict(out, verdict="FAIL", why="one dark colour %s covers %.2f of the fire's 5x5 cells (fails at %.2f)" % (
            t["flat_colour"], t["flat"], FLAT_BAD))
    if under >= LIFT_BAD:
        return dict(out, verdict="FAIL", why="the fire's cell reads %.0f darker against its ring than in the frame (fails at %.0f)" % (
            under, LIFT_BAD))
    if f["flat"] > FLAT_OK:
        return dict(out, verdict="UNDECIDED", why="the frame itself reads flat %.2f: not a true control" % f["flat"])
    if t["flat"] <= FLAT_OK and abs(under) <= LIFT_OK:
        return dict(out, verdict="PASS", why="no flat cover (%.3f) and the fire reads as in the frame (lift %.0f vs %.0f)" % (
            t["flat"], t["lift"], f["lift"]))
    return dict(out, verdict="UNDECIDED", why="between the readings: flat %.3f, lift %.0f vs the frame's %.0f" % (
        t["flat"], t["lift"], f["lift"]))
