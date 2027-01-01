// 0.2.8 (review 006 WM6-5 to WM6-8): what a machine keeps when it changes. A repair swaps the def, so the new thing starts blank:
// here the jobs with their load, the overclock, an autofarmer's field, the power switch and the Study order cross to it. The same
// file keeps standing jobs and researched projects in step when a slider of Mod Settings moves, in the running game or at the
// main menu (the save remembers the numbers it was last played with). 0.2.9 (review 007's leads): also in a caravan or a pod; a project
// of a line switched off at the main menu stops at the load; a water module keeps its begun batch.
using System;
using System.Collections.Generic;
using HarmonyLib;
using PipeSystem;
using RimWorld;
using UnityEngine;
using Verse;
using VanillaFurnitureExpandedFactory;

namespace RimMandrake.WreckedMachines
{
    /// <summary>One swap: Take from the old machine while it stands, Give to the new one before it spawns, Settle after.</summary>
    public class RM_CarryOver
    {
        private static readonly string[] FarmerFields =
            { "zoneLength", "autoHarvest", "autoSow", "autocycle", "plantDefToGrow", "state", "currentOffset", "lastProcessedRow", "autocycleCheckTimer" };

        private ProcessStack stack;
        private CompAdvancedResourceProcessor oldProcessor;
        private readonly Dictionary<string, object> farm = new Dictionary<string, object>();
        private static readonly string[] ConverterFields =
            { "accrued", "totalIn", "totalOut", "pendingThing", "pendingCount", "owedResidueLitres", "lastInput" };
        private readonly Dictionary<string, object> water = new Dictionary<string, object>();
        private bool? switchOn, wantOn;
        private bool studyOn;
        private float oldRatio = 1f;

        public static RM_CarryOver Take(ThingWithComps old, ThingDef next)
        {
            var c = new RM_CarryOver { oldRatio = RM_ProcessLists.RatioOf(old.def) };
            c.studyOn = old.GetComp<CompMachineStudy>()?.studyOn ?? false;
            CompFlickable flick = old.GetComp<CompFlickable>();
            if (flick != null)
            {
                c.switchOn = flick.SwitchIsOn;
                c.wantOn = (bool)AccessTools.Field(typeof(CompFlickable), "wantSwitchOn").GetValue(flick);
            }
            if (old is Building_Autofarmer)
                foreach (string f in FarmerFields)
                    c.farm[f] = AccessTools.Field(typeof(Building_Autofarmer), f)?.GetValue(old);
            ThingComp conv = ConverterOf(old);
            if (conv != null)
            {
                foreach (string f in ConverterFields) c.water[f] = AccessTools.Field(conv.GetType(), f)?.GetValue(conv);
                AccessTools.Field(conv.GetType(), "pendingCount")?.SetValue(conv, 0);     // it crosses, so the old one drops nothing
            }
            CompProperties_AdvancedResourceProcessor to = next.GetCompProperties<CompProperties_AdvancedResourceProcessor>();
            CompAdvancedResourceProcessor p = old.GetComp<CompAdvancedResourceProcessor>();
            if (p != null && to != null)
            {
                // A job the next level cannot do gives its load back beside the machine, while there is still a map to drop it on.
                foreach (Process job in new List<Process>(p.ProcessStack.Processes))
                    if (to.processes == null || !to.processes.Contains(job.Def))
                    {
                        job.ResetProcess(finished: false);
                        p.ProcessStack.Processes.Remove(job);
                    }
                foreach (Process job in p.ProcessStack.Processes)
                {
                    job.Notify_StopWorkingSound();
                    job.Notify_StopEffecter();
                }
                c.oldProcessor = p;
                c.stack = p.ProcessStack;
                RM_Jobs.StackOf(p) = new ProcessStack(old);     // so the despawn empties nothing
            }
            return c;
        }

        /// <summary>FlowWorks' converter, read by name: this mod runs without FlowWorks.</summary>
        private static ThingComp ConverterOf(ThingWithComps t)
        {
            foreach (ThingComp comp in t.AllComps)
                if (comp.GetType().Name == "CompLiquidConverter") return comp;
            return null;
        }

