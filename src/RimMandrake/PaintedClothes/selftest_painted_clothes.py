#!/usr/bin/env python3
"""selftest_painted_clothes.py: the promises of Painted Clothes that need no game. Exit 0 = kept, 1 = broken, 2 = UNMEASURED.

    ~/.venvs/rwgfx/bin/python src/RimMandrake/PaintedClothes/selftest_painted_clothes.py [--pictures]     (--pictures: no C#)

  PICTURES (Textures/RM_PaintedClothes against worn_looks.json, the list that census.py read from the game's Defs and pictures)
  1. Every worn look of the game and its five expansions is painted: each body, each side that the game itself has.
  2. A picture has 512 x 512 pixels and something on it, and no thick black outline or evenly drawn dark border.
  3. A mask stands for every side of a garment and body, or for none (the game would lend one side's mask to another side).
  4. There is no picture that the game never asks for.
  PROGRAM (the production RM_Unline.cs, run by dotnet on drawings made here)
  5. It gives the picture that unline.py gives (the twin that was looked at), but for rounding.
  6. The black outline is gone, a dark strap stays dark, and the mask has no hole where the line was.
  7. A picture without a drawn outline, and a black silhouette, come back as they were.
"""
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
sys.path[:0] = [str(UTILS), str(UTILS / "clothes")]
try:
    import numpy as np
    from PIL import Image, ImageDraw
    from unline import DARK, unline, line_width, lum
    from scipy import ndimage as N
except ImportError as e:
    print("UNMEASURED, not a pass or a fail:", e); sys.exit(2)

fails = []
SIDES = ("south", "east", "north")


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:600]))
    if not ok: fails.append(name)


def has_outline(a, inside):
    dist = N.distance_transform_edt(inside)
    ring = inside & (dist <= 1.5)
    light = lum(a)
    if (light[ring] < 20).mean() > .5:
        return True
    width, top = line_width(light, inside, dist)
    if width == 0:
        return False
    # Painted straps and shaded folds can trigger the game heuristic. A drawn
    # border separates the rim from brighter cloth by a nearly uniform band.
    bright = inside & (light >= top + 50)
    if not bright.any():
        return False
    low, high = np.percentile(N.distance_transform_edt(~bright)[ring], (10, 90))
    return low >= 4 and high <= 26 and high <= 1.6 * low and (light[ring] <= DARK).mean() >= .9


def pictures():
    looks = json.loads((HERE / "worn_looks.json").read_text()); root = HERE / "Textures" / "RM_PaintedClothes"
    want = {f"{path}{'_' + body if body else ''}_{side}" for path, bodies in looks.items() for body, sides in bodies.items() for side in sides}
    hats = {"OnPaintedBodies/" + w for w in want if w.rsplit("_", 2)[-2:-1] not in ([b] for b in ("Male", "Female", "Thin", "Fat", "Hulk", "Child"))}
    want |= {"OnPaintedBodies/" + w for w in want if w.rsplit("_", 2)[-2:-1] in (["Female"], ["Thin"], ["Hulk"])}
    hats |= {h.replace("OnPaintedBodies/", "OnHighBrows/") for h in hats}             # and for a head with broad cheeks, a third time (hats.py broad_set)
    placed = {h for h in hats if (root / (h + ".png")).exists()}; whole = {h.rsplit("_", 1)[0] for h in placed}
    want |= {h for h in hats if h.rsplit("_", 1)[0] in whole}                      # a hat that sits higher on a painted head: all its sides
    from hats import GLASS, SNOUTS                                                 # a closed helmet with glass in its opening, for a head with a snout
    want |= {f"{SNOUTS}{p}_{side}" for p in GLASS if p in looks for side in ("south", "east", "north")}
    cut = "Things/Pawn/Humanlike/Apparel/ShirtBasic/ShirtBasic"                        # the plain shirt cut for a snout (refit.py collar_front)
    want |= {f"{SNOUTS}{cut}_Fat_{side}" for side in ("south", "east", "north") if cut in looks}
    have = {str(f.relative_to(root))[:-4] for f in root.rglob("*.png")}
    pics = {h for h in have if not h.endswith("m") or h in want}; masks = have - pics
    check("every worn look is painted (%d pictures, %d looks)" % (len(want), len(looks)), want <= pics, sorted(want - pics)[:8])
    check("no picture that the game never asks for", pics <= want and {m[:-1] for m in masks} <= want, sorted((pics - want) | {m for m in masks if m[:-1] not in want})[:8])
    groups = {}
    for p in pics: groups.setdefault(p.rsplit("_", 1)[0], []).append(p + "m" in masks)
    check("a mask for every side or for none", all(len(set(g)) == 1 for g in groups.values()), [k for k, g in groups.items() if len(set(g)) > 1][:8])
    size, lined = [], []
    for p in sorted(pics & want):
        a = np.asarray(Image.open(root / (p + ".png")).convert("RGBA")).astype(np.float32); inside = a[..., 3] > 127
        if a.shape != (512, 512, 4) or inside.sum() < 200: size.append(p); continue
        if has_outline(a, inside):
            lined.append(p)
    check("512 x 512 with something on it", not size, size[:8]); check("no black outline", not lined, lined[:8])


