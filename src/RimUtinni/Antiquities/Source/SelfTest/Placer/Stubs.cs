// Minimal game and Harmony stubs so ../../AntiquityPlacer.cs compiles and runs offline with no game.
using System;
using System.Collections.Generic;
using System.Linq;

namespace HarmonyLib
{
    public enum MethodType { Normal, Getter, Setter }

    [AttributeUsage(AttributeTargets.Class | AttributeTargets.Method, AllowMultiple = true)]
    public sealed class HarmonyPatch : Attribute
    {
        public Type Type { get; }
        public string MethodName { get; }
        public MethodType MethodType { get; }
        public HarmonyPatch(Type type, string methodName) : this(type, methodName, MethodType.Normal) { }
        public HarmonyPatch(Type type, string methodName, MethodType methodType)
        {
            Type = type; MethodName = methodName; MethodType = methodType;
        }
    }

    [AttributeUsage(AttributeTargets.Method)]
    public sealed class HarmonyPostfix : Attribute { }

    [AttributeUsage(AttributeTargets.Method)]
    public sealed class HarmonyPrefix : Attribute { }
}

namespace RimMandrake.Shared
{
    [AttributeUsage(AttributeTargets.Class, AllowMultiple = false, Inherited = false)]
    internal sealed class PatchFeatureAttribute : Attribute
    {
        public readonly string label;
        public PatchFeatureAttribute(string label) { this.label = label; }
    }
}

namespace Verse
{
    public class Graphic
    {
        public string label;
        public Graphic(string label) { this.label = label; }
    }

    public class GraphicData
    {
        public Graphic graphic;
        public Graphic GraphicColoredFor(Thing t) { return graphic; }
    }

    public class ThingDefCountClass { public ThingDef thingDef; }
    public class StuffProperties { public bool CanMake(ThingDef def) { return true; } }

    public class BuildingProperties
    {
        public int maxItemsInCell = 3;
        public ThingDef mineableThing;
        public GraphicData fullGraveGraphicData;
    }

    public class ThingDef
    {
        public string defName;
        public IntVec2 size = new IntVec2(1, 1);
        public BuildingProperties building;
        public StuffProperties stuffProps;
        public List<ThingDefCountClass> butcherProducts;
        public bool preventDroppingThingsOn;
    }

    public class Thing
    {
        public ThingDef def;
        public IntVec3 Position;
        public IntVec3 PositionHeld;
        public Graphic baseGraphic;
        public object comp;
        public virtual Graphic Graphic => baseGraphic;
        public T TryGetComp<T>() where T : class { return comp as T; }
        public void Destroy() { }
        public void SetForbidden(bool v, bool warn = true) { }
    }

    public class ThingOwner : List<Thing>
    {
        public bool TryAdd(Thing t) { Add(t); return true; }
    }

    public enum ThingRequestGroup { HaulableEver }
    public struct ThingRequest { public static ThingRequest ForGroup(ThingRequestGroup g) { return default; } }

    public static class ThingOwnerUtility
    {
        public static void GetAllThingsRecursively(Map map, ThingRequest req, List<Thing> outThings)
        {
            outThings.AddRange(map.allThings);
        }
    }

    public static class ThingMaker
    {
        public static Thing MakeThing(ThingDef def, ThingDef stuff = null) { return new Thing { def = def }; }
    }

    public struct IntVec2 { public int x, z; public IntVec2(int x, int z) { this.x = x; this.z = z; } }

    public struct IntVec3
    {
        public int x, y, z;
        public IntVec3(int x, int y, int z) { this.x = x; this.y = y; this.z = z; }
        public static IntVec3 operator +(IntVec3 a, IntVec3 b) { return new IntVec3(a.x + b.x, a.y + b.y, a.z + b.z); }
        public static IntVec3 operator -(IntVec3 a, IntVec3 b) { return new IntVec3(a.x - b.x, a.y - b.y, a.z - b.z); }
        public static bool operator ==(IntVec3 a, IntVec3 b) { return a.x == b.x && a.y == b.y && a.z == b.z; }
        public static bool operator !=(IntVec3 a, IntVec3 b) { return !(a == b); }
        public override bool Equals(object o) { return o is IntVec3 v && this == v; }
        public override int GetHashCode() { return (x * 397) ^ z; }
        public bool InBounds(Map map) { return true; }
        public bool Standable(Map map) { return true; }
        public Thing GetEdifice(Map map) { return null; }
        public Thing GetFirstItem(Map map) { return null; }
        public TerrainDef GetTerrain(Map map) { return new TerrainDef(); }
        public bool Impassable(Map map) { return false; }
        public RimWorld.Building_Door GetDoor(Map map) { return null; }
        public int GetItemCount(Map map) { return 0; }
    }

    public class TerrainDef { public bool IsWater; }
    public struct IntRange { public int RandomInRange => 0; }

    public struct Rot4
    {
        public static readonly Rot4[] AllRotations = new Rot4[0];
        public IntVec3 FacingCell => default;
    }

    public class CellRect : List<IntVec3> { }

    public class PlanetLayerDef { public bool isSpace; }

