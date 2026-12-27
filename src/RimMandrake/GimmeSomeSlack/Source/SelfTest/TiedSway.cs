// The wires' motion as it stood from 2026-12-15 (225827137d9, d49ad1a582e) to his walk of 2026-12-27 ("in the gale force wind they
// are barely bouncing and bounce together ... too stiff!"), kept whole as the planted fault of SpanMotionChecks and
// SpanSwayFrameChecks: every wire of a span on one mean sag (SpanSwingSag), 0.15 rad behind the last, nothing growing past
// wind 2.5 (Ignition's gale is 4.5 on this scale). Production moved to ../Aerial/SpanMotion.cs.
using System;
using System.Collections.Generic;
using RimMandrake.GimmeSomeSlack.Aerial;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class TiedSway
    {
        /// <summary>Swing amplitude at a breezy wind (0.9), degrees; storm (2.2) is ~1.7x, calm (0.15) ~0.34x.</summary>
        internal const double SwayDegBreezy = 22;

        /// <summary>Phase lag of each strand behind the last (rad): neighbours move nearly, not exactly, in step.</summary>
        internal const double SwayStrandLag = 0.15;

        /// <summary>The sag every wire of one span swings on (their mean): the wires swing as one, so the gap SpanStrands left between
        /// them at rest holds while they sway. Swinging on its own sag, each wire took its own period and amplitude and drifted out
        /// of step: two Futuristic wires 0.19 cell apart mid-span closed to 0.12, under one wire width and the 1.5 px gap, and drew
        /// as one broken line (look of 2026-12-15, "doubled at bottom of sag"; selftest_gss_span_raster.py).</summary>
        internal static double SpanSwingSag(IList<double> sags)
        {
            if (sags == null || sags.Count == 0) return 0;
            double sum = 0;
            foreach (double v in sags) sum += v;
            return sum / sags.Count;
        }

        /// <summary>Swing amplitude (rad) for a wind speed (clamped 0..2.5) and the swayStrength setting.</summary>
        internal static double SwayAngle(double wind, double strength)
        {
            double w = Math.Min(Math.Max(wind, 0), 2.5);
            if (w <= 0 || strength <= 0) return 0;
            return SwayDegBreezy * Math.PI / 180 * Math.Pow(w / 0.9, 0.6) * strength;
        }


        /// <summary>Map-wide gust envelope 0.6..1.0: a slow front drifting across the map (mx, mz = span midpoint).</summary>
        internal static double Gust(double timeSec, double mx, double mz)
        {
            double u = 0.21 * timeSec - 0.015 * mx - 0.011 * mz;
            return 0.8 + 0.12 * Math.Sin(2 * Math.PI * u) + 0.08 * Math.Sin(2 * Math.PI * 1.7 * u + 1.3);
        }

        /// <summary>One strand's sway state for one frame (computed once per strand, then read per sample by SwayPose).</summary>
        internal struct SwayStrandFrame
        {
            public WireSwayLook Look;
            public double Sag, SinTh, CosTh, RopeAmp, Amp, Lean, WaveArg;
            public bool Still;
            /// <summary>True when driven by Ignition's directional wind vector (bar wires_lean_with_ignition_wind).</summary>
            public bool Directional;
        }


        /// <summary>GSS 0.4.0 (bar wires_lean_with_ignition_wind): sway frame driven by Ignition's directional wind
        /// vector at the span (on vanilla's scale: AerialMath.FollowIgnitionWind). Wires swing as the native Gust at the
        /// wind's speed, lean in the cross-span component of the wind, reverse their lean when the bearing rotates 180
        /// degrees, and hang still in calm (isCalm or zero vector). Falls back to SwayFrame when
        /// Ignition is absent.</summary>
        internal static SwayStrandFrame SwayFrameWithWindVector(
            WireSwayLook look, double timeSec,
            double dirX, double dirZ, double windVx, double windVz, bool isCalm,
            double strength, double sag, int seed, int si, double mx, double mz)
        {
            var f = new SwayStrandFrame { Look = look, Sag = sag, Directional = true };
            double speed = Math.Sqrt(windVx * windVx + windVz * windVz);
            if (isCalm || speed <= 1e-6 || strength <= 0 || sag <= 0) { f.Still = true; return f; }
            // the swing is the native Gust's at this wind speed (the look he picked, 2026-11-23); the wind across the span
            // sets the way and size of its lean, as the native Gust's lean on the same speed (regression of 2026-12-15:
            // the 0.4.0 form swung on the cross-span part alone and capped the swing at under half the lean, so a span
            // in Ignition's wind barely moved)
            double cross = AerialMath.CrossSpanWind(dirX, dirZ, windVx, windVz);
            double a0 = SwayAngle(speed, strength);
            if (a0 <= 0) { f.Still = true; return f; }
            double a = a0 * Gust(timeSec, mx, mz), w = AerialMath.SwayOmega(sag), ph = 2 * Math.PI * AerialMath.U(seed, 3) + si * SwayStrandLag;
            f.Lean = Math.Sign(cross) * 1.1 * a0 * Math.Min(Math.Abs(cross), 2.5) / 2.5;
            f.Amp = 0.7 * a;
            f.WaveArg = w * timeSec + ph;
            return f;
        }


        internal static SwayStrandFrame SwayFrame(WireSwayLook look, double timeSec, double wind, double strength, double sag, int seed, int si, double mx, double mz)
        {
            var f = new SwayStrandFrame { Look = look, Sag = sag };
            double a0 = SwayAngle(wind, strength);
            if (a0 <= 0 || sag <= 0) { f.Still = true; return f; }
            double a = a0 * Gust(timeSec, mx, mz), w = AerialMath.SwayOmega(sag), ph = 2 * Math.PI * AerialMath.U(seed, 3) + si * SwayStrandLag;
            double th = a * Math.Sin(w * timeSec + ph);
            f.SinTh = Math.Sin(th); f.CosTh = Math.Cos(th);
            if (look == WireSwayLook.Rope) f.RopeAmp = 0.325 * a * sag * Math.Sin(2.1 * w * timeSec + 1.7 * ph + 0.9);
            if (look == WireSwayLook.Gust) { f.Lean = 1.1 * a0 * Math.Min(Math.Max(wind, 0), 2.5) / 2.5; f.Amp = 0.7 * a; f.WaveArg = w * timeSec + ph; }
            return f;
        }

        /// <summary>
        /// The sample at span fraction t: <paramref name="lat"/> along the span's ground normal and <paramref name="rise"/> toward
        /// the chord (screen +z), both exactly 0 at t = 0 and t = 1 (the insulators) and with no wind. Pendulum: the sag swings as
        /// one hanging shape. Rope: plus an S-shaped second mode at twice the frequency, so the belly wanders. Gust: the swing
        /// travels along the span and the wire leans downwind with the wind, shivering about the lean. Directional Ignition wind
        /// always applies the signed cross-span lean.
        /// </summary>
        internal static void SwayPose(in SwayStrandFrame f, double t, out double lat, out double rise)
        {
            lat = 0; rise = 0;
            if (f.Still || t <= 0 || t >= 1) return;
            double sp = Math.Sin(Math.PI * t), d = f.Sag * sp * sp;
            if (f.Look == WireSwayLook.Gust || f.Directional)
            {
                double th = f.Lean + f.Amp * Math.Sin(f.WaveArg - 2.2 * t);
                lat = d * Math.Sin(th); rise = d * (1 - Math.Cos(th));
                return;
            }
            lat = d * f.SinTh; rise = d * (1 - f.CosTh);
            if (f.Look == WireSwayLook.Rope) lat += f.RopeAmp * Math.Sin(2 * Math.PI * t) * sp;
        }


        /// <summary>One strand's sway frame from the span's Ignition wind.</summary>
        internal static SwayStrandFrame IgnitionSpanFrame(in AerialMath.SpanWind w, WireSwayLook look, double timeSec, double dirX, double dirZ,
                                                        double strength, double sag, int seed, int si, double mx, double mz) =>
            SwayFrameWithWindVector(look, timeSec, dirX, dirZ, w.Vx, w.Vz, w.Calm, strength, sag, seed, si, mx, mz);

        /// <summary>The first sway, the one he called too stiff on 2026-11-16: a small sideways wave (design 2.5 option 2).</summary>
        public static double StiffSway(double t, double timeSec, double wind, double amp, int seed)
        {
            if (t <= 0 || t >= 1 || wind <= 0 || amp <= 0) return 0;
            double w = 1.1 + 0.5 * AerialMath.U(seed, 2);
            double phi = 2 * Math.PI * AerialMath.U(seed, 3), phi2 = 2 * Math.PI * AerialMath.U(seed, 4);
            double wave = (Math.Sin(w * timeSec + phi) + 0.3 * Math.Sin(2.3 * w * timeSec + phi2)) / 1.3;
            return amp * Math.Min(wind, 1.5) / 1.5 * AerialMath.Droop(t) * wave * 1.3;
        }
    }
}
