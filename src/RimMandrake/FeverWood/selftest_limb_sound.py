#!/usr/bin/env python3
"""A tentacle limb that goes back under the pool is heard there; one that is cut through is not.

    python3 src/RimMandrake/FeverWood/selftest_limb_sound.py

Source/RM_CompTentacleLimb.cs is compiled whole against stand-ins of the game's types (Source/SelfTestLimbSound) and run with no
game. Exit 0 all pass; 1 a fault; 2 no dotnet here.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "Source")
NAME = "RimMandrakeFeverWood.LimbSound.SelfTest"


def main():
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")
    if not os.path.isfile(dotnet):
        print("UNMEASURED: no dotnet on this machine")
        return 2
    # WSL has no ICU package, and its runtime can be newer than the net8.0 of the project
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_ROLL_FORWARD="Major")
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "Source")
        shutil.copytree(SOURCE, work, ignore=shutil.ignore_patterns("bin", "obj"))
        out = os.path.join(tmp, "out")
        b = subprocess.run([dotnet, "build", os.path.join(work, "SelfTestLimbSound", NAME + ".csproj"), "-o", out, "--nologo",
                            "-v", "quiet", "-nodeReuse:false", "--disable-build-servers"], capture_output=True, text=True, env=env)
        if b.returncode:
            print("FAIL the limb does not compile\n" + b.stdout + b.stderr)
            return 1
        r = subprocess.run([dotnet, os.path.join(out, NAME + ".dll")], capture_output=True, text=True, env=env)
        print((r.stdout + r.stderr).strip())
        return 0 if r.returncode == 0 and "PASS " in r.stdout else 1


if __name__ == "__main__":
    sys.exit(main())
