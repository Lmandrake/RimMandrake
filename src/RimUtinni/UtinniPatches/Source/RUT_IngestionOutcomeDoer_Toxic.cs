using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Utinni.UtinniPatches
{
    // Toxic meat (VAEWaste_ToxicMeat and the Cauldron's prized meats): each time a pawn eats some, it adds toxic buildup of
    // `severity`, less the eater's toxic resistance. Vanilla's IngestionOutcomeDoer_GiveHediff does not read that
    // resistance, so a pawn with full resistance would still sicken. Named by Class= in XML, so it has no C# caller.
    public class RUT_IngestionOutcomeDoer_Toxic : IngestionOutcomeDoer
    {
        public float severity = 0.05f;

        protected override void DoIngestionOutcomeSpecial(Pawn pawn, Thing ingested, int ingestedCount)
        {
            float taken = severity * Mathf.Max(1f - pawn.GetStatValue(StatDefOf.ToxicResistance), 0f);
            if (taken > 0f)
            {
                HealthUtility.AdjustSeverity(pawn, HediffDefOf.ToxicBuildup, taken);
            }
        }
    }
}
