#!/usr/bin/env python3
"""The water of a sea floor feeds the animals of its sea. Offline: the real RM_SeaFloorFeedsItsLife.cs, played by a small engine.

    python3 src/RimMandrake/DivingInteraction/selftest_sea_floor_feeding.py            the shipped file
    python3 src/RimMandrake/DivingInteraction/selftest_sea_floor_feeding.py --rev REV  the file at a git revision

The stub keeps what RM_SeabedFloorLife does at startup: with the floor-life option on, the floor biome holds its sea's cast
and IsFloorMap is true; with it off (restart option), the floor biome holds no cast and IsFloorMap is false, while the
animals placed at generation are still there. The water feeds those too.

Exit 0 green, 1 a case failed, 2 could not look (no compiler).
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import winbuild  # noqa: E402
from rmpaths import rm_str  # noqa: E402

SOURCE = "src/RimMandrake/DivingInteraction/Source/RM_SeaFloorFeedsItsLife.cs"

ENGINE = r"""
using System;
using System.Collections.Generic;
using RimWorld;
using Verse;
using RimMandrake.DivingInteraction;

namespace HarmonyLib
{
    [AttributeUsage(AttributeTargets.Class)]
    public sealed class HarmonyPatch : Attribute { public HarmonyPatch(Type t, string m) { } }
}
namespace Verse
{
    public class DefModExtension { }
    public class PawnKindDef { }
    public class BiomeDef
    {
        public HashSet<PawnKindDef> cast = new HashSet<PawnKindDef>(); public DefModExtension ext;
        public float CommonalityOfAnimal(PawnKindDef k) => cast.Contains(k) ? 1f : 0f;
        public bool HasModExtension<T>() where T : DefModExtension => ext is T;
    }
    public class Map { public BiomeDef Biome; public BiomeDef above; }
    public class RaceProperties { public bool Animal = true; public bool predator; }
    public class Pawn { public bool Spawned = true; public RaceProperties RaceProps = new RaceProperties(); public Map Map; public PawnKindDef kindDef; }
}
namespace RimWorld
{
    public class Need_Food
    {
        public float CurLevel; public float MaxLevel = 1f; public float CurLevelPercentage => CurLevel / MaxLevel;
        public float PercentageThreshUrgentlyHungry = 0.15f;
        public void NeedInterval() { }
    }
}
namespace RimMandrake.DivingInteraction
{
    public static class RM_DivingSettings { public static bool masterEnabled = true, seaFloorFeedsItsLife = true; }
    public class RM_SeabedFloorExtension : DefModExtension { }
    public static class RM_SeabedFloorLife { public static bool copied; public static bool IsFloorMap(Map m) => copied && m.Biome.ext != null; }
    public static class RM_SeaFloorIdentity { public static BiomeDef SeaBiomeOf(Map m) => m.above; }
}

class Program
{
    static readonly PawnKindDef Own = new PawnKindDef(), Stranger = new PawnKindDef();

    static float Fed(bool copyOn, PawnKindDef kind, float level = 0f, bool floor = true, bool hunter = false,
                     bool landAbove = false, bool master = true, bool option = true)
    {
        var sea = new BiomeDef(); sea.cast.Add(Own);
        var biome = new BiomeDef { ext = floor ? new RM_SeabedFloorExtension() : null };
        if (floor && copyOn) biome.cast.Add(Own);
        if (!floor) biome.cast.Add(Own);     // a surface map of the sea itself
        RM_SeabedFloorLife.copied = copyOn;
        RM_DivingSettings.masterEnabled = master; RM_DivingSettings.seaFloorFeedsItsLife = option;
        var pawn = new Pawn { Map = new Map { Biome = biome, above = !floor ? null : landAbove ? new BiomeDef() : sea }, kindDef = kind };
        pawn.RaceProps.predator = hunter;
        var need = new Need_Food { CurLevel = level };
        Patch_SeaFloorFeedsItsLife.Postfix(need, pawn);
        return need.CurLevel;
    }

    static void Main()
    {
        int bad = 0, n = 0;
        void Case(string name, float want, float got)
        {
            n++; if (want != got) bad++;
            Console.WriteLine((want == got ? "ok   " : "FAIL ") + name + (want == got ? "" : ": stomach " + got + ", not " + want));
        }
        Case("fed_with_floor_life_on", 1f, Fed(true, Own));
        Case("fed_with_floor_life_off", 1f, Fed(false, Own));
        Case("fed_on_a_hand_set_floor_under_land", 1f, Fed(true, Own, landAbove: true));
        Case("stranger_not_fed", 0f, Fed(true, Stranger));
        Case("stranger_not_fed_with_floor_life_off", 0f, Fed(false, Stranger));
        Case("surface_map_not_fed", 0f, Fed(true, Own, floor: false));
        Case("hunter_not_fed", 0f, Fed(true, Own, hunter: true));
        Case("not_urgently_hungry_untouched", 0.5f, Fed(true, Own, level: 0.5f));
        Case("option_off_not_fed", 0f, Fed(true, Own, option: false));
        Case("master_off_not_fed", 0f, Fed(true, Own, master: false));
        Console.WriteLine("CASES " + n + " BAD " + bad);
    }
}
"""


def main(argv):
    if "--rev" in argv:
        rev = argv[argv.index("--rev") + 1]
        source = subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (rev, SOURCE)], capture_output=True, check=True).stdout.decode("utf-8-sig")
    else:
        with open(os.path.join(REPO, SOURCE), encoding="utf-8-sig") as fh:
            source = fh.read()
    base = os.environ.get("RM_SELFTEST_EXEC_SCRATCH", "").strip() or rm_str("selftest_tmp")
    os.makedirs(base, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="sea_floor_feeding_", dir=base)
    try:
        for name, text in (("Feeding.cs", source), ("Engine.cs", ENGINE),
                           ("p.csproj", '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
                                        '<TargetFramework>net8.0</TargetFramework><LangVersion>latest</LangVersion></PropertyGroup></Project>')):
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                fh.write(text)
        r = winbuild.run_interop_captured([winbuild.dotnet_exe(), "run", "--project", "p.csproj", "--disable-build-servers",
                                           "-p:UseSharedCompilation=false"], cwd=tmp, capture_output=True, text=True, timeout=600)
    finally:
        shutil.rmtree(tmp, True)
    rows = [ln.strip() for ln in r.stdout.splitlines()]
    total = [ln for ln in rows if ln.startswith("CASES ")]
    if not total:
        print("UNMEASURED: the engine did not run: %s" % (r.stdout + r.stderr).strip()[-1500:])
        return 2
    print("\n".join(rows))
    return 0 if total[0].endswith(" BAD 0") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
