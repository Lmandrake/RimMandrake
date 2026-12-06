using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.Sound;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// GSS 0.4.0 (bars link_is_colonist_job, unlink_is_colonist_job): colonist job for planned overhead wire links
    /// and pending unlink orders. Mirrors RestringJob.cs: the anchor carries an RM_WireOrder designation while any of
    /// its spans is Planned or Unlinking; a Construction worker walks to the pole, works AerialMath.WireWorkTicks, and
    /// completes the order (CompletePlannedLink or Unlink).
    /// </summary>
    public static class WireOrders
    {
        private static DesignationDef des;
        private static JobDef job;
        public static DesignationDef Des => des ??= DefDatabase<DesignationDef>.GetNamed("RM_WireOrder");
        public static JobDef Job => job ??= DefDatabase<JobDef>.GetNamed("RM_WireOrder");
        public static int jobsDone, linksCompleted, unlinksCompleted;

        public static bool HasOrder(CompAerialAnchor a) =>
            a != null && a.links.Any(l => AerialMath.SpanHasPendingOrder(l.state) && l.other != null);

        public static SpanLink NextWorkable(CompAerialAnchor a)
        {
            if (a == null || !a.Spawned) return null;
            foreach (SpanLink l in a.links)
            {
                if (l.other == null || !l.other.Spawned || l.other.Map != a.Map) continue;
                if (l.state == SpanState.Unlinking) return l;
                if (l.state == SpanState.Planned && !a.Map.roofGrid.Roofed(a.Position) && !l.other.Map.roofGrid.Roofed(l.other.Position)) return l;
            }
            return null;
        }

        public static bool Designated(Thing t) => t?.Map != null && t.Map.designationManager.DesignationOn(t, Des) != null;

        public static void SyncDesignation(CompAerialAnchor a)
        {
            if (a?.parent?.Map == null || !a.Spawned) return;
            bool need = HasOrder(a);
            Designation d = a.Map.designationManager.DesignationOn(a.parent, Des);
            if (need && d == null) a.Map.designationManager.AddDesignation(new Designation(a.parent, Des));
            else if (!need && d != null) a.Map.designationManager.RemoveDesignation(d);
        }

        public static bool CompleteOne(CompAerialAnchor a)
        {
            SpanLink l = NextWorkable(a);
            if (l == null || l.other == null) return false;
            CompAerialAnchor b = l.other;
            if (l.state == SpanState.Planned)
            {
                if (CompAerialAnchor.CompletePlannedLink(a, b))
                {
                    linksCompleted++;
                    SyncDesignation(a);
                    SyncDesignation(b);
                    return true;
                }
            }
            else if (AerialMath.CompleteUnlink(l.state))
            {
                if (CompAerialAnchor.Unlink(a, b, instant: true))
                {
                    unlinksCompleted++;
                    SyncDesignation(a);
                    SyncDesignation(b);
                    return true;
                }
            }
            return false;
        }
    }

    public class WorkGiver_WireOrder : WorkGiver_Scanner
    {
        public override PathEndMode PathEndMode => PathEndMode.Touch;

        public override bool ShouldSkip(Pawn pawn, bool forced = false) =>
            !AerialLineProfiles.AnyKindOn || !pawn.Map.designationManager.AnySpawnedDesignationOfDef(WireOrders.Des);

        public override IEnumerable<Thing> PotentialWorkThingsGlobal(Pawn pawn) =>
            pawn.Map.designationManager.SpawnedDesignationsOfDef(WireOrders.Des).Select(d => d.target.Thing).Where(t => t != null).ToList();

        public override bool HasJobOnThing(Pawn pawn, Thing t, bool forced = false)
        {
            CompAerialAnchor a = CompAerialAnchor.Of(t);
            if (a == null || !AerialLineProfiles.KindOn(a.Kind) || !WireOrders.Designated(t) || WireOrders.NextWorkable(a) == null) return false;
            if (t.IsForbidden(pawn) || !pawn.CanReserve(t, 1, -1, null, forced)) return false;
            return pawn.CanReach(t, PathEndMode.Touch, Danger.Some);
        }

        public override Job JobOnThing(Pawn pawn, Thing t, bool forced = false) =>
            JobMaker.MakeJob(WireOrders.Job, t);
    }

    public class JobDriver_WireOrder : JobDriver
    {
        private int workLeft = -1, workTotal = 1;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref workLeft, "rmWireOrderWorkLeft", -1);
            Scribe_Values.Look(ref workTotal, "rmWireOrderWorkTotal", 1);
        }

        public override bool TryMakePreToilReservations(bool errorOnFailed) => pawn.Reserve(job.targetA, job, 1, -1, null, errorOnFailed);

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDespawnedNullOrForbidden(TargetIndex.A);
            this.FailOn(() => !(CompAerialAnchor.Of(TargetThingA) is CompAerialAnchor ta && AerialLineProfiles.KindOn(ta.Kind)) || WireOrders.NextWorkable(ta) == null);
            yield return Toils_Goto.GotoThing(TargetIndex.A, PathEndMode.Touch);
            Toil work = ToilMaker.MakeToil("RM_WireOrder");
            work.initAction = () =>
            {
                if (workLeft > 0) return;
                CompAerialAnchor a = CompAerialAnchor.Of(TargetThingA);
                SpanLink next = WireOrders.NextWorkable(a);
                double dist = next?.other != null ? Vector3.Distance(a.BasePoint, next.other.BasePoint) : 4.0;
                workTotal = AerialMath.WireWorkTicks(dist, pawn.GetStatValue(StatDefOf.ConstructionSpeed));
                workLeft = workTotal;
            };
            work.tickIntervalAction = delta =>
            {
                workLeft -= delta;
                pawn.skills?.Learn(SkillDefOf.Construction, 0.1f * delta);
                if (workLeft <= 0) ReadyForNextToil();
            };
            work.defaultCompleteMode = ToilCompleteMode.Never;
            work.WithProgressBar(TargetIndex.A, () => 1f - (float)workLeft / workTotal);
            work.activeSkill = () => SkillDefOf.Construction;
            yield return work;
            Toil done = ToilMaker.MakeToil("RM_WireOrderDone");
            done.initAction = () =>
            {
                CompAerialAnchor a = CompAerialAnchor.Of(TargetThingA);
                if (WireOrders.CompleteOne(a))
                {
                    WireOrders.jobsDone++;
                    SoundDefOf.Tick_High.PlayOneShot(new TargetInfo(TargetThingA.Position, Map));
                }
            };
            done.defaultCompleteMode = ToilCompleteMode.Instant;
            yield return done;
        }
    }
}
