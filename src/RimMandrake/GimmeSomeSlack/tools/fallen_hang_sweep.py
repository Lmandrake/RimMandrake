#!/usr/bin/env python3
"""fallen_hang_sweep.py: draw the fallen wires of a FallenDump sweep at play zoom, the pole beside each, so a person can look at the shape.

    python3 src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py --no-export --fallen-dump OUT.json   # the shipped C# lays
    python3 src/RimMandrake/GimmeSomeSlack/tools/fallen_hang_sweep.py OUT.json PICTURE.png [--width W] [--title T] [--only-open]

The owner's walk of 2026-12-15 (said S20261215T150347Z-e750): a fallen wire hangs nearly straight down from the pole top, curves onto the
ground near the pole's foot and meanders toward the lost connection, thinner and less stiff than the rod it was. Height is drawn as a
screen-north offset, so "straight down the pole" is the screen line from the insulator to the pole's foot. Offline mock-up, not a capture:
the pole is a plain bar, the wire a flat ribbon of the given width (cells), the hanging part darker than the ground part.
"""
import json
import math
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Polygon, Rectangle  # noqa: E402

PX_PER_CELL = 48          # about play zoom (validation_aerial: 0.32 cell is 15 px)
COMPASS = ["E", "NE", "N", "NW", "W", "SW", "S", "SE"]


def ribbon(pts, w):
    """The polygon of a flat ribbon of width w along pts."""
    if len(pts) < 2:
        return []
    left, right = [], []
    for i, p in enumerate(pts):
        a = pts[max(0, i - 1)]
        b = pts[min(len(pts) - 1, i + 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        tl = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / tl * w / 2, tx / tl * w / 2
        left.append((p[0] + nx, p[1] + nz))
        right.append((p[0] - nx, p[1] - nz))
    return left + right[::-1]


def draw_case(ax, c, width):
    bx, bz = c["base"]
    tips = c["tips"]
    top = max(t[1] for t in tips)
    for (x, z) in c.get("blocked") or []:
        ax.add_patch(Rectangle((x, z), 1, 1, color="#6b6b6b", zorder=1))
    # the pole: its foot at the base point, its top at the insulators, a crossarm through them
    ax.add_patch(Rectangle((bx - 0.11, bz - 0.15), 0.22, top - bz + 0.35, color="#7a5a3a", zorder=3))
    ax.add_patch(Rectangle((min(t[0] for t in tips) - 0.15, top - 0.06), max(t[0] for t in tips) - min(t[0] for t in tips) + 0.3, 0.14,
                           color="#5a4028", zorder=3))
    ax.plot([bx], [bz], marker="o", ms=3, color="#c0c0c0", zorder=6)
    ax.plot([c["brk"][0]], [c["brk"][1]], marker="x", ms=6, color="#d03030", zorder=6)
    for lay in c["lays"]:
        pts = [tuple(p) for p in lay["pts"]]
        g = lay["groundFrom"]
        grounded = g is not None and 0 <= g < len(pts)
        hang, ground = (pts[:g + 1], pts[g:]) if grounded else (pts, [])
        if len(ground) >= 2:
            ax.add_patch(Polygon(ribbon(ground, width), closed=True, color="#202020", zorder=2))
        if len(hang) >= 2:
            ax.add_patch(Polygon(ribbon(hang, width), closed=True, color="#101010", zorder=4))
        if grounded:
            ax.plot([pts[g][0]], [pts[g][1]], marker=".", ms=3, color="#40c040", zorder=7)


def main(argv):
    src, out = argv[1], argv[2]
    width = float(argv[argv.index("--width") + 1]) if "--width" in argv else 0.14
    title = argv[argv.index("--title") + 1] if "--title" in argv else src
    cases = json.load(open(src))["cases"]
    if "--only-open" in argv:
        cases = [c for c in cases if not c["wall"]]
    if "--pick" in argv:   # --pick dir:len:ht:wall,... (wall 0/1)
        want = [tuple(s.split(":")) for s in argv[argv.index("--pick") + 1].split(",")]
        cases = [c for w in want for c in cases if (str(c["dir"]), "%g" % c["len"], "%g" % c["ht"], "1" if c["wall"] else "0") == w]
    cols = 4
    rows = max(1, math.ceil(len(cases) / cols))
    span = 9.0   # cells shown each side of the base in a panel (cropped per case below)
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 5.2, rows * 5.2), squeeze=False)
    for i, c in enumerate(cases):
        ax = axes[i // cols][i % cols]
        ax.set_facecolor("#c8b48c")
        draw_case(ax, c, width)
        bx, bz = c["base"]
        xs = [p[0] for l in c["lays"] for p in l["pts"]] + [bx, c["brk"][0]]
        zs = [p[1] for l in c["lays"] for p in l["pts"]] + [bz, max(t[1] for t in c["tips"]) + 0.4, c["brk"][1]]
        x0, x1, z0, z1 = min(xs) - 0.8, max(xs) + 0.8, min(zs) - 0.8, max(zs) + 0.8
        half = max(x1 - x0, z1 - z0, 4.0) / 2
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        half = min(half, span)
        ax.set_xlim(cx - half, cx + half)
        ax.set_ylim(cz - half, cz + half)
        ax.set_aspect("equal")
        ax.set_xticks(range(int(cx - half), int(cx + half) + 1))
        ax.set_yticks(range(int(cz - half), int(cz + half) + 1))
        ax.tick_params(labelbottom=False, labelleft=False, length=0)
        ax.grid(True, color="#00000018", lw=0.5)
        ax.set_title("to %s, break %g cells, insulator %g%s" % (COMPASS[c["dir"]], c["len"], c["ht"], ", wall" if c["wall"] else ""), fontsize=10)
    for j in range(len(cases), rows * cols):
        axes[j // cols][j % cols].axis("off")
    fig.suptitle(title, fontsize=13)
    fig.tight_layout()
    fig.savefig(out, dpi=96)
    print("wrote %s (%d cases)" % (out, len(cases)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
