// Offline tests of the sky and heat-shimmer rules (bars red_sun: "A player sees the sky and light on water warm toward red
// as smoke thickens and clear as the pall disperses"; shimmer: "A player sees heat shimmer over a sunny hot surface and over
// a hot fire, stove or smelter indoors"). Game/HeatAshSky.cs feeds these kernels the map's smoke, sun and heat; each
// decision tested here is the shipped one.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class SkyTests
    {
        private const int W = 40, H = 40;

        private static double[] Pall(int cx, int cz, double amount, int r)
        {
            var col = new double[W * H];
            for (int z = cz - r; z <= cz + r; z++)
                for (int x = cx - r; x <= cx + r; x++)
                    if ((x - cx) * (x - cx) + (z - cz) * (z - cz) <= r * r) col[z * W + x] = amount;
            return col;
        }

        public static void Run(TestRunner t)
        {
            t.RunCase("sky/shimmer_from_a_hot_wall_face", () =>
            {
                // plan.md §Hot walls: "Show a local heat cue with the shimmer on"; §Heat shimmer: "A hot wall radiates from
                // its hot face". Weak heat shows nothing; a fierce wall shimmers; the switch and the strength apply.
                var on = new RM_IgnitionSettingsData();
                TestRunner.AssertNear(0.0, RM_ShimmerKernel.WallFace(0.0, on), 1e-12, "a cold wall: no shimmer");
                TestRunner.AssertNear(0.0, RM_ShimmerKernel.WallFace(RM_ShimmerKernel.WallCueHeat * 0.9, on), 1e-12, "weak heat: no cue");
                TestRunner.AssertTrue(RM_ShimmerKernel.WallFace(60.0, on) > 0.0, "a fierce wall's face shimmers");
                TestRunner.AssertTrue(RM_ShimmerKernel.WallFace(100.0, on) > RM_ShimmerKernel.WallFace(60.0, on), "hotter shimmers more");
                TestRunner.AssertTrue(RM_ShimmerKernel.WallFace(100.0, on) <= 1.0, "bounded");
                var off = new RM_IgnitionSettingsData { ShimmerEnabled = false };
                TestRunner.AssertNear(0.0, RM_ShimmerKernel.WallFace(100.0, off), 1e-12, "shimmer off: no cue");
                var half = new RM_IgnitionSettingsData { ShimmerStrength = 0.5f };
                TestRunner.AssertNear(0.5 * RM_ShimmerKernel.WallFace(100.0, on), RM_ShimmerKernel.WallFace(100.0, half), 1e-9, "the strength control scales it");
            });
            t.RunCase("sky/thickest_disc_can_have_clear_centre", () =>
            {
                var column = new double[24 * 24];
                column[8 * 24 + 2] = column[8 * 24 + 14] = 1.0;
                TestRunner.AssertNear(2.0 / 113, RM_SkyKernel.PallDensity(column, 24, 24), 1e-12, "disc includes both smoke columns");
            });
            t.RunCase("sky/density_grows_with_the_pall_and_falls_after", () =>
            {
                double clear = RM_SkyKernel.PallDensity(new double[W * H], W, H);
                double thin = RM_SkyKernel.PallDensity(Pall(20, 20, 0.05, 4), W, H);
                double thick = RM_SkyKernel.PallDensity(Pall(20, 20, 0.6, 6), W, H);
                double gone = RM_SkyKernel.PallDensity(Pall(20, 20, 0.01, 2), W, H);
                TestRunner.AssertEqual(0.0, clear, "clear air has no density");
                TestRunner.AssertTrue(clear < thin && thin < thick && gone < thick, $"density orders with the pall ({thin:G3}, {thick:G3}, {gone:G3})");
            });
            t.RunCase("sky/one_wisp_is_not_a_pall", () =>
            {
                var wisp = new double[W * H];
                wisp[20 * W + 20] = 0.6;
                double one = RM_SkyKernel.PallDensity(wisp, W, H);
                double pall = RM_SkyKernel.PallDensity(Pall(20, 20, 0.6, 6), W, H);
                TestRunner.AssertTrue(one < pall / 10.0, $"a single smoky cell barely reddens the sky ({one:G3} vs {pall:G3})");
            });
            t.RunCase("sky/redness_follows_density_and_clears", () =>
            {
                var s = new RM_IgnitionSettingsData();
                double r0 = RM_SkyKernel.Redness(0.0, s), r1 = RM_SkyKernel.Redness(0.1, s), r2 = RM_SkyKernel.Redness(0.6, s);
                TestRunner.AssertEqual(0.0, r0, "clear air is not red");
                TestRunner.AssertTrue(r0 < r1 && r1 < r2 && r2 <= 1.0, $"redness grows with density ({r1:G3}, {r2:G3})");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.Redness(0.6, new RM_IgnitionSettingsData { RedSunEnabled = false }), "red sun off: no tint");
            });
            t.RunCase("sky/tint_goes_amber_then_red_and_keeps_light", () =>
            {
                RM_SkyKernel.Tint(0.8, 0.85, 1.0, 0.0, out double r0, out double g0, out double b0);
                TestRunner.AssertTrue(r0 == 0.8 && g0 == 0.85 && b0 == 1.0, "no redness keeps the colour");
                RM_SkyKernel.Tint(0.8, 0.85, 1.0, 0.35, out double ra, out double ga, out double ba);
                RM_SkyKernel.Tint(0.8, 0.85, 1.0, 1.0, out double rr, out double gr, out double br);
                TestRunner.AssertTrue(ra > ga && ga > ba, $"part way it is amber ({ra:F2},{ga:F2},{ba:F2})");
                TestRunner.AssertTrue(rr > 2 * gr && rr > 2 * br, $"full is red ({rr:F2},{gr:F2},{br:F2})");
                TestRunner.AssertTrue(rr > 0.5, "the map stays readable: the light keeps its strength");
            });
            t.RunCase("sky/water_tint_only_where_the_sun_lights_water", () =>
            {
                TestRunner.AssertNear(0.5, RM_SkyKernel.WaterTint(0.5, true, 0.8), 1e-9, "sunlit water takes the sky's redness");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.WaterTint(0.5, true, 0.0), "shaded water keeps its colour");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.WaterTint(0.5, false, 0.8), "dry ground takes no water tint");
            });
            t.RunCase("sky/direct_sun_is_geometry", () =>
            {
                TestRunner.AssertNear(0.9, RM_SkyKernel.DirectSun(0.9, false, false), 1e-9, "open ground by day");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.DirectSun(0.9, true, false), "under a roof");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.DirectSun(0.9, false, true), "under a canopy's shade");
                TestRunner.AssertEqual(0.0, RM_SkyKernel.DirectSun(0.0, false, false), "at night");
            });
            t.RunCase("shimmer/hot_sources_waver_cold_ones_do_not", () =>
            {
                var s = new RM_IgnitionSettingsData();
                TestRunner.AssertTrue(RM_ShimmerKernel.At(1.0, true, 0.8, false, s) > 0, "a hot sunlit surface");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(1.0, true, 0.0, false, s), "a hot surface in shade");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(0.0, true, 0.8, false, s), "a cool sunlit surface");
                TestRunner.AssertTrue(RM_ShimmerKernel.At(0.4, false, 0.0, false, s) > 0, "a fire or a working stove, indoors");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(0.0, false, 0.0, false, s), "an idle stove");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(1.0, false, 0.8, true, s), "never over a pawn");
                TestRunner.AssertEqual(0.0, RM_ShimmerKernel.At(1.0, false, 0.8, false, new RM_IgnitionSettingsData { ShimmerEnabled = false }), "shimmer off");
                TestRunner.AssertTrue(RM_ShimmerKernel.At(1.0, false, 0, false, new RM_IgnitionSettingsData { ShimmerStrength = 0.5f })
                                      < RM_ShimmerKernel.At(1.0, false, 0, false, s), "the strength control scales it");
            });
            t.RunCase("shimmer/edge_is_narrow", () =>
            {
                var field = new double[W * H];
                var heat = new List<(int, double)> { (10 * W + 10, 1.0) };
                RM_ShimmerKernel.Spread(field, W, H, heat);
                TestRunner.AssertTrue(field[10 * W + 10] > 0, "over the source");
                TestRunner.AssertTrue(field[10 * W + 11] > 0 && field[10 * W + 11] < field[10 * W + 10], "a soft edge one cell out");
                TestRunner.AssertEqual(0.0, field[10 * W + 12], "nothing two cells out");
                TestRunner.AssertEqual(0.0, field[13 * W + 10], "nothing three cells out");
            });
        }
    }
}
