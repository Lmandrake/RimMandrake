#!/usr/bin/env python3
"""pack_fit.py — hang a pack animal's saddle bags at its sides again after its body was redrawn.

The game draws <name>Pack_<view>.png over <name>_<view>.png at the same place. A wider new body leaves the bags of the
front and back views in the middle of its chest (kybuck, 2026-12-25). Each half of the overlay moves outward until the
middle of its bag lies on the edge of the body at the height of the bag. The side view needs no move.

A body listed in src/RimStarWars/SWBestiary/art/pack_overlay_installed.json takes its pack from pack_overlay_fit.py
there (`--apply --refit --tex <texPath>`, with overrides in pack_overlay_groups.json); selftest_swbestiary_pack_overlays.py
refuses this tool's output on such a body.

    pack_fit.py fit <body base>      e.g. src/RimStarWars/SWBestiary/Textures/swanimals/Kybuck/Kybuck
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SOLID = 40              # alpha of a pixel that a player sees


def box(im):
    return im.getchannel("A").point(lambda a: 255 if a >= SOLID else 0).getbbox()


def fit(body: Image.Image, pack: Image.Image) -> Image.Image:
    """The overlay with its two bags on the two edges of the body. It never moves a bag inward."""
    body, pack = body.convert("RGBA").resize(pack.size), pack.convert("RGBA")
    w, h = pack.size
    out = Image.new("RGBA", pack.size)
    for side, x0, x1 in ((-1, 0, w // 2), (1, w // 2, w)):
        half = pack.crop((x0, 0, x1, h))
        b = box(half)
        if b is None:
            continue
        rows = box(body.crop((0, b[1], w, b[3])))
        middle = x0 + (b[0] + b[2]) // 2
        edge = middle if rows is None else rows[0] if side < 0 else rows[2]
        move = min(0, edge - middle) if side < 0 else max(0, edge - middle)
        room = -(x0 + b[0]) if side < 0 else w - (x0 + b[2])           # a bag stays whole inside the picture
        move = max(move, room) if side < 0 else min(move, room)
        out.alpha_composite(half.crop(b), (x0 + b[0] + move, b[1]))
    return out


def main(argv) -> int:
    if len(argv) != 2 or argv[0] != "fit":
        print(__doc__)
        return 2
    import artledger as A
    rendered = []
    for view in ("south", "north"):
        body, pack = Path(f"{argv[1]}_{view}.png"), Path(f"{argv[1]}Pack_{view}.png")
        if not body.is_file() or not pack.is_file():
            print(f"NOT FITTED {view}: {body.name if not body.is_file() else pack.name} is not there")
            return 1
        with Image.open(body) as b, Image.open(pack) as p:
            rendered.append((pack, fit(b, p)))
    for pack, new in rendered:
        print(A.install_image(pack, new, reason="script:src/RimMandrake/Utils/art/pack_fit.py bags at the sides")["status"], pack)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
