#!/usr/bin/env python3
# selftest-timeout: 600
"""T_FRONT_ACROSS_WIND_OFFLINE: a scheduled fire front is lit ACROSS Ignition's wind, so it walks abreast (bars
inv_burn_line_fire_clock, fire_catches_and_runs, burn_comes_from_upwind).

Why it exists (blind cycle 1 of Pyrelands 0.3.0, fault PYRELANDS_FIX_FRONT_LINE_READS_IGNITION_BEARING_AS_COMPASS): since 0.3.0
the wind is Ignition's. Ignition's WindSample.BearingDegrees reads 0 = +x (east) and turns counter-clockwise (Vx = cos, Vy = sin,
RM_IgnitionTypes.cs); RM_BurnKernel.FrontLine and AcrossWind read 0 = +z (north) and turn clockwise. PyrelandsFireFront.IgniteLine
handed Ignition's bearing straight to AcrossWind, so the line lay at cos(2b) to the wind: ALONG it at the Pyrelands' prevailing
bearing 0 (and at 90, 180, 270), across it only at 45-degree odd multiples.

What it runs: the shipped statement `float angle = ...;` of IgniteLine, cut verbatim from PyrelandsFireFront.cs, compiled with the
shipped Kernel/RM_BurnKernel.cs and stubs of WindSample (Ignition's convention), Mathf and Rand, then fed a wind at every 5 degrees
of Ignition bearing. The 24-cell FrontLine it gives must lie across the wind: |cos(line, wind)| <= 0.2 (a 24-cell line on the
grid is within ~3 degrees of its bearing). A calm wind is left out (any bearing is lawful there).

    python3 src/RimMandrake/Pyrelands/selftest_pyrelands_front_across_wind.py      exit 0 = PASS, 1 = FAIL
Range: the line's bearing only. Left out: which cells are lawful, whether they take fire, how Ignition spreads it (live scenes).
"""
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
FRONT = os.path.join(HERE, "Source", "PyrelandsFireFront.cs")
KERNEL = os.path.join(HERE, "Source", "Kernel", "RM_BurnKernel.cs")
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>
<LangVersion>latest</LangVersion><Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings></PropertyGroup></Project>"""
HARNESS = """using System;
using System.Globalization;
using RimMandrake.Ignition;
using UnityEngine;
using Verse;
using RimMandrake.Pyrelands;

namespace RimMandrake.Ignition { public struct WindSample { public double BearingDegrees, Vx, Vy, Strength; public bool IsCalm; } }
namespace UnityEngine { public static class Mathf {
    public const float Rad2Deg = 57.29578f; public const float Deg2Rad = 0.0174532924f; public const float PI = 3.14159274f;
    public static float Atan2(float y, float x) => (float)Math.Atan2(y, x);
    public static float Repeat(float t, float length) => t - (float)Math.Floor(t / length) * length; } }
namespace Verse { public static class Rand { public static float Range(float a, float b) => a; } }

public static class FrontAcrossWind
{
    static float Angle(WindSample w)
    {
        %s
        return angle;
    }

    public static int Main()
    {
        int bad = 0; double worst = 0; int worstB = -1;
        for (int b = 0; b < 360; b += 5)
        {
            double rad = b * Math.PI / 180.0;
            var w = new WindSample { BearingDegrees = b, Strength = 1.0, Vx = Math.Cos(rad), Vy = Math.Sin(rad), IsCalm = false };
            RM_BurnKernel.FrontLine(Angle(w), 24, out int[] dx, out int[] dz);
            double lx = dx[dx.Length - 1] - dx[0], lz = dz[dz.Length - 1] - dz[0];
            double c = Math.Abs(lx * w.Vx + lz * w.Vy) / Math.Sqrt(lx * lx + lz * lz);
            if (c > worst) { worst = c; worstB = b; }
            if (c > 0.2) { bad++; if (bad <= 5) Console.WriteLine("FAIL bearing " + b + ": the line (" + lx + "," + lz + ") lies at |cos| "
                + c.ToString("0.00", CultureInfo.InvariantCulture) + " to the wind (" + w.Vx.ToString("0.00", CultureInfo.InvariantCulture) + ","
                + w.Vy.ToString("0.00", CultureInfo.InvariantCulture) + ")"); }
        }
        Console.WriteLine("T_FRONT_ACROSS_WIND_OFFLINE: " + bad + " of 72 bearings off-across, worst |cos| "
            + worst.ToString("0.000", CultureInfo.InvariantCulture) + " at bearing " + worstB + ", limit 0.2");
        Console.WriteLine(bad == 0 ? "PASS: the scheduled front lies across Ignition's wind at every bearing" : "FAIL");
        return bad == 0 ? 0 : 1;
    }
}
"""


def angle_statement(src):
    m = re.search(r"private int IgniteLine\(.*?\n(.*?)RM_BurnKernel\.FrontLine\(angle", src, re.S)
    if not m:
        return None
    s = re.search(r"(float angle\s*=.*?;)", m.group(1), re.S)
    return s.group(1) if s else None


def main():
    stmt = angle_statement(open(FRONT, encoding="utf-8-sig").read())
    if not stmt:
        print("FAIL: IgniteLine's `float angle = ...;` before FrontLine(angle, ...) was not found in PyrelandsFireFront.cs")
        return 1
    root = os.environ.get("WINBUILD_ROOT", "/mnt/d/ClaudeWork/rimmandrake/build")
    stage = os.path.join(root, "pyrelands_front_across_wind")
    if os.path.isdir(stage):
        shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage, exist_ok=True)
    shutil.copy(KERNEL, os.path.join(stage, "RM_BurnKernel.cs"))
    open(os.path.join(stage, "FrontAcrossWind.cs"), "w").write(HARNESS % stmt)
    open(os.path.join(stage, "FrontAcrossWind.csproj"), "w").write(CSPROJ)
    from winbuild import dotnet_exe
    dn = dotnet_exe()
    win = subprocess.run(["wslpath", "-w", stage], capture_output=True, text=True, check=True).stdout.strip()
    b = subprocess.run([dn, "build", win + "\\FrontAcrossWind.csproj", "-c", "Release", "--nologo", "-v", "q"],
                       capture_output=True, text=True, timeout=500)
    if b.returncode:
        print("FAIL: the cut statement did not compile with the kernel: " + (b.stdout[-800:] + b.stderr[-300:]).replace("\n", " "))
        return 1
    r = subprocess.run([dn, win + "\\bin\\Release\\net8.0\\FrontAcrossWind.dll"], capture_output=True, text=True, timeout=500)
    sys.stdout.write(r.stdout)
    if r.returncode not in (0, 1) or "T_FRONT_ACROSS_WIND_OFFLINE" not in r.stdout:
        print("FAIL: the harness did not run (rc %s): %s" % (r.returncode, r.stderr[-400:]))
        return 1
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
