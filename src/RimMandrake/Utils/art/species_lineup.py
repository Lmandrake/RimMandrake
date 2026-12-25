#!/usr/bin/env python3
"""species_lineup.py — a species head on a vanilla body, tinted as the game tints it, in all four facings: large, and at the
size a player sees. For the look that the brief of every head set asks for: do head, neck and body fit in every facing?

    python3 src/RimMandrake/Utils/art/species_lineup.py OUT.png SPECIES:VARIANT ...     our own heads (species_heads_own.py)

A head picture covers 1.5 x 1.5 cells, sits at the body's headOffset, and the skin shader multiplies it by the skin colour.
The fitted picture is read when the set is not installed yet."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import species_heads_own as O  # noqa: E402
import vanilla_art as V  # noqa: E402

CELLS = 1.5
OFFSET = {"Male": (0.04, 0.34), "Female": (0.10, 0.34), "Fat": (0.07, 0.35), "Hulk": (0.10, 0.34), "Thin": (0.09, 0.33)}
FUR = (150, 105, 66)
TINT = {"Rodian": (92, 150, 96), "Gamorrean": (112, 142, 84), "Nautolan": (92, 148, 112), "KelDor": (190, 122, 88), "Weequay": (150, 112, 82),
        "Klatoonian": (132, 118, 74), "Devaronian": (178, 74, 62), "Chagrian": (92, 128, 190), "Ugnaught": (222, 162, 140), "Ewok": FUR,
        "ChadraFan": (128, 92, 66), "Defel": (92, 84, 84), "Snivvian": (172, 134, 100), "Kaleesh": (176, 110, 84), "Iridonian": (206, 158, 118),
        "Feeorin": (104, 146, 142), "Yoda": (138, 166, 100), "Falleen": (112, 148, 92), "Togorian": (186, 122, 66)}
BODY = {"Gamorrean": "Fat", "Defel": "Thin", "Kaleesh": "Hulk", "Togorian": "Hulk"}
FURRED = {"Ewok", "ChadraFan", "Defel", "Togorian"}


def tinted(im: Image.Image, colour) -> Image.Image:
    im = im.convert("RGBA")
    out = ImageChops.multiply(im.convert("RGB"), Image.new("RGB", im.size, colour))
    out.putalpha(im.getchannel("A"))
    return out


def head_picture(sp: str, var: str, facing: str, fitted: Path) -> Image.Image:
    installed = O.TEX / f"{O.tex(sp, var)}_{facing}.png"
    s = O.subject(sp, var)
    return Image.open(installed if installed.is_file() else fitted / s / f"{s}_{facing}.png")


def pawn(sp: str, var: str, facing: str, fitted: Path, px: int) -> Image.Image:
    """One pawn on a 2 x 2 cell canvas, `px` pixels a cell."""
    view = "east" if facing == "west" else facing
    body = BODY.get(sp) or ("Female" if var == "Female" else "Male")
    out = Image.new("RGBA", (2 * px, 2 * px))
    side = round(CELLS * px)

    def put(im, dx, dz):
        im = im.resize((side, side), Image.BOX if im.width > side else Image.BICUBIC)
        out.alpha_composite(im, (round(px + dx * px - side / 2), round(px * 1.15 - dz * px - side / 2)))

    layers = [f"Naked_{body}"] + ([f"FurCovered_{body}"] if sp in FURRED else [])
    for name in layers:
        put(tinted(V.image(f"Things/Pawn/Humanlike/Bodies/{name}_{view}"), TINT[sp]), 0, 0)
    dx, dz = OFFSET[body]
    put(tinted(head_picture(sp, var, view, fitted), TINT[sp]), dx if view == "east" else 0, dz)
    return out.transpose(Image.FLIP_LEFT_RIGHT) if facing == "west" else out


def sheet(which: list[tuple[str, str]], fitted: Path) -> Image.Image:
    big, sizes, faces = 128, (49, 32), ("south", "east", "north", "west")
    w = 4 * 2 * big + sum(4 * 2 * s for s in sizes) + 40
    out = Image.new("RGBA", (w, 2 * big * len(which)), (150, 128, 98, 255))      # sand, the ground of the desert world
    d = ImageDraw.Draw(out)
    for r, (sp, var) in enumerate(which):
        x, y = 0, r * 2 * big
        for px in (big, *sizes):
            for f in faces:
                out.alpha_composite(pawn(sp, var, f, fitted, px), (x, y + (2 * big - 2 * px) // 2))
                x += 2 * px
            x += 20
        d.text((4, y + 4), f"{sp} {var}", fill=(0, 0, 0, 255))
    return out


if __name__ == "__main__":
    import species_heads_redraw as D
    rows = [tuple(a.split(":")) if ":" in a else (a, next(iter(O.OWN[a]["heads"]))) for a in sys.argv[2:]]
    sheet(rows, D.data() / "specs/fitted").save(sys.argv[1])
    print(sys.argv[1])
