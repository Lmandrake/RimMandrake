#!/usr/bin/env python3
"""selftest_preserved_pictures.py: each preserved food has a picture that its graphic class can load.

RSW_PreservedFoodBase (ColdStorage) draws a stack (Graphic_StackCount), which reads a FOLDER of pictures. A food that names one single picture
must say Graphic_Single, or the game logs "Could not load Texture2D" and draws a pink square (nerf jerky, seen in the load of the whole list on
2027-01-01). Reads the tracked names of the pictures, so it also runs in a clone without media. Exit 0 green, 1 red."""
import glob
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
TIER = os.path.dirname(HERE)
VANILLA_STACKS = {"Things/Item/Drug/Beer"}      # vanilla draws these as a stack; each other vanilla path counts as one single picture


def check(defs, pictures):
    bad = []
    for d in defs:
        g = d.find("graphicData")
        path = g.findtext("texPath") if g is not None else None
        if d.get("ParentName") != "RSW_PreservedFoodBase" or not path:
            continue
        cls = (g.findtext("graphicClass") or "Graphic_StackCount").strip()
        folder = path in VANILLA_STACKS or any("/Textures/%s/" % path in p for p in pictures)
        if (cls == "Graphic_StackCount") != folder:
            bad.append("%s: %s on %s, which is %s" % (d.findtext("defName"), cls, path, "a folder" if folder else "one picture"))
    return bad


def main():
    defs = [d for m in ("Cuisine", "ColdStorage") for p in glob.glob(os.path.join(TIER, m, "Defs", "**", "*.xml"), recursive=True)
            for d in ET.parse(p).getroot() if d.tag == "ThingDef"]
    pictures = subprocess.run(["git", "-C", TIER, "ls-files", "--", "Cuisine/Textures", "ColdStorage/Textures"], check=True,
                              capture_output=True, text=True).stdout.split("\n")
    n = sum(d.get("ParentName") == "RSW_PreservedFoodBase" for d in defs)
    if n < 10 or len(pictures) < 50:
        print("COULD NOT LOOK: %d foods, %d pictures" % (n, len(pictures)))
        return 1
    bad = check(defs, ["/" + p for p in pictures])
    print("\n".join("FAIL " + b for b in bad) or "ok   each of %d preserved foods has a picture of its kind" % n)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
