// Offline tests of tar's paint (RM_SmokePaint TarMask*). His words at the second look, 2026-12-05: "tar smoke really
// should be extremely black at all times"; he wants the smoke "to change slowly and move". The fresh judge of the first
// drift build: the tar "sit still on the ground like dark stains or mould". Item
// RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL. What is read is what the draw shows: the two panned mask
// layers over each other (TarCoverAt), with the dense cell's core cloud (TarCoreAlpha). Every case prints its worst
// value, its limit and how many it read.
//
// The range (what the game can vary for this bar): the cell's tar opacity (from the least a painted cell shows,
// Opacity(VisibleThreshold), to tar's most, MaxAlphaOf(tar) 0.92) and so every mask level 1 .. TarMaskLevels; where the
// cell lies (any map point; the masks repeat every 16 and 23 cells, so two whole tiles read every place); the wind's
// strength (calm 0, a breath 0.5, the levels Ordinary 3, Gust 7, Gale 18) and bearing (every 15 degrees); the clock (any
// tick; paused is 0 ticks). Left out: the GPU's mip choice at far zoom (the live check reads it) and the ground under the
// smoke (the cover is what the paint lays; how black it reads over a ground is the colour test in game_rules).
using System;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class TarMaskTests
    {
        private static readonly double[] Strengths = { 0.0, 0.5, 3.0, 7.0, 18.0 };
        private const int Per = 16;  // samples per cell side: one per mask texel (16 cells / TarTexSize 256 = 1/16 cell)

        private struct Pans { public double X0, Z0, X1, Z1; public long Tick; }

        private static Pans Advance(Pans p, double vx, double vz, long ticks)
        {
            RM_SmokePaint.FlowAdvance(ref p.X0, ref p.Z0, 0, vx, vz, p.Tick, ticks, RM_SmokePaint.TarMaskTileCells[0]);
            RM_SmokePaint.FlowAdvance(ref p.X1, ref p.Z1, 1, vx, vz, p.Tick, ticks, RM_SmokePaint.TarMaskTileCells[1]);
            p.Tick += ticks;
            return p;
        }

        /// <summary>What the draw shows at map point (x, z) of a tar cell at a level, with its core cloud of alpha core.</summary>
        private static double Cover(int level, double core, double x, double z, Pans p) =>
            1.0 - (1.0 - core) * (1.0 - RM_SmokePaint.TarCoverAt(level, x, z, p.X0, p.Z0, p.X1, p.Z1));

        /// <summary>The grey flow's shown opacity (SmokeFlowTests' reading) at a point, for the motion comparison.</summary>
        private static double GreyShown(double a, double x, double z, double fx0, double fz0, double fx1, double fz1)
        {
            double blob = RM_SmokePaint.BlobAlphaUnderFlow(a), s = RM_SmokePaint.FlowSheetAlpha(a);
            return 1.0 - (1.0 - blob) * (1.0 - s * RM_SmokePaint.FlowAt(0, x, z, fx0, fz0)) * (1.0 - s * RM_SmokePaint.FlowAt(1, x, z, fx1, fz1));
        }

        public static void Run(TestRunner t)
        {
            int tar = RM_SmokeMaterialSurface.Ordinal(SmokeMaterialKind.Tar);
            int K = RM_SmokePaint.TarMaskLevels;
            const int Span = 46;   // two tiles of the longer mask (23 cells): every place of both masks is read

            // Black, never grey: of the points a tar lobe paints (cover over 0.05, the least a pixel shows), the share at
            // 0.85 or more. Limit 0.75: the share the offline pick (smokedrift tar_sim.py, design D3, 2026-12-05) measured
            // over its whole plume; its 25% is the lobes' anti-aliased rim. Read at every level, two pans.
            t.RunCase("tar_mask/the_lobes_are_black_not_grey", () =>
            {
                const double bar = 0.75;
                double worst = 1.0; int worstLevel = 0, read = 0;
                var shares = new System.Text.StringBuilder();
                var pans = new[] { default(Pans), new Pans { X0 = 5.3, Z0 = 11.7, X1 = 17.1, Z1 = 2.9 } };
                for (int level = 1; level <= K; level++)
                {
                    int painted = 0, black = 0;
                    foreach (Pans p in pans)
                        for (int z = 0; z < Span * Per; z++)
                            for (int x = 0; x < Span * Per; x++)
                            {
                                double c = Cover(level, 0.0, (x + 0.5) / Per, (z + 0.5) / Per, p);
                                read++;
                                if (c <= 0.05) continue;
                                painted++;
                                if (c >= 0.85) black++;
                            }
                    double share = painted > 0 ? (double)black / painted : 0.0;
                    shares.Append($" {level}:{share:F2}");
                    if (share < worst) { worst = share; worstLevel = level; }
                }
                Console.WriteLine($"  tar_mask black, share by level:{shares}");
                Console.WriteLine($"  tar_mask black: worst share of painted points at 0.85 or more {worst:F3} at level {worstLevel}; limit {bar:F2}; {read} samples");
                TestRunner.AssertTrue(worst >= bar, $"tar lobes read grey: only {worst:F3} of the painted points reach 0.85 at level {worstLevel}");
            });

            // The lobes cover the tar opacity: (a) each mask layer's lobes cover TarMaskLayerShare of its texture, to a
            // quarter of a mask step (1/(4 TarMaskLevels): under what the eye reads, as the flow's quarter paint level), so
            // the two layers together cover level / TarMaskLevels; (b) a cell's level is its opacity over the lobe's black
            // (TarMaskAlpha) to half a mask step (the rounding), on average over the cells (a thin cell is 1 or 0 by hash);
            // (c) a dense cell (its core cloud) is never lighter than its opacity. Read from the least opacity a painted
            // cell shows to tar's most, in 200 steps.
            t.RunCase("tar_mask/the_lobes_cover_the_tar_opacity", () =>
            {
                double barShare = 0.25 / K, barLevel = 0.5 / K;
                double worstShare = 0.0; string shareAt = ""; int read = 0;
                for (int layer = 0; layer < 2; layer++)
                    for (int level = 1; level <= K; level++)
                    {
                        double[] m = RM_SmokePaint.TarMask(layer, level);
                        double sum = 0.0;
                        foreach (double v in m) sum += v;
                        read += m.Length;
                        double gap = Math.Abs(sum / m.Length - RM_SmokePaint.TarMaskLayerShare(level));
                        if (gap > worstShare) { worstShare = gap; shareAt = $"layer {layer} level {level}"; }
                    }
                double lo = RM_SmokePaint.Opacity(IgnitionMath.VisibleThreshold, RM_SmokePaint.Thickness(tar), RM_SmokePaint.MaxAlphaOf(tar));
                double hi = RM_SmokePaint.MaxAlphaOf(tar), a = RM_SmokePaint.TarMaskAlpha;
                double worstLevel = 0.0, levelOp = 0.0, worstDense = 1.0, denseOp = 0.0;
                for (int k = 0; k <= 200; k++)
                {
                    double op = lo + (hi - lo) * k / 200.0, core = RM_SmokePaint.TarCoreAlpha(op);
                    double levels = 0.0, sum = 0.0; int cells = 0, n = 0;
                    for (int cz = 0; cz < Span; cz++)
                        for (int cx = 0; cx < Span; cx++)
                        {
                            int level = RM_SmokePaint.TarMaskLevel(op, cx, cz);
                            levels += level; cells++;
                            if (core > 0)
                                for (int sz = 0; sz < 4; sz++)
                                    for (int sx = 0; sx < 4; sx++) { sum += Cover(level, core, cx + (sx + 0.5) / 4, cz + (sz + 0.5) / 4, default(Pans)); n++; }
                        }
                    read += cells + n;
                    double gap = Math.Abs(levels / cells / K - Math.Min(1.0, op / a));
                    if (gap > worstLevel) { worstLevel = gap; levelOp = op; }
                    if (core > 0 && sum / n - op < worstDense) { worstDense = sum / n - op; denseOp = op; }
                }
                Console.WriteLine($"  tar_mask cover: worst layer share gap {worstShare:F4} at {shareAt} (limit {barShare:F4}); worst level gap {worstLevel:F4} at op {levelOp:F3} (limit {barLevel:F4}); " +
                                  $"least dense mean minus opacity {worstDense:F4} at op {denseOp:F3} (limit 0); {read} samples");
                TestRunner.AssertTrue(worstShare <= barShare, $"a tar mask covers {worstShare:F4} off its share at {shareAt}");
                TestRunner.AssertTrue(worstLevel <= barLevel, $"tar levels miss the opacity by {worstLevel:F4} at op {levelOp:F3}");
                TestRunner.AssertTrue(worstDense >= 0.0, $"dense tar paints lighter than its opacity by {-worstDense:F4} at op {denseOp:F3}");
            });

            // A tick moves the lobes downwind, never re-rolls them: the cover after one tick is the cover before it moved
            // by the pan's step. Limit 1e-6 (float rounding of a pure translation).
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
                            double tile = RM_SmokePaint.TarMaskTileCells[layer];
                            double dx = Wrapped(layer == 0 ? q.X0 - p.X0 : q.X1 - p.X1, tile), dz = Wrapped(layer == 0 ? q.Z0 - p.Z0 : q.Z1 - p.Z1, tile);
                            double px = layer == 0 ? p.X0 : p.X1, pz = layer == 0 ? p.Z0 : p.Z1, qx = layer == 0 ? q.X0 : q.X1, qz = layer == 0 ? q.Z0 : q.Z1;
                            for (int i = 0; i < 64; i++)
                            {
                                double x = 40 + i * 0.37, z = 70 + i * 0.23;
                                double d = Math.Abs(RM_SmokePaint.TarMaskAt(layer, 8, x, z, qx, qz) - RM_SmokePaint.TarMaskAt(layer, 8, x - dx, z - dz, px, pz));
                                read++;
                                if (d > worst) { worst = d; at = $"strength {s} bearing {b} layer {layer}"; }
                            }
                        }
                    }
                Console.WriteLine($"  tar_mask translation: worst one-tick gap from a pure move {worst:E2} at {at}; limit {bar:E0}; {read} samples");
                TestRunner.AssertTrue(worst <= bar, $"a tick re-rolled the tar lobes by {worst:E2} at {at}");
            });

            // The lobes change at least as fast as the grey smoke's flow that the judge read as moving (2026-12-05: grass
            // passed, tar did not): the mean |change| of tar's cover at a mid level over 30 and 120 ticks is no less than
            // the grey flow's at the same opacity, at every wind but calm (calm: the masks' own churn), every bearing.
            // Paused (0 ticks) the cover does not change at all (limit 0).
            t.RunCase("tar_mask/the_lobes_drift_and_reform", () =>
            {
                double worstRatio = double.MaxValue; string at = ""; int read = 0; double paused = 0.0;
                int level = K / 2;
                double op = RM_SmokePaint.TarMaskAlpha * level / K;   // the grey flow read at the same mean opacity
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
                                    double c0 = Cover(level, 0.0, px, pz, p);
                                    tarSum += Math.Abs(Cover(level, 0.0, px, pz, q) - c0);
                                    paused = Math.Max(paused, Math.Abs(Cover(level, 0.0, px, pz, still) - c0));
                                    greySum += Math.Abs(GreyShown(op, px, pz, g0x, g0z, g1x, g1z) - GreyShown(op, px, pz, f0x, f0z, f1x, f1z));
                                    n++;
                                }
                            read += n;
                            double ratio = greySum > 0 ? tarSum / greySum : double.MaxValue;
                            if (ratio < worstRatio) { worstRatio = ratio; at = $"strength {s} bearing {b} over {ticks} ticks (tar {tarSum / n:F4}, grey {greySum / n:F4})"; }
                        }
                Console.WriteLine($"  tar_mask motion: least ratio of tar's change to the grey flow's {worstRatio:F2} at {at}; limit 1.00; paused change {paused:F4} (limit 0); {read} samples");
                TestRunner.AssertTrue(worstRatio >= 1.0, $"tar changes slower than the grey flow: ratio {worstRatio:F2} at {at}");
                TestRunner.AssertTrue(paused == 0.0, $"paused tar changed by {paused:F4}");
            });

            // The masks repeat with no seam: each mask is its layer's noise through a threshold, so the noise is read. The
            // step between neighbouring texels across the wrap edge is no larger than the largest step between any two
            // neighbours inside (the lattice wraps). The masks' own steps cannot show a seam: a lobe's edge inside is
            // already a step of about 1 (a planted non-wrapping lattice read 0.42 against 0.98 there, 2026-12-05).
            t.RunCase("tar_mask/the_masks_tile_with_no_seam", () =>
            {
                double worstSeam = 0.0, worstInside = 0.0; int read = 0, n = RM_SmokePaint.TarTexSize;
                for (int layer = 0; layer < 2; layer++)
                {
                    double[] nz = RM_SmokePaint.TarNoise(layer);
                    for (int v = 0; v < n; v++)
                        for (int u = 0; u < n; u++)
                        {
                            double su = Math.Abs(nz[v * n + (u + 1) % n] - nz[v * n + u]);
                            double sv = Math.Abs(nz[((v + 1) % n) * n + u] - nz[v * n + u]);
                            if (u == n - 1) worstSeam = Math.Max(worstSeam, su); else worstInside = Math.Max(worstInside, su);
                            if (v == n - 1) worstSeam = Math.Max(worstSeam, sv); else worstInside = Math.Max(worstInside, sv);
                            read += 2;
                        }
                }
                Console.WriteLine($"  tar_mask seam: worst noise step across the wrap edge {worstSeam:F4}; limit the worst inside {worstInside:F4}; {read} pairs");
                TestRunner.AssertTrue(worstSeam <= worstInside, $"the tar noise's wrap edge steps {worstSeam:F4}, more than inside {worstInside:F4}");
            });

            // The plume's edge has no straight cell-long cut (the owner's save, 2026-12-05: one level per cell drew dense tar
            // as flat bands with straight edges). Over edge fields (straight, diagonal, round, at many densities) and seeded
            // random fields, the paint is read at a quarter cell: a cut is a run of neighbouring samples along one line whose
            // levels jump by more than a third of full black (K/3). Limit: no cut longer than a quarter cell, one piece (our
            // own rule). The black kept: the pieces' mean level a plume cell within half a level (a level's rounding) of the
            // tar opacity's.
            t.RunCase("tar_mask/the_plume_edge_has_no_straight_cut", () =>
            {
                const int N = 24, F = 4; int K = RM_SmokePaint.TarMaskLevels;
                double worstCut = 0.0, worstCoverDrift = 0.0, worstCellDrift = 0.0; int worstStep = 0, fields = 0; string worstAt = "", worstCoverAt = "";
                double[] dens = { 0.03, 0.1, 0.25, 0.5, 0.75, 0.92, 1.4 };
                var rng = new Random(20261205);
                for (int shape = 0; shape < 6; shape++)
                    for (int di = 0; di < dens.Length; di++)
                    {
                        var op = new double[N * N];
                        for (int k = 0; k < N; k++)
                            for (int i = 0; i < N; i++)
                            {
                                if (i < 2 || k < 2 || i >= N - 2 || k >= N - 2) continue;   // a margin of clear air
                                bool on = shape == 0 ? i < N / 2
                                        : shape == 1 ? k < N / 2
                                        : shape == 2 ? i + k < N
                                        : shape == 3 ? (i - N / 2) * (i - N / 2) + (k - N / 2) * (k - N / 2) < 49
                                        : rng.NextDouble() < 0.6;
                                op[k * N + i] = on ? (shape == 5 ? dens[di] * rng.NextDouble() * 1.5 : dens[di]) : 0.0;
                            }
                        fields++;
                        var lv = new int[N * F * N * F];
                        double cellCover = 0.0, pieceCover = 0.0;
                        for (int k = 1; k < N - 1; k++)
                            for (int i = 1; i < N - 1; i++)
                            {
                                int split = RM_SmokePaint.TarCellSplit(op, N, i, k, i, k);
                                cellCover += RM_SmokePaint.TarMaskLevel(op[k * N + i], i, k);
                                for (int ft = 0; ft < F; ft++)
                                    for (int fs = 0; fs < F; fs++)
                                    {
                                        int l = split == 0 ? 0 : split == 1 ? RM_SmokePaint.TarMaskLevel(op[k * N + i], i, k)
                                              : RM_SmokePaint.TarPieceLevel(op, N, N, i, k, fs * split / F, ft * split / F, i, k);
                                        lv[(k * F + ft) * N * F + i * F + fs] = l;
                                        pieceCover += l / (double)(F * F);
                                    }
                            }
                        int M = N * F;
                        // a cut runs along the edge between two lines of samples: the pairs (b, a)-(b+1, a) for a = ... in a row
                        for (int dir = 0; dir < 2; dir++)
                            for (int b = F; b < M - F - 1; b++)
                            {
                                int run = 0;
                                for (int a = F; a < M - F; a++)
                                {
                                    int p = dir == 0 ? a * M + b : b * M + a, q = dir == 0 ? a * M + b + 1 : (b + 1) * M + a;
                                    int d = Math.Abs(lv[p] - lv[q]);
                                    worstStep = Math.Max(worstStep, d);
                                    run = 3 * d > K ? run + 1 : 0;
                                    if (run / (double)F > worstCut) { worstCut = run / (double)F; worstAt = $"shape {shape} density {dens[di]}"; }
                                }
                            }
                        double trueCover = 0.0; int plume = 0;
                        for (int k = 1; k < N - 1; k++)
                            for (int i = 1; i < N - 1; i++)
                                if (op[k * N + i] > 0) { plume++; trueCover += Math.Min(1.0, op[k * N + i] / RM_SmokePaint.TarMaskAlpha) * K; }
                        double drift = Math.Abs(pieceCover - trueCover) / Math.Max(1, plume);
                        worstCellDrift = Math.Max(worstCellDrift, Math.Abs(cellCover - trueCover) / Math.Max(1, plume));
                        if (drift > worstCoverDrift) { worstCoverDrift = drift; worstCoverAt = $"shape {shape} density {dens[di]}: pieces {pieceCover / Math.Max(1, plume):F2}, cells {cellCover / Math.Max(1, plume):F2}, opacity {trueCover / Math.Max(1, plume):F2} levels a plume cell"; }
                    }
                Console.WriteLine($"  tar_mask edge: longest straight cut {worstCut:F2} cells ({worstAt}); limit 0.25; worst neighbour step {worstStep} of {K} levels; {fields} fields");
                Console.WriteLine($"  tar_mask edge: worst gap of the pieces' black from the tar opacity {worstCoverDrift:F3} levels a plume cell ({worstCoverAt}); limit 0.5 (a level's rounding); the cells' own worst {worstCellDrift:F3}; {fields} fields");
                TestRunner.AssertTrue(worstCut <= 0.25, $"the tar plume's edge has a straight cut {worstCut:F2} cells long ({worstAt})");
                TestRunner.AssertTrue(worstCoverDrift <= 0.5, $"the edge pieces' black misses the tar opacity by {worstCoverDrift:F3} levels a plume cell");
            });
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
