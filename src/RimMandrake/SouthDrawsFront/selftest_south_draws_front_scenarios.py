#!/usr/bin/env python3
"""Scenario test of South Draws Front: every source file of the mod but the Harmony half, against a fake Verse (Scenario/Scenarios/).
It puts every kind of thing against every kind (owner, 2026-12-31: "ALL objects in the game, that south means above always"), and it
holds the census's Python twins (draw_order_census.judge_one, plant_reached) to the C#, layer by layer. Built through
winbuild.stage_build (dotnet.exe is Windows-native), then run; exit 0 = every scenario holds.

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
    print("\n".join(x for x in lines if not x.startswith(("TWIN ", "KIND "))))
    twin = [x.split() for x in lines if x.startswith("TWIN ")]
    k = census.kernel_constants()
    off = [t for t in twin if (census.plant_reached(int(t[1]), float(t[2]), k) is None) != (t[3] == "1")]
    ok = len(twin) == 37 * 4 and not off
    print("%s: the census reads the plant rule as the C# does (%d readings)%s" % ("PASS" if ok else "FAIL", len(twin), " %s" % off[:4] if off else ""))
    kinds = [x.split() for x in lines if x.startswith("KIND ")]
    row = {"defName": "x", "package": "ludeon.x", "drawer": "MapMeshOnly", "size": [1, 1], "picture": [1, 1], "cells": 1.0}
    off = [t for t in kinds if (census.judge_one(dict(row, category=t[1], layer=t[2], nodes=[] if t[3] == "-" else [t[3]]), k)[0] == "ordered") != (t[4] == "1")]
    same = len(kinds) == 10 * 40 * 4 and not off
    print("%s: the census leaves out the kinds that the C# leaves out (%d readings)%s" % ("PASS" if same else "FAIL", len(kinds), " %s" % off[:4] if off else ""))
    return r.returncode or (0 if ok and same else 1)


if __name__ == "__main__":
    sys.exit(main())
