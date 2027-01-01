// Studying a machine (DESIGN.md "Research"): the base game's analysis, made into standing work.
// Read from the 1.6 decomp: no base-game work giver starts JobDefOf.AnalyzeItem (CompAnalyzable.OrderForceTarget, reached from the
// targeter gizmo or the float menu, is the only starter); JobDriver_AnalyzeItem goes to the thing (ClosestTouch), waits
// analysisDurationHours*2500/ResearchSpeed ticks and calls OnAnalyzed; progress is kept by analysis id in Find.AnalysisManager; and
// CompInteractable.CanInteract refuses while cooldownTicks > 0, but nothing on the analysis path starts that cooldown (only
// Interact, which analysis never calls). So this comp starts the cooldown itself after each session that leaves the analysis
// unfinished, which is what spaces the sessions out. The base cooldown counts down only in CompTick, and no machine of
// this mod gets CompTick (a Wrecked def ticks Never, a Kludged one Rare): so the cooldown here is an end tick on the game
// clock, read where it is asked (CanInteract), never a counter.
using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.WreckedMachines
{
    public class CompMachineStudy : CompAnalyzableUnlockResearch
    {
        /// <summary>The player's standing order: researchers study this machine whenever it can be studied.</summary>
        public bool studyOn;

        public AnalysisDetails Details
        {
            get
            {
                Find.AnalysisManager.TryGetAnalysisProgress(AnalysisID, out AnalysisDetails d);
                return d;
            }
        }

        public bool Complete => Find.AnalysisManager.IsAnalysisComplete(AnalysisID);

        /// <summary>The machine's line is switched on (a switched-off line's projects are hidden, so its study is too).</summary>
        public bool LineOn
        {
            get
            {
                RM_MachineLineDef l = RM_MachineLines.LineOf(parent.def, out _);
                return l == null || RM_MachineLines.IsOn(l);
            }
        }

        public bool Wanted => studyOn && !Complete && LineOn;

        /// <summary>The game tick at which the cooldown after a study session ends. A counter that CompTick lowers never fell
        /// here: the study stood still after its first session (WreckedMachines range rehearsal 2026-12-12,
        /// sc_study_opens_first_project: sessions 0, 0, 1, 1, 1 ... over 6 days).</summary>
        public int cooldownUntil;

        /// <summary>Research work done in the session under way (a tick at research speed 1 is 1). It stays on the machine when the
        /// researcher leaves to eat or sleep, and anyone may go on from it (review 001, WM-R3).</summary>
        public float sessionWork;

        public float SessionTotal => UnityEngine.Mathf.Max(1f, Props.analysisDurationHours * 2500f);

        /// <summary>Adds work; true when it ended the session.</summary>
        public bool StudyFor(Pawn pawn, float amount)
        {
            sessionWork += amount;
            if (sessionWork < SessionTotal) return false;
            sessionWork = 0f;
            OnAnalyzed(pawn);
            return true;
        }

        /// <summary>The order by hand (float menu, targeter) takes the same job as the standing work.</summary>
        public override void OrderForceTarget(LocalTargetInfo target)
        {
            JobDef job = RM_StudyDefs.Study;
            if (!LineOn) return;
            if (job == null || !Props.canStudyInPlace) { base.OrderForceTarget(target); return; }
            if (!ValidateTarget(target, showMessages: false)) return;
            CompForbiddable f = parent.TryGetComp<CompForbiddable>();
            if (f != null) f.Forbidden = false;
            target.Pawn.jobs.TryTakeOrderedJob(JobMaker.MakeJob(job, parent), JobTag.Misc);
        }

        public bool Cooling => Find.TickManager.TicksGame < cooldownUntil;

        protected override void StartCooldown()
        {
            cooldownTicks = 0;
            cooldownUntil = Find.TickManager.TicksGame + Props.cooldownTicks;
        }

        public override AcceptanceReport CanInteract(Pawn activateBy = null, bool checkOptionalItems = true)
        {
            if (!LineOn) return "Switched off under Ancient machines in Mod Settings";      // the right-click order says it, greyed
            if (Cooling)
                return "The last study session is still being worked through (" +
                    "DurationLeft".Translate((cooldownUntil - Find.TickManager.TicksGame).ToStringTicksToPeriod()) + ")";
            return base.CanInteract(activateBy, checkOptionalItems);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref studyOn, "rmStudyOn", false);
            Scribe_Values.Look(ref sessionWork, "rmStudySessionWork", 0f);
            Scribe_Values.Look(ref cooldownUntil, "rmStudyCooldownUntil", 0);
            // A save made before this held the base counter, which never falls on these machines: carry it to the clock.
            if (Scribe.mode == LoadSaveMode.PostLoadInit && cooldownTicks > 0)
            {
                cooldownUntil = Find.TickManager.TicksGame + cooldownTicks;
                cooldownTicks = 0;
            }
        }

        public override IEnumerable<Gizmo> CompGetGizmosExtra()
        {
            // Replaces the base targeter gizmo; the base float-menu order (CompFloatMenuOptions) stays as it is.
            if (parent.SpawnedOrAnyParentSpawned && !Complete && LineOn)
            {
                AnalysisDetails d = Details;
                string progress = d != null ? " (" + d.timesDone + " of " + d.required + " sessions done)" : "";
                yield return new Command_Toggle
                {
                    defaultLabel = "Study",
                    defaultDesc = "When on, researchers come to study this machine by themselves, one session after each cooldown, until "
                        + "the analysis is complete" + progress + ". Completing it unlocks its restoration research.",
                    icon = UIIcon,
                    isActive = () => studyOn,
                    toggleAction = () => studyOn = !studyOn,
                };
            }
            if (DebugSettings.ShowDevGizmos)
            {
                if (Cooling)
                    yield return new Command_Action { defaultLabel = "DEV: Reset cooldown", action = () => cooldownUntil = 0 };
                Pawn any = Find.CurrentMap?.mapPawns.FreeColonistsSpawned.FirstOrFallback();
                if (any != null && !Complete)
                    yield return new Command_Action { defaultLabel = "DEV: Finish one study session", action = () => OnAnalyzed(any) };
            }
        }

        public override void OnAnalyzed(Pawn pawn)
        {
            base.OnAnalyzed(pawn);
            if (!parent.Destroyed && !Complete && Props.cooldownTicks > 0) StartCooldown();
        }

        public override string CompInspectStringExtra()
        {
            if (!LineOn) return null;                                     // CompWreckedMachine says that the line is off
            if (Complete || (parent.TryGetComp<CompWreckedMachine>()?.Active ?? false)) return null;   // an open repair has the pane to itself
            // The base text (the def's inspectString) is not shown: each state below says more.
            if (studyOn && !Cooling && NobodyResearches()) return "RM_WreckedMachines_Pane_Study_NoHands".Translate();
            if (Cooling) return "RM_WreckedMachines_Pane_Study_Rest".Translate((cooldownUntil - Find.TickManager.TicksGame).ToStringTicksToPeriod());
            if (sessionWork > 0f) return "RM_WreckedMachines_Pane_Study_Open".Translate();
            // The sessions belong to the kind of machine, not to this one, so these two lines speak of the kind.
            return ((Details?.timesDone ?? 0) > 0 ? "RM_WreckedMachines_Pane_Study_More" : "RM_WreckedMachines_Pane_Study_Never").Translate();
        }

        /// <summary>review_006 WM6-14: Study is on, and no colonist on this map has Research work switched on.</summary>
        private bool NobodyResearches()
        {
            if (!parent.Spawned) return false;
            foreach (Pawn p in parent.Map.mapPawns.FreeColonistsSpawned)
                if (p.workSettings != null && p.workSettings.EverWork && p.workSettings.WorkIsActive(WorkTypeDefOf.Research)) return false;
            return true;
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            if (!LineOn) yield break;
            AnalysisDetails d = Details;
            yield return Row("RM_WreckedMachines_Card_Studied_Label", d == null ? "RM_WreckedMachines_Card_Studied_None".Translate()
                : "RM_WreckedMachines_Card_Studied_Value".Translate(d.timesDone, d.required), "RM_WreckedMachines_Card_Studied_Desc", 3990);
            if (Complete) yield break;
            if (sessionWork > 0f)
                yield return Row("RM_WreckedMachines_Card_Session_Label", "RM_WreckedMachines_Card_Session_Value".Translate((sessionWork / SessionTotal).ToStringPercent()),
                    "RM_WreckedMachines_Card_Session_Desc", 3989);
            if (Cooling)
                yield return Row("RM_WreckedMachines_Card_Next_Label", "RM_WreckedMachines_Card_Next_Value".Translate((cooldownUntil - Find.TickManager.TicksGame).ToStringTicksToPeriod()),
                    "RM_WreckedMachines_Card_Next_Desc", 3988);
        }

        private static StatDrawEntry Row(string label, string value, string about, int order) =>
            new StatDrawEntry(StatCategoryDefOf.Building, label.Translate(), value, about.Translate(), order);
    }

    /// <summary>Research work: study a machine whose Study toggle is on, whose analysis is unfinished and which the pawn may
    /// interact with now (not on cooldown, reachable, not forbidden, the pawn able to research).</summary>
    public class WorkGiver_StudyMachine : WorkGiver_Scanner
    {
        public override PathEndMode PathEndMode => PathEndMode.ClosestTouch;

        public override Danger MaxPathDanger(Pawn pawn) => Danger.Deadly;

        private static CompMachineStudy StudyOf(Thing t)
        {
            CompMachineStudy c = t.TryGetComp<CompMachineStudy>();
            return c != null && c.Wanted && c.Props.canStudyInPlace ? c : null;
        }

        public override IEnumerable<Thing> PotentialWorkThingsGlobal(Pawn pawn)
        {
            foreach (Thing t in pawn.Map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial))
                if (StudyOf(t) != null) yield return t;
        }

        public override bool ShouldSkip(Pawn pawn, bool forced = false)
        {
            if (StatDefOf.ResearchSpeed.Worker.IsDisabledFor(pawn)) return true;
            foreach (Thing t in pawn.Map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial))
                if (StudyOf(t) != null) return false;
            return true;
        }

        public override bool HasJobOnThing(Pawn pawn, Thing t, bool forced = false)
        {
            CompMachineStudy c = StudyOf(t);
            if (c == null || !t.Spawned) return false;
            if (t.Faction != null && t.Faction != pawn.Faction) return false;
            if (t.IsBurning()) return false;
            AcceptanceReport r = c.CanInteract(pawn);
            if (!r.Accepted)
            {
                if (!r.Reason.NullOrEmpty()) JobFailReason.Is(r.Reason);
                return false;
            }
            return pawn.CanReserve(t, 1, -1, null, forced);
        }

        public override Job JobOnThing(Pawn pawn, Thing t, bool forced = false)
        {
            if (!HasJobOnThing(pawn, t, forced)) return null;
            return RM_StudyDefs.Study != null ? JobMaker.MakeJob(RM_StudyDefs.Study, t)
                : JobMaker.MakeJob(JobDefOf.AnalyzeItem, t, LocalTargetInfo.Invalid, IntVec3.Invalid);
        }
    }

    public static class RM_StudyDefs
    {
        private static JobDef study;

        public static JobDef Study => study ?? (study = DefDatabase<JobDef>.GetNamedSilentFail("RM_WM_StudyMachine"));
    }

    /// <summary>Study where the machine stands. Built like the base game's bench research (JobDriver_Research): the work is kept on the
    /// machine as it is done and the job ends every 4,000 ticks, so a researcher eats and sleeps and then goes on. The base game's
    /// AnalyzeItem is one wait of the whole session, which no hunger breaks.</summary>
    public class JobDriver_StudyMachine : JobDriver
    {
        private CompMachineStudy Comp => job.GetTarget(TargetIndex.A).Thing?.TryGetComp<CompMachineStudy>();

        public override bool TryMakePreToilReservations(bool errorOnFailed) => pawn.Reserve(job.targetA, job, 1, -1, null, errorOnFailed);

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDespawnedNullOrForbidden(TargetIndex.A);
            this.FailOnBurningImmobile(TargetIndex.A);
            this.FailOn(() => Comp == null || Comp.Complete || Comp.Cooling || !Comp.LineOn);
            yield return Toils_Goto.GotoThing(TargetIndex.A, PathEndMode.ClosestTouch);
            Toil study = ToilMaker.MakeToil("StudyMachine");
            study.tickIntervalAction = delegate(int delta)
            {
                Pawn actor = study.actor;
                actor.rotationTracker.FaceTarget(job.GetTarget(TargetIndex.A));
                actor.skills?.Learn(SkillDefOf.Intellectual, 0.1f * delta);
                if (Comp.StudyFor(actor, actor.GetStatValue(StatDefOf.ResearchSpeed) * delta)) actor.jobs.curDriver.ReadyForNextToil();
            };
            study.FailOnCannotTouch(TargetIndex.A, PathEndMode.ClosestTouch);
            study.WithProgressBar(TargetIndex.A, () => Comp == null ? 0f : Comp.sessionWork / Comp.SessionTotal);
            study.defaultCompleteMode = ToilCompleteMode.Delay;
            study.defaultDuration = 4000;
            study.activeSkill = () => SkillDefOf.Intellectual;
            study.handlingFacing = true;
            yield return study;
        }
    }
}
