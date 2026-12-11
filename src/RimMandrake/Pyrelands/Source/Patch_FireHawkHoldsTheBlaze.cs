using System;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Pyrelands
{
    /// <summary>
    /// The fire-hawk holds the blaze (bar firehawk_lights_ahead: "a fire-hawk carries a burning twig ahead of the blaze").
    /// Vanilla's JobGiver_AnimalFlee sends a wild animal away from a large fire: FleeUtility.FleeLargeFireJob(pawn, 60, 10, 24),
    /// 60 fires within 20 cells and one within 10. On 0.3.0's Ignition-paced fire a real Burn holds hundreds of fires, so a
    /// wild fire-hawk fled the blaze it steals from and never carried (Pyrelands 0.3.0 visit 1, 2026-12-10, ArchBig: Flee at
    /// +60 ticks beside 188 fires; sc_firehawk_amid_blaze). A prefix answers no job for a pawn with CompFireHawkSpread while
    /// its spread is on and the flee is the large-fire one (RM_FireHawkKernel.SkipsLargeFireFlee); the close-danger flees
    /// (minFiresNearbyToFlee 1) and every other pawn's flee reach vanilla unchanged. Ignition's postfix on the same method
    /// (Black.cs) reads a null job and leaves it.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class Patch_FireHawkHoldsTheBlaze
    {
        static Patch_FireHawkHoldsTheBlaze()
        {
            try
            {
                new Harmony("mandrake.rm.pyrelands.firehawkblaze").Patch(
                    AccessTools.Method(typeof(FleeUtility), nameof(FleeUtility.FleeLargeFireJob)),
                    prefix: new HarmonyMethod(typeof(Patch_FireHawkHoldsTheBlaze), nameof(Prefix)));
            }
            catch (Exception e)
            {
                Log.Error("[RimMandrake.Pyrelands] fire-hawk blaze hold: patch FAILED, the hawk flees large fires as vanilla - "
                          + e.Message);
            }
        }

        public static bool Prefix(Pawn pawn, int minFiresNearbyToFlee, ref Job __result)
        {
            try
            {
                if (!PyrelandsMechanicsGate.On || pawn == null)
                {
                    return true;
                }
                if (!RM_FireHawkKernel.SkipsLargeFireFlee(pawn.TryGetComp<CompFireHawkSpread>() != null,
                        RM_PyrelandsSettings.fireHawkSpreadEnabled, minFiresNearbyToFlee))
                {
                    return true;
                }
                __result = null;
                return false;
            }
            catch (Exception e)
            {
                Log.WarningOnce("[RimMandrake.Pyrelands] fire-hawk blaze hold: " + e.Message, 0x46E12);
                return true;
            }
        }
    }
}
