using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.Patches
{
    // BEER_DIAGNOSE_NON_DRUG_3200_LOG_ERRORS / RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES: Cherry Picker
    // (Owlchemist.CherryPicker) cuts a drug by setting ingestible.drugCategory = None and stripping it from every
    // DrugPolicyDef, and a mod update can remove <ingestible> and CompProperties_Drug from a former drug
    // (RM_RimeNoduleEuphoric in 379b8cb7707), but neither can reach the DrugPolicy objects inside an existing save.
    // Vanilla's PostLoadInit prunes only a null drug and then calls InitializeIfNeeded(false), which sorts entries by
    // e.drug.GetCompProperties<CompProperties_Drug>().listOrder -- throwing a NullReferenceException before any
    // Postfix can run when CompProperties_Drug is gone, and leaving the entry behind so Pawn_DrugPolicyTracker logs
    // "AllowedToTakeScheduledEver on non-drug ..." or "... is not ingestible." every pawn think. Pruning in a Prefix
    // at PostLoadInit removes non-drug and comp-less entries before InitializeIfNeeded runs.
    [StaticConstructorOnStartup]
    public static class CutDrugPolicyGuardStartup
    {
        static CutDrugPolicyGuardStartup()
        {
            CutDrugPolicyGuard.Install();
        }
    }

    public static class CutDrugPolicyGuard
    {
        public const string TargetMethod = "ExposeData";
        public const string EntriesField = "entriesInt";
        public const string LogTag = "[RimMandrake Patches] cut drug in policy:";

        private static bool installed;
        public static int RemovedCount { get; private set; }

        public static string Status => !RM_PatchesSettings.cutDrugPolicyGuard
            ? "Cut-drug policy repair is off."
            : RemovedCount == 0
                ? "Cut-drug policy repair is on; no saved policy listed a cut drug."
                : "Cut-drug policy repair removed " + RemovedCount + " saved policy entries; see the log for which drugs.";

        public static void Install()
        {
            if (installed)
                return;
            installed = true;
            try
            {
                var target = AccessTools.Method(typeof(DrugPolicy), TargetMethod);
                if (target == null)
                {
                    Log.Warning("[RimMandrake Patches] DrugPolicy." + TargetMethod + " not found; cut-drug policy repair is inactive.");
                    return;
                }
                new Harmony("mandrake.rm.patches.cutdrugpolicy").Patch(target,
                    prefix: new HarmonyMethod(typeof(CutDrugPolicyGuard), nameof(Prefix)));
            }
            catch (Exception e)
            {
                Log.Warning("[RimMandrake Patches] cut-drug policy repair could not patch " + TargetMethod + ": " + e.Message);
            }
        }

        public static void Prefix(DrugPolicy __instance)
        {
            if (Scribe.mode != LoadSaveMode.PostLoadInit)
                return;
            if (!RM_PatchesSettings.cutDrugPolicyGuard)
                return;
            var entries = Traverse.Create(__instance).Field(EntriesField).GetValue<List<DrugPolicyEntry>>();
            if (entries == null)
                return;
            for (int i = entries.Count - 1; i >= 0; i--)
            {
                ThingDef drug = entries[i]?.drug;
                if (drug == null || (drug.IsDrug && drug.GetCompProperties<CompProperties_Drug>() != null))
                    continue;
                entries.RemoveAt(i);
                RemovedCount++;
                Log.Message(LogTag + " " + drug.defName + " is no longer a drug on this mod list; removed from saved policy '"
                    + __instance.label + "'.");
            }
        }
    }
}
