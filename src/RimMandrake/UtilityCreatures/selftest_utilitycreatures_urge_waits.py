#!/usr/bin/env python3
"""T_NATURE_URGE_WAITS (bar feller_nature): a utility creature's urge to act on its own nature is kept until it can act.

Danger guarded (judge look LOOK-UtilityCreatures-live_game-1-70c4e4, walk_nature on ArchBig): a loose feller staged two
cells from eight trees felled none in two game days. CompUtilityCreature.TryEvaluateNature rolled only while the animal
was awake, and a roll that found no tree within the 14-cell search radius at that instant was thrown away, so a feller
that wandered away from the trees almost never acted, against the kernel's own promise (P >= 1 act in two days 99.67%).

Two parts:
  1. wiring: TryEvaluateNature drives RM_NatureKernel.StepUrge / ResolveUrge (never ShouldActThisRareTick directly),
     does not drop the roll while the animal sleeps, and the urge is saved with the animal;
  2. the shipped kernel over 2,000 two-day windows per case (Source/SelfTest/NatureUrgeChecks.cs, suite "urge"):
     trees in reach a third of the time -> >= 1 act in >= 97% of windows; a sixth -> >= 90%; always -> the C_RATE
     rate and share; never -> no act and bounded looks; switch off -> no urge.

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_urge_waits.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import winbuild  # noqa: E402

SELFTEST = os.path.join(HERE, "Source", "SelfTest")
CSPROJ = os.path.join(SELFTEST, "RimMandrakeUtilityCreatures.SelfTest.csproj")
KERNEL = os.path.join(HERE, "Source", "Kernel")
FLOWWORKS_SRC = os.path.join(REPO, "src", "RimMandrake", "FlowWorks", "Source")
COMP = os.path.join(HERE, "Source", "RM_CompUtilityCreature.cs")


def _method_body(src, signature):
    """-> the text of the method that starts at `signature` (brace-matched), or ''."""
    i = src.find(signature)
    if i < 0:
        return ""
    j = src.find("{", i)
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    return ""


def urge_wiring():
    """-> a list of faults in how the comp keeps the urge to act."""
    src = open(COMP, encoding="utf-8").read()
    body = _method_body(src, "public RM_NatureDecision TryEvaluateNature(")
    bad = []
    if not body:
        return ["CompUtilityCreature.TryEvaluateNature not found"]
    step = body.find("RM_NatureKernel.StepUrge(")
    if step < 0:
        bad.append("TryEvaluateNature does not keep the urge (no RM_NatureKernel.StepUrge): a roll that finds no target "
                   "in reach, or falls while the animal sleeps, is lost")
    if "RM_NatureKernel.ResolveUrge(" not in body:
        bad.append("TryEvaluateNature never resolves the urge after a look (RM_NatureKernel.ResolveUrge)")
    if "ShouldActThisRareTick(" in body:
        bad.append("TryEvaluateNature still rolls with ShouldActThisRareTick directly, outside the kept urge")
    if step >= 0 and re.search(r"!\s*p\.Awake\(\)", body[:step]):
        bad.append("TryEvaluateNature returns on a sleeping animal before the urge is rolled (the roll is lost asleep)")
    expose = _method_body(src, "public override void PostExposeData(")
    if "rmUtilityNatureUrge" not in expose:
        bad.append("the standing urge is not saved with the animal (PostExposeData has no rmUtilityNatureUrge)")
    return bad


def main():
    bad = urge_wiring()
    for line in bad:
        print("FAIL: " + line, file=sys.stderr)
    if bad:
        return 1
    rc, rec = winbuild.stage_build(
        CSPROJ,
        stage_name="UtilityCreaturesSelfTest",
        extra_dirs=[KERNEL, FLOWWORKS_SRC],
    )
    if rc:
        print("FAIL: UtilityCreatures SelfTest build failed", file=sys.stderr)
        return rc
    dll = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\RimMandrakeUtilityCreatures.SelfTest.dll"
    return winbuild.run_interop([winbuild.dotnet_exe(), dll, "--only", "urge"], cwd=REPO, timeout=180)


if __name__ == "__main__":
    sys.exit(main())
