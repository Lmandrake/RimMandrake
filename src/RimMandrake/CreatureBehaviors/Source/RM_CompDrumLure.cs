using System;
using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// See RM_CompProperties_DrumLure for the mechanic and why it's new C#.
    ///
    /// Polling comp, not a ThinkTree JobGiver — same shape as this
    /// assembly's own RM_CompAquaticAmbusher / RM_CompHeatBurstPredator, and
    /// for the same reason: it needs to act on a pawn OTHER than the one it
    /// is attached to (forcing a job on the victim) without a Harmony patch,
    /// and this assembly ships no Harmony dependency.
    ///
    /// State machine, polled from CompTick at checkIntervalTicks:
    ///   no lured target  -> stay hidden (BecomeInvisible); scan for a
    ///                       hostile pawn within lureRadiusCells that isn't
    ///                       already carrying luredHediff (someone else's
    ///                       lure, or mid-compulsion already); roll
    ///                       lureChancePerScan — a miss is the sheet's own
    ///                       "appraised, and declined"; a hit applies
    ///                       luredHediff to the victim and forces a plain
    ///                       vanilla Goto job toward the predator's own
    ///                       cell, exactly the way this assembly's own
    ///                       RM_CompHeatBurstPredator.TryRetreatToShade
    ///                       forces a Goto on ITS OWN pawn — reused here on
    ///                       the TARGET instead. No new JobDriver.
    ///   lured target set -> if it died, despawned, left the map, or its
    ///                       marker hediff already expired on its own
    ///                       (HediffCompProperties_Disappears — the lure
    ///                       broke), drop it and go back to hidden/waiting;
    ///                       if it has closed to ambushRangeCells, surface
    ///                       and strike (forced AttackMelee, same idiom as
    ///                       CompProximityHatch.Aggro in the sibling
    ///                       ProximityHatch mod); otherwise keep waiting
    ///                       hidden — the compulsion job itself carries the
    ///                       victim the rest of the way, this comp does not
    ///                       re-issue it every tick.
    /// </summary>
    public class RM_CompDrumLure : ThingComp
    {
        private Pawn luredTarget;
        private int luredSinceTick = -1;

        // CREATURE_JOB_INTERRUPTION_POLICY_1. PROVISIONAL (auto-decided 2026-10-09): a lure that has not closed to
        // ambush range within 2500 ticks (one in-game hour) breaks, whether or not a marker hediff is configured.
        private const int LureTimeoutTicks = 2500;

        private RM_LastOutcomeLog outcome;

        /// <summary>CB-7: the last decision, readable by a test (null until the first one).</summary>
        public RM_LastOutcomeLog Outcome => outcome;

        private void Note(string code) { RM_LastOutcomeLog.Record(ref outcome, code); }

        // Tick the last prey broke free; -1 when none has, or a new lure or a strike followed it.
        private int lureLostTick = -1;

        // Proposed: how long the pane still tells of the footfalls stopping. One in-game hour, the lure's own length.
        private const int PreyLostShownTicks = LureTimeoutTicks;

        public override string CompInspectStringExtra() { return RM_PaneText.WithDevLine(PaneLine(), outcome); }

        private string PaneLine()
        {
            Pawn pawn = RM_PaneText.ActivePawn(parent);
            if (pawn == null)
            {
                return null;
            }
            if (!RM_CreatureBehaviorsSettings.drumLureEnabled)
            {
                return "RM_Pane_DrumLure_Off".Translate();
            }
            if (pawn.CurJobDef == JobDefOf.AttackMelee)
            {
                return "RM_Pane_DrumLure_Striking".Translate();
            }
            if (luredTarget != null)
            {
                return "RM_Pane_DrumLure_Drumming".Translate();
            }
            bool justLost = lureLostTick >= 0 && Find.TickManager.TicksGame - lureLostTick < PreyLostShownTicks;
            return justLost ? "RM_Pane_DrumLure_PreyLost".Translate() : "RM_Pane_DrumLure_Quiet".Translate();
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            if (!RM_CreatureBehaviorsSettings.drumLureEnabled)
            {
                yield break;
            }
            float chance = Math.Min(1f, Props.lureChancePerScan * RM_CreatureBehaviorsSettings.drumLureChanceMultiplier);
            yield return RM_PaneText.Row(parent, "RM_Card_DrumLure_Carries".Translate(), RM_PaneText.Cells(Props.lureRadiusCells),
                "RM_Card_DrumLure_CarriesReport".Translate(), 0);
            yield return RM_PaneText.Row(parent, "RM_Card_DrumLure_Chance".Translate(), chance.ToStringPercent(),
                "RM_Card_DrumLure_ChanceReport".Translate(), 1);
            yield return RM_PaneText.Row(parent, "RM_Card_DrumLure_Strikes".Translate(), RM_PaneText.Cells(Props.ambushRangeCells),
                "RM_Card_DrumLure_StrikesReport".Translate(), 2);
            yield return RM_PaneText.Row(parent, "RM_Card_DrumLure_GivesUp".Translate(), LureTimeoutTicks.ToStringTicksToPeriod(),
                "RM_Card_DrumLure_GivesUpReport".Translate(), 3);
        }

        public RM_CompProperties_DrumLure Props => (RM_CompProperties_DrumLure)props;

        public override void CompTick()
        {
            base.CompTick();

            if (!RM_CreatureBehaviorsSettings.drumLureEnabled && luredTarget != null)
            {
                ClearLure(removeHediff: true); // option off: release the target even while this carrier is downed/inactive
            }

            if (!(parent is Pawn pawn) || !pawn.Spawned || pawn.Dead || pawn.Map == null || pawn.Downed)
            {
                if (luredTarget != null)
                {
                    ClearLure(removeHediff: true); // a downed/despawned carrier releases its victim
                }
                return;
            }

            if (!parent.IsHashIntervalTick(Math.Max(1, Props.checkIntervalTicks)))
            {
                return;
            }

            if (!RM_CreatureBehaviorsSettings.drumLureEnabled)
            {
                // mod option off: drop any in-progress lure (the victim keeps
                // walking wherever it was already headed) and stay visible —
                // the pawn hunts exactly like a normal vanilla predator from
                // here, same degrade-cleanly posture as aquaticAmbushEnabled.
                ClearLure(removeHediff: true);
                BecomeVisible(pawn);
                Note("off");
                return;
            }

            if (luredTarget != null)
            {
                TickExistingLure(pawn);
                return;
            }

            TryStartLure(pawn);
        }

        private void TickExistingLure(Pawn pawn)
        {
            if (luredSinceTick < 0)
            {
                luredSinceTick = Find.TickManager.TicksGame; // a lure from a save made before the timeout existed
            }
            if (!StillLured(luredTarget, pawn))
            {
                ClearLure(removeHediff: true);
                BecomeInvisible(pawn);
                lureLostTick = Find.TickManager.TicksGame;
                Note("lure_lost");
                return;
            }

            float distSq = (luredTarget.Position - pawn.Position).LengthHorizontalSquared;
            if (distSq <= Props.ambushRangeCells * Props.ambushRangeCells)
            {
                lureLostTick = -1;
                Note("ambush");
                Ambush(pawn, luredTarget);
                return;
            }

            Note("waiting");
            BecomeInvisible(pawn); // still patient, still hidden, still waiting — the compulsion job is doing the work
        }

        private void TryStartLure(Pawn pawn)
        {
            BecomeInvisible(pawn);

            Pawn target = FindLureCandidate(pawn);
            if (target == null)
            {
                Note("no_candidate");
                return;
            }

            if (!Rand.Chance(Props.lureChancePerScan * RM_CreatureBehaviorsSettings.drumLureChanceMultiplier))
            {
                Note("declined");
                return; // appraised, and declined — the sheet's own default
            }

            ApplyLuredHediff(target);
            ForceGotoLure(pawn, target);
            luredTarget = target;
            luredSinceTick = Find.TickManager.TicksGame;
            lureLostTick = -1;
            Note("lure_started");
        }

        private Pawn FindLureCandidate(Pawn pawn)
        {
            IReadOnlyList<Pawn> pawns = pawn.Map.mapPawns.AllPawnsSpawned;
            Pawn best = null;
            float bestDistSq = Props.lureRadiusCells * Props.lureRadiusCells;

            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn candidate = pawns[i];
                if (candidate == pawn || !CanBeLured(candidate, pawn))
                {
                    continue;
                }

                float distSq = (candidate.Position - pawn.Position).LengthHorizontalSquared;
                if (distSq <= bestDistSq)
                {
                    bestDistSq = distSq;
                    best = candidate;
                }
            }

            return best;
        }

        // Same targeting convention as RM_CompHeatBurstPredator/
        // RM_CompAquaticAmbusher in this assembly (HostileTo), for
        // consistency across the desert's ambush predators rather than a
        // fresh targeting rule invented for this one comp.
        private bool CanBeLured(Pawn candidate, Pawn pawn)
        {
            if (candidate == null || candidate.Dead || !candidate.Spawned || candidate.Downed || candidate.Map != pawn.Map)
            {
                return false;
            }

            if (!RM_AmbushJobPolicy.IsPrey(pawn, candidate) || !RM_AmbushJobPolicy.MayForceJobOn(candidate))
            {
                return false;
            }

            if (!candidate.CanReach(pawn, PathEndMode.Touch, Danger.Deadly))
            {
                return false; // no compulsion toward a cell the victim cannot walk to
            }

            if (Props.luredHediff != null && candidate.health?.hediffSet.GetFirstHediffOfDef(Props.luredHediff) != null)
            {
                return false; // already someone else's lure, or already mid-compulsion
            }

            return true;
        }

        private bool StillLured(Pawn candidate, Pawn pawn)
        {
            if (candidate == null || candidate.Dead || !candidate.Spawned || candidate.Map != pawn.Map
                || candidate.Downed || candidate.Drafted || candidate.InMentalState)
            {
                return false;
            }

            if (luredSinceTick >= 0 && Find.TickManager.TicksGame - luredSinceTick > LureTimeoutTicks)
            {
                return false;
            }

            if (Props.luredHediff == null)
            {
                return true; // no marker configured — trust our own field until ambush/clear
            }

            return candidate.health?.hediffSet.GetFirstHediffOfDef(Props.luredHediff) != null;
        }

        private void ForceGotoLure(Pawn pawn, Pawn target)
        {
            if (target.jobs == null)
            {
                return;
            }

            Job job = JobMaker.MakeJob(JobDefOf.Goto, pawn.Position);
            job.locomotionUrgency = LocomotionUrgency.Walk; // drawn in, not panicked — it thinks it found an easy meal
            target.jobs.StartJob(job, JobCondition.InterruptForced, resumeCurJobAfterwards: false, cancelBusyStances: true);
        }

        private void ApplyLuredHediff(Pawn target)
        {
            if (Props.luredHediff == null || target.health == null)
            {
                return;
            }

            if (target.health.hediffSet.GetFirstHediffOfDef(Props.luredHediff) != null)
            {
                return;
            }

            Hediff hediff = HediffMaker.MakeHediff(Props.luredHediff, target);
            target.health.AddHediff(hediff);
        }

        private void Ambush(Pawn pawn, Pawn target)
        {
            ClearLure(removeHediff: true);
            BecomeVisible(pawn);

            if (target.Spawned && RM_AmbushJobPolicy.MayForceJobOn(pawn) && target.jobs != null)
            {
                Job job = JobMaker.MakeJob(JobDefOf.AttackMelee, target);
                pawn.jobs.StartJob(job, JobCondition.InterruptForced, resumeCurJobAfterwards: false, cancelBusyStances: true);
            }
        }

        private void ClearLure(bool removeHediff)
        {
            if (removeHediff && luredTarget?.health != null && Props.luredHediff != null)
            {
                Hediff hediff = luredTarget.health.hediffSet.GetFirstHediffOfDef(Props.luredHediff);
                if (hediff != null)
                {
                    luredTarget.health.RemoveHediff(hediff);
                }
            }

            luredTarget = null;
            luredSinceTick = -1;
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            ClearLure(removeHediff: true);
        }

        public override void Notify_Killed(Map prevMap, DamageInfo? dinfo = null)
        {
            base.Notify_Killed(prevMap, dinfo);
            ClearLure(removeHediff: true);
        }

        private void BecomeInvisible(Pawn pawn)
        {
            if (Props.submersionHediff == null || pawn.health == null)
            {
                return;
            }

            if (pawn.health.hediffSet.GetFirstHediffOfDef(Props.submersionHediff) != null)
            {
                return; // already submerged/invisible
            }

            Hediff hediff = HediffMaker.MakeHediff(Props.submersionHediff, pawn);
            pawn.health.AddHediff(hediff); // HediffComp_Invisibility.CompPostPostAdd calls BecomeInvisible(instant: true) itself
        }

        private void BecomeVisible(Pawn pawn)
        {
            if (Props.submersionHediff == null || pawn.health == null)
            {
                return;
            }

            Hediff hediff = pawn.health.hediffSet.GetFirstHediffOfDef(Props.submersionHediff);
            if (hediff == null)
            {
                return; // already visible
            }

            pawn.GetInvisibilityComp()?.BecomeVisible(instant: true);
            pawn.health.RemoveHediff(hediff);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_References.Look(ref luredTarget, "luredTarget");
            Scribe_Values.Look(ref luredSinceTick, "luredSinceTick", -1);
            Scribe_Values.Look(ref lureLostTick, "lureLostTick", -1);
            Scribe_Deep.Look(ref outcome, "lastOutcome");
        }
    }
}
