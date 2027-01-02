using System;
using System.Collections.Generic;
using System.Reflection;

namespace HarmonyLib
{
    public class Harmony
    {
        public Harmony(string id) { }
        public void Patch(MethodBase m, HarmonyMethod pre = null, HarmonyMethod post = null, HarmonyMethod finalizer = null) { }
    }
    public class HarmonyMethod { public HarmonyMethod(Type t, string name) { } }
    public static class AccessTools
    {
        public delegate ref F FieldRef<in T, F>(T instance);
        private const BindingFlags Flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static | BindingFlags.Instance;
        public static FieldRef<T, F> FieldRefAccess<T, F>(string name)
        {
            if (typeof(T) == typeof(GiddyUp.Jobs.JobDriver_Mounted) && name == "_interrupted")
                return (FieldRef<T, F>)(object)(FieldRef<GiddyUp.Jobs.JobDriver_Mounted, bool>)((GiddyUp.Jobs.JobDriver_Mounted d) => ref d._interrupted);
            throw new NotSupportedException(typeof(T).Name + "." + name);
        }
        public static FieldInfo Field(Type t, string name) => t?.GetField(name, Flags);
        public static MethodInfo Method(Type t, string name, Type[] p = null)
            => p == null ? t?.GetMethod(name, Flags) : t?.GetMethod(name, Flags, null, p, null);
        public static MethodInfo PropertySetter(Type t, string name) => t?.GetProperty(name, Flags)?.GetSetMethod(true);
        public static Type TypeByName(string name) => null;
    }
}

namespace UnityEngine
{
    public struct Rect { }
    public struct Color { public float a; }
    public struct Matrix4x4 { public float m13; }
    public class Texture2D { public int width, height; public Color GetPixel(int x, int y) => default; }
    public static class Mathf { public static int RoundToInt(float f) => (int)Math.Round(f); public static float Round(float f) => (float)Math.Round(f); }
}

namespace Verse
{
    [AttributeUsage(AttributeTargets.Class)] public class StaticConstructorOnStartupAttribute : Attribute { }
    public static class Log { public static void Message(string s) { } public static void Warning(string s) { } }
    public class TickManager { public int TicksGame; }
    public static class Find { public static TickManager TickManager = new TickManager(); }
    public struct IntVec3
    {
        public int x, z;
        public IntVec3(int x, int z) { this.x = x; this.z = z; }
        public float DistanceTo(IntVec3 o) => (float)Math.Sqrt((x - o.x) * (x - o.x) + (z - o.z) * (z - o.z));
        public int DistanceToSquared(IntVec3 o) => (x - o.x) * (x - o.x) + (z - o.z) * (z - o.z);
        public bool CloseToEdge(Map m, int dist) => false;
    }
    public struct LocalTargetInfo { public bool IsValid; public IntVec3 Cell; public Thing Thing; }
    public class JobDef { public string defName; }
    public class ThingDef { }
    public static class ThingDefOf { public static ThingDef Fire = new ThingDef(); }
    public struct DamageInfo { public Thing Instigator { get; set; } }
    public class Thing { public int thingIDNumber; public IntVec3 Position; public Map Map; public bool Spawned = true; public RimWorld.Faction Faction; }
    public class Pawn_CarryTracker { public Thing CarriedThing; }
    public class PawnCapacitiesHandler { public float GetLevel(object cap) => 1f; }
    public class HediffSet { public float BleedRateTotal; }
    public class Pawn_HealthTracker { public PawnCapacitiesHandler capacities; public HediffSet hediffSet; public bool HasHediffsNeedingTend() => false; }
    public class RaceProperties { public bool Animal; }
    public class Map { public AI.AttackTargetsCache attackTargetsCache = new AI.AttackTargetsCache(); }
    public class PawnRenderNode { }
    public class PawnKindLifeStage { }
    public class PawnKindDef { public ThingDef race; public List<PawnKindLifeStage> lifeStages; }
    public static class DefDatabase<T> { public static List<T> AllDefsListForReading = new List<T>(); }
    public class Pawn : Thing
    {
        public bool Dead, Downed, InMentalState, Drafted, InCaravan;
        public JobDef CurJobDef;
        public LocalTargetInfo TargetCurrentlyAimingAt;
        public Pawn_CarryTracker carryTracker;
        public AI.Pawn_PathFollower pather;
        public AI.Pawn_MindState mindState;
        public AI.Pawn_JobTracker jobs;
        public Pawn_HealthTracker health;
        public RaceProperties RaceProps;
        public object skills;
        public GiddyUp.ExtendedPawnData ExtData = new GiddyUp.ExtendedPawnData();
        public float GetStatValue(object stat) => 4.6f;
        public bool HasAttachment(ThingDef d) => false;
        public void PostApplyDamage(DamageInfo dinfo, float totalDamageDealt) { }
    }
    public abstract class ModSettings { public virtual void ExposeData() { } }
    public static class Scribe_Values { public static void Look<T>(ref T v, string label, T def = default) { } }
    public class ModContentPack { }
    public abstract class Mod
    {
        protected Mod(ModContentPack c) { }
        public T GetSettings<T>() where T : ModSettings, new() => new T();
        public virtual string SettingsCategory() => "";
        public virtual void WriteSettings() { }
        public virtual void DoSettingsWindowContents(UnityEngine.Rect r) { }
    }
    public class Listing_Standard
    {
        public bool maxOneColumn;
        public void Begin(UnityEngine.Rect r) { }
        public void CheckboxLabeled(string l, ref bool v, string t = null) { }
        public void GapLine() { }
        public float SliderLabeled(string l, float v, float min, float max) => v;
        public void Gap() { }
        public bool ButtonText(string l) => false;
        public void End() { }
    }
}

