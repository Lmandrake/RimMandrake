using HarmonyLib;
using Verse;

namespace RimMandrake.Graffiti
{
    // A mark is drawn on its wall's own cell, so a wall that is mined, deconstructed or blown up takes its paint with it; the mark
    // would otherwise hang in the air over the gap. Prefix, while the building's Position and Map still answer.
    [StaticConstructorOnStartup]
    public static class WallLossPatch
    {
        static WallLossPatch()
        {
            new Harmony("mandrake.rm.graffiti.wallloss").Patch(
                AccessTools.Method(typeof(Building), nameof(Building.DeSpawn)),
                prefix: new HarmonyMethod(typeof(WallLossPatch), nameof(Prefix)));
        }

        public static void Prefix(Building __instance)
        {
            // Fix pass A-F23: smoothing replaces the rock with its smoothed form; the wall never stops standing, so its paint stays.
            if (__instance.Spawned && !MarkKeepPatches.smoothing && GraffitiJobUtility.IsPaintableWall(__instance.def))
            {
                // 0.3.6 (review A, code lead): a gravship lifting off despawns its walls. Paint on a ship wall, standing on the ship's own
                // floor, flies with it (Filth_Mark.PostSwapMap looks at its wall again on landing); paint on the hull's outer face stands
                // on ground left behind and goes with its wall, as before.
                Filth_Mark.Notify_WallGone(__instance.Position, __instance.Map, RimWorld.GravshipUtility.generatingGravship);
            }
        }
    }
}
