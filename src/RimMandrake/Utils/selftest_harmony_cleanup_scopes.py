#!/usr/bin/env python3
"""Run the production cleanup patches with the game's Harmony and small Verse doubles."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import winbuild

ROOT = Path(__file__).resolve().parents[1]
GSS = ROOT / "GimmeSomeSlack" / "Source"
SAVE_PATCHES = {
    "Aerial/RM_MapComponent_Aerial.cs": "Aerial",
    "Aerial/RM_MapComponent_ConduitRuns.cs": "ConduitRuns",
    "RM_MapComponent_CordGraph.cs": "CordGraph",
}

DOUBLES = """
namespace Verse {
    public class Thing { public object def; }
    public struct IntVec3 { }
    public static class GenAdj {
        [MethodImpl(MethodImplOptions.NoInlining)]
        public static IEnumerable<IntVec3> CellsAdjacentCardinal(Thing t) => new IntVec3[1];
    }
    public enum LoadSaveMode { Inactive, Saving }
    public static class Scribe { public static LoadSaveMode mode; }
    public class MapComponent { }
    public class Map {
        public List<MapComponent> components;
        public MapComponent[] Saved;

        [MethodImpl(MethodImplOptions.NoInlining)]
        public void ExposeComponents() {
            Saved = components.ToArray();
            foreach (var item in new MapComponent[] {
                new RM_MapComponent_Aerial(), new RM_MapComponent_ConduitRuns(),
                new RM_MapComponent_CordGraph()
            })
                if (!components.Any(c => c.GetType() == item.GetType())) components.Add(item);
        }
    }
}
namespace RimMandrake.Shared {
    public class PatchFeatureAttribute : Attribute {
        public PatchFeatureAttribute(string label, Type type = null, string field = null) {}
    }
}
namespace RimWorld {
    public class PowerNetManager {
        [MethodImpl(MethodImplOptions.NoInlining)]
        public int UpdatePowerNetsAndConnections_First() => GenAdj.CellsAdjacentCardinal(Test.Anchor).Count();
    }
    public class PowerNetMaker {
        [MethodImpl(MethodImplOptions.NoInlining)]
        public int NewPowerNetStartingFrom() => GenAdj.CellsAdjacentCardinal(Test.Anchor).Count();
    }
}
namespace RimMandrake.GimmeSomeSlack.Aerial {
    public class AerialSettings {}
    public static class AerialKinds { public static bool CarriesPower(int kind) => true; }
    public class CompAerialAnchor {
        public static bool IsAnchorDef(object def) => true;
        public static CompAerialAnchor Of(Thing thing) => new CompAerialAnchor();
        public List<int> links = new List<int> { 1 };
        public IEnumerable<CompAerialAnchor> LivePartners => new[] { new CompAerialAnchor() };
        public int Kind;
        public IntVec3 Position;
    }
    public class RM_MapComponent_Aerial : MapComponent {}
    public class RM_MapComponent_ConduitRuns : MapComponent {}
}
namespace RimMandrake.GimmeSomeSlack {
    public class RM_MapComponent_CordGraph : MapComponent {}
}
"""

DRIVER = """
static class Test {
    public static readonly Thing Anchor = new Thing();
    private static bool fail;
    public static void EarlierPrefix() { if (fail) throw new InvalidOperationException("planted prefix failure"); }

    private static void Scope(Harmony h, Type patch, Type type, string name, Func<int> run) {
        h.CreateClassProcessor(patch).Patch();
        var target = AccessTools.Method(type, name);
        var earlier = new HarmonyMethod(typeof(Test), nameof(EarlierPrefix)) { priority = int.MaxValue };
        h.Patch(target, prefix: earlier);
        fail = true;
        try { run(); throw new Exception("earlier prefix did not execute"); }
        catch (InvalidOperationException ex) when (ex.Message == "planted prefix failure") {}
        finally { fail = false; }

        int depth = AerialPowerScope.depth;
        int result = run();
        if (depth != 0 || result != 2 || AerialPowerScope.depth != 0 ||
            GenAdj.CellsAdjacentCardinal(Anchor).Count() != 1)
            throw new Exception($"{patch.Name}: depth after throw {depth}, scoped neighbours {result}");
    }

    private static void Save(Harmony h) {
        h.CreateClassProcessor(typeof(Patch_Map_ExposeComponents_SkipAerial)).Patch();
        h.CreateClassProcessor(typeof(Patch_Map_ExposeComponents_SkipConduitRuns)).Patch();
        h.CreateClassProcessor(typeof(Patch_Map_ExposeComponents_SkipCordGraph)).Patch();
        var original = new MapComponent[] {
            new MapComponent(), new RM_MapComponent_Aerial(), new RM_MapComponent_ConduitRuns(),
            new MapComponent(), new RM_MapComponent_CordGraph(), new MapComponent()
        };
        var map = new Map { components = original.ToList() };
        Scribe.mode = LoadSaveMode.Saving;
        map.ExposeComponents();
        if (!map.Saved.SequenceEqual(original.Where(c => c.GetType() == typeof(MapComponent))))
            throw new Exception("serialized components are wrong");
        if (!map.components.SequenceEqual(original))
            throw new Exception("save changed runtime component order: " +
                string.Join(", ", map.components.Select(c => c.GetType().Name)));
    }

