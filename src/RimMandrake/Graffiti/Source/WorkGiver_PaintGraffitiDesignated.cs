using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Graffiti
{
    // Hands the RM_PaintGraffitiJob to any free colonist for a cell the
    // player designated with Designator_PaintGraffitiMark. Same job/driver
    // the spree and joy paths already use (JobDriver_PaintGraffiti) - see
    // that file's own comment on how it tells a designated cell apart from
    // an ordinary one and picks the designator-eligible pool for it.
    public class WorkGiver_PaintGraffitiDesignated : WorkGiver_Scanner
    {
        public override bool Prioritized => false;

        public override IEnumerable<IntVec3> PotentialWorkCellsGlobal(Pawn pawn)
        {
            foreach (Designation d in pawn.Map.designationManager.SpawnedDesignationsOfDef(RMGraffitiDefOf.RM_PaintGraffitiHere))
            {
                yield return d.target.Cell;
            }
        }

        public override bool HasJobOnCell(Pawn pawn, IntVec3 c, bool forced = false)
        {
            if (!RM_GraffitiSettings.paintingEnabled) return false;
            if (pawn.Map.designationManager.DesignationAt(c, RMGraffitiDefOf.RM_PaintGraffitiHere) == null) return false;
            // Live pass 18: an ordered throw-up went to a hauler with no Artistic, who painted a sigil in its place. An order goes to a hand that may
            // paint that mark, as the game's own art bills go to one with the skill; nobody else takes it.
            MapComponent_GraffitiOrders orders = MapComponent_GraffitiOrders.For(pawn.Map);
            // 0.3.6: an order whose wall is gone is nobody's job (the orders component withdraws it within 250 ticks and tells the player).
            if (!GraffitiJobUtility.OnFace(c, pawn.Map))
            {
                if (forced) JobFailReason.Is(GraffitiJobUtility.FaceTooShort(c, pawn.Map) ? "too little wall left (needs two wall cells side by side)" : "no wall face to paint here any more");
                return false;
            }
            ThingDef ordered = orders?.OrderAt(c);
            // 0.2.4 (F4): with luminous marks off, a luminous order waits as it is (the tooltip's word); before, anyone painted it plain.
            if (!RM_GraffitiKernel.LuminousOrderWorked(RM_GraffitiSettings.luminousEnabled, orders?.LuminousAt(c) == true))
            {
                if (forced) JobFailReason.Is("luminous marks are switched off in Mod Settings");
                return false;
            }
            // 0.2.4 (F5): nobody paints the player's mark about themselves (live: Max painted "Mockery about Max", and others blamed him).
            if (!RM_GraffitiKernel.GiverOffersAbout(orders?.SubjectAt(c) == pawn))
            {
                if (forced) JobFailReason.Is("won't paint a mark about themselves");
                return false;
            }
            if (!RM_GraffitiKernel.GiverOffers(ordered != null, ordered == null || GraffitiPool.PainterMayPaint(ordered, pawn)))
            {
                if (forced) JobFailReason.Is(GraffitiPool.WhyNot(ordered, pawn));
                return false;
            }
            // Run 2: a luminous order takes a trained hand and pigment within reach; it waits for both.
            if (LuminousOrder(pawn, c))
            {
                if (!Luminous.HandIsTrained(pawn))
                {
                    JobFailReason.Is("luminous pigment needs Artistic " + RM_GraffitiKernel.LuminousMinArtistic);
                    return false;
                }
                if (Luminous.FindPigment(pawn, forced) == null)
                {
                    JobFailReason.Is("no luminous pigment in reach (needs " + RM_GraffitiKernel.LuminousPigmentPerMark + ")");
                    return false;
                }
            }
            // An order is work: it is walked to as other work is (0.1.0 asked for a path with no danger at all, so an order on an outer wall
            // waited out every cold night and heat wave; live 2026-12-16, a colonist standing in a hot corner was refused every order).
            return pawn.CanReserveAndReach(c, PathEndMode.Touch, forced ? Danger.Deadly : pawn.NormalMaxDanger());
        }

        /// <summary>Is the order at this cell to be painted in luminous pigment? With the switch off it is a plain order.</summary>
        internal static bool LuminousOrder(Pawn pawn, IntVec3 c)
        {
            return RM_GraffitiSettings.luminousEnabled && MapComponent_GraffitiOrders.For(pawn.Map)?.LuminousAt(c) == true;
        }

        public override Job JobOnCell(Pawn pawn, IntVec3 c, bool forced = false)
        {
            if (!HasJobOnCell(pawn, c, forced)) return null;
            Job job = JobMaker.MakeJob(RMGraffitiDefOf.RM_PaintGraffitiJob, c);
            // GPT deep review 2026-10-22 #3: an ordered mark is WORK; without this JoyTickCheckEnd ends it in work hours
            job.ignoreJoyTimeAssignment = true;
            if (LuminousOrder(pawn, c))
            {
                Thing pigment = Luminous.FindPigment(pawn, forced);
                if (pigment == null) return null;
                job.SetTarget(TargetIndex.B, pigment);     // the driver fetches it first (JobDriver_PaintGraffiti.Pigment)
                job.count = RM_GraffitiKernel.LuminousPigmentPerMark;
            }
            return job;
        }
    }
}