namespace Verse.AI
{
    public struct ThinkResult { public Job Job; }
    public class Job { public JobDef def; public LocalTargetInfo targetA; }
    public class DutyDef { }
    public class PawnDuty { public DutyDef def; }
    public class Pawn_MindState { public PawnDuty duty; }
    public class Pawn_PathFollower { public bool MovingNow; public LocalTargetInfo Destination; }
    public class JobDriver { public Pawn pawn; }
    public class Pawn_JobTracker { public JobDriver curDriver; }
    public interface IAttackTarget { bool ThreatDisabled(Pawn p); Thing Thing { get; } }
    public class AttackTargetsCache { public List<IAttackTarget> TargetsHostileToColony = new List<IAttackTarget>(); }
}

namespace RimWorld
{
    public class Faction { public static Faction OfPlayer = new Faction(); public bool HostileTo(Faction o) => false; }
    public class IncidentParms { public Faction faction; }
    public static class DutyDefOf
    {
        public static Verse.AI.DutyDef TravelOrWait = new Verse.AI.DutyDef(), TravelOrLeave = new Verse.AI.DutyDef(),
            PrepareCaravan_GatherAnimals = new Verse.AI.DutyDef(), PrepareCaravan_GatherDownedPawns = new Verse.AI.DutyDef();
    }
    public static class StatDefOf { public static object MoveSpeed, Mass; }
    public static class MassUtility { public static float Capacity(Verse.Pawn p) => 100f; public static float GearAndInventoryMass(Verse.Pawn p) => 0f; }
    public static class PawnCapacityDefOf { public static object Moving; }
    public class CompAnimalPenMarker { }
    public static class AnimalPenUtility { public static CompAnimalPenMarker GetPenAnimalShouldBeTakenTo(Verse.Pawn roper, Verse.Pawn animal, out string jobFailReason, bool forced = false) { jobFailReason = null; return null; } }
    public class Pawn_DraftController { public Verse.Pawn pawn; public bool Drafted { get; set; } }
    public static class GenHostility { public static bool HostileTo(this Verse.Thing a, Verse.Thing b) => false; }
}

namespace RimWorld.Planet
{
    public static class CaravanFormingUtility { public static bool IsFormingCaravan(this Verse.Pawn p) => p.InCaravan; }
}

namespace GiddyUp
{
    public static class ModSettings_GiddyUp
    {
        public static bool battleMountsEnabled, saddleUpEnabled, mechanoidsEnabled, giveCaravanSpeed, noMountedHunting, disregardAnimalCarryingCapacity;
        public static int minAutoMountDistance, enemyMountChance, enemyMountChancePreInd;
        public static Dictionary<string, float> offsetCache = new Dictionary<string, float>();
    }
    public class ExtendedPawnData { public Verse.Pawn Rider { get; set; } public Verse.Pawn Mount { get; set; } public Verse.Pawn ReservedMount; public Verse.Pawn ReservedBy; }
    public static class MountUtility
    {
        public static bool GenerateMounts(RimWorld.IncidentParms parms) => false;
        public static Verse.AI.ThinkResult? GoMount(Verse.Pawn rider, Verse.Pawn animal, Verse.AI.ThinkResult? thinkResult) => thinkResult;
        public static void Dismount(Verse.Pawn rider, bool ropeIfNeeded = false) { }
        public static void TryAutoMount(Verse.Pawn pawn, ref Verse.AI.ThinkResult thinkResult) { }
        public static bool GetBestAnimal(Verse.Pawn pawn, out Verse.Pawn bestAnimal, Verse.IntVec3 firstTarget, float pawnTargetDistance) { bestAnimal = null; return false; }
        public static bool IsMounted(this Verse.Pawn p) => p?.ExtData?.Mount != null;
        public static ExtendedPawnData GetExtendedPawnData(this Verse.Pawn p) => p.ExtData;
        public static void InvoluntaryDismount(this Verse.Pawn rider, Verse.Pawn mount, ExtendedPawnData data) { if (data != null) data.Mount = null; if (mount?.ExtData != null) mount.ExtData.Rider = null; }
    }
    public static class IsMountableUtility
    {
        public static bool IsTooHeavy(this Verse.Pawn rider, Verse.Pawn animal) => false;
        public static bool IsInPoorCondition(this Verse.Pawn animal) => false;
    }
    public static class StatPart_Riding { public static float GetRidingSpeed(float baseSpeed, Verse.Pawn animal, object skills) => baseSpeed; }
    public static class TextureUtility
    {
        public static string FormatKey(Verse.PawnKindDef pk, int stage) => "";
        public static float? SetDrawOffset(Verse.PawnKindLifeStage ls) => null;
        public static int GetBackHeight(UnityEngine.Texture2D t) => 0;
    }
    public static class ResourceBank { public static class JobDefOf { public static Verse.JobDef WaitForRider = new Verse.JobDef { defName = "WaitForRider" }; } }
}

namespace GiddyUp.Jobs
{
    public class JobDriver_Mounted : Verse.AI.JobDriver
    {
        public static Dictionary<Verse.JobDef, bool> AllowedJobs = new Dictionary<Verse.JobDef, bool>();
        public Verse.Pawn Rider;
        public bool IsParking;
        public bool _interrupted;
        public void TryAttackEnemy() { }
        public bool RiderShouldDismount() => _interrupted;
    }
}
