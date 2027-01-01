#!/usr/bin/env python3
"""Offline selftest for DivingInteraction seabed_floor_generators/layer_generators_match_hatch_content
(RIMMANDRAKE_TRIAGE_SEABED_TWIN_ROW_PREDATES_OCTOBER_NINTH). No game, no bridge.

    python3 src/RimMandrake/DivingInteraction/selftest_seabed_twins.py

The real layer generators pass: they differ from the hatch twins by RM_SeabedLifeReassert, which only the layer has, and by
vanilla Animals, which only the hatch has (RM_SeaFloorFauna fills a layer floor). Planted faults on a copy of the layer file FAIL:
an unknown extra step, the exit step, a dropped step, a vanilla Animals step beside RM_SeaFloorFauna.
"""
import importlib.util
import os
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for p in (os.path.join(ROOT, "src", "RimMandrake", "Utils"), os.path.join(ROOT, "src", "RimMandrake", "Utils", "modcheck")):
    if p not in sys.path:
        sys.path.insert(0, p)
spec = importlib.util.spec_from_file_location("di_validation_selftest", os.path.join(HERE, "validation.py"))
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

LAYER = os.path.join(HERE, "Defs", "MapGeneration", "RM_SeabedGenerators.xml")
FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, ("" if cond else detail)))
    if not cond:
        FAILS.append(name)


def planted(edit):
    """Write a copy of the layer file with edit(steps_ul) applied to RM_SeabedGenerator_TwilightSea; return its path."""
    tree = ET.parse(LAYER)
    for d in tree.getroot().findall("MapGeneratorDef"):
        if d.findtext("defName") == "RM_SeabedGenerator_TwilightSea":
            edit(d.find("genSteps"))
    fd, path = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    tree.write(path, encoding="utf-8")
    return path


def li(text):
    e = ET.Element("li")
    e.text = text
    return e


def main():
    real = V.layer_hatch_drift(HERE)
    check("real layer generators match their hatch twins (the two planned differences allowed)", real == [], str(real))

    cases = {
        "unknown extra step": lambda ul: ul.append(li("RM_NoSuchStep")),
        "exit step on the layer": lambda ul: ul.insert(2, li("RM_PlaceSeaDiveExit")),
        "dropped step": lambda ul: ul.remove(next(x for x in ul if x.text == "Plants")),
        "vanilla Animals beside RM_SeaFloorFauna": lambda ul: ul.append(li("Animals")),
    }
    for label, edit in cases.items():
        path = planted(edit)
        try:
            bad = V.layer_hatch_drift(HERE, layer_file=path)
        finally:
            os.remove(path)
        check("planted %s -> FAIL" % label, any("TwilightSea" in b for b in bad), str(bad))

    print("\n%s" % ("ALL OK" if not FAILS else "FAILED: %s" % FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
