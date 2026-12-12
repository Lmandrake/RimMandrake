#!/usr/bin/env python3
"""Two faults of the four works that the walk of FlowWorks 0.2.0 showed (2026-12-12):

a one-picture building (Graphic_Single) is drawn at the shape of its picture, never stretched into its footprint
(the tar refinery was drawn 2 x 4 from a square picture, the desalination plant 4 x 3), and no player-facing text of
the mod calls the desalination plant a "desal plant".

    python3 src/RimMandrake/FlowWorks/selftest_flowworks_works_art_shape.py
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))


def defs():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "Defs", "**", "*.xml"), recursive=True)):
        out.extend(ET.parse(f).getroot())
    return out


def main():
    all_defs = defs()
    byname = {e.get("Name"): e for e in all_defs if e.get("Name")}

    def get(e, path):
        while e is not None:
            x = e.find(path)
            if x is not None:
                return x.text
            e = byname.get(e.get("ParentName"))
        return None

    bad, seen = [], 0
    for e in all_defs:
        if e.tag not in ("ThingDef", "ThingStyleDef") or e.get("Abstract") == "True":
            continue
        tex = get(e, "graphicData/texPath")
        size = get(e, "graphicData/drawSize") or "(1,1)"  # GraphicData defaults to a square.
        if not tex or get(e, "graphicData/graphicClass") != "Graphic_Single":
            continue
        png = os.path.join(ROOT, "Textures", tex + ".png")
        if not os.path.exists(png):
            continue
        d = [float(v) for v in size.strip("() ").split(",")]
        if len(d) != 2:
            d = [d[0], d[0]]
        w, h = Image.open(png).size
        seen += 1
        stretch = (d[0] / d[1]) / (w / h)
        if abs(stretch - 1) > 0.05:
            bad.append("%s: drawSize %s on a %dx%d picture (stretched %.2f)" % (e.findtext("defName"), size, w, h, stretch))

    words = []
    for f in glob.glob(os.path.join(ROOT, "Defs", "**", "*.xml"), recursive=True) + \
            glob.glob(os.path.join(ROOT, "Languages", "**", "*.xml"), recursive=True):
        root = ET.parse(f).getroot()   # parsed: comments are not player-facing
        for el in root.iter():
            if el.text and re.search(r"\bdesal plant", el.text, re.I):
                words.append("%s: <%s> %s" % (os.path.relpath(f, ROOT), el.tag, el.text.strip()[:70]))
    for f in glob.glob(os.path.join(ROOT, "Source", "**", "*.cs"), recursive=True):
        for n, line in enumerate(open(f, encoding="utf-8-sig"), 1):
            if line.lstrip().startswith("//"):
                continue
            if any(re.search(r"\bdesal plant", s, re.I) for s in re.findall(r'"(?:[^"\\]|\\.)*"', line)):
                words.append("%s:%d" % (os.path.relpath(f, ROOT), n))

    if not seen:
        print("FAIL: no one-picture building was measured")
        return 1
    for b in bad:
        print("FAIL:", b)
    for w in words:
        print("FAIL: says 'desal plant':", w)
    if bad or words:
        return 1
    print("PASS: %d one-picture buildings drawn at their picture's shape; no 'desal plant' text" % seen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
