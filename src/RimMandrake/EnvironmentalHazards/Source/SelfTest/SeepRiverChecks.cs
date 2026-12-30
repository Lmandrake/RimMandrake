// Family "seep": which rivers of the planet are seeps (../RM_AxisKernel.cs, RiverIsSeep), and what their water shows (WaterSalinity).
// The user, 2026-12-30, of the two Ashfall rivers: "These rivers were meant to be brackish already, the seeping remnants of ancient
// waters oozing out of the ground back into the sea".
using System;
using System.Collections.Generic;

namespace RimMandrake.EnvironmentalHazards.SelfTest
{
    internal static class SeepRiverChecks
    {
        public static int Cases;

        public static bool Run(string only)
        {
            if (only != null && only != "seep") return true;
            bool ok = true;
            void Say(string what, bool want, bool got)
            {
                Cases++;
                if (want == got) return;
                Console.WriteLine("FAIL seep: " + what + ": " + got + ", want " + want);
                ok = false;
            }
            bool Seep(int at, Dictionary<int, int[]> up, Dictionary<int, float> high, params int[] sea) =>
                RM_AxisKernel.RiverIsSeep(at, t => up.TryGetValue(t, out int[] u) ? u : new int[0], t => Array.IndexOf(sea, t) >= 0, t => high[t], 600f);

            var high = new Dictionary<int, float> { { 1, 500f }, { 2, 80f }, { 3, 2150f }, { 4, 700f }, { 5, -350f }, { 6, 10f } };
            Say("a river that begins at 500 m", true, Seep(2, new Dictionary<int, int[]> { { 2, new[] { 1 } } }, high));
            Say("its own spring", true, Seep(1, new Dictionary<int, int[]>(), high));
            Say("a river from a mountain", false, Seep(2, new Dictionary<int, int[]> { { 2, new[] { 4 } }, { 4, new[] { 3 } } }, high));
            Say("one of its two arms comes from a mountain", false, Seep(6, new Dictionary<int, int[]> { { 6, new[] { 1, 3 } } }, high));
            Say("it comes over high ground from a low spring", true, Seep(2, new Dictionary<int, int[]> { { 2, new[] { 4 } }, { 4, new[] { 1 } } }, high));
            Say("it runs out of a sea", false, Seep(2, new Dictionary<int, int[]> { { 2, new[] { 5 } } }, high, 5));
            Say("two tiles that name each other end the walk", true, Seep(1, new Dictionary<int, int[]> { { 1, new[] { 2 } }, { 2, new[] { 1 } } }, high));
            Say("the fresh end of a seep shows brackish water", true, RM_AxisKernel.WaterSalinity(0.05f, 0.35f) == 0.35f);
            Say("the salt end stays brine", true, RM_AxisKernel.WaterSalinity(0.9f, 0.35f) == 0.9f);
            Say("another river is untouched", true, RM_AxisKernel.WaterSalinity(0.05f, 0f) == 0.05f);
            Console.WriteLine("  seep: " + Cases + " cases " + (ok ? "ok" : "FAIL"));
            return ok;
        }
    }
}
