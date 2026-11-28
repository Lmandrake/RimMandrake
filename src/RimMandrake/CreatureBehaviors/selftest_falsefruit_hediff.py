#!/usr/bin/env python3
"""RM_Plant_FalseFruit applies a hediff that exists (offline).

RM_Plant_FalseFruit.PlantCollected looks its trap hediff up by name (DefDatabase.GetNamedSilentFail). A name that no
HediffDef carries gives no grip when a lure is harvested or cut, and one error line. This reads the quoted name from the
C# and checks that some HediffDef under src/ is defined with that defName. A probe: a name that no def carries is flagged.

    python3 src/RimMandrake/CreatureBehaviors/selftest_falsefruit_hediff.py
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SRC = os.path.join(REPO, "src")
CS = os.path.join(HERE, "Source", "RM_Plant_FalseFruit.cs")
FAILED = []


def expect(label, ok, detail=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", label, (" -- " + detail) if detail and not ok else ""))
    if not ok:
        FAILED.append(label)


def looked_up_names(cs_text):
    return re.findall(r'DefDatabase<HediffDef>\.GetNamedSilentFail\("([^"]+)"\)', cs_text)


def hediff_defnames():
    names = set()
    for dp, _, files in os.walk(SRC):
        if "/obj/" in dp.replace("\\", "/") + "/":
            continue
        for f in files:
            if not f.endswith(".xml"):
                continue
            try:
                root = ET.parse(os.path.join(dp, f)).getroot()
            except ET.ParseError:
                continue
            for d in root.iter("HediffDef"):
                n = d.findtext("defName")
                if n:
                    names.add(n.strip())
    return names


with open(CS, encoding="utf-8") as fh:
    text = fh.read()
looked = looked_up_names(text)
defined = hediff_defnames()
expect("the C# looks up one hediff by name", len(looked) == 1, repr(looked))
for n in looked:
    expect("HediffDef %s is defined under src/" % n, n in defined)
expect("probe: a name that no def carries is flagged", "RM_NoSuchGrip" not in defined)

if FAILED:
    print("FAILED: %d" % len(FAILED))
    sys.exit(1)
print("OK")
