// Minimal engine stand-in for offline regression tests of production WallsSlotsUtility.cs (no game or bridge).
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.HugeThings;

namespace UnityEngine
{
    public struct Vector3 { public float x, y, z; }
    public struct Color { public Color(float r, float g, float b) {} }
}

namespace RimWorld
{
    public class Faction
    {
        public string name;
        public bool hostile;
        public bool HostileTo(Faction other) => other != null && other != this && (hostile || other.hostile);
    }

    public class Building_Door : Verse.Building
    {
        public bool open;
        public bool canPhysicallyPass = true;
        public bool pawnCanOpen;
        public override bool BlocksPawn(Verse.Pawn p) => !open && !pawnCanOpen;
        public bool CanPhysicallyPass(Verse.Pawn p) => canPhysicallyPass;
    }

    public class Plant : Verse.Thing
    {
        public T TryGetComp<T>() where T : class => null;
    }

    public static class JobDefOf
    {
        public static Verse.JobDef Flee = new Verse.JobDef();
        public static Verse.JobDef FleeAndCower = new Verse.JobDef();
        public static Verse.JobDef PredatorHunt = new Verse.JobDef();
    }

    public static class DamageDefOf
    {
        public static object Crush = new object();
    }

    public class StatCategoryDef {}
    public static class StatCategoryDefOf { public static StatCategoryDef Building = new StatCategoryDef(); }

    public class StatDrawEntry
    {
        public string LabelCap, ValueString;
        public StatDrawEntry(StatCategoryDef category, string label, string valueString, string reportText, int priority)
        {
            LabelCap = label;
            ValueString = valueString;
        }
    }

    public static class MoteMaker
    {
        public static void ThrowText(UnityEngine.Vector3 loc, Verse.Map map, string text, UnityEngine.Color color, float timeBeforeStartFadeout) {}
    }
}

namespace Verse.AI
{
    public enum PathEndMode { OnCell }
}

namespace Verse
{
    public class Def { public string defName = "TestDef"; }
    public class DefModExtension {}
    public class JobDef {}

    public enum Traversability { Standable, PassThroughOnly, Impassable }
    public enum Danger { Deadly }
    public enum TraverseMode { ByPawn }

    public class TraverseParms
    {
        public static TraverseParms For(Pawn p, Danger d, TraverseMode m) => new TraverseParms();
    }

    public class BuildingProperties
    {
        public bool isNaturalRock;
    }

    public class ThingDef : Def
    {
        public bool destroyable = true;
        public Traversability passability = Traversability.Impassable;
        public BuildingProperties building = new BuildingProperties();
        public List<DefModExtension> modExtensions;
        public T GetModExtension<T>() where T : DefModExtension => modExtensions?.OfType<T>().FirstOrDefault();
    }

    public class RoofDef
    {
        public bool isThickRoof;
    }

    public struct DamageInfo
    {
        public DamageInfo(object def, float amount, Thing instigator = null) {}
    }

    public struct IntVec3 : IEquatable<IntVec3>
    {
        public int x, y, z;
        public static readonly IntVec3 Zero = new IntVec3(0, 0, 0);
        public IntVec3(int x, int y, int z) { this.x = x; this.y = y; this.z = z; }
        public IntVec3(int x, int z) : this(x, 0, z) {}
        public static IntVec3 operator +(IntVec3 a, IntVec3 b) => new IntVec3(a.x + b.x, a.y + b.y, a.z + b.z);
        public static IntVec3 operator -(IntVec3 a, IntVec3 b) => new IntVec3(a.x - b.x, a.y - b.y, a.z - b.z);
        public static IntVec3 operator *(IntVec3 a, int k) => new IntVec3(a.x * k, a.y * k, a.z * k);
        public static bool operator ==(IntVec3 a, IntVec3 b) => a.x == b.x && a.y == b.y && a.z == b.z;
        public static bool operator !=(IntVec3 a, IntVec3 b) => !(a == b);
        public bool Equals(IntVec3 o) => this == o;
        public override bool Equals(object o) => o is IntVec3 v && this == v;
        public override int GetHashCode() => (x * 73856093) ^ (z * 19349663);
        public override string ToString() => "(" + x + "," + z + ")";
    }

