#!/usr/bin/env python3
"""The basin-surface mask of each fountain design, derived from its committed wet and dry pictures (jet._base).

The game draws a running fountain as its DRY picture with the liquid's own surface laid over the basin pools
(fountain_liquid_reads_by_motion: a tar fountain's basin is tar, not the painted blue of the wet picture). This mask is
that surface: alpha = the pools (the upper bowl, the well, the main basin; not the stone in front, not the spill), RGB =
the wet picture's luminance there (its painted ripples), scaled so the brightest pool pixel is white. The game tints it
with the liquid's surface colour (material colour x texture). 256 x 384, registered with the dry picture.

    python3 pool_masks.py OUT_DIR        writes RM_Fountain_<A|B|C>_pool.png into OUT_DIR (install with art.py install)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jet  # noqa: E402


def mask(design_key: str) -> Image.Image:
    _, filled, lum = jet._base(design_key)
    lum = np.asarray(lum, float)
    top = float(lum[filled].max()) if filled.any() else 1.0
    v = np.clip(lum / max(top, 1e-6), 0.0, 1.0)
    rgb = (np.where(filled, v, 0.0) * 255).astype(np.uint8)
    rgba = np.dstack([rgb, rgb, rgb, (filled * 255).astype(np.uint8)])
    return Image.fromarray(rgba, "RGBA")


def main(argv):
    out = Path(argv[0]) if argv else Path(".")
    out.mkdir(parents=True, exist_ok=True)
    for k in ("A", "B", "C"):
        im = mask(k)
        p = out / f"RM_Fountain_{k}_pool.png"
        im.save(p)
        a = np.asarray(im)[..., 3] > 0
        print(f"{p}: {im.size}, pool pixels {int(a.sum())}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
