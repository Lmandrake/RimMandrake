#!/usr/bin/env python3
"""Check the Sweetline trunk PNGs for horizontal crop lines without loading RimWorld."""
import argparse
from pathlib import Path
from string import ascii_uppercase

import numpy as np
from PIL import Image

PREFIX = "RM_SweetlineTrunk"
LETTERS = ascii_uppercase[:14]
LIVE_POOL = (Path(__file__).resolve().parent.parent / "LeaningScrub" / "Textures"
             / "Things" / "Plant" / PREFIX)
CUTOUT_ALPHA = 128
VISIBLE_ALPHA = 16


def longest_run(mask):
    """Return (row, length) for the longest solid horizontal run in a boolean mask."""
    rows, columns = np.where(np.diff(np.pad(mask, ((0, 0), (1, 1))), axis=1))
    if not len(rows):
        return 0, 0
    lengths = columns[1::2] - columns[::2]
    best = int(lengths.argmax())
    return int(rows[2 * best]), int(lengths[best])


def crop_lines(alpha):
    """Find flat upward edges at the shader cutoff and flat downward edges in PNG alpha."""
    solid = alpha >= CUTOUT_ALPHA
    visible = alpha >= VISIBLE_ALPHA
    above = np.pad(np.logical_or.accumulate(solid, axis=0)[:-1], ((1, 0), (0, 0)))
    findings = []
    # Calibrated on the current 1280 px pools. Count contiguous pixels, not separated
    # root tips on the same row. Scale the limits with the sprite's 16-cell canvas.
    top_y, top_run = longest_run(solid & ~above)
    if top_run >= max(4, alpha.shape[1] // 64):
        findings.append(f"flat top at alpha {CUTOUT_ALPHA}, row {top_y}, {top_run} px")
    # At 1280 px the rejected feather repairs still had 60–73 px flat undersides.
    # The passing painted trunks measured at most 33 px at either tested alpha.
    bottom_min = max(4, alpha.shape[1] // 32)
    for mask, description in ((visible, "in PNG"), (solid, f"at alpha {CUTOUT_ALPHA}")):
        below = np.pad(mask[1:], ((0, 1), (0, 0)))
        bottom_y, bottom_run = longest_run(mask & ~below)
        if bottom_run >= bottom_min:
            findings.append(f"flat bottom {description}, row {bottom_y}, {bottom_run} px")
            break
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pool", type=Path, nargs="?", default=LIVE_POOL,
                        help="directory containing the A–N trunk PNGs")
    args = parser.parse_args(argv)
    failed = 0
    expected = {f"{PREFIX}{letter}.png" for letter in LETTERS}
    for extra in sorted({p.name for p in args.pool.glob("*.png")} - expected):
        failed += 1
        print(f"FAIL {extra}: unexpected PNG in trunk pool")
    for name in sorted(expected):
        try:
            with Image.open(args.pool / name) as sprite:
                alpha = np.asarray(sprite.convert("RGBA").getchannel("A"))
                if not (np.any(alpha >= CUTOUT_ALPHA) and np.any(alpha < VISIBLE_ALPHA)):
                    findings = ["expected a visible trunk with real transparency"]
                else:
                    findings = crop_lines(alpha)
        except OSError as exc:
            findings = [str(exc)]
        if findings:
            failed += 1
            print(f"FAIL {name}: {', '.join(findings)}")
    if failed:
        return 1
    print(f"PASS all {len(expected)} Sweetline trunks have natural top and bottom alpha edges")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
