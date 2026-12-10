#!/usr/bin/env python3
"""T_COMMAND_LEAVES_PEN (bars clear_trees, inv_cutter_ordered_cut, dig_pit, inv_digger_ordered_pit, whole_utility): a
roamer under a command walks out through its pen's gate and is not roped back until the command ends.

RimWorld 1.7 reads Pawn.FenceBlocked (not ShouldAvoidFences) in Building_Door.PawnCanOpen, so a patch of
ShouldAvoidFences alone leaves the gate shut to a commanded roamer; and vanilla's handlers rope every roamer for which
AnimalPenUtility.NeedsToBeManagedByRope is true, which drops a command in progress (in-game visit 1, sc_command_yard:
the penned feller stood at its gate in its fell job for 20,000 ticks; the digger was roped into the pen with its pit
undug, end reason OtherJob).

The mod's source holds a postfix on Pawn.FenceBlocked and one on AnimalPenUtility.NeedsToBeManagedByRope, each turning
the answer false only while the animal's command is active, and each switched by commandsEnabled; and accepting a
command releases the animal from a rope already under way (ReleaseFromHandlers).

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_command_leaves_pen.py
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "Source")


def strip_cs_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def patch_class(text, target_re):
    """The body of the class carrying a [HarmonyPatch] whose target matches target_re, or None."""
    for m in re.finditer(r"\[HarmonyPatch\(([^\]]*)\)\]\s*(?:\[[^\]]*\]\s*)*public static class (\w+)\s*\{", text):
        if re.search(target_re, m.group(1)):
            start, depth, i = m.end(), 1, m.end()
            while depth and i < len(text):
                depth += {"{": 1, "}": -1}.get(text[i], 0)
                i += 1
            return m.group(0) + text[start:i]
    return None


def main():
    text = "\n".join(strip_cs_comments(open(p, encoding="utf-8").read())
                     for p in sorted(glob.glob(os.path.join(SOURCE, "*.cs"))))
    bad, cases = [], 0
    for name, target in (("Pawn.FenceBlocked", r"typeof\(Pawn\),\s*nameof\(Pawn\.FenceBlocked\),\s*MethodType\.Getter"),
                         ("AnimalPenUtility.NeedsToBeManagedByRope",
                          r"typeof\(AnimalPenUtility\),\s*nameof\(AnimalPenUtility\.NeedsToBeManagedByRope\)")):
        cases += 1
        body = patch_class(text, target)
        if body is None:
            bad.append("no Harmony patch of %s" % name)
            continue
        if "PatchFeature" not in body or "commandsEnabled" not in body:
            bad.append("the %s patch is not switched by commandsEnabled" % name)
        preserves_vanilla = re.search(
            r"if\s*\(\s*!__result\s*\|\|\s*!UtilityCreaturesSettings\.commandsEnabled\s*"
            r"\|\|\s*\w+\s*==\s*null\s*\)\s*\{\s*return;\s*\}", body)
        active_only = re.search(
            r"if\s*\(\s*comp\s*!=\s*null\s*&&\s*comp\.HasActiveCommand\s*\)\s*"
            r"\{\s*__result\s*=\s*false;\s*\}", body)
        if not preserves_vanilla or not active_only:
            bad.append("the %s patch does not turn the answer false while a command is active" % name)
    # A rope already under way when the command is given: the patch above stops new roping only, so accepting a
    # command must break the animal's ropes and end a handler's rope job aimed at it (visit 1: a digger being roped
    # back to its pen gave up its next command at once, end reason OtherJob).
    cases += 1
    m = re.search(r"public RM_OrderValidationResult TryIssueCommand\(.*?\n\t\t}\n", text, flags=re.S)
    body = m.group(0) if m else ""
    helper = re.search(r"static void ReleaseFromHandlers\(Pawn \w+\)(.*?)\n\t\t}\n", text, flags=re.S)
    hbody = helper.group(1) if helper else ""
    if "ReleaseFromHandlers(" not in body:
        bad.append("TryIssueCommand does not release the animal from a handler on accepting a command")
    if "BreakAllRopes" not in hbody or "JobDriver_RopeToDestination" not in hbody or "EndCurrentJob" not in hbody:
        bad.append("ReleaseFromHandlers does not break the ropes and end a handler's rope job aimed at the animal")
    # The handlers' own route: AnimalPenUtility.NeedsToBeManagedByRope is small enough to be inlined into its callers,
    # where a postfix never runs (visit 1, sc_whole_season: a handler roped the digger between two dig steps of an
    # active command, its next job FollowRoper, the command given up). GetPenAnimalShouldBeTakenTo, the call every
    # handler route makes (the rope work giver, opportunistic roping), answers no pen while the command is active.
    cases += 1
    body = patch_class(text, r"typeof\(AnimalPenUtility\),\s*nameof\(AnimalPenUtility\.GetPenAnimalShouldBeTakenTo\)")
    if body is None:
        bad.append("no Harmony patch of AnimalPenUtility.GetPenAnimalShouldBeTakenTo")
    else:
        preserves_vanilla = re.search(
            r"if\s*\(\s*__result\s*==\s*null\s*\|\|\s*!UtilityCreaturesSettings\.commandsEnabled\s*"
            r"\|\|\s*animal\s*==\s*null\s*\)\s*\{\s*return;\s*\}", body)
        active_only = re.search(
            r"if\s*\(\s*comp\s*!=\s*null\s*&&\s*comp\.HasActiveCommand\s*\)\s*"
            r"\{\s*__result\s*=\s*null;\s*\}", body)
        if not preserves_vanilla or not active_only or "PatchFeature" not in body:
            bad.append("the GetPenAnimalShouldBeTakenTo patch does not answer no pen while a command is active, "
                       "switched by commandsEnabled")
    print("METRICS[command_leaves_pen]: cases_read=%d worst_faults=%d limit=0" % (cases, len(bad)))
    for b in bad:
        print("FAIL:", b, file=sys.stderr)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
