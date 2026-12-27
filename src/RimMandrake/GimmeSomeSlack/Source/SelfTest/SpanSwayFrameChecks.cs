// RIMMANDRAKE_GIMME_SOME_SLACK_REGRESSION_HE_SAW_2026_12_15, his words at 7:23 AM PST 2026-12-15 on the walk save
// GSS_040_GROUPED_WALK (Ignition loaded): "Augh! The beautiful power line swaying you used to have is stuttery too!" He
// also saw the standing spans read thick and taut. The sway he called beautiful (2026-11-23, the Gust look) is the
// native sway, now kept as TiedSway.SwayFrame, on vanilla's wind. With Ignition loaded the spans sway on Ignition's wind instead
// (bar wires_lean_with_ignition_wind), and this check drives that path frame by frame through the production functions
// (AerialMath.AdvanceSwayClock, FollowIgnitionWind, SpanMotion), as RM_MapComponent_Aerial calls them.
//
// The stimulus is Ignition's wind as Ignition hands it out: a new sample every WindStepTicks (15) ticks (Ignition
// Source/Game/Wind.cs), its strength the vanilla wind times RM_WindLevels.VanillaFactor (4), shaped by the gust and lull
// envelope of RM_WindKernel.SampleAt (phase rates 0.085 and 0.040 per tick), calm below CalmThreshold (0.08).
//
// Three arms on one span, one seed, one stimulus:
//   native control  - the sway he called beautiful: SwayFrame (Gust) on vanilla wind 1.0, no Ignition;
//   planted fault   - the 0.4.0 Ignition path as it stood at 91f8498370 and on the walk build: the raw Ignition sample
//                     straight into that build's SwayFrameWithWindVector (kept verbatim here as Planted040Frame), a calm sample snaps the span to rest, clock TicksGame / 60;
//   production      - what RM_MapComponent_Aerial draws now.
// The readings (two_readings.py's rule: ArtFootChecks.Decide; PASS within the third nearest `works`):
//   step     - the largest move of the mid-span point between two frames at 60 fps (cells). works: the native
//              control's; fails: the planted fault's.
//   held     - the share of frames at 144 fps on which the swaying span does not move (no tick fell in that frame).
//              works: 0 (every drawn frame moves); fails: the planted fault's.
//   swing    - how far the mid-span swings (10th to 90th percentile side angle) in Ignition's wind. works: the native
//              sway's at the same mean wind (a control run in the same check); fails: 0, a span that does not sway.
//   lean     - the swing of the mid-span point from hanging straight down on the windiest tenth of frames (the 90th
//              percentile, degrees): a span hauled toward horizontal reads taut. works: the native control's; fails: the planted fault's.
// The rest shape (sag depth, drawn width) must stay as at 91f8498370: SpanCurve's mid depth, Width / 2 mid-span.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using RimMandrake.GimmeSomeSlack.Aerial;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class SpanSwayFrameChecks
    {
        private static Action<bool, string> check;
        private static void C(bool ok, string msg) => check(ok, "span sway frames: " + msg);

        private const double SpanLen = 10, Sag = 0.06 * SpanLen;   // a power span of 10 cells at the default sag 0.06
        private const int Seed = 1234567, StartTick = 300000;
        private static readonly double[] StrandMul = { 0.95, 1.03, 1.12 };

        private enum Arm { Native, Planted, Production }

        /// <summary>Ignition's wind sample at <paramref name="tick"/>: held for WindStepTicks, Ignition's scale, its
        /// gust and lull envelope, blowing toward +z (across an east-west span).</summary>
        internal static void IgnitionWind(int tick, out double vx, out double vz, out bool calm)
        {
            int t = tick - tick % 15;
            double g = 0.5 + 0.5 * Math.Sin(0.085 * t + 0.6), l = 0.5 + 0.5 * Math.Cos(0.040 * t + 0.6 * 0.7);
            double s = 1.0 * 4.0 * (0.75 + 0.70 * g * g) * Math.Pow(l, 1.5);
            calm = s < 0.08;
            vx = 0; vz = calm ? 0 : s;
        }

        /// <summary>The planted fault's frame: AerialMath.SwayFrameWithWindVector as it stood from 270f33c90a (2026-12-06)
        /// to the walk build, verbatim (the swing from the cross-span part alone, the 0.4 floor on the lean, the swing
        /// capped at 0.45 of the lean).</summary>
        private static TiedSway.SwayStrandFrame Planted040Frame(double timeSec, double dirX, double dirZ, double windVx, double windVz,
                                                                  bool isCalm, double strength, double sag, int seed, int si, double mx, double mz)
        {
            var f = new TiedSway.SwayStrandFrame { Look = WireSwayLook.Gust, Sag = sag, Directional = true };
            double speed = Math.Sqrt(windVx * windVx + windVz * windVz);
            if (isCalm || speed <= 1e-6 || strength <= 0 || sag <= 0) { f.Still = true; return f; }
            double cross = AerialMath.CrossSpanWind(dirX, dirZ, windVx, windVz);
            double crossAbs = Math.Abs(cross);
            if (crossAbs <= 1e-6) { f.Still = true; return f; }
            double a0 = TiedSway.SwayAngle(crossAbs, strength);
            if (a0 <= 0) { f.Still = true; return f; }
            double a = a0 * TiedSway.Gust(timeSec, mx, mz), w = AerialMath.SwayOmega(sag), ph = 2 * Math.PI * AerialMath.U(seed, 3) + si * TiedSway.SwayStrandLag;
            double leanMag = 1.1 * a0 * Math.Min(Math.Max(crossAbs, 0.4), 2.5) / 2.5;
            f.Lean = Math.Sign(cross) * leanMag;
            f.Amp = Math.Min(0.45 * leanMag, 0.7 * a);
            f.WaveArg = w * timeSec + ph;
            return f;
        }

        private sealed class Run1
        {
            public readonly List<double[]> mid = new List<double[]>();   // per frame: x, z of the mid-span point
            public readonly List<double> theta = new List<double>();
            public readonly List<bool> still = new List<bool>();
            public readonly List<double> signedTheta = new List<double>();
            public double followedSum; public int followedN;
            public readonly List<List<double[]>[]> frames = new List<List<double[]>[]>();
        }

        private static Run1 Simulate(Arm arm, double fps, double seconds, bool keepFrames, double nativeWind = 1.0)
        {
            var r = new Run1();
            double realAcc = 0, clock = double.NaN;
            int tick = StartTick;
            var winds = new AerialMath.SpanWind[StrandMul.Length];
            var w = new AerialMath.SpanWind();
            int n = (int)Math.Round(seconds * fps);
            var motion = MotionOf();
            for (int f = 0; f < n; f++)
            {
                double frameSec = 1.0 / fps;
                realAcc += frameSec;
                while (realAcc >= 1.0 / 60 - 1e-12) { tick++; realAcc -= 1.0 / 60; }   // speed 1: 60 ticks a second
                double prev = clock;
                clock = arm == Arm.Planted ? (float)(tick / 60f) : AerialMath.AdvanceSwayClock(clock, frameSec, 1.0, tick / 60.0);
                double step = double.IsNaN(prev) ? 0 : Math.Max(0, clock - prev);
                IgnitionWind(tick, out double vx, out double vz, out bool calm);
                if (arm == Arm.Production)
                {
                    AerialMath.FollowIgnitionWind(ref w, vx, vz, calm, step);
                    r.followedSum += Math.Sqrt(w.Vx * w.Vx + w.Vz * w.Vz); r.followedN++;
                }
                if (arm == Arm.Production) motion.Pose(WireSwayLook.Gust, clock, w.Calm ? 0 : Math.Sqrt(w.Vx * w.Vx + w.Vz * w.Vz), AerialMath.CrossSpanWind(1, 0, w.Vx, w.Vz), 1.0);
                var strands = keepFrames ? new List<double[]>[StrandMul.Length] : null;
                for (int si = 0; si < StrandMul.Length; si++)
                {
                    double sag = Sag * StrandMul[si];
                    int s0 = si;
                    TiedSway.SwayStrandFrame fr = arm == Arm.Native
                        ? TiedSway.SwayFrame(WireSwayLook.Gust, clock, nativeWind, 1.0, sag, Seed, si, SpanLen / 2, 0)
                        : arm == Arm.Planted ? Planted040Frame(clock, 1, 0, vx, vz, calm, 1.0, sag, Seed, si, SpanLen / 2, 0) : default;
                    void At(double t, out double lat, out double rise)
                    {
                        if (arm == Arm.Production) motion.At(s0, t, out lat, out rise);
                        else TiedSway.SwayPose(fr, t, out lat, out rise);
                    }
                    if (si == 0)
                    {
                        At(0.5, out double lat, out double rise);
                        r.mid.Add(new[] { 0.0, -sag + lat + rise });   // east-west span: its ground normal is +z
                        r.theta.Add(Math.Abs(Math.Atan2(lat, sag - rise)) * 180 / Math.PI);
                        r.signedTheta.Add(Math.Atan2(lat, sag - rise) * 180 / Math.PI);
                        r.still.Add(arm == Arm.Production ? w.Calm : fr.Still);
                    }
                    if (keepFrames)
                    {
                        var a = new P2(0, 0.12 * si); var b = new P2(SpanLen, 0.12 * si);
                        List<P2> rest = AerialMath.SpanCurve(a, b, 0.06 * StrandMul[si]);
                        var pts = new List<double[]>();
                        for (int i = 0; i < rest.Count; i++)
                        {
                            double t = i / (double)(rest.Count - 1);
                            At(t, out double lat, out double rise);
                            pts.Add(new[] { rest[i].X, rest[i].Z + lat + rise });
                        }
                        strands[si] = pts;
                    }
                }
                if (keepFrames) r.frames.Add(strands);
            }
            return r;
        }

        /// <summary>The span of this check, one wire per strand of StrandMul on its own insulator, level, 0.45 cell apart.</summary>
        private static SpanMotion MotionOf()
        {
            var ends = new List<AerialMath.SpanStrand>(); var curves = new List<List<P2>>(); var sags = new List<double>();
            for (int si = 0; si < StrandMul.Length; si++)
            {
                P2 a = new P2(0, 0.45 * si), b = new P2(SpanLen, 0.45 * si);
                ends.Add(new AerialMath.SpanStrand { A = a, B = b, InsA = si, InsB = si, SagMul = StrandMul[si] });
                curves.Add(AerialMath.SpanCurve(a, b, 0.06 * StrandMul[si]));
                sags.Add(Sag * StrandMul[si]);
            }
            return new SpanMotion(ends, curves, sags, new P2(0, 0), new P2(SpanLen, 0), 0.095, Seed);
        }

        private static double MaxStep(Run1 r)
        {
            double m = 0;
            for (int i = 1; i < r.mid.Count; i++)
                m = Math.Max(m, Math.Abs(r.mid[i][1] - r.mid[i - 1][1]) + Math.Abs(r.mid[i][0] - r.mid[i - 1][0]));
            return m;
        }

        private static double HeldShare(Run1 r)
        {
            int frames = 0, held = 0;
            for (int i = 1; i < r.mid.Count; i++)
            {
                if (r.still[i] && r.still[i - 1]) continue;   // a span hanging still in calm is not a held frame
                frames++;
                if (Math.Abs(r.mid[i][1] - r.mid[i - 1][1]) + Math.Abs(r.mid[i][0] - r.mid[i - 1][0]) < 1e-7) held++;
            }
            return frames == 0 ? double.NaN : held / (double)frames;
        }

        /// <summary>The swing the span reaches on its windiest tenth of frames (the 90th percentile, degrees): a mean
        /// hides a span hauled far over in every gust behind the lulls between them.</summary>
        private static double HighSwing(Run1 r)
        {
            if (r.theta.Count == 0) return double.NaN;
            var t = new List<double>(r.theta);
            t.Sort();
            return t[(int)(0.9 * (t.Count - 1))];
        }

        /// <summary>How far the mid-span swings, from its 10th to its 90th percentile side angle (degrees).</summary>
        private static double SwingRange(Run1 r)
        {
            if (r.signedTheta.Count == 0) return double.NaN;
            var t = new List<double>(r.signedTheta);
            t.Sort();
            return t[(int)(0.9 * (t.Count - 1))] - t[(int)(0.1 * (t.Count - 1))];
        }

        private static string F(double v) => v.ToString("0.####", CultureInfo.InvariantCulture);

        // Keep the same follower across the reversal. A follower that loses the sign of Z
        // passes the gust fixture because its samples all blow toward +Z.
        private static void CrosswindReversal()
        {
            var wind = new AerialMath.SpanWind();
            SpanMotion motion = MotionOf();
            double time = 0;
            const double dt = 1.0 / 60;
            int swingFrames = (int)Math.Round(2 * Math.PI / AerialMath.SwayOmega(Sag) / dt);
            double MeanOffset(double rawZ)
            {
                // Allow the 400 ticks used by the live wind check, then average one full swing.
                double sum = 0;
                for (int i = -400; i < swingFrames; i++)
                {
                    time += dt;
                    AerialMath.FollowIgnitionWind(ref wind, 0, rawZ, false, dt);
                    if (i < 0) continue;
                    motion.Pose(WireSwayLook.Gust, time, Math.Abs(wind.Vz), AerialMath.CrossSpanWind(1, 0, wind.Vx, wind.Vz), 1);
                    motion.At(0, 0.5, out double lat, out _);
                    sum += lat;
                }
                return sum / swingFrames;
            }

            double north = MeanOffset(4), south = MeanOffset(-4);
            C(north > 0 && south < 0, $"mean mid-span offset over {swingFrames} frames per direction: +Z {F(north)} (want positive), -Z {F(south)} (want negative)");
        }

        public static void Run(Action<bool, string> chk, string dumpDir = null)
        {
            check = chk;
            CrosswindReversal();
            Run1 nat = Simulate(Arm.Native, 60, 30, false), bad = Simulate(Arm.Planted, 60, 30, false), prod = Simulate(Arm.Production, 60, 30, false);
            Run1 nat144 = Simulate(Arm.Native, 144, 30, false), bad144 = Simulate(Arm.Planted, 144, 30, false), prod144 = Simulate(Arm.Production, 144, 30, false);

            double sN = MaxStep(nat), sB = MaxStep(bad), sP = MaxStep(prod);
            C(sB > 3 * sN, $"instrument: the planted fault's largest frame step ({F(sB)} cells) stands apart from the native control's ({F(sN)})");
            string vStep = ArtFootChecks.Decide(sP, sN, sB);
            C(vStep == "PASS", $"step {vStep}: the largest move of a span between two frames at 60 fps reads {F(sP)} cells; " +
                               $"works {F(sN)} (native sway), fails {F(sB)} (Ignition's sample as it comes, every 15 ticks)");

            double hB = HeldShare(bad144), hP = HeldShare(prod144), hN = HeldShare(nat144);
            C(hB > 0.2, $"instrument: the planted fault holds the span on {F(hB)} of frames at 144 fps (no tick in the frame)");
            string vHeld = ArtFootChecks.Decide(hP, 0.0, hB);
            C(vHeld == "PASS", $"held {vHeld}: a swaying span stands still on {F(hP)} of frames at 144 fps (native sway {F(hN)}); works 0, fails {F(hB)}");

            double tN = HighSwing(nat), tB = HighSwing(bad), tP = HighSwing(prod);
            C(tB > 1.4 * tN, $"instrument: the planted fault's high swing ({F(tB)} deg) stands apart from the native control's ({F(tN)} deg)");
            string vLean = ArtFootChecks.Decide(tP, tN, tB);
            C(vLean == "PASS", $"lean {vLean}: on its windiest tenth of frames the mid-span swings {F(tP)} deg from hanging straight down; works {F(tN)} (native), " +
                               $"fails {F(tB)} (Ignition's 4x scale read as vanilla's: the span pulled toward taut)");

            // the swing: as much as the native sway's at the same wind (a span that barely moves reads stiff: his words
            // of 2026-11-16, "They're too stiff")
            double meanWind = prod.followedN == 0 ? double.NaN : prod.followedSum / prod.followedN;
            Run1 natSame = Simulate(Arm.Native, 60, 30, false, meanWind);
            double mN = SwingRange(natSame), mP = SwingRange(prod);
            string vMove = ArtFootChecks.Decide(mP, mN, 0.0);
            C(vMove == "PASS", $"swing {vMove}: the mid-span swings through {F(mP)} deg (10th to 90th percentile) in Ignition's wind " +
                               $"(followed mean {F(meanWind)}, vanilla scale); works {F(mN)} (native sway at that wind), fails 0 (a span that does not sway)");

            // the rest shape: as at 91f8498370
            var a = new P2(0, 0); var b = new P2(SpanLen, 0);
            List<P2> old = AerialMath.SpanCurve(a, b, 0.06), now = AerialMath.SpanStrandCurve(a, b, 0.06, 0.3, SpanLen - 0.3);
            double dOld = 0, dNow = 0;
            foreach (P2 p in old) dOld = Math.Max(dOld, -p.Z);
            foreach (P2 p in now) dNow = Math.Max(dNow, -p.Z);
            C(Math.Abs(dNow - dOld) <= 0.02 * dOld, $"rest sag: the strand curve hangs {F(dNow)} cells deep mid-span, as SpanCurve ({F(dOld)})");
            bool widthOk = true;
            foreach (double wd in new[] { 0.17, 0.10, 0.06 })
                widthOk &= Math.Abs(AerialMath.SpanHalfWidth(wd, SpanLen / 2) - wd / 2) < 1e-12 && AerialMath.SpanHalfWidth(wd, 0) <= wd / 2;
            C(widthOk, "rest width: a span draws Width / 2 each side mid-span (as at 91f8498370) and never wider at its ends");

            Console.WriteLine($"span sway frames: readings step native={F(sN)} planted={F(sB)} production={F(sP)}; held native={F(hN)} planted={F(hB)} production={F(hP)}; " +
                              $"high swing native={F(tN)} planted={F(tB)} production={F(tP)}; swing range at the followed wind {F(meanWind)} native={F(mN)} production={F(mP)}");
            if (dumpDir != null) Dump(dumpDir);
        }

        /// <summary>Write 16 consecutive frames (60 fps) of each arm from the planted fault's largest step on, for
        /// render_span_sway_frames.py.</summary>
        private static void Dump(string dir)
        {
            Directory.CreateDirectory(dir);
            Run1 bad = Simulate(Arm.Planted, 60, 30, false);
            int at = 1; double best = -1;
            for (int i = 1; i < bad.mid.Count; i++)
            {
                double d = Math.Abs(bad.mid[i][1] - bad.mid[i - 1][1]);
                if (d > best) { best = d; at = i; }
            }
            int from = Math.Max(0, at - 6), count = 16;
            var sb = new StringBuilder("{\"fps\":60,\"from_frame\":" + from + ",\"span_len\":" + F(SpanLen) + ",\"arms\":{");
            bool firstArm = true;
            foreach (Arm arm in new[] { Arm.Native, Arm.Planted, Arm.Production })
            {
                Run1 r = Simulate(arm, 60, (from + count + 1) / 60.0, true);
                if (!firstArm) sb.Append(',');
                firstArm = false;
                sb.Append('"').Append(arm.ToString().ToLowerInvariant()).Append("\":[");
                for (int f = from; f < from + count && f < r.frames.Count; f++)
                {
                    if (f > from) sb.Append(',');
                    sb.Append('[');
                    for (int si = 0; si < r.frames[f].Length; si++)
                    {
                        if (si > 0) sb.Append(',');
                        sb.Append('[');
                        List<double[]> pts = r.frames[f][si];
                        for (int i = 0; i < pts.Count; i++)
                            sb.Append(i > 0 ? "," : "").Append('[').Append(F(pts[i][0])).Append(',').Append(F(pts[i][1])).Append(']');
                        sb.Append(']');
                    }
                    sb.Append(']');
                }
                sb.Append(']');
            }
            sb.Append("}}");
            File.WriteAllText(Path.Combine(dir, "span_sway_frames.json"), sb.ToString());
            Console.WriteLine("span sway frames: wrote " + Path.Combine(dir, "span_sway_frames.json"));
        }
    }
}
