"""Repaint single columns of a painted sheet: `python3 repaint.py <pair>[:<column>,...]`. The sheet itself is image 1, so grid, scale, light and
the colour code hold; only the columns of CHANGES are taken over, every other pixel of the sheet stays as it was."""
import argparse, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from paint import CODEX, HERE

KEEP = """Image 1 is a sprite sheet: 4 columns, 3 rows (row 1 full, row 2 empty, row 3 dirty). Paint the same sheet again: canvas 2048x1536, fully
transparent background with real alpha, same grid, same painterly RimWorld item style, same camera, same size and centre of every object, same
colour code: the main material in bright neutral grey, liquid and dried dirt in magenta, iron parts in shaded pure green, small accents in
yellow, orange or teal. In every column the object is the same object in all three rows. Every slot is dark and unlit.
Replace the objects of these columns with new designs; all other columns stay exactly as in image 1:
"""
CHANGES = {
 "bottle_metal": {0: """Column 1: an oddly shaped, lopsided drinking flask made from an old sheet-metal oil can: smooth flat bent sheets, one side bulging and
one side caved in, the sheets lapped over each other with rows of round rivets along the seams, bright worn edges, small round hammer dimples,
a short crooked pipe neck with green wire round it. Row 1: closed with a metal hex cap. Row 2: cap off, hanging on its green chain, dark open
mouth. Row 3: as row 2 with a crust of dried magenta dirt on the lip and thin magenta drips down the neck."""},
 "bottle_glass": {0: """Column 1: a junkyard drinking bottle built from machine parts: a crooked upright thick glass tube, open-work held between two rough
square green iron plates by four long green threaded rods with nuts at its corners, and on top a green pipe elbow with a small tap lever as its spout.
Straight, boxy, taller than wide, a little out of true.""",
  1: """Column 2: a plain heavy glass water bottle: a perfectly smooth straight cylinder with rounded shoulders, a short wide neck, a wide green metal
screw lid, a very thick solid glass foot with a bright rim of refracted light, and a small column of dark grey measuring marks printed on the front.""",
  3: """Column 4: a tall slim six-sided glass drinking flask, straight parallel sides like a hexagonal pencil, flat plain top and bottom caps of smooth
green metal exactly as wide as the glass, a dark charcoal rubber grip band round the middle third with fine horizontal grooves, and a fold-flat dark
charcoal drinking spout on the top cap. Clean, sober, technical.
Rows for the changed columns: row 1 filled with flat still magenta liquid up to the shoulder with a clear level line, bare glass above it and crisp
white reflections; row 2 bare clean glass, lid on; row 3 as row 2 with a thin uneven crust of dried magenta on the very bottom and a few thin
broken dried streaks on the walls, most of the glass bare."""},
 "barrel_metal": {2: """Column 3: a modern stainless beer keg: a seamless rounded steel body with two rolled rings, a tall rolled steel collar on top with two long
oval hand holes, a matching steel foot ring, a round bung hole in the middle of its domed top inside the collar, a painted band of red, yellow and
blue stripes round the middle, and on its front the same upright glass gauge in a green frame, crossing the band. Bright brushed-steel streaks.
Row 1: bung in, gauge filled with magenta to near its top. Row 2: bung out and hanging on its green chain over the collar, dark open hole, gauge
bare light grey glass. Row 3: as row 2 with a thin magenta crust at the very bottom of the gauge, one thin broken streak above it, and dried
magenta round the hole with thin drips over the collar."""},
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("what", nargs="+", help=f"<pair>[:<column>,...]; a pair is one of {', '.join(CHANGES)}")
    for arg in ap.parse_args().what:                               # `bottle_glass:0,3` takes over columns 0 and 3 alone
        pair, _, cols = arg.partition(":")
        if pair not in CHANGES:
            ap.error(f"unknown pair: {pair}")
        changes = CHANGES[pair]
        if cols:
            available = {str(column): column for column in changes}
            try:
                selected = [available[column] for column in cols.split(",")]
            except KeyError as e:
                ap.error(f"{pair} has no replacement for column {e.args[0]!r}")
        else:
            selected = list(changes)
        sheet, new = HERE / "paint" / f"{pair}.png", Path(tempfile.mkdtemp()) / f"{pair}.png"
        r = subprocess.run([sys.executable, str(CODEX), "edit", "--force", "--job-name", f"Art: FlowWorks containers, {pair}, columns",
                            "--image", str(sheet), "--out", str(new), "--prompt", KEEP + "\n".join(changes[c] for c in selected)],
                           capture_output=True, text=True)
        print(pair, "exit", r.returncode, new, (r.stdout + r.stderr).strip()[-120:])
        if r.returncode == 0:
            a, b = np.array(Image.open(sheet).convert("RGBA")), np.array(Image.open(new).convert("RGBA"))
            for c in selected:
                a[:, c * 512:(c + 1) * 512] = b[:, c * 512:(c + 1) * 512]
            Image.fromarray(a, "RGBA").save(sheet, optimize=True)
