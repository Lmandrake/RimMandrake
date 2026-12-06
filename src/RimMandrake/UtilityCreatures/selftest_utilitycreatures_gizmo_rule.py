#!/usr/bin/env python3
"""T_GIZMO_RULE: compiles and runs the shipped C# gizmo rule kernel (Source/Kernel/RM_GizmoRuleKernel.cs)
over the full Cartesian space of species role, faction, dead/alive, Obedience, species trainable,
Odyssey Dig (R_NO_VANILLA_DIG), and Mod Settings commandsEnabled.

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_gizmo_rule.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import winbuild  # noqa: E402

SELFTEST = os.path.join(HERE, "Source", "SelfTest")
CSPROJ = os.path.join(SELFTEST, "RimMandrakeUtilityCreatures.SelfTest.csproj")
KERNEL = os.path.join(HERE, "Source", "Kernel")
FLOWWORKS_SRC = os.path.join(REPO, "src", "RimMandrake", "FlowWorks", "Source")


def main():
    rc, rec = winbuild.stage_build(
        CSPROJ,
        stage_name="UtilityCreaturesSelfTest",
        extra_dirs=[KERNEL, FLOWWORKS_SRC],
    )
    if rc:
        print("FAIL: UtilityCreatures SelfTest build failed", file=sys.stderr)
        return rc
    dll = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\RimMandrakeUtilityCreatures.SelfTest.dll"
    return winbuild.run_interop([winbuild.dotnet_exe(), dll, "--only", "gizmo"], cwd=REPO, timeout=180)


if __name__ == "__main__":
    sys.exit(main())
