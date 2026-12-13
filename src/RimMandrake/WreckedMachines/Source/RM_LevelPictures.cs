// A level's own picture where the donor's class draws a fixed one (bar levels_told_apart).
// The factory mod's Building_Autofarmer.DrawAt (1.6 assembly, decompiled 2026-12-13) never draws def.graphic: it draws two static
// graphics, AutofarmerBaseGraphic (the striped bed) and AutofarmerMachineGraphic (the hopper and heads, moved along the field). Our
// Kludged autofarmer has that class, so it drew the donor's whole machine (LOOK-WreckedMachines-live_game-1-1d9f8b, rows_02_05).
// The patch draws the machine layer from the def's own graphic when that graphic is not the donor's picture. The Refurbished level
// and the Original draw the donor's picture, so they keep the donor's static graphic. The base layer stays the donor's.
// Offline test: selftest_wm_autofarmer_picture.py (Source/SelfTest/AutofarmerPictureFixture.cs).
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection.Emit;
using HarmonyLib;
using Verse;

namespace RimMandrake.WreckedMachines
{
    [HarmonyPatch(typeof(VanillaFurnitureExpandedFactory.Building_Autofarmer), "DrawAt")]
    [RimMandrake.Shared.PatchFeature("A Kludged autofarmer draws its own picture, not the donor's whole machine")]
    public static class Patch_AutofarmerLevelPicture
    {
        // Replace the one load of the static machine graphic by MachineGraphic(this).
        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            var code = instructions.ToList();
            var donor = AccessTools.Field(typeof(VanillaFurnitureExpandedFactory.Building_Autofarmer), "AutofarmerMachineGraphic");
            var pick = AccessTools.Method(typeof(Patch_AutofarmerLevelPicture), nameof(MachineGraphic));
            int found = 0;
            for (int i = 0; i < code.Count; i++)
            {
                if (code[i].opcode != OpCodes.Ldsfld || !Equals(code[i].operand, donor)) continue;
                var loadMachine = new CodeInstruction(OpCodes.Ldarg_0);
                loadMachine.labels.AddRange(code[i].labels);
                code[i] = new CodeInstruction(OpCodes.Call, pick);
                code.Insert(i, loadMachine);
                i++;
                found++;
            }
            if (found != 1)
                throw new InvalidOperationException("Autofarmer DrawAt must load AutofarmerMachineGraphic once; found " + found + ".");
            return code;
        }

        /// <summary>The machine layer to draw: the def's own graphic when it is not the donor's picture, else the donor's.</summary>
        private static Graphic MachineGraphic(VanillaFurnitureExpandedFactory.Building_Autofarmer machine)
        {
            Graphic donor = VanillaFurnitureExpandedFactory.Building_Autofarmer.AutofarmerMachineGraphic;
            Graphic own = machine?.def?.graphic;
            if (own == null || (donor != null && own.path == donor.path)) return donor;
            return own;
        }
    }
}