def drawing(kind):
    """A garment as the game draws it, 128 pixels: thick black line, flat fill, one inner line, one dark strap."""
    im = Image.new("RGBA", (512, 512)); d = ImageDraw.Draw(im); line = {"drawn": 26, "soft": 0, "black": 26}[kind]
    d.rounded_rectangle((110, 130, 400, 420), 60, fill=(0, 0, 0, 255) if kind == "black" else (200, 196, 190, 255), outline=(0, 0, 0, 255) if line else None, width=line)
    if kind == "drawn":
        d.line((255, 150, 255, 300), fill=(0, 0, 0, 255), width=14); d.rectangle((136, 320, 374, 380), fill=(62, 58, 54, 255))
    m = Image.new("RGB", (512, 512), (255, 0, 0)); d = ImageDraw.Draw(m); d.rectangle((0, 0, 511, 140), fill=(0, 0, 0))
    if kind == "drawn":                                                       # the maker of the mask left the line out of the dye
        edge = np.asarray(im)[..., :3].max(2) < 10; a = np.asarray(m).copy(); a[edge] = 0; m = Image.fromarray(a)
    return im.resize((128, 128), Image.LANCZOS), m.resize((128, 128), Image.LANCZOS)


def program():
    from winbuild import dotnet_exe, run_interop_captured
    from selftest_winstage import windows_project_path
    from rmpaths import rm_path, rm_win
    try: dotnet = dotnet_exe()
    except SystemExit:
        print("UNMEASURED, not a pass or a fail: dotnet.exe not found"); return False
    with tempfile.TemporaryDirectory(dir=rm_path("build")) as tmp:
        t = Path(tmp); made = {}
        for kind in ("drawn", "soft", "black"):
            made[kind] = im, m = drawing(kind)
            for f, p in ((t / f"{kind}.raw", im), (t / f"{kind}.mask.raw", m.convert("RGBA"))):
                f.write_bytes(struct.pack("<ii", *p.size) + p.tobytes())
        portrait = Image.new("RGBA", (128, 256))
        ImageDraw.Draw(portrait).rectangle((20, 20, 108, 236), fill=(200, 196, 190, 255),
                                          outline=(0, 0, 0, 255), width=8)
        for name, image in (("portrait", portrait), ("portrait.mask", Image.new("RGBA", portrait.size, (255, 0, 0, 255)))):
            (t / f"{name}.raw").write_bytes(struct.pack("<ii", *image.size) + image.tobytes())
        win = windows_project_path(str(HERE / "Source/SelfTest/RimMandrakePaintedClothes.SelfTest.csproj"), whole_src=False)
        r = run_interop_captured([dotnet, "run", "--project", win, "-c", "Release", "--", rm_win("build", t.name)], capture_output=True, text=True)
        print(r.stdout.strip())
        if r.returncode: check("the C# runs", False, r.stdout[-300:] + r.stderr[-300:]); return True

        def out(name):
            b = (t / name).read_bytes(); w, x, y = struct.unpack("<fii", b[:12]); return w, np.frombuffer(b[12:], np.uint8).reshape(y, x, 4).astype(float)
        pw, pa = out("portrait.out"); _, pm = out("portrait.mask.out")
        check("portrait image and mask fit within 256", pw > 0 and pa.shape == pm.shape == (256, 128, 4), (pw, pa.shape, pm.shape))
        im, m = made["drawn"]; w, a = out("drawn.out"); _, am = out("drawn.mask.out"); ref, rw, rm = unline(im, 256, form=.3, mask=m); ref = np.asarray(ref).astype(float)
        on = ref[..., 3] > 200; diff = np.abs(a - ref)[on][:, :3]
        check("the C# gives the twin's picture", abs(w - rw) < .6 and diff.mean() < 1.5 and np.percentile(diff, 99) < 12, (w, rw, diff.mean(), np.percentile(diff, 99)))
        L = lum(a); inside = a[..., 3] > 127; ring = inside & (N.distance_transform_edt(inside) <= 6)
        check("the outline is gone", np.percentile(L[ring], 5) > 40 and L[ring].mean() > 110, (np.percentile(L[ring], 5), L[ring].mean()))
        check("a dark strap stays dark", 30 < L[172:182, 100:160].mean() < 80, L[172:182, 100:160].mean())
        check("the mask has no hole where the line was", (am[..., 0][inside & (np.arange(256)[:, None] > 90)] > 200).mean() > .99)
        for kind in ("soft", "black"):
            w, a = out(kind + ".out"); check(kind + " comes back as it was", w == 0 and a.shape[0] == 128 and (a == np.asarray(made[kind][0])).all(), w)
    return True


if __name__ == "__main__":
    pictures(); done = "--pictures" in sys.argv or program()
    print("%d fault(s)" % len(fails)); sys.exit(1 if fails else 0 if done else 2)
