#!/usr/bin/env python3
"""Approach B fuzz of the LeaningScrub kernels (LeaningScrub/Source/Kernel/*.cs), no game.

Seeded fuzz over the production kernels with explicit invariants: the Lean's heading / alignment / scent / fire pick / Shed V
(lean), the smother claim clock and yield (smother), the blaze cluster and stamper dispatch (blaze), scratch / lash / rear / quench clocks and the hoard (forms), the walking stands' march (walk) and the coat rub,
felt store and runway bloom (coat). The project is built through winbuild.stage_build (dotnet.exe is Windows-native), then run.

    python3 src/RimMandrake/LeaningScrub/selftest_leaningscrub_fuzz.py [--fuzz-scale F] [--fuzz-seed N] [--fuzz-only lean|smother|blaze|forms|walk|coat]

A failing case is shrunk and printed as `family seed N: message | actions`; --fuzz-seed N replays it.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import winbuild  # noqa: E402

SELFTEST = os.path.join(REPO, "src", "RimMandrake", "LeaningScrub", "Source", "SelfTest")
CSPROJ = os.path.join(SELFTEST, "RimMandrakeLeaningScrub.SelfTest.csproj")


def main(argv):
    rc, rec = winbuild.stage_build(CSPROJ, stage_name="LeaningScrubFuzzSelfTest",
                                   extra_dirs=[os.path.join(REPO, "src", "RimMandrake", "LeaningScrub", "Source", "Kernel")])
    if rc:
        print("selftest build FAILED")
        return rc
    dll = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\RimMandrakeLeaningScrub.SelfTest.dll"
    args = [winbuild.dotnet_exe(), dll]
    for i, a in enumerate(argv):
        if a.startswith("--fuzz") and i + 1 < len(argv):
            args += [a, argv[i + 1]]
    return winbuild.run_interop(args, cwd="/mnt/d/Luke/dev", timeout=None)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
