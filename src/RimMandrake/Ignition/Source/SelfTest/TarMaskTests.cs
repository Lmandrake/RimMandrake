// Offline tests of tar's paint (RM_SmokePaint TarCut*: the dissolve). His words at the second look, 2026-12-05: "tar
// smoke really should be extremely black at all times"; he wants the smoke "to change slowly and move". The fresh judge
// of the first drift build: the tar "sit still on the ground like dark stains or mould". Item
// RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL. What is read is what the draw lays: each cell's quad with
// its corners' vertex alpha bytes (TarCutCornerShare, TarCutVertexByte) read across its two triangles (TarCutVertexAt),
// the two panned layers' texture alpha sampled as the GPU does (TarCutTexAt), clipped and stacked in passes
// (TarCutShown), with the dense cell's core cloud (TarCoreAlpha). Every case prints its worst value, its limit and how
// many it read.
//
// The range (what the game can vary for this bar): the cell's tar opacity (from the least a painted cell shows,
// Opacity(VisibleThreshold), to tar's most, MaxAlphaOf(tar) 0.92) and how it changes from cell to cell (a flat bank, a
// straight, diagonal or round plume edge, a ragged random plume, at seven densities); where the cell lies (any map point;
// the layers repeat every 16 and 23 cells, so two whole tiles read every place); the wind's strength (calm 0, a breath
// 0.5, the levels Ordinary 3, Gust 7, Gale 18) and bearing (every 15 degrees); the clock (any tick; paused is 0 ticks).
// Left out: the GPU's mip choice at far zoom (the live check reads the owner's zoom) and the ground under the smoke (the
// cover is what the paint lays; the tar colour over the day is game_rules' test).
using System;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class TarMaskTests
    {
        private static readonly double[] Strengths = { 0.0, 0.5, 3.0, 7.0, 18.0 };

        private struct Pans { public double X0, Z0, X1, Z1; public long Tick; }

        private static Pans Advance(Pans p, double vx, double vz, long ticks)
        {
            RM_SmokePaint.FlowAdvance(ref p.X0, ref p.Z0, 0, vx, vz, p.Tick, ticks, RM_SmokePaint.TarTileCells[0]);
            RM_SmokePaint.FlowAdvance(ref p.X1, ref p.Z1, 1, vx, vz, p.Tick, ticks, RM_SmokePaint.TarTileCells[1]);
            p.Tick += ticks;
            return p;
        }

        /// <summary>The two layers' dissolve over each other at map point (x, z) under vertex alpha v.</summary>
        private static double Lobes(double v, double x, double z, Pans p) =>
            1.0 - (1.0 - RM_SmokePaint.TarCutShown(RM_SmokePaint.TarCutTexAt(0, x, z, p.X0, p.Z0), v))
                * (1.0 - RM_SmokePaint.TarCutShown(RM_SmokePaint.TarCutTexAt(1, x, z, p.X1, p.Z1), v));

        /// <summary>What the draw lays at map point (x, z) over a grid of cell tar opacities op (w x h, cell (i, k) at map
        /// (i, k)): the cell's quad as AddTarCut lays it (none when its four corner bytes are closed, TarCutClosedByte), with its core cloud when
        /// core is set. The grid's rim cells are only read as neighbours.</summary>
        private static double Shown(double[] op, int w, int h, double x, double z, Pans p, bool core)
        {
            int i = (int)Math.Floor(x), k = (int)Math.Floor(z);
            if (i < 1 || k < 1 || i >= w - 1 || k >= h - 1) return 0.0;
            byte b0 = Corner(op, w, i, k), b1 = Corner(op, w, i, k + 1), b2 = Corner(op, w, i + 1, k + 1), b3 = Corner(op, w, i + 1, k);
            double lobes = 0.0;
            byte shut = RM_SmokePaint.TarCutClosedByte;
            if (b0 > shut || b1 > shut || b2 > shut || b3 > shut)
                lobes = Lobes(RM_SmokePaint.TarCutVertexAt(b0 / 255.0, b1 / 255.0, b2 / 255.0, b3 / 255.0, x - i, z - k), x, z, p);
            double c = core ? RM_SmokePaint.TarCoreAlpha(op[k * w + i]) : 0.0;
            return 1.0 - (1.0 - c) * (1.0 - lobes);
        }

        private static byte Corner(double[] op, int w, int ci, int ck) =>
            RM_SmokePaint.TarCutVertexByte(RM_SmokePaint.TarCutCornerShare(op, w, ci, ck));

        public static void Run(TestRunner t)
        {
            int tar = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar);
            double lo = RM_SmokePaint.Opacity(IgnitionMath.VisibleThreshold, RM_SmokePaint.Thickness(tar), RM_SmokePaint.MaxAlphaOf(tar));
            double hi = RM_SmokePaint.MaxAlphaOf(tar);

            // Extremely black, never grey: every texel the dissolve shows is at least the lobe black TarAlpha (the tar
            // bank's most, 0.92: the black of the build he picked from). The cutout shader blends a shown texel by the alpha
            // it clipped on, so one pass let half the ground through (the probe build's lobes read 24..48 luminance over
            // ground 68, tar 13, 2026-12-05); the passes stack it. Read: every texture alpha the two layers hold, under
            // every vertex alpha the GPU can read between corners (0..1 in 1/1024 steps).
            t.RunCase("tar_mask/every_shown_texel_is_tar_black", () =>
            {
                double bar = RM_SmokePaint.TarAlpha, worst = 1.0, worstTex = 0, worstV = 0; int read = 0, shown = 0;
                var seen = new System.Collections.Generic.HashSet<double>();
                for (int layer = 0; layer < 2; layer++)
                    foreach (double a in RM_SmokePaint.TarCutAlpha(layer)) seen.Add(a);
                foreach (double a in seen)
                    for (int s = 0; s <= 1024; s++)
                    {
                        double v = s / 1024.0, c = RM_SmokePaint.TarCutShown(a, v);
                        read++;
                        if (!(c > 0)) continue;
                        shown++;
                        if (c < worst) { worst = c; worstTex = a; worstV = v; }
                    }
                Console.WriteLine($"  tar black: faintest shown texel {worst:F4} (texture alpha {worstTex:F3} x vertex alpha {worstV:F3}, {RM_SmokePaint.TarCutPasses} passes); " +
                                  $"limit {bar:F2} (the lobe black); {seen.Count} texture alphas x 1025 vertex alphas = {read}, {shown} shown");
                TestRunner.AssertTrue(shown > 0, "no tar texel shows at any vertex alpha");
                TestRunner.AssertTrue(worst >= bar, $"a shown tar texel is {worst:F4}, greyer than the lobe black {bar:F2}");
            });

            // The dissolve covers the tar opacity: over a flat bank at each opacity from the least a painted cell shows to tar's
            // most (200 steps), (a) the mean the lobes lay is the opacity to 20% of it (the mean gap the game_rules tar test
            // allows thin tar's wisps: thin tar thins by fewer lobes, its mean kept); (b) thicker tar never lays a lighter
            // mean (to the sampling's own 1/sqrt(n)); (c) a dense cell, with its core cloud, is never lighter than its
            // opacity. Read at 8 points a cell side over two tiles of the longer layer (46 cells).
            t.RunCase("tar_mask/the_dissolve_covers_the_tar_opacity", () =>
            {
                const int Span = 46, Per = 8;
                const double barGap = 0.20;
                int w = Span + 2; int read = 0;
                double worstGap = 0.0, gapOp = 0.0, worstDrop = 0.0, dropOp = 0.0, worstDense = 1.0, denseOp = 0.0, last = -1.0;
                double slack = 1.0 / Math.Sqrt(Span * Per * Span * Per);
                var op = new double[w * w];
                for (int k = 0; k <= 200; k++)
                {
                    double o = lo + (hi - lo) * k / 200.0;
                    for (int c = 0; c < op.Length; c++) op[c] = o;   // a bank wider than the read: every corner is inside it
                    double lobes = 0.0, dense = 0.0; int n = 0;
                    for (int z = 0; z < Span * Per; z++)
                        for (int x = 0; x < Span * Per; x++)
                        {
                            double px = 1 + (x + 0.5) / Per, pz = 1 + (z + 0.5) / Per;
                            lobes += Shown(op, w, w, px, pz, default(Pans), false);
                            dense += Shown(op, w, w, px, pz, default(Pans), true);
                            n++;
                        }
                    read += n;
                    double mean = lobes / n, gap = Math.Abs(mean - o) / o;
                    if (gap > worstGap) { worstGap = gap; gapOp = o; }
                    if (last >= 0 && last - mean > worstDrop) { worstDrop = last - mean; dropOp = o; }
                    last = mean;
                    if (RM_SmokePaint.TarCoreAlpha(o) > 0 && dense / n - o < worstDense) { worstDense = dense / n - o; denseOp = o; }
                }
                Console.WriteLine($"  tar cover: worst mean gap of the lobes from the opacity {worstGap:P1} at op {gapOp:F3} (limit {barGap:P0}); worst drop as tar thickens {worstDrop:F4} at op {dropOp:F3} " +
                                  $"(limit {slack:F4}); least dense mean minus opacity {worstDense:F4} at op {denseOp:F3} (limit 0); ops {lo:F3}..{hi:F3}; {read} samples");
                TestRunner.AssertTrue(worstGap <= barGap, $"tar's lobes miss its opacity by {worstGap:P1} at op {gapOp:F3}");
                TestRunner.AssertTrue(worstDrop <= slack, $"thicker tar lays a lighter mean, by {worstDrop:F4} at op {dropOp:F3}");
                TestRunner.AssertTrue(worstDense >= 0.0, $"dense tar paints lighter than its opacity by {-worstDense:F4} at op {denseOp:F3}");
            });

            // A tick moves the lobes downwind, never re-rolls them: the texture alpha after one tick (what the clip reads,
            // the vertex alpha being fixed between rebuilds) is the one before it moved by the pan's step. Limit 1e-6 (float
            // rounding of a pure translation).
            t.RunCase("tar_mask/a_tick_moves_the_lobes_downwind", () =>
            {
                const double bar = 1e-6;
                double worst = 0.0; string at = ""; int read = 0;
                foreach (double s in Strengths)
                    for (int b = 0; b < 360; b += 15)
                    {
                        var w = new WindSample(s, b);
                        var p = Advance(default(Pans), w.Vx, w.Vy, 98765);
                        var q = Advance(p, w.Vx, w.Vy, 1);
                        for (int layer = 0; layer < 2; layer++)
                        {
                            double tile = RM_SmokePaint.TarTileCells[layer];
                            double dx = Wrapped(layer == 0 ? q.X0 - p.X0 : q.X1 - p.X1, tile), dz = Wrapped(layer == 0 ? q.Z0 - p.Z0 : q.Z1 - p.Z1, tile);
                            double px = layer == 0 ? p.X0 : p.X1, pz = layer == 0 ? p.Z0 : p.Z1, qx = layer == 0 ? q.X0 : q.X1, qz = layer == 0 ? q.Z0 : q.Z1;
                            for (int i = 0; i < 64; i++)
                            {
                                double x = 40 + i * 0.37, z = 70 + i * 0.23;
                                double d = Math.Abs(RM_SmokePaint.TarCutTexAt(layer, x, z, qx, qz) - RM_SmokePaint.TarCutTexAt(layer, x - dx, z - dz, px, pz));
                                read++;
                                if (d > worst) { worst = d; at = $"strength {s} bearing {b} layer {layer}"; }
                            }
                        }
                    }
                Console.WriteLine($"  tar translation: worst one-tick gap from a pure move {worst:E2} at {at}; limit {bar:E0}; {read} samples");
                TestRunner.AssertTrue(worst <= bar, $"a tick re-rolled the tar lobes by {worst:E2} at {at}");
            });

            // The lobes change at least as fast as the grey smoke's flow that the judge read as moving (2026-12-05: grass
            // passed, tar did not): the mean |change| of a mid-opacity bank's cover over 30 and 120 ticks is no less than
            // the grey flow's at the same opacity, at every wind but calm (calm: the layers' own churn), every bearing.
            // Paused (0 ticks) the cover does not change at all (limit 0).
            t.RunCase("tar_mask/the_lobes_drift_and_reform", () =>
            {
                double worstRatio = double.MaxValue; string at = ""; int read = 0; double paused = 0.0;
                double op = RM_SmokePaint.TarAlpha / 2;
                double v = RM_SmokePaint.TarCutVertexByte(RM_SmokePaint.TarCutLayerShare(op)) / 255.0;
                foreach (double s in Strengths)
                    for (int b = 0; b < 360; b += 15)
                        foreach (long ticks in new long[] { 30, 120 })
                        {
                            var w = new WindSample(s, b);
                            var p = Advance(default(Pans), w.Vx, w.Vy, 4321);
                            var q = Advance(p, w.Vx, w.Vy, ticks);
                            var still = Advance(p, w.Vx, w.Vy, 0);
                            double f0x = 0, f0z = 0, f1x = 0, f1z = 0;
                            RM_SmokePaint.FlowAdvance(ref f0x, ref f0z, 0, w.Vx, w.Vy, 0, 4321);
                            RM_SmokePaint.FlowAdvance(ref f1x, ref f1z, 1, w.Vx, w.Vy, 0, 4321);
                            double g0x = f0x, g0z = f0z, g1x = f1x, g1z = f1z;
                            RM_SmokePaint.FlowAdvance(ref g0x, ref g0z, 0, w.Vx, w.Vy, 4321, ticks);
                            RM_SmokePaint.FlowAdvance(ref g1x, ref g1z, 1, w.Vx, w.Vy, 4321, ticks);
                            double tarSum = 0.0, greySum = 0.0; int n = 0;
                            for (int z = 0; z < 18 * 4; z++)
                                for (int x = 0; x < 18 * 4; x++)
                                {
                                    double px = 30 + (x + 0.5) / 4, pz = 60 + (z + 0.5) / 4;
                                    double c0 = Lobes(v, px, pz, p);
                                    tarSum += Math.Abs(Lobes(v, px, pz, q) - c0);
                                    paused = Math.Max(paused, Math.Abs(Lobes(v, px, pz, still) - c0));
                                    greySum += Math.Abs(GreyShown(op, px, pz, g0x, g0z, g1x, g1z) - GreyShown(op, px, pz, f0x, f0z, f1x, f1z));
                                    n++;
                                }
                            read += n;
                            double ratio = greySum > 0 ? tarSum / greySum : double.MaxValue;
                            if (ratio < worstRatio) { worstRatio = ratio; at = $"strength {s} bearing {b} over {ticks} ticks (tar {tarSum / n:F4}, grey {greySum / n:F4})"; }
                        }
                Console.WriteLine($"  tar motion: least ratio of tar's change to the grey flow's {worstRatio:F2} at {at}; limit 1.00; paused change {paused:F4} (limit 0); {read} samples");
                TestRunner.AssertTrue(worstRatio >= 1.0, $"tar changes slower than the grey flow: ratio {worstRatio:F2} at {at}");
                TestRunner.AssertTrue(paused == 0.0, $"paused tar changed by {paused:F4}");
            });

            // The layers repeat with no seam: the step between neighbouring texels of the dissolve texture across the wrap
            // edge is no larger than the largest step between any two neighbours inside (the noise's lattice wraps).
            t.RunCase("tar_mask/the_layers_tile_with_no_seam", () =>
            {
                double worstSeam = 0.0, worstInside = 0.0; int read = 0, n = RM_SmokePaint.TarTexSize;
                for (int layer = 0; layer < 2; layer++)
                {
                    double[] a = RM_SmokePaint.TarCutAlpha(layer);
                    for (int v = 0; v < n; v++)
                        for (int u = 0; u < n; u++)
                        {
                            double su = Math.Abs(a[v * n + (u + 1) % n] - a[v * n + u]);
                            double sv = Math.Abs(a[((v + 1) % n) * n + u] - a[v * n + u]);
                            if (u == n - 1) worstSeam = Math.Max(worstSeam, su); else worstInside = Math.Max(worstInside, su);
                            if (v == n - 1) worstSeam = Math.Max(worstSeam, sv); else worstInside = Math.Max(worstInside, sv);
                            read += 2;
                        }
                }
                Console.WriteLine($"  tar seam: worst texture alpha step across the wrap edge {worstSeam:F4}; limit the worst inside {worstInside:F4}; {read} pairs");
                TestRunner.AssertTrue(worstSeam <= worstInside, $"the tar texture's wrap edge steps {worstSeam:F4}, more than inside {worstInside:F4}");
            });

            // The plume's edge has no straight cut along the cells (the owner's save, 2026-12-05: level masks drew dense tar
            // as flat bands with straight cell-long edges). Over edge fields (straight, diagonal, round, at seven densities)
            // and seeded ragged fields, the lobes are read at every texel (16 a cell side): an edge is a pair of neighbouring
            // samples, one shown and one clear. A natural edge has no reason to fall on a cell line, a cut falls there: the
            // edges crossing the cell lines (the phase 0 of 16 inside a cell) are no denser than those crossing the densest
            // of the other 15 phases. The mean kept: each field's lobes, averaged over 12 pans spread over both tiles (8
            // points a cell side), within 20% of its opacity (the cover case's bar). A field is under one tile, so at one pan
            // its mean samples a handful of lobes (shape 0 at density 0.03 read 53% over, its lobes inside at the noise's
            // peaks, not at its edges; over 24 pans it read 1%, 2026-12-05).
            t.RunCase("tar_mask/the_plume_edge_has_no_straight_cut", () =>
            {
                const int N = 24, F = 16;
                var phase = new long[F];
                long[] runs = new long[F]; int fields = 0; long read = 0;
                double worstMean = 0.0; string meanAt = "";
                double[] dens = { 0.03, 0.1, 0.25, 0.5, 0.75, 0.92, 1.4 };
                var rng = new Random(20261205);
                var shown = new bool[N * F * N * F];
                for (int shape = 0; shape < 6; shape++)
                    for (int di = 0; di < dens.Length; di++)
                    {
                        var op = new double[N * N];
                        double opSum = 0.0;
                        for (int k = 0; k < N; k++)
                            for (int i = 0; i < N; i++)
                            {
                                if (i < 3 || k < 3 || i >= N - 3 || k >= N - 3) continue;   // a margin of clear air
                                bool on = shape == 0 ? i < N / 2
                                        : shape == 1 ? k < N / 2
                                        : shape == 2 ? i + k < N
                                        : shape == 3 ? (i - N / 2) * (i - N / 2) + (k - N / 2) * (k - N / 2) < 49
                                        : rng.NextDouble() < 0.6;
                                op[k * N + i] = on ? Math.Min(hi, shape == 5 ? dens[di] * rng.NextDouble() * 1.5 : dens[di]) : 0.0;
                                opSum += op[k * N + i];
                            }
                        fields++;
                        int M = N * F;
                        const int MeanPans = 12, MF = 8;
                        var pans = new Pans { X0 = 3.1 * shape, Z0 = 1.7 * di, X1 = 5.3 * di, Z1 = 2.9 * shape };
                        for (int z = 0; z < M; z++)
                            for (int x = 0; x < M; x++)
                            {
                                double c = Shown(op, N, N, (x + 0.5) / F, (z + 0.5) / F, pans, false);
                                shown[z * M + x] = c > 0;
                                read++;
                            }
                        double lobeSum = 0.0;
                        for (int pi = 0; pi < MeanPans; pi++)
                        {
                            var mp = new Pans { X0 = 16.0 * pi / MeanPans + 0.37 * shape, Z0 = 16.0 * ((pi * 7) % MeanPans) / MeanPans + 0.21 * di,
                                                X1 = 23.0 * ((pi * 5) % MeanPans) / MeanPans, Z1 = 23.0 * ((pi * 11) % MeanPans) / MeanPans };
                            for (int z = 0; z < N * MF; z++)
                                for (int x = 0; x < N * MF; x++)
                                {
                                    lobeSum += Shown(op, N, N, (x + 0.5) / MF, (z + 0.5) / MF, mp, false) / (MF * MF * MeanPans);
                                    read++;
                                }
                        }
                        double gap = opSum > 0 ? Math.Abs(lobeSum - opSum) / opSum : 0.0;
                        if (gap > worstMean) { worstMean = gap; meanAt = $"shape {shape} density {dens[di]}: lobes {lobeSum:F2}, opacity {opSum:F2} cell-sums"; }
                        // the edges crossing the line between sample columns (rows) b and b+1: its phase is (b + 1) mod F,
                        // 0 on a cell line; a run is the edges in a row along that line
                        for (int dir = 0; dir < 2; dir++)
                            for (int b = 0; b < M - 1; b++)
                            {
                                int run = 0, ph = (b + 1) % F;
                                for (int a = 0; a < M; a++)
                                {
                                    int p = dir == 0 ? a * M + b : b * M + a, q = dir == 0 ? a * M + b + 1 : (b + 1) * M + a;
                                    if (shown[p] != shown[q]) { phase[ph]++; run++; }
                                    else run = 0;
                                    if (run > runs[ph]) runs[ph] = run;
                                }
                            }
                    }
                long other = 0; int otherAt = 0; long otherRun = 0;
                for (int ph = 1; ph < F; ph++) { if (phase[ph] > other) { other = phase[ph]; otherAt = ph; } otherRun = Math.Max(otherRun, runs[ph]); }
                Console.WriteLine($"  tar edge: edges on the cell lines {phase[0]} against the densest other phase {other} (phase {otherAt} of {F}); limit that phase; " +
                                  $"longest run on a cell line {runs[0] / (double)F:F2} cells, off them {otherRun / (double)F:F2}; {fields} fields, {read} samples");
                Console.WriteLine($"  tar edge: worst gap of a field's lobes (mean over 12 pans) from its opacity {worstMean:P1} ({meanAt}); limit 20%");
                TestRunner.AssertTrue(phase[0] <= other, $"the tar plume's edge falls on the cell lines: {phase[0]} edges there against {other} at the densest other phase");
                TestRunner.AssertTrue(worstMean <= 0.20, $"an edge field's lobes miss its opacity by {worstMean:P1} ({meanAt})");
            });
            // The corner byte is cheap and exact. The air step marks every smoky section each AirStepTicks (Air.cs), and a
            // section rebuild asks TarCutVertexByte 2312 times (17 x 17 quads x 4 corners x 2 layers); a 129-byte scan per
            // ask cost 0.466 ms a full-tar section on Archmagi (4.5x the 0.104 ms per-section share of a 16-section plume in
            // a tenth of a 60 fps frame, reread of 810e1317fb5, 2026-12-05). (a) The byte is the nearest-share byte as the
            // plain scan finds it, ties to the lower byte: read at every byte's share, the midpoints between them (the ties),
            // a hair either side of each, and a 1e-5 grid over -0.1..1.2.
            // (b) Cost: TarCutVertexByte against the plain 129-byte scan (ScanVertexByte) timed in the same run over one
            // full-tar section and one section at the minimum visible tar opacity. Each has 2312 precomputed corner shares
            // so machine-varying Sqrt cost in TarCutCornerShare does not skew the ratio. Take the least of 30 interleaved rounds each. Danger: a return to the 129-byte scan (ratio ~1.00).
            // Evidence: an absolute 0.104 ms wall-time limit read red on correct code on SteveDesktop (0.126..0.133 ms vs
            // 0.044 ms on Archmagi, RIMMANDRAKE_TIME_IGNITION_TAR_CORNER_BYTE_RED_ON_STEVEDESKTOP), while binary search vs
            // plain scan reads ~0.02..0.03 on both machines (0.93..1.02 on a planted 129-byte scan); limit 0.25 (at least
            // 4x faster than the scan, matching the original 0.104 / 0.466 = 0.223 budget without tying the check to one CPU).
            t.RunCase("tar_mask/the_corner_byte_is_exact_and_cheap", () =>
            {
                byte closed = RM_SmokePaint.TarCutClosedByte;
                var shares = new System.Collections.Generic.List<double> { 0.0, -0.5, double.NaN, 1.0, 2.0 };
                for (int b = closed; b <= 255; b++)
                {
                    double f = RM_SmokePaint.TarCutByteShare(b), g = RM_SmokePaint.TarCutByteShare(Math.Min(255, b + 1)), mid = (f + g) / 2;
                    shares.Add(f); shares.Add(mid);
                    foreach (double d in new[] { 1e-12, 1e-9 }) { shares.Add(f - d); shares.Add(f + d); shares.Add(mid - d); shares.Add(mid + d); }
                }
                for (int i = -10000; i <= 120000; i++) shares.Add(i * 1e-5);
                int wrong = 0; string firstWrong = "";
                foreach (double s in shares)
                {
                    byte got = RM_SmokePaint.TarCutVertexByte(s), want = ScanVertexByte(s);
                    if (got != want) { if (wrong++ == 0) firstWrong = $"share {s:R}: byte {got}, the scan's {want}"; }
                }
                const int W = 19, Rounds = 30; const double barRatio = 0.25;
                var op = new double[W * W]; var rng = new Random(20261205);
                for (int c = 0; c < op.Length; c++) op[c] = 0.05 + 0.87 * rng.NextDouble();
                var sectionShares = new double[2 * 17 * 17 * 4];
                int si = 0;
                for (int j = 0; j < 2; j++)
                    for (int z = 0; z < 17; z++)
                        for (int x = 0; x < 17; x++)
                            for (int k = 0; k < 4; k++)
                                sectionShares[si++] = RM_SmokePaint.TarCutCornerShare(op, W, x + 1 + (k >= 2 ? 1 : 0), z + 1 + (k == 1 || k == 2 ? 1 : 0));
                Console.WriteLine($"  tar corner byte: {wrong} of {shares.Count} shares off the scan's byte (limit 0){(wrong > 0 ? "; first " + firstWrong : "")}");
                TestRunner.AssertTrue(wrong == 0, $"TarCutVertexByte misses the nearest-share byte on {wrong} shares: {firstWrong}");
                CheckCost("full-tar");

                // Opacity is zero at the threshold itself. Use the first density that paints.
                double thin = RM_SmokePaint.Opacity(Math.BitIncrement(IgnitionMath.VisibleThreshold), tar);
                Array.Fill(op, thin);
                Array.Fill(sectionShares, RM_SmokePaint.TarCutCornerShare(op, W, 1, 1));
                CheckCost("thin-tar");

                void CheckCost(string fixture)
                {
                    long sumGot = 0, sumScan = 0;
                    for (int warm = 0; warm < 2; warm++)
                    {
                        for (int i = 0; i < sectionShares.Length; i++) sumGot += RM_SmokePaint.TarCutVertexByte(sectionShares[i]);
                        for (int i = 0; i < sectionShares.Length; i++) sumScan += ScanVertexByte(sectionShares[i]);
                    }
                    double leastGot = double.MaxValue, leastScan = double.MaxValue;
                    for (int round = 0; round < Rounds; round++)
                    {
                        if ((round & 1) == 0)
                        {
                            var sw = System.Diagnostics.Stopwatch.StartNew();
                            for (int i = 0; i < sectionShares.Length; i++) sumGot += RM_SmokePaint.TarCutVertexByte(sectionShares[i]);
                            sw.Stop();
                            leastGot = Math.Min(leastGot, sw.Elapsed.TotalMilliseconds);

                            sw.Restart();
                            for (int i = 0; i < sectionShares.Length; i++) sumScan += ScanVertexByte(sectionShares[i]);
                            sw.Stop();
                            leastScan = Math.Min(leastScan, sw.Elapsed.TotalMilliseconds);
                        }
                        else
                        {
                            var sw = System.Diagnostics.Stopwatch.StartNew();
                            for (int i = 0; i < sectionShares.Length; i++) sumScan += ScanVertexByte(sectionShares[i]);
                            sw.Stop();
                            leastScan = Math.Min(leastScan, sw.Elapsed.TotalMilliseconds);

                            sw.Restart();
                            for (int i = 0; i < sectionShares.Length; i++) sumGot += RM_SmokePaint.TarCutVertexByte(sectionShares[i]);
                            sw.Stop();
                            leastGot = Math.Min(leastGot, sw.Elapsed.TotalMilliseconds);
                        }
                    }
                    double ratio = leastScan > 0.0 ? leastGot / leastScan : double.PositiveInfinity;
                    Console.WriteLine($"  tar corner byte: a {fixture} section's {sectionShares.Length} asks {leastGot:F3} ms vs plain scan {leastScan:F3} ms (ratio {ratio:F3}, limit {barRatio:F2}, least of {Rounds} rounds; check {sumGot})");
                    TestRunner.AssertTrue(sumGot == sumScan, $"{fixture} timed sums diverged: {sumGot} vs scan {sumScan}");
                    TestRunner.AssertTrue(leastScan > 0.0, "plain 129-byte scan elapsed time read 0 ms");
                    TestRunner.AssertTrue(ratio <= barRatio, $"a {fixture} section's tar corner bytes cost {leastGot:F3} ms vs plain scan {leastScan:F3} ms (ratio {ratio:F3}, over {barRatio:F2})");
                }
            });
        }

        /// <summary>The plain 129-byte scan of TarCutByteShare (ties to the lower byte): both the exactness oracle and
        /// the same-run cost baseline for TarCutVertexByte. AggressiveOptimization skips Tier-0 JIT so the baseline
        /// compiles at Tier-1 like TarCutVertexByte (which earlier cases already promoted).</summary>
        [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveOptimization)]
        private static byte ScanVertexByte(double share)
        {
            int best = RM_SmokePaint.TarCutClosedByte;
            if (!(share > 0)) return (byte)best;
            double bestGap = Math.Abs(RM_SmokePaint.TarCutByteShare(best) - share);
            for (int b = best + 1; b <= 255; b++)
            {
                double g = Math.Abs(RM_SmokePaint.TarCutByteShare(b) - share);
                if (g < bestGap) { bestGap = g; best = b; }
            }
            return (byte)best;
        }

        /// <summary>The grey flow's shown opacity (SmokeFlowTests' reading) at a point, for the motion comparison.</summary>
        private static double GreyShown(double a, double x, double z, double fx0, double fz0, double fx1, double fz1)
        {
            double blob = RM_SmokePaint.BlobAlphaUnderFlow(a), s = RM_SmokePaint.FlowSheetAlpha(a);
            return 1.0 - (1.0 - blob) * (1.0 - s * RM_SmokePaint.FlowAt(0, x, z, fx0, fz0)) * (1.0 - s * RM_SmokePaint.FlowAt(1, x, z, fx1, fz1));
        }

        private static double Wrapped(double d, double tile)
        {
            d %= tile;
            if (d > tile / 2) d -= tile;
            if (d < -tile / 2) d += tile;
            return d;
        }
    }
}
