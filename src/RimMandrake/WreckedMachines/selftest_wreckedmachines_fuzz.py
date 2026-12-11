#!/usr/bin/env python3
"""Approach B fuzz of the WreckedMachines kernel (src/RimMandrake/WreckedMachines/Source/Kernel/), no game.

Seeded fuzz with explicit invariants against independent restatements of the rules. Built through winbuild.stage_build
(dotnet.exe is Windows-native), then run.

    python3 src/RimMandrake/WreckedMachines/selftest_wreckedmachines_fuzz.py [--fuzz-scale F] [--fuzz-seed N] [--fuzz-only ladder|place|emanator|scale]

A failing case is printed as `family seed N: message`; --fuzz-seed N replays it.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import winbuild  # noqa: E402

SELFTEST = os.path.join(REPO, "src", "RimMandrake", "WreckedMachines", "Source", *"SelfTest".split("/"))
CSPROJ = os.path.join(SELFTEST, "RimMandrakeWreckedMachines.SelfTest.csproj")


def main(argv):
    stage = "WreckedMachinesFuzzSelfTest"
    with winbuild.exclusive(stage):
        rc, rec = winbuild.stage_build(CSPROJ, stage_name=stage,
                                      extra_dirs=[os.path.join(REPO, "src", "RimMandrake", "WreckedMachines", "Source", "Kernel")])
        if rc:
            print("selftest build FAILED")
            return rc
        dll = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\RimMandrakeWreckedMachines.SelfTest.dll"
        args = [winbuild.dotnet_exe(), dll]
        for i, a in enumerate(argv):
            if a.startswith("--fuzz") and i + 1 < len(argv):
                args += [a, argv[i + 1]]
        return winbuild.run_interop(args, cwd="/mnt/d/Luke/dev", timeout=None)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
