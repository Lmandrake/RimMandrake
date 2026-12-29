// Minimal game/SDK fixture for exercising the production world-state tool entry points offline.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using RimWorld.Planet;
using Verse;

namespace RimBridgeServer.Sdk
{
    [AttributeUsage(AttributeTargets.Method)]
    internal sealed class ToolAttribute : Attribute
    {
        public ToolAttribute(string name) { }
        public string Description { get; set; }
        public string ResultDescription { get; set; }
    }

    internal sealed class ToolParameterAttribute : Attribute
    {
        public string Description { get; set; }
    }

    public interface IRimBridgeContext
    {
        Task<T> OnMain<T>(Func<T> run, CancellationToken cancellationToken);
    }

    internal sealed class InlineContext : IRimBridgeContext
    {
        public Task<T> OnMain<T>(Func<T> run, CancellationToken cancellationToken) => Task.FromResult(run());
    }
}

namespace Verse
{
    internal class Def { public string defName; }

    internal static class DefDatabase<T> where T : Def
    {
        public static T GetNamed(string name)
        {
            var def = (T)Activator.CreateInstance(typeof(T));
            def.defName = name;
            return def;
        }
        public static T GetNamedSilentFail(string name) => GetNamed(name);
    }

    internal static class Find
    {
        public static readonly World World = new World();
        public static readonly WorldGrid WorldGrid = new WorldGrid();
        public static readonly WorldFeatures WorldFeatures = new WorldFeatures();
        public static readonly WorldSelector WorldSelector = new WorldSelector();
        public static readonly WorldCameraDriver WorldCameraDriver = new WorldCameraDriver();
    }
}

namespace RimWorld
{
    internal enum Hilliness { Flat = 1 }
    internal class BiomeDef : Def { }
    internal class RiverDef : Def { }
    internal class RoadDef : Def { }
    internal class TileMutatorDef : Def { }
    internal class LandmarkDef : Def { public Type workerClass = typeof(Planet.Landmark); }
}

namespace RimWorld.Planet
{
    internal sealed class LayerDef { public string defName = "Surface"; }
    internal sealed class Layer { public LayerDef Def = new LayerDef(); }
    internal record struct PlanetTile(int tileId, Layer Layer) { public bool Valid => Layer != null; }
    internal sealed class WorldFeature { public int uniqueID { get; set; } }
    internal sealed class WorldFeatures { public List<WorldFeature> features = new List<WorldFeature>(); }

    internal sealed class Landmark
    {
        public readonly LandmarkDef def;
        public string name;
        public bool isComboLandmark;
        public Landmark(LandmarkDef def) { this.def = def; }
    }

    internal sealed class Landmarks : Dictionary<PlanetTile, Landmark>
    {
        public new Landmark this[PlanetTile tile]
        {
            get => TryGetValue(tile, out var value) ? value : null;
            set => base[tile] = value;
        }

        public void RemoveLandmark(PlanetTile tile) => Remove(tile);
    }

    internal sealed class World { public readonly Landmarks landmarks = new Landmarks(); }
    internal class Tile { }

    internal sealed class SurfaceTile : Tile
    {
        public float elevation, temperature, rainfall, swampiness, pollution;
        public Hilliness hilliness;
        public int riverDist;
        public BiomeDef PrimaryBiome = DefDatabase<BiomeDef>.GetNamed("RM_Wastes");
        public WorldFeature feature;
        public List<RiverLink> potentialRivers;
        public List<RoadLink> potentialRoads;
        public List<TileMutatorDef> mutatorsNullable;

        public struct RiverLink { public PlanetTile neighbor; public RiverDef river; }
        public struct RoadLink { public PlanetTile neighbor; public RoadDef road; }
    }

    internal sealed class WorldGrid
    {
        public readonly Layer Surface = new Layer();
        public readonly SurfaceTile[] Tiles = { new SurfaceTile(), new SurfaceTile() };

        public void GetTileNeighbors(PlanetTile tile, List<PlanetTile> into) =>
            into.Add(new PlanetTile(1 - tile.tileId, Surface));
    }

    internal sealed class WorldObject { public PlanetTile Tile { get; set; } }
    internal sealed class WorldSelector
    {
        public PlanetTile SelectedTile;
        public List<WorldObject> SelectedObjects = new List<WorldObject>();
        public WorldObject FirstSelectedObject => SelectedObjects.FirstOrDefault();
        public void ClearSelection() => SelectedObjects.Clear();
    }
    internal sealed class WorldCameraDriver { public float altitude { get; set; } }
    internal static class WorldRendererUtility { public static bool WorldSelected => true; }
}

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        private static object Fail(string message, object details = null) => new { success = false, message, details };
        private static object WorldObjectRow(WorldObject item) => item;
        private static int TicksGameSafe() => 0;

        private static List<int> TileIdsArg(string tiles, string range, List<string> errors) =>
            tiles.Split(',').Select(int.Parse).ToList();

        private static SurfaceTile SurfaceTileAt(int id, out string error)
        {
            var tiles = Find.WorldGrid.Tiles;
            error = id >= 0 && id < tiles.Length ? null : "tile outside fixture";
            return error == null ? tiles[id] : null;
        }
    }
}
