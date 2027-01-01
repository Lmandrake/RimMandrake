// The process lists and the work speed of a level (DESIGN.md "What the game's files cannot give").
// Process lists: set at startup and whenever settings are applied, from the donor def as loaded, never from a copy. The factory
// mod adds the autoloom's, the machining bay's and the fish farm's processes in a prefix on DefGenerator.GenerateImpliedDefs_PreResolve
// (read from its 1.6 assembly), which runs before any static constructor, so Capture() sees the full donor lists.
// Work speed: PipeSystem's Process constructor divides a process's ticks by CompAdvancedResourceProcessor.GetNotInRoomRoleFactor
// (read from the live 1.6 PipeSystem.dll), so one postfix on it scales the process time of a Kludged or Refurbished machine.
// The same method also gates PipeSystem's "not in room role" inspect line, which dereferences def.building.workTableRoomRole.label
// without a null check; the postfix is suppressed while that line and the matching stat entry are built.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using PipeSystem;
using RimWorld;
using Verse;

namespace RimMandrake.WreckedMachines
{
    public static class RM_ProcessLists
    {
        private class Captured
        {
            public List<ProcessDef> donor = new List<ProcessDef>();
            public List<ProcessDef> kludgedAsLoaded = new List<ProcessDef>();
            public List<ProcessDef> refurbishedAsLoaded = new List<ProcessDef>();
        }

        private static readonly Dictionary<RM_MachineLineDef, Captured> captured = new Dictionary<RM_MachineLineDef, Captured>();

        /// <summary>Per thing id: the factor PipeSystem computed and the one our postfix returned, last time it ran.</summary>
        private static readonly Dictionary<int, KeyValuePair<float, float>> seen = new Dictionary<int, KeyValuePair<float, float>>();

        /// <summary>Above 0 while PipeSystem builds its "not in room role" inspect line or stat entry: the postfix then leaves the
        /// factor alone, so that line neither shows our ratio as a room penalty nor reaches the unguarded room-role label.</summary>
        public static int suppress;

        private static List<ProcessDef> ListOf(ThingDef d) => d?.GetCompProperties<CompProperties_AdvancedResourceProcessor>()?.processes;

        /// <summary>Reads each list as the game loaded it, once, before Apply changes any: the donor's, and our two levels' own (what
        /// the stamp wrote and what a neighbour patched on).</summary>
        public static void Capture()
        {
            captured.Clear();
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
            {
                List<ProcessDef> donor = ListOf(l.original);
                if (donor == null) continue;
                var c = new Captured { donor = donor.Where(p => p != null).Distinct().ToList() };
                List<ProcessDef> k = ListOf(l.kludged);
                if (k != null) c.kludgedAsLoaded = k.Where(p => p != null).Distinct().ToList();
                List<ProcessDef> r = ListOf(l.refurbished);
                if (r != null) c.refurbishedAsLoaded = r.Where(p => p != null).Distinct().ToList();
                // Armoury's startup switch only removes the donor recipe. Its XML also adds it directly
                // to both repair grades. Read the startup setting once, independent of constructor order.
                if (l.key == "alloyforge" && !DurasteelEnabled())
                    foreach (var list in new[] { c.donor, c.kludgedAsLoaded, c.refurbishedAsLoaded })
                        list.RemoveAll(p => p.defName == "RSW_AlloyDurasteel");
                captured[l] = c;
            }
        }

        private static bool DurasteelEnabled()
        {
            Type settings = GenTypes.GetTypeInAnyAssembly("RimMandrake.StarWars.Armoury.RSW_ArmourySettings");
            var toggle = settings?.GetField("durasteelAlloyEnabled", BindingFlags.Public | BindingFlags.Static);
            return !(toggle?.GetValue(null) is bool enabled) || enabled;
        }

        /// <summary>Sets both levels' lists by the kernel's two rules (RM_WreckedMachinesKernel.KludgedProcesses and
        /// RefurbishedProcesses, read offline by the fuzz family "process").</summary>
        public static void Apply()
        {
            foreach (KeyValuePair<RM_MachineLineDef, Captured> e in captured)
            {
                RM_MachineLineDef l = e.Key;
                Captured c = e.Value;

                List<ProcessDef> r = ListOf(l.refurbished);
                if (r != null) Set(r, RM_WreckedMachinesKernel.RefurbishedProcesses(c.donor, c.refurbishedAsLoaded));

                List<ProcessDef> k = ListOf(l.kludged);
                if (k != null)
                {
                    var jobs = RM_WreckedMachinesKernel.KludgedProcesses(c.donor, l.kludgedProcessDefs, l.kludgedProcessCount, c.kludgedAsLoaded);
                    // Without Odyssey or Classical and with durasteel off, the generic first-recipe
                    // fallback could promote plasteel to the first grade. These two require restoration.
                    if (l.key == "alloyforge")
                        jobs.RemoveAll(p => p.defName == "VFEFactory_AlloyPlasteel" || p.defName == "VFEFactory_AlloyGravlite");
                    Set(k, jobs);
                }
            }
        }

        // In place: a comp that already holds the list keeps seeing the live one.
        private static void Set(List<ProcessDef> list, IEnumerable<ProcessDef> want)
        {
            List<ProcessDef> w = want.Where(p => p != null).Distinct().ToList();
            list.Clear();
            list.AddRange(w);
        }

