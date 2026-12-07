#!/usr/bin/env python3
"""T_NATURE_KERNEL / C_NATURE_KERNEL: compiles and runs the shipped C# nature target picker
(Source/Kernel/RM_NatureKernel.cs) linked directly with FlowWorks' RM_DigDepthMath.cs.

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_nature_kernel.py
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


def refill_wiring():
    """-> a list of faults: the animal's refill job must ask RM_NatureKernel.RefillRaisesLevel with the pit's credit
    before FlowWorks' FillIn, and end without filling when it says no (R_REFILL_A_LEVEL: one chunk is half a level)."""
    src = open(os.path.join(HERE, "Source", "RM_JobDrivers.cs"), encoding="utf-8").read()
    i = src.find("class JobDriver_RM_RefillPitAnimal")
    body = src[i:src.find("class JobDriver_RM_PlantSaplingAnimal")] if i >= 0 else ""
    bad = []
    ask, fill = body.find("RM_NatureKernel.RefillRaisesLevel("), body.find("ex.FillIn(")
    if ask < 0:
        bad.append("JobDriver_RM_RefillPitAnimal never asks RM_NatureKernel.RefillRaisesLevel")
    elif fill < 0 or ask > fill:
        bad.append("JobDriver_RM_RefillPitAnimal fills before it asks RefillRaisesLevel")
    if "gained = RM_GroundClassMath.CreditPerNotch" in body:
        bad.append("JobDriver_RM_RefillPitAnimal pays a full notch for material that pays nothing")
    return bad


def pit_finish_wiring():
    """The finish toil must honor home-area changes made after target selection."""
    path = os.path.join(HERE, "Source", "RM_JobDrivers.cs")
    with open(path, encoding="utf-8") as source:
        code = source.read()
    finish = code.partition('ToilMaker.MakeToil("RM_DigPitAnimal_Finish")')[2]
    before_cut, cut, _ = finish.partition("ex.DeepenWithin(c, colonistCap)")
    guard = (
        r"if\s*\(!IsCommand\s*&&\s*Map\.areaManager\?\.Home\?\[c\]\s*==\s*true\)"
        r"\s*\{\s*EndJobWith\(JobCondition\.Incompletable\);\s*return;\s*\}"
    )
    if not cut or not re.search(guard, before_cut):
        return ["An autonomous pit can still deepen after its cell joins the home area during work"]
    return []


def main():
    bad = pit_finish_wiring() + refill_wiring()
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
    return winbuild.run_interop([winbuild.dotnet_exe(), dll, "--only", "nature"], cwd=REPO, timeout=180)


if __name__ == "__main__":
    sys.exit(main())
