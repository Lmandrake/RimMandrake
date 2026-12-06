#!/usr/bin/env python3
"""T_OUT_STAYS_OUT: absence check for the three locked bars of scope `out` (record.json):
  1. inv_droid_orders: no def, patch, or C# file of UtilityCreatures grants utility commands to a droid,
     mechanoid, or any race other than RM_UtilityDigger and RM_UtilityFeller.
  2. inv_shovel_for_animals: the animal dig/fill job drivers check no tool or shovel (never call RM_Shovels.Ready/
     HasShovel/Needs or require RM_Shovel).
  3. inv_standing_area_or_queue: the command record holds at most ONE command (no queue, no list of commands,
     no Area subclass, no Zone subclass, no resume-after-give-up).

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_out_stays_out.py
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
DEFS = os.path.join(HERE, "Defs")
PATCHES = os.path.join(HERE, "Patches")
SOURCE = os.path.join(HERE, "Source")

ALLOWED_SPECIES = {"RM_UtilityDigger", "RM_UtilityFeller"}
ALLOWED_TRAINABLES = {"RM_Train_DigPit", "RM_Train_ClearTrees"}


def strip_cs_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return text


def iter_shipping_cs():
    for root_dir, dirs, files in os.walk(SOURCE):
        dirs[:] = [d for d in dirs if d not in ("SelfTest", "bin", "obj")]
        for fn in sorted(files):
            if fn.endswith(".cs"):
                yield os.path.join(root_dir, fn)


def main():
    bad = []
    cases = 0

    if not os.path.isdir(SOURCE) or not os.path.isdir(DEFS):
        print("FAIL: Source or Defs folder missing", file=sys.stderr)
        return 1

    # 1. inv_droid_orders: check every Def and Patch XML + every shipping C# file.
    for folder in (DEFS, PATCHES):
        if not os.path.isdir(folder):
            continue
        for path in sorted(glob.glob(os.path.join(folder, "**", "*.xml"), recursive=True)):
            cases += 1
            rel = os.path.relpath(path, HERE)
            try:
                root = ET.parse(path).getroot()
            except ET.ParseError as e:
                bad.append(f"{rel}: XML parse error: {e}")
                continue
            for td in root.findall("ThingDef"):
                dn = (td.findtext("defName") or "").strip()
                comps = [li.get("Class") or "" for li in td.findall("comps/li")]
                if any("CompProperties_UtilityCreature" in c for c in comps) and dn not in ALLOWED_SPECIES:
                    bad.append(f"inv_droid_orders: {rel} attaches CompProperties_UtilityCreature to non-utility def {dn!r}")
                specials = [(li.text or "").strip() for li in td.findall("race/specialTrainables/li")]
                if any(s in ALLOWED_TRAINABLES for s in specials) and dn not in ALLOWED_SPECIES:
                    bad.append(f"inv_droid_orders: {rel} adds utility trainable to non-utility def {dn!r}")
            for op in root.iter("Operation"):
                xp = (op.findtext("xpath") or "")
                body = ET.tostring(op, encoding="unicode")
                if re.search(r"droid|mechanoid|mech_", xp + " " + body, re.I):
                    if any(tok in body for tok in ("CompProperties_UtilityCreature", "RM_Train_DigPit", "RM_Train_ClearTrees")):
                        bad.append(f"inv_droid_orders: {rel} patches utility command/trainable onto droid or mechanoid ({xp!r})")

    cs_files = list(iter_shipping_cs())
    if not cs_files:
        bad.append("no shipping C# files found under Source/")

    saw_order_kernel = False
    saw_dig_driver = False

    for path in cs_files:
        cases += 1
        rel = os.path.relpath(path, HERE)
        code = strip_cs_comments(open(path, encoding="utf-8").read())

        # inv_droid_orders in C#: never grant utility command to mechanoids or droids.
        if re.search(r"IsMechanoid\s*&&.*RM_Command|RM_MachineDigger|Droid", code):
            bad.append(f"inv_droid_orders: {rel} references mechanoid/droid in command logic")

        # inv_shovel_for_animals: shipping C# must never require a shovel/tool for animal digging or filling.
        if "JobDriver_RM_DigPitAnimal" in code or "JobDriver_RM_RefillPitAnimal" in code:
            saw_dig_driver = True
        if re.search(r"RM_Shovels\s*\.\s*(Ready|Needs|HasShovel)|RM_DiggingTool|RM_Shovel\b", code):
            bad.append(f"inv_shovel_for_animals: {rel} checks a shovel or digging tool for animals")

        # inv_standing_area_or_queue: no Area subclass, no Zone subclass, no command queue / list of commands.
        if re.search(r"class\s+\w+\s*:\s*(?:Verse\.)?(Area|Zone)\b", code):
            bad.append(f"inv_standing_area_or_queue: {rel} defines a standing Area or Zone subclass")
        if re.search(r"\b(Queue|List|Stack)\s*<\s*RM_CommandRecord\b|\b(Queue|List|Stack)\s*<\s*RM_CommandKind\b", code):
            bad.append(f"inv_standing_area_or_queue: {rel} defines a command queue or list of commands")
        if "class RM_CommandRecord" in code:
            saw_order_kernel = True
            if "ClearActive()" not in code or "Interrupt(" not in code:
                bad.append(f"inv_standing_area_or_queue: {rel} RM_CommandRecord missing drop-on-interrupt logic")

    if not saw_order_kernel:
        bad.append("missing RM_CommandRecord in Source/")
    if not saw_dig_driver:
        bad.append("missing JobDriver_RM_DigPitAnimal / JobDriver_RM_RefillPitAnimal in Source/")

    print(f"METRICS[out_stays_out]: cases_read={cases} worst_faults={len(bad)} limit=0")
    for line in bad:
        print("FAIL:", line, file=sys.stderr)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
