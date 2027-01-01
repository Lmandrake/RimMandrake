#!/usr/bin/env python3
"""Execute JobDriver_PaintGraffiti.MarkStruckFrom and FinishMark's cross-out branch with raider lures off and on.

The method bodies come from production source (JobDriver_PaintGraffiti.cs and Filth_Mark.cs) alongside the real
RM_GraffitiKernel.cs; only engine services are fakes. Requires a .NET SDK on PATH or at ~/.dotnet/dotnet.
"""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Utils"))
from graffiti_src_read import _match, class_bodies, methods, strip_comments

HARNESS = r'''
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.Graffiti;

struct IntVec3
{
    public int x, y, z;
    public IntVec3(int x, int y, int z) { this.x = x; this.y = y; this.z = z; }
    public static IntVec3 operator +(IntVec3 a, IntVec3 b) => new IntVec3(a.x + b.x, a.y + b.y, a.z + b.z);
    public override string ToString() => $"({x}, {y}, {z})";
}
struct Rot4
{
    private readonly int side;
    public Rot4(int side) { this.side = side; }
    public IntVec3 FacingCell => side == 0 ? new IntVec3(0, 0, 1) : new IntVec3(0, 0, 0);
}
class ThingDef { public string defName; }
class Thing { public ThingDef def; public IntVec3 Position; public bool Spawned = true; }
class Pawn { public string LabelShort = "Narda"; }
class Faction {}
class DesignationManager
{
    public int Removed;
    public void TryRemoveDesignation(IntVec3 c, object d) { Removed++; }
}
class Map
{
    public readonly List<Filth_Mark> Marks = new List<Filth_Mark>();
    public readonly DesignationManager designationManager = new DesignationManager();
}
static class IntVec3Ext
{
    public static List<Thing> GetThingList(this IntVec3 c, Map map) =>
        map.Marks.Where(m => m.Position.x == c.x && m.Position.z == c.z).Cast<Thing>().ToList();
}
static class RM_GraffitiSettings { public static bool raiderLuresEnabled = true; }
static class RMGraffitiDefOf
{
    public static readonly ThingDef RM_Graffiti_CrossOut = new ThingDef { defName = "RM_Graffiti_CrossOut" };
    public static readonly object RM_PaintGraffitiHere = new object();
}
static class GraffitiPool
{
    public static float WidthOf(ThingDef d) => d == RMGraffitiDefOf.RM_Graffiti_CrossOut ? 1.3f : 1f;
}
static class RaiderLure
{
    public static bool IsLure(Filth_Mark m) => m != null && m.isLureDef;
}
static class MessageTypeDefOf { public static readonly object NeutralEvent = new object(); }
enum JobCondition { Succeeded, Incompletable }
static class GraffitiSocial
{
    public static readonly List<string> Told = new List<string>();
    public static object WallTargetOf(Filth_Mark m) => m;
    public static void Notify_Answered(Filth_Mark m, Pawn by, bool crossedOut = false, bool chore = false) {}
    public static void Notify_MockeryGone(Filth_Mark m) {}
    public static void Trace(string msg) {}
    public static void Tell(string text, object target, object kind, bool historical = true) { Told.Add(text); }
}
class MapComponent_GraffitiOrders
{
    public static MapComponent_GraffitiOrders For(Map m) => new MapComponent_GraffitiOrders();
    public void Clear(IntVec3 c) {}
}
class Filth_Mark : Thing
{
    public int wallSide;
    public float Width = 1f;
    public bool defaced;
    public bool isLureDef;
    public void CrossOut(Pawn by) { defaced = true; }
    /* SHIPPED_LURE_SHOWN */
    public static int ReadWallSide(IntVec3 cell, Map map) => 0;
    public static List<Filth_Mark> MarksOverlapping(IntVec3 wallCell, int side, float halfW, Map map, Filth_Mark skip)
    {
        var hit = new List<Filth_Mark>();
        foreach (Filth_Mark m in map.Marks)
        {
            if (m == skip || m.wallSide != side) continue;
            IntVec3 mw = m.Position + new Rot4(m.wallSide).FacingCell;
            if (mw.z != wallCell.z) continue;
            if (RM_GraffitiKernel.WallMarksOverlap(mw.x - wallCell.x, m.Width / 2f, halfW)) hit.Add(m);
        }
        return hit;
    }
}
class Driver
{
    public Map Map;
    public Pawn pawn = new Pawn();
    private ThingDef markDef;
    private int paintTotal, paintLeft;
    private Pawn subject;
    private Faction targetFaction;
    private float markFit = 1f;
    public JobCondition? EndedWith;
    private void EndJobWith(JobCondition cond) { EndedWith = cond; }
    public static Filth_Mark MarkStruckFrom(IntVec3 cell, Map Map) { /* SHIPPED_MARK_STRUCK_FROM */ }
    public void RunCrossOutBranch(IntVec3 cell, Filth_Mark struck) { /* SHIPPED_CROSS_OUT_BRANCH */ }
}
class Program
{
    static void Check(bool ok, string detail) { if (!ok) throw new Exception(detail); }
    static void Case(string name, Action test)
    {
        try { test(); Console.WriteLine("PASS " + name); }
        catch (Exception e) { Console.WriteLine("FAIL " + name + ": " + e.Message); failures++; }
    }
    static int failures;
    static Filth_Mark MakeMark(string name, int x, int z, float width, bool isLure, bool defaced = false) =>
        new Filth_Mark { def = new ThingDef { defName = name }, Position = new IntVec3(x, 0, z), Width = width, isLureDef = isLure, defaced = defaced };
    static void Main()
    {
        var orderCell = new IntVec3(10, 0, 5);

        Case("lures_off_nearer_plain_mark_beats_disabled_lure", () => {
            RM_GraffitiSettings.raiderLuresEnabled = false;
            var map = new Map();
            var lure = MakeMark("RM_Graffiti_RaiderLure", 11, 5, 1.5f, isLure: true);
            var plain = MakeMark("RM_Graffiti_Tag_A", 10, 5, 1.25f, isLure: false);
            map.Marks.Add(lure);
            map.Marks.Add(plain);
            Filth_Mark struck = Driver.MarkStruckFrom(orderCell, map);
            Check(struck == plain, $"lures off: struck {struck?.def.defName}@{struck?.Position}, want plain mark at {orderCell}");
        });

        Case("lures_off_crossout_beside_disabled_lure_says_plain_mark", () => {
            RM_GraffitiSettings.raiderLuresEnabled = false;
            GraffitiSocial.Told.Clear();
            var map = new Map();
            var lure = MakeMark("RM_Graffiti_RaiderLure", 11, 5, 1.5f, isLure: true);
            map.Marks.Add(lure);
            Filth_Mark struck = Driver.MarkStruckFrom(orderCell, map);
            Check(struck == lure, "lure beside order was not struck");
            var drv = new Driver { Map = map };
            drv.RunCrossOutBranch(orderCell, struck);
            Check(GraffitiSocial.Told.Count == 1, $"expected 1 message, got {GraffitiSocial.Told.Count}");
            string msg = GraffitiSocial.Told[0];
            Check(!msg.Contains("still draws") && msg.Contains("beside the order"),
                $"lures off: cross-out message claimed disabled lure still draws: {msg}");
        });

        Case("lures_on_lure_beats_plain_mark_and_warns_still_draws", () => {
            RM_GraffitiSettings.raiderLuresEnabled = true;
            GraffitiSocial.Told.Clear();
            var map = new Map();
            var lure = MakeMark("RM_Graffiti_RaiderLure", 11, 5, 1.5f, isLure: true);
            var plain = MakeMark("RM_Graffiti_Tag_A", 10, 5, 1.25f, isLure: false);
            map.Marks.Add(lure);
            map.Marks.Add(plain);
            Filth_Mark struck = Driver.MarkStruckFrom(orderCell, map);
            Check(struck == lure, $"lures on: struck {struck?.def.defName}, want lure");
            var drv = new Driver { Map = map };
            drv.RunCrossOutBranch(orderCell, struck);
            Check(GraffitiSocial.Told.Count == 1 && GraffitiSocial.Told[0].Contains("still draws"),
                $"lures on: expected still-draws warning, got: {string.Join(" | ", GraffitiSocial.Told)}");
        });

        Case("lures_on_uncrossed_plain_mark_beats_crossed_lure", () => {
            RM_GraffitiSettings.raiderLuresEnabled = true;
            var map = new Map();
            var lure = MakeMark("RM_Graffiti_RaiderLure", 11, 5, 1.5f, isLure: true, defaced: true);
            var plain = MakeMark("RM_Graffiti_Tag_A", 10, 5, 1.25f, isLure: false, defaced: false);
            map.Marks.Add(lure);
            map.Marks.Add(plain);
            Filth_Mark struck = Driver.MarkStruckFrom(orderCell, map);
            Check(struck == plain, $"crossed lure beat uncrossed plain mark: struck {struck?.def.defName}");
        });

        Environment.ExitCode = failures == 0 ? 0 : 1;
    }
}
'''