    public struct CellRect : IEnumerable<IntVec3>
    {
        public int minX, minZ, maxX, maxZ;
        public int Width => maxX - minX + 1;
        public int Height => maxZ - minZ + 1;
        public CellRect(int minX, int minZ, int width, int height)
        {
            this.minX = minX;
            this.minZ = minZ;
            this.maxX = minX + width - 1;
            this.maxZ = minZ + height - 1;
        }
        public bool Contains(IntVec3 c) => c.x >= minX && c.x <= maxX && c.z >= minZ && c.z <= maxZ;
        public IEnumerator<IntVec3> GetEnumerator()
        {
            for (int z = minZ; z <= maxZ; z++)
                for (int x = minX; x <= maxX; x++)
                    yield return new IntVec3(x, 0, z);
        }
        IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
    }

    public class Thing
    {
        private static int nextId;
        public int thingIDNumber = ++nextId;
        public ThingDef def = new ThingDef();
        public RimWorld.Faction Faction;
        public List<string> questTags;
        public int HitPoints = 195;
        public bool Destroyed;
        public bool Spawned = true;
        public IntVec3 Position;
        public Map Map;
        public UnityEngine.Vector3 DrawPos;
        public virtual CellRect OccupiedRect() => new CellRect(Position.x, Position.z, 1, 1);
        public void TakeDamage(DamageInfo d) {}
    }

    public class Building : Thing
    {
        public virtual bool BlocksPawn(Pawn p) => def.passability == Traversability.Impassable;
    }

    public class Pawn : Thing
    {
        public float BodySize = 16f;
        public int FootprintSize = 4;
        public bool Dead;
        public bool InAggroMentalState;
        public JobDef CurJobDef;
        public float TicksPerMoveCardinal = 13f;
        public T TryGetComp<T>() where T : class => null;
        public override CellRect OccupiedRect() => RectAt(Position, FootprintSize);
        public static CellRect RectAt(IntVec3 pos, int size)
        {
            int half = size / 2;
            return new CellRect(pos.x - half, pos.z - half, size, size);
        }
    }

    public class PawnPath
    {
        public bool Found;
        public List<IntVec3> NodesReversed = new List<IntVec3>();
    }

    public class CellIndices
    {
        private readonly int w;
        public CellIndices(int w) { this.w = w; }
        public int CellToIndex(IntVec3 c) => c.z * w + c.x;
        public IntVec3 IndexToCell(int idx) => new IntVec3(idx % w, 0, idx / w);
    }

    public class RoofGrid
    {
        private readonly Map map;
        public RoofGrid(Map m) { map = m; }
        public bool Roofed(IntVec3 c) => map.Roofs.ContainsKey((c.x, c.z));
    }

    public class MapPawns
    {
        public List<Pawn> AllPawnsSpawned = new List<Pawn>();
    }

    public class Reachability
    {
        public bool AlwaysReachable = true;
        public bool CanReach(IntVec3 start, IntVec3 dest, AI.PathEndMode mode, TraverseParms parms) => AlwaysReachable;
    }

    public class Map
    {
        public int uniqueID = 1;
        public int Width = 40;
        public int Height = 40;
        public CellIndices cellIndices;
        public RoofGrid roofGrid;
        public MapPawns mapPawns = new MapPawns();
        public Reachability reachability = new Reachability();
        public Dictionary<(int, int), Building> Edifices = new Dictionary<(int, int), Building>();
        public Dictionary<(int, int), RoofDef> Roofs = new Dictionary<(int, int), RoofDef>();
        public HashSet<(int, int)> ImpassableGround = new HashSet<(int, int)>();
        public Map()
        {
            cellIndices = new CellIndices(Width);
            roofGrid = new RoofGrid(this);
        }
        public void Put(int x, int z, Building b)
        {
            b.Position = new IntVec3(x, 0, z);
            b.Map = this;
            b.Spawned = true;
            Edifices[(x, z)] = b;
        }
    }

