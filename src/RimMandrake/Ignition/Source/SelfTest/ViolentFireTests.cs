using System;
using System.Collections.Generic;
using RimMandrake.Ignition;

// 0.1.5, the owner at the Explosive Knockback 0.4.4 walk (2026-12-21): a lit chemfuel trench "should be a VIOLENT fire,
// twisting and roiling and massively heating the area around", not "the same fire behavior as a pile of wood burning".
// The game side (Game/ViolentFire.cs) draws what RM_ViolentFireKernel.Tongues plans and feeds its heat to Ignition's own
// heat field and to the radiant heat on pawns (heatstroke above RM_ViolentFireKernel.HeatstrokeRadiant).
namespace RimMandrake.Ignition.SelfTest
{
    internal static class ViolentFireTests
    {
        public static void Run(TestRunner t)
        {
            t.RunCase("violent_fire/hotter_than_a_wood_fire", () =>
            {
                TestRunner.AssertTrue(RM_ViolentFireKernel.CellHeat(1.0) >= 2.0 * RM_ViolentFireKernel.WoodFireHeat,
                    $"a violent fuel cell is at least twice the heat Ignition reads for a full wood fire ({RM_ViolentFireKernel.CellHeat(1.0):F2} vs {RM_ViolentFireKernel.WoodFireHeat:F2})");
                TestRunner.AssertTrue(RM_ViolentFireKernel.CellHeat(0.0) == 0.0, "heat scale 0: no heat");
            });
            t.RunCase("violent_fire/radiant_heat_reaches_round_the_fire", () =>
            {
                // a 40-cell moat (8 x 5), a person 2 cells off its edge, 5 off, and past the reach
                var cells = new List<(int, int)>();
                for (int x = 0; x < 8; x++) for (int z = 0; z < 5; z++) cells.Add((x, z));
                double near = RM_ViolentFireKernel.RadiantAt(cells, 4, -2, 1.0);
                double mid = RM_ViolentFireKernel.RadiantAt(cells, 4, -5, 1.0);
                double far = RM_ViolentFireKernel.RadiantAt(cells, 4, -(int)Math.Ceiling(RM_ViolentFireKernel.ReachCells) - 1, 1.0);
                TestRunner.AssertTrue(near >= RM_ViolentFireKernel.HeatstrokeRadiant, $"2 cells off a burning moat: heatstroke heat ({near:F2}, needs {RM_ViolentFireKernel.HeatstrokeRadiant})");
                TestRunner.AssertTrue(mid > 0 && mid < near, $"5 cells off: still hot, less ({mid:F2})");
                TestRunner.AssertTrue(far == 0, $"past the reach: none ({far:F2})");
                TestRunner.AssertTrue(near <= 1.0, "the radiant read is capped at 1");
                double one = RM_ViolentFireKernel.RadiantAt(new List<(int, int)> { (0, 0) }, 0, -2, 1.0);
                TestRunner.AssertTrue(one < RM_ViolentFireKernel.HeatstrokeRadiant, $"one burning cell 2 cells off is warm, not heatstroke ({one:F2})");
                TestRunner.AssertTrue(RM_ViolentFireKernel.RadiantAt(cells, 4, -2, 0.0) == 0, "heat scale 0: no radiant heat");
                Console.WriteLine($"  violent_fire/radiant: moat 2 off {near:F2}, 5 off {mid:F2}, past reach {far:F2}, one cell 2 off {one:F2}");
            });
            t.RunCase("violent_fire/tongues_twist_and_rise", () =>
            {
                int left = 0, right = 0, glow = 0, roil = 0, n = 0;
                double worstUp = 1;
                for (int seed = 1; seed <= 400; seed++)
                    foreach (FlameTongue f in RM_ViolentFireKernel.Tongues(1.0, new Random(seed)))
                    {
                        n++;
                        double up = Math.Cos(f.AngleDeg * Math.PI / 180.0);
                        worstUp = Math.Min(worstUp, up);
                        if (f.AngleDeg < -5) left++;
                        if (f.AngleDeg > 5) right++;
                        if (f.Glow) glow++;
                        if (f.Roil) roil++;
                        TestRunner.AssertTrue(Math.Abs(f.OffsetX) <= 0.5 && Math.Abs(f.OffsetZ) <= 0.5, "a tongue starts inside its cell");
                    }
                TestRunner.AssertTrue(worstUp > 0.3, $"every tongue rises (worst upward part {worstUp:F2})");
                TestRunner.AssertTrue(left > n / 5 && right > n / 5, $"tongues lean both ways: the fire twists ({left} left, {right} right of {n})");
                TestRunner.AssertTrue(glow > 0 && roil > 0, $"heat glow pulses and dark smoke rolls ({glow} glows, {roil} rolls)");
                TestRunner.AssertTrue(RM_ViolentFireKernel.Tongues(0.0, new Random(1)).Count == 0, "violence 0: no tongues");
                Console.WriteLine($"  violent_fire/tongues: {n} tongues in 400 steps, {left} left / {right} right, {glow} glows, {roil} rolls");
            });
            t.RunCase("violent_fire/the_fire_the_fuel_lit_stays_violent", () =>
            {
                TestRunner.AssertTrue(RM_ViolentFireKernel.Soaked(1000, 1000), "the tick it burned: soaked");
                TestRunner.AssertTrue(RM_ViolentFireKernel.Soaked(1000, 1000 + RM_ViolentFireKernel.SoakTicks), "an hour on: still soaked");
                TestRunner.AssertTrue(!RM_ViolentFireKernel.Soaked(1000, 1001 + RM_ViolentFireKernel.SoakTicks), "past the hour: an ordinary fire again");
                TestRunner.AssertTrue(!RM_ViolentFireKernel.Soaked(-1, 5), "never soaked: ordinary");
            });
            t.RunCase("violent_fire/bounded_per_step", () =>
            {
                TestRunner.AssertTrue(RM_ViolentFireKernel.Stride(1000) * RM_ViolentFireKernel.MaxCellsPerStep >= 1000
                    && 1000 / RM_ViolentFireKernel.Stride(1000) <= RM_ViolentFireKernel.MaxCellsPerStep + 1, "a 1,000-cell blaze draws a bounded sample each step");
                TestRunner.AssertTrue(RM_ViolentFireKernel.Stride(10) == 1, "a small blaze draws every cell");
            });
        }
    }
}
