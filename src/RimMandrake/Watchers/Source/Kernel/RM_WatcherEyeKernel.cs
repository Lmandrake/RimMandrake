// Verse-free kernel of the watching eye (the Stillsand's piinnok, walk of 2026-12-24: "the base stays put, but the pupil slides along the
// dome clearly looking where intended"). Where the pupil is, how wide, how awake, when it blinks; the pose while it goes under and while it
// comes up. RM_WatcherEyeDraw draws from these numbers; SelfTest/WatcherEyeFuzz.cs compiles this file alone.
// Its twin is Stillsand/piinnok_eye.py (the offline film): the same constants and the same arithmetic, held together by the table in
// WatcherEyeFuzz. Keep it free of Verse/RimWorld/UnityEngine.
using System;

namespace RimMandrake.Watchers
{
    /// <summary>The pose of the dome at one tick of a hide or a rise.</summary>
    public struct EyePose
    {
        /// <summary>0 open .. 1 shut.</summary>
        public double lid;
        /// <summary>The dome's height, 1 = whole. It goes down more than it narrows (RM_WatcherEyeKernel.SinkWidth).</summary>
        public double scale;
        public double alpha;
        public double dimple;
        /// <summary>0..1 while sand runs into the dimple, below 0 when none runs.</summary>
        public double run;
        /// <summary>The look x forced while it peers through a slit on rising; NaN = none.</summary>
        public double glance;
    }

    /// <summary>The moving state of one eye. Stepped one tick at a time, only while the eye is on the screen.</summary>
    public struct EyeState
    {
        public double x, y, attention, dilate, microX, microY;
        public int nextMicro, blinkStart, nextBlink;
        public bool started;
    }

    public static class RM_WatcherEyeKernel
    {
        public const double LookReach = 0.62, LookNearReach = 0.50;
        public const double Pursuit = 0.10, SaccadeGap = 0.30, Saccade = 0.55;
        public const double MicroAmp = 0.055;
        public const int MicroMin = 22, MicroMax = 70;
        public const int BlinkTicks = 10, BlinkMin = 170, BlinkMax = 460;
        public const double AttendRate = 0.035, FullAttentionCells = 13.0;
        public const double WideFarCells = 12.0, WideNearCells = 6.5;
        public const double DilateRest = 0.80, DilateWide = 1.38;
        public const int ShutTicks = 10, SinkStart = 8, SinkEnd = 58;
        public const double SinkScale = 0.14, SinkWidthEnd = 0.50;
        public const int RunStart = 22, RunEnd = 104;
        public const int RiseTicks = 34, SlitHoldStart = 34, SlitHoldEnd = 84, OpenEnd = 100;
        public const double SlitClosure = 0.72;
        public const int TwinklePeriod = 150;
        public const int LidFrames = 8;
        /// <summary>The most ticks an eye is stepped in one frame (after it was off the screen it catches up in a jump, like a glance).</summary>
        public const int MaxCatchUp = 12;

        /// <summary>A fixed pseudo-random number in [0,1) from two ints. No RNG state: drawing must not disturb the game's.</summary>
        public static double Hash01(int a, int b)
        {
            unchecked
            {
                uint h = ((uint)a * 73856093u) ^ ((uint)b * 19349663u);
                h ^= h >> 13;
                h *= 0x5BD1E995u;
                h ^= h >> 15;
                return (h & 0xFFFFFFu) / (double)0x1000000;
            }
        }

        public static double Smooth(double v)
        {
            v = v < 0 ? 0 : v > 1 ? 1 : v;
            return v * v * (3 - 2 * v);
        }

        /// <summary>Lid closure t ticks after a blink began: shut by tick 3, shut until 5, open by BlinkTicks.</summary>
        public static double BlinkClosure(int t)
        {
            if (t < 0 || t >= BlinkTicks) return 0;
            if (t < 3) return (t + 1) / 3.0;
            if (t < 5) return 1;
            return 1.0 - (t - 4) / (double)(BlinkTicks - 4);
        }

