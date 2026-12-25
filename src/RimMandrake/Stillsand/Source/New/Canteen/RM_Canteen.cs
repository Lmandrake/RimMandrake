using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    // A canteen egg or a water sac is a drink. Under this sun what a drink does is take heat off the body: it cuts
    // heatstroke at once and leaves the drinker "watered" for some hours (a wider comfortable range, RM_Watered).
    // With a thirst mod loaded (Dubs Bad Hygiene) the same items also carry water by that mod's own extension.
    public class RM_IngestionOutcomeDoer_Drink : IngestionOutcomeDoer
    {
        public float heatstrokeRelief = 0.3f;
        public HediffDef wateredHediff;

        protected override void DoIngestionOutcomeSpecial(Pawn pawn, Thing ingested, int ingestedCount)
        {
            if (pawn?.health == null || !RM_StillsandScope.Master)
            {
                return;
            }
            Hediff heat = pawn.health.hediffSet.GetFirstHediffOfDef(HediffDefOf.Heatstroke);
            if (heat != null)
            {
                heat.Severity -= heatstrokeRelief;
            }
            // FlowWorks thirst: the vanilla "Drink" route quenches too (a thirsty pawn that finds the egg by itself
            // drinks it through FlowWorks' own water-item job, by the RM_WaterItemExtension the canteens carry).
            try
            {
                var water = ingested?.def.GetModExtension<RimMandrake.FlowWorks.Thirst.RM_WaterItemExtension>();
                if (water?.liquid != null)
                {
                    RimMandrake.FlowWorks.Thirst.RM_ThirstUtility.Drink(pawn, water.liquid, water.litres * System.Math.Max(1, ingestedCount), ingested);
                }
            }
            catch (System.Exception e)
            {
                Log.WarningOnce("[Stillsand] canteen drink met no thirst: " + e.Message, 0x51A77E);
            }
            if (wateredHediff != null)
            {
                Hediff h = pawn.health.hediffSet.GetFirstHediffOfDef(wateredHediff);
                if (h != null)
                {
                    pawn.health.RemoveHediff(h);
                }
                pawn.health.AddHediff(wateredHediff);
            }
        }
    }
}
