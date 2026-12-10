#!/usr/bin/env python3
"""selftest_envhazards_keyed.py - every "RM_...".Translate() key in EnvironmentalHazards' C# has an English Keyed string.

Danger guarded: a key with no Keyed entry shows the raw key (or, in dev mode, pseudo-text) to the player. Measured
2026-12-09 on ArchBig (SCALD_MECHANICS_1 A2): the steam-catch's off-vent refusal read "RM_MùșṭPſàçèOƞRèqùìṟèðVèƞṭ",
because RM_MustPlaceOnRequiredVent, RM_CondenserOffVent and RM_CondenserProgress were in no Keyed file.
Keys are looked up in every Languages/English/Keyed file under src/RimMandrake: EnvironmentalHazards loads composed
into mandrake.rm.biomes beside the other RM_ mods, so a key that one of them carries is found in game too.
Exit 0 all found, 1 a key is missing, 2 could not look (no source or no Keyed file read).
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.dirname(HERE)


def keyed_keys():
    keys = set()
    files = glob.glob(os.path.join(RM, "**", "Languages", "English", "Keyed", "*.xml"), recursive=True)
    for f in files:
        try:
            keys.update(el.tag for el in ET.parse(f).getroot())
        except ET.ParseError as e:
            print("WARN unparsable %s: %s" % (f, e))
    return keys, len(files)


def used_keys(src_dir):
    used = {}
    for f in glob.glob(os.path.join(src_dir, "**", "*.cs"), recursive=True):
        for m in re.finditer(r'"(RM_[A-Za-z0-9_.]+)"\.Translate\(', open(f, encoding="utf-8", errors="replace").read()):
            used.setdefault(m.group(1), os.path.basename(f))
    return used


def main():
    src = os.path.join(RM, "EnvironmentalHazards", "Source")
    used = used_keys(src)
    keys, nfiles = keyed_keys()
    if not used or not nfiles:
        print("COULD NOT LOOK: %d Translate() keys in %s, %d Keyed files" % (len(used), src, nfiles))
        return 2
    missing = sorted(k for k in used if k not in keys)
    for k in missing:
        print("MISSING %s (used in %s): the player sees the raw key" % (k, used[k]))
    print("%d RM_ Translate() keys in EnvironmentalHazards, %d missing, %d Keyed files read" % (len(used), len(missing), nfiles))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
