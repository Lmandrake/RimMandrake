// The game types that RM_CompTentacleLimb names, with only as much behaviour as Program.cs reads.
using System;
using System.Collections.Generic;

namespace Verse
{
    public struct IntVec3
    {
        public int x, y, z;
        public static IntVec3 operator -(IntVec3 a, IntVec3 b) => a;
        public int LengthHorizontalSquared => x * x + z * z;
        public bool InBounds(Map map) => true;
        public bool Standable(Map map) => true;
    }
    public struct IntRange
    {
        public int min, max;
        public IntRange(int a, int b) { min = a; max = b; }
        public int RandomInRange => min;
    }
    public enum DestroyMode { Vanish }
    public enum ProgramState { Playing }
    public static class Current { public static ProgramState ProgramState = ProgramState.Playing; }
    public class TickManager { public int TicksGame; }
    public static class Find { public static Map CurrentMap; public static TickManager TickManager = new TickManager(); }
    public class Map
    {
        public MapPawns mapPawns = new MapPawns();
        public T GetComponent<T>() where T : class => null;
    }
    public class MapPawns { public List<Pawn> AllPawnsSpawned = new List<Pawn>(); }
    public class ThingDef { public int stackLimit = 75; }
    public class Thing
    {
        public int stackCount, HitPoints, MaxHitPoints;
        public bool Spawned, Destroyed;
        public Map Map;
        public IntVec3 Position;
        public object comp;
        public bool IsHashIntervalTick(int n) => false;
        public void Destroy(DestroyMode mode)
        {
            Destroyed = true;
            Spawned = false;
            Map was = Map;
            Map = null;
            (comp as ThingComp)?.PostDeSpawn(was, mode);
        }
    }
    public class ThingWithComps : Thing { }
    public class CompProperties
    {
        public Type compClass;
        public virtual IEnumerable<string> ConfigErrors(ThingDef parentDef) { yield break; }
    }
    public class ThingComp
    {
        public ThingWithComps parent;
        public CompProperties props;
        public virtual void PostSpawnSetup(bool respawningAfterLoad) { }
        public virtual void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish) { }
        public virtual void CompTick() { }
        public virtual void PostPreApplyDamage(ref DamageInfo dinfo, out bool absorbed) { absorbed = false; }
        public virtual void PostPostApplyDamage(DamageInfo dinfo, float totalDamageDealt) { }
        public virtual void PostExposeData() { }
    }
    public class BodyPartRecord { }
    public class BodyDef { public BodyPartRecord corePart; }
    public class RaceProperties { public BodyDef body; }
    public class Faction { public bool IsPlayer; }
    public class Pawn : Thing
    {
        public bool Dead, Downed, IsColonist;
        public RaceProperties RaceProps;
        public Faction Faction;
        public void TakeDamage(DamageInfo d) { }
    }
    public class DamageDef { }
    public struct DamageInfo
    {
        public DamageInfo(DamageDef def, float amount, float pen, float angle, Thing instigator, BodyPartRecord part) { }
    }
    public static class GenAdjFast { public static IEnumerable<IntVec3> AdjacentCells8Way(IntVec3 c) { yield break; } }
    public static class GenSight { public static bool LineOfSight(IntVec3 a, IntVec3 b, Map map) => true; }
    public enum ThingPlaceMode { Near }
    public static class GenPlace { public static bool TryPlaceThing(Thing t, IntVec3 c, Map map, ThingPlaceMode mode) => true; }
    public static class ThingMaker { public static Thing MakeThing(ThingDef def) => new Thing(); }
    public static class Scribe_Values { public static void Look<T>(ref T v, string label, T fallback) { } }
    public class SoundDef { public static int plays; }
    public static class DefDatabase<T> where T : class, new()
    {
        private static readonly T one = new T();
        public static T GetNamedSilentFail(string name) => one;
    }
    public struct TargetInfo { public TargetInfo(IntVec3 c, Map map) { } }
}

namespace Verse.Sound
{
    using Verse;
    public static class SoundStarter { public static void PlayOneShot(this SoundDef def, TargetInfo at) => SoundDef.plays++; }
}

namespace RimWorld
{
    using Verse;
    public static class DamageDefOf { public static DamageDef Cut = new DamageDef(); }
}

namespace UnityEngine { public static class Mathf { public static int Clamp(int v, int a, int b) => v < a ? a : v > b ? b : v; } }

namespace RimMandrake.EnvironmentalHazards
{
    using Verse;
    public class RM_MapComponent_TheTenant
    {
        public void BeginRescueWindow(Pawn p) { }
        public void CleanSplashDespawn(Pawn p) { }
    }
}

namespace RimMandrake.FeverWood
{
    using Verse;
    public class RM_MapComponent_TentacleWatch
    {
        public void Notify_SentinelUp() { }
        public void Notify_SentinelDown() { }
        public void OnLimbRetreated(int ticks) { }
        public void OnLimbSevered(int ticks) { }
        public void OnPorterAttacked() { }
    }
    public static class RM_TentacleLoot { public static ThingDef RollLoot(out int count) { count = 0; return null; } }
    public static class RM_FeverWoodSettings { public static bool tentacleLimbLingerEnabled = true; public static float tentacleLimbLingerHours = 6f; }
}
