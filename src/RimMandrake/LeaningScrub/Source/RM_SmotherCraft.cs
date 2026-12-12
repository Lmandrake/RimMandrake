using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.LeaningScrub
{
    // ════════════════════════════════════════════════════════════════════
    // LEANINGSCRUB_MECHANICS_BUILD_1 part 4 — the smother-craft.
    //
    // A pawn carries a smother-blanket to a venomvine stand and throws it over
    // (right-click order). The stand becomes a banked claim: the comp Scribes
    // the tick the blanket went on and shows a countdown on inspect. When the
    // claim matures the stand is gone and its dead wood lies where it stood.
    //
    // Why maturation is a MapComponent and not the comp's CompTickLong:
    // Plant.TickLong runs the comps (base.TickLong) and THEN its own growth
    // code, which dereferences Map — a comp destroying its plant mid-TickLong
    // would NRE the rest of that call (RimSage, decompiled Plant.TickLong).
    // So the comp only records state and registers itself; the MapComponent
    // (a transient index rebuilt from PostSpawnSetup on load) does the swap.
    // ════════════════════════════════════════════════════════════════════
    public class RM_CompProperties_Smotherable : CompProperties
    {
        // Dead venomvine yielded by a fully grown stand; scaled by growth.
        public int yieldCount = 40;

        public RM_CompProperties_Smotherable()
        {
            compClass = typeof(RM_CompSmotherable);
        }
    }

    public class RM_CompSmotherable : ThingComp
    {
        private int smotherStartTick = -1;
        private int smotherDurationTicks;
        private int smotherScheduledTicks;
        // Proof-only scheduling edge. Not a Mod Setting, never serialized globally.
        // The live harness captures/restores it and discloses both clocks.
        public static double ProofClockScale = 1;
        private long smotherDueTick = -1;

        public RM_CompProperties_Smotherable Props => (RM_CompProperties_Smotherable)props;

        public bool Smothered => RM_SmotherKernel.Smothered(smotherStartTick);

        public static int ClaimTicks => RM_SmotherKernel.ClaimTicks(RM_LeaningScrubSettings.smotherDays);

        public bool ValidClaim => new RM_SmotherClaim {Start=smotherStartTick,Duration=smotherDurationTicks,ScheduledDuration=smotherScheduledTicks,Due=smotherDueTick}.Valid;

        public int FrozenDurationTicks => smotherDurationTicks;
        public long FrozenDueTick => smotherDueTick;
        public int TicksRemaining => new RM_SmotherClaim {Start=smotherStartTick,Duration=smotherDurationTicks,ScheduledDuration=smotherScheduledTicks,Due=smotherDueTick}.Remaining(Find.TickManager.TicksGame);

        public bool StartSmother(Action consume = null)
        {
            return StartSmotherAt(Find.TickManager.TicksGame, consume);
        }

        /// <summary>Map generation (RM_GenStep_ScrubInjections): a claim found mid-cycle, started at
        /// <paramref name="startTick"/>. Invalid clocks and already smothered stands are refused.</summary>
        public bool StartSmotherAt(int startTick, Action consume = null)
        {
            if (Smothered) return false;
            var claim = RM_SmotherClaim.Begin(startTick, RM_LeaningScrubSettings.smotherDays, ProofClockScale);
            if (!claim.Valid)
                Log.Warning("LeaningScrub refused invalid smother clock for " + parent.ThingID + ": start=" + claim.Start + " duration=" + claim.Duration + " scheduled=" + claim.ScheduledDuration + " due=" + claim.Due);
            return RM_SmotherClaim.Commit(claim, Smothered, accepted =>
            {
                smotherStartTick = accepted.Start;
                smotherDurationTicks = accepted.Duration;
                smotherScheduledTicks = accepted.ScheduledDuration;
                smotherDueTick = accepted.Due;
                parent.Map?.GetComponent<RM_MapComponent_SmotherClaims>()?.Register(this);
            }, consume);
        }

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            if (Smothered)
            {
                parent.Map.GetComponent<RM_MapComponent_SmotherClaims>()?.Register(this);
            }
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            map?.GetComponent<RM_MapComponent_SmotherClaims>()?.Deregister(this);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref smotherStartTick, "rmSmotherStartTick", -1);
            Scribe_Values.Look(ref smotherDurationTicks, "rmSmotherDurationTicks", 0);
            Scribe_Values.Look(ref smotherScheduledTicks, "rmSmotherScheduledTicks", 0);
            Scribe_Values.Look(ref smotherDueTick, "rmSmotherDueTick", -1L);
        }

        public override string CompInspectStringExtra()
        {
            if (!Smothered)
            {
                return null;
            }
            if (!ValidClaim) return "Smothered: invalid claim fields; no fuel payout.";
            int left = TicksRemaining;
            if (left <= 0)
            {
                return "Smothered: dead through, ready to fall.";
            }
            return "Smothered under a blanket: dead wood in " + left.ToStringTicksToPeriod() + ". Frozen duration: " + smotherDurationTicks.ToStringTicksToPeriod() + (smotherScheduledTicks != smotherDurationTicks ? "; proof schedule: " + smotherScheduledTicks + " ticks." : ".");
        }
    }

    public class RM_MapComponent_SmotherClaims : MapComponent
    {
        private readonly HashSet<RM_CompSmotherable> claims = new HashSet<RM_CompSmotherable>();
        private readonly List<RM_CompSmotherable> tmpDue = new List<RM_CompSmotherable>();

        public RM_MapComponent_SmotherClaims(Map map) : base(map)
        {
        }

        public void Register(RM_CompSmotherable comp)
        {
            claims.Add(comp);
        }

        public void Deregister(RM_CompSmotherable comp)
        {
            claims.Remove(comp);
        }

        public override void MapComponentTick()
        {
            // A claim already on the ground keeps its clock with the feature off;
            // it simply does not mature until the feature is back on.
            if (!RM_SmotherKernel.PassRuns(claims.Count, Find.TickManager.TicksGame, RM_WindCalendar.On(RM_LeaningScrubSettings.smotherCraftEnabled)))
            {
                return;
            }
            tmpDue.Clear();
            foreach (RM_CompSmotherable c in claims)
            {
                if (c.ValidClaim && RM_SmotherKernel.Due(c.parent.Spawned, c.TicksRemaining))
                {
                    tmpDue.Add(c);
                }
            }
            for (int i = 0; i < tmpDue.Count; i++)
            {
                Mature(tmpDue[i]);
            }
            tmpDue.Clear();
        }

        private void Mature(RM_CompSmotherable comp)
        {
            Thing plant = comp.parent;
            IntVec3 pos = plant.Position;
            float growth = plant is Plant p ? p.Growth : 1f;
            int count = RM_SmotherKernel.YieldCount(comp.Props.yieldCount, growth, RM_LeaningScrubSettings.smotherYieldFactor);

            plant.Destroy(DestroyMode.Vanish); // PostDeSpawn deregisters

            ThingDef wood = RM_LeaningScrubDefOf.RM_DeadVenomvine;
            List<int> sizes = new List<int>();
            RM_SmotherKernel.Stacks(count, wood.stackLimit, sizes);
            for (int i = 0; i < sizes.Count; i++)
            {
                Thing stack = ThingMaker.MakeThing(wood);
                stack.stackCount = sizes[i];
                GenPlace.TryPlaceThing(stack, pos, map, ThingPlaceMode.Near);
            }
            Messages.Message("A smothered venomvine stand has died back to dead wood.",
                new TargetInfo(pos, map), MessageTypeDefOf.PositiveEvent);
        }
    }

    public class RM_JobDriver_SmotherVenomvine : JobDriver
    {
        private const TargetIndex StandInd = TargetIndex.A;
        private const TargetIndex BlanketInd = TargetIndex.B;
        private const int ThrowTicks = 600;

        private Thing Stand => job.GetTarget(StandInd).Thing;
        private Thing Blanket => job.GetTarget(BlanketInd).Thing;

        public override bool TryMakePreToilReservations(bool errorOnFailed)
        {
            return pawn.Reserve(Stand, job, 1, -1, null, errorOnFailed)
                && pawn.Reserve(Blanket, job, 1, 1, null, errorOnFailed);
        }

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDestroyedOrNull(StandInd);
            this.FailOn(() => !RM_WindCalendar.On(RM_LeaningScrubSettings.smotherCraftEnabled)); // switched off mid-job
            this.FailOn(() => Stand.TryGetComp<RM_CompSmotherable>()?.Smothered != false);

            yield return Toils_Goto.GotoThing(BlanketInd, PathEndMode.ClosestTouch)
                .FailOnDespawnedNullOrForbidden(BlanketInd)
                .FailOnSomeonePhysicallyInteracting(BlanketInd);
            yield return Toils_Haul.StartCarryThing(BlanketInd);
            yield return Toils_Goto.GotoThing(StandInd, PathEndMode.Touch);

            Toil work = Toils_General.Wait(ThrowTicks, StandInd);
            work.WithProgressBarToilDelay(StandInd);
            work.FailOnCannotTouch(StandInd, PathEndMode.Touch);
            yield return work;

            Toil finish = ToilMaker.MakeToil("SmotherVenomvine");
            finish.defaultCompleteMode = ToilCompleteMode.Instant;
            finish.initAction = delegate
            {
                Thing carried = pawn.carryTracker.CarriedThing;
                RM_CompSmotherable comp = Stand.TryGetComp<RM_CompSmotherable>();
                if (carried == null || carried.Destroyed || carried.stackCount < 1 || carried.def != RM_LeaningScrubDefOf.RM_SmotherBlanket || comp == null)
                {
                    return;
                }
                bool started = comp.StartSmother(delegate
                {
                    Thing used = carried.SplitOff(1);
                    used.Destroy();
                    if (pawn.carryTracker.CarriedThing != null)
                        pawn.carryTracker.TryDropCarriedThing(pawn.Position, ThingPlaceMode.Near, out Thing _);
                });
                if (!started)
                    Messages.Message("Cannot smother: this claim is already held or cannot finish within the game's clock.", Stand, MessageTypeDefOf.RejectInput, false);
            };
            yield return finish;
        }
    }

    // Right-click a venomvine stand with a colonist selected. FloatMenuMakerMap
    // auto-registers every non-abstract FloatMenuOptionProvider subclass.
    public class RM_FloatMenuOptionProvider_Smother : FloatMenuOptionProvider
    {
        protected override bool Drafted => true;

        protected override bool Undrafted => true;

        protected override bool Multiselect => false;

        protected override bool RequiresManipulation => true;

        protected override FloatMenuOption GetSingleOptionFor(Thing clickedThing, FloatMenuContext context)
        {
            if (!RM_WindCalendar.On(RM_LeaningScrubSettings.smotherCraftEnabled) || !(clickedThing is Plant))
            {
                return null;
            }
            RM_CompSmotherable comp = clickedThing.TryGetComp<RM_CompSmotherable>();
            if (comp == null || comp.Smothered)
            {
                return null;
            }
            Pawn actor = context.FirstSelectedPawn;
            if (actor == null || actor.Map != clickedThing.Map)
            {
                return null;
            }

            string label = "Smother " + clickedThing.LabelShort + " with a smother-blanket";
            if (!actor.CanReach(clickedThing, PathEndMode.Touch, Danger.Deadly))
            {
                return new FloatMenuOption(label + ": " + "NoPath".Translate().CapitalizeFirst(), null);
            }
            Thing blanket = GenClosest.ClosestThingReachable(actor.Position, actor.Map,
                ThingRequest.ForDef(RM_LeaningScrubDefOf.RM_SmotherBlanket), PathEndMode.ClosestTouch,
                TraverseParms.For(actor), 9999f,
                t => !t.IsForbidden(actor) && actor.CanReserve(t));
            if (blanket == null)
            {
                return new FloatMenuOption(label + ": no reachable smother-blanket", null);
            }
            if (!actor.CanReserve(clickedThing))
            {
                return new FloatMenuOption(label + ": reserved", null);
            }

            return FloatMenuUtility.DecoratePrioritizedTask(new FloatMenuOption(label, delegate
            {
                Job job = JobMaker.MakeJob(RM_LeaningScrubDefOf.RM_SmotherVenomvine, clickedThing, blanket);
                job.count = 1;
                actor.jobs.TryTakeOrderedJob(job, JobTag.Misc);
            }), actor, clickedThing);
        }
    }
}
