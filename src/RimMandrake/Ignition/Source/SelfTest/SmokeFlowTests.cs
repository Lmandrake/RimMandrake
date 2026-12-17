// Offline tests of the smoke's flow (RM_SmokePaint Flow*): his second look, 2026-12-05: the smoke sat "unchanging" and read
// as soot on the ground; he wants it "to change slowly and move". Item RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL:
// the paint gives a different layout for the same cell at two times far apart and the same layout at two close ticks.
// The layout read here is what the draw shows: the cloud quad (BlobAlphaUnderFlow) under the two panned sheets
// (FlowSheetAlpha x FlowAt), sampled 4 x 4 per cell. Every case prints its worst value, its limit and how many it read.
//
// The range (what the game can vary for this bar): the weather wind's strength (calm 0, the levels Ordinary 3, Gust 7,
// Gale 18, and any value between when a modded weather sets one) and bearing (any; every 15 degrees read); the cell's
// opacity (0 .. MaxAlpha 0.8, the paint's own range); where the cell lies on the map (0 .. 250, the largest map side);
// the game clock (any tick; game speed only changes how many ticks pass per frame; paused is 0 ticks). Left out: the
// frame rate and the GPU's sampling (the live check reads those), the material colour (the flow scales opacity only).
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class SmokeFlowTests
    {
        private static readonly double[] Strengths = { 0.0, 0.5, 3.0, 7.0, 18.0 };   // calm, a breath, the three wind levels

        private struct Pans { public double X0, Z0, X1, Z1; public long Tick; }

        /// <summary>Both sheets moved on `ticks` from the pans' own tick, as the game moves them frame by frame (a frame
        /// at 1x is one tick; the game hands FlowAdvance the ticks since the last frame).</summary>
        private static Pans Advance(Pans p, double vx, double vz, long ticks)
        {
            RM_SmokePaint.FlowAdvance(ref p.X0, ref p.Z0, 0, vx, vz, p.Tick, ticks);
            RM_SmokePaint.FlowAdvance(ref p.X1, ref p.Z1, 1, vx, vz, p.Tick, ticks);
            p.Tick += ticks;
            return p;
        }

        /// <summary>The opacity the draw shows at map point (x, z) of a cell of opacity a under pans p.</summary>
        private static double Shown(double a, double x, double z, Pans p)
        {
            double blob = RM_SmokePaint.BlobAlphaUnderFlow(a), s = RM_SmokePaint.FlowSheetAlpha(a);
            double n0 = RM_SmokePaint.FlowAt(0, x, z, p.X0, p.Z0), n1 = RM_SmokePaint.FlowAt(1, x, z, p.X1, p.Z1);
            return 1.0 - (1.0 - blob) * (1.0 - s * n0) * (1.0 - s * n1);
        }

        /// <summary>Mean and worst |change| of the shown opacity over a block of cells (4 x 4 samples a cell) between pans.</summary>
        private static void Change(double a, int x0, int z0, int cells, Pans p, Pans q, out double mean, out double worst, out int n, int per = 4)
        {
            double sum = 0.0; worst = 0.0; n = 0;
            for (int cz = 0; cz < cells; cz++)
                for (int cx = 0; cx < cells; cx++)
                    for (int sz = 0; sz < per; sz++)
                        for (int sx = 0; sx < per; sx++)
                        {
                            double x = x0 + cx + (sx + 0.5) / per, z = z0 + cz + (sz + 0.5) / per;
                            double d = Math.Abs(Shown(a, x, z, p) - Shown(a, x, z, q));
                            sum += d; if (d > worst) worst = d; n++;
                        }
            mean = sum / n;
        }

        public static void Run(TestRunner t)
        {
            const double A = 0.5;    // a mid plume cell (the paint's range is 0 .. MaxAlpha 0.8)

            // Close ticks: one tick at 1x is one frame. The paint's own smallest step is one of its Levels (MaxAlpha /
            // Levels = 0.05 opacity); a cell whose opacity moves less than half a level in a tick cannot read as flicker.
            // At every wind the change in one tick is a pure translation (the next case), so a fast wind moves the billows
            // fast rather than re-rolling them; the half-level bar holds for the winds a fire burns in (calm .. Gust 7).
            t.RunCase("smoke_flow/close_ticks_show_the_same_layout", () =>
            {
                double bar = 0.5 * RM_SmokePaint.MaxAlpha / RM_SmokePaint.Levels, worstAll = 0.0; string at = ""; int read = 0;
                foreach (double s in Strengths)
                {
                    if (s > 7.0) continue;
                    for (int b = 0; b < 360; b += 15)
                    {
                        var w = new WindSample(s, b);
                        var p = Advance(default(Pans), w.Vx, w.Vy, 12345);
                        var q = Advance(p, w.Vx, w.Vy, 1);
                        Change(A, 37, 91, 6, p, q, out _, out double worst, out int n);
                        read += n;
                        if (worst > worstAll) { worstAll = worst; at = $"strength {s} bearing {b}"; }
                    }
                }
                Console.WriteLine($"  smoke_flow close ticks: worst one-tick change {worstAll:F4} at {at}; limit {bar:F4}; {read} samples");
                TestRunner.AssertTrue(worstAll <= bar, $"one tick changed a cell by {worstAll:F4} at {at} (limit half a paint level {bar:F4})");
            });

            // Neighbouring ticks never re-roll: the shown smoke after one tick is the smoke before it, moved downwind by the
            // pan's step (any wind, any speed). Read at every bearing and strength, at a pan that has wrapped many times.
            t.RunCase("smoke_flow/a_tick_moves_the_billows_downwind_never_rerolls_them", () =>
            {
                double worst = 0.0; string at = ""; int read = 0;
                foreach (double s in Strengths)
                    for (int b = 0; b < 360; b += 15)
                    {
                        var w = new WindSample(s, b);
                        var p = Advance(default(Pans), w.Vx, w.Vy, 98765);
                        for (int layer = 0; layer < 2; layer++)
                        {
                            double px = layer == 0 ? p.X0 : p.X1, pz = layer == 0 ? p.Z0 : p.Z1, qx = px, qz = pz;
                            RM_SmokePaint.FlowAdvance(ref qx, ref qz, layer, w.Vx, w.Vy, p.Tick, 3);
                            double tile = RM_SmokePaint.FlowTileCells[layer];
                            double dx = Wrapped(qx - px, tile), dz = Wrapped(qz - pz, tile);
                            for (int i = 0; i < 40; i++)
                            {
                                double x = 3.1 + i * 5.37, z = 200.0 - i * 4.13;
                                double before = RM_SmokePaint.FlowAt(layer, x, z, px, pz);
                                double after = RM_SmokePaint.FlowAt(layer, x + dx, z + dz, qx, qz);
                                double d = Math.Abs(after - before); read++;
                                if (d > worst) { worst = d; at = $"strength {s} bearing {b} layer {layer}"; }
                            }
                            // downwind: the step's direction lies within the layer's skew of the wind (calm: any)
                            if (s * RM_SmokePaint.FlowCellsPerTickPerStrength * RM_SmokePaint.FlowSpeedShare[layer] >= RM_SmokePaint.FlowCalmCellsPerTick)
                            {
                                double along = (dx * w.Vx + dz * w.Vy) / (Math.Sqrt(dx * dx + dz * dz) * w.Strength);
                                TestRunner.AssertTrue(along >= Math.Cos((RM_SmokePaint.FlowSkewDeg[layer] + RM_SmokePaint.FlowMeanderDeg[layer] + 0.01) * Math.PI / 180.0),
                                    $"layer {layer} at strength {s} bearing {b} moved off the wind (cos {along:F3})");
                            }
                        }
                    }
                Console.WriteLine($"  smoke_flow translation: worst mismatch {worst:E2} at {at}; limit 1e-9; {read} samples");
                TestRunner.AssertTrue(worst <= 1e-9, $"a tick re-rolled the sheet by {worst:E2} at {at}");
            });

            // Far apart: the same cell shows a different layout. The yardstick is the sheets' own spread: the mean change
            // between two unrelated layouts (pans a half tile apart on both sheets). Far = 2500 ticks (one in-game hour, 42 s
            // at 1x) and on, every 97 ticks to a day, at every wind. Two wrapped pans come back near their start now and
            // then (any repeating texture does), so the bar has two parts. (1) A near return (under half the unrelated
            // change) is rare: at most 1% of far pairs, so a player who looks twice almost never sees the layout back.
            // (2) The layout never comes back closer than a quarter of the unrelated change: no loop. The old static paint
            // read 0 on both; a straight pan (no meander) under a steady wind along x or a diagonal read 0.116 and 1.16%
            // (this case, 2026-12-05, before the meander): both fail here.
            t.RunCase("smoke_flow/far_ticks_show_a_different_layout", () =>
            {
                var half = new Pans { X0 = 3.0, Z0 = 3.0, X1 = 4.5, Z1 = 4.5 };
                Change(A, 37, 91, 18, default(Pans), half, out double unrelated, out _, out _);
                Change(A, 37, 91, 18, default(Pans), new Pans { X0 = 3.0, Z0 = 3.0 }, out double only0, out _, out _);
                Change(A, 37, 91, 18, default(Pans), new Pans { X1 = 4.5, Z1 = 4.5 }, out double only1, out _, out _);
                Console.WriteLine($"  smoke_flow far ticks: one sheet re-laid: sheet 0 {only0 / unrelated:F3}, sheet 1 {only1 / unrelated:F3} of unrelated");
                double worstWatch = double.MaxValue, worstDay = double.MaxValue; string atWatch = "", atDay = ""; int read = 0, pairs = 0, near = 0;
                foreach (double s in Strengths)
                    for (int b = 0; b < 360; b += 15)
                    {
                        var w = new WindSample(s, b);
                        var p = Advance(default(Pans), w.Vx, w.Vy, 777);
                        var q = Advance(p, w.Vx, w.Vy, 2500);
                        for (long dt = 2500; dt <= 60000; dt += 97, q = Advance(q, w.Vx, w.Vy, 97))
                        {
                            Change(A, 37, 91, 12, p, q, out double mean, out _, out int n, 2);
                            read += n; pairs++;
                            double share = mean / unrelated;
                            if (share < 0.5) near++;
                            if (dt <= 7500 && share < worstWatch) { worstWatch = share; atWatch = $"strength {s} bearing {b} after {dt} ticks"; }
                            if (share < worstDay) { worstDay = share; atDay = $"strength {s} bearing {b} after {dt} ticks"; }
                        }
                    }
                double nearShare = (double)near / pairs;
                Console.WriteLine($"  smoke_flow far ticks: unrelated-layout change {unrelated:F4}; worst share {worstDay:F3} at {atDay} (limit 0.25); worst in 2500..7500 {worstWatch:F3} at {atWatch}; near returns {near}/{pairs} = {nearShare:P2} (limit 1%); {read} samples");
                TestRunner.AssertTrue(unrelated > 0.02, $"the sheets barely vary ({unrelated:F4}): nothing to see move");
                TestRunner.AssertTrue(worstDay >= 0.25, $"the layout came back to {1 - worstDay:P0} of itself at {atDay}");
                TestRunner.AssertTrue(nearShare <= 0.01, $"the layout came back near itself in {nearShare:P2} of far pairs");
            });

            t.RunCase("smoke_flow/paused_holds_still", () =>
            {
                double x = 1.25, z = 4.5;
                RM_SmokePaint.FlowAdvance(ref x, ref z, 0, 18.0, 0.0, 5000, 0);
                RM_SmokePaint.FlowAdvance(ref x, ref z, 1, 18.0, 0.0, 5000, -5);
                Console.WriteLine($"  smoke_flow paused: pan ({x}, {z}) after 0 and -5 ticks; limit (1.25, 4.5); 2 cases");
                TestRunner.AssertTrue(x == 1.25 && z == 4.5, $"a paused game moved the pan to ({x}, {z})");
            });

            // Calm smoke still churns: both sheets move at the floor, in different directions.
            t.RunCase("smoke_flow/calm_smoke_still_churns", () =>
            {
                // every tick moves each sheet at the floor speed; over 1000 ticks the meander bends the path but the sheet
                // still gets on (net at least cos(meander) of the path), and the two sheets go different ways
                double worstStep = 0.0, floor = RM_SmokePaint.FlowCalmCellsPerTick; var p = default(Pans);
                for (int i = 0; i < 1000; i++)
                {
                    var q = Advance(p, 0.0, 0.0, 1);
                    double d = Math.Sqrt(Wrapped(q.X0 - p.X0, 6) * Wrapped(q.X0 - p.X0, 6) + Wrapped(q.Z0 - p.Z0, 6) * Wrapped(q.Z0 - p.Z0, 6));
                    worstStep = Math.Max(worstStep, Math.Abs(d - floor));
                    p = q;
                }
                double net = Math.Sqrt(Wrapped(p.X0, 6) * Wrapped(p.X0, 6) + Wrapped(p.Z0, 6) * Wrapped(p.Z0, 6));
                double want = 1000 * floor * Math.Cos(RM_SmokePaint.FlowMeanderDeg[0] * Math.PI / 180.0);
                Console.WriteLine($"  smoke_flow calm: worst one-tick speed gap {worstStep:E2} (limit 1e-9, 1000 ticks); layer 0 net {net:F3} cells in 1000 ticks (limit >= {want:F3}); layers ({p.X0:F2},{p.Z0:F2}) ({p.X1:F2},{p.Z1:F2})");
                TestRunner.AssertTrue(worstStep <= 1e-9, $"calm layer 0 stepped off the floor speed by {worstStep:E2}");
                TestRunner.AssertTrue(net >= want, $"calm layer 0 got {net:F3} cells in 1000 ticks, want {want:F3}");
                TestRunner.AssertTrue(Math.Abs(p.X0 - p.X1) + Math.Abs(p.Z0 - p.Z1) > 0.5, "calm layers move together");
            });

            // The tile repeats with no seam: a sample a whole tile away is the same, and the texture's wrap edge is no
            // steeper than its inside.
            t.RunCase("smoke_flow/the_sheets_tile_with_no_seam", () =>
            {
                double worstRepeat = 0.0, worstSeam = 0.0, worstInside = 0.0; int n = RM_SmokePaint.FlowTexSize, read = 0;
                for (int layer = 0; layer < 2; layer++)
                {
                    double[] tex = RM_SmokePaint.FlowNoise(layer); double tile = RM_SmokePaint.FlowTileCells[layer];
                    for (int i = 0; i < 200; i++)
                    {
                        double x = i * 1.37, z = i * 0.61;
                        worstRepeat = Math.Max(worstRepeat, Math.Abs(RM_SmokePaint.FlowAt(layer, x, z, 0.7, 1.9) - RM_SmokePaint.FlowAt(layer, x + 3 * tile, z - tile, 0.7, 1.9)));
                        read++;
                    }
                    for (int v = 0; v < n; v++)
                        for (int u = 0; u < n; u++)
                        {
                            double d = Math.Abs(tex[v * n + u] - tex[v * n + (u + 1) % n]), e = Math.Abs(tex[v * n + u] - tex[((v + 1) % n) * n + u]);
                            if (u == n - 1) worstSeam = Math.Max(worstSeam, d); else worstInside = Math.Max(worstInside, d);
                            if (v == n - 1) worstSeam = Math.Max(worstSeam, e); else worstInside = Math.Max(worstInside, e);
                        }
                }
                Console.WriteLine($"  smoke_flow tiling: worst repeat gap {worstRepeat:E2} (limit 1e-9, {read} points); seam step {worstSeam:F4} vs inside step {worstInside:F4} (limit: seam <= inside)");
                TestRunner.AssertTrue(worstRepeat <= 1e-9, $"a tile away the sheet differs by {worstRepeat:E2}");
                TestRunner.AssertTrue(worstSeam <= worstInside, $"the wrap edge steps {worstSeam:F4}, more than inside {worstInside:F4}");
            });

            // The flow moves the smoke's shading, never its amount: over a whole repeat (18 x 18 cells, both tiles), the
            // mean shown opacity is the cell's opacity. Limit: a quarter of a paint level (0.0125): less than the eye reads.
            t.RunCase("smoke_flow/the_flow_keeps_the_cells_opacity", () =>
            {
                double bar = 0.25 * RM_SmokePaint.MaxAlpha / RM_SmokePaint.Levels, worst = 0.0, worstA = 0.0, minBlob = 1.0; int read = 0;
                for (double a = 0.02; a <= RM_SmokePaint.MaxAlpha + 1e-9; a += 0.02)
                {
                    double sum = 0.0; int n = 0;
                    for (int z = 0; z < 18 * 8; z++)
                        for (int x = 0; x < 18 * 8; x++) { sum += Shown(a, (x + 0.5) / 8.0, (z + 0.5) / 8.0, default(Pans)); n++; }
                    read += n;
                    double d = Math.Abs(sum / n - a);
                    if (d > worst) { worst = d; worstA = a; }
                    minBlob = Math.Min(minBlob, RM_SmokePaint.BlobAlphaUnderFlow(a));
                }
                Console.WriteLine($"  smoke_flow opacity kept: worst mean gap {worst:F4} at a {worstA:F2}; limit {bar:F4}; {read} samples; least blob alpha {minBlob:F4}");
                TestRunner.AssertTrue(worst <= bar, $"the flow changed a cell's mean opacity by {worst:F4} at a {worstA:F2}");
                TestRunner.AssertTrue(minBlob > 0.0, "a cloud quad went fully clear under the sheets");
                TestRunner.AssertTrue(RM_SmokePaint.BlobAlphaUnderFlow(0.0) == 0.0, "no smoke drew a cloud");
            });

            // Run 12 Station 9 (t02 blast smoke straight vertical edge): the base cloud quad texture must feather
            // smoothly to 0 alpha on every border texel with no steep vertical cutoff like vanilla GasCloudThickA.
            t.RunCase("smoke_flow/cloud_texture_feathers_smoothly_to_transparent_border", () =>
            {
                int n = RM_SmokePaint.CloudTexSize;
                double[] alpha = RM_SmokePaint.CloudAlpha();
                TestRunner.AssertEqual(n * n, alpha.Length, "cloud alpha table matches CloudTexSize^2");
                double borderMax = 0.0, sum = 0.0, peak = 0.0, worstRimStep = 0.0;
                double half = (n - 1) * 0.5;
                for (int y = 0; y < n; y++)
                    for (int x = 0; x < n; x++)
                    {
                        double a = alpha[y * n + x];
                        sum += a;
                        if (a > peak) peak = a;
                        if (x == 0 || x == n - 1 || y == 0 || y == n - 1) borderMax = Math.Max(borderMax, a);
                        double r = Math.Sqrt(((x - half) / half) * ((x - half) / half) + ((y - half) / half) * ((y - half) / half));
                        if (r >= 0.65 && x + 8 < n)
                            worstRimStep = Math.Max(worstRimStep, Math.Abs(alpha[y * n + x + 8] - a));
                        if (r >= 0.65 && y + 8 < n)
                            worstRimStep = Math.Max(worstRimStep, Math.Abs(alpha[(y + 8) * n + x] - a));
                    }
                double mean = sum / alpha.Length;
                Console.WriteLine($"  smoke cloud tex: borderMax {borderMax:F4}, peak {peak:F3}, mean {mean:F3}, max 8px rim step {worstRimStep:F3}");
                TestRunner.AssertTrue(borderMax == 0.0, $"cloud border texel must be 0 alpha so clamped quads never cut off (got {borderMax:F4})");
                TestRunner.AssertTrue(mean >= 0.19 && mean <= 0.29, $"cloud mean alpha {mean:F3} stays balanced with vanilla GasCloudThickA (~0.235)");
                TestRunner.AssertTrue(peak >= 0.45 && peak <= 0.65, $"cloud peak alpha {peak:F3} stays soft and billowy");
                TestRunner.AssertTrue(worstRimStep <= 0.16, $"cloud rim alpha jumped {worstRimStep:F3} over 8 px (straight-edge cutoff risk)");
            });
        }

        /// <summary>A pan step, unwrapped: the shortest signed move between two wrapped pans of one tile.</summary>
        private static double Wrapped(double d, double tile)
        {
            d %= tile;
            if (d > tile / 2) d -= tile;
            if (d < -tile / 2) d += tile;
            return d;
        }
    }
}
