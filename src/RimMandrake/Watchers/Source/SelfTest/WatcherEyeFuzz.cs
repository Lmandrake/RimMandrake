// The watching eye's kernel (../Kernel/RM_WatcherEyeKernel.cs) against (1) its promises and (2) the table of its twin, the offline film's
// kernel in Stillsand/piinnok_eye.py (`python3 piinnok_eye.py selftest` prints the table and checks that this file holds it).
using System;
using System.Globalization;
using RimMandrake.Watchers;

namespace RimMandrake.Watchers.SelfTest
{
    internal static class WatcherEyeFuzz
    {
        // BEGIN TABLE (written by piinnok_eye.py; tab-separated)
        private const string Table = @"
hide	0	0.1	1.0	1.0	0.0	-1.0
hide	3	0.4	1.0	1.0	0.0	-1.0
hide	8	0.9	1.0	1.0	0.0	-1.0
hide	20	1.0	0.8752	1.0	0.648	-1.0
hide	45	1.0	0.2842	1.0	1.0	0.2805
hide	60	1.0	0.14	0.0	1.0	0.4634
hide	200	1.0	0.14	0.0	1.0	-1.0
rise	0	1.0	0.14	0.0	1.0	None
rise	10	1.0	0.3194	1.0	1.0	None
rise	30	0.86	0.9671	1.0	0.0	None
rise	40	0.72	1.0	1.0	0.0	-0.55
rise	70	0.72	1.0	1.0	0.0	0.55
rise	90	0.4922	1.0	1.0	0.0	None
rise	120	0.0	1.0	1.0	0.0	None
pupil	0	0	0	0	1.0	0.0	-0.0	1.0
pupil	0.62	0	0.62	0	0.7846	0.0	-0.0	1.0
pupil	0	-0.5	0	-0.5	0.0	-0.866	1.0	0.0
pupil	0.4	0.4	0.4	0.4	0.5831	0.5831	-0.7071	0.7071
pupil	2	0	0.97	0.0	0.2431	0.0	-0.0	1.0
blink	-1	0.0
blink	0	0.3333
blink	2	1.0
blink	4	1.0
blink	7	0.5
blink	9	0.1667
blink	10	0.0
hidefrom	-5	0
hidefrom	0	58
hidefrom	10	43
hidefrom	20	29
hidefrom	30	14
hidefrom	40	6
hidefrom	70	6
hidefrom	90	4
hidefrom	99	0
hidefrom	100	0
risefrom	-1	0
risefrom	0	84
risefrom	5	84
risefrom	12	31
risefrom	25	22
risefrom	40	12
risefrom	55	2
risefrom	58	0
risefrom	59	0
risefrom	300	0
eye	49	0.0	0.0	0.0	0.8
eye	60	0.4305	0.2063	0.385	1.0127
eye	120	0.4711	0.2516	1.0	1.2826
eye	399	0.1246	0.4626	1.0	1.38
";
        // END TABLE

        private static int fails;
        private static void Check(bool ok, string msg) { if (!ok) { fails++; Console.WriteLine("eye: FAIL " + msg); } }
        private static bool Near(double a, string b) { return b == "None" ? double.IsNaN(a) : Math.Abs(a - double.Parse(b, CultureInfo.InvariantCulture)) < 2e-4; }

