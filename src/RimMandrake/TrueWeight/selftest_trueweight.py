#!/usr/bin/env python3
"""selftest_trueweight.py - the laws of mass, strength, wagons and room, tried on the tables of HanSolo with the production kernel; no game.

    python3 src/RimMandrake/TrueWeight/selftest_trueweight.py

Builds Source/SelfTest with winbuild (dotnet.exe is a Windows program) and runs it on this mod folder. Exit 1 on a fault.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import winbuild  # noqa: E402
ST = os.path.join(HERE, "Source", "SelfTest")


def main():
    extra = [os.path.join(HERE, d) for d in ("Source/Kernel", "Defs", "tests")]
    rc, rec = winbuild.stage_build(os.path.join(ST, "TrueWeight.SelfTest.csproj"), stage_name="TrueWeightSelfTest", extra_dirs=extra)
    if rc:
        print("selftest build FAILED")
        return rc
    st = winbuild.staged_win(rec, ST)
    mod = winbuild.staged_win(rec, os.path.join(HERE, "Defs")).rsplit("\\", 1)[0]
    return winbuild.run_interop([winbuild.dotnet_exe(), st + "\\bin\\Release\\net8.0\\TrueWeight.SelfTest.dll", mod], cwd="/mnt/c", timeout=None)


if __name__ == "__main__":
    sys.exit(main())
