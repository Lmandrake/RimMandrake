"""RIMMANDRAKE_FIX_STEEL_BRIDGE_RAILS_TOWERS_CABLES_AND_JETTY_LOAD: one railing, on the deck edge.

His walk 2026-12-12 (stations 61 and 58): "Appears to have TWO railings now, one correct and one incorrect ... Railings
are too far out." Building_SuspensionRailing.Print moves each edge picture's 1-cell plane by
RM_RailingLayerMath.RailPlaneShift(deckWidth), on the assumption that the picture draws its rail EdgeRailLine cells out
from the plane's centre. This test holds every railing edge picture (base and the four looks) to that assumption: the
opaque rail band's centre lies within 0.05 cells of EdgeRailLine, measured on the PNG. The C# case
RailingLayer_rail_lands_on_deck_edge holds the shift; together the drawn rail lands within 0.08 cells of the deck edge.

Can-fail: --canfail checks two centered but separate bands and moves one picture's band inward.
    python3 src/RimMandrake/FlowWorks/selftest_flowworks_railing_on_deck.py [--canfail]
"""
from __future__ import annotations

import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MATH = os.path.join(HERE, "Source", "Pits", "Suspension", "RM_RailingLayerMath.cs")
TEX = os.path.join(HERE, "Textures")
TOL = 0.05


def edge_rail_line() -> float:
    m = re.search(r"public const float EdgeRailLine = ([\d.]+)f;", open(MATH, encoding="utf-8").read())
    if not m:
        raise SystemExit("FAIL: RM_RailingLayerMath.EdgeRailLine not found")
    return float(m.group(1))


def band_centre(alpha_rows: list[int], w: int, h: int) -> float | None:
    """Cells from the plane's centre to the centre of the rows where more than 30% of the row is opaque (top = outward)."""
    ys = [y for y, r in enumerate(alpha_rows) if r > 0.3 * w]
    if not ys:
        return None
    tot = sum(alpha_rows[y] for y in ys)
    cy = sum(y * alpha_rows[y] for y in ys) / tot
    return 0.5 - (cy + 0.5) / h


def has_duplicate_band(alpha):
    """Find separate opaque components wide enough to be a rail band."""
    from PIL import ImageDraw

    mask = alpha.point(lambda a: 255 if a > 128 else 0)
    w, h = mask.size
    px = mask.load()
    bands = 0
    for y in range(h):
        for x in range(w):
            if px[x, y] != 255:
                continue
            ImageDraw.floodfill(mask, (x, y), 128)
            component = mask.point(lambda a: 255 if a == 128 else 0)
            bounds = component.getbbox()
            if any(sum(px[col, row] == 128 for col in range(bounds[0], bounds[2])) > 0.3 * w
                   for row in range(bounds[1], bounds[3])):
                bands += 1
            mask.paste(0, (0, 0, w, h), component)
            if bands > 1:
                return True
    return False


def rows_of(path: str) -> tuple[list[int], int, int]:
    from PIL import Image
    a = Image.open(path).convert("RGBA").split()[3]
    w, h = a.size
    px = a.load()
    return [sum(1 for x in range(w) if px[x, y] > 128) for y in range(h)], w, h


def main() -> int:
    canfail = "--canfail" in sys.argv
    line = edge_rail_line()
    paths = sorted(glob.glob(os.path.join(TEX, "**", "RM_SuspensionRailing_Edge.png"), recursive=True))
    if len(paths) < 5:
        print("UNMEASURED: %d railing edge pictures on disk (want base + 4 looks; a slim clone holds no PNG: "
              "scratch_clone.py shape . --full)" % len(paths))
        return 2
    from PIL import Image, ImageDraw

    # Two disconnected full-width rails average to the nominal line.
    if canfail:
        duplicate = Image.new("L", (100, 100))
        draw = ImageDraw.Draw(duplicate)
        draw.line((0, 5, 99, 5), fill=255)
        draw.line((0, 14, 99, 14), fill=255)
        if not has_duplicate_band(duplicate):
            raise AssertionError("the duplicate rail negative control passed")
    fails = []
    for i, p in enumerate(paths):
        rows, w, h = rows_of(p)
        if canfail and i == 0:
            rows = [0] * 40 + rows[:-40]
        c = band_centre(rows, w, h)
        rel = os.path.relpath(p, TEX)
        with Image.open(p) as picture:
            duplicate = has_duplicate_band(picture.convert("RGBA").getchannel("A"))
        if duplicate:
            fails.append("%s: separate opaque rail bands" % rel)
        elif c is None or abs(c - line) > TOL:
            fails.append("%s: rail band centre %s cells out, EdgeRailLine %.2f (tolerance %.2f)" % (
                rel, "none" if c is None else "%.3f" % c, line, TOL))
        else:
            print("  ok %s: rail at %.3f cells out" % (rel, c))
    if fails:
        print("FAIL\n  " + "\n  ".join(fails))
        return 1
    print("PASS: %d railing pictures draw their rail at EdgeRailLine %.2f +/- %.2f" % (len(paths), line, TOL))
    return 0


if __name__ == "__main__":
    sys.exit(main())
