// Fire orders from the player's hand (bar fire_orders): a right-click on a cell offers light fire, throw a burning rag and
// wet the ground; a refusal is shown at once, before any job starts, with its plain reason. The light-fire order stands
// on the upwind side of the target (RM_FireOrderRule.SafeSides). Off (fireOrdersEnabled) offers nothing and starts nothing.
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Ignition
{
    public static class RM_FireOrders
    {
        public static JobDef LightFire => DefDatabase<JobDef>.GetNamedSilentFail("RM_IgnitionLightFire");
        public static JobDef ThrowRag => DefDatabase<JobDef>.GetNamedSilentFail("RM_ThrowBurningRag");
        public static JobDef WetGround => DefDatabase<JobDef>.GetNamedSilentFail("RM_WetGround");

        /// <summary>Why a light-fire order on this cell is refused before it starts, or -1: unreachable, wet, no fuel.</summary>
        public static int LightRefusal(Pawn pawn, RM_IgnitionMapComponent m, IntVec3 cell)
        {
            int why = m.RefusalReason(cell);
            if (why >= 0) return why;
            if (StandCell(pawn, m, cell) == IntVec3.Invalid) return RM_FireOrderReason.Unreachable;
            return -1;
        }

        /// <summary>The cell the pawn lights from: the most upwind standable, reachable neighbour of the target.</summary>
        public static IntVec3 StandCell(Pawn pawn, RM_IgnitionMapComponent m, IntVec3 cell)
        {
            foreach (Cell2 o in RM_FireOrderRule.SafeSides(m.WindAt(cell)))
            {
                IntVec3 c = new IntVec3(cell.x + o.X, 0, cell.z + o.Y);
                if (!c.InBounds(pawn.Map) || !c.Standable(pawn.Map)) continue;
                if (pawn.CanReach(c, PathEndMode.OnCell, Danger.Deadly)) return c;
            }
            return IntVec3.Invalid;
        }
    }

    /// <summary>An ordered fire job is checked before the pawn drops what it is doing: a refused order shows its reason and
    /// the pawn carries on with its current job.</summary>
    [HarmonyPatch(typeof(Pawn_JobTracker), nameof(Pawn_JobTracker.TryTakeOrderedJob))]
    public static class Patch_JobTracker_TryTakeOrderedJob_FireOrders
    {
        public static bool Prefix(Job job, Pawn ___pawn, ref bool __result)
        {
            if (Patch_JobTracker_StartJob_FireOrders.Prefix(job, ___pawn)) return true;
            __result = false;
            return false;
        }
    }

    /// <summary>Every fire order is checked before its job starts: a refused order shows its reason and never starts.</summary>
    [HarmonyPatch(typeof(Pawn_JobTracker), nameof(Pawn_JobTracker.StartJob))]
    public static class Patch_JobTracker_StartJob_FireOrders
    {
        public static bool Prefix(Job newJob, Pawn ___pawn)
        {
            if (newJob == null || ___pawn?.Map == null) return true;
            JobDef d = newJob.def;
            bool light = d == RM_FireOrders.LightFire, rag = d == RM_FireOrders.ThrowRag;
            if (!light && !rag) return true;
            if (!RM_IgnitionSettings.fireOrdersEnabled) return false;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(___pawn.Map);
            if (m == null) return true;
            IntVec3 cell = newJob.targetA.Cell;
            if (light)
            {
                int why = RM_FireOrders.LightRefusal(___pawn, m, cell);
                if (why >= 0) { m.ShowRefusal(cell, why); return false; }
                newJob.targetB = RM_FireOrders.StandCell(___pawn, m, cell);
            }
            return true;
        }
    }

    public class FloatMenuOptionProvider_RM_FireOrders : FloatMenuOptionProvider
    {
        protected override bool Drafted => true;
        protected override bool Undrafted => true;
        protected override bool Multiselect => false;
        protected override bool RequiresManipulation => true;

        protected override bool AppliesInt(FloatMenuContext context) =>
            RM_IgnitionSettings.fireOrdersEnabled && RM_IgnitionMapComponent.Of(context.map) != null;

        public override IEnumerable<FloatMenuOption> GetOptions(FloatMenuContext context)
        {
            Pawn pawn = context.FirstSelectedPawn;
            IntVec3 cell = context.ClickedCell;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(context.map);
            if (pawn == null || m == null || !cell.InBounds(context.map)) yield break;
            int why = RM_FireOrders.LightRefusal(pawn, m, cell);
            if (why >= 0)
                yield return new FloatMenuOption("Light fire here: " + RM_FireOrderReason.Text(why), null);
            else
                yield return new FloatMenuOption("Light fire here", () =>
                    pawn.jobs.TryTakeOrderedJob(JobMaker.MakeJob(RM_FireOrders.LightFire, cell), JobTag.Misc));
            yield return new FloatMenuOption("Throw a burning rag here", () =>
                pawn.jobs.TryTakeOrderedJob(JobMaker.MakeJob(RM_FireOrders.ThrowRag, cell), JobTag.Misc));
            if (pawn.CanReach(cell, PathEndMode.Touch, Danger.Deadly))
                yield return new FloatMenuOption("Wet the ground here", () =>
                    pawn.jobs.TryTakeOrderedJob(JobMaker.MakeJob(RM_FireOrders.WetGround, cell), JobTag.Misc));
        }
    }
}
