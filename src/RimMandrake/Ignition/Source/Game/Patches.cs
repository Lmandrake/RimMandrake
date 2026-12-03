// Harmony patches. Each one hands one vanilla path to Ignition only while its switch is on; off restores vanilla.
using System;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    /// <summary>The moving edge owns ground spread: a free (unattached) vanilla Fire does not spread on its own while moving
    /// fire is on. Heat, damage, attachments and firefighting stay vanilla.</summary>
    [HarmonyPatch(typeof(Fire), "TrySpread")]
    public static class Patch_Fire_TrySpread
    {
        public static bool Prefix(Fire __instance)
        {
            if (!RM_IgnitionSettings.movingFireEnabled || __instance.parent != null) return true;
            return RM_IgnitionMapComponent.Of(__instance.Map) == null;
        }
    }

    /// <summary>Which fire is ticking now: a fire attempt made during a free ground fire's own tick is ground spread
    /// (vanilla's or any mod's carry from that fire), and the one spread producer while moving fire is on is the edge.</summary>
    [HarmonyPatch(typeof(Fire), "TickInterval")]
    public static class Patch_Fire_TickInterval
    {
        [ThreadStatic] public static Fire Ticking;

        public static void Prefix(Fire __instance) => Ticking = __instance;

        public static Exception Finalizer(Exception __exception)
        {
            Ticking = null;
            return __exception;
        }
    }

    /// <summary>IgnitionLaw for every native ignition route (FireUtility.TryStartFireIn): Ignition's brakes (wet fuel,
    /// spent ground, declared submersion) hold against any source, and ground spread from a free fire's own tick is the
    /// moving edge's alone. With moving fire off, vanilla decides everything.</summary>
    [HarmonyPatch(typeof(FireUtility), nameof(FireUtility.TryStartFireIn))]
    public static class Patch_FireUtility_TryStartFireIn
    {
        public static bool Prefix(IntVec3 c, Map map, ref bool __result)
        {
            if (!RM_IgnitionSettings.movingFireEnabled) return true;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(map);
            if (m == null || m.wetness == null) return true;
            Fire ticking = Patch_Fire_TickInterval.Ticking;
            bool groundSpread = ticking != null && ticking.parent == null && ticking.Map == map;
            if (groundSpread || m.IgnitionBrakes(c))
            {
                __result = false;
                return false;
            }
            return true;
        }
    }

    /// <summary>Extinguish damage that reaches a free fire marks its cell as put out (fuel stays), apart from a flame
    /// that shrank away on its own.</summary>
    [HarmonyPatch(typeof(DamageWorker_Extinguish), nameof(DamageWorker_Extinguish.Apply))]
    public static class Patch_Extinguish_Apply
    {
        public static void Prefix(Thing victim)
        {
            if (victim is Fire f && f.parent == null && f.Spawned)
                RM_IgnitionMapComponent.Of(f.Map)?.NotePutOut(f.Position);
        }
    }

    /// <summary>A pawn that dies of its health while breathing harmful air is a breathing death of the map it died on,
    /// whichever health entry ended it (a vanilla tox gas death included).</summary>
    [HarmonyPatch(typeof(Pawn), nameof(Pawn.Kill))]
    public static class Patch_Pawn_Kill
    {
        public static void Prefix(Pawn __instance, DamageInfo? dinfo, out Map __state)
        {
            __state = dinfo == null && !__instance.Dead ? __instance.MapHeld : null;
        }

        public static void Postfix(Pawn __instance, Map __state)
        {
            if (__state == null || !__instance.Dead || !RM_IgnitionSettings.breathingAndEyesEnabled) return;
            __instance.TryGetComp<RM_CompBreathingWatch>()?.NoteDeath(RM_IgnitionMapComponent.Of(__state));
        }
    }
}