    public static class GenGridExtensions
    {
        public static bool InBounds(this IntVec3 c, Map m) => c.x >= 0 && c.z >= 0 && c.x < m.Width && c.z < m.Height;
        public static Building GetEdifice(this IntVec3 c, Map m) => m.Edifices.TryGetValue((c.x, c.z), out var b) ? b : null;
        public static RoofDef GetRoof(this IntVec3 c, Map m) => m.Roofs.TryGetValue((c.x, c.z), out var r) ? r : null;
        public static List<Thing> GetThingList(this IntVec3 c, Map m)
        {
            var list = new List<Thing>();
            if (m.Edifices.TryGetValue((c.x, c.z), out var b)) list.Add(b);
            return list;
        }
        public static bool Walkable(this IntVec3 c, Map m)
        {
            if (!c.InBounds(m) || m.ImpassableGround.Contains((c.x, c.z))) return false;
            var ed = c.GetEdifice(m);
            return ed == null || ed.def.passability != Traversability.Impassable;
        }
        /// <summary>Large Pawns whole-square walkability: every cell in the pawn's FootprintSize x FootprintSize rect must be passable.</summary>
        public static bool WalkableBy(this IntVec3 c, Map m, Pawn p)
        {
            int size = Math.Max(1, p.FootprintSize);
            foreach (IntVec3 q in Pawn.RectAt(c, size))
            {
                if (!q.Walkable(m)) return false;
                var ed = q.GetEdifice(m);
                if (ed is RimWorld.Building_Door d && !d.CanPhysicallyPass(p)) return false;
                if (ed != null && ed.BlocksPawn(p)) return false;
            }
            return true;
        }
    }

    public static class StringExtensions
    {
        public static bool NullOrEmpty(this string s) => string.IsNullOrEmpty(s);
        public static bool CanTranslate(this string s) => false;
        public static string Translate(this string s) => s;
        public static string Translate(this string s, object a) => s + "(" + a + ")";
        public static string Translate(this string s, object a, object b) => s + "(" + a + "," + b + ")";
        public static string CapitalizeFirst(this string s) => s;
        public static string ToStringPercent(this float f, string fmt) => (f * 100f).ToString(fmt) + "%";
    }

    public class TickManager { public int TicksGame; }
    public static class Find
    {
        public static TickManager TickManager = new TickManager();
        public static List<Map> Maps = new List<Map>();
    }
}

namespace RimMandrake.HugeThings
{
    public class Building_TrunkBlocker : Verse.Building {}
    public class CompHugeFootprint {}

    public static class RM_HugeThingsSettings
    {
        public static bool TemperamentActive = true;
        public static bool SqueezeActive = true;
        public static bool ScrapeActive = true;
        public static bool breadth2BreakingEnabled = true;
        public static float holdLineFactor = 1f;
        public static float trampleBudgetPerBreadth = 100f;
        public static float roofWallHpFactor = 1.5f;
        public static float squeezeSlowdownAtHalf = 2f;
    }
}

namespace RimMandrake.TitanicCreatures
{
    public class CompTitanicWake { public float restless; }
    public static class CrushTableUtility
    {
        public static bool IsCrushableAtTier(Verse.Thing t, TitanicTier tier) => true;
    }
    public static class WallsSlotsDecider
    {
        public static void ForgetUnreachable(List<int> creatures) {}
    }
    public static class RM_TitanicCreaturesDefOf
    {
        public static Verse.JobDef RM_TitanClearObstacle = new Verse.JobDef();
        public static Verse.JobDef RM_TitanSqueeze = new Verse.JobDef();
        public static RimWorld.StatCategoryDef RM_HugeCreature = new RimWorld.StatCategoryDef();
    }
}
