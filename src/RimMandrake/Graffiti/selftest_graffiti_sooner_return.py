#!/usr/bin/env python3
"""Execute RaiderPressure.Refresh with an old claim; no Verse process or raid.

The Refresh body and pressure kernel come from production source. Only engine
services (clock, standing walls, notifications and raid execution) are fakes.
--source accepts an older RaiderPressure.cs to demonstrate the regression red.
Requires a .NET SDK on PATH or at ~/.dotnet/dotnet. Temporary build files are removed.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Utils"))
from graffiti_src_read import class_bodies, methods, strip_comments

HARNESS = r'''
using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.Graffiti;

class Faction { public string Name = "A"; public bool defeated; }
class Map { public bool IsPlayerHome = true; }
class Filth_Mark { public Map Map; }
class RM_PressureEntry
{
    public Faction faction;
    public Map map;
    public int since = -1, returnTick = -1;
    public bool returned;
}
static class Find { public static Clock TickManager = new Clock(); }
class Clock { public int TicksGame; }
static class GenDate { public const int TicksPerDay = 60000; }
static class RM_GraffitiSettings
{
    public static bool raiderPressureEnabled = true;
    public static float raiderPressurePush = RM_GraffitiKernel.PushDefault;
}
static class MessageTypeDefOf { public static object PositiveEvent; }
static class Messages { public static void Message(string text, object kind, bool historical) {} }
class Pressure
{
    public List<RM_PressureEntry> entries = new List<RM_PressureEntry>();
    public Dictionary<Faction, List<Filth_Mark>> walls = new Dictionary<Faction, List<Filth_Mark>>();
    public RM_PressureMode Mode = RM_PressureMode.Larger;
    public string lastLift;
    public int liftsSent, returnsFired;
    Dictionary<Faction, List<Filth_Mark>> StandingByFaction() { return walls; }
    void SendLetter(RM_PressureEntry e, List<Filth_Mark> marks) {}
    void FireReturn(RM_PressureEntry e) { e.returned = true; e.returnTick = -1; returnsFired++; }
    public void Refresh() { /* SHIPPED_REFRESH */ }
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
    static Pressure Claim(int age, int markCount = 1)
    {
        RM_GraffitiSettings.raiderPressureEnabled = true;
        RM_GraffitiSettings.raiderPressurePush = RM_GraffitiKernel.PushDefault;
        Find.TickManager.TicksGame = 2000000;
        var p = new Pressure();
        var f = new Faction();
        var map = new Map();
        p.walls[f] = new List<Filth_Mark>();
        for (int i = 0; i < markCount; i++)
            p.walls[f].Add(new Filth_Mark { Map = map });
        p.entries.Add(new RM_PressureEntry { faction = f, map = map, since = Find.TickManager.TicksGame - age });
        p.Refresh();
        Check(p.entries[0].returnTick == -1 && p.returnsFired == 0, "Larger scheduled a return");
        return p;
    }
    static int Delay(int markCount = 1) { return RM_GraffitiKernel.PressureReturnTicks(60000, true, RM_PressureMode.Sooner, markCount, RM_GraffitiSettings.raiderPressurePush); }
    static void Main()
    {
        Case("sooner_flip_old_claim_waits_full_delay", () => {
            foreach (int markCount in new[] { 1, 2 })
            foreach (float push in new[] { RM_GraffitiKernel.PushMin, RM_GraffitiKernel.PushDefault, RM_GraffitiKernel.PushMax }) {
                var p = Claim(1200000, markCount); // older than 15/push days throughout the slider
                RM_GraffitiSettings.raiderPressurePush = push;
                int now = Find.TickManager.TicksGame, delay = Delay(markCount);
                p.Mode = RM_PressureMode.Sooner;
                p.Refresh();
                int remaining = p.entries[0].returnTick - now;
                Check(remaining == delay && !p.entries[0].returned && p.returnsFired == 0,
                    $"marks={markCount} push={push} claimAge=1200000 returnIn={remaining} delay={delay} returns={p.returnsFired}");
                Console.WriteLine($"READ old claim marks={markCount} push={push} returnIn={remaining} delay={delay} returns={p.returnsFired}");
            }
        });
        Case("new_sooner_claim_waits_full_delay", () => {
            var p = Claim(0); p.entries.Clear(); p.Mode = RM_PressureMode.Sooner; p.Refresh();
            Check(p.entries.Count == 1 && p.entries[0].returnTick == Find.TickManager.TicksGame + Delay(), "new claim delay");
        });
        Case("scheduled_return_keeps_deadline_and_fires_once", () => {
            var p = Claim(0); p.Mode = RM_PressureMode.Sooner; p.Refresh();
            int due = p.entries[0].returnTick;
            Find.TickManager.TicksGame = due - 1; p.Refresh();
            Check(p.entries[0].returnTick == due && p.returnsFired == 0, "deadline moved or fired early");
            Find.TickManager.TicksGame = due; p.Refresh(); p.Refresh();
            Check(p.returnsFired == 1 && p.entries[0].returned, "return must fire once at due");
        });
        Case("larger_cancels_and_next_sooner_switch_restarts_delay", () => {
            var p = Claim(1200000); p.Mode = RM_PressureMode.Sooner; p.Refresh();
            p.Mode = RM_PressureMode.Larger; p.Refresh();
            Check(p.entries[0].returnTick == -1, "Larger retained return");
            Find.TickManager.TicksGame += 250; p.Mode = RM_PressureMode.Sooner; p.Refresh();
            Check(p.entries[0].returnTick == Find.TickManager.TicksGame + Delay() && p.returnsFired == 0, "second switch delay");
        });
        Case("off_or_last_mark_removed_cancels_return", () => {
            foreach (bool off in new[] { true, false }) {
                var p = Claim(0); p.Mode = RM_PressureMode.Sooner; p.Refresh();
                int due = p.entries[0].returnTick;
                if (off) RM_GraffitiSettings.raiderPressureEnabled = false; else p.walls.Clear();
                Find.TickManager.TicksGame = due; p.Refresh();
                Check(p.entries.Count == 0 && p.returnsFired == 0, "cancelled claim returned");
            }
        });
        Case("defeated_faction_claim_ends_with_no_return", () => {
            var p = Claim(0); p.Mode = RM_PressureMode.Sooner; p.Refresh();
            int due = p.entries[0].returnTick;
            p.entries[0].faction.defeated = true;
            Find.TickManager.TicksGame = due; p.Refresh(); p.Refresh();
            Check(p.entries.Count == 0 && p.returnsFired == 0, "a defeated faction kept its claim or came back");
        });
        Environment.ExitCode = failures == 0 ? 0 : 1;
    }
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE / "Source/RaiderPressure.cs")
    args = parser.parse_args()
    classes = class_bodies(strip_comments(args.source.read_text(encoding="utf-8-sig")))
    bodies = [body for name, _, body in classes if name == "GameComponent_RaiderPressure"]
    refresh = methods(bodies[0], "Refresh") if len(bodies) == 1 else []
    if len(refresh) != 1:
        raise SystemExit("UNMEASURED: expected one GameComponent_RaiderPressure.Refresh")
    dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet/dotnet")
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
               DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")
    sdk = subprocess.check_output([dotnet, "--version"], text=True, env=env).strip()
    with tempfile.TemporaryDirectory(prefix="graffiti-sooner-") as temporary:
        build = Path(temporary)
        (build / "Program.cs").write_text(HARNESS.replace("/* SHIPPED_REFRESH */", refresh[0][1]), encoding="utf-8")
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
