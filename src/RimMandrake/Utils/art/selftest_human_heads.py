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
import contextlib  # noqa: E402
import io  # noqa: E402
import tempfile  # noqa: E402
check(H.ids(argparse.Namespace(kind="hair", keys=["hair_bob"], round=2, views=["south"])) == ["human_hair_bob_v2_south"],
      "one view of a layer can be named")
known = {k for _, k in H.parts("all")} | {f"{k}_{v}" for kind, k in H.parts("all") for v in H.VIEWS[kind]}
check(set(H.ROUNDS) <= known, "every recorded round names a part or a view of one")

# --- move: both f < 1 (shrink-then-affine) and f > 1 land at the expected coordinates without double-scaling
src = Image.new("RGBA", (200, 200))
ImageDraw.Draw(src).rectangle((40, 60, 120, 140), fill=(220, 220, 220, 255))
for label, m in (("shrink f < 1", (0.5, 20.0, 30.0)), ("grow f > 1", (1.5, -10.0, 15.0))):
    moved = H.move(src, m)
    bb = moved.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    want = (round(m[0] * 40 + m[1]), round(m[0] * 60 + m[2]), round(m[0] * 120 + m[1]), round(m[0] * 140 + m[2]))
    check(bb is not None and all(abs(a - b) <= 2 for a, b in zip(bb, want)), f"move ({label}): {bb} near {want}")

# --- head_stack: makeup is masked to skin alpha; north view ignores beard and makeup
with tempfile.TemporaryDirectory() as td:
    tp = Path(td)
    h_south = Image.new("RGBA", (H.CANVAS, H.CANVAS))
    ImageDraw.Draw(h_south).ellipse((180, 180, 330, 330), fill=(255, 255, 255, 255))
    h_south.save(tp / "man_drifter_south.png")
    mk = Image.new("RGBA", (H.CANVAS, H.CANVAS))
    ImageDraw.Draw(mk).rectangle((80, 80, 430, 430), fill=(255, 255, 255, 255))
    mk.save(tp / "makeup_kohl_south.png")
    st_s = H.head_stack("south", "man_drifter", makeup=[("makeup_kohl", (200, 40, 40), 1.0)], at=tp)
    check(st_s.getpixel((100, 100))[3] == 0 and st_s.getpixel((255, 255)) == (200, 40, 40, 255),
          "head_stack masks makeup to skin alpha")
    h_south.save(tp / "man_drifter_north.png")
    hair_n = Image.new("RGBA", (H.CANVAS, H.CANVAS))
    ImageDraw.Draw(hair_n).rectangle((220, 140, 290, 210), fill=(255, 255, 255, 255))
    hair_n.save(tp / "hair_cropped_north.png")
    st_n = H.head_stack("north", "man_drifter", hair="hair_cropped", beard="beard_full",
                        makeup=[("makeup_kohl", (200, 40, 40), 1.0)], hair_rgb=(60, 80, 100), at=tp)
    check(st_n.getpixel((255, 160)) == (60, 80, 100, 255), "head_stack north skips beard/makeup and draws hair")

# --- a view that the painter drew at another size stands as tall as the others after the fit
with tempfile.TemporaryDirectory() as td:
    from PIL import ImageDraw
    files = {}
    for v, half in (("south", 130), ("east", 130), ("north", 89)):      # north at 68%, as the heavy-jawed man's back view came
        im = Image.new("RGBA", (512, 512))
        ImageDraw.Draw(im).ellipse((256 - round(half * 0.85), 256 - half, 256 + round(half * 0.85), 256 + half), fill=(150, 150, 150, 255))
        files[v] = Path(td) / f"{v}.png"
        im.save(files[v])
    mv = H.head_moves(files)
    high = {v: H.drawn_height(H.move(Image.open(p), mv[v])) for v, p in files.items()}
    check(abs(high["north"] / high["south"] - 1) < 0.05, f"a back view drawn small is fitted as tall as the front: {high}")

# --- a bare mannequin is an empty layer, a small moustache is not
bare = Image.new("RGBA", (512, 512), (255, 0, 255, 255))
stache = bare.copy()
stache.paste((150, 150, 150, 255), (240, 300, 272, 312))
check(H.is_empty(H.unmix(bare)[0]) and not H.is_empty(H.unmix(stache)[0]), "a view without its part is told from one with a small part")

# --- the right-facing view shows the right side: a one-sided mark asked for at the right of the front picture is mirrored
known = {f"{k}_{v}" for kind, xs in H.KINDS.items() for k in xs for v in H.VIEWS[kind]}
sided = {f"{k}_south" for xs in H.KINDS.values() for k, p in xs.items() if isinstance(p["text"], dict) and "at the right side of the picture" in p["text"].get("south", "")}
check(H.MIRRORED <= known and sided <= H.MIRRORED, f"every one-sided mark is on the same side in all views {sided - H.MIRRORED}")

# --- stubble has no solid pixel: it keeps its tone, and the build does not stop on it
with tempfile.TemporaryDirectory() as td:
    thin = Path(td) / "thin.png"
    Image.new("RGBA", (64, 64), (120, 120, 120, 90)).save(thin)
    try:
        got = H.layer_gain([thin])
    except ValueError as e:
        got = e
    check(got == 1.0, f"a layer with no solid pixel keeps its tone: {got}")

# --- cmd_build --rounds: a CLI part-level override takes precedence over per-view entries in ROUNDS
orig_data = H.data
try:
    for case, files_made, cli_rounds in (
        ("KEY=N overrides ROUNDS KEY_VIEW", ("v3_south", "v3_east", "v3_north"), ["hair_topknot=3"]),
        ("CLI KEY_VIEW overrides CLI KEY", ("v3_south", "v2_east", "v3_north"), ["hair_topknot=3", "hair_topknot_east=2"]),
        ("CLI KEY_VIEW keeps ROUNDS for other views", ("v3_south", "v2_east", "v1_north"), ["hair_topknot_south=3"]),
    ):
        with tempfile.TemporaryDirectory() as td:
            tp = Path(td)
            (tp / "renders").mkdir()
            for suf in files_made:
                (tp / "renders" / f"human_hair_topknot_{suf}.png").write_bytes(b"")
            H.data = lambda tp=tp: tp
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                H.cmd_build(argparse.Namespace(rounds=cli_rounds))
            line = next((ln for ln in buf.getvalue().splitlines() if "hair_topknot:" in ln), "")
            check("its base head man_drifter is not built" in line, f"--rounds ({case}): {line}")
finally:
    H.data = orig_data
sys.exit(1 if fails else 0)
