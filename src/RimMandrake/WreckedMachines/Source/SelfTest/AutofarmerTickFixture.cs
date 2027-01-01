// Execute the production transpiler on the donor's movement IL shape. The fake
// donor reads the stored offset immediately, as the game does for row work and turns.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using VanillaFurnitureExpandedFactory;

namespace RimMandrake.WreckedMachines.SelfTest
{
    internal static class AutofarmerTickFixture
    {
        public static void CheckFinalRow()
        {
            var tick = PatchedTick();
            var head = new Building_Autofarmer
            {
                def = new Verse.ThingDef(),
                currentOffset = 3f - 0.5f / 60f
            };
            for (int i = 0; i < 2; i++)
            {
                tick(head);
                if (head.returning || head.currentOffset >= 3f || head.finalRowWork != 0)
                    throw new Exception("the head reached, worked or turned at the final row before its scaled step crossed it");
            }

            tick(head);
            if (!head.returning || head.currentOffset < 3f || head.finalRowWork != 1)
                throw new Exception("the head did not work the final row and turn when its scaled step crossed it");

            tick(head);
            if (head.finalRowWork != 1)
                throw new Exception("the head worked the final row again on its return");
        }

        private static Action<Building_Autofarmer> PatchedTick()
        {
            Type type = typeof(Building_Autofarmer);
            var method = new DynamicMethod("FixtureTick", typeof(void), new[] { type }, type, true);
            ILGenerator il = method.GetILGenerator();
            Label backward = il.DefineLabel();
            FieldInfo offset = AccessTools.Field(type, nameof(Building_Autofarmer.currentOffset));
            var code = new List<CodeInstruction>
            {
                new(OpCodes.Ldarg_0),
                new(OpCodes.Ldfld, AccessTools.Field(type, nameof(Building_Autofarmer.returning))),
                new(OpCodes.Brtrue, backward)
            };

            void Move(OpCode op, Label? entry = null)
            {
                var load = new CodeInstruction(OpCodes.Ldarg_0);
                if (entry.HasValue) load.labels.Add(entry.Value);
                code.Add(load);
                code.Add(new(OpCodes.Dup));
                code.Add(new(OpCodes.Ldfld, offset));
                code.Add(new(OpCodes.Ldc_R4, 1f / 60f));
                code.Add(new(op));
                code.Add(new(OpCodes.Stfld, offset));
            }

            Move(OpCodes.Add);
            code.Add(new(OpCodes.Ldarg_0));
            code.Add(new(OpCodes.Call, AccessTools.Method(type, nameof(Building_Autofarmer.WorkAndTurn))));
            code.Add(new(OpCodes.Ret));
            Move(OpCodes.Sub, backward);
            code.Add(new(OpCodes.Ret));

            foreach (CodeInstruction instruction in Patch_AutofarmerSpeed.Transpiler(code))
            {
                foreach (Label label in instruction.labels) il.MarkLabel(label);
                switch (instruction.operand)
                {
                    case null: il.Emit(instruction.opcode); break;
                    case FieldInfo field: il.Emit(instruction.opcode, field); break;
                    case MethodInfo call: il.Emit(instruction.opcode, call); break;
                    case float value: il.Emit(instruction.opcode, value); break;
                    case Label target: il.Emit(instruction.opcode, target); break;
                    default: throw new InvalidOperationException("Unsupported fixture IL operand");
                }
            }
            return method.CreateDelegate<Action<Building_Autofarmer>>();
        }
    }
}

// Minimal test doubles for the types RM_ProcessLists.cs references.
namespace VanillaFurnitureExpandedFactory
{
    internal sealed class Building_Autofarmer : Verse.Thing
    {
        public static Verse.Graphic AutofarmerBaseGraphic;
        public static Verse.Graphic AutofarmerMachineGraphic;
        public float currentOffset;
        public bool returning;
        public int finalRowWork;
        public void WorkAndTurn()
        {
            if (currentOffset < 3f) return;
            finalRowWork++;
            returning = true;
        }
    }
}

namespace HarmonyLib
{
    internal sealed class HarmonyPatch : Attribute
    {
        public readonly Type type;
        public readonly string method;
        public HarmonyPatch() { }
        public HarmonyPatch(Type type, string method) { this.type = type; this.method = method; }
    }

    public sealed class CodeInstruction
    {
        public OpCode opcode;
        public object operand;
        public readonly List<Label> labels = new();
        public CodeInstruction(OpCode opcode, object operand = null)
        {
            this.opcode = opcode;
            this.operand = operand;
        }

        public bool StoresField(FieldInfo field) => opcode == OpCodes.Stfld && Equals(operand, field);
    }

    internal static class AccessTools
    {
        public static FieldInfo Field(Type type, string name) => type.GetField(name);
        public static MethodInfo Method(Type type, string name) =>
            type.GetMethod(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static);
        public static MethodBase EnumeratorMoveNext(MethodInfo method) => throw new NotSupportedException();
    }
}

namespace Verse
{
    public static class GenTypes { public static Type GetTypeInAnyAssembly(string name) => Type.GetType(name); }
    public class Graphic
    {
        public string path;
    }
    public class ThingDef
    {
        public Graphic graphic;
        internal object props;
        public T GetCompProperties<T>() where T : class => props as T;
    }
    public class Thing
    {
        public ThingDef def;
        public int thingIDNumber;
    }
    public class ThingWithComps : Thing { }
}

namespace RimWorld { }

namespace PipeSystem
{
    internal sealed class ProcessDef { public string defName; }
    internal sealed class CompProperties_AdvancedResourceProcessor { public List<ProcessDef> processes = new List<ProcessDef>(); }
    internal sealed class CompAdvancedResourceProcessor
    {
        public void GetNotInRoomRoleFactor() { }
        public void CompInspectStringExtra() { }
        public void SpecialDisplayStats() { }
    }
}

namespace RimMandrake.Shared
{
    internal sealed class PatchFeature : Attribute
    {
        public PatchFeature(string description) { }
    }
}

namespace RimMandrake.WreckedMachines
{
    public sealed class RM_MachineLineDef
    {
        public string key;
        public Verse.ThingDef original;
        public Verse.ThingDef kludged;
        public Verse.ThingDef refurbished;
        internal List<PipeSystem.ProcessDef> kludgedProcessDefs => null;
        public int kludgedProcessCount => 0;
    }

    internal static class RM_MachineLines
    {
        public static RM_MachineLineDef[] All = Array.Empty<RM_MachineLineDef>();
        public static RM_MachineLineDef LineOf(Verse.ThingDef def, out int level)
        {
            level = RM_WreckedMachinesKernel.Kludged;
            return new RM_MachineLineDef();
        }
        public static bool IsOn(RM_MachineLineDef line) => true;
    }

    internal static class WreckedMachinesSettings
    {
        public static RM_WreckedMachinesKernel.Ladder Ladder => RM_WreckedMachinesKernel.Normalize(0.001f, 0.2f, 0.75f);
    }
}
