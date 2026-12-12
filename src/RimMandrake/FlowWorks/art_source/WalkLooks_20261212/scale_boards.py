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
    caption = S.font(11)
    widths = [max(hum.width, round(caption.getlength("colonist"))+8)] + [max(p.width, round(caption.getlength(t))+8) for t, p in pics]
    out = S.ground(sum(widths) + 14 * (len(widths) + 1), height)
    d = ImageDraw.Draw(out)
    x = 14
    for (t, p), w in zip([("colonist", hum)] + pics, widths):
        d.text((x, 4), t, fill=(255, 240, 200), font=caption)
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
        sheet = S.desal_sheet(level)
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
    pictures = round_two_boards(show) if "--round-two" in argv else boards(show)
    for name, im in pictures.items():
        im.save(show / "img" / ("scale_%s.png" % name))
        print(name, im.size)
    return 0


def round_two_boards(show):
    """The revised scene pictures at their source px/cell; padding never changes scale."""
    import fountain_options as F
    import monitor_options as M
    f = Path(show) / "fountain"
    fw = (F.ROUND_TWO_BOUNDS[2]-F.ROUND_TWO_BOUNDS[0])/256
    fh = (F.ROUND_TWO_BOUNDS[3]-F.ROUND_TWO_BOUNDS[1])/256
    fountains = []
    for design, title in (("A", "tiered bowl"), ("B", "spout pillar"), ("C", "cairn spring")):
        items = [(state.replace("_", " "), Image.open(f / ("fountain_R2_design%s_%s.png" % (design, state))), fw, fh)
                 for state in ("trickle", "half", "full", "very_high", "wind", "strong_wind")]
        fountains.append(both(items, title + ": same cell scale in every state"))
    ppc = S.PIT_SCENE_PX_PER_CELL
    pits, scenes = [], []
    for look in S.LOOKS:
        scene = S.pit_round_two(True, look)
        pit = scene.crop((204, S.PIT_PIPE_Y-76, 412, S.PIT_PIPE_Y+47))
        pits.append((look + " rough entries", pit, pit.width/ppc, pit.height/ppc))
        scenes.append((look + " collars and crossing", scene, scene.width/ppc, scene.height/ppc))
    ends = []
    for i, look in enumerate(S.LOOKS):
        # Same diameter as the actual scene pipe, not an arbitrary fit of the raw art-sheet quadrant.
        piece, _ = S.piece_of(S.quad(S.render("fwlook_pipe_descent_A"), i), round(ppc*.102))
        tile = Image.new("RGBA", (ppc, ppc))
        tile.alpha_composite(piece, ((ppc-piece.width)//2, (ppc-piece.height)//2))
        ends.append((look, tile, 1, 1))
    return {
        "fountain": S.stack(fountains),
        "monitor": both([(look, M.console(i), 1, 1) for i, look in enumerate(S.LOOKS)], "one-cell control panels, all four styles"),
        "pit_sleeves": both(pits, "pit crossing, 196 source px/cell"),
        "pit_end": S.stack([both(ends, "accepted collars, one-cell draw quads"),
                            both(scenes, "same scene scale; crossing below collar entry")]),
    }


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
