using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // The glass-and-lens chain's settings, reshaped for the 0.1.0 scope: the chain is "later", the solar still
    // and sun lance 0.2.0. Every switch reads RM_StillsandScope's compiled-off values, there is no
    // settings page, and the two Harmony patches (Building_WorkTable.UsableForBillsAfterFueling,
    // RecipeDef.AvailableNow) are no longer applied: the buildings are out of the Architect menu and their recipes
    // have no users (Patches/RM_Stillsand_Scope_010.xml). The old "Stillsand: glass and lenses" file is no longer read.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_GlassChainSettings
    {
        public static bool sunFurnaceEnabled => RM_StillsandScope.GlassChain;
        public static bool lensBenchEnabled => RM_StillsandScope.GlassChain;
        public static bool solarOvenEnabled => RM_StillsandScope.GlassChain;
        public static float sunWorkSpeedMultiplier = 1f;
        public static bool sieveEnabled => RM_StillsandScope.GlassChain;
        public static float sieveYieldMultiplier = 1f;
        public static bool solarStillEnabled => RM_StillsandScope.SolarStill;
        public static float stillRateMultiplier = 1f;
        public static bool wringingStillEnabled => RM_StillsandScope.WringingStill;
        public static bool sunLanceEnabled => RM_StillsandScope.SunLance;
        public static bool kraytLensEnabled => RM_StillsandScope.GlassChain;

        public static bool RecipeHidden(string defName)
        {
            if (defName == "RSW_GrindKraytLens") return !kraytLensEnabled;
            return false;
        }

        public static bool TableEnabled(RM_SunTableKind kind)
        {
            switch (kind)
            {
                case RM_SunTableKind.furnace: return sunFurnaceEnabled;
                case RM_SunTableKind.lensBench: return lensBenchEnabled;
                case RM_SunTableKind.oven: return solarOvenEnabled;
                case RM_SunTableKind.still: return solarStillEnabled;
                default: return true;
            }
        }
    }

    // Hides the recipes the Mod Settings switch off. Hidden recipes drop out of the bill menu.
    public static class Patch_Recipe_Toggle
    {
        public static void Postfix(RecipeDef __instance, ref bool __result)
        {
            if (__result && RM_GlassChainSettings.RecipeHidden(__instance.defName)) __result = false;
        }
    }
}
