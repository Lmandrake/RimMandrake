// His walk of 2026-12-27, three masts with three wires a span, the wind dialled to a gale from the west: "in the gale force wind they are
// barely bouncing and bounce together, which is weird. Somewhere along the lines we lost the beautiful independent bouncing power
// lines... too stiff!" These checks run a span through the production motion (../Aerial/SpanMotion.cs) as SpanMesh runs it, beside
// the motion he saw, kept whole in TiedSway.cs. Every reading must be red on what he saw and hold now:
//   phase    - how nearly two neighbours swing in step (correlation of their mid-span side offsets over 90 s, belly taken out);
//   apart    - how far a pair's gap at mid-span wanders from its rest gap (standard deviation over the rest gap);
//   grows    - the side swing (10th to 90th percentile) at a breath, breeze, storm and gale; the gale's over the storm's;
//   lively   - the side swing in a gale of the wires he looked at, in cells;
// and these must hold beside them (each repair of 2026-12-15 guarded one of them):
//   step     - the largest move of any wire's mid-span point between two frames at 60 fps, all winds, and as the wind is dialled
//              from a breath to a gale through the followed wind (225827137d9: spans jumped 0.66 cells);
//   apartness- the nearest any two wires of a span come at any point (d49ad1a582e: two wires drew as one broken line), and the
//              longest any pair stays pressed close;
//   gust run - a gust felt on one span is felt on the next span of the line later, by its distance, and the two agree at the mast;
//   snap     - a span about to snap whips harder than the same span beside it.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using RimMandrake.GimmeSomeSlack.Aerial;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class SpanMotionChecks
    {
        private static Action<bool, string> check;
        private static void C(bool ok, string msg) => check(ok, "span motion: " + msg);
        private static string F(double v) => v.ToString("0.###", CultureInfo.InvariantCulture);
        private static readonly string[] Looks = { "Scrapper", "Industrial", "Modern", "Futuristic" };
        // wind on vanilla's scale: Ignition's light (1.5), moderate (3), very strong (9) and gale (18) over its factor of 4
        internal const double Breath = 0.375, Breeze = 0.75, Storm = 2.25, Gale = 4.5;

        /// <summary>One span between two masts of a look, with everything the mesh builds it from.</summary>
        internal sealed class Span
        {
            public P2 A, B, Dir; public double Width; public int Seed;
            public List<AerialMath.SpanStrand> Ends; public List<List<P2>> Curves; public List<double> Sags = new List<double>();
            public SpanMotion Motion;
            public Span(string look, P2 a, P2 b, int seed, int max = 3)
            {
                A = a; B = b; Seed = seed; Width = LookDump.WidthOf(look);
                double len = P2.Dist(a, b); Dir = new P2((b.X - a.X) / len, (b.Z - a.Z) / len);
                List<P2> ins = LookDump.Seated(look, "RM_AerialMast");
                Ends = AerialMath.SpanStrands(a, ins, b, ins, seed, max, Width);
                Curves = AerialMath.SpanStrandCurves(Ends, a, b, 0.06, false, 0, 0);
                foreach (AerialMath.SpanStrand e in Ends) Sags.Add(0.06 * e.SagMul * P2.Dist(e.A, e.B));
                Motion = new SpanMotion(Ends, Curves, Sags, a, b, Width, seed);
            }
            public double Cross(double vx, double vz) => AerialMath.CrossSpanWind(Dir.X, Dir.Z, vx, vz);
        }

        /// <summary>His layout of 2026-12-27: a mast, the next 8.6 cells south, the last 9.7 cells off to the south-west.</summary>
        internal static Span[] HisLine(string look) => new[]
        {
            new Span(look, new P2(120.5, 140.5), new P2(120.5, 131.5), 911), new Span(look, new P2(120.5, 131.5), new P2(114.5, 124.5), 4177)
        };

        /// <summary>The motion he saw: TiedSway, on the one mean sag.</summary>
        private static void Tied(Span s, WireSwayLook look, double time, double vx, double vz, double strain, int si, double t, out double off, out double rise)
        {
            TiedSway.SwayStrandFrame f = TiedSway.SwayFrameWithWindVector(look, time, s.Dir.X, s.Dir.Z, vx, vz, false, 1, TiedSway.SpanSwingSag(s.Sags), s.Seed, si, (s.A.X + s.B.X) / 2, (s.A.Z + s.B.Z) / 2);
            TiedSway.SwayPose(f, t, out off, out rise);
        }

        private sealed class Read
        {
            public double Corr = -1, Wander, Swing, Step, Near = 9, NearWant = 9, Pressed; public int Pairs;
        }

        private const double Fps = 60;

        /// <summary>Drive one span for <paramref name="sec"/> seconds and read it (tied: the motion he saw).</summary>
        private static Read Drive(Span s, bool tied, WireSwayLook look, double vx, double vz, double sec, double strain = 0, double from = 5000)
        {
            var r = new Read();
            int n = s.Ends.Count, frames = (int)(sec * Fps);
            var side = new double[n][]; for (int i = 0; i < n; i++) side[i] = new double[frames];
            var lastX = new double[n]; var lastZ = new double[n];
            double nx = -s.Dir.Z, nz = s.Dir.X, speed = Math.Sqrt(vx * vx + vz * vz);
            var ts = new[] { 0.15, 0.3, 0.5, 0.7, 0.85 };
            double[][] rest = ts.Select(t => s.Curves.Select((c, i) => RestAcross(s, i, t)).ToArray()).ToArray();
            int[] ord = Enumerable.Range(0, n).OrderBy(i => rest[2][i]).ToArray();
            var gaps = new List<double>[Math.Max(0, n - 1)]; for (int i = 0; i + 1 < n; i++) gaps[i] = new List<double>();
            var held = new int[Math.Max(0, n - 1)];
            var q = new double[n];
            for (int f = 0; f < frames; f++)
            {
                double time = from + f / Fps;
                if (!tied) s.Motion.Pose(look, time, speed, s.Cross(vx, vz), 1, strain);
                for (int k = 0; k < ts.Length; k++)
                {
                    for (int si = 0; si < n; si++)
                    {
                        double off, rise;
                        if (tied) Tied(s, look, time, vx, vz, 0, si, ts[k], out off, out rise); else s.Motion.At(si, ts[k], out off, out rise);
                        q[si] = rest[k][si] + off + rise * nz;
                        if (k != 2) continue;
                        side[si][f] = off;
                        double x = nx * off, z = nz * off + rise;
                        if (f > 0) r.Step = Math.Max(r.Step, Math.Sqrt((x - lastX[si]) * (x - lastX[si]) + (z - lastZ[si]) * (z - lastZ[si])));
                        lastX[si] = x; lastZ[si] = z;
                    }
                    for (int i = 0; i + 1 < n; i++)
                    {
                        double g = q[ord[i + 1]] - q[ord[i]], g0 = rest[k][ord[i + 1]] - rest[k][ord[i]];
                        double want = Math.Min(g0, s.Width + AerialMath.MinStrandGap);
                        if (g - want < r.Near - r.NearWant) { r.Near = g; r.NearWant = want; }
                        if (k != 2) continue;
                        gaps[i].Add(g / g0);
                        held[i] = g < want + 0.15 * (g0 - want) ? held[i] + 1 : 0;
                        r.Pressed = Math.Max(r.Pressed, held[i] / Fps);
                    }
                }
            }
            for (int i = 0; i < n; i++) r.Swing = Math.Max(r.Swing, Range(side[i]));
            for (int i = 0; i + 1 < n; i++)
            {
                r.Pairs++;
                r.Corr = Math.Max(r.Corr, Corr(side[ord[i]], side[ord[i + 1]]));
                double m = gaps[i].Average();
                double sd = Math.Sqrt(gaps[i].Average(v => (v - m) * (v - m)));
                r.Wander = i == 0 ? sd : Math.Min(r.Wander, sd);
            }
            return r;
        }

        private static double RestAcross(Span s, int si, double t)
        {
            List<P2> c = s.Curves[si];
            for (int i = 1; i < c.Count; i++)
            {
                double t0 = AerialMath.ProjectT(s.Ends[si].A, s.Ends[si].B, c[i - 1]), t1 = AerialMath.ProjectT(s.Ends[si].A, s.Ends[si].B, c[i]);
                if (t1 < t && i < c.Count - 1) continue;
                P2 p = P2.Lerp(c[i - 1], c[i], t1 - t0 > 1e-9 ? Math.Max(0, Math.Min(1, (t - t0) / (t1 - t0))) : 0);
                return -(p.X - s.A.X) * s.Dir.Z + (p.Z - s.A.Z) * s.Dir.X;
            }
            return 0;
        }

        private static double Range(double[] v) { var t = (double[])v.Clone(); Array.Sort(t); return t[(int)(0.9 * (t.Length - 1))] - t[(int)(0.1 * (t.Length - 1))]; }
        private static double Corr(double[] a, double[] b)
        {
            double ma = a.Average(), mb = b.Average(), ab = 0, aa = 0, bb = 0;
            for (int i = 0; i < a.Length; i++) { ab += (a[i] - ma) * (b[i] - mb); aa += (a[i] - ma) * (a[i] - ma); bb += (b[i] - mb) * (b[i] - mb); }
            return ab / Math.Sqrt(Math.Max(1e-18, aa * bb));
        }

        public static void Run(Action<bool, string> chk)
        {
            check = chk;
            EachWireByItself();
            NoTwoWiresShareAPeriod();
            GustsAgreeAtTheMast();
            GrowsWithTheWind();
            NeverJumps();
            GustsRunAlongTheLine();
            SnappingSpanWhipsHardest();
            Cost();
        }

        // ------------------------------------------------------------------ each wire by itself, near its neighbour, never on it
        private static void EachWireByItself()
        {
            foreach (string look in Looks)
                foreach (Span s in HisLine(look))
                {
                    string at = look + (s.Seed == 911 ? " north-south" : " slanting");
                    foreach (double w in new[] { Breeze, Storm, Gale })
                    {
                        Read old = Drive(s, true, WireSwayLook.Gust, w, 0, 90), now = Drive(s, false, WireSwayLook.Gust, w, 0, 90);
                        if (now.Pairs == 0) continue;
                        // planted: what he saw is in step, its gaps fixed
                        C(old.Corr > 0.95 && old.Wander < 0.12, $"instrument, {at}, wind {F(w)}: the motion he saw reads in step (correlation {F(old.Corr)}) with its gaps held (wander {F(old.Wander)})");
                        C(now.Corr < 0.65, $"phase, {at}, wind {F(w)}: neighbours correlate {F(now.Corr)} (limit 0.65; what he saw {F(old.Corr)})");
                        double wander = w < 1 ? 0.15 : 0.2;
                        C(now.Wander > wander, $"apart, {at}, wind {F(w)}: the gap of a pair wanders by {F(now.Wander)} of itself (at least {F(wander)}; what he saw {F(old.Wander)})");
                    }
                    foreach (WireSwayLook motion in (WireSwayLook[])Enum.GetValues(typeof(WireSwayLook)))
                        foreach (double w in new[] { Breath, Breeze, Storm, Gale })
                        {
                            Read now = Drive(s, false, motion, w, 0, 90, from: 30000);
                            if (now.Pairs == 0) continue;
                            C(now.Near >= now.NearWant - 0.004, $"two lines, {at}, {motion}, wind {F(w)}: the nearest two wires come is {F(now.Near)} cells (at least {F(now.NearWant)}, a wire's width and the gap that keeps two lines two)");
                            C(now.Pressed < 1.5, $"not fused, {at}, {motion}, wind {F(w)}: a pair stays pressed close for at most {F(now.Pressed)} s (limit 1.5)");
                        }
                }
            // the periods themselves
            foreach (Span s in HisLine("Industrial"))
                for (int i = 0; i + 1 < s.Ends.Count; i++)
                {
                    double q = s.Motion.OmegaOf(i) / s.Motion.OmegaOf(i + 1);
                    C(Math.Abs(q - 1) > 0.01 && Math.Abs(q - 1) < 0.35, $"periods: wire {i} and {i + 1} swing at {F(q)} of each other's pace (near one, never one)");
                }
        }

        // ------------------------------------------------------------------ every wire of a span its own period, whatever the seed
        private static void NoTwoWiresShareAPeriod()
        {
            foreach (string look in Looks)
                foreach (int max in new[] { 2, 3 })
                {
                    double nearest = 9; int at = -1, read = 0;
                    for (int seed = 0; seed < 4000; seed++)
                    {
                        var s = new Span(look, new P2(120.5, 140.5), new P2(120.5, 131.5), seed, max);
                        int n = s.Ends.Count;
                        if (n < 2) continue;
                        read++;
                        for (int i = 0; i < n; i++)
                            for (int j = i + 1; j < n; j++)
                            {
                                double apart = Math.Abs(s.Motion.OmegaOf(i) / s.Motion.OmegaOf(j) - 1);
                                if (apart < nearest) { nearest = apart; at = seed; }
                            }
                    }
                    C(read == 4000 && nearest >= 0.01, $"periods, up to {max} wires, {look}: over {read} seeds the nearest two periods stand {F(nearest)} apart at seed {at} (at least 0.01)");
                }
        }

        // ------------------------------------------------------------------ one gust, unbroken across a mast
        private static void GustsAgreeAtTheMast()
        {
            foreach (var (name, dx, dz) in new[] { ("east", 1.0, 0.0), ("north", 0.0, 1.0), ("north-east", 0.7071, 0.7071), ("south-east", 0.7071, -0.7071) })
            {
                var a = new Span("Industrial", new P2(100, 100), new P2(100 + 10 * dx, 100 + 10 * dz), 5);
                var b = new Span("Industrial", new P2(100 + 10 * dx, 100 + 10 * dz), new P2(100 + 23 * dx, 100 + 23 * dz), 6);
                double worst = 0, within = 0;
                for (int f = 0; f < 900; f++)
                {
                    a.Motion.Pose(WireSwayLook.Gust, 700 + f / 30.0, Storm, Storm, 1); b.Motion.Pose(WireSwayLook.Gust, 700 + f / 30.0, Storm, Storm, 1);
                    worst = Math.Max(worst, Math.Abs(a.Motion.GustAt(a.Motion.Nodes - 1) - b.Motion.GustAt(0)));
                    within = Math.Max(within, Math.Abs(a.Motion.GustAt(0) - a.Motion.GustAt(a.Motion.Nodes - 1)));
                }
                C(worst < 1e-9 && within > 0.2, $"gusts {name}: at the shared mast the two spans read the same gust (worst difference {F(worst)}), and it differs between a span's two masts (by {F(within)})");
            }
        }

        // ------------------------------------------------------------------ the wind is felt all the way up
        private static void GrowsWithTheWind()
        {
            foreach (Span s in HisLine("Industrial"))
            {
                double[] w = { Breath, Breeze, Storm, Gale };
                double[] now = w.Select(v => Drive(s, false, WireSwayLook.Gust, v, 0, 90).Swing).ToArray(), old = w.Select(v => Drive(s, true, WireSwayLook.Gust, v, 0, 90).Swing).ToArray();
                string at = s.Seed == 911 ? "north-south" : "slanting";
                C(now[0] > 0 && now[1] > 1.3 * now[0] && now[2] > 1.3 * now[1] && now[3] > 1.25 * now[2], $"grows, {at}: the side swing reads {string.Join(" / ", now.Select(F))} cells from a breath to a gale (what he saw {string.Join(" / ", old.Select(F))})");
                C(old[3] < 1.25 * old[2], $"instrument, {at}: what he saw stops growing at a storm (gale over storm {F(old[3] / old[2])})");
                C(now[3] > 1.8 * old[3], $"lively, {at}: in a gale a wire sweeps {F(now[3])} cells, over 1.8 times what he saw ({F(old[3])})");
                C(now[0] < 0.2, $"at rest, {at}: a breath of wind moves a wire {F(now[0])} cells (a slow breath, under 0.2)");
                // the belly blows downwind and grows
                double b1 = Belly(s, Breeze), b2 = Belly(s, Storm), b3 = Belly(s, Gale), back = Belly(s, -Gale);
                C(b1 > 0.01 && b2 > 1.5 * b1 && b3 > b2 && back < -0.5 * b3, $"belly, {at}: a west wind blows the wires {F(b1)} / {F(b2)} / {F(b3)} cells east at breeze / storm / gale, an east gale {F(back)}");
            }
        }

        /// <summary>Mean eastward offset of the middle wire at mid-span, wind blowing east at <paramref name="v"/>.</summary>
        private static double Belly(Span s, double v)
        {
            double sum = 0; int n = 3600;
            for (int f = 0; f < n; f++) { s.Motion.Pose(WireSwayLook.Gust, 5000 + f / 30.0, Math.Abs(v), s.Cross(v, 0), 1); s.Motion.At(s.Ends.Count / 2, 0.5, out double off, out _); sum += -s.Dir.Z * off; }
            return sum / n;
        }

        // ------------------------------------------------------------------ no jump between two frames
        /// <summary>The largest move of a wire between two frames at 60 fps (cells). The span that jumped on the walk of 2026-12-15 moved
        /// 0.66; the sway he called beautiful 0.008 in a breeze. In a gale a wire that sweeps a cell in half a second moves 0.05.</summary>
        internal const double StepMost = 0.10;
        /// <summary>The same for a span in the seven seconds before it snaps: it thrashes, and a long one moves 0.13.</summary>
        internal const double StepMostStraining = 0.16;

        private static void NeverJumps()
        {
            foreach (double strain in new[] { 0.0, 1.0 })
            {
            double worst = 0, most = strain > 0 ? StepMostStraining : StepMost; string where = "";
            foreach (string look in Looks)
                foreach (Span s in HisLine(look).Concat(new[] { new Span(look, new P2(100.5, 100.5), new P2(119.5, 100.5), 77) }))
                    foreach (WireSwayLook motion in (WireSwayLook[])Enum.GetValues(typeof(WireSwayLook)))
                    {
                        Read r = Drive(s, false, motion, Gale, 0, 40, strain, from: 86000);
                        if (r.Step > worst) { worst = r.Step; where = $"{look}, {motion}, span {F(P2.Dist(s.A, s.B))}"; }
                    }
            C(worst < most, $"step: in a gale, strain {F(strain)}, the largest move between two frames reads {F(worst)} cells (limit {F(most)}; {where})");
            }

            // the wind dialled from a breath to a gale and turned about, as Ignition hands it out every 15 ticks, on a clock ten hours old
            Span line = HisLine("Industrial")[0];
            var w = new AerialMath.SpanWind();
            double time = 36000, jump = 0;
            var previous = new P2[line.Ends.Count];
            for (int f = 0; f < 60 * 40; f++)
            {
                int tick = f - f % 15;
                double vx = tick < 600 ? 1.5 : tick < 1500 ? 18 : -18;
                AerialMath.FollowIgnitionWind(ref w, vx, 0, false, 1 / 60.0);
                line.Motion.Pose(WireSwayLook.Gust, time += 1 / 60.0, Math.Sqrt(w.Vx * w.Vx + w.Vz * w.Vz), line.Cross(w.Vx, w.Vz), 1);
                for (int si = 0; si < previous.Length; si++)
                {
                    line.Motion.At(si, 0.5, out double off, out double rise);
                    var point = new P2(-line.Dir.Z * off, line.Dir.X * off + rise);
                    if (f > 0) jump = Math.Max(jump, P2.Dist(previous[si], point));
                    previous[si] = point;
                }
            }
            C(jump < StepMost, $"step: as the wind is dialled from a breath to a gale and turned about, the largest move between two frames reads {F(jump)} cells (limit {F(StepMost)})");
            C(Math.Abs(w.Vx + 4.5) < 0.05, $"the wind reaches the wires: a gale of 18 dialled in Ignition reads {F(Math.Abs(w.Vx))} on the wires' scale (4.5)");
        }

        // ------------------------------------------------------------------ a gust runs along the line
        private static void GustsRunAlongTheLine()
        {
            foreach (var (name, dx, dz) in new[] { ("east", 1.0, 0.0), ("north", 0.0, 1.0), ("north-east", 0.7071, 0.7071), ("south-east", 0.7071, -0.7071) })
            {
                var spans = new List<Span>();
                for (int i = 0; i < 3; i++) spans.Add(new Span("Industrial", new P2(100 + 10 * i * dx, 100 + 10 * i * dz), new P2(100 + 10 * (i + 1) * dx, 100 + 10 * (i + 1) * dz), 5 + i));
                const int n = 3600;
                var g = new double[3][]; for (int i = 0; i < 3; i++) g[i] = new double[n];
                for (int f = 0; f < n; f++)
                    for (int i = 0; i < 3; i++) { spans[i].Motion.Pose(WireSwayLook.Gust, 700 + f / 30.0, Storm, Storm, 1); g[i][f] = spans[i].Motion.GustNow; }
                double best = -1; int lag = 0;
                for (int l = -60; l <= 60; l++)
                {
                    double c = Corr(g[0].Skip(60).Take(n - 120).ToArray(), g[1].Skip(60 + l).Take(n - 120).ToArray());
                    if (c > best) { best = c; lag = l; }
                }
                C(best > 0.7 && lag != 0 && Math.Abs(lag) <= 45, $"gusts run {name}: the next span feels a gust {F(lag / 30.0)} s apart (correlation {F(best)})");
            }
        }

        // ------------------------------------------------------------------ the span about to snap
        private static void SnappingSpanWhipsHardest()
        {
            foreach (Span s in HisLine("Industrial"))
            {
                Read calm = Drive(s, false, WireSwayLook.Gust, Gale, 0, 60), snap = Drive(s, false, WireSwayLook.Gust, Gale, 0, 60, 1);
                double Speed(double strain)
                {
                    double sum = 0, last = double.NaN; const int n = 3600;
                    for (int f = 0; f < n; f++) { s.Motion.Pose(WireSwayLook.Gust, 5000 + f / 60.0, Gale, s.Cross(Gale, 0), 1, strain); s.Motion.At(0, 0.3, out double off, out _); if (!double.IsNaN(last)) sum += Math.Abs(off - last); last = off; }
                    return sum / n * 60;
                }
                double v0 = Speed(0), v1 = Speed(1);
                C(v1 > 1.5 * v0 && snap.Near >= snap.NearWant - 0.004, $"snap: a span about to snap moves {F(v1)} cells a second beside {F(v0)} on the rest of the line (over 1.5 times), swing {F(snap.Swing)} beside {F(calm.Swing)}, and its wires still draw apart");
            }
        }

        // ------------------------------------------------------------------ cost
        private static void Cost()
        {
            var spans = new List<Span>();
            for (int i = 0; i < 60; i++) spans.Add(new Span("Industrial", new P2(100 + i, 100), new P2(100 + i, 110), 31 * i + 1));
            double Bench(Action<int> body) { double best = double.MaxValue; for (int r = 0; r < 7; r++) { var sw = Stopwatch.StartNew(); for (int f = 0; f < 60; f++) body(f); sw.Stop(); best = Math.Min(best, sw.Elapsed.TotalMilliseconds / 60); } return best; }
            double sink = 0;
            double now = Bench(f => { foreach (Span s in spans) { s.Motion.Pose(WireSwayLook.Gust, 100 + f / 60.0, Gale, Gale, 1); for (int si = 0; si < s.Ends.Count; si++) for (int i = 0; i <= 26; i++) { s.Motion.At(si, i / 26.0, out double o, out double r); sink += o + r; } } });
            double old = Bench(f => { foreach (Span s in spans) for (int si = 0; si < s.Ends.Count; si++) { var fr = TiedSway.SwayFrameWithWindVector(WireSwayLook.Gust, 100 + f / 60.0, 0, 1, Gale, 0, false, 1, 0.6, s.Seed, si, 0, 0); for (int i = 0; i <= 26; i++) { TiedSway.SwayPose(fr, i / 26.0, out double o, out double r); sink += o + r; } } });
            Console.WriteLine($"span motion: 60 spans of three wires take {F(now)} ms a frame, what he saw {F(old)} ms");
            C(now < 1.5 * old + 0.02 && !double.IsNaN(sink), $"cost: 60 spans in view take {F(now)} ms a frame against {F(old)} for what he saw (limit 1.5 times)");
        }

        // ------------------------------------------------------------------ frames of his line, for a picture before any game load
        internal static void Dump(string path)
        {
            var sb = new StringBuilder("{\"fps\":30,\"scenes\":[");
            bool first = true;
            foreach (double w in new[] { Breath, Breeze, Storm, Gale })
                foreach (bool tied in new[] { true, false })
                {
                    if (!first) sb.Append(','); first = false;
                    sb.Append("{\"wind\":").Append(F(w)).Append(",\"arm\":\"").Append(tied ? "saw" : "now").Append("\",\"frames\":[");
                    Span[] line = HisLine("Industrial");
                    for (int f = 0; f < 240; f++)
                    {
                        double time = 5000 + f / 30.0;
                        if (f > 0) sb.Append(',');
                        sb.Append('[');
                        bool fs = true;
                        foreach (Span s in line)
                        {
                            if (!tied) s.Motion.Pose(WireSwayLook.Gust, time, w, s.Cross(w, 0), 1);
                            for (int si = 0; si < s.Ends.Count; si++)
                            {
                                if (!fs) sb.Append(','); fs = false;
                                sb.Append(string.Join(",", new[] { "[" + string.Join(",", s.Curves[si].Select(p =>
                                {
                                    double t = AerialMath.ProjectT(s.Ends[si].A, s.Ends[si].B, p), off, rise;
                                    if (tied) Tied(s, WireSwayLook.Gust, time, w, 0, 0, si, t, out off, out rise); else s.Motion.At(si, t, out off, out rise);
                                    return "[" + F(p.X - s.Dir.Z * off) + "," + F(p.Z + s.Dir.X * off + rise) + "]";
                                })) + "]" }));
                            }
                        }
                        sb.Append(']');
                    }
                    sb.Append("]}");
                }
            File.WriteAllText(path, sb.Append("]}").ToString());
        }
    }
}
