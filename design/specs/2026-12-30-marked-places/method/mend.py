"""mend.py - lays a few kinds that were painted again (draw.sh again:<kind>,<kind>..) into the two sheets, each over its old picture.

  python3 mend.py PICTURE.png Oasis,Uplink,JunkField,OldQuarry

PICTURE has the living forms in its top row and the spent ones under them, in the order of the names. A new form is as wide as 0.82 of a cell, as the
others are. It writes assets/sheet.webp and assets/spent.webp; run bake.py after it.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from prompts import KINDS  # noqa: E402

WIDE = 0.82          # of a cell


def pieces(a, cols, rows):
    """{(row, column): mask} of what is painted, each connected piece in the cell that holds its middle."""
    label, n = nd.label(a[..., 3] > 60, np.ones((3, 3)))
    out = {}
    for k, (y, x) in enumerate(nd.center_of_mass(label > 0, label, range(1, n + 1)), 1):
        cell = int(y / a.shape[0] * rows), int(x / a.shape[1] * cols)
        out.setdefault(cell, np.zeros(label.shape, bool))
        out[cell] |= label == k
    return {c: nd.binary_dilation(m, iterations=3) for c, m in out.items()}


def main(picture, names):
    new = np.asarray(Image.open(picture).convert("RGBA"))
    found = pieces(new, len(names), 2)
    for row, sheet in enumerate(("sheet", "spent")):
        path = os.path.join(HERE, "..", "assets", sheet + ".webp")
        old = np.asarray(Image.open(path).convert("RGBA")).copy()
        cell, there = old.shape[0] / 4, pieces(old, 4, 4)
        for i, name in enumerate(names):
            at = divmod(list(KINDS).index(name), 4)
            if at in there:
                old[there[at]] = 0
            mask = found[row, i]
            ys, xs = np.where(mask)
            thing = np.where(mask[..., None], new, 0).astype("uint8")[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            k = WIDE * cell / max(thing.shape[:2])
            im = Image.fromarray(thing, "RGBA").resize((round(thing.shape[1] * k), round(thing.shape[0] * k)), Image.LANCZOS)
            whole = Image.fromarray(old, "RGBA")
            whole.alpha_composite(im, (round((at[1] + 0.5) * cell - im.width / 2), round((at[0] + 0.5) * cell - im.height / 2)))
            old = np.asarray(whole).copy()
        Image.fromarray(old, "RGBA").save(path, quality=92, method=6)
        print(sheet, "holds", ", ".join(names))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2].split(","))