        /// <summary>Before the spawn: the new comps set themselves up from what they hold, as after a load.</summary>
        public void Give(Thing t)
        {
            if (!(t is ThingWithComps now)) return;
            CompFlickable flick = now.GetComp<CompFlickable>();
            if (flick != null && switchOn.HasValue)
            {
                AccessTools.Field(typeof(CompFlickable), "switchOnInt").SetValue(flick, switchOn.Value);
                AccessTools.Field(typeof(CompFlickable), "wantSwitchOn").SetValue(flick, wantOn.Value);
            }
            CompMachineStudy study = now.GetComp<CompMachineStudy>();
            if (study != null) study.studyOn = studyOn;
            if (now is Building_Autofarmer && farm.Count > 0)
            {
                foreach (KeyValuePair<string, object> kv in farm)
                    if (kv.Value != null) AccessTools.Field(typeof(Building_Autofarmer), kv.Key)?.SetValue(now, kv.Value);
                // its harvest was put down beside the old one, so there is nothing left to unload
                if (farm["state"] is Building_Autofarmer.AutofarmerState s && s == Building_Autofarmer.AutofarmerState.Offloading)
                    AccessTools.Field(typeof(Building_Autofarmer), "state").SetValue(now, Building_Autofarmer.AutofarmerState.Idle);
            }
            ThingComp conv = water.Count > 0 ? ConverterOf(now) : null;
            if (conv != null)
                foreach (KeyValuePair<string, object> kv in water)
                    if (kv.Value != null) AccessTools.Field(conv.GetType(), kv.Key)?.SetValue(conv, kv.Value);
            CompAdvancedResourceProcessor p = now.GetComp<CompAdvancedResourceProcessor>();
            if (p == null || stack == null) return;
            p.overclockMultiplier = oldProcessor.overclockMultiplier;
            p.cachedIngredients = oldProcessor.cachedIngredients;
            foreach (string f in new[] { "outputOnGround", "wasteProduced" })
            {
                var field = AccessTools.Field(typeof(CompAdvancedResourceProcessor), f);
                field?.SetValue(p, field.GetValue(oldProcessor));
            }
            RM_Jobs.OwnerOf(stack) = now;
            foreach (Process job in stack.Processes)
            {
                RM_Jobs.ParentOf(job) = now;
                AccessTools.Field(typeof(Process), "effecter")?.SetValue(job, null);     // stopped, never cleared by the framework: it would not start again
                RM_Jobs.Scale(job, oldRatio / RM_ProcessLists.RatioOf(now.def));
            }
            RM_Jobs.StackOf(p) = stack;
        }

        public void Settle(Thing t)
        {
            if (!t.Spawned) return;
            if (switchOn.HasValue && switchOn != wantOn && t.TryGetComp<CompFlickable>() != null) FlickUtility.UpdateFlickDesignation(t);
            CompAdvancedResourceProcessor p = t.TryGetComp<CompAdvancedResourceProcessor>();
            if (p != null && stack != null && stack.Processes.Any(j => j.PickUpReady))
                CachedAdvancedProcessorsManager.GetFor(t.Map).PickupReady(p);
        }
    }

    /// <summary>The factory jobs of the framework, and the private fields of theirs that this mod must reach.</summary>
    public static class RM_Jobs
    {
        public static readonly AccessTools.FieldRef<CompAdvancedResourceProcessor, ProcessStack> StackOf =
            AccessTools.FieldRefAccess<CompAdvancedResourceProcessor, ProcessStack>("processStack");
        public static readonly AccessTools.FieldRef<ProcessStack, ThingWithComps> OwnerOf =
            AccessTools.FieldRefAccess<ProcessStack, ThingWithComps>("parent");
        public static readonly AccessTools.FieldRef<Process, ThingWithComps> ParentOf =
            AccessTools.FieldRefAccess<Process, ThingWithComps>("parent");

        /// <summary>The job takes `factor` times as long from now on; the share already done stays.</summary>
        public static void Scale(Process job, float factor)
        {
            if (factor <= 0f || Mathf.Approximately(factor, 1f)) return;
            bool fresh = job.tickLeft == job.ticksOrQualityTicks;       // the framework reads "equal" as "not begun"
            job.ticksOrQualityTicks = Mathf.Max(1, Mathf.RoundToInt(job.ticksOrQualityTicks * factor));
            if (fresh) job.tickLeft = job.ticksOrQualityTicks;
            else if (job.tickLeft > 0)
            {
                // Rounding the first tick of work away would make PipeSystem treat the load as unstarted.
                job.ticksOrQualityTicks = Mathf.Max(2, job.ticksOrQualityTicks);
                job.tickLeft = Mathf.Clamp(Mathf.RoundToInt(job.tickLeft * factor), 1, job.ticksOrQualityTicks - 1);
            }
        }

