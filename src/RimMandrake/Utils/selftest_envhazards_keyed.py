#!/usr/bin/env python3
"""selftest_envhazards_keyed.py - every "RM_...".Translate() key in EnvironmentalHazards' C# has an English Keyed string.

Danger guarded: a key with no Keyed entry shows the raw key (or, in dev mode, pseudo-text) to the player. Measured
2026-12-09 on ArchBig (SCALD_MECHANICS_1 A2): the steam-catch's off-vent refusal read "RM_MùșṭPſàçèOƞRèqùìṟèðVèƞṭ",
because RM_MustPlaceOnRequiredVent, RM_CondenserOffVent and RM_CondenserProgress were in no Keyed file.
Keys are looked up in every Languages/English/Keyed file under src/RimMandrake: EnvironmentalHazards loads composed
into mandrake.rm.biomes beside the other RM_ mods, so a key that one of them carries is found in game too.
One-click text (RM_EnvHaz_Pane_*, RM_EnvHaz_Card_*) is checked further. Its keys reach Translate() through a variable, so
every such literal in the C# counts as used. A thing's own words are keyed by its defName (RM_EnvPaneText.Line), and
a wrong defName or state would silently show the generic line, so both are checked; so is a key that no code asks for.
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


def one_click_literals(src_dir):
    """{key: file} of every whole one-click key written in the C# (the bare prefixes end in an underscore)."""
    found = {}
    for f in glob.glob(os.path.join(src_dir, "**", "*.cs"), recursive=True):
        for k in re.findall(r'"(RM_EnvHaz_(?:Pane|Card)_\w*[A-Za-z0-9])"', open(f, encoding="utf-8", errors="replace").read()):
            found.setdefault(k, os.path.basename(f))
    return found


def def_names():
    names = set()
    for f in glob.glob(os.path.join(os.path.dirname(RM), "**", "Defs", "**", "*.xml"), recursive=True):
        names.update(re.findall(r"<defName>\s*(\w+)\s*</defName>", open(f, encoding="utf-8", errors="replace").read()))
    return names


def one_click_faults(literals, keys, defs):
    """What is wrong with the one-click keys, one line each."""
    faults = []
    states = {k.rsplit("_", 1)[1] for k in literals if k.startswith("RM_EnvHaz_Pane_")}
    for k in sorted(k for k in keys if k.startswith("RM_EnvHaz_") and k not in literals):
        thing, _, state = k[len("RM_EnvHaz_Pane_"):].rpartition("_")
        if not (k.startswith("RM_EnvHaz_Pane_") and thing.startswith(("RM_", "RSW_", "RUT_"))):
            faults.append("ORPHAN %s: no code asks for it" % k)
        elif thing not in defs:
            faults.append("NO SUCH THING %s: no def is named %s, so its words never show" % (k, thing))
        elif state not in states:
            faults.append("NO SUCH STATE %s: no code has a state %s" % (k, state))
    return faults


def main():
    src = os.path.join(RM, "EnvironmentalHazards", "Source")
    used = used_keys(src)
    literals = one_click_literals(src)
    used.update(literals)
    keys, nfiles = keyed_keys()
    defs = def_names()
    if not used or not nfiles or not literals or not defs:
        print("COULD NOT LOOK: %d keys (%d one-click) in %s, %d Keyed files, %d defs"
              % (len(used), len(literals), src, nfiles, len(defs)))
        return 2
    missing = sorted(k for k in used if k not in keys)
    for k in missing:
        print("MISSING %s (used in %s): the player sees the raw key" % (k, used[k]))
    faults = one_click_faults(literals, keys, defs)
    for line in faults:
        print(line)
    print("%d RM_ keys in EnvironmentalHazards (%d one-click), %d missing, %d other one-click faults (limit 0), %d Keyed files and %d defs read"
          % (len(used), len(literals), len(missing), len(faults), nfiles, len(defs)))
    return 1 if missing or faults else 0


if __name__ == "__main__":
    sys.exit(main())