        public static bool Run()
        {
            fails = 0;
            int rows = 0;
            EyeState film = default(EyeState);
            int filmAt = 0;
            foreach (string line in Table.Split('\n'))
            {
                string[] c = line.Trim('\r').Split('\t');
                if (c.Length < 2) continue;
                rows++;
                switch (c[0])
                {
                    case "hide":
                    {
                        EyePose p = RM_WatcherEyeKernel.HidePose(int.Parse(c[1]));
                        Check(Near(p.lid, c[2]) && Near(p.scale, c[3]) && Near(p.alpha, c[4]) && Near(p.dimple, c[5]) && Near(p.run, c[6]), "hide row " + line);
                        break;
                    }
                    case "rise":
                    {
                        EyePose p = RM_WatcherEyeKernel.RisePose(int.Parse(c[1]));
                        Check(Near(p.lid, c[2]) && Near(p.scale, c[3]) && Near(p.alpha, c[4]) && Near(p.dimple, c[5]) && Near(p.glance, c[6]), "rise row " + line);
                        break;
                    }
                    case "pupil":
                    {
                        RM_WatcherEyeKernel.PupilFrame(double.Parse(c[1], CultureInfo.InvariantCulture), double.Parse(c[2], CultureInfo.InvariantCulture),
                            out double x, out double y, out double ax, out double ay, out double bx, out double by);
                        Check(Near(x, c[3]) && Near(y, c[4]) && Near(ax, c[5]) && Near(ay, c[6]) && Near(bx, c[7]) && Near(by, c[8]), "pupil row " + line);
                        break;
                    }
                    case "blink":
                        Check(Near(RM_WatcherEyeKernel.BlinkClosure(int.Parse(c[1])), c[2]), "blink row " + line);
                        break;
                    case "hidefrom":
                        Check(RM_WatcherEyeKernel.HideFrom(int.Parse(c[1])) == int.Parse(c[2]), "hidefrom row " + line);
                        break;
                    case "risefrom":
                        Check(RM_WatcherEyeKernel.RiseFrom(int.Parse(c[1])) == int.Parse(c[2]), "risefrom row " + line);
                        break;
                    case "eye":
                    {
                        // the film's run: seed 101, a target from tick 50 at (9 - 0.02 now, 4)
                        int until = int.Parse(c[1]);
                        for (; filmAt <= until; filmAt++)
                        {
                            RM_WatcherEyeKernel.Step(ref film, 101, filmAt, filmAt >= 50, 9.0 - filmAt * 0.02, 4.0, double.NaN);
                        }
                        Check(Near(film.x, c[2]) && Near(film.y, c[3]) && Near(film.attention, c[4]) && Near(film.dilate, c[5]),
                            "eye row " + line + " got " + film.x.ToString("F4", CultureInfo.InvariantCulture) + " " + film.y.ToString("F4", CultureInfo.InvariantCulture));
                        break;
                    }
                    default:
                        Check(false, "unknown row " + line);
                        break;
                }
            }
            Check(rows >= 25, "the table is missing (" + rows + " rows)");

            // promises, on many seeds
            var r = new Random(20261224);
            for (int n = 0; n < 400; n++)
            {
                int seed = r.Next();
                var e = default(EyeState);
                double dx = r.NextDouble() * 30 - 15, dz = r.NextDouble() * 30 - 15;
                if (Math.Sqrt(dx * dx + dz * dz) < 1) dx += 3;
                int blinks = 0;
                double was = 0;
                for (int now = 0; now < 3000; now++)
                {
                    RM_WatcherEyeKernel.Step(ref e, seed, now, true, dx, dz, double.NaN);
                    Check(Math.Sqrt(e.x * e.x + e.y * e.y) < 0.95, "the pupil left the dome");
                    Check(e.attention >= 0 && e.attention <= 1, "attention out of range");
                    double c = RM_WatcherEyeKernel.Blink(ref e, now);
                    if (c >= 1 && was < 1) blinks++;
                    was = c;
                }
                double d = Math.Sqrt(dx * dx + dz * dz);
                Check(e.x * dx + e.y * dz > 0.3 * d, "after 3000 ticks it does not look toward its target");
                Check(blinks >= 3 && blinks <= 20, "blinks in 3000 ticks: " + blinks);
                for (int now = 3000; now < 3300; now++) RM_WatcherEyeKernel.Step(ref e, seed, now, false, 0, 0, double.NaN);
                Check(Math.Sqrt(e.x * e.x + e.y * e.y) < 0.02 && e.attention == 0, "it does not rest when nobody is there");
            }
            EyePose h0 = RM_WatcherEyeKernel.HidePose(0), h1 = RM_WatcherEyeKernel.HidePose(RM_WatcherEyeKernel.SinkEnd + 1), r0 = RM_WatcherEyeKernel.RisePose(0),
                r1 = RM_WatcherEyeKernel.RisePose(RM_WatcherEyeKernel.OpenEnd);
            Check(h0.scale == 1 && h0.alpha == 1 && h0.dimple == 0, "a hide does not start on a whole dome");
            Check(h1.lid == 1 && h1.alpha == 0 && h1.dimple == 1, "a hide does not end as a dimple");
            Check(Math.Abs(r0.scale - h1.scale) < 1e-9 && r0.lid == 1 && r0.dimple == 1, "a rise does not start where a hide ended");
            Check(r1.lid == 0 && r1.scale == 1 && r1.alpha == 1 && r1.dimple == 0 && double.IsNaN(r1.glance), "a rise does not end open and whole");
            for (int t = 0; t < 400; t++)
            {
                EyePose p = RM_WatcherEyeKernel.HidePose(t);
                Check(p.alpha <= 0 || p.lid >= 1 || p.scale > 0.95, "the dome sinks before the lid is shut (tick " + t + ")");
                Check(RM_WatcherEyeKernel.SinkWidth(p.scale) >= RM_WatcherEyeKernel.SinkWidthEnd - 1e-9, "the dome is narrower than its end width");
                int f = RM_WatcherEyeKernel.LidFrame(p.lid);
                Check(f >= 0 && f <= RM_WatcherEyeKernel.LidFrames, "lid picture out of range");
            }
            // a hide in the middle of a rise, and a rise in the middle of a hide, start where the dome is
            for (int t = 0; t < RM_WatcherEyeKernel.OpenEnd; t++)
            {
                EyePose was = RM_WatcherEyeKernel.RisePose(t), now = RM_WatcherEyeKernel.HidePose(RM_WatcherEyeKernel.HideFrom(t));
                Check(Math.Abs(was.scale - now.scale) < 0.09, "a hide from a rise at " + t + " jumps in height");
                Check(now.lid >= was.lid - 0.13, "a hide from a rise at " + t + " opens the lid");
            }
            for (int t = 0; t <= RM_WatcherEyeKernel.SinkEnd; t++)
            {
                EyePose was = RM_WatcherEyeKernel.HidePose(t), now = RM_WatcherEyeKernel.RisePose(RM_WatcherEyeKernel.RiseFrom(t));
                Check(Math.Abs(was.scale - now.scale) < 0.09, "a rise from a hide at " + t + " jumps in height");
                Check(was.scale < 0.3 || now.alpha > 0.9, "a rise from a hide at " + t + " makes a standing dome vanish");
            }
            Check(RM_WatcherEyeKernel.HideFrom(100000) == 0 && RM_WatcherEyeKernel.RiseFrom(100000) == 0 && RM_WatcherEyeKernel.HideFrom(-1) == 0
                && RM_WatcherEyeKernel.RiseFrom(-1) == 0, "a settled state does not start at the beginning");
            Console.WriteLine("eye: " + rows + " table rows, 400 seeds: " + (fails == 0 ? "PASS" : "FAIL (" + fails + ")"));
            return fails == 0;
        }
    }
}
