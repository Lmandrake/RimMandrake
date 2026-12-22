#!/usr/bin/env python3
"""Scenario test of RIMMASTER_FIX_SOUTH_DRAWS_FRONT_SAID_MANY_TIMES at the pawn caller: the real SouthDrawsFrontPawn.cs
and LargeAnimals.cs against a fake Verse whose DrawPos is vanilla's line (Scenario/Scenarios/). It also holds the census's
Python twin of the plant rule (draw_order_census.plant_reached) to the C#, layer by layer. Built through winbuild.stage_build
(dotnet.exe is Windows-native), then run; exit 0 = every scenario holds.

    python3 src/RimMandrake/SouthDrawsFront/selftest_south_draws_front_scenarios.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCEN = os.path.join(HERE, "Scenario", "Scenarios")
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
sys.path.insert(0, HERE)
import draw_order_census as census  # noqa: E402
import winbuild  # noqa: E402


def main():
    rc, rec = winbuild.stage_build(os.path.join(SCEN, "SouthDrawsFrontScenario.csproj"), stage_name="SouthDrawsFrontScenario",
                                   extra_dirs=[os.path.join(HERE, "Source")])
    if rc:
        print("FAIL: scenario build failed")
        return rc
    dll = winbuild.staged_win(rec, SCEN) + "\\bin\\Release\\net8.0\\SouthDrawsFrontScenario.dll"
    r = winbuild.run_interop_captured([winbuild.dotnet_exe(), dll], stdout=subprocess.PIPE, text=True, cwd="/mnt/d/Luke/dev", timeout=300)
    lines = (r.stdout or "").splitlines()
    print("\n".join(x for x in lines if not x.startswith("TWIN ")))
    twin = [x.split() for x in lines if x.startswith("TWIN ")]
    k = census.kernel_constants()
    off = [t for t in twin if (census.plant_reached(int(t[1]), float(t[2]), "MapMeshOnly", k) is None) != (t[3] == "1")]
    ok = len(twin) == 37 * 4 and not off
    print("%s: the census reads the plant rule as the C# does (%d readings)%s" % ("PASS" if ok else "FAIL", len(twin), " %s" % off[:4] if off else ""))
    return r.returncode or (0 if ok else 1)


if __name__ == "__main__":
    sys.exit(main())
