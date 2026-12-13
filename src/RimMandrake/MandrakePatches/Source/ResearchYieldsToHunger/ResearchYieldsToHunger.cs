using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using Verse;
using Verse.AI;

namespace RimMandrake.Patches
{
    // RIMMANDRAKE_HUNT_RR_ANALYSE_STARVING_BESIDE_FOOD. Research Reinvented (workshop 2868392160) gives its bench research
    // and analysis jobs one research toil whose complete mode is Never, with no expiry and no override check
    // (ResearchReinvented.dll 1.6: JobDriver_Analyse and JobDriver_ResearchRR, MakeNewToils): the colonist leaves it only
    // when the opportunity is full. Vanilla research ends every 4000 ticks, which is when hunger gets its turn, so with RR a
    // colonist starved at the bench beside 197 survival packs (WreckedMachines journey run 7, 2026-12-13; reproduced on the
    // save wm_whole_journey_start: food 0.08 to 0.00 inside RR_Analyse).
    // Fix: such a toil gets the check that vanilla's own long job (JobDriver_Reading) runs, every 600 ticks a job override
    // at minimum priority 9.1, which only an urgent need (food when hungry) reaches. The job then ends InterruptOptional; RR
    // keeps the opportunity's progress, so the colonist eats and the work giver hands the analysis back.
    // Research Reinvented absent: nothing is patched. A named driver gone: one warning, and that job stays as it ships.
    [StaticConstructorOnStartup]
    public static class ResearchYieldsToHungerStartup
    {
        static ResearchYieldsToHungerStartup() => ResearchYieldsToHunger.Install();
    }

    public static class ResearchYieldsToHunger
    {
        public const string AnalyseDriver = "PeteTimesSix.ResearchReinvented.Rimworld.JobDrivers.JobDriver_Analyse";
        public const string BenchDriver = "PeteTimesSix.ResearchReinvented.Rimworld.JobDrivers.JobDriver_ResearchRR";
        public const string ToilsMethod = "MakeNewToils";
        public const int CheckInterval = 600;           // JobDriver_Reading's cadence
        public const float UrgentPriority = 9.1f;       // JobDriver_Reading's floor: an urgent need, not other work
        public const string LogTag = "[RimMandrake Patches] research yields to hunger:";
        public const string HarmonyId = "mandrake.rm.patches.researchyieldstohunger";

        private static bool installed;
        private static int patchedDrivers, toilsGuarded, yields;

        public static string Status
        {
            get
            {
                if (patchedDrivers == 0)
                    return "Research Reinvented is not loaded: nothing to change.";
                if (!RM_PatchesSettings.researchYieldsToHunger)
                    return "Off: Research Reinvented's research and analysis run until done, as it ships.";
                return "This session: " + toilsGuarded + " research steps watched, " + yields + " left for an urgent need.";
            }
        }

        public static void Install()
        {
            if (installed)
                return;
            installed = true;
            var harmony = new Harmony(HarmonyId);
            Bind(harmony, AnalyseDriver);
            Bind(harmony, BenchDriver);
        }

        private static void Bind(Harmony harmony, string typeName)
        {
            Type type = AccessTools.TypeByName(typeName);
            if (type == null)
                return;
            MethodInfo target = AccessTools.Method(type, ToilsMethod);
            if (target == null)
            {
                Log.Warning(LogTag + " " + typeName + "." + ToilsMethod + " not found (the mod changed): that job runs as it ships.");
                return;
            }
            try
            {
                harmony.Patch(target, postfix: new HarmonyMethod(typeof(ResearchYieldsToHunger), nameof(Postfix_Toils)));
            }
            catch (Exception e)
            {
                Log.Warning(LogTag + " could not patch " + typeName + "." + ToilsMethod + ": " + e.Message + ". That job runs as it ships.");
                return;
            }
            patchedDrivers++;
            Log.Message(LogTag + " patched " + typeName + "." + ToilsMethod + ".");
        }

        // A pass-through postfix: the driver's own toils, in order; each toil that only its own end condition can end (the
        // research toil) also checks, every CheckInterval ticks, for an urgent need.
        public static IEnumerable<Toil> Postfix_Toils(IEnumerable<Toil> __result)
        {
            foreach (Toil toil in __result)
            {
                if (Guards(toil))
                {
                    Toil t = toil;
                    t.AddPreTickIntervalAction(delta => Check(t.actor, delta));
                    toilsGuarded++;
                }
                yield return toil;
            }
        }

        public static bool Guards(Toil toil) =>
            toil != null && toil.defaultCompleteMode == ToilCompleteMode.Never && toil.tickIntervalAction != null;

        private static void Check(Pawn pawn, int delta)
        {
            if (!RM_PatchesSettings.researchYieldsToHunger || pawn == null || !pawn.IsHashIntervalTick(CheckInterval, delta))
                return;
            Job before = pawn.CurJob;
            pawn.jobs.CheckForJobOverride(UrgentPriority);
            if (pawn.CurJob != before)
                yields++;
        }
    }
}