def extract_crossout_branch(finish_body):
    m = re.search(r"\bif\s*\(\s*RM_GraffitiKernel\.CrossOutOrderActs\s*\(", finish_body)
    if not m:
        return None
    cond_end = _match(finish_body, m.end() - 1, "(", ")")
    if cond_end < 0:
        return None
    brace = finish_body.find("{", cond_end)
    if brace < 0:
        return None
    end = _match(finish_body, brace, "{", "}")
    return finish_body[brace + 1:end] if end > 0 else None


def extract_lure_shown(filth_text):
    m = re.search(r"internal\s+bool\s+LureShown\s*=>[^;]+;", filth_text)
    return m.group(0) if m else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE / "Source/JobDriver_PaintGraffiti.cs")
    parser.add_argument("--filth", type=Path, default=HERE / "Source/Filth_Mark.cs")
    args = parser.parse_args()
    job_text = strip_comments(args.source.read_text(encoding="utf-8-sig"))
    filth_text = strip_comments(args.filth.read_text(encoding="utf-8-sig"))
    classes = class_bodies(job_text)
    bodies = [body for name, _, body in classes if name == "JobDriver_PaintGraffiti"]
    if len(bodies) != 1:
        raise SystemExit("UNMEASURED: expected one JobDriver_PaintGraffiti class")
    struck = methods(bodies[0], "MarkStruckFrom")
    finish = methods(bodies[0], "FinishMark")
    if len(struck) != 1 or len(finish) != 1:
        raise SystemExit("UNMEASURED: expected one MarkStruckFrom and one FinishMark")
    branch = extract_crossout_branch(finish[0][1])
    lure_shown = extract_lure_shown(filth_text)
    if not branch or not lure_shown:
        raise SystemExit("UNMEASURED: could not extract CrossOutOrderActs branch or Filth_Mark.LureShown")
    dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet/dotnet")
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
               DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")
    sdk = subprocess.check_output([dotnet, "--version"], text=True, env=env).strip()
    with tempfile.TemporaryDirectory(prefix="graffiti-crossout-") as temporary:
        build = Path(temporary)
        prog = (HARNESS
                .replace("/* SHIPPED_LURE_SHOWN */", lure_shown)
                .replace("/* SHIPPED_MARK_STRUCK_FROM */", struck[0][1])
                .replace("/* SHIPPED_CROSS_OUT_BRANCH */", branch))
        (build / "Program.cs").write_text(prog, encoding="utf-8")
        for name in ("Kernel/RM_GraffitiKernel.cs", "GraffitiForm.cs", "GraffitiCategory.cs"):
            shutil.copyfile(HERE / "Source" / name, build / Path(name).name)
        (build / "NuGet.Config").write_text("<configuration><packageSources><clear /></packageSources></configuration>", encoding="utf-8")
        (build / "Test.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            f'<TargetFramework>net{sdk.split(".")[0]}.0</TargetFramework>'
            '<Nullable>disable</Nullable><WarningLevel>0</WarningLevel>'
            '</PropertyGroup></Project>', encoding="utf-8")
        return subprocess.run([dotnet, "run", "--project", str(build / "Test.csproj"), "--verbosity", "quiet"], env=env).returncode


if __name__ == "__main__":
    sys.exit(main())
