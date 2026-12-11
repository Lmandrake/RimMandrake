#!/usr/bin/env python3
"""selftest_utilitycreatures_dig_stands_beside.py -- T_DIG_STANDS_BESIDE.

The danger: an animal that digs the square under its own feet ends in a pit deeper than it climbs. Found live in the
Test Pilot sitting of 2026-12-10 (ArchSmall, sc_command_yard, run 11): the digger stood on the square of a one-square
order, dug it to depth 6 and stayed in it; every later command read AreaUnreachable, a handler read "No path", and the
animal's own food job ended ErroredPather. The cause: the dig job walks to its square with PathEndMode.Touch, which is
met ON the square, and the command giver picks the nearest square first, which is the animal's own.

What this reads, in the shipped source:
  1. JobDriver_RM_DigPitAnimal has a step-off toil between its walk and its dig, and that toil asks
     RM_UtilityJobHelper.TryFindStandBeside for the square.
  2. TryFindStandBeside decides with the kernel rule RM_StandBesideRule.Pick (its cases are in T_ORDER_KERNEL).

Exit 0 = both hold. Exit 1 = a fault, named.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVERS = os.path.join(HERE, "Source", "RM_JobDrivers.cs")
KERNEL = os.path.join(HERE, "Source", "Kernel", "RM_OrderKernel.cs")


def _body(text, start_pat):
    """The brace-balanced body that follows the first match of start_pat, or None."""
    m = re.search(start_pat, text)
    if not m:
        return None
    i = text.find("{", m.end())
    if i < 0:
        return None
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
    return None


def faults():
    out = []
    try:
        with open(DRIVERS, encoding="utf-8") as fh:
            drivers = re.sub(r"/\*.*?\*/|//[^\n]*", "", fh.read(), flags=re.S)
        with open(KERNEL, encoding="utf-8") as fh:
            kernel = fh.read()
    except OSError as e:
        return ["could not read the source: %s" % e], 0
    cases = 0

    cases += 1
    dig = _body(drivers, r"class\s+JobDriver_RM_DigPitAnimal\b")
    if dig is None:
        out.append("JobDriver_RM_DigPitAnimal not found in RM_JobDrivers.cs")
    else:
        walk = dig.find("Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.Touch)")
        step = dig.find('MakeToil("RM_DigPitAnimal_StepOff")')
        work = dig.find('MakeToil("RM_DigPitAnimal_Dig")')
        if walk < 0 or work < 0:
            out.append("the dig driver's walk or dig toil was not found (walk %d, dig %d)" % (walk, work))
        elif step < 0:
            out.append("the dig driver has no step-off toil: an animal that stands on its square digs under its feet")
        elif not walk < step < work:
            out.append("the step-off toil is not between the walk and the dig (walk %d, step-off %d, dig %d)"
                       % (walk, step, work))
        elif "TryFindStandBeside(" not in dig[step:work]:
            out.append("the step-off toil does not ask TryFindStandBeside for the square to stand on")
        elif "TargetLocA" not in dig[step:work] or "pawn.Position" not in dig[step:work]:
            out.append("the step-off toil does not compare the animal's square with the square to dig")

        else:
            step_var = re.search(r'\bToil\s+(\w+)\s*=\s*ToilMaker\.MakeToil\("RM_DigPitAnimal_StepOff"\)', dig)
            work_var = re.search(r'\bToil\s+(\w+)\s*=\s*ToilMaker\.MakeToil\("RM_DigPitAnimal_Dig"\)', dig)
            if (
                not re.search(r"\byield\s+return\s+$", dig[:walk])
                or not step_var
                or not re.search(r"\byield\s+return\s+" + re.escape(step_var[1]) + r"\s*;", dig[step:work])
                or not work_var
                or not re.search(r"\byield\s+return\s+" + re.escape(work_var[1]) + r"\s*;", dig[work:])
            ):
                out.append("the driver must yield the walk, step-off, and dig in order")

    cases += 1
    helper = _body(drivers, r"bool\s+TryFindStandBeside\s*\(")
    if helper is None:
        out.append("RM_UtilityJobHelper.TryFindStandBeside not found in RM_JobDrivers.cs")
    else:
        if "RM_StandBesideRule.Pick(" not in helper:
            out.append("TryFindStandBeside does not decide with the kernel rule RM_StandBesideRule.Pick")
        if "ExcavatedDepthAt(" not in helper:
            out.append("TryFindStandBeside does not read the pit depth of the squares beside the animal")
        if "CanReach(" not in helper or "Standable(" not in helper:
            out.append("TryFindStandBeside does not ask that the animal can stand on and reach the square")
    if not re.search(r"static\s+class\s+RM_StandBesideRule\b", kernel):
        out.append("the kernel has no RM_StandBesideRule")
    return out, cases


def main():
    found, cases = faults()
    for f in found:
        print("FAULT: %s" % f)
    print("METRICS[dig_stands_beside]: cases_read=%d worst_faults=%d limit=0" % (cases, len(found)))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
