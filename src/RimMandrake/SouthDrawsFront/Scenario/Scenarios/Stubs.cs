// The smallest fake Verse/RimWorld that SouthDrawsFrontPawn.cs compiles against. Only the members it reads exist; a new
// one it starts reading breaks this build, which is the signal to extend the fake rather than to test around it.
// Pawn_DrawTracker.DrawPos below is vanilla 1.6's line (decomp Verse/Pawn_DrawTracker.cs:43) as the transpiler leaves
// it: SeededYOffset's read replaced by SouthDrawsFrontPawn.OrderedYOffset(this, pawn).
namespace UnityEngine
{
    public struct Vector3
    {
        public float x, y, z;
        public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }
    }
    public struct Vector2
    {
        public float x, y;
        public Vector2(float x, float y) { this.x = x; this.y = y; }
    }
    public struct Matrix4x4 { public float m11, m13; }
    public static class Mathf
    {
        public static float Max(float a, float b) => a > b ? a : b;
        public static float Abs(float a) => a < 0f ? -a : a;
    }
}

namespace RimMandrake.SouthDrawsFront
{
    using Verse;

    public static class SouthDrawsFrontSettings
    {
        public static bool southDrawsFront = true;
    }

    public static partial class SouthDrawsFrontPatches
    {
        private static bool pawnRouted = true, printRouted = true, animalsRouted = true, plantsOverRouted = true;
        public static float MatureCells(ThingDef def) => 0f;
    }

    public static class SouthernPlantsOverAnimals
    {
        internal static float? PrintedAltitude(Thing plant, out float x0, out float x1, out float z0, out float z1)
        {
            x0 = x1 = z0 = z1 = 0f;
            return null;
        }

        internal static bool Meets(Thing plant, Pawn animal, out float plantY, out float animalY, out float animalZ)
        {
            plantY = animalY = animalZ = 0f;
            return false;
        }
    }
}

namespace RimWorld
{
    public enum PawnPosture { Standing, LayingOnGroundNormal }
    public class Pawn_FlightTracker
    {
        public bool Flying;
        public float PositionOffsetFactor;
    }
}

namespace Verse
{
    using System.Collections.Generic;
    using RimMandrake.SouthDrawsFront;
    using UnityEngine;

    public struct IntVec3
    {
        public int x, y, z;
        public IntVec3(int x, int y, int z) { this.x = x; this.y = y; this.z = z; }
    }

    public struct CellRect
    {
        public int minX, maxX, minZ, maxZ;
        public bool Contains(IntVec3 c) => c.x >= minX && c.x <= maxX && c.z >= minZ && c.z <= maxZ;
    }

    public class CameraDriver { public CellRect CurrentViewRect; }

    public static class Find
    {
        public static Map CurrentMap;
        public static CameraDriver CameraDriver = new CameraDriver();
    }

    public enum ThingRequestGroup { Corpse, Plant }

    public class ThingDef { public string defName = "Thing"; }

    public class Thing
    {
        public IntVec3 Position;
        public ThingDef def = new ThingDef();
        public Vector3 DrawPos;
    }

    public class MapPawns { public List<Pawn> AllPawnsSpawned = new List<Pawn>(); }

    public class ListerThings
    {
        public List<Thing> Corpses = new List<Thing>();
        public List<Thing> Plants = new List<Thing>();
        public List<Thing> ThingsInGroup(ThingRequestGroup g) => g == ThingRequestGroup.Corpse ? Corpses : Plants;
    }

    public class FogGrid
    {
        private readonly HashSet<(int, int)> fogged = new HashSet<(int, int)>();
        public void SetFogged(IntVec3 c) => fogged.Add((c.x, c.z));
        public bool IsFogged(IntVec3 c) => fogged.Contains((c.x, c.z));
    }

    public class Map
    {
        public IntVec3 Size;
        public MapPawns mapPawns = new MapPawns();
        public ListerThings listerThings = new ListerThings();
        public FogGrid fogGrid = new FogGrid();
        public Map(int sizeZ) { Size = new IntVec3(sizeZ, 1, sizeZ); }
    }

    public class PawnTweener
    {
        public Vector3 TweenedPos;
    }

    public class PawnRenderTree
    {
        private List<PawnGraphicDrawRequest> drawRequests = new List<PawnGraphicDrawRequest>();
    }

    public class PawnRenderer
    {
        public Vector3 SilhouettePos;
        public PawnRenderTree renderTree = new PawnRenderTree();
    }

    public class Pawn
    {
        public const float PawnLayerAltitude = 23 * 0.36585367f;   // AltitudeLayer.Pawn.AltitudeFor()
        public string label;
        public ThingDef def = new ThingDef();
        public Map Map;
        public RimWorld.Pawn_FlightTracker flight;
        public Pawn_DrawTracker Drawer;
        public RaceProperties RaceProps = new RaceProperties();
        public AgeTracker ageTracker = new AgeTracker();
        public PawnKindDef kindDef = new PawnKindDef();
        public Gender gender;
        public bool Spawned = true;
        public bool Dead;
        public bool Hidden;
        public Corpse Corpse;
        public RimWorld.PawnPosture Posture = RimWorld.PawnPosture.Standing;
        public IntVec3 PositionHeld;
        public Map MapHeld => Map;
        public RimWorld.PawnPosture GetPosture() => Posture;

        public Pawn(string label, Map map, float x, float z, float seededYOffset)
        {
            this.label = label;
            def.defName = label;
            Map = map;
            PositionHeld = new IntVec3((int)x, 0, (int)z);
            Drawer = new Pawn_DrawTracker(this, seededYOffset);
            Drawer.tweener.TweenedPos = new Vector3(x, 0f, z);
        }
    }

    public enum Gender { None, Male, Female }
    public class RaceProperties { public bool Humanlike; }
    public class GraphicData { public UnityEngine.Vector2 drawSize; }
    public class PawnKindLifeStage { public GraphicData bodyGraphicData, femaleGraphicData; }
    public class PawnKindDef { public System.Collections.Generic.List<PawnKindLifeStage> lifeStages = new System.Collections.Generic.List<PawnKindLifeStage> { null }; }
    public class AgeTracker { public PawnKindLifeStage CurKindLifeStage; }
    public class Corpse : Thing { public bool Spawned = true; public Pawn InnerPawn; public Map Map; }
    public enum AltitudeLayer { LayingPawn = 20, Pawn = 23 }
    public struct PawnDrawParms { public UnityEngine.Matrix4x4 matrix; public bool Portrait, DrawNow; }
    public struct PawnGraphicDrawRequest { public UnityEngine.Matrix4x4 preDrawnComputedMatrix; }
    public static class Extensions
    {
        public static float AltitudeFor(this AltitudeLayer a) => (int)a * 0.36585367f;
        public static bool NullOrEmpty<T>(this System.Collections.Generic.List<T> l) => l == null || l.Count == 0;
        public static bool IsHiddenFromPlayer(this Pawn p) => p.Hidden;
    }

    public class Pawn_DrawTracker
    {
        private Pawn pawn;
        public PawnTweener tweener = new PawnTweener();
        public PawnRenderer renderer = new PawnRenderer();
        public float SeededYOffset { get; }

        public Pawn_DrawTracker(Pawn pawn, float seeded) { this.pawn = pawn; SeededYOffset = seeded; }

        private float FlightYOffset() => pawn.flight == null ? 0f : 0.03658537f * pawn.flight.PositionOffsetFactor;

        public float DrawPosY => Pawn.PawnLayerAltitude + FlightYOffset() + SouthDrawsFrontPawn.OrderedYOffset(this, pawn);
    }
}
