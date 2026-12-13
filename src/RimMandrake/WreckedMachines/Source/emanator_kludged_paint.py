#!/usr/bin/env python3
"""emanator_kludged_paint.py: the Kludged psychic emanator's picture, repainted so it reads apart from the Wrecked one at play
zoom. Dev tooling, not shipped.

    python3 Source/emanator_kludged_paint.py <kept Kludged picture> <out.png>

Run from src/RimMandrake/WreckedMachines/. The input is the Kludged picture that the art judge kept on 2026-11-27 (sha256
4c7165e9612a…, record design/concepts/WreckedMachines/version/evidence/art/PsychicEmanator.json, git 80e07db432). At play zoom
it and the Wrecked picture were the same small rust-brown tripod (look LOOK-WreckedMachines-live_game-1-668060, capture
rows_11_15; test selftest_wm_levels_at_glance.py). The donor emanator is sage green; the Wrecked one has lost its paint.

What it does, and only this: the salvaged plates and the stand take the donor's sage-green paint back. The paint is a colour
laid over the picture's own light and shade, so every patch, strap, rivet and splice stays drawn, and the saturated patch
pieces keep part of their own colour. The lit lamps (the warm, bright pixels) are kept as drawn, with a soft warm glow around
them: the node runs. The alpha is not touched. So the ladder reads by colour at a glance: rust-brown and holed (Wrecked);
patched, sage green and lit (Kludged); clean sage green with a dark outline (whole).

Deterministic: the same input gives the same bytes. Exit 0 written; 2 the input cannot be read.
"""
import sys

SAGE_PLATE = (148, 166, 134)   # the donor's plate paint (sRGB, near the base game's PsychicEmanator.png)
SAGE_STAND = (112, 128, 102)   # the donor's stand paint, darker
PLATE_ROWS = (35, 104)         # canvas rows of the fan plates (256 px canvas, 128 px a cell)
PAINT_PLATE = 0.88             # share of the paint over the plates' own colour
PAINT_STAND = 0.80             # share over the stand, the node and the legs
KEEP_PATCH = 0.4               # how much of the paint a fully saturated patch piece refuses
GLOW_RADIUS = 3                # px: the lamps' warm glow
GLOW = 0.6                     # the glow's strongest share, next to a lamp
WARM = (255, 170, 70)


def paint(src):
    import numpy as np
    from PIL import Image, ImageFilter
    im = Image.open(src).convert("RGBA")
    a = np.asarray(im, dtype=float)
    rgb, alpha = a[..., :3], a[..., 3:]
    body = alpha[..., 0] > 128
    luma = rgb @ np.array([0.299, 0.587, 0.114])
    shade = luma / max(1.0, float(luma[body].mean()))      # the picture's own light and shade, about its mean
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1)
    rows = np.arange(a.shape[0])[:, None]
    plate = (rows >= PLATE_ROWS[0]) & (rows < PLATE_ROWS[1])
    sage = np.where(plate[..., None], np.array(SAGE_PLATE, float), np.array(SAGE_STAND, float))
    share = np.where(plate, PAINT_PLATE, PAINT_STAND) * np.clip(1 - (sat - 0.25) / 0.35 * KEEP_PATCH, 1 - KEEP_PATCH, 1)
    out = (1 - share[..., None]) * rgb + share[..., None] * sage * shade[..., None]
    lamp = (rgb[..., 0] > 170) & (rgb[..., 0] > rgb[..., 2] + 60) & ((mx - mn) > 70)
    out[lamp] = rgb[lamp]
    glow = np.asarray(Image.fromarray((lamp * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(GLOW_RADIUS)), float)
    if glow.max() > 0:
        g = np.clip(glow / glow.max() * GLOW, 0, GLOW)[..., None]
        out = out * (1 - g) + np.array(WARM, float) * g
        out[lamp] = np.maximum(out[lamp], rgb[lamp])
    return Image.fromarray(np.concatenate([np.clip(out, 0, 255), alpha], -1).round().astype("uint8"), "RGBA")


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        im = paint(argv[0])
    except OSError as e:
        print("COULD NOT READ: %s" % e)
        return 2
    im.save(argv[1], optimize=True)
    print("written %s" % argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