        /// <summary>t ticks after it went under: the lid shuts, the dome goes down, sand runs in, a dimple stays.</summary>
        public static EyePose HidePose(int t)
        {
            double s = Smooth((t - SinkStart) / (double)(SinkEnd - SinkStart));
            return new EyePose
            {
                lid = Math.Min(1.0, (t + 1) / (double)ShutTicks),
                scale = 1.0 - (1.0 - SinkScale) * s,
                alpha = 1.0 - Smooth((t - (SinkEnd - 8)) / 8.0),
                dimple = Smooth((t - SinkStart) / 20.0),
                run = t >= RunStart && t < RunEnd ? (t - RunStart) / (double)(RunEnd - RunStart) : -1.0,
                glance = double.NaN,
            };
        }

        /// <summary>t ticks after it came up: the hide backwards. Up shut, a slit, the pupil looks one way and the other, then open.</summary>
        public static EyePose RisePose(int t)
        {
            var p = new EyePose
            {
                scale = SinkScale + (1.0 - SinkScale) * Smooth(t / (double)RiseTicks),
                alpha = Smooth(t / 6.0),
                dimple = 1.0 - Smooth((t - 10) / 20.0),
                run = -1.0,
                glance = double.NaN,
            };
            if (t < SlitHoldStart - 8)
            {
                p.lid = 1.0;
            }
            else if (t < SlitHoldStart)
            {
                p.lid = 1.0 - (1.0 - SlitClosure) * (t - (SlitHoldStart - 8)) / 8.0;
            }
            else if (t < SlitHoldEnd)
            {
                p.lid = SlitClosure;
                double k = (t - SlitHoldStart) / (double)(SlitHoldEnd - SlitHoldStart);
                p.glance = k < 0.45 ? -0.55 : k < 0.9 ? 0.55 : 0.0;
            }
            else
            {
                p.lid = SlitClosure * (1.0 - Smooth((t - SlitHoldEnd) / (double)(OpenEnd - SlitHoldEnd)));
            }
            return p;
        }

        /// <summary>It goes under while it is still coming up (sinceRise ticks into the rise): the tick of the hide to start from, so
        /// that the dome is where it was. A dome still low starts the sink at its height; a whole dome starts with its lid as shut as it
        /// was.</summary>
        public static int HideFrom(int sinceRise)
        {
            if (sinceRise < 0 || sinceRise >= OpenEnd) return 0;
            EyePose was = RisePose(sinceRise);
            if (was.scale < 0.999)
            {
                int best = SinkStart;
                double gap = 9.0;
                for (int t = SinkStart; t <= SinkEnd; t++)
                {
                    double g = Math.Abs(HidePose(t).scale - was.scale);
                    if (g < gap) { best = t; gap = g; }
                }
                return best;
            }
            return Math.Max(0, Math.Min(ShutTicks - 1, (int)Math.Round(was.lid * ShutTicks, MidpointRounding.ToEven) - 1));
        }

        /// <summary>It comes up while it is still going under: the tick of the rise to start from. A dome that has begun to sink rises
        /// from its height; one that was only shutting its lid opens again from the slit.</summary>
        public static int RiseFrom(int sinceHide)
        {
            if (sinceHide < 0 || sinceHide > SinkEnd) return 0;
            double scale = HidePose(sinceHide).scale;
            if (scale > 0.999) return SlitHoldEnd;
            int best = 0;
            double gap = 9.0;
            for (int t = 0; t <= RiseTicks; t++)
            {
                double g = Math.Abs(RisePose(t).scale - scale);
                if (g < gap) { best = t; gap = g; }
            }
            return best;
        }

        /// <summary>The dome's width while its height is scale.</summary>
        public static double SinkWidth(double scale)
        {
            return 1.0 - (1.0 - SinkWidthEnd) * (1.0 - scale) / (1.0 - SinkScale);
        }

        /// <summary>The faint glint of a hidden one, 0..1, by tick and seed.</summary>
        public static double Twinkle(int now, int seed)
        {
            int m = (now + seed * 37) % TwinklePeriod;
            if (m < 0) m += TwinklePeriod;
            double ph = m / 18.0;
            return ph < 1 ? Math.Sin(Math.PI * ph) : 0.0;
        }

