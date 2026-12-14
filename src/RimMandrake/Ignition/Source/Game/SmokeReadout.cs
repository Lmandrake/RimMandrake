// The hover word for smoke (his early look, 2026-12-04: "We likely want 'smokey' or some other identifier to appear when the
// cursor hovers over a smoke-filled area, to help the player know what that is too"). The bottom-left mouseover readout gains
// one line, just above vanilla's own gas lines, that names the Ignition smoke under the cursor (RM_SmokePaint.HoverWord:
// "Thin grass smoke", "Dense tar smoke", ...) from the one sample the paint reads. Off (smokeAndVentilationEnabled): no line.
// The line is inserted into MouseoverReadout.MouseoverReadoutOnGUI where vanilla tests its gas grid; when that place is not
// found (a game update), the readout stays vanilla and one warning is logged: the patch never breaks the readout or the load.
using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        /// <summary>The hover word of the smoke at a cell, or null where no smoke paints (RM_SmokePaint.HoverWord).</summary>
        public string SmokeWordAt(IntVec3 c)
        {
            if (!RM_IgnitionSettings.smokeAndVentilationEnabled || smokeHead == null || !c.InBounds(map)) return null;
            bool paints = SectionLayer_RMSmoke.CellPaint(this, c.x, c.z, out _, out _, out _, out _);
            int i = Idx(c);
            bool indoor = SpaceIdAt(c) != 0;
            return RM_SmokePaint.HoverWord(RM_SmokePaint.Shown(smokeHead[i], indoor ? 0.0 : smokeOverhead[i], smokeRoofLayer[i]),
                                         smokeMaterial[i], paints);
        }
    }

    [HarmonyPatch(typeof(MouseoverReadout), nameof(MouseoverReadout.MouseoverReadoutOnGUI))]
    public static class Patch_MouseoverReadout_SmokeWord
    {
        private static readonly Vector2 BotLeft = ReadBotLeft();

        private static Vector2 ReadBotLeft()
        {
            try
            {
                object v = AccessTools.Field(typeof(MouseoverReadout), "BotLeft")?.GetValue(null);
                if (v is Vector2 b) return b;
            }
            catch (Exception) { }
            return new Vector2(15f, 65f);   // vanilla 1.6's value
        }

        /// <summary>Insert `DrawSmokeWord(ref num)` just before vanilla's `if (Find.CurrentMap.gasGrid.AnyGasAt(intVec))`,
        /// num being the readout's running line offset (the float local vanilla passes by ref to DrawGas).</summary>
        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            var original = new List<CodeInstruction>(instructions);
            try
            {
                MethodInfo anyGas = AccessTools.Method(typeof(GasGrid), nameof(GasGrid.AnyGasAt), new[] { typeof(IntVec3) });
                MethodInfo currentMap = AccessTools.PropertyGetter(typeof(Find), nameof(Find.CurrentMap));
                int g = original.FindIndex(ci => ci.Calls(anyGas));
                int start = -1;
                for (int k = g - 1; g > 0 && k >= 0 && k >= g - 6; k--)
                    if (original[k].Calls(currentMap)) { start = k; break; }
                CodeInstruction numRef = null;
                MethodInfo drawGas = AccessTools.Method(typeof(MouseoverReadout), "DrawGas",
                    new[] { typeof(GasType), typeof(byte), typeof(float).MakeByRefType() });
                if (start >= 0 && drawGas != null && g + 1 < original.Count)
                {
                    CodeInstruction branch = original[g + 1];
                    if ((branch.opcode == OpCodes.Brfalse || branch.opcode == OpCodes.Brfalse_S)
                        && branch.operand is Label skipGas)
                    {
                        for (int k = g + 2; k < original.Count && !original[k].labels.Contains(skipGas); k++)
                        {
                            if (!original[k].Calls(drawGas)) continue;
                            // The offset is DrawGas's last argument, loaded immediately before the call.
                            CodeInstruction argument = original[k - 1];
                            if ((argument.opcode == OpCodes.Ldloca_S || argument.opcode == OpCodes.Ldloca)
                                && argument.operand is LocalBuilder lb && lb.LocalType == typeof(float))
                                numRef = new CodeInstruction(argument.opcode, argument.operand);
                            break;
                        }
                    }
                }
                if (numRef == null)
                {
                    Log.Warning("[Ignition] the smoke hover word found no place in the mouseover readout; the readout stays vanilla.");
                    return original;
                }
                var patched = new List<CodeInstruction>(original);
                numRef.labels.AddRange(patched[start].labels);
                var moved = new CodeInstruction(patched[start]);   // the same instruction, its labels now on numRef
                moved.labels.Clear();
                patched[start] = moved;
                patched.InsertRange(start, new[]
                {
                    numRef,
                    new CodeInstruction(OpCodes.Call, AccessTools.Method(typeof(Patch_MouseoverReadout_SmokeWord), nameof(DrawSmokeWord))),
                });
                return patched;
            }
            catch (Exception e)
            {
                Log.Warning("[Ignition] the smoke hover word was not added to the mouseover readout: " + e.Message);
                return original;
            }
        }

        /// <summary>One readout line naming the smoke under the cursor; moves the readout's next line up as vanilla does.</summary>
        public static void DrawSmokeWord(ref float num)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null) return;
                IntVec3 c = UI.MouseCell();
                if (!c.InBounds(map)) return;
                string word = RM_IgnitionMapComponent.OfFast(map)?.SmokeWordAt(c);
                if (word == null) return;
                Widgets.Label(new Rect(BotLeft.x, (float)UI.screenHeight - BotLeft.y - num, 999f, 999f), word);
                num += 19f;
            }
            catch (Exception) { }   // a readout line never breaks the GUI
        }
    }
}
