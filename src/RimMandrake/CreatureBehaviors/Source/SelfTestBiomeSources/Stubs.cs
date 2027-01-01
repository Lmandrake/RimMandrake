// The game types that RM_MapComponent_BiomeSound names, with only as much behaviour as Program.cs reads.
using System;
using System.Collections.Generic;

namespace UnityEngine
{
    public static class Mathf
    {
        public static float Clamp(float v, float a, float b) => v < a ? a : v > b ? b : v;
        public static float Clamp01(float v) => Clamp(v, 0f, 1f);
        public static float Max(float a, float b) => Math.Max(a, b);
        public static float Min(float a, float b) => Math.Min(a, b);
        public static float Lerp(float a, float b, float t) => a + (b - a) * Clamp01(t);
        public static float Sqrt(float v) => (float)Math.Sqrt(v);
        public static int CeilToInt(float v) => (int)Math.Ceiling(v);
        public static float MoveTowards(float a, float b, float d) => Math.Abs(b - a) <= d ? b : a + Math.Sign(b - a) * d;
    }
    public static class Time { public static float realtimeSinceStartup; }
    public class AudioClip { }
    public class AudioSource { public bool isPlaying; public AudioClip clip; public void Stop() { } }
    public struct Vector3 { public float x, y, z; }
}

namespace Verse
{
    using UnityEngine;
    using Verse.Sound;

    public struct IntVec3
    {
        public int x, y, z;
        public IntVec3(int x, int y, int z) { this.x = x; this.y = y; this.z = z; }
        public static IntVec3 Invalid => new IntVec3(-1000, 0, -1000);
        public static IntVec3 operator +(IntVec3 a, IntVec3 b) => new IntVec3(a.x + b.x, a.y + b.y, a.z + b.z);
        public bool InBounds(Map map) => x >= 0 && z >= 0 && x < map.size && z < map.size;
        public bool InHorDistOf(IntVec3 o, float d) => (x - o.x) * (x - o.x) + (z - o.z) * (z - o.z) <= d * d;
        public bool Fogged(Map map) => false;
        public Building GetEdifice(Map map) => null;
        public Plant GetPlant(Map map) => null;
    }
    public struct CellRect
    {
        public int minX, minZ, maxX, maxZ;
        public int Width => maxX - minX + 1;
        public int Height => maxZ - minZ + 1;
        public IntVec3 CenterCell => new IntVec3(minX + Width / 2, 0, minZ + Height / 2);
        public bool Contains(IntVec3 c) => c.x >= minX && c.x <= maxX && c.z >= minZ && c.z <= maxZ;
    }
    public struct FloatRange
    {
        public float min, max;
        public FloatRange(float a, float b) { min = a; max = b; }
        public bool Includes(float v) => v >= min && v <= max;
    }
    public class CurvePoint { public CurvePoint(float x, float y) { } }
    public class SimpleCurve : System.Collections.IEnumerable
    {
        public void Add(CurvePoint p) { }
        public float Evaluate(float x) => 1f;
        public System.Collections.IEnumerator GetEnumerator() { yield break; }
    }

    public static class GenList { public static bool NullOrEmpty<T>(this IList<T> l) => l == null || l.Count == 0; }

    public class DefModExtension { public virtual IEnumerable<string> ConfigErrors() { yield break; } }
    public class Def
    {
        public string defName = "def";
        public List<DefModExtension> modExtensions = new List<DefModExtension>();
        public T GetModExtension<T>() where T : DefModExtension
        {
            foreach (DefModExtension e in modExtensions) if (e is T t) return t;
            return null;
        }
    }
    public class ThingDef : Def { public BuildingProps building; public PlantProps plant; public bool IsBuildingArtificial; }
    public class BuildingProps { public bool isNaturalRock; }
    public class PlantProps { public bool IsTree; }
    public class Building { public ThingDef def; }
    public class Plant { public ThingDef def; }
    public class TerrainDef : Def { public TerrainDef smoothedTerrain; }
    public class BiomeDef : Def { }
    public class JobDef : Def { }

    public class MapComponent
    {
        public Map map;
        public MapComponent(Map map) { this.map = map; }
        public virtual void MapComponentUpdate() { }
        public virtual void MapRemoved() { }
        public virtual void FinalizeInit() { }
    }
    public class Map
    {
        public int size = 400;
        private readonly BiomeDef biome = new BiomeDef();
        public bool loading;     // while a saved map is read, it has no tile yet, and the game's own getter throws
        public BiomeDef Biome => loading ? throw new System.ArgumentOutOfRangeException("index") : biome;
        public MapPawns mapPawns = new MapPawns();
        public WindManager windManager = new WindManager();
        public TerrainGrid terrainGrid = new TerrainGrid();
        public List<object> components = new List<object>();
        public T GetComponent<T>() where T : class
        {
            foreach (object c in components) if (c is T t) return t;
            return null;
        }
    }
    public class MapPawns { public List<Pawn> AllPawnsSpawned = new List<Pawn>(); }
    public class WindManager { public float WindSpeed = 1f; }
    public class TerrainGrid
    {
        private readonly TerrainDef soil = new TerrainDef { defName = "Soil" };
        public TerrainDef TerrainAt(IntVec3 c) => soil;
    }

