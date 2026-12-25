using System;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    // Bar 7, the duumma's half: a sand swimmer does not take a drumming Mask drum as prey. Vanilla picks prey through
    // FoodUtility.BestPawnToHuntForPredator, which keeps only pawns FoodUtility.IsAcceptablePreyFor accepts; this
    // postfix says no for exactly one pair: a hunter with RM_CompSandSwim and a prey whose Mask drum is sounding.
    [StaticConstructorOnStartup]
    public static class RM_DrumPatches
    {
        static RM_DrumPatches()
        {
            try
            {
                var target = AccessTools.Method(typeof(FoodUtility), nameof(FoodUtility.IsAcceptablePreyFor), new[] { typeof(Pawn), typeof(Pawn) });
                if (target == null)
                {
                    Log.Warning("[RM Stillsand] drums: FoodUtility.IsAcceptablePreyFor not found; the duumma's mask is off.");
                    return;
                }
                new Harmony("mandrake.rm.stillsand.drums").Patch(target,
                    postfix: new HarmonyMethod(typeof(RM_DrumPatches), nameof(PreyPostfix)));
            }
            catch (Exception e)
            {
                Log.Error("[RM Stillsand] drums: patch failed: " + e);
            }
        }

        public static void PreyPostfix(Pawn predator, Pawn prey, ref bool __result)
        {
            if (!__result || predator == null || prey == null)
            {
                return;
            }
            RM_CompSandDrum drum = prey.TryGetComp<RM_CompSandDrum>();
            if (drum == null || drum.Props.mode != RM_DrumMode.Mask || !RM_CompSandDrum.IsSwimmer(predator))
            {
                return;
            }
            if (drum.IsDrumming)
            {
                __result = false;
            }
        }
    }
}
