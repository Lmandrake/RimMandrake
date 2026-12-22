// Breathing and eyes (bar breathing): one exposure decision per pawn per sample (RM_BreathingRule), shown as the vanilla
// health entries RM_SmokeInhalation and RM_EyeSting, one warning letter per episode, collapse and death by the hediff's own
// lethal severity, and an uncommanded pawn's own move out of harmful air. Off (breathingAndEyesEnabled): doses clear and
// the entries go; nothing warns.
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        public const int BreathStepTicks = 60;
        public const int AvoidSearchRadius = 18;

        private void TickBreathing(int t)
        {
            if (t % BreathStepTicks != 0) return;
            var pawns = map.mapPawns.AllPawnsSpawned;
            for (int k = pawns.Count - 1; k >= 0; k--)
            {
                Pawn p = pawns[k];
                p.TryGetComp<RM_CompBreathingWatch>()?.Sample(this, t);
                if (!p.Dead) p.TryGetComp<RM_CompHeatExposure>()?.Sample(this);
            }
        }

        /// <summary>The head-height harm of a cell (Ignition smoke plus harmful native gas), 0 off the map.</summary>
        public float HarmAt(IntVec3 c) => hazardHead != null && c.InBounds(map) ? hazardHead[Idx(c)] : 0f;

        /// <summary>The nearest safe black refuge in clean air (bar black) when there is one, else the nearest reachable
        /// standable cell with clean head-height air, or Invalid.</summary>
        public IntVec3 CleanAirNear(Pawn p)
        {
            if (p == null || p.Map != map) return IntVec3.Invalid;
            int n = GenRadial.NumCellsInRadius(AvoidSearchRadius);   // = RefugeSearchRadius
            var cells = new List<IntVec3>(n);
            for (int k = 1; k < n; k++) cells.Add(p.Position + GenRadial.RadialPattern[k]);
            int pick = RM_BlackSafetyKernel.SmokeRetreat(cells.Count, i => RefugeCellAt(cells[i]), RM_BreathingRule.CleanAir,
                S.MovingFireEnabled && blackSafeCells.Count > 0, i => p.CanReach(cells[i], PathEndMode.OnCell, Danger.Some),
                i => WalkedRouteAirSafe(p, cells[i]));
            return pick >= 0 ? cells[pick] : IntVec3.Invalid;
        }
    }

    /// <summary>Radiant heat from a hot wall's far face on a pawn, and the heat stress it builds (bar hot_wall).</summary>
    public partial class RM_CompHeatExposure
    {

        public void Sample(RM_IgnitionMapComponent m)
        {
            var p = parent as Pawn;
            if (p == null || !p.Spawned) return;
            radiant = Math.Min(1f, (RM_IgnitionSettings.hotWallsEnabled ? m.RadiantAt(p.Position) : 0f) + m.ViolentRadiantAt(p.Position));
            stress = (float)RM_HotWallRule.StressStep(stress, radiant, RM_IgnitionMapComponent.BreathStepTicks / 60.0);
            if (radiant > 0.3f && p.RaceProps.IsFlesh)
                HealthUtility.AdjustSeverity(p, HediffDefOf.Heatstroke, 0.004f * radiant);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref stress, "heatStress");
        }
    }

    public partial class RM_CompBreathingWatch
    {
        private double gasDose;
        private bool warned;
        private bool deathCounted;

        /// <summary>Count a lethal inhalation or native toxic gas health condition during an open episode.</summary>
        public void NoteDeath(RM_IgnitionMapComponent m, Hediff culprit, bool inToxGas)
        {
            if (deathCounted || m == null || !episodeOpen || dose <= 0f || culprit == null) return;
            bool smoke = culprit.def.defName == "RM_SmokeInhalation";
            // Native gas can kill through its exposure hediff or through toxic buildup while the pawn is in the gas.
            bool gas = gasDose > 0 && (culprit.def.defName == "ToxGasExposure" ||
                                       (inToxGas && culprit.def == HediffDefOf.ToxicBuildup));
            if (!smoke && !gas) return;
            deathCounted = true;
            if (gas) m.breathDeathsGas++; else m.breathDeathsSmoke++;
        }

        public void Sample(RM_IgnitionMapComponent m, int t)
        {
            var p = parent as Pawn;
            if (p == null || p.Dead || !p.Spawned) return;
            lungless = !p.RaceProps.IsFlesh;
            ReadGear(p);
            if (!RM_IgnitionSettings.breathingAndEyesEnabled)
            {
                dose = 0f; eyeIrritant = 0f; gasDose = 0; episodeOpen = false; warned = false; lastStage = 0; sightFactor = 1f;
                SetHediff(p, "RM_SmokeInhalation", 0f);
                SetHediff(p, "RM_EyeSting", 0f);
                return;
            }
            int i = m.Idx(p.Position);
            double smoke = m.smokeHead[i] * Math.Max(0f, RM_IgnitionSettings.smokeDangerScale);
            double gas = m.gasToxGas[i] * RM_IgnitionMapComponent.ToxGasHarm;
            var s = new BreathingState { Dose = dose, GasDose = gasDose, Eye = eyeIrritant, EpisodeOpen = episodeOpen, Warned = warned, Stage = lastStage };
            BreathingEvents ev = RM_BreathingRule.Step(ref s, smoke, gas, m.smokeHead[i], breathProtection,
                RM_BreathingRule.EyeProtection(eyeProtection, p.Awake()), lungless,
                RM_IgnitionMapComponent.BreathStepTicks / 60.0);
            dose = (float)s.Dose; gasDose = s.GasDose; eyeIrritant = (float)s.Eye; episodeOpen = s.EpisodeOpen; warned = s.Warned;
            lastStage = s.Stage;
            sightFactor = (float)RM_BreathingRule.SightFactor(s.Eye);
            if (ev.Recovered) warnedTick = -1;
            if (ev.Warn)
            {
                warnedTick = t;
                if (p.IsColonist || p.IsPrisonerOfColony || p.IsSlaveOfColony)
                {
                    LetterDef def = DefDatabase<LetterDef>.GetNamedSilentFail("RM_LetterBreathingDanger") ?? LetterDefOf.ThreatSmall;
                    Find.LetterStack.ReceiveLetter("Breathing danger: " + p.LabelShort,
                        p.LabelShort + " is breathing harmful smoke or gas and will collapse if it stays. Order a retreat to clean air now.",
                        def, new LookTargets(p));
                }
            }
            // a collapse is the pawn going down in an open episode: by Ignition's smoke harm, or by the native gas's own harm
            if ((ev.Collapsed || (episodeOpen && p.Downed)) && collapseTick < 0) collapseTick = t;
            if (ev.Died && !deathCounted)
            {
                deathCounted = true;
                if (ev.DiedOfGas) m.breathDeathsGas++; else m.breathDeathsSmoke++;
            }
            SetHediff(p, "RM_EyeSting", eyeIrritant);
            Hediff lung = SetHediff(p, "RM_SmokeInhalation", (float)Math.Min(1.0, RM_BreathingRule.HarmDose(s)));
            if (ev.Died && !p.Dead) p.Kill(null, lung);
            if (!p.Dead) MaybeAvoid(m, p, t, smoke + gas);
        }

        private void ReadGear(Pawn p)
        {
            float bp = 0f, ep = 0f;
            if (p.apparel != null)
            {
                foreach (Apparel a in p.apparel.WornApparel)
                {
                    var ext = a.def.GetModExtension<RM_SmokeProtectionExtension>();
                    if (ext != null) { bp = Math.Max(bp, ext.breathProtection); ep = Math.Max(ep, ext.eyeProtection); }
                    else if (a.def.apparel != null)
                    {
                        // the native eye read, apart from the lung read: a piece over the eyes (Eyes or FullHead) shades
                        // them, and a native seal keeps the irritant out of the eyes as out of the mouth
                        bool coversEyes = false;
                        foreach (BodyPartGroupDef g in a.def.apparel.bodyPartGroups)
                            coversEyes |= RM_BreathingRule.GroupHoldsEyes(g.defName);
                        ep = Math.Max(ep, (float)RM_BreathingRule.NativeGearEyeProtection(coversEyes, a.def.apparel.immuneToToxGasExposure));
                    }
                    // the native seal: gear immune to tox gas exposure (a gas mask) keeps gas and smoke out of the mouth
                    if (a.def.apparel != null && a.def.apparel.immuneToToxGasExposure) bp = Math.Max(bp, 0.95f);
                }
            }
            // a health condition that keeps the air out (another mod's declaration: a burrowed animal under its dome)
            if (p.health?.hediffSet != null)
                foreach (Hediff h in p.health.hediffSet.hediffs)
                {
                    var ext = h.def.GetModExtension<RM_SmokeProtectionExtension>();
                    if (ext != null) { bp = Math.Max(bp, ext.breathProtection); ep = Math.Max(ep, ext.eyeProtection); }
                }
            // a gene that keeps the air out (another mod's declaration: a people whose head is its mask)
            if (p.genes != null)
            {
                List<Gene> genes = p.genes.GenesListForReading;
                for (int gi = 0; gi < genes.Count; gi++)
                {
                    if (!genes[gi].Active) continue;
                    var ext = genes[gi].def.GetModExtension<RM_SmokeProtectionExtension>();
                    if (ext != null) { bp = Math.Max(bp, ext.breathProtection); ep = Math.Max(ep, ext.eyeProtection); }
                }
            }
            // the native read, for every pawn (an animal wears nothing): the pawn's toxic environment resistance stops the
            // lung dose, whether a gas mask, a gene, a race or a health condition gives it (a burrowed animal's dome)
            if (StatDefOf.ToxicEnvironmentResistance != null)
                bp = Math.Max(bp, Math.Min(0.95f, p.GetStatValue(StatDefOf.ToxicEnvironmentResistance)));
            breathProtection = bp;
            eyeProtection = ep;
        }

        private static Hediff SetHediff(Pawn p, string defName, float severity)
        {
            HediffDef def = DefDatabase<HediffDef>.GetNamedSilentFail(defName);
            if (def == null || p.health == null) return null;
            Hediff h = p.health.hediffSet.GetFirstHediffOfDef(def);
            if (severity < 0.01f)
            {
                if (h != null) p.health.RemoveHediff(h);
                return null;
            }
            if (h == null) { h = HediffMaker.MakeHediff(def, p); h.Severity = severity; p.health.AddHediff(h); }
            else h.Severity = severity;
            return h;
        }

        /// <summary>An uncommanded pawn's own AI leaves harmful air for the nearest clean, reachable cell.</summary>
        private void MaybeAvoid(RM_IgnitionMapComponent m, Pawn p, int t, double harm)
        {
            Job cur = p.CurJob;
            bool queued = false;
            foreach (QueuedJob q in p.jobs.jobQueue) if (q.job != null && q.job.playerForced) { queued = true; break; }
            bool leaving = cur != null && cur.def == JobDefOf.Goto && lastAvoidTick >= 0 && t - lastAvoidTick < 600;
            if (!RM_BreathingRule.ShouldAvoid(harm, lastStage, p.Drafted, p.Downed, p.RaceProps.Humanlike,
                cur != null && cur.playerForced, queued, leaving)) return;
            IntVec3 safe = m.CleanAirNear(p);
            if (!safe.IsValid) return;
            Job j = JobMaker.MakeJob(JobDefOf.Goto, safe);
            j.locomotionUrgency = LocomotionUrgency.Jog;
            p.jobs.StartJob(j, JobCondition.InterruptForced);
            lastAvoidTick = t;
        }
    }

    /// <summary>An idle wander never picks a cell of harmful air (RM_BreathingRule.WanderRefuses), as vanilla's wander
    /// refuses RotStink in its early tries: an uncommanded pawn that left a plume stays out of it (bar breathing).</summary>
    [HarmonyPatch(typeof(RCellFinder), "CanWanderToCell")]
    public static class Patch_RCellFinder_CanWanderToCell_Harm
    {
        public static void Postfix(IntVec3 c, Pawn pawn, int tryIndex, ref bool __result)
        {
            if (!__result || pawn == null || !RM_IgnitionSettings.breathingAndEyesEnabled) return;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(pawn.Map);
            if (m == null) return;
            if (RM_BreathingRule.WanderRefuses(m.HarmAt(c), pawn.Drafted, pawn.RaceProps.Humanlike, tryIndex)) __result = false;
        }
    }
}
