#!/usr/bin/env python3
"""human_heads.py: a layer cut from a magenta mannequin keeps its own tone and alpha, goes back on its head after the
painter moved it, and the jobs of a layer edit the finished render of its base head in the same view. No network, no queue."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

import human_heads as H  # noqa: E402

fails = []


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


# --- unmix: known grey g over magenta at known cover k
im = Image.new("RGBA", (4, 1))
for x, (g, k) in enumerate(((200, 0.0), (200, 0.5), (0, 0.0), (0, 1.0))):
    r = round(255 * k + g * (1 - k))
    im.putpixel((x, 0), (r, round(g * (1 - k)), r, 255))
lay, man = H.unmix(im)
px = [lay.getpixel((x, 0)) for x in range(4)]
check(px[0] == (200, 200, 200, 255), f"pure grey paint is kept whole {px[0]}")
check(110 <= px[1][3] <= 145 and abs(px[1][0] - 200) <= 12, f"a half-covered pixel is half the layer, in the layer's tone {px[1]}")
check(px[2] == (0, 0, 0, 255), f"black paint is a layer, not mannequin {px[2]}")
check(px[3][3] == 0 and man.getpixel((3, 0)) == 255, "flat magenta is mannequin only")

# --- seat: the painter shrank the head to 0.94 and moved it 14 px; the move found puts it back
head = Image.new("RGBA", (512, 512))
ImageDraw.Draw(head).ellipse((160, 150, 350, 370), fill=(230, 230, 230, 255))
ImageDraw.Draw(head).rectangle((230, 340, 290, 380), fill=(230, 230, 230, 255))
f, dx, dy = 0.94, 14 + 256 * 0.06, -9 + 256 * 0.06
drawn = head.transform((512, 512), Image.AFFINE, (1 / f, 0, -dx / f, 0, 1 / f, -dy / f), Image.BICUBIC)
A = np.asarray(drawn.getchannel("A")).copy()
hair = np.zeros_like(A)
hair[:210] = np.asarray(drawn.getchannel("A").filter(ImageFilter.MaxFilter(15)))[:210]
A[:210] = 0
layer = Image.merge("RGBA", [Image.new("L", (512, 512), 128)] * 3 + [Image.fromarray(hair)])
(sf, sx, sy), q = H.seat(head, Image.fromarray(A), layer)
back = [sf * (f * p + d) + s for p, d, s in ((255, dx, sx), (370, dy, sy))]     # where the chin lands
check(q > H.SEAT_MIN and abs(back[0] - 255) < 6 and abs(back[1] - 370) < 6, f"a moved mannequin goes back on its head: {back} q {q:.3f}")
other = Image.new("RGBA", (512, 512))
ImageDraw.Draw(other).rectangle((60, 230, 450, 300), fill=(230, 230, 230, 255))
_, q2 = H.seat(other, Image.fromarray(A), layer)
check(q2 < H.SEAT_MIN, f"a mannequin of another shape is a poor seat ({q2:.3f})")

# --- compose_moves
a, b = (0.5, 10, 20), (1.2, -3, 4)
p = (100, 200)
one = [b[0] * (a[0] * v + a[i + 1]) + b[i + 1] for i, v in enumerate(p)]
c = H.compose_moves(a, b)
check(all(abs(c[0] * v + c[i + 1] - one[i]) < 1e-9 for i, v in enumerate(p)), "two moves in one")

# --- the jobs
for kind, key in H.parts("all"):
    rows = H.rows_for(kind, key, 2, head_round=3)
    if kind == "head":
        check(len(rows) == 1 and rows[0]["facings"] == ["south", "east", "north"] and "derive_from" not in rows[0], f"{key}: one row, three views")
    else:
        base = H.KINDS[kind][key]["base"]
        check([r["derive_from"] for r in rows] == [f"human_{base}_v3_{v}" for v in H.VIEWS[kind]]
              and [r["id"] for r in rows] == [f"human_{key}_v2_{v}" for v in H.VIEWS[kind]] and base in H.HEADS,
              f"{key}: each view edits its base head's render in that view")
    check(all("outline" not in r["prompt"].replace("same outline on", "") for r in rows), f"{key}: the prompt asks for no drawn outline")
try:
    H.parts("hair", ["no_such"])
    check(False, "an unknown part is refused")
except SystemExit as e:
    check("no_such" in str(e), "an unknown part is refused by name")
# feather: pigment fades from its old edge inward; nothing spreads out of it (into an eye), and the middle keeps its strength
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
sq = np.zeros((128, 128, 4), "uint8")
sq[32:96, 32:96] = 255
f = np.asarray(H.feather(Image.fromarray(sq, "RGBA"), 5))[..., 3]
check(f[64, 64] == 255 and f[64, 34] < 100 and f[64, :32].max() == 0, "feather fades inward only")
# a view can be filed, and taken from its own round, alone
import argparse  # noqa: E402
check(H.ids(argparse.Namespace(kind="hair", keys=["hair_bob"], round=2, views=["south"])) == ["human_hair_bob_v2_south"],
      "one view of a layer can be named")
known = {k for _, k in H.parts("all")} | {f"{k}_{v}" for kind, k in H.parts("all") for v in H.VIEWS[kind]}
check(set(H.ROUNDS) <= known, "every recorded round names a part or a view of one")
sys.exit(1 if fails else 0)
