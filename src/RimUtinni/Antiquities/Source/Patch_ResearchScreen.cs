using System.Reflection;
using HarmonyLib;
using RimMandrake.Shared;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Utinni.Antiquities
{
    // Applied on the main thread after the defs are loaded: the research screen makes textures in its static fields.
    [StaticConstructorOnStartup]
    internal static class AntiquitiesPatches
    {
        static AntiquitiesPatches()
        {
            PatchApplier.Apply(new Harmony("mandrake.rut.antiquities"), Assembly.GetExecutingAssembly(), "Antiquities");
        }
    }

    /// <summary>One plain line under the bar of the active project, while the ship works on it.</summary>
    [HarmonyPatch(typeof(MainTabWindow_Research), "DrawProjectInfo")]
    [PatchFeature("The ship's line on the research screen")]
    internal static class Patch_ResearchScreen_ShipLine
    {
        [HarmonyPostfix]
        public static void Postfix(MainTabWindow_Research __instance, Rect rect)
        {
            if (ModsConfig.AnomalyActive && __instance.CurTab == ResearchTabDefOf.Anomaly) return;
            if (ShipResearch.CurrentWork() == null) return;
            // The box of the active project is the lowest 100 of the panel, and its bar ends 20 above the edge.
            Rect line = new Rect(rect.x + 4f, rect.yMax - 20f, rect.width - 8f, 19f);
            using (new TextBlock(GameFont.Tiny, TextAnchor.MiddleCenter))
            {
                Widgets.Label(line, ShipResearch.Line());
            }
            TooltipHandler.TipRegion(line, ShipResearch.Why());
        }
    }
}
