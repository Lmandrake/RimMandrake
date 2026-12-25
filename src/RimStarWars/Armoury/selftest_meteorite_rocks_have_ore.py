#!/usr/bin/env python3
"""selftest_meteorite_rocks_have_ore.py: a rock that a meteorite may be made of must name its ore.

ThingSetMaker_Meteorite.FindRandomMineableDef reads building.mineableThing.BaseMarketValue of every mineable resource rock that does
not say mineablePreventMeteorite; one rock without an ore makes the whole pick throw, and the meteorite comes to nothing
(61 failures in 100 runs, live, 2026-12-24). This reads the Armoury's own Defs with their parents, and the plain Add and Replace
operations of its Patches on those rocks.   Exit 0 = clean.
"""
import glob
import os
import sys

from lxml import etree as E

HERE = os.path.dirname(os.path.abspath(__file__))


def load(patches):
    doc = E.Element("Defs")
    for f in glob.glob(os.path.join(HERE, "Defs", "**", "*.xml"), recursive=True):
        doc.extend(E.parse(f).getroot().findall("ThingDef"))
    for f in patches:
        for op in E.parse(f).getroot().iter("Operation"):
            if op.get("Class") not in ("PatchOperationAdd", "PatchOperationReplace") or op.find("value") is None:
                continue
            for node in doc.getroottree().xpath("/" + op.findtext("xpath").strip().lstrip("/")):
                if op.get("Class") == "PatchOperationAdd":
                    node.extend(E.fromstring(E.tostring(op.find("value"))))
    return doc


def bad(doc):
    parents = {d.get("Name"): d for d in doc if d.get("Name")}

    def field(d, path):
        while d is not None:
            if d.findtext(path) is not None:
                return d.findtext(path).strip()
            d = parents.get(d.get("ParentName"))
        return None

    rocks = [d for d in doc if d.get("Abstract") != "True" and field(d, "building/isResourceRock") == "true" and field(d, "mineable") != "false"]
    return rocks, sorted(d.findtext("defName") for d in rocks
                         if not field(d, "building/mineableThing") and field(d, "building/mineablePreventMeteorite") != "true")


def main():
    patches = sorted(glob.glob(os.path.join(HERE, "Patches", "*.xml")))
    rocks, broken = bad(load(patches))
    _, planted = bad(load([p for p in patches if not p.endswith("RSW_OrelessRocksNoMeteorite.xml")]))
    ok = len(rocks) >= 20 and not broken and len(planted) >= 10
    print("%s  %d resource rocks; without an ore and still open to a meteorite: %s; without the patch the check names %d"
          % ("ok  " if ok else "FAIL", len(rocks), broken or "none", len(planted)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
