#!/usr/bin/env python3
"""A study's cooldown ends on a machine that never ticks.

The danger: CompInteractable (RimWorld 1.7) lowers its cooldown counter only in CompTick. A Wrecked machine of this mod
has tickerType Never and a Kludged one Rare (CompTickRare, not CompTick), so a counter set after a study session never
fell, and the study stood still after its first session for ever (WreckedMachines range rehearsal 2026-12-12,
sc_study_opens_first_project: sessions 0, 0, 1, 1, 1 ... over 6 days). CompMachineStudy keeps the cooldown as an end
tick on the game clock instead: StartCooldown sets it from Find.TickManager.TicksGame, and CanInteract refuses while the
clock is before it. An older save's positive base counter must become a deadline at load so the base gate can reopen.

Reads the mod's Defs (tickerType through ParentName) and Source/RM_MachineStudy.cs, offline. The live decider is the
range scene sc_study_opens_first_project (bar study_opens_research). Exit 0 holds; 1 a study would stand still;
2 could not read.
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "RimMandrake.WreckedMachines.CompMachineStudy"
SOURCE = os.path.join(HERE, "Source", "RM_MachineStudy.cs")


def defs(mod=HERE):
    out = []
    for path in sorted(glob.glob(os.path.join(mod, "Defs", "**", "*.xml"), recursive=True)):
        out += [el for el in ET.parse(path).getroot() if el.tag == "ThingDef"]
    return out


def ticker(d, named):
    seen = set()
    while d is not None and id(d) not in seen:
        seen.add(id(d))
        t = d.findtext("tickerType")
        if t:
            return t.strip()
        d = named.get(d.get("ParentName"))
    return "Never"      # ThingDef.tickerType's own default


def studies_off_tick(all_defs):
    """-> [(defName, tickerType)] of each def with a CompMachineStudy that has a cooldown and does not tick Normal."""
    named = {d.get("Name"): d for d in all_defs if d.get("Name")}
    out = []
    for d in all_defs:
        for comp in d.findall("comps/li"):
            if (comp.findtext("compClass") or "").strip() != STUDY:
                continue
            if int(float(comp.findtext("cooldownTicks") or 0)) > 0 and ticker(d, named) != "Normal":
                out.append((d.findtext("defName"), ticker(d, named)))
    return out


def clock_cooldown(text):
    """-> [missing pieces] of a cooldown held on the game clock in CompMachineStudy's source."""
    need = {
        "StartCooldown sets an end tick from the game clock":
            r"override\s+void\s+StartCooldown\s*\(\s*\)\s*\{[^}]*cooldownUntil\s*=\s*Find\.TickManager\.TicksGame\s*\+",
        "StartCooldown leaves the base counter at zero":
            r"override\s+void\s+StartCooldown\s*\(\s*\)\s*\{[^}]*cooldownTicks\s*=\s*0\s*;",
        "CanInteract refuses while the clock is before the end tick":
            r"override\s+AcceptanceReport\s+CanInteract\s*\([^)]*\)\s*\{(?:(?!base\.CanInteract)[^}])*if\s*\(\s*Cooling\s*\)\s*return\s+\"",
        "Cooling reads the game clock":
            r"Cooling\s*=>\s*Find\.TickManager\.TicksGame\s*<\s*cooldownUntil",
        "legacy cooldown is moved to the game clock and the base counter is cleared":
            r"override\s+void\s+PostExposeData\s*\(\s*\)\s*\{[^}]*base\.PostExposeData\(\)\s*;"
            r"[^}]*if\s*\(\s*Scribe\.mode\s*==\s*LoadSaveMode\.PostLoadInit\s*&&\s*cooldownTicks\s*>\s*0\s*\)"
            r"\s*\{\s*cooldownUntil\s*=\s*Find\.TickManager\.TicksGame\s*\+\s*cooldownTicks\s*;"
            r"\s*cooldownTicks\s*=\s*0\s*;\s*\}",
        "the end tick is saved":
            r"Scribe_Values\.Look\s*\(\s*ref\s+cooldownUntil\s*,",
    }
    return [what for what, pat in need.items() if not re.search(pat, text)]


def main():
    try:
        all_defs = defs()
        text = open(SOURCE, encoding="utf-8").read()
    except (OSError, ET.ParseError) as exc:
        print("COULD NOT READ: %s" % exc)
        return 2
    off = studies_off_tick(all_defs)
    if not off:
        print("COULD NOT READ: no study comp with a cooldown on a def that does not tick Normal (nothing to guard)")
        return 2
    missing = clock_cooldown(text)
    planted = clock_cooldown(text.replace("cooldownUntil = Find.TickManager.TicksGame +", "cooldownTicks = Props.cooldownTicks +"))
    if not planted:
        missing.append("the check itself: a planted base-counter StartCooldown was not seen")
    without_migration, removed = re.subn(
        r"if \(Scribe\.mode == LoadSaveMode\.PostLoadInit && cooldownTicks > 0\)\s*\{[^}]*\}",
        "", text, count=1,
    )
    if not removed or not clock_cooldown(without_migration):
        missing.append("the check itself: a planted removal of legacy cooldown migration was not seen")
    for m in missing:
        print("FAIL %s (%d study defs off CompTick, e.g. %s)" % (m, len(off), off[:3]))
    print("%s: %d study defs that do not tick Normal; %d missing piece(s)" % ("PASS" if not missing else "FAIL", len(off), len(missing)))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
