using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using Verse;

namespace RimMandrake.SleepingIce
{
    [StaticConstructorOnStartup]
    internal static class RM_TelluroxButchery
    {
        static RM_TelluroxButchery()
        {
            new Harmony("mandrake.rm.sleepingice.telluroxbutchery").Patch(
                AccessTools.Method(typeof(Pawn), nameof(Pawn.ButcherProducts)),
                postfix: new HarmonyMethod(typeof(RM_TelluroxButchery), nameof(FilterImmatureShell)));
        }

        public static void FilterImmatureShell(Pawn __instance, ref IEnumerable<Thing> __result)
        {
            if (__instance.def.defName == "RM_TelluroxRace" &&
                __instance.ageTracker.CurLifeStage.defName != "AnimalAdult")
            {
                __result = __result.Where(product => product.def.defName != "RM_TelluroxShell");
            }
        }
    }
}
