#!/usr/bin/env python3
"""Execute the affected game-side decisions against small stand-ins."""
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


def method(text, signature):
    start = text.index(signature)
    indent = text[text.rindex("\n", 0, start) + 1:start]
    end = text.index("\n" + indent + "}", start)
    return text[start:end + len(indent) + 2]


def fixture():
    switch = source("GimmeSomeSlack/Source/SwitchLightDraw.cs")
    mirror = source("SolarMirrors/Source/RM_MapComponent_MirrorLight.cs")
    wall = source("Graffiti/Source/WallPlane.cs")
    hull = source("RustCathedral/Source/Hum/RM_HullBolts.cs")
    portrait = method(wall, "internal static Texture2D PaintedPortrait(")
    lookup = portrait[portrait.index("if (pawn == null)"):portrait.index("Texture2D made = null;")]
    write = next(line for line in portrait.splitlines() if re.search(r"\]\s*=\s*made;", line))
    cache = next(line for line in wall.splitlines() if " Portraits = " in line)
    tick = method(hull, "public override void CompTickRare()")
    back = tick[tick.index("IntVec3 back = "):tick.index("Job job = JobMaker.MakeJob(JobDefOf.Goto, back);")]
    nearest_signature = ("internal static IntVec3 NearestHullCell(" if "Pawn walker)" in hull
                         else "public static IntVec3 NearestHullCell(")
    nearest = method(hull, nearest_signature)
    return '''
using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;

int failures = 0;
void Check(bool ok, string name)
{
    Console.WriteLine((ok ? "PASS " : "FAIL ") + name);
    if (!ok) failures++;
}
var sw = new Building_PowerSwitch();
Check(SwitchFixture.LampOf(sw, true, out _, out bool powered) == SwitchLamp.Red && powered,
      "open switch reads the fifth cardinal cell");
Check(SwitchFixture.LampOf(sw, false, out _, out powered) == SwitchLamp.Dark && powered,
      "disabling the switch lamp preserves the power read");
Check(MirrorFixture.Enabled(), "room heat alone enables the mirror light pass");
var one = new Pawn();
var two = new Pawn();
Check(!ReferenceEquals(PortraitFixture.Paint(one, 2), PortraitFixture.Paint(two, 2)),
      "distinct pawns with the same ID paint distinct portraits");
Check(ReferenceEquals(PortraitFixture.Paint(one, 2), PortraitFixture.Paint(one, 2)),
      "the same pawn and pigment reuse the portrait");
Check(HullFixture.ReturnCell(new Pawn()).X == 3,
      "an unreachable nearest hull cell does not hide a reachable one");
return failures == 0 ? 0 : 1;

enum SwitchLamp { Dark, Red, Green }
static class SwitchLight
{
    public static bool AnySidePowered(bool own, bool[] sides) => own || Array.Exists(sides, on => on);
    public static SwitchLamp Of(bool on, bool closed, bool live) =>
        !on || !live ? SwitchLamp.Dark : closed ? SwitchLamp.Green : SwitchLamp.Red;
}
class Building_PowerSwitch
{
    public Map Map = new();
    public bool TransmitsPowerNow => false;
    public PowerComp PowerComp => null;
}
class PowerComp { public PowerNet PowerNet => null; }
class PowerNet { }
class Map
{
    public Map powerNetGrid => this;
    public PowerNet TransmittedPowerNetAt(IntVec3 c) => c.X == 5 ? new PowerNet() : null;
}
record struct IntVec3(int X)
{
    public static IntVec3 Invalid => new(-1);
    public bool IsValid => X >= 0;
    public bool InBounds(Map m) => true;
    public static IntVec3 operator -(IntVec3 a, IntVec3 b) => new(a.X - b.X);
    public int LengthHorizontalSquared => X * X;
}
static class GenAdj
{
    public static IEnumerable<IntVec3> CellsAdjacentCardinal(Building_PowerSwitch sw)
    {
        for (int i = 1; i <= 6; i++) yield return new IntVec3(i);
    }
}
static class SwitchFixture
{
    static bool Live(PowerNet net) => net != null;
''' + method(switch, "internal static SwitchLamp LampOf(") + '''
}
static class RM_SolarMirrorsSettings
{
    public const bool shadeEffect = false, glowEffect = false, blindingDefence = false, solarFurnace = false;
    public static bool roomHeat = true;
    public const int beamRender = 0;
}
static class MirrorFixture
{
    public static bool Enabled()
    {
''' + re.search(r"bool anyEffect = [^;]+;", mirror)[0] + '''
        return anyEffect;
    }
}
class Pawn
{
    public int thingIDNumber => 123;
    public Map Map => new();
    public IntVec3 Position => new(0);
    public bool CanReach(IntVec3 c, PathEndMode mode, Danger danger) => c.X == 3;
}
class Texture2D { }
static class PortraitFixture
{
''' + cache + '''
    public static Texture2D Paint(Pawn pawn, int pigment)
    {
''' + lookup + '''
        var made = new Texture2D();
''' + write + '''
        return made;
    }
}
enum PathEndMode { OnCell }
enum Danger { Deadly }
static class HullFixture
{
    static List<IntVec3> HullCells(Map map) => new() { new(1), new(3) };
''' + nearest + '''
    public static IntVec3 ReturnCell(Pawn p)
    {
''' + back.replace("RM_HullBolts.", "") + '''
            return back;
        }
        return IntVec3.Invalid;
    }
}
'''


def main():
    with tempfile.TemporaryDirectory(prefix="asset-static-followups-") as tmp:
        folder = Path(tmp)
        project = folder / "Checks.csproj"
        project.write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
                           '<TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>', encoding="utf-8")
        (folder / "Program.cs").write_text(fixture(), encoding="utf-8")
        return subprocess.run(["dotnet", "run", "--project", str(project), "-c", "Release"], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
