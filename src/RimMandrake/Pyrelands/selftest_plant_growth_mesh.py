"""Compile the shipped growth-stage class and exercise mesh invalidation at fixed growth."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent

STUBS = """
using RimMandrake.Pyrelands;
using RimWorld;
using Verse;

var map = new Map();
var plant = new Plant_GrowthStaged { Growth = 0.5f };
plant.SpawnSetup(map, false);
plant.TickLong();
Expect(0);
RM_PyrelandsSettings.plantGrowthStagesEnabled = false;
plant.TickLong();
Expect(1);
plant.TickLong();
Expect(1);
RM_PyrelandsSettings.plantGrowthStagesEnabled = true;
plant.TickLong();
Expect(2);
PyrelandsMechanicsGate.On = false;
plant.TickLong();
Expect(3);
PyrelandsMechanicsGate.On = true;
plant.TickLong();
Expect(4);

void Expect(int count)
{
    if (map.mapDrawer.Dirties != count)
        throw new System.Exception($"At 50% growth expected {count} mesh invalidations, got {map.mapDrawer.Dirties}");
}

namespace UnityEngine { }
namespace Verse
{
    public class Graphic { public object Shader, color, colorTwo; }
    public class GraphicData { public object graphicClass, drawSize, color, colorTwo; }
    public class ThingDef
    {
        public GraphicData graphicData;
        public Graphic graphic;
        public RimWorld.PlantProperties plant = new();
        public string defName;
        public T GetModExtension<T>() where T : new() => new T();
    }
    public class DefModExtension
    {
        public virtual System.Collections.Generic.IEnumerable<string> ConfigErrors() => System.Array.Empty<string>();
    }
    public class StaticConstructorOnStartupAttribute : System.Attribute { }
    public static class LongEventHandler { public static void ExecuteWhenFinished(System.Action action) { } }
    public static class DefDatabase<T> { public static System.Collections.Generic.List<T> AllDefsListForReading = new(); }
    public static class Log { public static void Error(string s) { } public static void Message(string s) { } }
    public static class GraphicDatabase { public static Graphic Get(params object[] args) => new(); }
    public static class Extensions { public static bool NullOrEmpty(this string value) => string.IsNullOrEmpty(value); }
    public class Map { public MapDrawer mapDrawer = new(); }
    public class MapDrawer
    {
        public int Dirties;
        public void MapMeshDirty(Cell cell, int flag) => Dirties++;
    }
    public class Cell { public bool IsPolluted(Map map) => false; }
    public static class MapMeshFlagDefOf { public const int Things = 1; }
}
namespace RimWorld
{
    public enum PlantLifeStage { Sowing, Growing }
    public class PlantProperties { public Graphic pollutedGraphic, leaflessImmatureGraphic, leaflessGraphic, immatureGraphic; }
    public class Plant
    {
        public ThingDef def = new();
        public float Growth;
        public Map Map, MapHeld;
        public bool Destroyed, Spawned, LeaflessNow, HarvestableNow, sown;
        public Cell Position = new(), PositionHeld = new();
        public PlantLifeStage LifeStage = PlantLifeStage.Growing;
        public virtual Graphic Graphic => new();
        public virtual void TickLong() { }
        public virtual void SpawnSetup(Map map, bool load) { Map = map; Spawned = true; }
    }
}
namespace RimMandrake.Pyrelands
{
    public static class PyrelandsMechanicsGate { public static bool On = true; }
    public static class RM_PyrelandsSettings { public static bool plantGrowthStagesEnabled = true; }
    public static class RM_DeepAshPlantLook { public static Graphic Apply(Plant p, Graphic g) => g; }
    public static class RM_RoofWitherLook { public static Graphic Apply(Plant p, Graphic g) => g; }
}
"""


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copyfile(HERE / "Source" / "PlantGrowthStages.cs", root / "PlantGrowthStages.cs")
        (root / "Program.cs").write_text(STUBS, encoding="utf-8")
        (root / "GrowthMesh.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>', encoding="utf-8")
        # Not every machine has dotnet on PATH; a Linux SDK without libicu needs invariant globalization.
        dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet" / "dotnet")
        return subprocess.run([dotnet, "run", "--project", str(root / "GrowthMesh.csproj")], check=False,
                              env={**os.environ, "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
                                   "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"}).returncode


if __name__ == "__main__":
    raise SystemExit(main())
