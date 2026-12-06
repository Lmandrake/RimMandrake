using System;
using System.Text;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// DirectSun 0.1.0, the light share (bar shade_takes_light, rules R_light_share, R_glow_untouched,
    /// R_tree_never_shades_itself, R_mirror_light) and its readouts (bar shade_readable), plus the mountain layer's roof
    /// trigger (R_mountain_layer). The numbers are RM_LightShare's (RM_MountainShadeMath.cs, run offline by C_light_share).
    ///
    /// - Plant.GrowthRateFactor_Light (getter): vanilla reads GroundGlowAt(Position) through the plant's light curve
    ///   (PlantUtility.GrowthRateFactorFor_Light, read via RimSage 2026-12-05). In cast shade the sun's part is lowered to
    ///   its share; the lamp's part is read alone (GroundGlowAt with ignoreSky) and the larger wins. One grid read per
    ///   call; vanilla calls it once per plant per long tick.
    /// - Plant.GetInspectString: a shaded plant names its shade and how much of the sun's light it gets.
    /// - CompPowerPlantSolar.DesiredPowerOutput (getter): times the mean share of its unroofed cells (vanilla already
    ///   takes the roofed cells out).
    /// - CompPowerTrader.CompInspectStringExtra: a shaded solar panel names its shade and its share.
    /// - RoofGrid.SetRoof: a mountain roof put or taken rebuilds the band at the next recompute.
    /// The glow grid is only read (GroundGlowAt), never written: pawns see and work by the same light as before.
    /// Each part is patched on its own; a missing target logs once and leaves that part off.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class RM_LightSharePatches
    {
        static RM_LightSharePatches()
        {
            Harmony h = new Harmony("mandrake.rm.creaturebehaviors.lightshare");
            Try("shade takes light from plants", () => h.Patch(AccessTools.PropertyGetter(typeof(Plant), nameof(Plant.GrowthRateFactor_Light)),
                postfix: new HarmonyMethod(typeof(RM_LightSharePatches), nameof(Postfix_PlantLight))));
            Try("a shaded plant names its shade", () => h.Patch(AccessTools.Method(typeof(Plant), nameof(Plant.GetInspectString)),
                postfix: new HarmonyMethod(typeof(RM_LightSharePatches), nameof(Postfix_PlantInspect))));
            Try("shade takes light from solar panels", () => h.Patch(AccessTools.PropertyGetter(typeof(CompPowerPlantSolar), "DesiredPowerOutput"),
                postfix: new HarmonyMethod(typeof(RM_LightSharePatches), nameof(Postfix_PanelOutput))));
            Try("a shaded panel names its shade", () => h.Patch(AccessTools.Method(typeof(CompPowerTrader), nameof(CompPowerTrader.CompInspectStringExtra)),
                postfix: new HarmonyMethod(typeof(RM_LightSharePatches), nameof(Postfix_PanelInspect))));
            Try("a mountain roof change rebuilds the band", () => h.Patch(AccessTools.Method(typeof(RoofGrid), nameof(RoofGrid.SetRoof)),
                prefix: new HarmonyMethod(typeof(RM_LightSharePatches), nameof(Prefix_SetRoof)),
                postfix: new HarmonyMethod(typeof(RM_LightSharePatches), nameof(Postfix_SetRoof))));
        }

        private static void Try(string what, Action patch)
        {
            try
            {
                patch();
            }
            catch (Exception e)
            {
                Log.Warning("[RimMandrake.CreatureBehaviors] Direct Sun: '" + what + "' is off, its patch failed: " + e.Message);
            }
        }

        private static readonly AccessTools.FieldRef<RoofGrid, Map> RoofGridMap = AccessTools.FieldRefAccess<RoofGrid, Map>("map");

        /// <summary>The cast shade this plant's light reads (0 when the light share does not act), and its cause.</summary>
        public static float PlantShade(Plant plant, out string cause)
        {
            cause = null;
            if (!RM_CreatureBehaviorsSettings.shadeTakesLightEnabled || plant == null || !plant.Spawned)
            {
                return 0f;
            }
            RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(plant.Map);
            return grid != null ? grid.LightShadeAt(plant.Position, plant, out cause) : 0f;
        }

        public static void Postfix_PlantLight(Plant __instance, ref float __result)
        {
            float shade = PlantShade(__instance, out _);
            if (!(shade > 0f))
            {
                return;
            }
            Map map = __instance.Map;
            float sky = map.skyManager.CurSkyGlow;
            float lamp = map.glowGrid.GroundGlowAt(__instance.Position, false, true);
            ThingDef def = __instance.def;
            __result = RM_LightShare.PlantLightFactor(__result, PlantUtility.GrowthRateFactorFor_Light(def, sky),
                PlantUtility.GrowthRateFactorFor_Light(def, lamp), shade, RM_CreatureBehaviorsSettings.lightShareDiffuseFloor,
                RM_CreatureBehaviorsSettings.shadeTakesLightEnabled);
        }

        public static void Postfix_PlantInspect(Plant __instance, ref string __result)
        {
            float shade = PlantShade(__instance, out string cause);
            if (!(shade > 0f))
            {
                return;
            }
            string line = ShadeLine(cause, RM_LightShare.SunShare(shade, RM_CreatureBehaviorsSettings.lightShareDiffuseFloor));
            __result = string.IsNullOrEmpty(__result) ? line : __result + "\n" + line;
        }

        /// <summary>The panel's share (1 when the light share does not act) and the cause word of its most shaded cell.</summary>
        public static float PanelShare(ThingWithComps panel, out string cause)
        {
            cause = null;
            if (!RM_CreatureBehaviorsSettings.shadeTakesLightEnabled || panel == null || !panel.Spawned)
            {
                return 1f;
            }
            Map map = panel.Map;
            RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(map);
            if (grid == null)
            {
                return 1f;
            }
            CellRect rect = panel.OccupiedRect();
            float[] shades = new float[rect.Area];
            int count = 0;
            float most = 0f;
            foreach (IntVec3 c in rect)
            {
                if (map.roofGrid.Roofed(c))
                {
                    continue;
                }
                float s = grid.LightShadeAt(c, panel, out string why);
                shades[count++] = s;
                if (s > most)
                {
                    most = s;
                    cause = why;
                }
            }
            return RM_LightShare.PanelFactor(shades, count, RM_CreatureBehaviorsSettings.lightShareDiffuseFloor,
                RM_CreatureBehaviorsSettings.shadeTakesLightEnabled);
        }

        public static void Postfix_PanelOutput(CompPowerPlantSolar __instance, ref float __result)
        {
            if (__result <= 0f || __instance?.parent == null)
            {
                return;
            }
            float share = PanelShare(__instance.parent, out _);
            if (share < 1f)
            {
                __result *= share;
            }
        }

        public static void Postfix_PanelInspect(CompPowerTrader __instance, ref string __result)
        {
            if (!(__instance is CompPowerPlantSolar) || __instance.parent == null)
            {
                return;
            }
            float share = PanelShare(__instance.parent, out string cause);
            if (share >= 1f || cause == null)
            {
                return;
            }
            string line = ShadeLine(cause, share);
            __result = string.IsNullOrEmpty(__result) ? line : __result + "\n" + line;
        }

        /// <summary>"Shaded (lee): gets 64% of the sun's light". The cause is the shade grid's word (ShadeCauseAt).</summary>
        public static string ShadeLine(string cause, float share)
        {
            return "Shaded (" + (cause ?? "shade") + "): gets " + share.ToStringPercent() + " of the sun's light";
        }

        public static void Prefix_SetRoof(RoofGrid __instance, IntVec3 c, RoofDef def, out bool __state)
        {
            __state = false;
            Map map = RoofGridMap(__instance);
            if (map == null || !c.InBounds(map))
            {
                return;
            }
            __state = RM_MapComponent_ShadeGrid.IsMountainRoof(__instance.RoofAt(c)) != RM_MapComponent_ShadeGrid.IsMountainRoof(def);
        }

        public static void Postfix_SetRoof(RoofGrid __instance, bool __state)
        {
            if (!__state)
            {
                return;
            }
            Map map = RoofGridMap(__instance);
            RM_MapComponent_ShadeGrid grid = map != null ? RM_MapComponent_ShadeGrid.For(map) : null;
            grid?.NotifyMountainRoofChanged();
        }
    }
}
