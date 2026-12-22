// Offline tests of the blast smoke's look (Ignition 0.2.0, bar blast_show_smoke, moved in from Explosive Knockback 0.2.0's
// T_BLAST_SHOW_OFFLINE smoke cases): "After a hot blast the player sees smoke that reads as smoke: dark at the root,
// rolling upward, thinning to grey, leaning with the wind outdoors and gone in a while. It does not spin, and it does not
// hide the pawns and goods in flight."
// The game side (Game/Blast.cs, ShowBlastSmoke) draws the puffs RM_BlastSmokeShow.Plan returns; the cell smoke it lofts is
// painted by RM_SmokePaint. Each decision tested here is the shipped one. Range: radius 1 to 12 (a frag grenade to a large
// shell), wind 0 to 2 (the game's WindSpeed) in eight directions, roofed and open, 40 seeds each.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class BlastShowTests
    {
        private static readonly double[] Radii = { 1.0, 1.9, 3.9, 6.0, 9.0, 12.0 };
        private static readonly double[] Winds = { 0.0, 0.5, 1.0, 2.0 };

        // The bar's two outer limits are the test's own, never the kernel constants it judges (judge look
        // LOOK-Ignition-blind_round-1: with FlightSightAlpha = 0.95, or BaseSeconds 1200 and MaxSeconds 4000, the suite
        // passed because its limit moved with the fault; selftest_blast_show_pinned_limits.py plants both).
        /// <summary>The most opaque painted blast smoke may get: half its contrast still shows a thing flying through it.</summary>
        private const double FlightSightLimit = 0.5;
        /// <summary>"Gone in a while": every puff of the largest blast is gone within a minute.</summary>
        private const double LongestPuffSeconds = 60.0;

        /// <summary>Unit wind (vx, vz) of the eight compass directions the wind blows toward.</summary>
        private static IEnumerable<(double, double)> Directions()
        {
            for (int k = 0; k < 8; k++)
            {
                double a = k * Math.PI / 4;
                yield return (Math.Sin(a), Math.Cos(a));
            }
        }

        private static double MeanLean(List<BlastSmokePuff> puffs)
        {
            double s = 0;
            foreach (BlastSmokePuff p in puffs) s += p.VelocityAngleDeg;
            return s / Math.Max(1, puffs.Count);
        }

        public static void Run(TestRunner t)
        {
            t.RunCase("blast_show/dark_at_the_root_thinning_to_grey", () =>
            {
                double worstRoot = 0, worstTop = 1;
                int cases = 0;
                foreach (double r in Radii)
                    for (int seed = 1; seed <= 40; seed++)
                    {
                        List<BlastSmokePuff> p = RM_BlastSmokeShow.Plan(r, 0.3, 0.2, false, seed);
                        cases++;
                        TestRunner.AssertTrue(p.Count >= RM_BlastSmokeShow.MinPuffs, $"r={r} seed={seed}: a column, not a wisp ({p.Count} puffs)");
                        worstRoot = Math.Max(worstRoot, p[0].Grey);
                        worstTop = Math.Min(worstTop, p[p.Count - 1].Grey);
                        TestRunner.AssertTrue(p[0].Grey < p[p.Count - 1].Grey - 0.2, $"r={r} seed={seed}: the root is darker than the top ({p[0].Grey:F2} vs {p[p.Count - 1].Grey:F2})");
                        for (int i = 1; i < p.Count; i++)
                            TestRunner.AssertTrue(p[i].Grey >= p[i - 1].Grey - 0.07, $"r={r} seed={seed}: the column pales upward (puff {i})");
                    }
                // 0.1.5: the root is the darkest grey of the column but readable on dark soil (0.08 near-black read as
                // nothing there, seen live 2026-12-20; the owner, 2026-12-21: "some smoke after a blast ... only lightly")
                TestRunner.AssertTrue(worstRoot <= 0.40, $"the root is the dark end of the column (darkest-case worst {worstRoot:F2}, limit 0.40)");
                TestRunner.AssertTrue(worstTop >= 0.35, $"the top thins to grey (palest-case worst {worstTop:F2}, limit 0.35)");
                // the cell smoke that outlasts the puffs is the plain grey of blast smoke (the second look's column C)
                RM_SmokePaint.ColorOf(RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast), out double g, out _, out _);
                TestRunner.AssertTrue(g >= worstTop - 0.1, $"the lingering blast smoke is grey ({g:F2})");
                Console.WriteLine($"  blast_show/dark_at_the_root: {cases} cases, root grey worst {worstRoot:F2} (limit 0.40), top grey worst {worstTop:F2} (limit 0.35)");
            });
            // 0.1.5, the owner at the Explosive Knockback 0.4.4 walk (2026-12-21): "Ignition should draw some smoke after a
            // blast for sure, though only lightly". Light: a few see-through puffs for a shell, never an opaque cloud;
            // still there: every puff at least a third opaque.
            t.RunCase("blast_show/light_not_a_cloud", () =>
            {
                int shell = RM_BlastSmokeShow.PuffCount(2.9);
                TestRunner.AssertTrue(shell >= 3 && shell <= 6, $"a mortar shell (radius 2.9) draws a few puffs, 3 to 6 ({shell})");
                TestRunner.AssertTrue(RM_BlastSmokeShow.PuffCount(12) <= 12, $"even a big blast draws at most 12 ({RM_BlastSmokeShow.PuffCount(12)})");
                double hiA = 0, loA = 1, hiS = 0;
                foreach (double r in Radii)
                    for (int seed = 1; seed <= 40; seed++)
                        foreach (BlastSmokePuff p in RM_BlastSmokeShow.Plan(r, 0.3, 0.2, false, seed))
                        {
                            hiA = Math.Max(hiA, p.Alpha); loA = Math.Min(loA, p.Alpha);
                            if (r <= 4) hiS = Math.Max(hiS, p.Scale);
                        }
                TestRunner.AssertTrue(hiA <= 0.6, $"every puff is see-through (most opaque {hiA:F2}, limit 0.60)");
                TestRunner.AssertTrue(loA >= 0.33, $"every puff is still seen (least opaque {loA:F2}, limit 0.33)");
                TestRunner.AssertTrue(hiS <= 2.8, $"an ordinary blast's puffs stay small (largest {hiS:F2} cells, limit 2.8)");
                TestRunner.AssertTrue(RM_BlastSmokeShow.Seconds(2.9) <= 10.0, $"a shell's smoke is gone in about ten seconds ({RM_BlastSmokeShow.Seconds(2.9):F1})");
                Console.WriteLine($"  blast_show/light_not_a_cloud: shell {shell} puffs, alpha {loA:F2}-{hiA:F2}, largest puff {hiS:F2}, shell {RM_BlastSmokeShow.Seconds(2.9):F1} s");
            });
            t.RunCase("blast_show/rolls_upward_and_never_spins", () =>
            {
                int cases = 0;
                double worstUp = 1;
                foreach (double r in Radii)
                    foreach (double w in Winds)
                        foreach ((double dx, double dz) in Directions())
                            foreach (bool roofed in new[] { false, true })
                                for (int seed = 1; seed <= 40; seed++)
                                {
                                    cases++;
                                    List<BlastSmokePuff> puffs = RM_BlastSmokeShow.Plan(r, w * dx, w * dz, roofed, seed);
                                    TestRunner.AssertTrue(puffs.Count >= RM_BlastSmokeShow.MinPuffs,
                                        $"r={r} roofed={roofed}: the blast has a smoke column");
                                    foreach (BlastSmokePuff p in puffs)
                                    {
                                        TestRunner.AssertEqual(0.0, p.RotationRateDeg, "a puff never spins");
                                        double up = Math.Cos(p.VelocityAngleDeg * Math.PI / 180.0) * p.Speed;
                                        worstUp = Math.Min(worstUp, up);
                                        TestRunner.AssertTrue(up > 0, $"r={r} wind=({w * dx:F2},{w * dz:F2}) roofed={roofed}: every puff rises up the screen (up {up:F3})");
                                    }
                                }
                TestRunner.AssertTrue(worstUp >= 0.1, $"even in the hardest wind the column still rolls upward (worst upward speed {worstUp:F3}, limit 0.1)");
                Console.WriteLine($"  blast_show/rolls_upward: {cases} cases, worst upward speed {worstUp:F3} (limit 0.1), spin 0 in all");
            });
            t.RunCase("blast_show/leans_with_the_wind_outdoors_only", () =>
            {
                int cases = 0;
                double worstLean = 999, worstRoofed = 0;
                foreach (double r in Radii)
                    foreach ((double dx, double dz) in Directions())
                        for (int seed = 1; seed <= 40; seed++)
                        {
                            cases++;
                            double calm = MeanLean(RM_BlastSmokeShow.Plan(r, 0, 0, false, seed));
                            TestRunner.AssertTrue(Math.Abs(calm) <= RM_BlastSmokeShow.JitterDeg, $"calm air: the column stands up ({calm:F1} deg)");
                            List<BlastSmokePuff> windy = RM_BlastSmokeShow.Plan(r, 2 * dx, 2 * dz, false, seed);
                            // the lean is toward the wind's side of the screen: its east-west part sets the sign
                            if (Math.Abs(dx) > 0.5)
                            {
                                double lean = MeanLean(windy) * Math.Sign(dx);
                                worstLean = Math.Min(worstLean, lean);
                                // leaning means further than a calm column's own scatter (every calm puff stays within JitterDeg)
                                TestRunner.AssertTrue(lean > RM_BlastSmokeShow.JitterDeg, $"r={r} wind toward ({dx:F2},{dz:F2}): the column leans downwind outdoors ({lean:F1} deg, limit {RM_BlastSmokeShow.JitterDeg})");
                            }
                            double roofedLean = Math.Abs(MeanLean(RM_BlastSmokeShow.Plan(r, 2 * dx, 2 * dz, true, seed)));
                            worstRoofed = Math.Max(worstRoofed, roofedLean);
                            TestRunner.AssertTrue(roofedLean <= RM_BlastSmokeShow.JitterDeg, $"under a roof the wind does not lean it ({roofedLean:F1} deg)");
                        }
                Console.WriteLine($"  blast_show/leans_with_the_wind: {cases} cases, weakest downwind lean {worstLean:F1} deg (limit {RM_BlastSmokeShow.JitterDeg}), largest roofed lean {worstRoofed:F1} deg (limit {RM_BlastSmokeShow.JitterDeg})");
            });
            t.RunCase("blast_show/gone_in_a_while", () =>
            {
                double longest = 0;
                foreach (double r in Radii)
                    for (int seed = 1; seed <= 40; seed++)
                        foreach (BlastSmokePuff p in RM_BlastSmokeShow.Plan(r, 1, 0, false, seed))
                        {
                            TestRunner.AssertTrue(p.Seconds > 0, "every puff shows");
                            longest = Math.Max(longest, p.Seconds);
                        }
                TestRunner.AssertTrue(longest <= LongestPuffSeconds, $"the puffs are gone in under a minute (longest {longest:F1} s, limit {LongestPuffSeconds} s)");
                TestRunner.AssertTrue(RM_BlastSmokeShow.Seconds(12) > RM_BlastSmokeShow.Seconds(1.9), "a bigger blast's smoke stays longer");
                TestRunner.AssertTrue(RM_BlastAftermathKernel.LingerSteps * IgnitionMath.AirStepTicks <= 60 * 60, "the scorched centre stops smoking within a game minute");
            });
            t.RunCase("blast_show/does_not_hide_what_flies", () =>
            {
                // the puffs draw under the layer thrown pawns and goods fly at (vanilla Smoke fleck: MoteOverhead; flyers:
                // Skyfaller; AltitudeLayer order, RimWorld 1.6/1.7)
                TestRunner.AssertTrue(RM_BlastSmokeShow.PuffLayerOrdinal < RM_BlastSmokeShow.FlightLayerOrdinal, "the puffs draw beneath the flyers");
                // the cell smoke paints after the light, over every layer: the thickest blast smoke stays see-through enough
                int blast = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Blast);
                double worst = 0;
                foreach (double r in Radii)
                {
                    double shown = RM_BlastAftermathKernel.SmokeMass(r) + RM_BlastAftermathKernel.LingerMass(r) * RM_BlastAftermathKernel.LingerSteps;
                    worst = Math.Max(worst, RM_SmokePaint.Opacity(shown, blast));
                }
                TestRunner.AssertTrue(worst <= FlightSightLimit,
                    $"the thickest blast smoke leaves a thing in flight readable (worst opacity {worst:F2}, limit {FlightSightLimit})");
                Console.WriteLine($"  blast_show/does_not_hide_what_flies: worst cell opacity {worst:F2} (limit {FlightSightLimit})");
            });
            t.RunCase("blast_show/same_blast_same_show", () =>
            {
                List<BlastSmokePuff> a = RM_BlastSmokeShow.Plan(6, 1, 0.5, false, 77), b = RM_BlastSmokeShow.Plan(6, 1, 0.5, false, 77);
                TestRunner.AssertEqual(a.Count, b.Count, "the same blast plans the same column");
                for (int i = 0; i < a.Count; i++)
                    TestRunner.AssertTrue(a[i].Grey == b[i].Grey && a[i].VelocityAngleDeg == b[i].VelocityAngleDeg, $"puff {i} the same");
                TestRunner.AssertEqual(0, RM_BlastSmokeShow.Plan(0, 1, 0, false, 1).Count, "no radius, no smoke");
            });
        }
    }
}
