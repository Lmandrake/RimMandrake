#!/usr/bin/env python3
"""Every ThingDef of our mods has a thingClass, its own or from a parent.

Harm guarded: one ThingDef without a class, and no new game starts while its mod is loaded. The game reads the class of every thing when
it makes the reading policies of a new game (ReadingPolicyDatabase) and throws. Seen on NomadH6 on 2026-12-30: the three geysers of
Tile Features had none, and the log said only "Config error in RM_ToxicVent: has null thingClass".
"""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
# the game's own base defs that carry no class (Data of 1.7.5041, read 2026-12-30): a child must state one
CLASSLESS = {"BuildingNaturalBase", "EtherealThingBase", "FleckGlowDistorted", "GeneSetHolderBase", "SignalActionBase", "SignalActionDelay"}


def classless(files):
    """[(file, defName)] of the concrete ThingDefs of {file: root} with no class up the chain. A parent that is neither here nor in
    CLASSLESS belongs to the game or another mod and is taken to have one."""
    parents, things = {}, []
    for path, root in files.items():
        for d in root.iter("ThingDef"):
            row = (d.findtext("thingClass"), d.get("ParentName"))
            if d.get("Name"):
                parents[d.get("Name")] = row
            if d.findtext("defName") and (d.get("Abstract") or "").lower() != "true":
                things.append((path, d.findtext("defName"), row))
    bad = []
    for path, name, (cls, up) in things:
        while not cls and up in parents:
            cls, up = parents[up]
        if not cls and (up is None or up in CLASSLESS):
            bad.append((path, name))
    return bad


def main():
    planted = {"a.xml": ET.fromstring('<Defs><ThingDef Name="B"/><ThingDef Name="C" ParentName="BuildingBase"/>'
                                      '<ThingDef ParentName="B"><defName>none</defName></ThingDef><ThingDef><defName>alone</defName></ThingDef>'
                                      '<ThingDef ParentName="BuildingNaturalBase"><defName>vent</defName></ThingDef>'
                                      '<ThingDef ParentName="C"><defName>fine</defName></ThingDef>'
                                      '<ThingDef ParentName="B"><defName>own</defName><thingClass>Building</thingClass></ThingDef></Defs>')}
    saw = [n for _p, n in classless(planted)]
    if saw != ["none", "alone", "vent"]:
        print("FAIL: of the planted things the check saw %s" % saw)
        return 1
    names = subprocess.run(["git", "grep", "-l", "--untracked", "<ThingDef", "--", "src/*/Defs/*.xml"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")[:-1]
    if len(names) < 100:
        print("FAIL: only %d files with a ThingDef were found" % len(names))
        return 1
    bad = classless({n: ET.parse(os.path.join(ROOT, n)).getroot() for n in names})
    for path, name in bad:
        print("FAIL: %s has no thingClass (%s)" % (name, path))
    print("%s: %d files, %d things without a class" % ("FAIL" if bad else "PASS", len(names), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
