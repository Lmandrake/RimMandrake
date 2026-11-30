#!/usr/bin/env python3
"""The judge of the three aligned fountain designs: GPT through ../judge.py (a model that made none of these pictures),
one call per design, against his words, the three pictures he accepted and design/RimMandrake/art_judge_brief.md.
Verdicts: infrastructure/state/delegated/2026-11-29/flowworks_next_art_g7_three_aligned_<X>.json

    judge_three.py panels      build the judge's panels (judge/): the alignment row, and per design a water strip
    judge_three.py run [A B C] judge each design
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE))
import judge as J  # noqa: E402
from basin_measure import basin  # noqa: E402

JD = HERE / "judge"
OWNER = ("Accept all three options as alternatives for fountains, but make their basins at the same location in the "
         "graphic so they're aligned nicely.")
NAME = {"A": "A, the tiered bowl", "B": "B, the spout pillar with two arcs", "C": "C, the cairn spring"}
GROUND = (128, 104, 74, 255)


def checker(size):
    b = Image.new("RGBA", size); sq = 16
    for y in range(0, size[1], sq):
        for x in range(0, size[0], sq):
            b.paste((200, 200, 200, 255) if (x // sq + y // sq) % 2 else (140, 140, 140, 255), (x, y, x + sq, y + sq))
    return b


def on(im, bg):
    c = checker(im.size) if bg == "checker" else Image.new("RGBA", im.size, bg)
    c.alpha_composite(im); return c


def strip(tiles, gap=8):
    W = sum(t.width for t in tiles) + gap * (len(tiles) - 1)
    out = Image.new("RGBA", (W, max(t.height for t in tiles)), (30, 24, 20, 255)); x = 0
    for t in tiles:
        out.paste(t, (x, 0)); x += t.width + gap
    return out


def panels():
    JD.mkdir(exist_ok=True)
    # the alignment row: the three wet over ground, then the three dry, with the measured basin lines drawn on
    rows = []
    for part in ("wet", "dry"):
        tiles = []
        for k in "ABC":
            p = HERE / f"RM_Fountain_{k}_{part}.png"
            r = basin(str(p)); t = on(Image.open(p).convert("RGBA"), GROUND); d = ImageDraw.Draw(t)
            d.line([(0, r["base"]), (256, r["base"])], fill=(255, 40, 40, 255))
            for x in (r["cx"] - r["width"] / 2, r["cx"], r["cx"] + r["width"] / 2):
                d.line([(x, 0), (x, 384)], fill=(40, 230, 230, 255))
            tiles.append(t)
        rows.append(strip(tiles))
    col = Image.new("RGBA", (rows[0].width, rows[0].height * 2 + 8), (30, 24, 20, 255))
    col.paste(rows[0], (0, 0)); col.paste(rows[1], (0, rows[0].height + 8))
    col.save(JD / "alignment_rows_alpha.png")
    for k in "ABC":
        ov = [on(Image.open(HERE / f"RM_Fountain_{k}_water_f{f}.png").convert("RGBA"), "checker") for f in (1, 2, 3)]
        pl = [on(Image.open(HERE / "work" / f"{k}_playing_f{f}.png").convert("RGBA"), GROUND) for f in (1, 2, 3)]
        a, b = strip(ov), strip(pl)
        c = Image.new("RGBA", (a.width, a.height * 2 + 8), (30, 24, 20, 255)); c.paste(a, (0, 0)); c.paste(b, (0, a.height + 8))
        c.save(JD / f"water_{k}_alpha.png")


EXTRA = """What this is. FlowWorks (RimWorld mod, 0.2.0 next-version art) will have a fountain: a 1x1 building drawn 1 x 1.5
cells (256 x 384 px). The owner looked at three designs (the three REFERENCE pictures he accepted) and accepted all
three as alternatives, asking that their basins sit at the same place on the canvas. The building's design: a static
picture with its basin water painted; while the fountain plays, 3 overlay frames of the moving water only (jet,
curtains/arcs/cascade, front spillway and spill) cycle over the static picture; when it is off it draws the DRY
picture only.

How these were made. The WET picture is his accepted picture, scaled less than 1% and shifted (no redraw) so the
ground basin has the same centre x, outer width and base line in all three designs; measured from alpha: centre x
127.5-127.7, width 238, base line y 337.9-338.0 px in all six pictures (wet and dry). The DRY picture is an image edit
of the wet one (same stone, all water removed), then put on the same basin alignment. The 3 WATER frames are cut from
the wet picture inside each stream and scrolled along the flow (a 12 px streak period in 3 phases), so they register
exactly; motion cannot be seen in still frames, so judge them as overlays: clean cut edges, no stone or pool texture
dragged into them, real alpha, and that frame over the static picture reads as the same fountain. The water panel has
the 3 overlays on a checkerboard (top row) and each overlay composited over the static picture on ground (bottom row).

Judge this design: does the wet picture keep the design he accepted; does the dry picture show the same stone with no
water and the basin in the same place; are the water frames fit to cycle over it. The alignment REFERENCE shows all
three designs (wet row, dry row) with the measured basin lines (red base line, cyan centre and outer edges): say in
notes whether the basins read as aligned."""


def run(keys):
    J.C.ITEM = "RIMMANDRAKE_ALIGN_THREE_FOUNTAIN_DESIGNS_BASINS_IN_ONE_PLACE"  # the verdict record names this run's item
    refs = [(f"design {NAME[k]} as he accepted it (before alignment)", HERE.parent / "g7_options" / f"RM_Fountain_{k}_r2.png")
            for k in "ABC"]
    refs.append(("all three designs after alignment, wet row then dry row, measured basin lines drawn",
                 JD / "alignment_rows_alpha.png"))
    for k in keys:
        cands = [(f"{k}_wet", f"design {NAME[k]}, the static playing picture, aligned", [HERE / f"RM_Fountain_{k}_wet.png"],
                  (1, 1.5)),
                 (f"{k}_dry", f"design {NAME[k]}, the dry picture (fountain off), aligned", [HERE / f"RM_Fountain_{k}_dry.png"],
                  (1, 1.5)),
                 (f"{k}_water", f"design {NAME[k]}, the 3 moving-water overlay frames (top: alone on checkerboard; "
                  "bottom: each over the static picture)", [JD / f"water_{k}_alpha.png"])]
        J.judge(f"g7_three_aligned_{k}", f"FlowWorks fountain, design {NAME[k]}: aligned wet picture, dry picture, "
                "water frames", OWNER, cands, refs, extra=EXTRA, ppc=256)


if __name__ == "__main__":
    if sys.argv[1:2] == ["panels"]:
        panels()
    elif sys.argv[1:2] == ["run"]:
        run(sys.argv[2:] or list("ABC"))
    else:
        print(__doc__)