    public class RaceProperties { public bool Animal = true; public List<LifeStageAge> lifeStageAges = new List<LifeStageAge>(); }
    public class LifeStageDef { public float voxPitch = 1f, voxVolume = 1f; }
    public class LifeStageAge { public LifeStageDef def = new LifeStageDef(); public SoundDef soundCall, soundAngry; }
    public class Pawn_AgeTracker { public LifeStageDef CurLifeStage = new LifeStageDef(); public int CurLifeStageIndex; }
    public class Pawn_MindState { public int lastHarmTick = -99999; }
    public class Pawn
    {
        public ThingDef def = new ThingDef { defName = "RM_Beast" };
        public RaceProperties RaceProps = new RaceProperties();
        public Pawn_AgeTracker ageTracker = new Pawn_AgeTracker();
        public Pawn_MindState mindState = new Pawn_MindState();
        public bool Spawned = true, Dead, Downed, InAggroMentalState, invisible;
        public bool Awake() => true;
        public bool IsPsychologicallyInvisible() => invisible;
        public IntVec3 Position;
        public Map Map;
        public Vector3 DrawPos;
        public JobDef CurJobDef;
        public float BodySize = 1f;
        public int thingIDNumber;
        public object comp;
        public T TryGetComp<T>() where T : class => comp as T;
    }
    public struct TargetInfo
    {
        public IntVec3 cell;
        public TargetInfo(IntVec3 cell, Map map) { this.cell = cell; }
    }

    public static class Find
    {
        public static Map CurrentMap;
        public static TickManager TickManager = new TickManager();
        public static CameraDriver CameraDriver = new CameraDriver();
    }
    public class TickManager { public bool Paused; public int TicksGame; }
    public class CameraDriver { public IntVec3 MapPosition; public CellRect CurrentViewRect; }
    public static class GenLocalDate { public static float DayPercent(Map map) => 0.5f; }
    public static class Prefs { public static float VolumeAmbient = 1f, VolumeGame = 1f; }

    public class SoundDef : Def
    {
        public bool sustain, isUndefined;
        public readonly List<IntVec3> played = new List<IntVec3>();
        public void PlayOneShot(SoundInfo info)
        {
            played.Add(info.cell);
            RimMandrake.CreatureBehaviors.RM_Acoustics.lastSource = new AudioSource { isPlaying = true };
        }
        public Sustainer TrySpawnSustainer(SoundInfo info) => null;
    }
}

namespace Verse.AI { }

namespace Verse.Sound
{
    public enum MaintenanceType { PerFrame }
    public struct SoundInfo
    {
        public IntVec3 cell;
        public float pitchFactor, volumeFactor;
        public static SoundInfo InMap(TargetInfo t) => new SoundInfo { cell = t.cell };
        public static SoundInfo OnCamera(MaintenanceType m) => default;
    }
    public class Sustainer { public bool Ended; public SoundInfo info; public void End() { } public void Maintain() { } }
}

namespace RimWorld
{
    using Verse;
    public static class JobDefOf
    {
        public static JobDef Flee = new JobDef(), FleeAndCower = new JobDef(), FleeAndCowerShort = new JobDef(), AttackMelee = new JobDef();
    }
    public static class LifeStageUtility
    {
        public static void PlayNearestLifestageSound(Pawn p, Func<LifeStageAge, SoundDef> sound, object a, object b) { }
    }
}

namespace RimWorld.Planet { public static class WorldRendererUtility { public static bool WorldSelected; } }

namespace RimMandrake.CreatureBehaviors
{
    using UnityEngine;
    using Verse;

    public static class RM_CreatureBehaviorsSettings
    {
        public static bool biomeCreaturesEnabled = true, biomeWindEnabled = true, biomeLiquidsEnabled = true;
        public static float biomeCreaturesVolume = 1f, biomeWindVolume = 1f, biomeLiquidsVolume = 1f;
    }
    public class RM_CompSandSwim { public bool Submerged; }
    public class RM_MapComponent_SilenceCue { public bool IsHushed; }
    public static class RM_Acoustics
    {
        public static float voiceCarry;
        public static AudioSource lastSource;
        public static RM_SoundForm lastForm;
        public static int filtersAdded, paddedClips, unreadableClips;
        public static int LastingCount => 0;
        public static float OutsideBy(Vector3 at) => 0f;
        public static RM_SoundForm FormAt(RM_BiomeSoundExtension place, float outside, float carry) => new RM_SoundForm { gain = 1f, lowPass = 20000f };
        public static void FollowTheCamera(RM_BiomeSoundExtension place) { }
        public static void SetLoopTones(SoundDef def, float lowPass) { }
    }
    public static class RM_BiomeSoundLog
    {
        public static bool on;
        public static string kind, who;
        public static void Loop(SoundDef def, float loudness, float wind, float nearness, float lowPass) { }
        public static void Note(string what, string text) { }
        public static void Listen() { }
    }
}