    public readonly struct PlanetTile
    {
        public readonly int tileId;
        private readonly PlanetLayerDef layerDef;
        public readonly bool Valid;
        public PlanetLayerDef LayerDef => Valid ? layerDef : throw new InvalidOperationException("Invalid PlanetTile.LayerDef");
        public PlanetTile(int tileId, bool isSpace, bool valid = true)
        {
            this.tileId = tileId;
            this.Valid = valid;
            this.layerDef = new PlanetLayerDef { isSpace = isSpace };
        }
    }

    public class Map
    {
        public PlanetTile Tile;
        public bool IsPocketMap;
        public List<Thing> allThings = new List<Thing>();
    }

    public static class Gen { public static int HashCombineInt(int a, int b) { return a ^ b; } }

    public static class GenAdj
    {
        public static readonly IntVec3[] AdjacentCells = new IntVec3[0];
        public static readonly IntVec3[] CardinalDirections = new IntVec3[0];
        public static CellRect OccupiedRect(IntVec3 c, Rot4 rot, IntVec2 size) { return new CellRect(); }
    }

    public enum ThingPlaceMode { Direct, Near }

    public static class GenPlace
    {
        public static bool TryPlaceThing(Thing t, IntVec3 c, Map m, ThingPlaceMode mode) { return true; }
    }

    public static class GenSpawn
    {
        public static Thing Spawn(Thing t, IntVec3 c, Map m, Rot4 rot = default) { t.Position = t.PositionHeld = c; return t; }
    }

    public static class GenRadial
    {
        public static IEnumerable<IntVec3> RadialCellsAround(IntVec3 c, float r, bool useCenter) { return Enumerable.Empty<IntVec3>(); }
    }

    public static class Rand
    {
        public static float ValueSeeded(int seed) { return 0f; }
        public static void PushState(int seed) { }
        public static void PopState() { }
        public static bool Chance(float p) { return false; }
        public static int RangeInclusive(int a, int b) { return a; }
    }

    public class WorldInfo { public int Seed; }

    public class World
    {
        public WorldInfo info = new WorldInfo();
        public IEnumerable<ThingDef> NaturalRockTypesIn(PlanetTile t) { return Enumerable.Empty<ThingDef>(); }
    }

    public static class Find { public static World World = new World(); }
    public class Game { public void DeinitAndRemoveMap(Map map) { } }
    public static class Log { public static void Error(string s) { } }

    public static class DefDatabase<T>
    {
        public static T GetNamed(string name) { return default; }
        public static T GetNamedSilentFail(string name) { return default; }
    }

    public static class GenCollection
    {
        public static IEnumerable<T> InRandomOrder<T>(this IEnumerable<T> src) { return src; }
        public static bool TryRandomElement<T>(this IEnumerable<T> src, out T result)
        {
            foreach (T item in src) { result = item; return true; }
            result = default;
            return false;
        }
        public static T RandomElement<T>(this IEnumerable<T> src) { return src.First(); }
    }
}

namespace RimWorld
{
    using Verse;

    public class Corpse : Thing { }

    // Mirrors vanilla RimWorld Building_CorpseCasket + Building_Grave: Graphic checks HasCorpse, not HasAnyContents.
    public class Building_Grave : Thing
    {
        private Graphic cachedGraphicFull;
        private readonly ThingOwner innerContainer = new ThingOwner();
        public bool HasAnyContents => innerContainer.Count > 0;
        public bool HasCorpse => innerContainer.Any(t => t is Corpse);
        public ThingOwner GetDirectlyHeldThings() { return innerContainer; }

        public override Graphic Graphic
        {
            get
            {
                if (HasCorpse)
                {
                    if (def.building.fullGraveGraphicData == null) return base.Graphic;
                    if (cachedGraphicFull == null)
                        cachedGraphicFull = def.building.fullGraveGraphicData.GraphicColoredFor(this);
                    return cachedGraphicFull;
                }
                return base.Graphic;
            }
        }
    }

    public class Building_Storage : Thing { }
    public class Building_Door : Thing { }
    public static class ThingDefOf { public static ThingDef Sarcophagus; }
    public static class GenStuff { public static ThingDef DefaultStuffFor(ThingDef def) { return null; } }
    public static class FilthMaker { public static bool TryMakeFilth(IntVec3 c, Map m, ThingDef d, int n = 1) { return true; } }
    public static class MapGenerator { public static Map GenerateMap() { return null; } }
}

namespace RimMandrake.Utinni.Antiquities
{
    using Verse;

    public static class AntiquitiesSettings
    {
        public static bool ruinsHoldPieces = true, vaultsHoldPieces = true;
    }

    public class CompAntiquity
    {
        public Thing parent;
        public bool counted, fromTrade, catalogued;
    }

    public class AntiquitySitesDef
    {
        public static AntiquitySitesDef Current = new AntiquitySitesDef();
        public ThingDef shards;
        public IntRange shardHeaps;
        public SiteKind Read(Map map, out List<List<IntVec3>> rooms) { rooms = new List<List<IntVec3>>(); return SiteKind.None; }
        public SupplyRules Rules(bool add = true) { return new SupplyRules(); }
        public ThingDef RandomPiece(SiteKind kind) { return null; }
    }

    public class AntiquityLedger
    {
        public static AntiquityLedger Current;
        public PieceSupply supply = new PieceSupply();
        public Dictionary<string, string> scenes = new Dictionary<string, string>();
    }
}
