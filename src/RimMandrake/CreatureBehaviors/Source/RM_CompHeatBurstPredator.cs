using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// DESERT_BURST_PREDATOR_FLAGSHIP_1. desert.md §4/§10's "nearly native"
    /// burst-then-retreat behaviour: the trigger and the retreat are the two
    /// halves DESERT_SHADE_GRID_KEYSTONE_1 explicitly left for this item
    /// ("a future burst-predator's own attack JobDriver creates this with
    /// HediffMaker.MakeHediff... the same one-line AddHediff idiom
    /// GhoulFrenzy itself uses").
    ///
    /// Polling comp, not a ThinkTree JobGiver — same shape as this
    /// assembly's own RM_CompAquaticAmbusher, and for the same reason: it
    /// needs to fire mid-hunt (while the pawn's current job is vanilla's own
    /// JobDriver_PredatorHunt) without a Harmony patch on that job driver,
    /// and this assembly ships no Harmony dependency (RM_CreatureBehaviors.
    /// csproj's own header).
    ///
    /// Trigger half: no RM_HeatDrivenBurst hediff present + a hostile target
    /// within burstTriggerRangeCells -> HediffMaker.MakeHediff + Severity=1
    /// (the "bursting" stage) + AddHediff. Returns no job — the pawn's own
    /// ThinkTree/JobDriver_PredatorHunt keeps driving the chase, now boosted
    /// by the hediff's own statOffsets/statFactors.
    ///
    /// Retreat half: hediff present and its severity has decayed (via
    /// RM_HediffComp_ShadeDrivenSeverity, ShadeAt-driven) to or below
    /// heatFatigueSeverityThreshold -> if not already standing somewhere
    /// that clears retreatShadeThreshold, force a Goto job toward the
    /// nearest cell that does, within retreatSearchRadiusCells. This does
    /// not "heal" the hediff (both severityPerDayInSun and
    /// severityPerDayInShade are negative — it always decays) — reaching
    /// shade only lets the heat-fatigue tail burn off at the shade rate
    /// (faster) instead of the sun rate.
    /// </summary>
    public class RM_CompHeatBurstPredator : ThingComp
    {
        public RM_CompProperties_HeatBurstPredator Props => (RM_CompProperties_HeatBurstPredator)props;

        private RM_LastOutcomeLog outcome;

        /// <summary>CB-7: the last decision, readable by a test (null until the first one).</summary>
        public RM_LastOutcomeLog Outcome => outcome;

        private void Note(string code) { RM_LastOutcomeLog.Record(ref outcome, code); }

        public override string CompInspectStringExtra() { return RM_PaneText.WithDevLine(PaneLine(), outcome); }

        // ONE_CLICK_KEYS: RM_Pane_HeatBurst_*
        // ONE_CLICK_KEYS: RM_Pane_Dakkra_*
        private string PaneLine()
        {
            Pawn pawn = RM_PaneText.ActivePawn(parent);
            if (pawn == null || !RM_CreatureBehaviorsSettings.heatDrivenBurstEnabled || Props.hediffDef == null)
            {
                return null;
            }
            return (Props.paneKeys + "_" + PaneState(pawn)).Translate();
        }

        private string PaneState(Pawn pawn)
        {
            RM_MapComponent_ShadeGrid grid = pawn.Map.GetComponent<RM_MapComponent_ShadeGrid>();
            bool shaded = grid != null && grid.ShadeAt(pawn.Position) >= Props.retreatShadeThreshold;
            Hediff burst = pawn.health.hediffSet.GetFirstHediffOfDef(Props.hediffDef);
            if (burst == null)
            {
                return shaded ? "IdleShade" : "IdleOpen";
            }
            if (burst.Severity > Props.heatFatigueSeverityThreshold)
            {
                return pawn.pather != null && pawn.pather.MovingNow ? "Rushing" : "Tensed";
            }
            if (shaded || grid == null)
            {
                return "Resting";
            }
            return RetreatingToShade(pawn, grid) ? "ToShade" : "NoShade";
        }

        // A Goto into sun is not a retreat.
        private bool RetreatingToShade(Pawn pawn, RM_MapComponent_ShadeGrid grid)
        {
            Job cur = pawn.jobs?.curJob;
            return cur != null && cur.def == JobDefOf.Goto && cur.targetA.IsValid
                && cur.targetA.Cell.InBounds(pawn.Map) && grid.ShadeAt(cur.targetA.Cell) >= Props.retreatShadeThreshold;
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            if (!RM_CreatureBehaviorsSettings.heatDrivenBurstEnabled || Props.hediffDef == null)
            {
                yield break;
            }
            yield return RM_PaneText.Row(parent, "RM_Card_HeatBurst_Rush".Translate(), RM_PaneText.Cells(Props.burstTriggerRangeCells),
                "RM_Card_HeatBurst_RushReport".Translate(), 0);
            yield return RM_PaneText.Row(parent, "RM_Card_HeatBurst_Overheats".Translate(), "RM_Card_HeatBurst_OverheatsValue".Translate(),
                "RM_Card_HeatBurst_OverheatsReport".Translate(), 1);
            yield return RM_PaneText.Row(parent, "RM_Card_HeatBurst_Shade".Translate(), RM_PaneText.Cells(Props.retreatSearchRadiusCells),
                "RM_Card_HeatBurst_ShadeReport".Translate(), 2);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Deep.Look(ref outcome, "lastOutcome");
        }

        public override void CompTick()
        {
            base.CompTick();

            if (!(parent is Pawn pawn) || !pawn.Spawned || pawn.Dead || pawn.Map == null || pawn.Downed)
            {
                return;
            }

            if (!parent.IsHashIntervalTick(System.Math.Max(1, Props.checkIntervalTicks)))
            {
                return;
            }

            if (!RM_CreatureBehaviorsSettings.heatDrivenBurstEnabled || Props.hediffDef == null)
            {
                Note("off");
                return; // mod option: the shared burst/retreat hediff is off — never trigger or retreat
            }

            Hediff burst = pawn.health.hediffSet.GetFirstHediffOfDef(Props.hediffDef);
            if (burst == null)
            {
                TryTriggerBurst(pawn);
                return;
            }

            if (burst.Severity <= Props.heatFatigueSeverityThreshold)
            {
                TryRetreatToShade(pawn);
            }
        }

        private void TryTriggerBurst(Pawn pawn)
        {
            Pawn target = FindHostileTarget(pawn);
            if (target == null)
            {
                Note("no_target");
                return;
            }

            Hediff hediff = HediffMaker.MakeHediff(Props.hediffDef, pawn);
            hediff.Severity = 1f;
            pawn.health.AddHediff(hediff);
            Note("burst_started");
        }

        private Pawn FindHostileTarget(Pawn pawn)
        {
            IReadOnlyList<Pawn> pawns = pawn.Map.mapPawns.AllPawnsSpawned;
            Pawn best = null;
            float bestDistSq = Props.burstTriggerRangeCells * Props.burstTriggerRangeCells;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn candidate = pawns[i];
                if (!RM_AmbushJobPolicy.IsPrey(pawn, candidate))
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

        private void TryRetreatToShade(Pawn pawn)
        {
            RM_MapComponent_ShadeGrid grid = pawn.Map.GetComponent<RM_MapComponent_ShadeGrid>();
            if (!RM_AmbushJobPolicy.MayForceJobOn(pawn))
            {
                Note("not_interruptible");
                return;
            }
            if (grid == null || grid.ShadeAt(pawn.Position) >= Props.retreatShadeThreshold)
            {
                // CREATURE_JOB_INTERRUPTION_POLICY_1: a fatigued predator in shade does not let a hunt carry it
                // back into the sun. PROVISIONAL: a hunt or melee job whose target stands in sun is replaced by a
                // short Wait, re-checked every interval while fatigue lasts.
                Job hunting = pawn.jobs?.curJob;
                if (grid != null && hunting != null
                    && (hunting.def == JobDefOf.PredatorHunt || hunting.def == JobDefOf.AttackMelee)
                    && hunting.targetA.IsValid && hunting.targetA.Cell.InBounds(pawn.Map)
                    && grid.ShadeAt(hunting.targetA.Cell) < Props.retreatShadeThreshold)
                {
                    Job hold = JobMaker.MakeJob(JobDefOf.Wait);
                    hold.expiryInterval = System.Math.Max(1, Props.checkIntervalTicks) + 1;
                    hold.checkOverrideOnExpire = true;
                    pawn.jobs.StartJob(hold, JobCondition.InterruptForced, resumeCurJobAfterwards: false);
                    Note("hunt_held_in_shade");
                    return;
                }
                Note("shaded");
                return; // already shaded enough — sit and let the fatigue tail burn off
            }

            if (RetreatingToShade(pawn, grid))
            {
                Note("retreating");
                return; // already retreating to shade — don't restart the goto every interval tick
            }

            bool found = CellFinder.TryFindRandomCellNear(pawn.Position, pawn.Map, (int)Props.retreatSearchRadiusCells,
                (IntVec3 c) => c.Standable(pawn.Map) && grid.ShadeAt(c) >= Props.retreatShadeThreshold
                    && pawn.Map.reachability.CanReach(pawn.Position, c, PathEndMode.OnCell, TraverseParms.For(pawn)),
                out IntVec3 dest);
            if (!found)
            {
                Note("no_shade_found");
                return;
            }

            Note("retreat_ordered");
            Job job = JobMaker.MakeJob(JobDefOf.Goto, dest);
            pawn.jobs.StartJob(job, JobCondition.InterruptForced, resumeCurJobAfterwards: false, cancelBusyStances: true);
        }
    }
}