        /// <summary>The defNames of the live Kludged and Refurbished process lists of a line.</summary>
        public static void Row(RM_MachineLineDef line, out List<string> kludged, out List<string> refurbished)
        {
            kludged = (ListOf(line?.kludged) ?? new List<ProcessDef>()).Where(p => p != null).Select(p => p.defName).ToList();
            refurbished = (ListOf(line?.refurbished) ?? new List<ProcessDef>()).Where(p => p != null).Select(p => p.defName).ToList();
        }

        /// <summary>The ratio our postfix applies to this def now, or 1. The line's switch does not matter: off, a machine that already
        /// stands keeps its grade, and so its speed (review 001, WM-R8).</summary>
        public static float RatioOf(ThingDef def)
        {
            RM_MachineLineDef l = RM_MachineLines.LineOf(def, out int level);
            if (l == null) return 1f;
            if (level != RM_WreckedMachinesKernel.Kludged && level != RM_WreckedMachinesKernel.Refurbished) return 1f;
            return RM_WreckedMachinesKernel.RatioFor(level, WreckedMachinesSettings.Ladder);
        }

        /// <summary>The work speed applied to a machine against its Original: after over before, as last seen by the postfix;
        /// a machine it has not seen answers its level's ratio; anything not ours answers 1.</summary>
        public static float SpeedFactor(Thing t)
        {
            if (t == null) return 1f;
            if (seen.TryGetValue(t.thingIDNumber, out KeyValuePair<float, float> ba) && ba.Key > 0f && t.def != null
                && RM_MachineLines.LineOf(t.def, out _) != null)
                return ba.Value / ba.Key;
            return RatioOf(t.def);
        }

        public static void Record(Thing t, float before, float after)
        {
            if (t != null) seen[t.thingIDNumber] = new KeyValuePair<float, float>(before, after);
        }
    }

    [HarmonyLib.HarmonyPatch(typeof(CompAdvancedResourceProcessor), nameof(CompAdvancedResourceProcessor.GetNotInRoomRoleFactor))]
    [RimMandrake.Shared.PatchFeature("A Kludged or Refurbished factory machine works at its level's ratio of the original's speed")]
    public static class Patch_LevelWorkSpeed
    {
        public static void Postfix(ThingWithComps parent, ref float __result)
        {
            if (RM_ProcessLists.suppress > 0 || parent == null) return;
            float ratio = RM_ProcessLists.RatioOf(parent.def);
            float before = __result;
            if (ratio != 1f && ratio > 0f) __result = before * ratio;
            if (RM_MachineLines.LineOf(parent.def, out _) != null) RM_ProcessLists.Record(parent, before, __result);
        }
    }

    [HarmonyLib.HarmonyPatch(typeof(CompAdvancedResourceProcessor), nameof(CompAdvancedResourceProcessor.CompInspectStringExtra))]
    [RimMandrake.Shared.PatchFeature("A machine's work-speed ratio is not shown as a room penalty in its inspect text")]
    public static class Patch_InspectNoRoomPenalty
    {
        public static void Prefix() => RM_ProcessLists.suppress++;

        public static void Finalizer()
        {
            if (RM_ProcessLists.suppress > 0) RM_ProcessLists.suppress--;
        }
    }

    [HarmonyLib.HarmonyPatch]
    [RimMandrake.Shared.PatchFeature("A machine's work-speed ratio is not shown as a room penalty in its stats")]
    public static class Patch_StatsNoRoomPenalty
    {
        public static MethodBase TargetMethod() =>
            HarmonyLib.AccessTools.EnumeratorMoveNext(HarmonyLib.AccessTools.Method(typeof(CompAdvancedResourceProcessor),
                nameof(CompAdvancedResourceProcessor.SpecialDisplayStats)));

        public static void Prefix() => RM_ProcessLists.suppress++;

        public static void Finalizer()
        {
            if (RM_ProcessLists.suppress > 0) RM_ProcessLists.suppress--;
        }
    }
}

namespace RimMandrake.WreckedMachines
{
    [HarmonyPatch(typeof(VanillaFurnitureExpandedFactory.Building_Autofarmer), "Tick")]
    [RimMandrake.Shared.PatchFeature("A Kludged or Refurbished autofarmer sweeps its field at its level's ratio of the original's speed")]
    public static class Patch_AutofarmerSpeed
    {
        // Scale the two movement deltas before Tick reads the new head position to work a row or change direction.
        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            var code = instructions.ToList();
            var offset = AccessTools.Field(typeof(VanillaFurnitureExpandedFactory.Building_Autofarmer), "currentOffset");
            var scale = AccessTools.Method(typeof(Patch_AutofarmerSpeed), nameof(ScaleStep));
            int forward = 0, backward = 0;
            for (int i = code.Count - 2; i >= 0; i--)
            {
                var op = code[i];
                if (!code[i + 1].StoresField(offset)) continue;
                if (op.opcode == OpCodes.Add) forward++;
                else if (op.opcode == OpCodes.Sub) backward++;
                else continue;
                var loadMachine = new CodeInstruction(OpCodes.Ldarg_0);
                loadMachine.labels.AddRange(op.labels);
                op.labels.Clear();
                code.InsertRange(i, new[] { loadMachine, new CodeInstruction(OpCodes.Call, scale) });
            }
            if (forward != 1 || backward != 1)
                throw new InvalidOperationException("Autofarmer Tick must have one forward and one backward movement instruction.");
            return code;
        }

        private static float ScaleStep(float step, VanillaFurnitureExpandedFactory.Building_Autofarmer machine)
        {
            return RM_WreckedMachinesKernel.AutofarmerStep(step, RM_ProcessLists.RatioOf(machine.def));
        }
    }
}
