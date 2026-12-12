using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;

namespace RimMandrake.LeaningScrub
{
    // Other mods can declare a biological disease without coupling to a particular defName.
    public class RM_SweetlineDiseaseExtension : DefModExtension
    {
        public string family = "infectious";
        public bool excluded;
    }

    public static class RM_SweetlineHealing
    {
        // Names read from Core Hediffs_Local_Infections.xml and Hediffs_Local_Misc.xml.
        // Immunizable covers loaded DLC/mod infections; opt-in covers non-immunity parasites.
        private static readonly HashSet<string> parasites = new HashSet<string> { "GutWorms", "MuscleParasites" };
        private static readonly HashSet<string> infections = new HashSet<string> { "LungRot", "Scaria", "ScariaInfection" };
        private static readonly HashSet<string> mechanical = new HashSet<string> { "FibrousMechanites", "SensoryMechanites" };
        public static bool On => RM_SweetlineScratching.On && RM_LeaningScrubSettings.sweetlineHealingEnabled;

        public static string Family(HediffDef def)
        {
            var extension = def.GetModExtension<RM_SweetlineDiseaseExtension>();
            if (extension != null) return extension.excluded ? null : extension.family;
            if (!def.isBad || mechanical.Contains(def.defName) || typeof(Hediff_Injury).IsAssignableFrom(def.hediffClass)
                || typeof(Hediff_MissingPart).IsAssignableFrom(def.hediffClass)) return null;
            if (parasites.Contains(def.defName)) return "parasite";
            if (infections.Contains(def.defName) || def.HasComp(typeof(HediffComp_Immunizable))) return "infectious";
            return null;
        }

        public static string Manifest()
        {
            return string.Join("\n", DefDatabase<HediffDef>.AllDefsListForReading
                .Where(d => Family(d) != null).OrderBy(d => d.defName)
                .Select(d => d.defName + "|" + Family(d) + "|severity_then_explicit_remove|" + d.minSeverity));
        }

        // Called only after the normal rub has completed and the coat was debited.
        internal static void CompletedRub(Pawn animal)
        {
            if (!On || animal == null || animal.Dead || !animal.RaceProps.Animal
                || RM_LeaningScrubSettings.sweetlineHealingRate <= 0f) return;
            int duration = (int)(Math.Max(0f, RM_LeaningScrubSettings.sweetlineHealingDays) * GenDate.TicksPerDay);
            if (duration == 0) return;
            HediffDef def = DefDatabase<HediffDef>.GetNamed("RM_SweetlineHealing");
            var existing = animal.health.hediffSet.GetFirstHediffOfDef(def) as RM_HediffSweetlineHealing;
            if (existing == null)
            {
                existing = (RM_HediffSweetlineHealing)HediffMaker.MakeHediff(def, animal);
                existing.Refresh(duration);
                animal.health.AddHediff(existing);
            }
            existing.Refresh(duration);
        }
    }

    public class RM_HediffSweetlineHealing : Hediff
    {
        private int remaining;
        private int pulseRemainder;
        public override bool ShouldRemove => remaining <= 0;
        public override string LabelInBrackets => remaining.ToStringTicksToPeriod();
        public void Refresh(int duration) => remaining = RM_HealingKernel.Refresh(remaining, duration);

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref remaining, "rmHealingRemaining");
            Scribe_Values.Look(ref pulseRemainder, "rmHealingPulseRemainder");
        }

        public override void TickInterval(int delta)
        {
            base.TickInterval(delta);
            int count = RM_HealingKernel.Advance(ref remaining, ref pulseRemainder, delta,
                RM_SweetlineHealing.On && !pawn.Dead, RM_LeaningScrubSettings.sweetlineHealingRate);
            if (count == 0) return;
            // Snapshot prevents RemoveHediff from invalidating iteration; never writes immunity or tending.
            foreach (Hediff disease in pawn.health.hediffSet.hediffs.ToArray())
            {
                if (disease == this || RM_SweetlineHealing.Family(disease.def) == null) continue;
                bool remove;
                float next = RM_HealingKernel.Reduce(disease.Severity,
                    count * RM_LeaningScrubSettings.sweetlineHealingRate, disease.def.minSeverity, true, out remove);
                if (remove) pawn.health.RemoveHediff(disease);
                else disease.Severity = next;
            }
        }
    }
}
