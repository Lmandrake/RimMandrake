// Smoke cover (bar cover): obscuring Ignition smoke at head height joins vanilla's own BlindSmoke presence check
// (GasUtility.AnyGas for GasType.BlindSmoke), so the shot report's one covering-gas factor and the gas-blockable target
// search respond to it exactly as to BlindSmoke, once, never twice; vanilla's accuracy-maluses exemption stays (vanilla
// skips the check for it). The shooter's and searcher's last report and search are stored on RM_CompShotWatch.
// Off (smokeCoverEnabled): vanilla only.
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        /// <summary>Head-height smoke this dense obscures a line as BlindSmoke does (a visible, dense bank).</summary>
        public const float ObscureDensity = 0.15f;

        private static Map cachedMap;
        private static RM_IgnitionMapComponent cachedComp;

        public static RM_IgnitionMapComponent OfFast(Map map)
        {
            if (map == null) return null;
            if (map != cachedMap) { cachedMap = map; cachedComp = Of(map); }
            return cachedComp;
        }

        public bool IgnitionSmokeObscures(IntVec3 c) => c.InBounds(map) && smokeHead != null && smokeHead[Idx(c)] >= ObscureDensity;
    }

    [HarmonyPatch(typeof(GasUtility), nameof(GasUtility.AnyGas))]
    public static class Patch_GasUtility_AnyGas_IgnitionSmoke
    {
        [System.ThreadStatic] public static bool NativeOnly;

        public static void Postfix(IntVec3 cell, Map map, GasType gasType, ref bool __result)
        {
            if (__result || NativeOnly || gasType != GasType.BlindSmoke || !RM_IgnitionSettings.smokeCoverEnabled) return;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(map);
            if (m != null && m.IgnitionSmokeObscures(cell)) __result = true;
        }
    }

    [HarmonyPatch(typeof(ShotReport), nameof(ShotReport.HitReportFor))]
    public static class Patch_ShotReport_HitReportFor_Watch
    {
        // ShotReport is a struct: its private fields are read through struct field refs
        private static readonly AccessTools.StructFieldRef<ShotReport, float> CoveringGas =
            AccessTools.StructFieldRefAccess<ShotReport, float>("factorFromCoveringGas");
        private static readonly AccessTools.StructFieldRef<ShotReport, ShootLine> Line =
            AccessTools.StructFieldRefAccess<ShotReport, ShootLine>("shootLine");

        public static void Postfix(Thing caster, ShotReport __result)
        {
            var w = caster?.TryGetComp<RM_CompShotWatch>();
            if (w == null || caster.Map == null) return;
            ShotReport r = __result;
            bool native = false, ign = false;
            ShootLine line = Line(ref r);
            if (line.Source.IsValid)
            {
                RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(caster.Map);
                Patch_GasUtility_AnyGas_IgnitionSmoke.NativeOnly = true;
                try
                {
                    foreach (IntVec3 c in line.Points())
                    {
                        if (!native && c.AnyGas(caster.Map, GasType.BlindSmoke)) native = true;
                        if (!ign && RM_IgnitionSettings.smokeCoverEnabled && m != null && m.IgnitionSmokeObscures(c)) ign = true;
                    }
                }
                finally { Patch_GasUtility_AnyGas_IgnitionSmoke.NativeOnly = false; }
            }
            w.lastSmokeFactor = CoveringGas(ref r);
            w.lastSmokeSource = (native ? 1 : 0) | (ign ? 2 : 0);
            if (w.lastSmokeFactor >= 1f) w.lastSmokeSource = 0;
            w.lastHitChance = r.TotalEstimatedHitChance;
            w.lastReportTick = Find.TickManager.TicksGame;
        }
    }

    [HarmonyPatch(typeof(AttackTargetFinder), nameof(AttackTargetFinder.BestAttackTarget))]
    public static class Patch_AttackTargetFinder_BestAttackTarget_Watch
    {
        public static void Postfix(IAttackTargetSearcher searcher, TargetScanFlags flags, IAttackTarget __result)
        {
            var w = searcher?.Thing?.TryGetComp<RM_CompShotWatch>();
            if (w == null) return;
            int t = Find.TickManager.TicksGame;
            w.lastSearchTick = t;
            w.lastSearchGasBlockable = (flags & TargetScanFlags.LOSBlockableByGas) != 0;
            w.acquiredTargetIdNumber = __result?.Thing != null ? __result.Thing.thingIDNumber : -1;
            if (__result?.Thing != null) { w.lastFoundTargetIdNumber = __result.Thing.thingIDNumber; w.lastFoundTick = t; }
        }
    }
}
