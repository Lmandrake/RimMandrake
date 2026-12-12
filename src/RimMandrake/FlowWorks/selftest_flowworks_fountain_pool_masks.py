#!/usr/bin/env python3
"""The basin masks of the fountain designs hold the basin's water surface and nothing that stands in it.

The walk of FlowWorks 0.2.0 (2026-12-12) showed "permanent sheets of blue art having nothing to do with the water":
where a painted stream covered the pool, the mask was filled with one flat value, and the game tinted those blocks
as standing panels. A mask may hold no flat block, and design A's upper bowl no painted jet stump.

    python3 src/RimMandrake/FlowWorks/selftest_flowworks_fountain_pool_masks.py [mask_dir]
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(ROOT, "Textures", "RimMandrake", "FlowWorks", "Fountain")
BLOCK = 8
# Bounding boxes of the main basins, A's upper bowl and C's well.
# The smallest real pool has 286 covered pixels. Require at least one opaque block's worth.
POOLS = {
    "A": ((23, 178, 233, 290), (84, 62, 172, 106)),
    "B": ((24, 181, 232, 291),),
    "C": ((29, 202, 229, 302), (117, 83, 144, 101)),
}


def flat_blocks(im):
    a = np.asarray(im.convert("RGBA"), float)
    inside, lum = a[..., 3] > 0, a[..., 0]
    n = 0
    for y in range(0, a.shape[0] - BLOCK, 2):
        for x in range(0, a.shape[1] - BLOCK, 2):
            if inside[y:y + BLOCK, x:x + BLOCK].all() and np.ptp(lum[y:y + BLOCK, x:x + BLOCK]) <= 1:
                n += 1
    return n


def main(argv):
    tex = argv[0] if argv else TEX
    bad = []
    for k in "ABC":
        im = Image.open(os.path.join(tex, "RM_Fountain_%s_pool.png" % k))
        if im.size != (256, 384):
            bad.append("%s: %s, not 256 x 384" % (k, im.size))
        alpha = im.convert("RGBA").getchannel("A")
        for box in POOLS[k]:
            if np.count_nonzero(np.asarray(alpha.crop(box)) > 0) < BLOCK ** 2:
                bad.append("design %s: missing water coverage in pool %s" % (k, box))
        n = flat_blocks(im)
        if n:
            bad.append("design %s: %d flat %dx%d blocks in the mask (a painted panel, not water)" % (k, n, BLOCK, BLOCK))
    a = np.asarray(Image.open(os.path.join(tex, "RM_Fountain_A_pool.png")).convert("RGBA"))
    stump = int((a[56:66, 121:136, 3] > 0).sum())      # above the upper bowl's far water edge (water ellipse top: y 62)
    if stump > 20:
        bad.append("design A: %d mask pixels stand above the upper bowl (the painted jet stump)" % stump)
    for b in bad:
        print("FAIL:", b)
    if not bad:
        print("PASS: the three basin masks hold textured water only")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
