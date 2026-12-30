#!/usr/bin/env python3
"""Check that Tile Features validation catches a vent with no gas comp, and that no def of ours that stands on the game's
BuildingNaturalBase is without a thingClass. That parent names none, and one ThingDef with a null thingClass stops every game:
ReadingPolicyDatabase.GenerateStartingPolicies asks each ThingDef for its class while the game is made, and throws."""

from pathlib import Path
import runpy
from unittest.mock import patch
import xml.etree.ElementTree as ET

VALIDATOR = Path(__file__).resolve().parents[1] / "TileFeatures" / "validation.py"
SRC = VALIDATOR.parents[2]
VENT_DEFS = VALIDATOR.parent / "Defs" / "ThingDefs" / "RM_TileFeatures_Vents.xml"
GAS_COMP = "RimMandrake.TileFeatures.RM_CompProperties_GeyserGas"
parse = ET.parse


def parse_without_toxic_gas_comp(source, *args, **kwargs):
    tree = parse(source, *args, **kwargs)
    if Path(source) == VENT_DEFS:
        comps = tree.getroot().find("ThingDef[defName='RM_ToxicVent']/comps")
        comps.remove(comps.find(f"li[@Class='{GAS_COMP}']"))
    return tree


def without_class(*roots):
    """The defNames that stand on BuildingNaturalBase, directly or through parents of these roots, and name no thingClass."""
    things = [t for root in roots for t in root.iter("ThingDef")]
    named = {t.get("Name"): t for t in things if t.get("Name")}
    out = []
    for thing in things:
        if thing.get("Abstract", "").lower() == "true":
            continue
        t, seen = thing, set()
        while t is not None and t.find("thingClass") is None:
            parent = t.get("ParentName")
            if parent == "BuildingNaturalBase":
                out.append(thing.findtext("defName"))
                break
            t = None if parent in seen else named.get(parent)      # a ring of parents ends the walk
            seen.add(parent)
    return out


def check_classes():
    planted = ET.fromstring("<Defs><ThingDef ParentName='BuildingNaturalBase'><defName>Bad</defName></ThingDef>"
                            "<ThingDef ParentName='BuildingNaturalBase'><defName>Good</defName><thingClass>Building</thingClass></ThingDef></Defs>")
    if without_class(planted) != ["Bad"]:
        raise SystemExit("FAIL: a planted def with no thingClass was not found")
    deep = ET.fromstring("<Defs><ThingDef Name='Base' ParentName='BuildingNaturalBase' Abstract='True'/>"
                         "<ThingDef ParentName='Base'><defName>Grandchild</defName></ThingDef></Defs>")
    if without_class(deep) != ["Grandchild"]:
        raise SystemExit("FAIL: a planted def two steps under BuildingNaturalBase with no thingClass was not found")
    paths = sorted(SRC.glob("*/*/**/Defs/**/*.xml"))
    if VENT_DEFS not in paths:
        raise SystemExit("FAIL: the vents file was not read")
    # every file: a child may stand in a file that never says BuildingNaturalBase
    bad = without_class(*[ET.fromstring(path.read_text(encoding="utf-8-sig").encode("utf-8")) for path in paths])
    if bad:
        raise SystemExit("FAIL: no thingClass, so no game can start with the mod: %s" % ", ".join(bad))
    print("PASS: each natural building of %d def files names its thingClass" % len(paths))


def main():
    check_classes()
    static_checks = runpy.run_path(str(VALIDATOR))["static_checks"]
    findings = static_checks()
    if findings:
        raise SystemExit(f"FAIL: real Tile Features defs have findings: {findings}")
    with patch.object(ET, "parse", parse_without_toxic_gas_comp):
        findings = static_checks()
    expected = "RM_ToxicVent: missing RM_CompProperties_GeyserGas"
    if expected not in findings:
        raise SystemExit(f"FAIL: removing the toxic vent's gas comp returned {findings}")
    print(f"PASS: real defs pass, and the planted fault reports '{expected}'")


if __name__ == "__main__":
    main()
