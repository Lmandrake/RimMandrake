using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using RimMandrake.Shared.PowderEdge;
using K = RimMandrake.Shared.PowderEdge.RM_PowderEdgeKernel;

// The powder edge's offline self-test. Reads the numbers the Python reference wrote (the look that was judged) and
// checks the C# against them; then checks what the owner asked of the edge. Exit 0 = all pass.
internal static class Program
{
    private static int fails, checks;

    private static void Check(bool ok, string what)
    {
        checks++;
        if (!ok) { fails++; Console.WriteLine("FAIL " + what); }
    }

    /// <summary>The test's stand-in for a picture: solid in a pattern both languages compute alike.</summary>
    private sealed class Pattern : K.IOpaque
    {
        public bool At(double x, double z)
        {
            int a = (int)Math.Floor(x * 5.0), b = (int)Math.Floor(z * 7.0);
            return (((a + b) % 3) + 3) % 3 != 0;
        }
    }

    private const int ManySeeds = 2000;

    /// <summary>A round-topped thing w wide and h high.</summary>
    private sealed class Dome : K.IOpaque
    {
        public double w, h;
        public bool At(double x, double z)
        {
            double q = 2 * x / w - 1, t = z / h;
            return z >= 0 && t <= 1 && q * q + t * t * t * t <= 1;
        }
    }

    /// <summary>A rib cage: ribs with gaps, and a ledge that ends a third of the way up.</summary>
    private sealed class Ribs : K.IOpaque
    {
        public bool At(double x, double z)
        {
            if (x < 0 || x > 3 || z < 0 || z > 1.6) return false;
            if (z < 0.4) return x > 0.3 && x < 2.2;
            return x - Math.Floor(x / 0.5) * 0.5 < 0.22;
        }
    }

    /// <summary>A cactus: a trunk 0.55 of a cell wide under arms 1.4 cells wide.</summary>
    private sealed class Trunk : K.IOpaque
    {
        public bool At(double x, double z) { return z >= 0 && z <= 1.8 && (z < 0.7 ? Math.Abs(x - 0.65) < 0.275 : x >= 0 && x <= 1.4); }
    }

    private static double D(string s) { return double.Parse(s, CultureInfo.InvariantCulture); }

