#!/usr/bin/env python3
"""urn_shards.py - cuts the three pictures of broken urns out of our own urn and installs them through the art ledger.

    python3 src/RimUtinni/Antiquities/tools/urn_shards.py            install (the same seeds always give the same pictures)
    python3 src/RimUtinni/Antiquities/tools/urn_shards.py --dry-run  say what would change
"""
import math
import os
import random
import sys

from PIL import Image, ImageDraw

MOD = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
REPO = os.path.abspath(os.path.join(MOD, "..", "..", ".."))
THINGS = os.path.join(MOD, "Textures", "Things")
OUTLINE, BIG = (38, 28, 24, 255), 4      # the urn's own dark line; drawn 4 times larger and shrunk, for a smooth edge


def polygon(points, **how):
    im = Image.new("RGBA" if "line" in how else "L", (128 * BIG, 128 * BIG))
    pts = [(x * BIG, y * BIG) for x, y in points]
    d = ImageDraw.Draw(im)
    if "line" in how:
        d.line(pts + [pts[0]], fill=how["line"], width=4 * BIG, joint="curve")
    else:
        d.polygon(pts, fill=255)
    return im.resize((128, 128), Image.LANCZOS)


def heap(urn, seed):
    r, out, none = random.Random(seed), Image.new("RGBA", urn.size), Image.new("L", (128, 128))
    x0, y0, x1, y1 = urn.getbbox()
    n = r.randint(6, 8)
    for k in range(n):
        size, cx, cy = r.uniform(22, 46), r.uniform(x0 + 40, x1 - 40), r.uniform(y0 + 45, y1 - 35)
        m, turn = r.randint(4, 6), r.uniform(0, 6.28)
        pts = [(64 + size * r.uniform(.55, 1) * math.cos(turn + 6.283 * i / m), 64 + size * r.uniform(.55, 1) * math.sin(turn + 6.283 * i / m))
               for i in range(m)]
        glaze = urn.crop((int(cx) - 64, int(cy) - 64, int(cx) + 64, int(cy) + 64))
        alpha, edge = glaze.getchannel("A"), polygon(pts, line=OUTLINE)
        shard = glaze.copy()
        shard.putalpha(Image.composite(alpha, none, polygon(pts)))
        edge.putalpha(Image.composite(edge.getchannel("A"), none, alpha))
        shard = Image.alpha_composite(shard, edge).rotate(r.uniform(0, 360), resample=Image.BICUBIC, expand=True)
        angle, far = 6.283 * k / n + r.uniform(-.3, .3), r.uniform(25, 78) if k else 0
        at = [max(0, min(256 - side, int(128 + far * f(angle) - side / 2))) for side, f in ((shard.width, math.cos), (shard.height, math.sin))]
        out.alpha_composite(shard, tuple(at))
    return out


def main():
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "art"))
    import artledger
    urn = Image.open(os.path.join(THINGS, "RUT_Antiquity_Urn.png")).convert("RGBA")
    for name, seed in zip("ABC", (3, 11, 29)):
        dest = os.path.join(THINGS, "RUT_AntiquityShards", "RUT_AntiquityShards_%s.png" % name)
        r = artledger.install_image(dest, heap(urn, seed), reason="script:src/RimUtinni/Antiquities/tools/urn_shards.py", dry_run="--dry-run" in sys.argv)
        print(name, r.get("status"), str(r.get("new"))[:16])


if __name__ == "__main__":
    main()
