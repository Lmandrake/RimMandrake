#!/usr/bin/env python3
"""Offline proof: no wreck of ours draws the game's hard box shadow, and every wreck has the soft shade that sets it on the ground.

    python3 src/RimMandrake/Wreckage/selftest_wreck_shade.py [--src DIR]     exit 0 every row holds, 1 one does not

A wreck of ours is a ThingDef that comes, through its parents, from the game's ShipChunkBase: every family of RM_WreckFamilies.xml and
each wreck that a mod makes from the ship chunk itself. The game draws graphicData/shadowData as a black box. On bright sand the box
shows through ribs and past corners: 82 times in the yard of Zeddo (2026-12-31).
Rows:
  * no wreck has graphicData/shadowData, its own or a parent's (ShipChunkBase itself has one: a wreck must say IsNull);
  * every wreck has RM_CompContactShade, so that a big object does not float;
  * the rows go red for a planted box, an inherited box and a wreck with no shade, and stay green for a right wreck.
"""
import glob
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", ".."))
SHADE = "RimMandrake.Wreckage.RM_CompContactShade"
# What the game's own def gives a child (Core, Buildings_Exotic.xml, 1.6 and 1.7).
CHUNK = ('<ThingDef Name="ShipChunkBase"><graphicData><shadowData><volume>(1.39,0.5,1.25)</volume></shadowData></graphicData>'
         '<comps/></ThingDef>')
KNOWN = {"RM_WarscarWreckFrame", "RM_WarscarWreckHull", "RM_StillsandWreckTread", "RM_VeilPane", "RUT_FallWreck_Hull",
         "RUT_FallLineWreckHull", "RSW_FreshTIEPanelWreck"}     # one of each way a wreck is made; not seen = the sweep is blind


def thing_defs(src):
    """Every ThingDef of our mods, those that a patch adds included."""
    out = []
    for part in ("Defs", "Patches"):
        for path in glob.glob(os.path.join(src, "*", "*", "**", part, "**", "*.xml"), recursive=True):
            with open(path, encoding="utf-8-sig", errors="replace") as fh:
                text = fh.read()
            if "<ThingDef" in text:
                try:
                    out += ET.fromstring(text.encode("utf-8")).iter("ThingDef")
                except ET.ParseError:
                    if "RM_WreckFamily" in text or "ShipChunkBase" in text:
                        raise SystemExit("FAIL: %s does not parse" % path)
    return out


def judge(defs):
    """-> (the wrecks' names, the faults)."""
    named = {"ShipChunkBase": ET.fromstring(CHUNK)}
    named.update({d.get("Name"): d for d in defs if d.get("Name")})
    wrecks, faults = set(), []
    for d in defs:
        name, line = d.findtext("defName"), [d]
        while line[-1].get("ParentName") in named and len(line) < 20:
            line.append(named[line[-1].get("ParentName")])
        if not name or line[-1].get("Name") != "ShipChunkBase":
            continue
        wrecks.add(name)
        box = next((s for s in (x.find("graphicData/shadowData") for x in line) if s is not None), None)
        if (box.get("IsNull") or "").lower() != "true":
            faults.append("%s draws the game's hard box shadow, volume %s" % (name, box.findtext("volume")))
        shade = False
        for x in line:
            comps = x.find("comps")
            if comps is not None:
                shade = shade or any(li.findtext("compClass") == SHADE for li in comps)
                if (comps.get("Inherit") or "").lower() == "false":
                    break
        if not shade:
            faults.append("%s has no %s: it floats" % (name, SHADE.rsplit(".", 1)[1]))
    return wrecks, faults


def faults(src=SRC):
    wrecks, bad = judge(thing_defs(src))
    if not KNOWN <= wrecks:
        bad.append("the sweep does not see %s: it is blind" % sorted(KNOWN - wrecks))
    return bad


def planted():
    """The rows go red for each fault and stay green for a right wreck."""
    base = '<ThingDef Name="F" ParentName="ShipChunkBase"><graphicData><shadowData IsNull="True"/></graphicData><comps><li><compClass>%s</compClass></li></comps></ThingDef>' % SHADE
    cases = (
        ("a right wreck", 0, base, '<ThingDef ParentName="F"><defName>W</defName><comps><li Class="Other"/></comps></ThingDef>'),
        ("a box of its own", 1, base, '<ThingDef ParentName="F"><defName>W</defName><graphicData><shadowData><volume>(1,1,1)</volume></shadowData></graphicData></ThingDef>'),
        ("the ship chunk's box and no shade", 2, base, '<ThingDef ParentName="ShipChunkBase"><defName>W</defName></ThingDef>'),
        ("a shade thrown away", 1, base, '<ThingDef ParentName="F"><defName>W</defName><comps Inherit="False"/></ThingDef>'),
        ("a thing that is no wreck", 0, base, '<ThingDef ParentName="BuildingBase"><defName>W</defName><graphicData><shadowData><volume>(1,1,1)</volume></shadowData></graphicData></ThingDef>'),
    )
    out = []
    for what, want, *xml in cases:
        got = judge([ET.fromstring(x) for x in xml])[1]
        if len(got) != want:
            out.append("planted: %s gave %d faults, not %d: %s" % (what, len(got), want, got))
    return out


if __name__ == "__main__":
    at = sys.argv[sys.argv.index("--src") + 1] if "--src" in sys.argv else SRC
    bad = planted() + faults(at)
    for b in bad:
        print("FAIL " + b)
    print("%s: %d wrecks of ours, %d faults" % ("FAIL" if bad else "PASS", len(judge(thing_defs(at))[0]), len(bad)))
    sys.exit(1 if bad else 0)
