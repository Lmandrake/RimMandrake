// How one ember in flight looks on a drawn frame: where its glow sits, how big and how hot it reads, and where its short
// trail ends. Pure C#, no Verse/UnityEngine: RM_IgnitionDraw.EmberGlow turns each EmberSprite into meshes, and the offline
// check selftest_ember_moves_smoothly.py reads the same numbers frame by frame.
//
// The user's look, 2026-12-15: "They are jerky little glowing dots with white tails that lurch and stutter forward. Bad
// design." The picture to reach: an ember drifts smoothly on the wind every drawn frame; it reads as a small hot ember,
// warm orange to red, that flickers and cools; no white tail (a trail, if one stays, is faint, warm and short); many
// embers together vary in size, speed, height and life.
using System;

namespace RimMandrake.Ignition
{
    public struct EmberSprite
    {
        /// <summary>False when the flight draws nothing on this frame (landed, or not yet launched).</summary>
        public bool Visible;
        /// <summary>The glow's centre in map draw space (x east, z north, in cells).</summary>
        public double X;
        public double Z;
        /// <summary>The end of the trail behind the glow, in the same space.</summary>
        public double TrailX;
        public double TrailZ;
        /// <summary>The glow's width in cells.</summary>
        public double Size;
        /// <summary>How hot the ember reads, 0 (cooled, dim deep red) to 1 (fresh, bright orange): Colour turns it into the
        /// tint of the glow.</summary>
        public double Glow;
    }

    public static class RM_EmberLook
    {
        /// <summary>How far above its cell centre a fresh ember starts (the tip of its flame); the lift shrinks to nothing as
        /// the flight comes down, so a landing ember meets the cell it lands on.</summary>
        public const double StartLift = 0.62;
        /// <summary>How far up the screen one unit of flight height draws.</summary>
        public const double HeightToScreen = 0.50;
        /// <summary>The trail is the path of the last TrailTicks ticks: short.</summary>
        public const double TrailTicks = 3.0;
        /// <summary>A trail never longer than this many cells, so a gale ember stays a spark and not a streak.</summary>
        public const double TrailMax = 0.30;
        /// <summary>The ember fades in over its first FadeInTicks ticks and out over the last FadeOutShare of its flight.</summary>
        public const double FadeInTicks = 3.0;
        public const double FadeOutShare = 0.25;

        /// <summary>The sprite of <paramref name="flight"/> at the fractional <paramref name="tick"/>.</summary>
        public static EmberSprite Of(RM_EmberKernel kernel, EmberFlight flight, double tick)
        {
            var s = new EmberSprite();
            double span = Math.Max(1.0, flight.LandsTick - flight.LaunchedTick);
            double age = tick - flight.LaunchedTick;
            double part = age / span;
            if (age < 0.0 || part >= 1.0) return s;

            EmberPosition p = kernel.DrawPositionOf(flight, tick);
            EmberPosition q = kernel.DrawTrailOf(flight, tick, TrailTicks);
            uint h = Hash(flight.Serial);
            // Co-launched embers spread a little within their cell (fixed per flight, so the spread never moves).
            double jx = (Unit(h, 0) - 0.5) * 0.30;
            double jz = (Unit(h, 8) - 0.5) * 0.20;
            s.X = p.X + 0.5 + jx;
            s.Z = p.Y + 0.5 + jz + (1.0 - part) * StartLift + p.Height * HeightToScreen;
            double tailPart = Math.Max(0.0, (tick - Math.Min(TrailTicks, age) - flight.LaunchedTick) / span);
            s.TrailX = q.X + 0.5 + jx;
            s.TrailZ = q.Y + 0.5 + jz + (1.0 - tailPart) * StartLift + q.Height * HeightToScreen;
            double tx = s.X - s.TrailX, tz = s.Z - s.TrailZ;
            double len = Math.Sqrt(tx * tx + tz * tz);
            if (len > TrailMax)
            {
                s.TrailX = s.X - tx / len * TrailMax;
                s.TrailZ = s.Z - tz / len * TrailMax;
            }

            // Hot at launch by the heat of its fire, cooling along the flight; a flicker of two slow waves of the flight's
            // own phase and rate (smooth in the fractional tick, so it never pops between frames).
            double heat = IgnitionMath.Clamp(flight.Heat / 1.75, 0.0, 1.0);
            double hot = (0.62 + 0.38 * heat) * (1.0 - 0.55 * part);
            double w1 = 0.45 + 0.35 * Unit(h, 16), w2 = 1.10 + 0.60 * Unit(h, 24);
            double ph = Unit(h, 4) * 2.0 * Math.PI;
            double flicker = 1.0 + 0.16 * Math.Sin(tick * w1 + ph) + 0.08 * Math.Sin(tick * w2 + 2.0 * ph);
            double fade = Math.Min(1.0, Math.Min(age / FadeInTicks, (1.0 - part) / FadeOutShare));
            s.Glow = IgnitionMath.Clamp(hot * flicker * fade, 0.0, 1.0);
            // Sizes vary by flight (0.11 to 0.20 cells), larger for a hotter fire, shrinking a little as it cools.
            s.Size = (0.11 + 0.06 * Unit(h, 12) + 0.03 * heat) * (0.85 + 0.15 * flicker) * (1.0 - 0.25 * part);
            s.Visible = s.Glow > 0.0;
            return s;
        }

        /// <summary>The tint of an ember's glow at <paramref name="glow"/> (0..1), each channel 0..1: dull deep red when
        /// cooled, through red and orange-red to a hot orange when fresh. Blue stays under 0.22 and green under 0.66 at every
        /// glow, so a drawn ember is never white or near white.</summary>
        public static void Colour(double glow, out double r, out double g, out double b)
        {
            double t = IgnitionMath.Clamp(glow, 0.0, 1.0);
            // stops: (t, r, g, b)
            double[,] stops =
            {
                { 0.00, 0.22, 0.03, 0.01 },
                { 0.35, 0.62, 0.11, 0.02 },
                { 0.65, 0.92, 0.32, 0.06 },
                { 0.85, 1.00, 0.50, 0.13 },
                { 1.00, 1.00, 0.64, 0.21 },
            };
            for (int i = 1; i < stops.GetLength(0); i++)
            {
                if (t <= stops[i, 0])
                {
                    double u = (t - stops[i - 1, 0]) / (stops[i, 0] - stops[i - 1, 0]);
                    r = stops[i - 1, 1] + (stops[i, 1] - stops[i - 1, 1]) * u;
                    g = stops[i - 1, 2] + (stops[i, 2] - stops[i - 1, 2]) * u;
                    b = stops[i - 1, 3] + (stops[i, 3] - stops[i - 1, 3]) * u;
                    return;
                }
            }
            r = 1.0; g = 0.64; b = 0.21;
        }

        private static uint Hash(long serial) => unchecked((uint)serial * 2654435761u ^ (uint)(serial >> 32) * 40503u);
        private static double Unit(uint h, int shift) => ((h >> shift) & 0xFFu) / 255.0;
    }
}
