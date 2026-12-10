#!/usr/bin/env python3
"""T_COMMAND_THINK_ORDER (bars dig_pit, clear_trees, inv_digger_ordered_pit, inv_cutter_ordered_cut, given_up,
inv_interrupted_dropped, whole_utility): a command runs until its cells are done or a real need takes the animal.

A long command is many short jobs (one per dig step or tree), and the think tree is read again between them. Vanilla's
animal tree reaches its Animal_PreWander hook only after random nodes (mate, nuzzle, start roaming), so a command given
there was dropped at random by a mating or a nuzzle (in-game visit 1, sc_command_yard: the changed-depth pit given up
at depth 3, end reason OtherJob). The command giver therefore sits at Animal_PreMain, above those nodes, and yields
itself (returns no job) when the animal must eat or sleep or is hurt by temperature, so the needs below it still take
the animal and the command is given up for that reason. The temperature yield is at TemperatureInjuryStage.Serious,
the stage at which vanilla's JobGiver_SeekSafeTemperature (requiresInjury, the default in the Animal tree) takes the
animal: a yield at Minor (heatstroke severity 0.20 to 0.35) let nothing take it for the heat, so the animal wandered in
the heat and the wander dropped the command as OtherJob. The unordered nature stays at Animal_PreWander, below the
needs and the idle nodes.

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_command_think_order.py
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
DEFS = os.path.join(HERE, "Defs")
SOURCE = os.path.join(HERE, "Source")
CMD = "RimMandrake.UtilityCreatures.JobGiver_RM_UtilityCommand"
NAT = "RimMandrake.UtilityCreatures.JobGiver_RM_UtilityNature"


def strip_cs_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def main():
    bad, cases = [], 0
    tag_of = {}
    for path in sorted(glob.glob(os.path.join(DEFS, "**", "*.xml"), recursive=True)):
        for tt in ET.parse(path).getroot().iter("ThinkTreeDef"):
            tag = (tt.findtext("insertTag") or "").strip()
            for li in tt.iter("li"):
                cls = li.get("Class")
                if cls in (CMD, NAT):
                    tag_of.setdefault(cls, []).append(tag)
    for cls, want in ((CMD, "Animal_PreMain"), (NAT, "Animal_PreWander")):
        cases += 1
        if tag_of.get(cls) != [want]:
            bad.append("%s is inserted at %s, want exactly once at %s" % (cls.rsplit(".", 1)[1], tag_of.get(cls), want))
    text = strip_cs_comments(open(os.path.join(SOURCE, "RM_JobGivers.cs"), encoding="utf-8").read())
    m = re.search(r"class JobGiver_RM_UtilityCommand.*?protected override Job TryGiveJob\(Pawn pawn\)\s*\{(.*?)"
                  r"RM_CommandRecord rec", text, flags=re.S)
    head = m.group(1) if m else ""
    cases += 1
    yields_for_either = re.search(
        r"if\s*\(\s*RM_UtilityJobHelper\.NeedsUrgentBreak\(pawn\)\s*\|\|\s*"
        r"\(\s*pawn\.health\?\.hediffSet\s*!=\s*null\s*&&\s*"
        r"pawn\.health\.hediffSet\.HasTemperatureInjury\(TemperatureInjuryStage\.Serious\)\s*\)\s*\)"
        r"\s*\{\s*return null;\s*\}", head)
    if not yields_for_either:
        bad.append("JobGiver_RM_UtilityCommand does not yield to urgent hunger or rest and to a Serious temperature "
                   "injury (the stage at which vanilla's JobGiver_SeekSafeTemperature takes the animal) before it "
                   "gives the command's job")
    print("METRICS[command_think_order]: cases_read=%d worst_faults=%d limit=0" % (cases, len(bad)))
    for b in bad:
        print("FAIL:", b, file=sys.stderr)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