        /// <summary>One tick. dx, dz: cells from the eye to what it watches (east, north). glance: NaN, or a forced look x.</summary>
        public static void Step(ref EyeState e, int seed, int now, bool hasTarget, double dx, double dz, double glance)
        {
            if (!e.started)
            {
                e.started = true;
                e.dilate = DilateRest;
                e.blinkStart = -1000;
                e.nextBlink = -1;
                e.nextMicro = now;
            }
            double dist = Math.Sqrt(dx * dx + dz * dz);
            double wantX = 0, wantY = 0, wantAtt = 0, wantDil = DilateRest;
            if (hasTarget && dist > 0.01)
            {
                double near = Smooth((WideFarCells - dist) / (WideFarCells - WideNearCells));
                double reach = LookReach + (LookNearReach - LookReach) * near;
                wantX = dx / dist * reach;
                wantY = dz / dist * reach;
                wantAtt = dist <= FullAttentionCells ? 1.0 : Math.Max(0.35, 1.0 - (dist - FullAttentionCells) * 0.11);
                wantDil = DilateRest + (DilateWide - DilateRest) * near;
            }
            if (!double.IsNaN(glance))
            {
                wantX = glance;
                wantY = -0.08;
                wantAtt = Math.Max(wantAtt, 0.9);
            }
            if (now >= e.nextMicro)
            {
                double a = Hash01(seed, now) * (Math.PI * 2);
                double m = MicroAmp * (0.4 + 0.6 * Hash01(seed + 7, now));
                e.microX = Math.Cos(a) * m;
                e.microY = Math.Sin(a) * m;
                e.nextMicro = now + MicroMin + (int)(Hash01(seed + 13, now) * (MicroMax - MicroMin));
            }
            if (wantAtt > 0)
            {
                wantX += e.microX;
                wantY += e.microY;
            }
            double gx = wantX - e.x, gy = wantY - e.y;
            double rate = Math.Sqrt(gx * gx + gy * gy) > SaccadeGap ? Saccade : Pursuit;
            e.x += gx * rate;
            e.y += gy * rate;
            e.attention += Math.Max(-AttendRate, Math.Min(AttendRate, wantAtt - e.attention));
            e.dilate += (wantDil - e.dilate) * 0.08;
            if (e.nextBlink < 0)
            {
                e.nextBlink = now + 40 + (int)(Hash01(seed + 3, now) * BlinkMax);
            }
            if (now >= e.nextBlink)
            {
                e.blinkStart = now;
                e.nextBlink = now + BlinkMin + (int)(Hash01(seed + 5, now) * (BlinkMax - BlinkMin));
            }
        }

        public static double Blink(ref EyeState e, int now)
        {
            return BlinkClosure(now - e.blinkStart);
        }

        /// <summary>The pupil at look (x east, y north): its centre (in face radii) and the two half-axes of the disc as on a ball,
        /// squeezed along the line from the middle (a), full across it (b).</summary>
        public static void PupilFrame(double x, double y, out double cx, out double cy, out double ax, out double ay, out double bx, out double by)
        {
            double k = Math.Sqrt(x * x + y * y);
            if (k > 0.97)
            {
                x = x / k * 0.97;
                y = y / k * 0.97;
                k = 0.97;
            }
            double squeeze = Math.Sqrt(Math.Max(0.0, 1.0 - k * k));
            double ux = 1, uy = 0;
            if (k >= 1e-4)
            {
                ux = x / k;
                uy = y / k;
            }
            cx = x;
            cy = y;
            ax = ux * squeeze;
            ay = uy * squeeze;
            bx = -uy;
            by = ux;
        }

        /// <summary>Which lid picture: 0 = none, 1..LidFrames.</summary>
        public static int LidFrame(double lid)
        {
            int k = (int)Math.Floor(lid * LidFrames + 0.5);
            return k < 0 ? 0 : k > LidFrames ? LidFrames : k;
        }
    }
}
