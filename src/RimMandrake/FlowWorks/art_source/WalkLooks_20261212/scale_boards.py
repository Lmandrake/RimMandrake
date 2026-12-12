#!/usr/bin/env python3
"""True-scale boards for the walk-looks pick sheet: each option at its in-game size beside a vanilla colonist, at
128 px and at 32 px a cell (skills/rimworld-review-sheets Rule 1). Nothing here ships.

    python3 scale_boards.py SHOW        writes SHOW/img/scale_<piece>.png (SHOW holds fountain/ from fountain_options.py)
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

import scene_options as S

sys.path.insert(0, str(S.REPO / "src" / "RimMandrake" / "Utils" / "art"))
import scale_panel as SP  # noqa: E402


def panel(items, ppc, title):
    """items: (label, picture, cells_w, cells_h); each drawn at ppc px a cell beside a vanilla colonist."""
    hum, _, _ = SP.human_sprite(ppc)
    pics = [(t, im.convert("RGBA").resize((max(1, round(w * ppc)), max(1, round(h * ppc))), Image.LANCZOS))
            for t, im, w, h in items]
    height = max([hum.height] + [p.height for _, p in pics]) + 30
    widths = [hum.width] + [max(p.width, 60 if ppc < 64 else 150) for _, p in pics]
    out = S.ground(sum(widths) + 14 * (len(widths) + 1), height)
    d = ImageDraw.Draw(out)
    x = 14
    for (t, p), w in zip([("colonist", hum)] + pics, widths):
        d.text((x, 4), t[:max(4, int(w / 6.5))], fill=(255, 240, 200), font=S.font(11))
        out.alpha_composite(p, (x, height - p.height - 4))
        x += w + 14
    return S.board([("%s, %d px a cell" % (title, ppc), out)])


def both(items, title):
    return S.stack([panel(items, 128, title), panel(items, 32, title)])


def boards(show):
    f = Path(show) / "fountain"
    fountain = [(k, Image.open(f / ("fountain_%s_designA_full.png" % k)), 1, 1.5) for k in "ABC"]
    monitor = [("%s %s" % (k, look[:5]), S.quad(S.render("fwlook_monitor_" + k), i), 1, 1)
               for k in "ABC" for i, look in enumerate(S.LOOKS)]
    ends = [("A %s" % look[:5], S.quad(S.render("fwlook_pipe_descent_A"), i), 1, 1) for i, look in enumerate(S.LOOKS)]
    sleeves = [(t, S.pit_pipe(s, None).crop((214, 250, 398, 400)), 184 / 196, 150 / 196)
               for t, s in (("A none", "none"), ("B flange", "flange"))]
    reel = [("A elbow", S.reel_feed("A"), 580 / 196, 240 / 196), ("B bend", S.reel_feed("B"), 580 / 196, 240 / 196)]
    jetty = [("A plate", S.jetty_two(S.render("fwlook_jetty_steel_scrapper")), 2, 150 / 128)]
    fence = []
    for t, ns in (("A north-south", True), ("A east-west", False)):
        im = S.timber_bridge("lean", ns)
        fence.append((t, im, im.width / S.CELL, im.height / S.CELL))
    works = [("%s %s" % (kind, k), S.render("fwlook_%s_wrecked_%s" % (kind, k)), 3, 3)
             for kind in ("pumping", "detox") for k in "AB"]
    desal = []
    for level, _ in S.DESAL_SHOWN:
        name = "fwlook_desal_%s_facings" % level
        if (S.HERE / "renders" / (name + "_v2.png")).exists():
            name += "_v2"
        sheet = S.render(name)
        desal += [("%s %s" % (level[:5], side), S.view_of(sheet, q), 4, 4) for q, side in enumerate(("south", "east", "north", "west"))]
    tar = []
    files = S.tar_passed()["Repaired"]                       # one level is enough for size: all are drawn alike
    for i in (0, 1):
        tar.append(("Refurb %s" % S.TAR_SIDES[i], S.load(files[i]), S.TAR_DRAW, S.TAR_DRAW))
    return {
        "tar": both(tar, "tar refinery A, your passed set (drawn %.1f squares across)" % S.TAR_DRAW),
        "fountain": both(fountain, "fountain A, B, C (drawSize 1 x 1.5)"),
        "pit_sleeves": both(sleeves, "pit crossing A, B"),
        "pit_end": both(ends, "buried end A"),
        "monitor": S.stack([both(monitor[:4], "monitor A"), both(monitor[4:8], "monitor B"), both(monitor[8:], "monitor C")]),
        "works": both(works, "wrecked works (drawSize 3 x 3)"),
        "desal": S.stack([both(desal[4 * i:4 * i + 4], "desalination %s (drawSize 4 x 4)" % shown.lower())
                          for i, (_, shown) in enumerate(S.DESAL_SHOWN)]),
        "reel": both(reel, "reel feed"),
        "jetty": both(jetty, "steel jetty A (1 x 2)"),
        "fences": both(fence, "timber rails A"),
    }


def main(argv):
    show = Path(argv[0])
    (show / "img").mkdir(parents=True, exist_ok=True)
    for name, im in boards(show).items():
        im.save(show / "img" / ("scale_%s.png" % name))
        print(name, im.size)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
