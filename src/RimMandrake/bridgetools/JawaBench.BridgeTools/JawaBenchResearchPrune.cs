// JawaBenchResearchPrune.cs - drop research entries whose ResearchProjectDef is not in the database (jawa/research_bulk
// mode=drop_missing), now and inside every later save of this game process.
//
// Why: a mod that cuts a project from the database (Cherry Picker cut Anomaly's AdvancedPsychicRituals) leaves it as a
// prerequisite of projects that stay. ResearchProjectDef.CanStartNow -> PrerequisitesCompleted -> IsFinished ->
// ResearchManager.GetProgress adds a missing knowledge key (0) for it, and Alert_NeedResearchProject /
// Alert_NeedAnomalyProject call AnyProjectIsAvailable every few frames, even paused. A save then holds the key, and every
// load logs "Could not load reference to ResearchProjectDef ..." and "Null key ... label=knowledge" (quiet range
// rehearsal 11, 2026-12-12). A drop made by one bridge call is undone before the next, so the drop also runs in a prefix
// on ResearchManager.ExposeData while saving. Read from decompiled 1.6 (ResearchManager.cs): fields progress, techprints,
// anomalyKnowledge (Dictionary<ResearchProjectDef,...>), currentProj, currentAnomalyKnowledgeProjects
// (List<KnowledgeCategoryProject>, .project).
// Only defs that the running game cannot load are dropped: a load of them would drop them with an error anyway.

using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using Verse;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchResearchPrune
    {
        internal const string HarmonyId = "mandrake.jawabench.researchprune";
        internal static bool ArmedAtSave;
        internal static string InstallError;
        internal static int SaveDrops;
        private static bool _installed;

        /// <summary>A def the running game cannot load by its name: null, or not the instance the database holds.</summary>
        internal static bool Missing(Def d) =>
            d == null || DefDatabase<ResearchProjectDef>.GetNamedSilentFail(d.defName) != d;

        /// <summary>Drop every research entry of a missing def. -> the defNames dropped (one per entry).</summary>
        internal static List<string> Prune(ResearchManager rm)
        {
            var dropped = new List<string>();
            if (rm == null) return dropped;
            foreach (var name in new[] { "progress", "techprints", "anomalyKnowledge" })
            {
                if (!(AccessTools.Field(typeof(ResearchManager), name)?.GetValue(rm) is IDictionary table)) continue;
                var gone = table.Keys.Cast<object>().Where(k => Missing(k as Def)).ToList();
                foreach (var k in gone) { table.Remove(k); dropped.Add(name + ":" + ((k as Def)?.defName ?? "null")); }
            }
            var cur = AccessTools.Field(typeof(ResearchManager), "currentProj");
            if (cur?.GetValue(rm) is ResearchProjectDef p && Missing(p)) { cur.SetValue(rm, null); dropped.Add("currentProj:" + p.defName); }
            if (AccessTools.Field(typeof(ResearchManager), "currentAnomalyKnowledgeProjects")?.GetValue(rm) is List<ResearchManager.KnowledgeCategoryProject> slots)
                foreach (var slot in slots)
                    if (slot?.project != null && Missing(slot.project)) { dropped.Add("currentKnowledgeProjects:" + slot.project.defName); slot.project = null; }
            return dropped;
        }

        /// <summary>Arm the prune inside every later save of this process. -> whether the save hook is on.</summary>
        internal static bool ArmAtSave()
        {
            if (!_installed)
            {
                try
                {
                    var m = AccessTools.Method(typeof(ResearchManager), nameof(ResearchManager.ExposeData));
                    if (m == null) { InstallError = "ResearchManager.ExposeData not found"; return false; }
                    new Harmony(HarmonyId).Patch(m, prefix: new HarmonyMethod(typeof(JawaBenchResearchPrune), nameof(ExposePrefix)));
                    _installed = true;
                }
                catch (Exception e) { InstallError = e.GetType().Name + ": " + e.Message; return false; }
            }
            ArmedAtSave = true;
            return true;
        }

        private static void ExposePrefix(ResearchManager __instance)
        {
            try
            {
                if (ArmedAtSave && Scribe.mode == LoadSaveMode.Saving) SaveDrops += Prune(__instance).Count;
            }
            catch { }   // a prefix in the save path never throws; the next load's error census sees what it missed
        }
    }
}
