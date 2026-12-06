using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;
using Verse.AI;
using Verse.Sound;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// GSS 0.4.0 (bar retract_broken_wires_job): safely retract every broken wire of a pole back to it as a timed
    /// colonist construction job (or instantly when AerialSettings.wireWorkIsJob is off). Works when the far pole is
    /// standing in range, out of range, destroyed, or flown away on a gravship. Live Up/Planned/Unlinking spans stay
    /// untouched. While retracting a pole, that colonist is exempt from shocks caused by that pole's broken wires,
    /// while any other live wire still shocks him (RM_FallenWireShock.OnOwnRetract).
    /// </summary>
    public static class Retracting
    {
        private static DesignationDef des;
        private static JobDef job;
        public static DesignationDef Des => des ??= DefDatabase<DesignationDef>.GetNamed("RM_RetractWires");
        public static JobDef Job => job ??= DefDatabase<JobDef>.GetNamed("RM_RetractWires");
        public static int jobsDone, wiresRetracted;

        public static bool HasBrokenWires(CompAerialAnchor a) =>
            a != null && AerialMath.ShowRetractBrokenWires(
                a.Cords(),
                a.links.Select(l => (l.other?.thingIDNumber ?? -1, l.state)).ToList());

        public static bool Designated(Thing t) => t?.Map != null && t.Map.designationManager.DesignationOn(t, Des) != null;

        public static void SetDesignated(Thing t, bool on)
        {
            if (t?.Map == null) return;
            Designation d = t.Map.designationManager.DesignationOn(t, Des);
            if (on && d == null) t.Map.designationManager.AddDesignation(new Designation(t, Des));
            else if (!on && d != null) t.Map.designationManager.RemoveDesignation(d);
        }

        /// <summary>Player gizmo action: marks the pole for a colonist job when wireWorkIsJob is on, or retracts
        /// immediately when off.</summary>
        public static int OrderRetract(CompAerialAnchor a)
        {
            if (a == null || !HasBrokenWires(a)) return 0;
            if (!ShockRule.WireWorkUsesJob(AerialSettings.wireWorkIsJob))
            {
                int n = RetractAll(a);
                if (n > 0) SoundDefOf.Tick_Low.PlayOneShotOnCamera();
                return n;
            }
            SetDesignated(a.parent, !Designated(a.parent));
            return 0;
        }

        /// <summary>Coil every broken wire on <paramref name="a"/> back to the pole (every fallen cord and every Cut
        /// link, regardless of partner range or map) while leaving Up, Planned, and Unlinking spans untouched.</summary>
        public static int RetractAll(CompAerialAnchor a)
        {
            if (a == null) return 0;
            var linkStates = a.links.Select(l => (l.other?.thingIDNumber ?? -1, l.state)).ToList();
            AerialMath.RetractPlan plan = AerialMath.PlanRetract(a.Cords(), linkStates);
            if (!plan.Any)
            {
                if (a.parent != null) SetDesignated(a.parent, false);
                return 0;
            }

            int removed = 0;
            var partnersToTouch = new List<CompAerialAnchor>();
            foreach (SpanLink l in a.links.Where(x => x.state == SpanState.Cut).ToList())
            {
                if (l.other != null) partnersToTouch.Add(l.other);
            }
            // Remove all Cut links on this anchor (even if partner is null, destroyed, out of range, or on another map)
            int cutLinksRemoved = a.links.RemoveAll(l => l.state == SpanState.Cut);
            foreach (CompAerialAnchor partner in partnersToTouch)
            {
                partner.links.RemoveAll(l => l.other == a && l.state == SpanState.Cut);
                int pf = partner.fallen.RemoveAll(f => f.cutPartner == a.thingIDNumber);
                if (partner.Spawned && partner.Map != null)
                {
                    if (!Restringing.HasCut(partner)) Restringing.SetDesignated(partner.parent, false);
                    if (!HasBrokenWires(partner)) SetDesignated(partner.parent, false);
                    RM_MapComponent_Aerial pcomp = partner.Map.GetComponent<RM_MapComponent_Aerial>();
                    if (pf > 0 || cutLinksRemoved > 0)
                    {
                        pcomp?.DirtyGround(partner);
                        pcomp?.Notify_SpansChanged();
                    }
                }
            }

            int coiled = a.CoilCords(plan.CordIndices);
            removed = coiled > 0 ? coiled : cutLinksRemoved;
            wiresRetracted += removed;

            if (a.parent != null)
            {
                SetDesignated(a.parent, false);
                if (!Restringing.HasCut(a)) Restringing.SetDesignated(a.parent, false);
            }
            if (a.Spawned && a.Map != null)
            {
                RM_MapComponent_Aerial comp = a.Map.GetComponent<RM_MapComponent_Aerial>();
                comp?.DirtyGround(a);
                comp?.Notify_SpansChanged();
            }
            return removed;
        }
    }

    public class WorkGiver_RetractWires : WorkGiver_Scanner
    {
        public override PathEndMode PathEndMode => PathEndMode.Touch;

        public override bool ShouldSkip(Pawn pawn, bool forced = false) =>
            !AerialLineProfiles.AnyKindOn || !pawn.Map.designationManager.AnySpawnedDesignationOfDef(Retracting.Des);

        public override IEnumerable<Thing> PotentialWorkThingsGlobal(Pawn pawn) =>
            pawn.Map.designationManager.SpawnedDesignationsOfDef(Retracting.Des).Select(d => d.target.Thing).Where(t => t != null).ToList();

        public override bool HasJobOnThing(Pawn pawn, Thing t, bool forced = false)
        {
            CompAerialAnchor a = CompAerialAnchor.Of(t);
            if (a == null || !AerialLineProfiles.KindOn(a.Kind) || !Retracting.Designated(t) || !Retracting.HasBrokenWires(a)) return false;
            if (t.IsForbidden(pawn) || !pawn.CanReserve(t, 1, -1, null, forced)) return false;
            return pawn.CanReach(t, PathEndMode.Touch, Danger.Some);
        }

        public override Job JobOnThing(Pawn pawn, Thing t, bool forced = false) =>
            JobMaker.MakeJob(Retracting.Job, t);
    }

    public class JobDriver_RetractWires : JobDriver
    {
        private int workLeft = -1, workTotal = 1;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref workLeft, "rmRetractWorkLeft", -1);
            Scribe_Values.Look(ref workTotal, "rmRetractWorkTotal", 1);
        }

        public override bool TryMakePreToilReservations(bool errorOnFailed) => pawn.Reserve(job.targetA, job, 1, -1, null, errorOnFailed);

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDespawnedNullOrForbidden(TargetIndex.A);
            this.FailOn(() => !(CompAerialAnchor.Of(TargetThingA) is CompAerialAnchor ta && AerialLineProfiles.KindOn(ta.Kind))
                              || !Retracting.Designated(TargetThingA)
                              || !Retracting.HasBrokenWires(ta));
            yield return Toils_Goto.GotoThing(TargetIndex.A, PathEndMode.Touch);
            Toil work = ToilMaker.MakeToil("RM_RetractWires");
            work.initAction = () =>
            {
                if (workLeft > 0) return;
                CompAerialAnchor a = CompAerialAnchor.Of(TargetThingA);
                int n = a != null ? System.Math.Max(a.fallen.Count, a.links.Count(l => l.state == SpanState.Cut)) : 1;
                workTotal = AerialMath.RetractWorkTicks(n, pawn.GetStatValue(StatDefOf.ConstructionSpeed));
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
            Toil done = ToilMaker.MakeToil("RM_RetractWiresDone");
            done.initAction = () =>
            {
                CompAerialAnchor a = CompAerialAnchor.Of(TargetThingA);
                int n = Retracting.RetractAll(a);
                Retracting.jobsDone++;
                if (n > 0) SoundDefOf.Tick_Low.PlayOneShot(new TargetInfo(TargetThingA.Position, Map));
            };
            done.defaultCompleteMode = ToilCompleteMode.Instant;
            yield return done;
        }
    }
}
