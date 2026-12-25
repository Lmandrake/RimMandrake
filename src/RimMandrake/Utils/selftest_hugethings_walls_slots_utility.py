#!/usr/bin/env python3
"""Offline regression tests of production WallsSlotsUtility.cs against a minimal engine stand-in; no game or bridge."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import winbuild  # noqa: E402


def main():
    relative = "src/RimMandrake/HugeThings/Source/SelfTest/WallsSlotsUtility"
    project = os.path.join(winbuild.ROOT, relative, "WallsSlotsUtility.csproj")
    with winbuild.exclusive("HugeThingsWallsSlotsUtilitySelfTest"):
        rc, record = winbuild.stage_build(project, stage_name="HugeThingsWallsSlotsUtilitySelfTest")
        if rc:
            return rc
        dll = winbuild.staged_win(record, os.path.dirname(project)) + "\\bin\\Release\\net8.0\\WallsSlotsUtility.dll"
        return winbuild.run_interop([winbuild.dotnet_exe(), dll], cwd=record["stage"], timeout=None)


if __name__ == "__main__":
    sys.exit(main())
