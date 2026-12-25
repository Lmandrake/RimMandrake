using System;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// ST-9 (Stillsand review_001): a sand swimmer never lands a melee blow from under the sand. A blow attempted while
    /// submerged breaches the swimmer instead (the blow waits: the melee and hunt drivers retry next tick), and for
    /// strikeRevealTicks after a breach the blow still waits, so the body and the burst show before the bite.
    /// Off with sandSwimEnabled (RM_CompSandSwim.BlocksMeleeNow).
    /// </summary>
    [StaticConstructorOnStartup]
    public static class RM_SandSwimMeleeGate
    {
        public static int blocked;

        /// <summary>Bridge read (jawa/static_call): blows held back since load.</summary>
        public static string State(string _)
        {
            return "meleeBlocked=" + blocked;
        }

        static RM_SandSwimMeleeGate()
        {
            try
            {
                var target = AccessTools.Method(typeof(Pawn_MeleeVerbs), nameof(Pawn_MeleeVerbs.TryMeleeAttack));
                if (target == null)
                {
                    Log.Warning("[RM CreatureBehaviors] sand swim melee gate: TryMeleeAttack not found.");
                    return;
                }
                new Harmony("mandrake.rm.creaturebehaviors.sandswimmelee").Patch(target,
                    prefix: new HarmonyMethod(typeof(RM_SandSwimMeleeGate), nameof(Prefix)));
            }
            catch (Exception e)
            {
                Log.Warning("[RM CreatureBehaviors] sand swim melee gate not armed: " + e.Message);
            }
        }

        public static bool Prefix(Pawn_MeleeVerbs __instance, ref bool __result)
        {
            Pawn pawn = __instance?.Pawn;
            if (pawn == null)
            {
                return true;
            }
            RM_CompSandSwim comp = pawn.GetComp<RM_CompSandSwim>();
            if (comp == null || !comp.BlocksMeleeNow())
            {
                return true;
            }
            blocked++;
            __result = false;
            return false;
        }
    }
}
