#!/usr/bin/env python3
"""Girth fit of the Scrapper, Industrial and Futuristic Flange and Coupler (FLANGE_GIRTH_FIX_OTHER_LOOKS_STILL_SKINNY).

Measured 2026-12-01: as shipped (86514cb72b, kept here in orig/<Look>/), each of these rings is 33 px (Flange) or 31 px
(Coupler) across the pipe on a 128 px canvas drawn at LiquidJoinRule.FlangeSize 0.5 cell: 0.129 / 0.121 cell, thinner
than the 0.136-cell bore of the pipe it bolts onto. The Modern ring had the same fault and was fixed by
art_source/ModernStyle/girth_fit.py; this applies the same geometry-only widening (girth_fit.fit: rows repeated across
the pipe, the profile along the pipe and so the C# anchor untouched) to the other three looks.

Two differences from Modern:
  * the rows to repeat. Modern's picker takes rows with no silver pixel; these rings are steel or rust all over, so it
    finds none. PLAIN names, per ring, one row in each flat gap between bolts, so the bolts stay round.
  * the target. RING_CELLS 0.19 cell (49 px, x1.41 the bore) and not Modern's 0.20: the Scrapper pump's own end flange
    is 0.197 cell, and a tank coupler must be no wider than the pump's flange (selftest_fw_join_girth's upper bound).

Usage: girth_fit_looks.py OUT_DIR   writes OUT_DIR/Joins/<Look>/{Flange,Coupler}.png (ready to install)"""
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ModernStyle"))
import girth_fit as gf  # noqa: E402

ORIG = HERE / "orig"
LOOKS = ("Scrapper", "Industrial", "Futuristic")
PIECES = ("Flange", "Coupler")
RING_CELLS = 0.19
# The rows repeated in each ring: one row in each flat gap between bolts, and one in the plain body just inside an end where the bolts need it to sit centred,
# chosen by eye on a 12x row-labelled enlargement of orig/ (2026-12-01). Repeating them lengthens the gaps and leaves every
# bolt round. An automatic picker was tried first and refused: rows that change least read over every column, or the
# local minima read over the bolt columns only, both took rows inside the rust and steel bolts and stretched them to ovals.
PLAIN = {
    ("Scrapper", "Flange"): [49, 57, 67],      # no row below the last bolt: the ring already has more body there (judge polish)
    ("Scrapper", "Coupler"): [54, 59, 64, 69, 74],
    ("Industrial", "Flange"): [49, 57, 68, 77],
    ("Industrial", "Coupler"): [55, 66, 75],
    ("Futuristic", "Flange"): [51, 58, 68, 78],
    ("Futuristic", "Coupler"): [53, 58, 63, 67, 72],
}


def build(look, piece, cells=RING_CELLS):
    rows = PLAIN[(look, piece)]
    return gf.fit(Image.open(ORIG / look / (piece + ".png")), cells=cells, plain=lambda a, y0, y1: rows)


def main(out):
    for look in LOOKS:
        for piece in PIECES:
            p = Path(out) / "Joins" / look / (piece + ".png")
            p.parent.mkdir(parents=True, exist_ok=True)
            im = build(look, piece)
            im.save(p)
            c = gf.across_cells(im)
            print("%s  across %.3f cell (bore %.3f, x%.2f)" % (p, c, gf.BORE, c / gf.BORE))


if __name__ == "__main__":
    main(sys.argv[1])
