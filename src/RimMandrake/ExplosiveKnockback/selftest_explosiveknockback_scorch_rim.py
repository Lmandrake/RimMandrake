"""Offline guard (bar blast_show_crater_scar): a scorch's ragged rim is never lighter than the open ground it lies on.

The danger: the scorch art's outer fringe is pale ash (Scorch_1: 23% of its drawn pixels lighter than 150, the lightest 1%
at 189), and drawn over soil or rough stone it read as a light outline round the burn, not the bar's "dark ragged rim".
In-game visit 2 of 0.3.0: the art judge refused blast_show_crater_scar on he_rough_scar and fire_soil_scar
(visit_2/evidence/art_judge_sc_blast_show_3.md). The scorch defs multiply their art by graphicData/color (the Transparent
shader); this test reads each variant's lightest drawn pixels (the 99th percentile of luminance where alpha is above 0.15)
times that colour, and wants it at or below the darkest open ground measured under the show (rough stone, L 77 in the
visit 2 captures), so no part of the rim can draw lighter than the ground.

The art judge's look decides the bar; this test keeps the colour from going back. Exit 0 green, 1 red.
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SCARS = os.path.join(HERE, "Defs", "ThingDefs", "RM_KnockbackBlast_Scars.xml")
TEX = os.path.join(HERE, "Textures")
GROUND_L = 77.0          # rough stone under the show, visit 2 he_rough_scar.png corner mean (82, 74, 76)


def colour_of(gd):
    """-> the (r, g, b) multiplier of a graphicData as 0..1 floats; (1, 1, 1) when it names none."""
    text = (gd.findtext("color") or "").strip()
    if not text:
        return (1.0, 1.0, 1.0)
    nums = [float(n) for n in re.findall(r"[-\d.]+", text)][:3]
    return tuple(n / 255.0 if max(nums) > 1.0 else n for n in nums)


def lightest(path):
    """-> the 99th percentile luminance of a texture's drawn pixels (alpha above 0.15)."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32)
    drawn = a[..., 3] > 0.15 * 255
    return float(np.percentile(a[..., :3].mean(axis=2)[drawn], 99)) if drawn.any() else 0.0


def scorch_rim_faults(path=SCARS, tex=TEX):
    """-> (number of scorch defs read, [fault]) for each scorch def whose art can draw lighter than the ground."""
    faults, n, cache = [], 0, {}
    for td in ET.parse(path).getroot().iter("ThingDef"):
        name = (td.findtext("defName") or "").strip()
        if not name.startswith("RM_KnockbackBlastScorch"):
            continue
        n += 1
        gd = td.find("graphicData")
        tp = (gd.findtext("texPath") or "").strip() if gd is not None else ""
        files = sorted(glob.glob(os.path.join(tex, tp, "*.png")))
        if not files:
            faults.append("%s: no texture under %s" % (name, tp))
            continue
        c = sum(colour_of(gd)) / 3.0
        for f in files:
            if f not in cache:
                cache[f] = lightest(f)
            if cache[f] * c > GROUND_L:
                faults.append("%s: %s lightest drawn L %.0f x colour %.2f = %.0f, above the ground's %.0f (a pale rim)"
                              % (name, os.path.basename(f), cache[f], c, cache[f] * c, GROUND_L))
    return n, faults


def main():
    n, faults = scorch_rim_faults()
    if n == 0:
        print("RED: no scorch def read in %s" % SCARS)
        return 1
    for f in faults:
        print("RED: " + f)
    print("%s: %d scorch defs, %d faults" % ("RED" if faults else "GREEN", n, len(faults)))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
