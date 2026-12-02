#!/usr/bin/env python3
"""Wrapper for the C# selftest of mandrake.rm.aftermath
(PLOT_MECHANISM_MODS_WAVE_1: src/RimMandrake/Aftermath/Source/).

Same shape as selftest_property_fabric.py. Covers this item's own verify
bar: BattleOutcomeClassifier.Classify's four synthetic classifications, and
AftermathRuleEligibility.IsEligible confirming which RM_AftermathRuleDefs
become eligible off each outcome. See
Aftermath/Source/SelfTest/Program.cs's own header for exactly what is and
is not covered and why (the rule RUNNER's own dispatch needs a live Game;
the classification/eligibility math it calls does not).

dotnet is WINDOWS-NATIVE and cannot take a /mnt/d path, so this script finds
dotnet.exe and converts the repo-relative project path to a D-drive-style
path before invoking it.

    python3 selftest_aftermath.py
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# Utils -> RimMandrake -> src -> repo root.
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CSPROJ = os.path.join(
    REPO, "src", "RimMandrake", "Aftermath", "Source", "SelfTest",
    "RimMandrakeAftermath.SelfTest.csproj",
)

def _find_dotnet():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import winbuild
    try:
        return winbuild.dotnet_exe()
    except SystemExit:
        if os.environ.get("WINBUILD_DOTNET", "").strip():
            raise
        return None


def main():
    if not os.path.isfile(CSPROJ):
        sys.exit("RimMandrakeAftermath.SelfTest.csproj not found at %s — the SelfTest "
                  "project moved or was never built" % CSPROJ)

    dotnet = _find_dotnet()
    if dotnet is None:
        sys.exit(
            "dotnet.exe not found (set WINBUILD_DOTNET=/mnt/c/.../dotnet.exe) — this selftest needs the "
            "Windows-side .NET SDK (see CLAUDE.md's C# build "
            "toolchain note); UNMEASURED, not a pass or a fail")

    # dotnet.exe cannot build from a \\wsl.localhost path (MSB3030 on ext4 clones): stage on D: first.
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import winbuild
    rc, rec = winbuild.stage_build(CSPROJ, stage_name="SelfTest_aftermath")
    if rc:
        print("selftest build FAILED")
        sys.exit(rc)
    cmd = [dotnet, "run", "--project", winbuild.staged_win(rec, CSPROJ), "-c", "Release", "--no-build"]
    result = winbuild.run_interop_captured(cmd, capture_output=True, text=True)
    print(result.stdout, end="")
    if result.stderr.strip():
        print(result.stderr, end="", file=sys.stderr)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
