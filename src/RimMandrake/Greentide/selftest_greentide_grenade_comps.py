#!/usr/bin/env python3
"""Selftest: no mod ThingDef under a vanilla weapon parent lists the parent's comps again.

Danger: a child <comps> list is appended to its parent's, so a comp listed again exists twice on every thing of the def.
Both copies scribe verbTracker and sourcePrecept, and every load of a save that holds one logs "Tried to register the same
load ID twice: null, pathRelToParent=/sourcePrecept" (RM_Grenade_StenchSmoke12282 on the Ignition range stage, ArchSmall,
2026-12-15: all 15 restores of rehearse4 read SITE). Vanilla's BaseWeapon (Core ThingDefs_Misc/Weapons/BaseWeapons.xml,
read 2026-12-15) gives Forbiddable, CompEquippable and Styleable to every weapon parent below it. No game, no bridge."""
import glob
import os
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
BASE_WEAPON_COMPS = {"CompProperties_Forbiddable", "CompEquippable", "CompProperties_Styleable"}
# vanilla abstract defs that descend from BaseWeapon (Core ThingDefs_Misc/Weapons, read 2026-12-15)
WEAPON_PARENTS = {"BaseWeapon", "BaseMakeableGrenade", "BaseHumanMakeableGun", "BaseGun", "BaseHumanGun",
                  "BaseMeleeWeapon", "BaseMeleeWeapon_Sharp", "BaseMeleeWeapon_Blunt", "BaseMeleeWeapon_Sharp_Quality",
                  "BaseMeleeWeapon_Blunt_Quality", "BaseWeaponNeolithic", "BaseBow", "BaseWeaponTurret"}


def comp_name(li):
    return li.get("Class") or (li.findtext("compClass") or "").strip()


def doubled(root):
    """-> [(defName, [comps listed again])] of the ThingDefs under a vanilla weapon parent."""
    out = []
    for d in root.iter("ThingDef"):
        comps = d.find("comps")
        if d.get("ParentName") not in WEAPON_PARENTS or comps is None or comps.get("Inherit") == "False":
            continue
        again = [comp_name(li) for li in comps.findall("li") if comp_name(li) in BASE_WEAPON_COMPS]
        if again:
            out.append((d.findtext("defName"), again))
    return out


def main():
    planted = ET.fromstring('<Defs><ThingDef ParentName="BaseMakeableGrenade"><defName>X</defName><comps>'
                            '<li><compClass>CompEquippable</compClass></li></comps></ThingDef></Defs>')
    if doubled(planted) != [("X", ["CompEquippable"])]:
        print("FAIL: the planted doubled CompEquippable was not found: %r" % (doubled(planted),))
        return 1
    files = glob.glob(os.path.join(ROOT, "src", "**", "Defs", "**", "*.xml"), recursive=True)
    if not files:
        print("UNMEASURED: no Defs XML found under %s" % ROOT)
        return 2
    bad = []
    for f in files:
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        bad += [(os.path.relpath(f, ROOT), n, c) for n, c in doubled(root)]
    for f, n, c in bad:
        print("FAIL: %s %s lists its weapon parent's comps again: %s" % (f, n, ", ".join(c)))
    if bad:
        return 1
    print("PASS selftest_greentide_grenade_comps: %d Defs files, no weapon comp listed twice" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