    private static int Main(string[] args)
    {
        double[] xs = new double[K.MaxPoints], zs = new double[K.MaxPoints], th = new double[K.MaxPoints];
        bool[] cov = new bool[K.MaxPoints];
        double[] full = new double[K.MaxPoints];
        int compared = 0;
        double worst = 0.0;
        foreach (string line in File.ReadAllLines(args[0]))
        {
            string[] f = line.Split(' ');
            if (f[0] == "O")
            {
                // O seed x phase churn style width value
                double v = K.Offset(int.Parse(f[1]), D(f[2]), D(f[3]), D(f[4]), int.Parse(f[5]), D(f[6]));
                worst = Math.Max(worst, Math.Abs(v - D(f[7]))); compared++;
            }
            else if (f[0] == "E")
            {
                // E xl xr z0 seed phase churn wind style mask contL contR bcx bhalf brise solidWidth zTop calm most n then n * (z thick)
                K.Request r = new K.Request { xLeft = D(f[1]), xRight = D(f[2]), z0 = D(f[3]), seed = int.Parse(f[4]), phase = D(f[5]), churn = D(f[6]),
                    wind = D(f[7]), style = int.Parse(f[8]), continuesLeft = f[10] == "1", continuesRight = f[11] == "1",
                    bowlCx = D(f[12]), bowlHalf = D(f[13]), bowlRise = D(f[14]),
                    solidWidth = D(f[15]), zTop = D(f[16]), calm = f[17] == "1", most = int.Parse(f[18]) };
                int n = K.BuildEdge(ref r, f[9] == "1" ? new Pattern() : null, xs, zs, th, cov, full);
                Check(n == int.Parse(f[19]), "edge point count " + n + " vs " + f[19]);
                for (int i = 0; i < n && 20 + i * 2 + 1 < f.Length; i++)
                {
                    worst = Math.Max(worst, Math.Abs(zs[i] - D(f[20 + i * 2])));
                    worst = Math.Max(worst, Math.Abs(th[i] - D(f[21 + i * 2])));
                    compared++;
                }
            }
        }
        Check(compared > 2000, "the reference's numbers were read (" + compared + ")");
        Check(worst < 1e-9, "the C# equals the reference (worst difference " + worst.ToString("E2") + ")");

        // what the owner asked: not a razor-flat line
        K.Request q = new K.Request { xLeft = 10.0, xRight = 13.0, z0 = 5.0, seed = 4242, phase = 0.5, style = K.Sand };
        int np = K.BuildEdge(ref q, null, xs, zs, th, cov, full);
        double lo = double.MaxValue, hi = double.MinValue;
        for (int i = 0; i < np; i++) { lo = Math.Min(lo, zs[i]); hi = Math.Max(hi, zs[i]); }
        Check(hi - lo > 0.08, "a sand edge 3 cells long is uneven by more than 0.08 of a cell (" + (hi - lo).ToString("F3") + ")");
        Check(hi - lo < 0.60, "and by less than 0.6 of a cell (" + (hi - lo).ToString("F3") + ")");
        // the same thing keeps its edge; another thing has another
        double[] z2 = new double[K.MaxPoints];
        K.BuildEdge(ref q, null, xs, z2, th, cov, full);
        bool same = true; for (int i = 0; i < np; i++) same &= z2[i] == zs[i];
        Check(same, "the same thing at the same depth has the same edge");
        K.Request q2 = q; q2.seed = 4243;
        K.BuildEdge(ref q2, null, xs, z2, th, cov, full);
        double diff = 0; for (int i = 0; i < np; i++) diff = Math.Max(diff, Math.Abs(z2[i] - zs[i]));
        Check(diff > 0.03, "another thing has another edge (" + diff.ToString("F3") + ")");
        // it moves with the powder: MANY seeds, every style, things of every size, and a wall. As the powder rises one redraw
        // step (Moving Dunes: 0.05 of depth, about 0.06 of a cell of cover, 0.0225 along a wall) no point of the edge sinks,
        // and none rises more than three times as far as the level line.
        foreach (string kind in new[] { "large", "small", "coin", "ribs", "trunk", "wall" })
        {
            double slow = double.MaxValue, fast = double.MinValue; int slowSeed = 0, fastSeed = 0;
            double stepUp = kind == "wall" ? 0.0225 : 0.06, from = kind == "wall" ? 0.03 : 0.05, to = kind == "wall" ? 0.45 : kind == "coin" ? 0.30 : kind == "small" ? 0.50 : 1.0;
            double w = kind == "small" ? 0.8 : kind == "coin" ? 0.4 : kind == "trunk" ? 1.4 : 3.0, tall = kind == "small" ? 0.75 : kind == "coin" ? 0.4 : 1.6;
            K.IOpaque solid = kind == "ribs" ? new Ribs() : kind == "trunk" ? new Trunk() : kind == "small" || kind == "coin" ? new Dome { w = w, h = tall } : (K.IOpaque)null;
            for (int sd = 0; sd < ManySeeds; sd++)
            {
                double[] before = null; double[] thBefore = new double[K.MaxPoints];
                for (double lv = from; lv <= to; lv += stepUp)
                {
                    K.Request qm = new K.Request { xLeft = 0, xRight = w, z0 = lv, phase = lv, seed = sd * 7919 + 13, style = sd % 5 == 3 ? K.Snow : sd % 5 == 4 ? K.Ash : K.Sand,
                        wind = kind == "wall" ? 0.0 : (sd % 3 - 1) * 0.8, solidWidth = w, zTop = tall, calm = kind == "wall" };
                    int nm = K.BuildEdge(ref qm, solid, xs, z2, th, cov, full);
                    if (before != null)
                        for (int i = 0; i < nm; i++)
                        {
                            if (th[i] < 0.9 || thBefore[i] < 0.9) continue;
                            double v = (z2[i] - before[i]) / stepUp;
                            if (v < slow) { slow = v; slowSeed = sd; }
                            if (v > fast) { fast = v; fastSeed = sd; }
                        }
                    before = (double[])z2.Clone(); thBefore = (double[])th.Clone();
                }
            }
            string who = kind + ", " + ManySeeds + " seeds";
            Check(slow >= 0.0, "while the powder rises no point of the edge sinks (" + who + ": slowest " + slow.ToString("F2") + " of the level line, seed " + slowSeed + ")");
            Check(fast <= 3.0, "nor rises more than three times as far as the level line (" + who + ": fastest " + fast.ToString("F2") + ", seed " + fastSeed + ")");
            Console.WriteLine("MOTION " + who + ": " + slow.ToString("F2") + " to " + fast.ToString("F2") + " of the level line's own rise");
        }
        // a small thing has a small edge: uneven, but never more than a share of what stands out, with shorter waves
        {
            double worstShare = 0, flattest = double.MaxValue, bigUneven = 0, smallUneven = 0;
            for (int sd = 0; sd < ManySeeds; sd++)
            {
                double tall = 0.75, lv = 0.45, w = 0.8;
                K.Request qi = new K.Request { xLeft = 0, xRight = w, z0 = lv, phase = lv, seed = sd * 104729 + 5, style = K.Sand, solidWidth = w, zTop = tall };
                int ni = K.BuildEdge(ref qi, new Dome { w = w, h = tall }, xs, z2, th, cov, full);
                double a0 = double.MaxValue, a1 = double.MinValue;
                for (int i = 0; i < ni; i++) if (th[i] > 0.9) { a0 = Math.Min(a0, z2[i]); a1 = Math.Max(a1, z2[i]); }
                worstShare = Math.Max(worstShare, (a1 - lv) / (tall - lv)); flattest = Math.Min(flattest, a1 - a0); smallUneven += a1 - a0;
                K.Request ql = new K.Request { xLeft = 0, xRight = 3.0, z0 = lv, phase = lv, seed = sd * 104729 + 5, style = K.Sand, solidWidth = 3.0, zTop = 2.0 };
                int nl = K.BuildEdge(ref ql, null, xs, z2, th, cov, full);
                a0 = double.MaxValue; a1 = double.MinValue;
                for (int i = 0; i < nl; i++) { a0 = Math.Min(a0, z2[i]); a1 = Math.Max(a1, z2[i]); }
                bigUneven += a1 - a0;
            }
            Check(worstShare < 0.65, "the edge of an item leaves a third of what stands out in sight (it climbs at most " + worstShare.ToString("F2") + " of it, " + ManySeeds + " seeds)");
            Check(flattest > 0.03, "and no item has a level line (the flattest is uneven by " + flattest.ToString("F3") + " of a cell)");
            Check(smallUneven < 0.65 * bigUneven, "an item's edge is lower than a wreck's (mean " + (smallUneven / ManySeeds).ToString("F3") + " against " + (bigUneven / ManySeeds).ToString("F3") + ")");
            // ... and is broken by slumps: not one smooth round bottom (turns of more than a pixel and a half of a 128-pixel cell)
            double turns = 0;
            for (int sd = 0; sd < ManySeeds; sd++)
            {
                K.Request qk = new K.Request { xLeft = 0, xRight = 1.4, z0 = 0.3, phase = 0.3, seed = sd * 7919 + 3, style = K.Sand, solidWidth = 1.4, zTop = 1.8 };
                K.IOpaque foot = new Trunk();
                int nk = K.BuildEdge(ref qk, foot, xs, z2, th, cov, full);
                double low1 = double.NaN, hi1 = 0; int way = 0;
                for (int i = 0; i < nk; i++)
                {
                    if (!foot.At(xs[i], z2[i])) continue;
                    if (double.IsNaN(low1)) { low1 = hi1 = z2[i]; continue; }
                    low1 = Math.Min(low1, z2[i]); hi1 = Math.Max(hi1, z2[i]);
                    if (way <= 0 && z2[i] > low1 + 0.012) { if (way < 0) turns++; way = 1; hi1 = z2[i]; }
                    else if (way >= 0 && z2[i] < hi1 - 0.012) { if (way > 0) turns++; way = -1; low1 = z2[i]; }
                }
            }
            Check(turns / ManySeeds > 1.2, "a cactus's edge turns up and down, not one smooth bow (" + (turns / ManySeeds).ToString("F2") + " turns in half a cell)");
            Check(K.Columns(0.8, K.WideShare(0.8), 0) >= 15, "and is drawn finer (" + K.Columns(0.8, K.WideShare(0.8), 0) + " columns on 0.8 of a cell)");
        }
        // the edge fits what meets the powder: under wide arms a narrow trunk is not cut off on a slant
        {
            double slant = 0, mean = 0;
            for (int sd = 0; sd < ManySeeds; sd++)
            {
                K.Request qp = new K.Request { xLeft = 0, xRight = 1.4, z0 = 0.3, phase = 0.3, seed = sd * 7919 + 3, style = K.Sand, solidWidth = 1.4, zTop = 1.8 };
                K.IOpaque trunk = new Trunk();
                int ni = K.BuildEdge(ref qp, trunk, xs, z2, th, cov, full);
                double a0 = double.MaxValue, a1 = double.MinValue, zl = double.NaN, zr2 = 0;
                for (int i = 0; i < ni; i++)
                {
                    if (!trunk.At(xs[i], z2[i])) continue;
                    if (double.IsNaN(zl)) zl = z2[i];
                    zr2 = z2[i]; a0 = Math.Min(a0, zr2); a1 = Math.Max(a1, zr2);
                }
                slant = Math.Max(slant, Math.Abs(zr2 - zl) / 0.55); mean += (a1 - a0) / 0.55 / ManySeeds;
            }
            Check(slant < 0.25, "one side of a narrow trunk is not cut much lower than the other (worst " + slant.ToString("F2") + " of the trunk's width; uneven by " + mean.ToString("F2") + ", " + ManySeeds + " seeds)");
            Check(mean > 0.06, "and its edge is not level");
        }
        // a wall's edge is calm: rounded and low, no sharp peak
        {
            double steep = 0, bend = 0, uneven = 0, flat = double.MaxValue;
            for (int sd = 0; sd < ManySeeds; sd++)
            {
                K.Request qk = new K.Request { xLeft = 0, xRight = 4.0, z0 = 0.3, phase = 0.3, seed = sd * 31 + 7, style = K.Sand, calm = true };
                int nk = K.BuildEdge(ref qk, null, xs, z2, th, cov, full);
                double a0 = double.MaxValue, a1 = double.MinValue, dx = xs[1] - xs[0];
                for (int i = 0; i < nk; i++)
                {
                    a0 = Math.Min(a0, z2[i]); a1 = Math.Max(a1, z2[i]);
                    if (i > 0) steep = Math.Max(steep, Math.Abs(z2[i] - z2[i - 1]) / dx);
                    if (i > 1) bend = Math.Max(bend, Math.Abs(z2[i] - 2 * z2[i - 1] + z2[i - 2]) / dx);
                }
                uneven = Math.Max(uneven, a1 - a0); flat = Math.Min(flat, a1 - a0);
            }
            Check(steep < 0.40, "a wall's edge is never steeper than 22 degrees (" + steep.ToString("F2") + ")");
            Check(bend < 0.12, "and has no sharp peak (the most it bends at a point " + bend.ToString("F3") + ")");
            Check(uneven < 0.34 && flat > 0.02, "it is low, and no wall 4 cells long has a level line (" + flat.ToString("F3") + " to " + uneven.ToString("F3") + " of a cell)");
        }
        // ash is flatter than sand
        K.Request qa = q; qa.style = K.Ash;
        K.BuildEdge(ref qa, null, xs, z2, th, cov, full);
        double alo = double.MaxValue, ahi = double.MinValue;
        for (int i = 0; i < np; i++) { alo = Math.Min(alo, z2[i]); ahi = Math.Max(ahi, z2[i]); }
        Check(ahi - alo < (hi - lo) * 0.5, "ash is flatter than sand (" + (ahi - alo).ToString("F3") + " against " + (hi - lo).ToString("F3") + ")");
        // snow is rounder: its steepest step is gentler than sand's
        K.Request qs = q; qs.style = K.Snow;
        K.BuildEdge(ref qs, null, xs, z2, th, cov, full);
        double steepSand = 0, steepSnow = 0;
        for (int i = 2; i + 3 < np; i++) { steepSand = Math.Max(steepSand, Math.Abs(zs[i + 1] - zs[i])); steepSnow = Math.Max(steepSnow, Math.Abs(z2[i + 1] - z2[i])); }
        Check(steepSnow < steepSand, "snow is rounder than sand (steepest step " + steepSnow.ToString("F3") + " against " + steepSand.ToString("F3") + ")");
        // the wind banks it: with the wind from the right, the right end stands higher than with the wind from the left
        K.Request qw = q; qw.wind = 1.0; K.Request qv = q; qv.wind = -1.0;
        double[] zr = new double[K.MaxPoints];
        K.BuildEdge(ref qw, null, xs, z2, th, cov, full); K.BuildEdge(ref qv, null, xs, zr, th, cov, full);
        Check(z2[np - 6] > zr[np - 6] + 0.05 && z2[5] < zr[5] - 0.05, "the wind banks the powder higher on its side");
        // lower round a sharp edge: the ends of a lone thing stand lower than they would in a row
        K.Request qc = q; qc.continuesLeft = qc.continuesRight = true;
        K.BuildEdge(ref qc, null, xs, z2, th, cov, full);
        Check(zs[0] < z2[0] - 0.02 && zs[np - 1] < z2[np - 1] - 0.02, "the edge sinks toward the ends of a lone thing");
        // the cut keeps exactly what stands above the edge: areas agree with a fine count
        double[] qx = { 10.0, 10.0, 13.0, 13.0 }, qz = { 4.2, 6.2, 6.2, 4.2 };
        double[] ox = new double[K.MaxPoints * K.MaxCorners], oz = new double[K.MaxPoints * K.MaxCorners];
        int[] counts = new int[K.MaxPoints];
        double[] s1 = new double[K.MaxCorners], s2 = new double[K.MaxCorners], s3 = new double[K.MaxCorners], s4 = new double[K.MaxCorners];
        np = K.BuildEdge(ref q, null, xs, zs, th, cov, full);
        K.CutAbove(qx, qz, xs, zs, np, ox, oz, counts, s1, s2, s3, s4);
        double area = 0;
        for (int c = 0; c + 1 < np; c++)
        {
            int m = counts[c];
            for (int k = 0; k < m; k++)
            {
                int j = (k + 1) % m;
                area += ox[c * K.MaxCorners + k] * oz[c * K.MaxCorners + j] - ox[c * K.MaxCorners + j] * oz[c * K.MaxCorners + k];
            }
        }
        area = Math.Abs(area) * 0.5;
        double want = 0;
        for (int c = 0; c + 1 < np; c++) want += (xs[c + 1] - xs[c]) * (6.2 - (zs[c] + zs[c + 1]) * 0.5);
        Check(Math.Abs(area - want) < 1e-9, "the cut keeps what stands above the edge (area " + area.ToString("F6") + " against " + want.ToString("F6") + ")");
        // a picture turned by 40 degrees is cut too, and nothing of it is kept below the edge
        double an = 40.0 * Math.PI / 180.0, cs = Math.Cos(an), sn = Math.Sin(an);
        double[] lx = { -1.5, -1.5, 1.5, 1.5 }, lz = { -1.0, 1.0, 1.0, -1.0 };
        for (int k = 0; k < 4; k++) { qx[k] = 11.5 + lx[k] * cs + lz[k] * sn; qz[k] = 5.0 - lx[k] * sn + lz[k] * cs; }
        K.Request qt = q; qt.xLeft = Math.Min(Math.Min(qx[0], qx[1]), Math.Min(qx[2], qx[3])); qt.xRight = Math.Max(Math.Max(qx[0], qx[1]), Math.Max(qx[2], qx[3]));
        np = K.BuildEdge(ref qt, null, xs, zs, th, cov, full);
        K.CutAbove(qx, qz, xs, zs, np, ox, oz, counts, s1, s2, s3, s4);
        bool below = false; int kept = 0;
        for (int c = 0; c + 1 < np; c++)
        {
            for (int k = 0; k < counts[c]; k++)
            {
                double x = ox[c * K.MaxCorners + k], z = oz[c * K.MaxCorners + k];
                double t = (x - xs[c]) / (xs[c + 1] - xs[c]);
                if (z < zs[c] + (zs[c + 1] - zs[c]) * t - 1e-9) below = true;
                kept++;
            }
        }
        Check(kept > 20 && !below, "a turned picture is cut at the edge and keeps nothing below it (" + kept + " corners)");

        // the cost of one cut: a picture 3 cells wide, the edge and the cut
        Stopwatch sw = Stopwatch.StartNew();
        const int Runs = 20000;
        for (int k = 0; k < Runs; k++)
        {
            K.Request rr = q; rr.seed = k;
            int pts = K.BuildEdge(ref rr, null, xs, zs, th, cov, full);
            K.CutAbove(qx, qz, xs, zs, pts, ox, oz, counts, s1, s2, s3, s4);
        }
        sw.Stop();
        double us = sw.Elapsed.TotalMilliseconds * 1000.0 / Runs;
        Console.WriteLine("COST one cut of a picture 3 cells wide (edge + cut): " + us.ToString("F1", CultureInfo.InvariantCulture) + " microseconds");
        Console.WriteLine((fails == 0 ? "PASS " : "FAIL ") + (checks - fails) + "/" + checks + " checks, " + compared + " numbers compared, worst difference " + worst.ToString("E2", CultureInfo.InvariantCulture));
        return fails == 0 ? 0 : 1;
    }
}
