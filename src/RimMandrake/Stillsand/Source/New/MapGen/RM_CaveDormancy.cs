using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // STILLSAND_ONE_ISLAND_1, bar 9: "The cave is cool, dark and occupied ... Fails if: the cave is empty, or safe
    // before it is cleared."
    //
    // A cave tenant lies in den sleep (HediffDef RM_CaveDormant): no hunger (stage hungerRateFactor 0), and every
    // 120 ticks it is put back into a forced-sleep LayDown on the cell where it lies, so it never wanders, never
    // starves in a sealed cave and never walks out into the sun before the player comes. The cave mouth is also
    // sealed by a drift plug (RM_GenStep_PreciousCaveCarve.mouthPlug), so it could not leave if it woke.
    //
    // It wakes (the hediff goes) when:
    //   - it takes damage, or
    //   - a pawn that belongs to a faction (a colonist, a visitor, a raider) is within wakeRadius cells in line of sight.
    // When one wakes, every sleeping den-mate within wakeRadius*2 wakes with it. A guard (the den's predator) wakes
    // into a manhunter state: it defends the den. Harmless small life just wakes.
    // ════════════════════════════════════════════════════════════════════
    public class RM_HediffCompProperties_CaveDormant : HediffCompProperties
    {
        public float wakeRadius = 7f;
        public int checkInterval = 60;
        public int resleepInterval = 120;

        public RM_HediffCompProperties_CaveDormant()
        {
            compClass = typeof(RM_HediffComp_CaveDormant);
        }
    }

    public class RM_HediffComp_CaveDormant : HediffComp
    {
        public bool guard = true;
        private bool woken;

        public RM_HediffCompProperties_CaveDormant Props => (RM_HediffCompProperties_CaveDormant)props;

        public override bool CompShouldRemove => woken;

        public override void CompExposeData()
        {
            base.CompExposeData();
            Scribe_Values.Look(ref guard, "guard", true);
            Scribe_Values.Look(ref woken, "woken", false);
        }

        public override string CompLabelInBracketsExtra => guard ? "den" : null;

        public override void CompPostTick(ref float severityAdjustment)
        {
            base.CompPostTick(ref severityAdjustment);
            Pawn pawn = Pawn;
            if (woken || pawn == null || !pawn.Spawned || pawn.Dead)
            {
                return;
            }
            if (pawn.IsHashIntervalTick(Props.checkInterval) && SomeoneClose(pawn))
            {
                Wake(true);
                return;
            }
            if (pawn.IsHashIntervalTick(Props.resleepInterval))
            {
                KeepAsleep(pawn);
            }
        }

        public override void Notify_PawnPostApplyDamage(DamageInfo dinfo, float totalDamageDealt)
        {
            base.Notify_PawnPostApplyDamage(dinfo, totalDamageDealt);
            if (!woken)
            {
                Wake(true);
            }
        }

        private bool SomeoneClose(Pawn pawn)
        {
            float r = Props.wakeRadius;
            IReadOnlyList<Pawn> all = pawn.Map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < all.Count; i++)
            {
                Pawn p = all[i];
                if (p == pawn || p.Faction == null || p.Dead)
                {
                    continue;
                }
                if (p.Position.InHorDistOf(pawn.Position, r) && GenSight.LineOfSight(pawn.Position, p.Position, pawn.Map, true))
                {
                    return true;
                }
            }
            return false;
        }

        private static void KeepAsleep(Pawn pawn)
        {
            if (pawn.Downed || pawn.InMentalState || pawn.jobs == null)
            {
                return;
            }
            if (pawn.CurJobDef == JobDefOf.LayDown && pawn.CurJob != null && pawn.CurJob.forceSleep)
            {
                return;
            }
            Job job = JobMaker.MakeJob(JobDefOf.LayDown, pawn.Position);
            job.forceSleep = true;
            pawn.jobs.StartJob(job, JobCondition.InterruptForced, null, false, true);
        }

        /// <summary>Ends the den sleep (the hediff is removed by CompShouldRemove on the next health tick).</summary>
        public void Wake(bool spread)
        {
            if (woken)
            {
                return;
            }
            woken = true;
            Pawn pawn = Pawn;
            if (pawn == null || pawn.Dead)
            {
                return;
            }
            if (pawn.Spawned && pawn.jobs != null && pawn.CurJobDef == JobDefOf.LayDown)
            {
                pawn.jobs.EndCurrentJob(JobCondition.InterruptForced);
            }
            if (guard && pawn.Spawned && !pawn.Downed && pawn.mindState?.mentalStateHandler != null)
            {
                pawn.mindState.mentalStateHandler.TryStartMentalState(MentalStateDefOf.Manhunter,
                    "woke in its den", forced: true, forceWake: true);
            }
            if (spread && pawn.Spawned)
            {
                float r2 = Props.wakeRadius * 2f;
                IReadOnlyList<Pawn> all = pawn.Map.mapPawns.AllPawnsSpawned;
                List<RM_HediffComp_CaveDormant> mates = new List<RM_HediffComp_CaveDormant>();
                for (int i = 0; i < all.Count; i++)
                {
                    Pawn p = all[i];
                    if (p == pawn || p.Dead || !p.Position.InHorDistOf(pawn.Position, r2))
                    {
                        continue;
                    }
                    RM_HediffComp_CaveDormant c = RM_CaveDormancy.CompOf(p);
                    if (c != null && !c.woken)
                    {
                        mates.Add(c);
                    }
                }
                foreach (RM_HediffComp_CaveDormant c in mates)
                {
                    c.Wake(false);
                }
            }
        }

        public bool Woken => woken;
    }

    public static class RM_CaveDormancy
    {
        public static void MakeDormant(Pawn pawn, HediffDef def, bool guard)
        {
            if (pawn?.health == null || def == null)
            {
                return;
            }
            Hediff h = pawn.health.AddHediff(def);
            HediffComp_CaveDormantSet(h, guard);
            if (pawn.needs?.food != null)
            {
                pawn.needs.food.CurLevelPercentage = 1f;
            }
        }

        private static void HediffComp_CaveDormantSet(Hediff h, bool guard)
        {
            if (h is HediffWithComps hw)
            {
                RM_HediffComp_CaveDormant c = hw.TryGetComp<RM_HediffComp_CaveDormant>();
                if (c != null)
                {
                    c.guard = guard;
                }
            }
        }

        public static RM_HediffComp_CaveDormant CompOf(Pawn p)
        {
            List<Hediff> hs = p?.health?.hediffSet?.hediffs;
            if (hs == null)
            {
                return null;
            }
            for (int i = 0; i < hs.Count; i++)
            {
                if (hs[i] is HediffWithComps hw)
                {
                    RM_HediffComp_CaveDormant c = hw.TryGetComp<RM_HediffComp_CaveDormant>();
                    if (c != null)
                    {
                        return c;
                    }
                }
            }
            return null;
        }

        /// <summary>For the probe: "asleep" (den sleep, lying), "dormant" (den sleep, not lying yet), "awake".</summary>
        public static string StateOf(Pawn p)
        {
            RM_HediffComp_CaveDormant c = CompOf(p);
            string s = c == null || c.Woken ? "awake" : (p.CurJobDef == JobDefOf.LayDown ? "asleep" : "dormant");
            if (p.InMentalState)
            {
                s += "+" + p.MentalStateDef.defName;
            }
            return s;
        }
    }
}
