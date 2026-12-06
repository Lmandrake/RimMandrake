using System.Collections.Generic;
using HarmonyLib;
using RimMandrake.GimmeSomeSlack.Aerial;
using Verse;

namespace RimMandrake.GimmeSomeSlack
{
    /// <summary>GSS 0.4.0 (bar liquid_conducts_by_its_nature): TerrainDef conductivity contract owned by Gimme Some Slack.
    /// Any mod (including FlowWorks) declares conductivity on a TerrainDef, guarded by MayRequire="mandrake.rm.gimmesomeslack":
    /// <code>
    /// &lt;modExtensions&gt;
    ///   &lt;li Class="RimMandrake.GimmeSomeSlack.RM_ConductivityExtension" MayRequire="mandrake.rm.gimmesomeslack"&gt;
    ///     &lt;conductivity&gt;Strong&lt;/conductivity&gt;
    ///   &lt;/li&gt;
    /// &lt;/modExtensions&gt;
    /// </code>
    /// Valid values: None, Weak, Water, Strong. Undeclared terrains default to IsWater &amp;&amp; extinguishesFire ? Water : None.
    /// Malformed declarations log once and fall back to the default without failing load.</summary>
    public class RM_ConductivityExtension : DefModExtension
    {
        public string conductivity;
    }

    /// <summary>Resolves every TerrainDef's conductivity once after defs load (defs never change across games).</summary>
    [StaticConstructorOnStartup]
    public static class ConductivityRegistry
    {
        private static readonly Dictionary<TerrainDef, LiquidConductivity> byDef = new Dictionary<TerrainDef, LiquidConductivity>();

        static ConductivityRegistry()
        {
            foreach (TerrainDef d in DefDatabase<TerrainDef>.AllDefsListForReading)
            {
                RM_ConductivityExtension ext = d.GetModExtension<RM_ConductivityExtension>();
                byDef[d] = ConductiveLiquid.Resolve(
                    ext?.conductivity, ext != null, d.IsWater, d.extinguishesFire,
                    msg => Log.WarningOnce($"[GimmeSomeSlack] TerrainDef {d.defName}: {msg}", (d.defName + ":cond").GetHashCode()));
            }
        }

        public static LiquidConductivity Of(TerrainDef d)
        {
            if (d == null) return LiquidConductivity.None;
            if (byDef.TryGetValue(d, out LiquidConductivity c)) return c;
            RM_ConductivityExtension ext = d.GetModExtension<RM_ConductivityExtension>();
            c = ConductiveLiquid.Resolve(ext?.conductivity, ext != null, d.IsWater, d.extinguishesFire);
            byDef[d] = c;
            return c;
        }
    }

    /// <summary>GSS 0.4.0 (bar electrified_liquid_shown_and_cut): appends "Electrified: live wire at (x, z)" to the
    /// bottom-left cell mouseover readout when hovering an electrified liquid cell.</summary>
    [RimMandrake.Shared.PatchFeature("Electrified liquid: cell inspect readout", typeof(AerialSettings), "electrifiedLiquidEnabled")]
    [HarmonyPatch(typeof(MouseoverReadout), nameof(MouseoverReadout.MouseoverReadoutOnGUI))]
    internal static class Patch_MouseoverReadout_ElectrifiedLiquid
    {
        private static readonly AccessTools.FieldRef<MouseoverReadout, TerrainDef> cachedTerrain =
            AccessTools.FieldRefAccess<MouseoverReadout, TerrainDef>("cachedTerrain");
        private static readonly AccessTools.FieldRef<MouseoverReadout, bool> cachedPolluted =
            AccessTools.FieldRefAccess<MouseoverReadout, bool>("cachedPolluted");
        private static readonly AccessTools.FieldRef<MouseoverReadout, string> cachedTerrainString =
            AccessTools.FieldRefAccess<MouseoverReadout, string>("cachedTerrainString");

        private static bool ours;

        [HarmonyPrefix]
        [HarmonyPriority(Priority.Low)]
        private static void Prefix(MouseoverReadout __instance)
        {
            if (UnityEngine.Event.current.type != UnityEngine.EventType.Repaint) return;
            Map map = Find.CurrentMap;
            if (map == null || !ShockRule.LiquidElectrifies(AerialSettings.shockOn, AerialSettings.electrifiedLiquidEnabled, true))
            {
                ClearCache(__instance);
                return;
            }
            IntVec3 c = UI.MouseCell();
            if (!c.InBounds(map) || c.Fogged(map))
            {
                ClearCache(__instance);
                return;
            }
            RM_MapComponent_Aerial aerial = map.GetComponent<RM_MapComponent_Aerial>();
            if (aerial == null || !aerial.TryGetElectrifiedLiquid(c, out ElectrifiedCell info))
            {
                ClearCache(__instance);
                return;
            }
            TerrainDef terrain = c.GetTerrain(map);
            bool polluted = c.IsPolluted(map);
            string baseLine = cachedTerrain(__instance) == terrain && cachedPolluted(__instance) == polluted && !string.IsNullOrEmpty(cachedTerrainString(__instance))
                ? cachedTerrainString(__instance)
                : (polluted ? "PollutedTerrain".Translate(terrain.label).CapitalizeFirst().ToString() : terrain.LabelCap.ToString());
            string readout = ConductiveLiquid.InspectReadout(info.SourceX, info.SourceZ, info.SourceKind);
            if (!baseLine.Contains(readout))
                cachedTerrainString(__instance) = baseLine + " — " + readout;
            cachedTerrain(__instance) = terrain;
            cachedPolluted(__instance) = polluted;
            ours = true;
        }

        private static void ClearCache(MouseoverReadout inst)
        {
            if (!ours) return;
            cachedTerrain(inst) = null;
            ours = false;
        }
    }
}
