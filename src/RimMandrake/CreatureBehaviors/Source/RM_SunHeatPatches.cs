using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // SOLAR_HEAT_EXPOSURE_1 — the three engine seams, one Harmony id.
    // (This assembly already references Harmony — RM_SightBlockPatches,
    // RM_PinnedSunPatches — so no new dependency.)
    //
    // §1 HEAT. Postfix on Thing.AmbientTemperature (getter), pawns only: a
    //    spawned pawn on a sun-heat biome FEELS its cell's sun as extra
    //    degrees. That property is the one input vanilla's whole heat path
    //    reads — HediffGiver_Heat (Heatstroke, and burns past +150 over the
    //    comfort max), ThoughtWorker_Hot, sleep comfort — so apparel
    //    insulation, the comfortable range and heatstroke keep exactly their
    //    vanilla meaning (MEASURED via RimSage: HediffGiver_Heat.
    //    OnIntervalPassed reads pawn.AmbientTemperature against
    //    SafeTemperatureRange). No new heat hediff. The offset is scaled by
    //    body size (RM_SunHeatMath.BodySizeFactor), which is what makes how
    //    long a pawn can stay in the open a function of its size.
    //
    // §4 PATHING. Postfix on Pawn_PathFollower.GenerateNewPathRequest (the
    //    ONE path patch): vanilla passes no IPathGridCustomizer for ordinary
    //    movement, so we attach the map's shared sun-cost grid to undrafted
    //    pawns' requests. Every vanilla job — eat, haul, flee, hunt, wander —
    //    then prefers shade-to-shade routes, with no job giver rewritten.
    //    Drafted pawns go where the player sends them.
    //
    // §6 LEGIBILITY. Postfix on Pawn.GetGizmos adds the sun-load bar
    //    (RM_Gizmo_SunLoad) for a selected pawn on a sun-heat map, and a
    //    postfix on Pawn.DrawExtraSelectionOverlays draws the back-to-shade
    //    ring round a selected drafted pawn (RM_DashRing, RM_ShadeHop.cs).
    //
    // All three are inert on every map whose biome carries no
    // RM_SunHeatExtension (only those maps are registered) and when the
    // settings turn the feature off.
    // ════════════════════════════════════════════════════════════════════
    [StaticConstructorOnStartup]
    public static class RM_SunHeatPatches
    {
        /// <summary>Worn shade at or above this and sun pathing leaves the
        /// pawn's routes alone.</summary>
        private const float CarriedShadeSkipsDetour = 0.7f;

        private static readonly Dictionary<Map, RM_MapComponent_ShadeGrid> heatMaps =
            new Dictionary<Map, RM_MapComponent_ShadeGrid>();

        static RM_SunHeatPatches()
        {
            Harmony harmony = new Harmony("mandrake.rm.creaturebehaviors.sunheat");
            TryPatch(harmony, AccessTools.PropertyGetter(typeof(Thing), nameof(Thing.AmbientTemperature)),
                nameof(Postfix_AmbientTemperature), "Direct Sun (felt temperature)");
            TryPatch(harmony, AccessTools.Method(typeof(Pawn_PathFollower), "GenerateNewPathRequest"),
                nameof(Postfix_GenerateNewPathRequest), "sun-cost pathing");
            TryPatch(harmony, AccessTools.Method(typeof(ThingDef), nameof(ThingDef.SpecialDisplayStats)),
                nameof(Postfix_SpecialDisplayStats), "sun-ward line on a garment's card");
            TryPatch(harmony, AccessTools.Method(typeof(Pawn), nameof(Pawn.GetGizmos)),
                nameof(Postfix_GetGizmos), "sun-load bar");
            TryPatch(harmony, AccessTools.Method(typeof(Pawn), nameof(Pawn.DrawExtraSelectionOverlays)),
                nameof(Postfix_DrawExtraSelectionOverlays), "back-to-shade ring");
        }

        private static void TryPatch(Harmony harmony, MethodInfo target, string postfix, string what)
        {
            try
            {
                if (target == null)
                {
                    Log.Warning("[RM CreatureBehaviors] sun heat: target for " + what + " not found; that part is off.");
                    return;
                }
                harmony.Patch(target, postfix: new HarmonyMethod(typeof(RM_SunHeatPatches), postfix));
            }
            catch (Exception e)
            {
                Log.Error("[RM CreatureBehaviors] sun heat: patch for " + what + " failed; that part is off: " + e);
            }
        }

        /// <summary>Called by every shade grid on FinalizeInit; only maps
        /// whose biome carries RM_SunHeatExtension are kept.</summary>
        public static void Register(Map map, RM_MapComponent_ShadeGrid grid)
        {
            // Drop maps from a previous game: quitting to the menu does not
            // always call MapRemoved, and a stale key would keep the fast
            // "no heat maps" exit from firing.
            if (heatMaps.Count > 0 && Find.Maps != null)
            {
                List<Map> stale = null;
                foreach (Map m in heatMaps.Keys)
                {
                    if (!Find.Maps.Contains(m))
                    {
                        (stale ??= new List<Map>()).Add(m);
                    }
                }
                if (stale != null)
                {
                    foreach (Map m in stale)
                    {
                        heatMaps.Remove(m);
                    }
                }
            }
            if (map != null && grid != null)
            {
                heatMaps[map] = grid;
            }
        }

        public static void Unregister(Map map)
        {
            if (map != null)
            {
                heatMaps.Remove(map);
            }
        }

        /// <summary>The active sun-heat grid for a pawn's map, or null.</summary>
        public static RM_MapComponent_ShadeGrid ActiveGridFor(Pawn pawn)
        {
            if (heatMaps.Count == 0 || pawn == null || !pawn.Spawned)
            {
                return null;
            }
            if (!heatMaps.TryGetValue(pawn.Map, out RM_MapComponent_ShadeGrid grid) || !grid.SunHeatActive)
            {
                return null;
            }
            return grid;
        }

        /// <summary>Degrees C of sun this pawn feels where it stands now.</summary>
        public static float SunOffsetFor(Pawn pawn, RM_MapComponent_ShadeGrid grid)
        {
            // ExposureFor = the cell's exposure (roof, cast, pitched shade gear,
            // a neighbour's parasol) plus the pawn's own worn parasol, times the weather's sun factor.
            float exposure = grid.ExposureFor(pawn);
            if (exposure <= 0f)
            {
                return 0f;
            }
            return RM_SunWard.Felt(pawn, RM_DirectSun.FeltOffsetC(exposure, grid.EffectiveHeatOffsetC, RM_CreatureBehaviorsSettings.sunHeatStrength,
                pawn.BodySize));   // owner card 2026-12-23: a worn robe and hood ward off the sun
        }

        public static void Postfix_AmbientTemperature(Thing __instance, ref float __result)
        {
            if (heatMaps.Count == 0 || !(__instance is Pawn pawn))
            {
                return;
            }
            try
            {
                RM_MapComponent_ShadeGrid grid = ActiveGridFor(pawn);
                if (grid != null)
                {
                    __result += SunOffsetFor(pawn, grid);
                }
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[RM CreatureBehaviors] sun heat: " + e, 0x5A17E47);
            }
        }

        public static void Postfix_SpecialDisplayStats(ThingDef __instance, ref IEnumerable<StatDrawEntry> __result)
        {
            if (__instance != null && __instance.IsApparel && __instance.HasModExtension<RM_SunWardExtension>())
            {
                __result = RM_SunWard.WithWardLine(__result, __instance);
            }
        }

        private static bool OurKit(PathRequest.IPathGridCustomizer customizer)
        {
            string assembly = customizer.GetType().Assembly.GetName().Name;
            return assembly != null && assembly.StartsWith("RimMandrake", StringComparison.Ordinal);
        }

        public static void Postfix_GenerateNewPathRequest(Pawn ___pawn, PathRequest __result)
        {
            if (heatMaps.Count == 0 || __result == null)
            {
                return;
            }
            // The engine takes one customizer per request. A slot that another kit of ours filled (EnvironmentalHazards'
            // barriers and routine route, FlowWorks' pit and swim grids) gets the two grids summed; before, the sun
            // stepped aside and no colonist took a shaded way (0 % of a walk in shade beside a roofed strip, DirectSun
            // on ArchSmall 2026-12-12). Vanilla's own customizers (breach raids, road generation) and other mods' are
            // left exactly alone.
            PathRequest.IPathGridCustomizer other = __result.customizer;
            if (other != null && (other is RM_SunPathCustomizer || !OurKit(other)))
            {
                return;
            }
            try
            {
                if (___pawn == null || ___pawn.Drafted)
                {
                    return;
                }
                RM_MapComponent_ShadeGrid grid = ActiveGridFor(___pawn);
                RM_SunPathCustomizer customizer = grid?.PathCustomizer;
                // SHADE_GEAR_FAMILY_1: a pawn carrying its own deep shade (a
                // parasol under an overhead sun) has no reason to detour.
                if (customizer != null
                    && RM_ShadeGear.WornCover(___pawn, out _) >= CarriedShadeSkipsDetour)
                {
                    return;
                }
                if (customizer != null)
                {
                    PathRequest.IPathGridCustomizer both = other == null ? customizer : grid.ComposedWith(other);
                    if (both != null)
                    {
                        __result.customizer = both;
                    }
                }
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[RM CreatureBehaviors] sun-cost pathing: " + e, 0x5A17E48);
            }
        }

        /// <summary>§6: the drafted-pawn back-to-shade ring (RM_DashRing).</summary>
        public static void Postfix_DrawExtraSelectionOverlays(Pawn __instance)
        {
            if (heatMaps.Count == 0)
            {
                return;
            }
            try
            {
                RM_DashRing.Draw(__instance);
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[RM CreatureBehaviors] back-to-shade ring: " + e, 0x5A17E49);
            }
        }

        public static IEnumerable<Gizmo> Postfix_GetGizmos(IEnumerable<Gizmo> __result, Pawn __instance)
        {
            foreach (Gizmo g in __result)
            {
                yield return g;
            }
            if (heatMaps.Count == 0 || !RM_CreatureBehaviorsSettings.sunLoadBarEnabled)
            {
                yield break;
            }
            RM_MapComponent_ShadeGrid grid = ActiveGridFor(__instance);
            if (grid == null || Find.Selector == null || Find.Selector.NumSelected != 1)
            {
                yield break;
            }
            yield return new RM_Gizmo_SunLoad(__instance, grid);
        }
    }
}