    public static int Main(string[] args) {
        var h = new Harmony("mandrake.selftest.cleanup");
        if (args.Contains("save")) Save(h);
        else {
            h.CreateClassProcessor(typeof(Patch_GenAdj_CellsAdjacentCardinal_AerialLinks)).Patch();
            Scope(h, typeof(Patch_PowerNetManager_UpdateFirst_Scope), typeof(PowerNetManager),
                nameof(PowerNetManager.UpdatePowerNetsAndConnections_First),
                new PowerNetManager().UpdatePowerNetsAndConnections_First);
            Scope(h, typeof(Patch_PowerNetMaker_NewNet_Scope), typeof(PowerNetMaker),
                nameof(PowerNetMaker.NewPowerNetStartingFrom), new PowerNetMaker().NewPowerNetStartingFrom);
        }
        Console.WriteLine("PASS " + args[0]);
        return 0;
    }
}
"""

USINGS = """
using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using HarmonyLib;
using RimWorld;
using Verse;
using RimMandrake.GimmeSomeSlack;
using RimMandrake.GimmeSomeSlack.Aerial;
"""


def extract_save_patch(path, name):
    source = (GSS / path).read_text(encoding="utf-8-sig")
    start = source.index("internal static class Patch_Map_ExposeComponents_Skip" + name)
    start = source.rindex("[Harmony", 0, start)
    first = source.index("{", start)
    depth = 0
    for i in range(first, len(source)):
        depth += (source[i] == "{") - (source[i] == "}")
        if not depth:
            return source[start:i + 1]
    raise ValueError(path)


def run(folder, mode, scope_source):
    code = USINGS + DRIVER + DOUBLES + scope_source
    code += "\n".join(extract_save_patch(p, n) for p, n in SAVE_PATCHES.items())
    (folder / "Program.cs").write_text(code, encoding="utf-8")
    dotnet = Path(winbuild.dotnet_exe())
    sdk = subprocess.check_output([str(dotnet), "--version"], text=True, cwd=folder).strip()
    compiler = dotnet.parent / "sdk" / sdk / "Roslyn/bincore/csc.dll"
    framework = Path("/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319")
    exe = folder / "Cleanup.exe"
    compile_result = subprocess.run(
        [str(dotnet), winbuild.win(compiler), "-nologo", "-noconfig", "-nostdlib+",
         "-out:" + winbuild.win(exe), "-r:" + winbuild.win(folder / "0Harmony.dll"),
         *("-r:" + winbuild.win(framework / dll) for dll in ("mscorlib.dll", "System.dll", "System.Core.dll")),
         winbuild.win(folder / "Program.cs")], capture_output=True, text=True, cwd=folder)
    if compile_result.returncode:
        return compile_result
    return subprocess.run([str(exe), mode], capture_output=True, text=True, cwd=folder)


def main():
    harmony = Path(os.environ.get("RM_CLEANUP_HARMONY", "/mnt/d/SteamLibrary/steamapps/common/RimWorld/Mods/2009463077/1.6/Assemblies/0Harmony.dll"))
    if not harmony.is_file():
        sys.exit("Could not inspect the game's Harmony. Set RM_CLEANUP_HARMONY to its DLL.")
    scratch = Path("/mnt/d/ClaudeWork/rimmandrake/scratch")
    scope = (GSS / "Aerial/AerialPowerPatch.cs").read_text(encoding="utf-8-sig")
    # The combined harness declares the common usings before the test doubles.
    scope = scope[scope.index("namespace "):]
    with tempfile.TemporaryDirectory(prefix="harmony-cleanup-", dir=scratch) as temp:
        folder = Path(temp)
        shutil.copyfile(harmony, folder / "0Harmony.dll")
        modes = ["save"] if "--save-only" in sys.argv else ["scope", "save"]
        for mode in modes:
            result = run(folder, mode, scope)
            print(result.stdout + result.stderr, end="")
            if result.returncode:
                return 1
        if "scope" in modes:
            guard = "if (__state) AerialPowerScope.depth--;"
            chunks = scope.split(guard)
            if len(chunks) != 3:
                sys.exit("Expected both scope guards for the planted checks.")
            for i, patch in enumerate(("Patch_PowerNetManager_UpdateFirst_Scope", "Patch_PowerNetMaker_NewNet_Scope")):
                mutant = "".join(part + ("" if j == 2 else "AerialPowerScope.depth--;" if j == i else guard)
                                 for j, part in enumerate(chunks))
                result = run(folder, "scope", mutant)
                if not result.returncode or patch + ": depth after throw -1" not in result.stderr:
                    print(result.stdout + result.stderr, end="")
                    return 1
                print("CAUGHT " + patch)
    return 0


if __name__ == "__main__":
    sys.exit(main())