        /// <summary>Every job of the machines of one level: standing, packed, carried, in a caravan or in a pod.</summary>
        public static void ScaleLevel(int level, float factor)
        {
            var defs = new HashSet<ThingDef>();
            foreach (RM_MachineLineDef line in RM_MachineLines.All)
            {
                ThingDef d = RM_MachineLines.DefAt(line, level);
                if (d != null && d.HasComp(typeof(CompAdvancedResourceProcessor))) defs.Add(d);
            }
            var found = new HashSet<Thing>();
            foreach (Map map in Find.Maps)
                foreach (ThingDef d in defs) found.UnionWith(map.listerThings.ThingsOfDef(d));
            // a packed machine is held by its bundle, wherever in the world the bundle is
            foreach (Thing t in HeldThings())
                if (defs.Contains(t.def)) found.Add(t);
            foreach (Thing t in found) ScaleAll(t, factor);
        }

        internal static IEnumerable<Thing> HeldThings()
        {
            // World.GetChildHolders visits world objects. Each loaded map has its own holder tree.
            foreach (Map map in Find.Maps)
                foreach (Thing t in ThingOwnerUtility.GetAllThingsRecursively(map)) yield return t;
            foreach (Thing t in ThingOwnerUtility.GetAllThingsRecursively(Find.World)) yield return t;
        }

        private static void ScaleAll(Thing t, float factor)
        {
            CompAdvancedResourceProcessor p = t.TryGetComp<CompAdvancedResourceProcessor>();
            if (p == null) return;
            foreach (Process job in p.ProcessStack.Processes) Scale(job, factor);
        }
    }

    /// <summary>The framework restarts a broken-off job (its machine taken up, its load spoiled) at the original machine's length, so a
    /// Kludged one would show most of the work done at once. It starts at its own length.</summary>
    [HarmonyPatch(typeof(Process), nameof(Process.ResetProcess))]
    [RimMandrake.Shared.PatchFeature("A broken-off job of a Kludged or Refurbished machine starts again at that machine's own speed")]
    public static class Patch_ResetAtOwnSpeed
    {
        public static void Postfix(Process __instance, bool finished)
        {
            ThingWithComps parent = RM_Jobs.ParentOf(__instance);
            if (!finished && parent != null && RM_ProcessLists.RatioOf(parent.def) != 1f) __instance.tickLeft = __instance.ticksOrQualityTicks;
        }
    }

    /// <summary>The slider numbers this save was last played with. When they differ from the settings (settings just closed, or
    /// changed at the main menu), the standing jobs and the researched projects are brought in step.</summary>
    public class RM_WreckedMachinesGame : GameComponent
    {
        private static readonly AccessTools.FieldRef<ResearchManager, Dictionary<ResearchProjectDef, float>> ProgressOf =
            AccessTools.FieldRefAccess<ResearchManager, Dictionary<ResearchProjectDef, float>>("progress");

        private float research, kludged, refurbished;       // 0: a save from before 0.2.8, taken to be in step

        public RM_WreckedMachinesGame(Game game) { }

        public override void ExposeData()
        {
            Scribe_Values.Look(ref research, "rmResearchFactor", 0f);
            Scribe_Values.Look(ref kludged, "rmKludgedRatio", 0f);
            Scribe_Values.Look(ref refurbished, "rmRefurbishedRatio", 0f);
        }

        public override void FinalizeInit()
        {
            Sync();
            StopOffProject();
        }

        /// <summary>Settings closed: the game under way, if any, follows.</summary>
        public static void SettingsClosed()
        {
            if (Current.ProgramState != ProgramState.Playing || Current.Game == null) return;
            Current.Game.GetComponent<RM_WreckedMachinesGame>()?.Sync();
            StopOffProject();
        }

        /// <summary>The project under way belongs to a line that is switched off: nobody works on at it.</summary>
        private static void StopOffProject()
        {
            ResearchProjectDef now = Find.ResearchManager.GetProject();
            if (now != null && RM_MachineLines.ProjectOfOffLine(now)) Find.ResearchManager.StopProject(now);
        }

        private void Sync()
        {
            float r = WreckedMachinesSettings.researchCostFactor;
            if (research > 0f && !Mathf.Approximately(research, r)) RM_MachineLines.CarryProgress(ProgressOf(Find.ResearchManager), research);
            research = r;
            Step(ref kludged, RM_WreckedMachinesKernel.Kludged);
            Step(ref refurbished, RM_WreckedMachinesKernel.Refurbished);
        }

        private static void Step(ref float seen, int level)
        {
            float now = RM_WreckedMachinesKernel.RatioFor(level, WreckedMachinesSettings.Ladder);
            if (seen > 0f && now > 0f && !Mathf.Approximately(seen, now)) RM_Jobs.ScaleLevel(level, seen / now);
            seen = now;
        }
    }
}
