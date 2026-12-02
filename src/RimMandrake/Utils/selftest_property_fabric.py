#!/usr/bin/env python3
"""Wrapper for the C# selftest of the RM_Property fabric
(PROPERTY_FABRIC_BUILD_1: src/RimMandrake/RimProperty/Source/).

`selftest_*.py` is the established convention for fast, offline, pre-commit
tests (see selftest_validate_patch.py for the canonical example and why the
convention exists). The pieces this covers - ClaimDecay's pure decay math,
ClaimantRef's equality contract, and ClaimEngine's own private
strength/specificity/recency claim-resolution order - are C#, not Python.
The actual test lives in a small standalone net472 console app -
RimProperty/Source/SelfTest/ (see that project's own .csproj/Program.cs
headers for exactly what compiles the REAL production source in directly
vs. what had to be extracted, and why PropertyEngine/ClaimEngine.
ResolveClaim's own PUBLIC surface has nothing left to test offline - every
entry point no-ops with no live Game). This script is just the one-line,
`python3 selftest_property_fabric.py`-shaped door into it, so it slots into
the same "loop over every selftest_*.py" habit as everything else here.

dotnet is WINDOWS-NATIVE and cannot take a /mnt/d path, so this script
finds dotnet.exe and converts the repo-relative project path to a
D-drive-style path before invoking it.

    python3 selftest_property_fabric.py
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from selftest_winstage import windows_project_path  # noqa: E402
import winbuild  # noqa: E402
from winbuild import run_interop_captured  # noqa: E402  (WSL lost-launch retry)

# Utils -> RimMandrake -> src -> repo root.
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CSPROJ = os.path.join(
    REPO, "src", "RimMandrake", "RimProperty", "Source", "SelfTest",
    "RimMandrakeProperty.SelfTest.csproj",
)


def _find_dotnet():
    try:
        return winbuild.dotnet_exe()
    except SystemExit:
        if os.environ.get("WINBUILD_DOTNET", "").strip():
            raise
        return None


def main():
    if not os.path.isfile(CSPROJ):
        sys.exit("RimMandrakeProperty.SelfTest.csproj not found at %s — the SelfTest "
                  "project moved or was never built" % CSPROJ)

    dotnet = _find_dotnet()
    if dotnet is None:
        sys.exit(
            "dotnet.exe not found (set WINBUILD_DOTNET=/mnt/c/.../dotnet.exe) — this selftest needs the "
            "Windows-side .NET SDK (see CLAUDE.md's C# build "
            "toolchain note); UNMEASURED, not a pass or a fail")

    win_csproj = windows_project_path(CSPROJ, whole_src=False)
    cmd = [dotnet, "run", "--project", win_csproj, "-c", "Release"]
    result = run_interop_captured(cmd, capture_output=True, text=True)
    print(result.stdout, end="")
    if result.stderr.strip():
        print(result.stderr, end="", file=sys.stderr)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
