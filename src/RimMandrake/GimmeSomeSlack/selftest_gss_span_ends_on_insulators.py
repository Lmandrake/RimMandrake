#!/usr/bin/env python3
"""T_SPAN_ENDS_ON_INSULATORS_OFFLINE (GimmeSomeSlack, owner round 2 B23: every span wire ends exactly at an insulator tip).

Reads all three insulator points in Source/Aerial/PoleGeometryTable.cs against the wired pole PNG. The two Scrapper
center tips have visual references because the post extends above them. The other tips are checked from the PNG:
  * BODY: 20 rows under the point, the opaque run that holds the point's column is an insulator-sized body (at most
    0.40 cell wide), and the point lies in that run's middle 60 % (not on its edge, not out on a painted cable stub);
  * TIP: the first opaque row of the five columns around the point is within 3 rows (0.023 cell) of the point's row.
Red on 2026-12-04's table: Industrial/RM_AerialMast's outer points sat on the painted cable stubs, about 0.07 cell
outside their insulators and 5 rows above them (owner, ArchBig 1.7, station 39: "Power pole cables no longer connect
properly."). --plant moves every outer point 0.09 cell outward and every middle point above the sprite.
The check must refuse each moved point.
Exit 0 PASS, 1 FAIL, 2 COULD NOT LOOK (a PNG or the table is missing).

    python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_span_ends_on_insulators.py [--plant]
"""
import os
import re
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "Source", "Aerial", "PoleGeometryTable.cs")
STY = os.path.join(HERE, "Textures", "RimMandrake", "GimmeSomeSlack", "Aerial", "Styles")
FILES = {"RM_AerialMast": "AerialMast.png", "RM_AerialLampMast": "AerialLampMast.png"}
BODY_BELOW, BODY_MAX, MIDDLE, TIP_ROWS = 20, 0.40 * 128, 0.60, 3
# Tip pixels read by eye under the splintered post on the gridded Scrapper art.
CENTER_TIP_PIXELS = {"Scrapper/RM_AerialMast": (148, 42), "Scrapper/RM_AerialLampMast": (134, 25)}


def table(path):
    text = open(path, encoding="utf-8").read()
    body = text[text.index("Insulators()"):]
    rows = {}
    for key, vecs in re.findall(r'd\["(\w+/\w+)"\] = new\[\] \{ (.*?) \};', body):
        rows[key] = [(float(x), float(z)) for x, z in re.findall(r"Vector2\((-?[\d.]+)f, (-?[\d.]+)f\)", vecs)]
    return rows


def faults(alpha, x, z, reference=None):
    """Why the point (x, z) is not on an insulator tip of the picture, or [] when it is."""
    w, h = alpha.size
    col, row = (x + 1.0) * 128.0 - 0.5, (3.5 - z) * 128.0
    c, r = int(round(col)), int(round(row)) + BODY_BELOW
    out = []
    if not (0 <= c < w and 0 <= r < h) or alpha.getpixel((c, r)) <= 128:
        return ["no opaque body %d rows under the point (column %.1f)" % (BODY_BELOW, col)]
    lo = hi = c
    while lo > 0 and alpha.getpixel((lo - 1, r)) > 128:
        lo -= 1
    while hi < w - 1 and alpha.getpixel((hi + 1, r)) > 128:
        hi += 1
    width = hi - lo + 1
    edge = (1.0 - MIDDLE) / 2.0 * width
    if width > BODY_MAX:
        out.append("the body under the point is %d px wide, no insulator" % width)
    elif not lo + edge <= col <= hi - edge:
        out.append("column %.1f is off the middle of its insulator (columns %d-%d)" % (col, lo, hi))
    if reference is None:
        top = min(next((y for y in range(h // 2) if alpha.getpixel((cc, y)) > 128), h)
                  for cc in range(max(0, c - 2), min(w, c + 3)))
    else:
        tip_col, top = reference
        if abs(col - tip_col) > 3:
            out.append("column %.1f is away from the visually measured tip (column %d)" % (col, tip_col))
    if abs(top - row) > TIP_ROWS:
        out.append("row %.1f is %.1f rows from the insulator tip (row %d)" % (row, row - top, top))
    return out


def run(rows, plant=0.0):
    bad, seen = [], 0
    for key, pts in sorted(rows.items()):
        look, defn = key.split("/")
        png = os.path.join(STY, look, FILES[defn])
        if not os.path.exists(png):
            raise FileNotFoundError(png)
        alpha = Image.open(png).convert("RGBA").getchannel("A")
        for i, (x, z) in enumerate(pts):
            if i == 1:
                reference = CENTER_TIP_PIXELS.get(key)
                if plant:
                    z = 3.900
            else:
                reference = None
                x += -plant if i == 0 else plant
            seen += 1
            for why in faults(alpha, x, z, reference):
                bad.append("%s insulator %d (%.3f, %.3f): %s" % (key, i, x, z, why))
    return seen, bad


def order_faults(rows):
    return [key + ": insulators must be ordered left to right"
            for key, pts in sorted(rows.items())
            if any(left[0] >= right[0] for left, right in zip(pts, pts[1:]))]


def main(argv):
    try:
        rows = table(TABLE)
        if len(rows) != 8 or any(len(p) != 3 for p in rows.values()):
            print("COULD NOT LOOK: want 8 look/def rows of 3 insulators in %s, read %d" % (TABLE, len(rows)))
            return 2
        seen, bad = run(rows)
        bad += order_faults(rows)
        if "--plant" in argv:
            swapped = dict(rows)
            key = "Industrial/RM_AerialMast"
            swapped[key] = list(reversed(rows[key]))
            caught = order_faults(swapped) == [key + ": insulators must be ordered left to right"]
            print("plant: swapped Industrial mast outer tips: %s" % ("refused" if caught else "NOT CAUGHT"))
            if not caught:
                bad.append("the swapped outer tips were not caught")
        if "--plant" in argv:
            pseen, pbad = run(rows, plant=0.09)
            caught = len({b.split(":")[0] for b in pbad})
            print("plant: outer points moved outward and middle points above the sprite: %d of %d refused" % (caught, pseen))
            if caught != pseen:
                bad.append("the plant was not caught on every point: %d of %d" % (caught, pseen))
    except FileNotFoundError as e:
        print("COULD NOT LOOK: missing %s (a slim clone holds no PNG: scratch_clone.py shape . --full)" % e)
        return 2
    for b in bad:
        print("FAIL " + b)
    print("%s: %d insulator points, %d faults" % ("PASS" if not bad else "FAIL", seen, len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
