using System;

namespace RimMandrake.Biomes
{
    // The numbers of the zoom of the world map, with no game type in them. Page: design/specs/2026-12-30-world-map-settlements/boundary.md.
    // Test: selftest_world_settlements.py compiles this file and runs it. A height is the distance of the camera from the middle of the planet, whose radius is
    // 100; the lowest is 125. The view is 20 degrees high: the whole globe fits the screen from the height 576 on.
    // Everything here hangs on the height alone, so the same height shows the same things on the way out and on the way in.
    public static class RM_WorldZoomKernel
    {
        public const double Join = 1100.0;                                 // where the game itself leaves the ground for the orbit; it came back only at 425
        public const double FadeFrom = 820.0, FadeGone = 1000.0;           // the marks of the ground go between these, well before the join
        public const double LeaveFrom = 740.0, LeaveOver = 100.0;           // the first seal begins to go here; each takes so long
        public const double FullSize = 380.0;                              // up to here a mark keeps its size on the screen, from here on its size on the planet
        public const double ThinFrom = 180.0, ThinMost = 800.0, Widest = 0.7;      // Widest: a chord on a planet of radius 1

        static double Smooth(double x) { x = Math.Max(0.0, Math.Min(1.0, x)); return x * x * (3.0 - 2.0 * x); }

        /// <summary>How wide the planet is on the screen at this height, as a tangent.</summary>
        static double Wide(double height) => 1.0 / Math.Sqrt(Math.Max(1e-6, height * height / 1e4 - 1.0));

        /// <summary>How much of the marks of the ground shows: 1 up to FadeFrom, 0 from FadeGone on.</summary>
        public static double Ground(double height) => 1.0 - Smooth((height - FadeFrom) / (FadeGone - FadeFrom));

        /// <summary>How much of one seal shows: they go one after another, each in its turn (0 the first, 1 the last), and the last is gone at FadeGone.</summary>
        public static double Leave(double height, double turn)
        {
            double from = LeaveFrom + turn * (FadeGone - LeaveOver - LeaveFrom);
            return 1.0 - Smooth((height - from) / LeaveOver);
        }

        /// <summary>How much of what belongs to the orbit shows while the ground is still chosen: 0 up to FadeGone, 1 at the join, so the change of layer shows nothing new.</summary>
        public static double Orbit(double height) => Smooth((height - FadeGone) / (Join - FadeGone));

        /// <summary>The size of a mark on the screen, as a share of its full size: it shrinks with the planet, never faster and never slower.</summary>
        public static double Shrink(double height) => height <= FullSize ? 1.0 : Wide(height) / Wide(FullSize);

        /// <summary>How far two seals of one people stand apart, as a chord on a planet of radius 1. 0 close by: there every settlement has its own.</summary>
        public static double Reach(double height) => Widest * Math.Max(0.0, Math.Min(1.0, (height - ThinFrom) / (ThinMost - ThinFrom)));

        /// <summary>How the ground of a place faces the camera, for the thinning of the seals: 1 from straight above, 0 at the rim. along: the cosine between the
        /// place and the point under the camera. Above ThinMost, where Reach grows no more, it is taken as from ThinMost: the true value goes on rising with
        /// the height, and a seal that was left out would come back on the way out.</summary>
        public static double Faces(double along, double height)
        {
            double h = Math.Min(height, ThinMost) / 100.0;
            return (h * along - 1.0) / Math.Sqrt(h * h - 2.0 * h * along + 1.0);
        }

        /// <summary>A step of the wheel in the view from orbit: true when it goes back to the ground, which a step inward that ends below the join does.
        /// busy: something in orbit is chosen, or a target is being picked; then the orbit stays, and held remembers it, so that the first step in after that
        /// goes back. A view below the join with nothing held was chosen by the button of the game, and stays until the game's own end of the orbit.</summary>
        public static bool BackToGround(double before, double after, bool busy, ref bool held)
        {
            if (after >= Join) { held = false; return false; }
            if (after >= before || !(held || before >= Join)) return false;
            held = busy;
            return !busy;
        }
    }
}
