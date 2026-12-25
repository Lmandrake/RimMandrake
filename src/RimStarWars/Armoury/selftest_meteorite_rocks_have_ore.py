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
import tempfile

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
                val = E.fromstring(E.tostring(op.find("value")))
                if op.get("Class") == "PatchOperationAdd":
                    node.extend(val)
                else:
                    parent = node.getparent()
                    if parent is not None:
                        for child in list(val):
                            node.addprevious(child)
                        parent.remove(node)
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


def check_replace(patches):
    """Regression check: PatchOperationReplace replaces matched nodes (both breaking and fixing)."""
    def write(path, xpath, value):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                '<Patch><Operation Class="PatchOperationReplace">'
                "<xpath>%s</xpath><value>%s</value>"
                "</Operation></Patch>\n" % (xpath, value)
            )
        return path

    with tempfile.TemporaryDirectory() as tmp:
        reopen = write(
            os.path.join(tmp, "reopen.xml"),
            'Defs/ThingDef[defName="KOTOR_MineableJunk"]/building/mineablePreventMeteorite',
            "<mineablePreventMeteorite>false</mineablePreventMeteorite>",
        )
        reclose = write(
            os.path.join(tmp, "reclose.xml"),
            'Defs/ThingDef[defName="KOTOR_MineableJunk"]/building/mineablePreventMeteorite',
            "<mineablePreventMeteorite>true</mineablePreventMeteorite>",
        )
        clear_ore = write(
            os.path.join(tmp, "clear_ore.xml"),
            'Defs/ThingDef[defName="KOTOR_MineableCortosis"]/building/mineableThing',
            "<mineableThing/>",
        )
        _, reopened = bad(load(patches + [reopen]))
        _, reclosed = bad(load(patches + [reopen, reclose]))
        _, cleared = bad(load(patches + [clear_ore]))
    return reopened == ["KOTOR_MineableJunk"] and not reclosed and cleared == ["KOTOR_MineableCortosis"]


def main():
    patches = sorted(glob.glob(os.path.join(HERE, "Patches", "*.xml")))
    rocks, broken = bad(load(patches))
    _, planted = bad(load([p for p in patches if not p.endswith("RSW_OrelessRocksNoMeteorite.xml")]))
    replace_ok = check_replace(patches)
    ok = len(rocks) >= 20 and not broken and len(planted) >= 10 and replace_ok
    print("%s  %d resource rocks; without an ore and still open to a meteorite: %s; without the patch the check names %d; replace check: %s"
          % ("ok  " if ok else "FAIL", len(rocks), broken or "none", len(planted), "ok" if replace_ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
