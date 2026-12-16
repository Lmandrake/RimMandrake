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

        public static void Finalizer()
        {
            Ticking = null;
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

    /// <summary>Pass the lethal health entry to the breathing watch for attribution on the pawn's map.</summary>
    [HarmonyPatch(typeof(Pawn), nameof(Pawn.Kill))]
    public static class Patch_Pawn_Kill
    {
        public static void Prefix(Pawn __instance, DamageInfo? dinfo, out (Map map, bool inToxGas) __state)
        {
            Map map = dinfo == null && !__instance.Dead ? __instance.MapHeld : null;
            bool inToxGas = map != null && __instance.Spawned &&
                            map.gasGrid.DensityAt(__instance.Position, GasType.ToxGas) > 0;
            __state = (map, inToxGas);
        }

        public static void Postfix(Pawn __instance, Hediff exactCulprit, (Map map, bool inToxGas) __state)
        {
            if (__state.map == null || !__instance.Dead || !RM_IgnitionSettings.breathingAndEyesEnabled) return;
            __instance.TryGetComp<RM_CompBreathingWatch>()?.NoteDeath(RM_IgnitionMapComponent.Of(__state.map), exactCulprit, __state.inToxGas);
        }
    }

    /// <summary>Ash on a cell slows walking as the same depth of snow or sand does (the cost RM_IgnitionMapComponent keeps).</summary>
    [HarmonyPatch(typeof(Verse.AI.PathGrid), nameof(Verse.AI.PathGrid.CalculatedCostAt))]
    public static class Patch_PathGrid_CalculatedCostAt_Ash
    {
        public static void Postfix(Verse.AI.PathGrid __instance, IntVec3 c, ref int __result)
        {
            if (__result >= 10000 || __instance.def == null || __instance.def.flying) return;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(__instance.map);
            if (m == null) return;
            int a = m.AshPathCostAt(c);
            if (a > __result) __result = a;
        }
    }

    /// <summary>A plant hidden by deep ash or scorched under an active fire-start mark is not drawn (it stays alive in its real growth state).</summary>
    [HarmonyPatch(typeof(Plant), nameof(Plant.Print))]
    public static class Patch_Plant_Print_AshHides
    {
        public static bool Prefix(Plant __instance)
        {
            if (!__instance.Spawned) return true;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(__instance.Map);
            return m == null || (!m.AshHidesPlantAt(__instance.Position) && !m.FireStartMarkHidesPlantAt(__instance));
        }
    }

    /// <summary>Ash clumps under the ash cover are not drawn (RM_AshKernel.CoverHidesClumps): the cover draws the ash. The filth stays as a thing (cleaning, beauty and the sweep are unchanged).</summary>
    [HarmonyPatch(typeof(Thing), nameof(Thing.Print))]
    public static class Patch_Thing_Print_AshCoverHidesClumps
    {
        public static bool Prefix(Thing __instance)
        {
            if (__instance.def != ThingDefOf.Filth_Ash || !__instance.Spawned) return true;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(__instance.Map);
            return m == null || !m.AshClumpsHiddenAt(__instance.Position);
        }
    }
}
