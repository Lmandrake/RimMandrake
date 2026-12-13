// Fuzz family "picture" (bar levels_told_apart): which picture an autofarmer of each level draws.
// The danger: the factory mod's Building_Autofarmer.DrawAt never draws def.graphic. It draws two static graphics,
// AutofarmerBaseGraphic (the striped bed) and AutofarmerMachineGraphic (the hopper and heads), so a Kludged autofarmer
// showed the donor's whole machine and its "plated over" text disagreed with the picture
// (LOOK-WreckedMachines-live_game-1-1d9f8b, capture rows_02_05, 2026-12-13).
// The fixture is a DrawAt with the donor's shape: it loads the base graphic, then the machine graphic it draws. The
// production transpiler on Building_Autofarmer.DrawAt is found by its [HarmonyPatch] and run over that IL.
// PASS reading: the Kludged machine draws its own Kludged graphic; a def whose own graphic is the donor's picture (the
// Refurbished level, the Original) and a def with no graphic draw the donor's static graphic; the base layer is untouched.
// FAIL reading: no patch on DrawAt, or the Kludged machine draws the donor's machine graphic.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using VanillaFurnitureExpandedFactory;
using Verse;

namespace RimMandrake.WreckedMachines.SelfTest
{
    internal static class AutofarmerPictureFixture
    {
        public static Graphic SeenBase;

        public static List<string> Picture()
        {
            var fails = new List<string>();
            MethodInfo transpiler = DrawTranspiler();
            WreckedFuzz.Cases++;
            if (transpiler == null)
            {
                fails.Add("no patch on Building_Autofarmer.DrawAt: the donor draws its static AutofarmerMachineGraphic, so a Kludged "
                          + "autofarmer shows the donor's whole machine, not its own Kludged picture");
                return fails;
            }

            var donorBase = new Graphic { path = "Things/Building/Factories/Autofarmer/AutofarmerBase" };
            var donor = new Graphic { path = "Things/Building/Factories/Autofarmer/Autofarmer" };
            Building_Autofarmer.AutofarmerBaseGraphic = donorBase;
            Building_Autofarmer.AutofarmerMachineGraphic = donor;
            Func<Building_Autofarmer, Graphic> draw;
            try { draw = PatchedDraw(transpiler); }
            catch (Exception ex)
            {
                fails.Add("the DrawAt transpiler refused the donor's shape: " + (ex.InnerException ?? ex).Message);
                return fails;
            }

            var kludged = new Graphic { path = "WreckedMachines/Factories/Autofarmer/Kludged/Autofarmer" };
            var refurbished = new Graphic { path = donor.path };
            var cases = new (string name, Building_Autofarmer machine, Graphic want)[]
            {
                ("a Kludged autofarmer", Machine(kludged), kludged),
                ("a Refurbished autofarmer (its own graphic is the donor's picture)", Machine(refurbished), donor),
                ("an autofarmer whose def has no graphic", Machine(null), donor),
                ("an autofarmer with no def", new Building_Autofarmer(), donor),
            };
            foreach (var c in cases)
            {
                WreckedFuzz.Cases++;
                SeenBase = null;
                Graphic got = draw(c.machine);
                if (!ReferenceEquals(got, c.want))
                    fails.Add($"{c.name} draws {got?.path ?? "nothing"}, want {c.want.path}");
                if (!ReferenceEquals(SeenBase, donorBase))
                    fails.Add($"{c.name}: the base layer drew {SeenBase?.path ?? "nothing"}, want the donor's {donorBase.path}");
            }
            return fails;
        }

        private static Building_Autofarmer Machine(Graphic own) => new Building_Autofarmer { def = new ThingDef { graphic = own } };

        /// <summary>The static Transpiler of the class whose [HarmonyPatch] names Building_Autofarmer.DrawAt, or null.</summary>
        private static MethodInfo DrawTranspiler()
        {
            foreach (Type t in typeof(AutofarmerPictureFixture).Assembly.GetTypes())
            {
                var at = t.GetCustomAttribute<HarmonyPatch>();
                if (at == null || at.type != typeof(Building_Autofarmer) || at.method != "DrawAt") continue;
                return t.GetMethod("Transpiler", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
            }
            return null;
        }

        /// <summary>The donor's DrawAt shape, reduced: draw the base graphic (recorded in SeenBase), then load the machine
        /// graphic and draw it (returned).</summary>
        private static Func<Building_Autofarmer, Graphic> PatchedDraw(MethodInfo transpiler)
        {
            Type type = typeof(Building_Autofarmer);
            var method = new DynamicMethod("FixtureDrawAt", typeof(Graphic), new[] { type }, type, true);
            ILGenerator il = method.GetILGenerator();
            Label start = il.DefineLabel();
            var first = new CodeInstruction(OpCodes.Ldsfld, AccessTools.Field(type, nameof(Building_Autofarmer.AutofarmerBaseGraphic)));
            first.labels.Add(start);
            var code = new List<CodeInstruction>
            {
                first,
                new(OpCodes.Stsfld, AccessTools.Field(typeof(AutofarmerPictureFixture), nameof(SeenBase))),
                new(OpCodes.Ldsfld, AccessTools.Field(type, nameof(Building_Autofarmer.AutofarmerMachineGraphic))),
                new(OpCodes.Ret),
            };
            var patched = (IEnumerable<CodeInstruction>)transpiler.Invoke(null, new object[] { code });
            foreach (CodeInstruction instruction in patched.ToList())
            {
                foreach (Label label in instruction.labels) il.MarkLabel(label);
                switch (instruction.operand)
                {
                    case null: il.Emit(instruction.opcode); break;
                    case FieldInfo field: il.Emit(instruction.opcode, field); break;
                    case MethodInfo call: il.Emit(instruction.opcode, call); break;
                    default: throw new InvalidOperationException("Unsupported fixture IL operand");
                }
            }
            return method.CreateDelegate<Func<Building_Autofarmer, Graphic>>();
        }
    }
}
