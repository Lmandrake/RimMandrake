#!/usr/bin/env python3
"""Check that Tile Features validation catches a vent with no gas comp."""

from pathlib import Path
import runpy
from unittest.mock import patch
import xml.etree.ElementTree as ET

VALIDATOR = Path(__file__).resolve().parents[1] / "TileFeatures" / "validation.py"
VENT_DEFS = VALIDATOR.parent / "Defs" / "ThingDefs" / "RM_TileFeatures_Vents.xml"
GAS_COMP = "RimMandrake.TileFeatures.RM_CompProperties_GeyserGas"
parse = ET.parse


def parse_without_toxic_gas_comp(source, *args, **kwargs):
    tree = parse(source, *args, **kwargs)
    if Path(source) == VENT_DEFS:
        comps = tree.getroot().find("ThingDef[defName='RM_ToxicVent']/comps")
        comps.remove(comps.find(f"li[@Class='{GAS_COMP}']"))
    return tree


def main():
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
