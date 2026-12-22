// Harmony patches. Each one hands one vanilla path to Ignition only while its switch is on; off restores vanilla.
using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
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

    /// <summary>A front cell's flame outlives its plant (fire cost, 2026-12-18). Vanilla ends a fire that finds nothing
    /// flammable in its cell at its 150-tick check; while the moving front still holds the cell, Ignition stood a new
    /// 0.2 flame there on its next step, so a wide front destroyed and spawned about ten Fire things a tick (7 of 18 ms a
    /// tick at 3,600 fires). The same flame now stays, at the size the new one had; the front ends it when the cell is spent.</summary>
    [HarmonyPatch(typeof(Fire), "DoComplexCalcs")]
    public static class Patch_Fire_DoComplexCalcs_KeepFrontFlame
    {
        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            MethodInfo destroy = AccessTools.Method(typeof(Thing), nameof(Thing.Destroy));
            MethodInfo hook = AccessTools.Method(typeof(Patch_Fire_DoComplexCalcs_KeepFrontFlame), nameof(EndOrKeep));
            bool done = false;
            foreach (CodeInstruction ci in instructions)
            {
                if (!done && ci.Calls(destroy))
                {
                    done = true;
                    yield return new CodeInstruction(OpCodes.Call, hook).WithLabels(ci.labels).WithBlocks(ci.blocks);
                    continue;
                }
                yield return ci;
            }
            if (!done) Log.Warning("[Ignition] Fire.DoComplexCalcs has no Destroy call to hand to the front; fires end as vanilla ends them.");
        }

        public static void EndOrKeep(Thing thing, DestroyMode mode)
        {
            if (!RM_IgnitionProf.NoFix && RM_IgnitionSettings.movingFireEnabled && thing is Fire f && f.parent == null && f.Spawned)
            {
                RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(f.Map);
                if (comp != null && comp.FrontHolds(f.Position))
                {
                    if (f.fireSize > RM_IgnitionMapComponent.KeptFlameSize) f.fireSize = RM_IgnitionMapComponent.KeptFlameSize;
                    return;
                }
            }
            thing.Destroy(mode);
        }
    }

    /// <summary>Which fire is ticking now: a fire attempt made during a free ground fire's own tick is ground spread
    /// (vanilla's or any mod's carry from that fire), and the one spread producer while moving fire is on is the edge.</summary>
    [HarmonyPatch(typeof(Fire), "TickInterval")]
    public static class Patch_Fire_TickInterval
    {
        [ThreadStatic] public static Fire Ticking;

        public static void Prefix(Fire __instance) => Ticking = __instance;

        public static void Postfix(Fire __instance, int delta) => CompRM_IgnitionFireKind.Of(__instance)?.Step(delta);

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

    /// <summary>
    /// With a burn standing and the game above normal speed, a section's printed mesh follows its changes on every
    /// fifth frame instead of every frame (sections take turns). Burning grass changes the sections under a front on
    /// every tick, and the base game rebuilds each changed section in view on every frame: 4.3 ms of a frame at 3x with
    /// 450 flames in view, a quarter of what kept 3x from holding its speed (review 021, N2, measured 2026-12-19).
    /// Paused or at normal speed nothing changes, so a paused look is always current.
    /// </summary>
    [HarmonyPatch(typeof(Section), nameof(Section.TryUpdate))]
    public static class Patch_Section_TryUpdate_PacedInBurn
    {
        public const int PaceFrames = 5;
        public const int MinFrontFires = 150;
        private static int cachedFrame = -1;
        private static Map cachedMap;
        private static bool cachedPaced;
        internal static long skipped;

        internal static bool Paced(Map map)
        {
            int f = UnityEngine.Time.frameCount;
            if (f == cachedFrame && map == cachedMap) return cachedPaced;
            cachedFrame = f;
            cachedMap = map;
            TickManager tm = Find.TickManager;
            cachedPaced = !RM_IgnitionProf.NoFix && tm != null && !tm.Paused && tm.CurTimeSpeed > TimeSpeed.Normal
                && (map?.GetComponent<RM_IgnitionMapComponent>()?.FrontCount ?? 0) >= MinFrontFires;
            return cachedPaced;
        }

        public static bool Prefix(Section __instance, ref bool __result)
        {
            if (__instance.dirtyFlags == 0UL || !Paced(__instance.map)) return true;
            int turn = __instance.botLeft.x / 17 + 2 * (__instance.botLeft.z / 17);
            if ((UnityEngine.Time.frameCount + turn) % PaceFrames == 0) return true;
            skipped++;
            __result = false;
            return false;
        }
    }

    /// <summary>
    /// The base game takes a thing off the map's lists by a search from the front of each list through the generic
    /// comparer (ListerThings.RemoveSwap: IndexOf, then swap with the last). On a map of 40,000 to 70,000 things that
    /// search was a quarter of every tick under a large burn, which destroys two to four things a tick (burnt grass,
    /// spent flames): 0.16 ms a removal, 1.2 of 4.9 ms a tick at 3,500 flames (review 021, N2, measured 2026-12-19).
    /// This finds the same thing by reference in the list's own array, from the end (what a fire destroys is mostly
    /// young), and removes it the same way: swap with the last. The lists end up exactly as the base game leaves them.
    /// </summary>
    [HarmonyPatch(typeof(ListerThings), "RemoveSwap")]
    public static class Patch_ListerThings_RemoveSwap_FastFind
    {
        private static readonly AccessTools.FieldRef<List<Thing>, Thing[]> Items = MakeItems();
        internal static long fast;

        private static AccessTools.FieldRef<List<Thing>, Thing[]> MakeItems()
        {
            try { return AccessTools.FieldRefAccess<List<Thing>, Thing[]>("_items"); }
            catch (Exception e)
            {
                Log.Warning("[Ignition] the quick list removal is off (no List._items here): " + e.Message);
                return null;
            }
        }

        public static bool Prefix(List<Thing> list, Thing t)
        {
            if (Items == null || list == null || RM_IgnitionProf.NoFix) return true;
            int n = list.Count;
            if (n < 64) return true;
            Thing[] a = Items(list);
            if (a == null || a.Length < n) return true;
            int i = n - 1;
            while (i >= 0 && !ReferenceEquals(a[i], t)) i--;
            if (i >= 0)
            {
                list[i] = a[n - 1];
                list.RemoveAt(n - 1);
            }
            fast++;
            return false;
        }
    }
}
