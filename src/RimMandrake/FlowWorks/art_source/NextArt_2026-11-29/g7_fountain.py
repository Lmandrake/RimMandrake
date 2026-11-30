#!/usr/bin/env python3
"""Group 7: the fountain that pumps its own rain (RIMMANDRAKE_BUILD_FLOWWORKS_FOUNTAIN_LOOP_ART_FOR_ZERO_TWO), art only.

The three 2026-10-23 designs (Transient/fountain_20261023: A tiered bowl, B spout pillar, C cairn spring) were never ruled
by the owner. Today's judge (2026-11-29) refused all three for a drawn black outline (art_judge_brief B1a, newer than the
drawings), so each is redrawn once from its own master by a Codex edit that keeps the design and drops the keyline, then
shipped at 256 x 384 (Fountain/ship.py's size). The dry variant and the water frames follow his pick (the ticket).

    g7_fountain.py gen | ship
"""
import subprocess
import sys
from pathlib import Path

import common as C

HERE = Path(__file__).resolve().parent
SRC = C.REPO / "Transient/fountain_20261023/raw"
RAW, OPT = HERE / "g7_raw", HERE / "g7_options"
REDO = ("Use $imagegen to edit image 1. Keep this exact fountain: the same design, stone, water, camera, size, layout and "
        "the spillway where water runs out onto the ground, unchanged. Change only this: remove every dark drawn outline "
        "and keyline around the stone and the basin. The silhouette is carried by value and colour contrast and soft "
        "shaded bevels instead, painterly-realistic RimWorld mod art. Real transparent background (alpha channel), no "
        "ground, no shadow, no text. Tall 2:3 image, 1024 x 1536.")
JOBS = {f"RM_Fountain_{k}_r2": (REDO, [SRC / f"{k}_v2.png"]) for k in "ABC"}

if __name__ == "__main__":
    if sys.argv[1:2] == ["gen"]:
        C.codex_many(JOBS, RAW)
    elif sys.argv[1:2] == ["ship"]:
        OPT.mkdir(exist_ok=True)
        from PIL import Image
        for n in JOBS:
            im = Image.open(RAW / f"{n}.png").convert("RGBA")
            if im.width * 3 != im.height * 2:            # fit to 2:3 on a transparent canvas before ship.py's check
                W = max(im.width, round(im.height * 2 / 3))
                H = round(W * 3 / 2)
                c = Image.new("RGBA", (W, H))
                c.alpha_composite(im, ((W - im.width) // 2, H - im.height))
                im = c
            fit = RAW / f"{n}_23.png"
            im.save(fit)
            subprocess.run([sys.executable, str(C.FW / "art_source/Fountain/ship.py"), str(fit), str(OPT / f"{n}.png")],
                           check=True)
    else:
        print(__doc__)


def sheet():
    O = OPT
    src = "the fountain's playing picture, 256 x 384 px, drawSize 1 x 1.5 cells on a 1x1 footprint"
    lead = ("<p>The fountain that pumps its own rain (FlowWorks 0.2.0), your words of 2026-10-23: <i>\"simple fountains "
            "that allow their water to fall out and flow over the ground. The water can be captured in a surrounding ditch "
            "then pumped back to the fountain\"</i>.</p><p>Three designs, drawn 2026-10-23 and never ruled. Today's judge "
            "(GPT) refused all three for a drawn black outline. Each was redrawn once without it, and the judge kept all "
            "three. Each one spills its water out through a front spillway onto the ground. Pick one design. After your "
            "pick come its dry picture (fountain off) and its falling-water frames. The fountain has no def yet, so this "
            "row is keyed to the liquid pump that sends the water back (the installed columns are the pump's). Nothing "
            "is installed until you pick.</p>")
    rows = {"RM_LiquidPump": dict(
        refs=[(O / f"RM_Fountain_{k}_r2.png", (1, 1.5), src) for k in "ABC"],
        prefill="A", why="judge pick: the upper bowl, falling streams and ground spill read best at play zoom",
        context="Which FOUNTAIN design? A: a tiered bowl. B: a spout pillar with two arcs. C: a cairn spring, water "
                "stepping down stacked stones. (The installed columns are the liquid pump, the loop's return pump, "
                "not a fountain.)")}
    return C.make_sheet("flowworks_fountain_design", "FlowWorks fountain: pick its design", lead, rows,
                        "A, B or C is the fountain design, named by the letter in the file names.",
                        [["A", "use design A"], ["B", "use design B"], ["C", "use design C"],
                         ["redraw", "none of these: redraw it (say what in the note)"]])


if __name__ == "__main__" and sys.argv[1:2] == ["sheet"]:
    sys.exit(sheet())
